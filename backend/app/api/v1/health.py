from __future__ import annotations

import time
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Response, status

from app.core.config import Settings, get_settings
from app.database.connection import check_database_connection, get_session_factory
from app.storage.runtime_store import RuntimeStore, get_runtime_store

router = APIRouter(prefix="/health", tags=["Health"])

_STARTED_AT_MONOTONIC = time.monotonic()


@router.get("", summary="Backend application health check (database-independent)")
def health_check(
    settings: Settings = Depends(get_settings),
    store: RuntimeStore = Depends(get_runtime_store),
) -> dict[str, object]:
    """Return real backend runtime health, storage mode, and integration states."""
    return {
        "status": "healthy",
        "service": settings.APP_NAME,
        "phase": "Phases 2–7 Implemented (No-DB Mode Compatible)",
        "environment": settings.APP_ENV,
        "database_mode": settings.database_mode,
        "database_enabled": settings.DATABASE_ENABLED,
        "storage": store.storage_metadata(settings.DATABASE_ENABLED),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "uptime_seconds": round(time.monotonic() - _STARTED_AT_MONOTONIC, 2),
        "endpoint_groups": {
            "database_independent": [
                "/api/v1/health",
                "/api/v1/health/ready",
                "/api/v1/runtime/*",
                "/api/v1/jenkins/*",
                "/api/v1/github/*",
                "/api/v1/docker/*",
                "/api/v1/commands/*",
                "/api/v1/aws/*",
                "/api/v1/monitoring/*",
                "/api/v1/logs/*",
                "/api/v1/deployments/*",
                "/api/v1/troubleshooting/*",
            ],
            "database_dependent": [
                "/api/v1/health/database",
                "/api/v1/auth/*",
                "/api/v1/dashboard/*",
                "/api/v1/integrations/*",
            ],
        },
    }


@router.get("/ready", summary="Production readiness probe")
def readiness_check(
    response: Response,
    settings: Settings = Depends(get_settings),
) -> dict[str, object]:
    """Verify required runtime dependencies for container orchestrators/load balancers."""
    checks: dict[str, str] = {"app": "ready"}
    if settings.DATABASE_ENABLED:
        session = None
        try:
            session = get_session_factory()()
            connected, _ = check_database_connection(session)
            checks["database"] = "ready" if connected else "unavailable"
        except Exception:
            checks["database"] = "unavailable"
        finally:
            if session is not None:
                session.close()
        if checks["database"] != "ready":
            response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
            return {"status": "not_ready", "checks": checks}
    else:
        checks["database"] = "disabled_development_mode"

    return {
        "status": "ready",
        "checks": checks,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get(
    "/database",
    summary="PostgreSQL database connectivity check (database-dependent)",
)
def database_health_check(
    response: Response,
    settings: Settings = Depends(get_settings),
) -> dict[str, object]:
    """Report honest PostgreSQL connectivity status or postponed database mode."""
    if not settings.DATABASE_ENABLED:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {
            "status": "not_configured",
            "connected": False,
            "database_mode": "postponed",
            "error": "DatabasePostponed",
            "message": (
                "PostgreSQL integration is postponed in temporary database-free "
                "development mode (DATABASE_ENABLED=false). SQLAlchemy models and "
                "Alembic migrations are preserved for future use."
            ),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    session = None
    try:
        session_factory = get_session_factory()
        session = session_factory()
        connected, error_type = check_database_connection(session)
    except Exception as exc:
        connected, error_type = False, exc.__class__.__name__
    finally:
        if session is not None:
            session.close()

    if not connected:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {
            "status": "unhealthy",
            "connected": False,
            "database_mode": "postgresql",
            "error": error_type or "DatabaseConnectionError",
            "message": "Unable to reach the configured PostgreSQL database.",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    return {
        "status": "healthy",
        "connected": True,
        "database_mode": "postgresql",
        "error": None,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
