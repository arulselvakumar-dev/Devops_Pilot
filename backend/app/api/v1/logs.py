from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, field_validator

from app.core.config import Settings, get_settings
from app.core.dependencies import require_operator_actor
from app.integrations.loki.client import LokiClient, LokiError
from app.storage.runtime_store import RuntimeStore, get_runtime_store
from app.utils.validators import validate_endpoint_url

router = APIRouter(prefix="/logs", tags=["Centralized Logs (Grafana Loki)"])


class LokiConfigRequest(BaseModel):
    url: str = Field(..., min_length=1, max_length=512)

    @field_validator("url")
    @classmethod
    def check_url(cls, value: str) -> str:
        validated = validate_endpoint_url(value)
        if not validated:
            raise ValueError("A valid Loki HTTP/HTTPS URL is required.")
        return validated


@router.get("/config", summary="Get sanitized Loki configuration")
def get_loki_config(
    store: RuntimeStore = Depends(get_runtime_store),
    _actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    return {"config": store.get_config("loki").to_public_dict()}


@router.put("/config", summary="Configure Grafana Loki HTTP API URL")
def save_loki_config(
    payload: LokiConfigRequest,
    store: RuntimeStore = Depends(get_runtime_store),
    actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    updated = store.update_config("loki", url=payload.url)
    store.record_activity(
        activity_type="loki.configured",
        description=f"Updated Loki URL ({payload.url}).",
        status="success",
        actor=actor,
    )
    return {"config": updated}


@router.post("/test", summary="Test Loki readiness endpoint")
async def test_loki(
    store: RuntimeStore = Depends(get_runtime_store),
    settings: Settings = Depends(get_settings),
) -> dict[str, object]:
    cfg = store.get_config("loki")
    client = LokiClient(cfg.url, timeout=settings.INTEGRATION_HTTP_TIMEOUT_SECONDS)
    try:
        res = await client.test_connection()
        store.set_connection_status("loki", "connected", None)
        return res
    except LokiError as exc:
        store.set_connection_status("loki", "disconnected", exc.message)
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.get("/labels/{label}", summary="Discover Loki label values")
async def list_labels(
    label: str,
    store: RuntimeStore = Depends(get_runtime_store),
    settings: Settings = Depends(get_settings),
    _actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    cfg = store.get_config("loki")
    client = LokiClient(cfg.url, timeout=settings.INTEGRATION_HTTP_TIMEOUT_SECONDS)
    values = await client.list_label_values(label)
    return {"label": label, "values": values}


@router.get("/query", summary="Run bounded LogQL query against Grafana Loki")
async def query_logs(
    logql: str = Query(..., min_length=2, max_length=500),
    minutes: int = Query(default=60, ge=1, le=1440),
    limit: int = Query(default=100, ge=1, le=500),
    store: RuntimeStore = Depends(get_runtime_store),
    settings: Settings = Depends(get_settings),
    _actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    cfg = store.get_config("loki")
    client = LokiClient(cfg.url, timeout=settings.INTEGRATION_HTTP_TIMEOUT_SECONDS)
    try:
        entries = await client.query_logs(logql=logql, minutes=minutes, limit=limit)
        store.set_connection_status("loki", "connected", None)
        return {"entries": entries, "count": len(entries)}
    except LokiError as exc:
        store.set_connection_status("loki", "disconnected", exc.message)
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
