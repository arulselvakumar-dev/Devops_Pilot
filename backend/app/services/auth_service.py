from __future__ import annotations

import logging
import uuid

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import hash_password, password_needs_rehash, verify_password
from app.models.activity import Activity
from app.models.user import User
from app.schemas.auth import LoginRequest, RegisterRequest

logger = logging.getLogger(__name__)


def record_activity(
    db: Session,
    *,
    user_id: uuid.UUID,
    activity_type: str,
    description: str,
    status_value: str = "success",
) -> Activity:
    """Append an audit/activity record to the current transaction."""
    activity = Activity(
        user_id=user_id,
        activity_type=activity_type,
        description=description[:500],
        status=status_value,
    )
    db.add(activity)
    return activity


def get_registration_policy(settings: Settings) -> str:
    """Return active registration policy identifier."""
    return "open" if settings.ALLOW_PUBLIC_REGISTRATION else "single_owner"


def is_registration_open(db: Session, settings: Settings) -> bool:
    """Return True when public registration is enabled or single-owner setup has zero users."""
    if settings.ALLOW_PUBLIC_REGISTRATION:
        return True
    if not settings.ALLOW_INITIAL_OWNER_REGISTRATION:
        return False
    user_count = db.scalar(select(func.count()).select_from(User)) or 0
    return user_count == 0


def register_owner(db: Session, payload: RegisterRequest, settings: Settings) -> User:
    """Register a user account under either open public or single-owner policy."""
    if not settings.ALLOW_PUBLIC_REGISTRATION:
        if not settings.ALLOW_INITIAL_OWNER_REGISTRATION:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Registration is disabled by server policy.",
            )

        existing_count = db.scalar(select(func.count()).select_from(User)) or 0
        if existing_count > 0:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    "Registration is closed. DevOpsPilot operates under a single-owner "
                    "registration policy and an owner account already exists."
                ),
            )

    duplicate = db.scalar(
        select(User).where(
            or_(
                func.lower(User.email) == payload.email.lower(),
                func.lower(User.username) == payload.username.lower(),
            )
        )
    )
    if duplicate is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with that email or username already exists.",
        )

    user = User(
        username=payload.username,
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
        is_active=True,
    )
    db.add(user)
    activity_type = (
        "auth.user_registered"
        if settings.ALLOW_PUBLIC_REGISTRATION
        else "auth.owner_registered"
    )
    description = (
        f"User account '{user.username}' registered."
        if settings.ALLOW_PUBLIC_REGISTRATION
        else f"Initial owner account '{user.username}' registered."
    )
    try:
        db.flush()
        record_activity(
            db,
            user_id=user.id,
            activity_type=activity_type,
            description=description,
            status_value="success",
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with that email or username already exists.",
        )

    db.refresh(user)
    logger.info("User account registered username=%s policy=%s", user.username, get_registration_policy(settings))
    return user


def authenticate_user(db: Session, payload: LoginRequest) -> User:
    """Validate login credentials with Argon2 verification and activity logging."""
    user = db.scalar(select(User).where(func.lower(User.email) == payload.email.lower()))
    if user is None or not verify_password(payload.password, user.password_hash):
        if user is not None:
            record_activity(
                db,
                user_id=user.id,
                activity_type="auth.login_failed",
                description="Failed sign-in attempt due to invalid credentials.",
                status_value="failed",
            )
            db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account is inactive.",
        )

    if password_needs_rehash(user.password_hash):
        user.password_hash = hash_password(payload.password)

    record_activity(
        db,
        user_id=user.id,
        activity_type="auth.login_succeeded",
        description=f"User '{user.username}' signed in.",
        status_value="success",
    )
    db.commit()
    db.refresh(user)
    return user
