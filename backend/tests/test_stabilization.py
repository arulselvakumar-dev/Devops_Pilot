from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.exc import OperationalError

from app.core.config import Settings
from app.core.dependencies import get_db
from app.main import create_app


def _base_kwargs(**overrides):
    data = {
        "APP_ENV": "development",
        "DATABASE_ENABLED": False,
        "DATABASE_URL": "",
        "JWT_SECRET_KEY": "a-very-strong-random-test-secret-key-at-least-32-chars",
        "CORS_ORIGINS": "http://localhost:5173",
        "COOKIE_SECURE": False,
    }
    data.update(overrides)
    return data


def test_config_rejects_placeholder_secret_and_wildcard_cors() -> None:
    with pytest.raises(ValidationError):
        Settings(**_base_kwargs(JWT_SECRET_KEY="CHANGE_ME_123456789012345678901234567890"))

    with pytest.raises(ValidationError):
        Settings(**_base_kwargs(CORS_ORIGINS="*"))


def test_config_enforces_postgresql_and_production_guardrails() -> None:
    # DATABASE_URL required when DATABASE_ENABLED=True
    with pytest.raises(ValidationError):
        Settings(**_base_kwargs(DATABASE_ENABLED=True, DATABASE_URL=""))

    # SQLite rejected outside isolated test env
    with pytest.raises(ValidationError):
        Settings(
            **_base_kwargs(
                APP_ENV="development",
                DATABASE_ENABLED=True,
                DATABASE_URL="sqlite:///./local.db",
            )
        )

    # Production requires COOKIE_SECURE=True and DATABASE_ENABLED=True
    with pytest.raises(ValidationError):
        Settings(**_base_kwargs(APP_ENV="production", DATABASE_ENABLED=False, COOKIE_SECURE=True))

    with pytest.raises(ValidationError):
        Settings(
            **_base_kwargs(
                APP_ENV="production",
                DATABASE_ENABLED=True,
                DATABASE_URL="postgresql+psycopg://u:p@localhost:5432/db",
                COOKIE_SECURE=False,
            )
        )


def test_database_postponed_mode_health_and_503_responses() -> None:
    settings = Settings(**_base_kwargs(DATABASE_ENABLED=False))
    app = create_app(settings)

    with TestClient(app) as client:
        # Database-independent health stays 200 and declares postponed mode
        health = client.get("/api/v1/health")
        assert health.status_code == 200
        body = health.json()
        assert body["status"] == "healthy"
        assert body["database_mode"] == "postponed"
        assert body["database_enabled"] is False
        assert "/api/v1/health" in body["endpoint_groups"]["database_independent"]

        # Database health reports honest 503 not_configured
        db_health = client.get("/api/v1/health/database")
        assert db_health.status_code == 503
        db_body = db_health.json()
        assert db_body["status"] == "not_configured"
        assert db_body["connected"] is False
        assert db_body["database_mode"] == "postponed"

        # DB-dependent routes return structured 503 with request_id
        for path in (
            "/api/v1/auth/registration-status",
            "/api/v1/auth/me",
            "/api/v1/dashboard/overview",
            "/api/v1/integrations",
        ):
            res = client.get(path)
            assert res.status_code == 503, f"{path} returned {res.status_code}"
            err = res.json()
            assert err["error_code"] == "database_unavailable"
            assert err["request_id"]
            assert res.headers["X-Request-ID"] == err["request_id"]


def test_sqlalchemy_operational_error_returns_structured_503() -> None:
    settings = Settings(**_base_kwargs(APP_ENV="test", DATABASE_ENABLED=True, DATABASE_URL="sqlite+pysqlite:///:memory:"))
    app = create_app(settings)

    def _broken_db():
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))

    app.dependency_overrides[get_db] = _broken_db

    with TestClient(app, raise_server_exceptions=False) as client:
        res = client.get("/api/v1/auth/registration-status")
        assert res.status_code == 503
        body = res.json()
        assert body["error_code"] == "database_unavailable"
        assert "request_id" in body
        assert "connection refused" not in body["detail"].lower()


def test_validation_error_never_echoes_raw_password(client: TestClient) -> None:
    weak_secret_input = "TinyPass!1"
    res = client.post(
        "/api/v1/auth/register",
        json={
            "username": "owner",
            "email": "owner@devopspilot.com",
            "password": weak_secret_input,
        },
    )
    assert res.status_code == 422
    body = res.json()
    assert body["error_code"] == "validation_error"
    assert "request_id" in body
    assert weak_secret_input not in res.text
