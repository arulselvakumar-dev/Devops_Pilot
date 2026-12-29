from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class MetricAvailability(BaseModel):
    value: int | None
    status: str
    label: str
    reason: str
    planned_phase: str


class IntegrationSummaryItem(BaseModel):
    integration_type: str
    display_name: str
    configured: bool
    connection_status: str
    endpoint_url: str | None
    planned_phase: str


class DashboardOverviewResponse(BaseModel):
    generated_at: datetime
    backend_status: str
    database_status: str
    total_configured_integrations: int
    total_deployments: MetricAvailability
    successful_deployments: MetricAvailability
    failed_deployments: MetricAvailability
    running_containers: MetricAvailability
    jenkins_status: MetricAvailability
    aws_connection_status: MetricAvailability
    monitoring_status: MetricAvailability
    integrations: list[IntegrationSummaryItem]


class ActivityResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    activity_type: str
    description: str
    status: str
    created_at: datetime
