from __future__ import annotations

import uuid
from collections.abc import Generator

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import decode_access_token, verify_csrf_tokens
from app.database.connection import get_session_factory
from app.models.user import User

SAFE_HTTP_METHODS = {"GET", "HEAD", "OPTIONS"}


def get_db(
    settings: Settings = Depends(get_settings),
) -> Generator[Session, None, None]:
    """Yield a scoped SQLAlchemy database session when PostgreSQL is enabled."""
    if not settings.DATABASE_ENABLED:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "PostgreSQL database integration is currently postponed "
                "(DATABASE_ENABLED=false). This endpoint requires a configured "
                "PostgreSQL database."
            ),
        )
    session_factory = get_session_factory()
    db = session_factory()
    try:
        yield db
    finally:
        db.close()


def _extract_access_token(request: Request, settings: Settings) -> str | None:
    """Read JWT access token from the HttpOnly cookie."""
    return request.cookies.get(settings.AUTH_COOKIE_NAME)


def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> User:
    """Authenticate the current user from the HttpOnly JWT cookie."""
    token = _extract_access_token(request, settings)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )

    try:
        payload = decode_access_token(token, settings)
        user_id = uuid.UUID(str(payload.get("sub")))
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
        )

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication account is inactive or unavailable.",
        )
    return user


def require_csrf(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> None:
    """Enforce double-submit CSRF protection on cookie-authenticated mutations."""
    if request.method.upper() in SAFE_HTTP_METHODS:
        return

    cookie_token = request.cookies.get(settings.CSRF_COOKIE_NAME)
    header_token = request.headers.get("X-CSRF-Token")
    if not verify_csrf_tokens(cookie_token, header_token):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF validation failed. Refresh the page and retry.",
        )


def require_operator_actor(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> str:
    """Return authenticated username when DB/auth is enforced, else local dev actor.

    Production and PostgreSQL-enabled environments strictly require a valid JWT
    (and CSRF token on mutating requests).
    """
    enforce_auth = settings.DATABASE_ENABLED or settings.APP_ENV == "production"
    if not enforce_auth:
        return "local-dev-operator"

    if request.method.upper() not in SAFE_HTTP_METHODS:
        require_csrf(request, settings)

    token = _extract_access_token(request, settings)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required for privileged operations.",
        )
    try:
        payload = decode_access_token(token, settings)
        username = str(payload.get("username") or payload.get("sub") or "")
        if not username:
            raise ValueError("Missing subject")
        return username
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
        )
