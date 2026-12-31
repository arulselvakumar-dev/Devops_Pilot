from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = BACKEND_ROOT / ".env"

MIN_JWT_SECRET_LENGTH = 32


class Settings(BaseSettings):
    """Runtime settings loaded strictly from environment variables and backend/.env."""

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    APP_NAME: str = "DevOpsPilot"
    APP_ENV: Literal["development", "test", "production"] = "development"
    APP_DEBUG: bool = False
    API_V1_PREFIX: str = "/api/v1"

    HOST: str = "127.0.0.1"
    PORT: int = 8000

    CORS_ORIGINS: str = "http://localhost:5173"

    # Rate limiting (requests per minute per client IP)
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_PER_MINUTE: int = Field(default=120, ge=10, le=5000)

    # Set DATABASE_ENABLED=false temporarily when running database-free local dev.
    # SQLAlchemy models and Alembic migrations remain preserved for PostgreSQL.
    DATABASE_ENABLED: bool = True
    DATABASE_URL: str = Field(default="")

    JWT_SECRET_KEY: str = Field(..., min_length=MIN_JWT_SECRET_LENGTH)
    JWT_ALGORITHM: Literal["HS256", "HS384", "HS512"] = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=60, ge=5, le=1440)
    JWT_ISSUER: str = "devopspilot"
    JWT_AUDIENCE: str = "devopspilot-web"

    AUTH_COOKIE_NAME: str = "devopspilot_access_token"
    CSRF_COOKIE_NAME: str = "devopspilot_csrf_token"
    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: Literal["lax", "strict", "none"] = "lax"

    ALLOW_INITIAL_OWNER_REGISTRATION: bool = True
    ALLOW_PUBLIC_REGISTRATION: bool = False

    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    # External integration defaults (backend-only — never exposed to frontend)
    INTEGRATION_HTTP_TIMEOUT_SECONDS: float = Field(default=15.0, ge=1.0, le=120.0)
    COMMAND_TIMEOUT_SECONDS: int = Field(default=60, ge=5, le=600)
    DOCKER_ALLOWED_BUILD_ROOTS: str = ""

    JENKINS_URL: str = ""
    JENKINS_USERNAME: str = ""
    JENKINS_API_TOKEN: str = ""

    GITHUB_API_URL: str = "https://api.github.com"
    GITHUB_TOKEN: str = ""

    DOCKER_HOST: str = ""

    AWS_REGION: str = "ap-south-1"
    AWS_PROFILE: str = ""

    PROMETHEUS_URL: str = ""
    GRAFANA_URL: str = ""
    GRAFANA_SERVICE_ACCOUNT_TOKEN: str = ""
    ALERTMANAGER_URL: str = ""
    LOKI_URL: str = ""

    @field_validator("JWT_SECRET_KEY")
    @classmethod
    def reject_placeholder_secret(cls, value: str) -> str:
        stripped = value.strip()
        if len(stripped) < MIN_JWT_SECRET_LENGTH:
            raise ValueError(
                f"JWT_SECRET_KEY must be at least {MIN_JWT_SECRET_LENGTH} characters."
            )
        lowered = stripped.lower()
        if lowered.startswith("change_me") or lowered in {"secret", "changeme", "default"}:
            raise ValueError(
                "JWT_SECRET_KEY must be replaced with a cryptographically random secret."
            )
        return stripped

    @field_validator("CORS_ORIGINS")
    @classmethod
    def validate_cors_origins(cls, value: str) -> str:
        origins = [origin.strip() for origin in value.split(",") if origin.strip()]
        if not origins:
            raise ValueError("CORS_ORIGINS must contain at least one explicit origin.")
        if "*" in origins:
            raise ValueError(
                "CORS_ORIGINS must not contain '*' when credentialed cookies are used."
            )
        for origin in origins:
            if not (origin.startswith("http://") or origin.startswith("https://")):
                raise ValueError(
                    f"CORS origin '{origin}' must start with http:// or https://."
                )
        return ",".join(origins)

    @model_validator(mode="after")
    def validate_runtime_policy(self) -> "Settings":
        if self.APP_ENV == "production" and not self.COOKIE_SECURE:
            raise ValueError("COOKIE_SECURE must be true when APP_ENV=production.")
        if self.APP_ENV == "production" and not self.DATABASE_ENABLED:
            raise ValueError("DATABASE_ENABLED must be true when APP_ENV=production.")
        if self.COOKIE_SAMESITE == "none" and not self.COOKIE_SECURE:
            raise ValueError("COOKIE_SECURE must be true when COOKIE_SAMESITE=none.")

        if self.DATABASE_ENABLED:
            db_url = self.DATABASE_URL.strip()
            if not db_url:
                raise ValueError(
                    "DATABASE_URL is required when DATABASE_ENABLED=true. "
                    "Set DATABASE_ENABLED=false for temporary database-free development."
                )
            if self.APP_ENV != "test" and not db_url.startswith("postgresql"):
                raise ValueError(
                    "DATABASE_URL must use PostgreSQL outside isolated test runs. "
                    "SQLite is not permitted as a runtime database replacement."
                )
        return self

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def allowed_build_roots_list(self) -> list[str]:
        return [
            p.strip() for p in self.DOCKER_ALLOWED_BUILD_ROOTS.split(",") if p.strip()
        ]

    @property
    def database_mode(self) -> str:
        return "postgresql" if self.DATABASE_ENABLED else "postponed"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached validated runtime settings."""
    return Settings()
