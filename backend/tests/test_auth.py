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


def test_public_registration_allows_multiple_users_and_blocks_duplicates(
    db_session: Session,
    owner_credentials: dict[str, str],
) -> None:
    from app.core.config import Settings
    from app.core.dependencies import get_db, get_settings
    from app.main import create_app

    open_settings = Settings(
        _env_file=None,
        APP_ENV="test",
        DATABASE_ENABLED=True,
        DATABASE_URL="sqlite+pysqlite:///:memory:",
        JWT_SECRET_KEY="test-only-secret-key-for-unit-tests-at-least-32-chars",
        CORS_ORIGINS="http://localhost:5173",
        COOKIE_SECURE=False,
        RATE_LIMIT_ENABLED=False,
        ALLOW_PUBLIC_REGISTRATION=True,
    )
    app = create_app(open_settings)
    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_settings] = lambda: open_settings

    with TestClient(app) as open_client:
        status_res = open_client.get("/api/v1/auth/registration-status")
        assert status_res.status_code == 200
        assert status_res.json() == {"registration_open": True, "policy": "open"}

        first = open_client.post("/api/v1/auth/register", json=owner_credentials)
        assert first.status_code == 201

        second = open_client.post(
            "/api/v1/auth/register",
            json={
                "username": "evaluator_one",
                "email": "evaluator@devopspilot.com",
                "password": "EvaluatorPassword!123",
            },
        )
        assert second.status_code == 201
        assert second.json()["message"] == "Account created successfully."

        # Registration remains open, duplicate email still rejected with 409
        status_after = open_client.get("/api/v1/auth/registration-status")
        assert status_after.json() == {"registration_open": True, "policy": "open"}

        dup = open_client.post("/api/v1/auth/register", json=owner_credentials)
        assert dup.status_code == 409


def test_public_users_have_isolated_runtime_stores(
    db_session: Session,
) -> None:
    from app.core.config import Settings
    from app.core.dependencies import get_db, get_settings
    from app.main import create_app

    open_settings = Settings(
        _env_file=None,
        APP_ENV="test",
        DATABASE_ENABLED=True,
        DATABASE_URL="sqlite+pysqlite:///:memory:",
        JWT_SECRET_KEY="test-only-secret-key-for-unit-tests-at-least-32-chars",
        CORS_ORIGINS="http://localhost:5173",
        COOKIE_SECURE=False,
        RATE_LIMIT_ENABLED=False,
        ALLOW_PUBLIC_REGISTRATION=True,
        AWS_REGION="ap-south-2",
        DOCKER_HOST="tcp://docker-proxy:2375",
        JENKINS_URL="https://secret-operator-jenkins.example.com",
        JENKINS_API_TOKEN="super-secret-env-token",
    )
    app = create_app(open_settings)
    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_settings] = lambda: open_settings

    # Register and configure as User A
    with TestClient(app) as client_a:
        res_a = client_a.post(
            "/api/v1/auth/register",
            json={
                "username": "user_alpha",
                "email": "alpha@devopspilot.com",
                "password": "AlphaPassword!123",
            },
        )
        assert res_a.status_code == 201
        csrf_a = res_a.cookies["devopspilot_csrf_token"]

        # Env-level operator Jenkins secret must NOT be hydrated in public mode
        init_a = client_a.get("/api/v1/runtime/configs").json()["configs"]
        jenkins_init = next(c for c in init_a if c["service"] == "jenkins")
        assert jenkins_init["url"] is None
        assert jenkins_init["has_secret"] is False

        # Safe read-only internal proxy and default region are preserved
        docker_init = next(c for c in init_a if c["service"] == "docker")
        assert docker_init["url"] == "tcp://docker-proxy:2375"

        # User A saves private Jenkins config & AWS region
        upd = client_a.put(
            "/api/v1/runtime/configs/jenkins",
            json={
                "url": "https://alpha-jenkins.example.com",
                "username": "alpha",
                "secret": "alpha-private-token",
            },
            headers={"X-CSRF-Token": csrf_a},
        )
        assert upd.status_code == 200
        assert upd.json()["has_secret"] is True

        upd_aws = client_a.put(
            "/api/v1/aws/config",
            json={"region": "us-east-1", "profile": ""},
            headers={"X-CSRF-Token": csrf_a},
        )
        assert upd_aws.status_code == 200

    # Register as User B — must see NONE of User A's configs or activities
    with TestClient(app) as client_b:
        res_b = client_b.post(
            "/api/v1/auth/register",
            json={
                "username": "user_beta",
                "email": "beta@devopspilot.com",
                "password": "BetaPassword!123",
            },
        )
        assert res_b.status_code == 201

        configs_b = client_b.get("/api/v1/runtime/configs").json()["configs"]
        jenkins_b = next(c for c in configs_b if c["service"] == "jenkins")
        aws_b = next(c for c in configs_b if c["service"] == "aws")
        assert jenkins_b["url"] is None
        assert jenkins_b["has_secret"] is False
        assert aws_b["region"] == "ap-south-2"

        activities_b = client_b.get("/api/v1/runtime/activities").json()["activities"]
        deployments_b = client_b.get("/api/v1/deployments").json()["deployments"]
        assert activities_b == []
        assert deployments_b == []

    # User A's private data must still be intact
    with TestClient(app) as client_a_check:
        login_a = client_a_check.post(
            "/api/v1/auth/login",
            json={"email": "alpha@devopspilot.com", "password": "AlphaPassword!123"},
        )
        assert login_a.status_code == 200
        configs_a = client_a_check.get("/api/v1/runtime/configs").json()["configs"]
        jenkins_a = next(c for c in configs_a if c["service"] == "jenkins")
        assert jenkins_a["url"] == "https://alpha-jenkins.example.com"
        assert jenkins_a["has_secret"] is True
        activities_a = client_a_check.get("/api/v1/runtime/activities").json()["activities"]
        assert len(activities_a) >= 1
