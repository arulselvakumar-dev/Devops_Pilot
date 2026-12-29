from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.utils.validators import validate_credential_reference, validate_endpoint_url

IntegrationType = Literal[
    "jenkins",
    "docker",
    "aws",
    "github",
    "prometheus",
    "grafana",
]


class IntegrationCreate(BaseModel):
    integration_type: IntegrationType
    connection_name: str = Field(..., min_length=2, max_length=120)
    endpoint_url: str | None = Field(default=None, max_length=512)
    credential_reference: str | None = Field(default=None, max_length=120)

    @field_validator("connection_name")
    @classmethod
    def clean_connection_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Connection name must be at least 2 characters.")
        return cleaned

    @field_validator("endpoint_url")
    @classmethod
    def check_endpoint_url(cls, value: str | None) -> str | None:
        return validate_endpoint_url(value)

    @field_validator("credential_reference")
    @classmethod
    def check_credential_reference(cls, value: str | None) -> str | None:
        return validate_credential_reference(value)


class IntegrationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    integration_type: IntegrationType
    connection_name: str
    endpoint_url: str | None
    credential_reference: str | None
    connection_status: str
    created_at: datetime
    updated_at: datetime
