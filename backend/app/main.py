from __future__ import annotations

import logging
import time
import uuid

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from app.api.v1 import (
    auth,
    aws,
    commands,
    dashboard,
    deployments,
    docker,
    github,
    health,
    integrations,
    jenkins,
    logs,
    monitoring,
    runtime,
    troubleshooting,
)
from app.core.config import Settings, get_settings
from app.middleware.rate_limit import RateLimitMiddleware
from app.storage.runtime_store import RuntimeStore, get_runtime_store
from app.utils.logging import configure_logging

logger = logging.getLogger(__name__)


def _request_id(request: Request) -> str:
    return getattr(request.state, "request_id", None) or str(uuid.uuid4())


def _error_payload(
    *,
    detail: object,
    error_code: str,
    request_id: str,
) -> dict[str, object]:
    return {
        "detail": detail,
        "error_code": error_code,
        "request_id": request_id,
    }


def _apply_security_headers(response: JSONResponse, request_id: str) -> JSONResponse:
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


def create_app(settings: Settings | None = None) -> FastAPI:
    """Application factory for the DevOpsPilot FastAPI modular monolith."""
    cfg = settings or get_settings()
    configure_logging(cfg.LOG_LEVEL)

    if cfg.DATABASE_ENABLED:
        logger.info("Starting %s in PostgreSQL mode (env=%s)", cfg.APP_NAME, cfg.APP_ENV)
    else:
        logger.warning(
            "Starting %s in database-free development mode (DATABASE_ENABLED=false). "
            "In-memory runtime storage resets on restart; SQLAlchemy/Alembic remain preserved.",
            cfg.APP_NAME,
        )

    app = FastAPI(
        title=f"{cfg.APP_NAME} API",
        description=(
            "Centralized DevOps automation and monitoring control plane API "
            "(Jenkins, Docker + Allowlisted CLI, AWS EC2/ECR, Prometheus, Grafana, "
            "Alertmanager, Loki, Deployment Orchestration & Troubleshooting)."
        ),
        version="1.0.0",
        debug=cfg.APP_DEBUG,
        docs_url="/docs",
        redoc_url="/redoc",
    )

    app.add_middleware(
        RateLimitMiddleware,
        requests_per_minute=cfg.RATE_LIMIT_PER_MINUTE,
        enabled=cfg.RATE_LIMIT_ENABLED,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-CSRF-Token", "X-Request-ID"],
        expose_headers=["X-Request-ID"],
    )

    @app.middleware("http")
    async def security_logging_and_correlation(request: Request, call_next):
        req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        request.state.request_id = req_id
        start = time.monotonic()
        response = await call_next(request)
        duration_ms = round((time.monotonic() - start) * 1000, 1)
        response.headers["X-Request-ID"] = req_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        logger.info(
            "request_id=%s method=%s path=%s status=%s duration_ms=%s",
            req_id,
            request.method,
            request.url.path,
            response.status_code,
            duration_ms,
        )
        return response

    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException):
        req_id = _request_id(request)
        code = (
            "database_unavailable"
            if exc.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
            else "unauthorized"
            if exc.status_code == status.HTTP_401_UNAUTHORIZED
            else "forbidden"
            if exc.status_code == status.HTTP_403_FORBIDDEN
            else "not_found"
            if exc.status_code == status.HTTP_404_NOT_FOUND
            else "conflict"
            if exc.status_code == status.HTTP_409_CONFLICT
            else "http_error"
        )
        response = JSONResponse(
            status_code=exc.status_code,
            content=_error_payload(detail=exc.detail, error_code=code, request_id=req_id),
        )
        return _apply_security_headers(response, req_id)

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        req_id = _request_id(request)
        sanitized_errors = [
            {
                "loc": list(err.get("loc", ())),
                "msg": err.get("msg", "Invalid value."),
                "type": err.get("type", "value_error"),
            }
            for err in exc.errors()
        ]
        response = JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content=_error_payload(
                detail=sanitized_errors,
                error_code="validation_error",
                request_id=req_id,
            ),
        )
        return _apply_security_headers(response, req_id)

    @app.exception_handler(SQLAlchemyError)
    async def database_exception_handler(request: Request, exc: SQLAlchemyError):
        req_id = _request_id(request)
        logger.warning(
            "Database error request_id=%s method=%s path=%s error_type=%s",
            req_id,
            request.method,
            request.url.path,
            exc.__class__.__name__,
        )
        response = JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=_error_payload(
                detail=(
                    "PostgreSQL database is currently unavailable. This endpoint "
                    "requires a running PostgreSQL database."
                ),
                error_code="database_unavailable",
                request_id=req_id,
            ),
        )
        return _apply_security_headers(response, req_id)

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        req_id = _request_id(request)
        logger.exception(
            "Unhandled error request_id=%s method=%s path=%s",
            req_id,
            request.method,
            request.url.path,
        )
        response = JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_error_payload(
                detail="An internal server error occurred.",
                error_code="internal_error",
                request_id=req_id,
            ),
        )
        return _apply_security_headers(response, req_id)

    if settings is not None:
        store = RuntimeStore(cfg)
        app.dependency_overrides[get_settings] = lambda: cfg
        app.dependency_overrides[get_runtime_store] = lambda: store

    prefix = cfg.API_V1_PREFIX
    app.include_router(health.router, prefix=prefix)
    app.include_router(runtime.router, prefix=prefix)
    app.include_router(auth.router, prefix=prefix)
    app.include_router(dashboard.router, prefix=prefix)
    app.include_router(integrations.router, prefix=prefix)
    app.include_router(jenkins.router, prefix=prefix)
    app.include_router(github.router, prefix=prefix)
    app.include_router(docker.router, prefix=prefix)
    app.include_router(commands.router, prefix=prefix)
    app.include_router(aws.router, prefix=prefix)
    app.include_router(monitoring.router, prefix=prefix)
    app.include_router(logs.router, prefix=prefix)
    app.include_router(deployments.router, prefix=prefix)
    app.include_router(troubleshooting.router, prefix=prefix)

    @app.get("/", tags=["Root"])
    def root() -> dict[str, object]:
        return {
            "service": cfg.APP_NAME,
            "version": "1.0.0",
            "database_mode": cfg.database_mode,
            "docs": "/docs",
            "health": f"{prefix}/health",
        }

    return app


app = create_app()
