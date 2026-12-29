from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, get_db
from app.models.user import User
from app.schemas.dashboard import ActivityResponse, DashboardOverviewResponse
from app.services.dashboard_service import get_dashboard_overview, get_recent_activities

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get(
    "/overview",
    response_model=DashboardOverviewResponse,
    summary="Return real dashboard health and integration availability status",
)
def dashboard_overview(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DashboardOverviewResponse:
    return get_dashboard_overview(db, current_user.id)


@router.get(
    "/activities",
    response_model=list[ActivityResponse],
    summary="Return recent real activity records for the current user",
)
def dashboard_activities(
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ActivityResponse]:
    activities = get_recent_activities(db, current_user.id, limit=limit)
    return [ActivityResponse.model_validate(item) for item in activities]
