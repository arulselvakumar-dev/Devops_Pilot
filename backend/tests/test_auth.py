from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import verify_password
from app.models.user import User
from tests.conftest import register_and_get_csrf


def test_register_hashes_password_and_sets_httponly_cookie(
    client: TestClient,
    db_session: Session,
    owner_credentials: dict[str, str],
) -> None:
    status_before = client.get("/api/v1/auth/registration-status")
    assert status_before.status_code == 200
    assert status_before.json()["registration_open"] is True

    response = client.post("/api/v1/auth/register", json=owner_credentials)
    assert response.status_code == 201
    data = response.json()
    assert data["user"]["email"] == owner_credentials["email"]
    assert "password_hash" not in data["user"]
    assert "password" not in data["user"]

    # Cookies set correctly
    assert "devopspilot_access_token" in response.cookies
    assert "devopspilot_csrf_token" in response.cookies
    set_cookie_headers = response.headers.get_list("set-cookie")
    auth_cookie_header = next(
        h for h in set_cookie_headers if h.startswith("devopspilot_access_token=")
    )
    assert "httponly" in auth_cookie_header.lower()

    # Password stored as Argon2 hash, never plaintext
    db_user = db_session.scalar(
        select(User).where(User.email == owner_credentials["email"])
    )
    assert db_user is not None
    assert db_user.password_hash != owner_credentials["password"]
    assert db_user.password_hash.startswith("$argon2")
    assert verify_password(owner_credentials["password"], db_user.password_hash)

    status_after = client.get("/api/v1/auth/registration-status")
    assert status_after.json()["registration_open"] is False


def test_single_owner_registration_blocks_second_user_and_duplicate_email(
    client: TestClient,
    owner_credentials: dict[str, str],
) -> None:
    register_and_get_csrf(client, owner_credentials)

    # Duplicate email rejected
    dup_res = client.post("/api/v1/auth/register", json=owner_credentials)
    assert dup_res.status_code == 403

    # Completely different second user also rejected under single-owner policy
    second_res = client.post(
        "/api/v1/auth/register",
        json={
            "username": "second_user",
            "email": "second@devopspilot.com",
            "password": "AnotherPassword!123",
        },
    )
    assert second_res.status_code == 403
    assert "single-owner" in second_res.json()["detail"].lower()


def test_duplicate_email_constraint_enforced_in_database(
    db_session: Session,
    owner_credentials: dict[str, str],
) -> None:
    from sqlalchemy.exc import IntegrityError

    from app.core.security import hash_password

    u1 = User(
        username="user_one",
        email=owner_credentials["email"],
        password_hash=hash_password(owner_credentials["password"]),
    )
    u2 = User(
        username="user_two",
        email=owner_credentials["email"],
        password_hash=hash_password(owner_credentials["password"]),
    )
    db_session.add(u1)
    db_session.commit()

    db_session.add(u2)
    try:
        db_session.commit()
        assert False, "Expected IntegrityError for duplicate email"
    except IntegrityError:
        db_session.rollback()


def test_login_logout_and_invalid_login(
    client: TestClient,
    owner_credentials: dict[str, str],
) -> None:
    csrf = register_and_get_csrf(client, owner_credentials)

    # Authenticated /me works
    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["username"] == owner_credentials["username"]

    # Logout requires CSRF token
    bad_logout = client.post("/api/v1/auth/logout")
    assert bad_logout.status_code == 403

    ok_logout = client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf})
    assert ok_logout.status_code == 200

    # Protected route now fails
    assert client.get("/api/v1/auth/me").status_code == 401

    # Invalid password rejected
    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": owner_credentials["email"], "password": "WrongPassword!999"},
    )
    assert bad_login.status_code == 401

    # Valid login succeeds
    good_login = client.post(
        "/api/v1/auth/login",
        json={
            "email": owner_credentials["email"],
            "password": owner_credentials["password"],
        },
    )
    assert good_login.status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 200


def test_protected_endpoints_reject_unauthenticated_requests(
    client: TestClient,
) -> None:
    assert client.get("/api/v1/auth/me").status_code == 401
    assert client.get("/api/v1/dashboard/overview").status_code == 401
    assert client.get("/api/v1/dashboard/activities").status_code == 401
    assert client.get("/api/v1/integrations").status_code == 401
