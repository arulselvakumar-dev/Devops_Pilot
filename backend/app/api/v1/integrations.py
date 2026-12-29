from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, get_db, require_csrf
from app.models.user import User
from app.schemas.integration import IntegrationCreate, IntegrationResponse
from app.services.integration_service import (
    create_integration,
    delete_integration,
    get_integration,
    list_integrations,
)

router = APIRouter(prefix="/integrations", tags=["Integrations"])


@router.get(
    "",
    response_model=list[IntegrationResponse],
    summary="List saved non-secret integration configurations",
)
def list_user_integrations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[IntegrationResponse]:
    records = list_integrations(db, current_user.id)
    return [IntegrationResponse.model_validate(item) for item in records]


@router.post(
    "",
    response_model=IntegrationResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
    summary="Save non-secret integration configuration metadata",
)
def save_user_integration(
    payload: IntegrationCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> IntegrationResponse:
    record = create_integration(db, current_user.id, payload)
    return IntegrationResponse.model_validate(record)


@router.get(
    "/{integration_id}",
    response_model=IntegrationResponse,
    summary="Fetch a single integration configuration by ID",
)
def get_user_integration(
    integration_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> IntegrationResponse:
    record = get_integration(db, current_user.id, integration_id)
    return IntegrationResponse.model_validate(record)


@router.delete(
    "/{integration_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_csrf)],
    summary="Delete an integration configuration by ID",
)
def delete_user_integration(
    integration_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    delete_integration(db, current_user.id, integration_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
