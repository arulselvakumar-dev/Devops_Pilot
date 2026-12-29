from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.connection import check_database_connection
from app.models.activity import Activity
from app.models.integration import Integration
from app.schemas.dashboard import (
    DashboardOverviewResponse,
    IntegrationSummaryItem,
    MetricAvailability,
)

INTEGRATION_CATALOG: tuple[tuple[str, str, str], ...] = (
    ("jenkins", "Jenkins", "Phase 2"),
    ("docker", "Docker", "Phase 3"),
    ("aws", "AWS", "Phase 4"),
    ("github", "GitHub", "Phase 2"),
    ("prometheus", "Prometheus", "Phase 5"),
    ("grafana", "Grafana", "Phase 5"),
)


def get_dashboard_overview(
    db: Session, user_id: uuid.UUID
) -> DashboardOverviewResponse:
    """Build honest dashboard overview strictly from real database state."""
    db_ok, _ = check_database_connection(db)

    configured_records = list(
        db.scalars(select(Integration).where(Integration.user_id == user_id)).all()
    )
    by_type = {record.integration_type: record for record in configured_records}

    integration_items: list[IntegrationSummaryItem] = []
    for key, display_name, phase in INTEGRATION_CATALOG:
        record = by_type.get(key)
        integration_items.append(
            IntegrationSummaryItem(
                integration_type=key,
                display_name=display_name,
                configured=record is not None,
                connection_status=record.connection_status if record else "not_connected",
                endpoint_url=record.endpoint_url if record else None,
                planned_phase=phase,
            )
        )

    def _unavailable(label: str, reason: str, phase: str) -> MetricAvailability:
        return MetricAvailability(
            value=None,
            status="data_unavailable",
            label=label,
            reason=reason,
            planned_phase=phase,
        )

    def _not_connected(label: str, reason: str, phase: str) -> MetricAvailability:
        return MetricAvailability(
            value=None,
            status="not_connected",
            label=label,
            reason=reason,
            planned_phase=phase,
        )

    return DashboardOverviewResponse(
        generated_at=datetime.now(timezone.utc),
        backend_status="healthy",
        database_status="healthy" if db_ok else "unhealthy",
        total_configured_integrations=len(configured_records),
        total_deployments=_unavailable(
            "Data Unavailable",
            "Deployment orchestration and history tracking are scheduled for Phase 6.",
            "Phase 6",
        ),
        successful_deployments=_unavailable(
            "Data Unavailable",
            "No deployment pipeline has been executed yet. Scheduled for Phase 6.",
            "Phase 6",
        ),
        failed_deployments=_unavailable(
            "Data Unavailable",
            "No deployment pipeline has been executed yet. Scheduled for Phase 6.",
            "Phase 6",
        ),
        running_containers=_not_connected(
            "Not Connected",
            "Docker Engine API integration is scheduled for Phase 3.",
            "Phase 3",
        ),
        jenkins_status=_not_connected(
            "Not Connected",
            "Jenkins REST API integration is scheduled for Phase 2.",
            "Phase 2",
        ),
        aws_connection_status=_not_connected(
            "Not Connected",
            "AWS Boto3 (EC2 & ECR) integration is scheduled for Phase 4.",
            "Phase 4",
        ),
        monitoring_status=_not_connected(
            "Not Connected",
            "Prometheus, Alertmanager, Grafana, and Loki integrations are scheduled for Phase 5.",
            "Phase 5",
        ),
        integrations=integration_items,
    )


def get_recent_activities(
    db: Session, user_id: uuid.UUID, limit: int = 20
) -> list[Activity]:
    """Return real persisted activity records ordered newest first."""
    bounded_limit = max(1, min(limit, 100))
    stmt = (
        select(Activity)
        .where(Activity.user_id == user_id)
        .order_by(Activity.created_at.desc())
        .limit(bounded_limit)
    )
    return list(db.scalars(stmt).all())
