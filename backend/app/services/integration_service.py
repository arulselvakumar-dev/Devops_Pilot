from __future__ import annotations

import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.integration import Integration
from app.schemas.integration import IntegrationCreate
from app.services.auth_service import record_activity


def list_integrations(db: Session, user_id: uuid.UUID) -> list[Integration]:
    """List integration configuration records owned by the authenticated user."""
    stmt = (
        select(Integration)
        .where(Integration.user_id == user_id)
        .order_by(Integration.created_at.desc())
    )
    return list(db.scalars(stmt).all())


def get_integration(
    db: Session, user_id: uuid.UUID, integration_id: uuid.UUID
) -> Integration:
    """Fetch a single integration record scoped to the authenticated user."""
    stmt = select(Integration).where(
        Integration.id == integration_id,
        Integration.user_id == user_id,
    )
    integration = db.scalar(stmt)
    if integration is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Integration configuration not found.",
        )
    return integration


def create_integration(
    db: Session, user_id: uuid.UUID, payload: IntegrationCreate
) -> Integration:
    """Save non-secret integration metadata without performing external connections."""
    existing = db.scalar(
        select(Integration).where(
            Integration.user_id == user_id,
            Integration.integration_type == payload.integration_type,
        )
    )
    if existing is not None:
        existing.connection_name = payload.connection_name
        existing.endpoint_url = payload.endpoint_url
        existing.credential_reference = payload.credential_reference
        # Phase 1 never simulates live connectivity.
        existing.connection_status = "not_connected"
        record_activity(
            db,
            user_id=user_id,
            activity_type="integration.updated",
            description=(
                f"Updated non-secret configuration for {payload.integration_type} "
                f"('{payload.connection_name}')."
            ),
            status_value="success",
        )
        db.commit()
        db.refresh(existing)
        return existing

    integration = Integration(
        user_id=user_id,
        integration_type=payload.integration_type,
        connection_name=payload.connection_name,
        endpoint_url=payload.endpoint_url,
        credential_reference=payload.credential_reference,
        connection_status="not_connected",
    )
    db.add(integration)
    db.flush()
    record_activity(
        db,
        user_id=user_id,
        activity_type="integration.configured",
        description=(
            f"Saved non-secret configuration for {payload.integration_type} "
            f"('{payload.connection_name}')."
        ),
        status_value="success",
    )
    db.commit()
    db.refresh(integration)
    return integration


def delete_integration(
    db: Session, user_id: uuid.UUID, integration_id: uuid.UUID
) -> None:
    """Delete an integration configuration record owned by the authenticated user."""
    integration = get_integration(db, user_id, integration_id)
    integration_type = integration.integration_type
    connection_name = integration.connection_name
    db.delete(integration)
    record_activity(
        db,
        user_id=user_id,
        activity_type="integration.deleted",
        description=(
            f"Removed configuration for {integration_type} ('{connection_name}')."
        ),
        status_value="success",
    )
    db.commit()
