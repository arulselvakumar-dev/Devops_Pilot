from __future__ import annotations

import os
from collections.abc import Generator

# Configure isolated test environment BEFORE importing application modules.
TEST_DB_URL = os.environ.get("TEST_DATABASE_URL", "").strip()
USING_POSTGRES_TEST_DB = bool(TEST_DB_URL)

os.environ.setdefault("APP_ENV", "test")
os.environ["DATABASE_ENABLED"] = "true"
os.environ.setdefault(
    "JWT_SECRET_KEY",
    "test-only-jwt-secret-key-not-for-production-use-1234567890",
)
os.environ.setdefault(
    "DATABASE_URL",
    TEST_DB_URL if USING_POSTGRES_TEST_DB else "sqlite+pysqlite:///:memory:",
)
os.environ.setdefault("CORS_ORIGINS", "http://localhost:5173")
os.environ.setdefault("COOKIE_SECURE", "false")
os.environ.setdefault("ALLOW_INITIAL_OWNER_REGISTRATION", "true")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings, get_settings
from app.core.dependencies import get_db
from app.database.base import Base
from app.main import create_app
from app.models import activity, integration, user  # noqa: F401


@pytest.fixture()
def test_settings() -> Settings:
    get_settings.cache_clear()
    return Settings(
        APP_ENV="test",
        DATABASE_ENABLED=True,
        DATABASE_URL=TEST_DB_URL if USING_POSTGRES_TEST_DB else "sqlite+pysqlite:///:memory:",
        JWT_SECRET_KEY="test-only-jwt-secret-key-not-for-production-use-1234567890",
        CORS_ORIGINS="http://localhost:5173",
        COOKIE_SECURE=False,
        ALLOW_INITIAL_OWNER_REGISTRATION=True,
    )


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    """Provide an isolated database session per test."""
    if USING_POSTGRES_TEST_DB:
        engine = create_engine(TEST_DB_URL, pool_pre_ping=True)
    else:
        engine = create_engine(
            "sqlite+pysqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )

    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    TestingSessionLocal = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def client(
    db_session: Session, test_settings: Settings
) -> Generator[TestClient, None, None]:
    app = create_app(test_settings)

    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_settings] = lambda: test_settings

    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def owner_credentials() -> dict[str, str]:
    return {
        "username": "devops_owner",
        "email": "owner@devopspilot.com",
        "password": "StrongPassword!123",
    }


def register_and_get_csrf(
    client: TestClient, credentials: dict[str, str]
) -> str:
    res = client.post("/api/v1/auth/register", json=credentials)
    assert res.status_code == 201, res.text
    csrf_token = client.cookies.get("devopspilot_csrf_token")
    assert csrf_token
    return csrf_token
