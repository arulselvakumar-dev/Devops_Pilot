from __future__ import annotations

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.dependencies import get_current_user, get_db, require_csrf
from app.core.security import create_access_token, generate_csrf_token
from app.models.user import User
from app.schemas.auth import (
    AuthResponse,
    LoginRequest,
    MessageResponse,
    RegisterRequest,
    RegistrationStatusResponse,
)
from app.schemas.user import UserPublic
from app.services.auth_service import (
    authenticate_user,
    get_registration_policy,
    is_registration_open,
    record_activity,
    register_owner,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _set_auth_cookies(
    response: Response, token: str, settings: Settings
) -> None:
    """Attach HttpOnly JWT access cookie and readable CSRF double-submit cookie."""
    max_age = settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60
    csrf_token = generate_csrf_token()

    response.set_cookie(
        key=settings.AUTH_COOKIE_NAME,
        value=token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=max_age,
        path="/",
    )
    response.set_cookie(
        key=settings.CSRF_COOKIE_NAME,
        value=csrf_token,
        httponly=False,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=max_age,
        path="/",
    )


def _clear_auth_cookies(response: Response, settings: Settings) -> None:
    """Remove authentication and CSRF cookies."""
    response.delete_cookie(key=settings.AUTH_COOKIE_NAME, path="/")
    response.delete_cookie(key=settings.CSRF_COOKIE_NAME, path="/")


@router.get(
    "/registration-status",
    response_model=RegistrationStatusResponse,
    summary="Check whether registration is open and return active policy",
)
def registration_status(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> RegistrationStatusResponse:
    return RegistrationStatusResponse(
        registration_open=is_registration_open(db, settings),
        policy=get_registration_policy(settings),
    )


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register an account according to the active registration policy",
)
def register(
    payload: RegisterRequest,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthResponse:
    user = register_owner(db, payload, settings)
    token, expires_at = create_access_token(
        subject=str(user.id),
        username=user.username,
        settings=settings,
    )
    _set_auth_cookies(response, token, settings)
    message = (
        "Account created successfully."
        if settings.ALLOW_PUBLIC_REGISTRATION
        else "Owner account created successfully."
    )
    return AuthResponse(
        user=UserPublic.model_validate(user),
        message=message,
        expires_at=expires_at,
    )


@router.post(
    "/login",
    response_model=AuthResponse,
    summary="Authenticate and issue an HttpOnly JWT cookie",
)
def login(
    payload: LoginRequest,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthResponse:
    user = authenticate_user(db, payload)
    token, expires_at = create_access_token(
        subject=str(user.id),
        username=user.username,
        settings=settings,
    )
    _set_auth_cookies(response, token, settings)
    return AuthResponse(
        user=UserPublic.model_validate(user),
        message="Signed in successfully.",
        expires_at=expires_at,
    )


@router.post(
    "/logout",
    response_model=MessageResponse,
    dependencies=[Depends(require_csrf)],
    summary="Log out and clear authentication cookies",
)
def logout(
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> MessageResponse:
    record_activity(
        db,
        user_id=current_user.id,
        activity_type="auth.logout",
        description=f"User '{current_user.username}' signed out.",
        status_value="success",
    )
    db.commit()
    _clear_auth_cookies(response, settings)
    return MessageResponse(message="Signed out successfully.")


@router.get(
    "/me",
    response_model=UserPublic,
    summary="Return the currently authenticated user profile",
)
def get_me(current_user: User = Depends(get_current_user)) -> UserPublic:
    return UserPublic.model_validate(current_user)
