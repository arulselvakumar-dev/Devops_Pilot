from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field, field_validator

from app.core.config import Settings, get_settings
from app.core.dependencies import require_operator_actor
from app.storage.runtime_store import RuntimeStore, get_runtime_store
from app.utils.validators import validate_endpoint_url

router = APIRouter(prefix="/runtime", tags=["Runtime Config (No-DB Storage)"])

ServiceKey = Literal[
    "jenkins",
    "github",
    "docker",
    "aws",
    "prometheus",
    "grafana",
    "alertmanager",
    "loki",
]


class RuntimeConfigUpdate(BaseModel):
    url: str | None = Field(default=None, max_length=512)
    username: str | None = Field(default=None, max_length=120)
    region: str | None = Field(default=None, max_length=64)
    profile: str | None = Field(default=None, max_length=120)
    # Backend-only in-memory secret — NEVER returned in responses or written to disk.
    secret: str | None = Field(default=None, max_length=512)
    clear_secret: bool = False

    @field_validator("url")
    @classmethod
    def check_url(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return value
        cleaned = value.strip()
        if cleaned.startswith(("unix://", "npipe://")):
            return cleaned
        return validate_endpoint_url(cleaned)


@router.get("/storage", summary="Inspect active storage mode and persistence status")
def get_storage_status(
    settings: Settings = Depends(get_settings),
    store: RuntimeStore = Depends(get_runtime_store),
) -> dict[str, object]:
    return store.storage_metadata(database_enabled=settings.DATABASE_ENABLED)


@router.get("/configs", summary="List sanitized integration runtime configs (no secrets)")
def list_configs(
    settings: Settings = Depends(get_settings),
    store: RuntimeStore = Depends(get_runtime_store),
    _actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    return {
        "storage": store.storage_metadata(database_enabled=settings.DATABASE_ENABLED),
        "configs": store.list_public_configs(),
    }


@router.put("/configs/{service}", summary="Update runtime integration config in backend memory")
def update_service_config(
    service: ServiceKey,
    payload: RuntimeConfigUpdate,
    actor: str = Depends(require_operator_actor),
    store: RuntimeStore = Depends(get_runtime_store),
) -> dict[str, object]:
    updated = store.update_config(
        service,
        url=payload.url,
        username=payload.username,
        region=payload.region,
        profile=payload.profile,
        secret=payload.secret,
        clear_secret=payload.clear_secret,
    )
    store.record_activity(
        activity_type=f"config.{service}.updated",
        description=f"Updated runtime configuration for {service}.",
        status="success",
        actor=actor,
    )
    return updated


@router.get("/activities", summary="List recent runtime activity / audit entries")
def list_runtime_activities(
    limit: int = Query(default=30, ge=1, le=200),
    store: RuntimeStore = Depends(get_runtime_store),
    settings: Settings = Depends(get_settings),
    _actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    return {
        "storage": store.storage_metadata(database_enabled=settings.DATABASE_ENABLED),
        "activities": store.list_activities(limit=limit),
    }
