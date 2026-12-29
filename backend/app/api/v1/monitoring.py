from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, field_validator

from app.core.config import Settings, get_settings
from app.core.dependencies import require_operator_actor
from app.integrations.alertmanager.client import AlertmanagerClient, AlertmanagerError
from app.integrations.grafana.client import GrafanaClient, GrafanaError
from app.integrations.prometheus.client import METRIC_QUERIES, PrometheusClient, PrometheusError
from app.storage.runtime_store import RuntimeStore, get_runtime_store
from app.utils.validators import validate_endpoint_url

router = APIRouter(prefix="/monitoring", tags=["Monitoring (Prometheus, Grafana, Alertmanager)"])


class UrlConfigRequest(BaseModel):
    url: str = Field(..., min_length=1, max_length=512)
    token: str | None = Field(default=None, max_length=512)
    clear_token: bool = False

    @field_validator("url")
    @classmethod
    def check_url(cls, value: str) -> str:
        validated = validate_endpoint_url(value)
        if not validated:
            raise ValueError("A valid HTTP/HTTPS URL is required.")
        return validated


@router.get("/configs", summary="Get sanitized Prometheus, Grafana, and Alertmanager configs")
def get_monitoring_configs(
    store: RuntimeStore = Depends(get_runtime_store),
    _actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    return {
        "prometheus": store.get_config("prometheus").to_public_dict(),
        "grafana": store.get_config("grafana").to_public_dict(),
        "alertmanager": store.get_config("alertmanager").to_public_dict(),
    }


@router.put("/prometheus/config", summary="Configure Prometheus HTTP API URL")
def save_prometheus_config(
    payload: UrlConfigRequest,
    store: RuntimeStore = Depends(get_runtime_store),
    actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    updated = store.update_config("prometheus", url=payload.url)
    store.record_activity(
        activity_type="prometheus.configured",
        description=f"Updated Prometheus URL ({payload.url}).",
        status="success",
        actor=actor,
    )
    return {"config": updated}


@router.post("/prometheus/test", summary="Test Prometheus HTTP API connectivity")
async def test_prometheus(
    store: RuntimeStore = Depends(get_runtime_store),
    settings: Settings = Depends(get_settings),
) -> dict[str, object]:
    cfg = store.get_config("prometheus")
    client = PrometheusClient(cfg.url, timeout=settings.INTEGRATION_HTTP_TIMEOUT_SECONDS)
    try:
        res = await client.test_connection()
        store.set_connection_status("prometheus", "connected", None)
        return res
    except PrometheusError as exc:
        store.set_connection_status("prometheus", "disconnected", exc.message)
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.get("/prometheus/metrics", summary="Query live CPU, memory, disk, network, and availability metrics")
async def get_prometheus_metrics(
    store: RuntimeStore = Depends(get_runtime_store),
    settings: Settings = Depends(get_settings),
    _actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    cfg = store.get_config("prometheus")
    client = PrometheusClient(cfg.url, timeout=settings.INTEGRATION_HTTP_TIMEOUT_SECONDS)
    try:
        metrics = await client.get_summary_metrics()
        store.set_connection_status("prometheus", "connected", None)
        return {"metrics": metrics}
    except PrometheusError as exc:
        store.set_connection_status("prometheus", "disconnected", exc.message)
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.get("/prometheus/range", summary="Run historical range query for a curated metric")
async def get_prometheus_range(
    metric: str = Query(..., pattern="^(cpu_percent|memory_percent|disk_percent|instance_up|network_rx_bps|network_tx_bps)$"),
    minutes: int = Query(default=60, ge=5, le=1440),
    step: str = Query(default="60s", pattern="^[0-9]+(s|m|h)$"),
    store: RuntimeStore = Depends(get_runtime_store),
    settings: Settings = Depends(get_settings),
    _actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    cfg = store.get_config("prometheus")
    client = PrometheusClient(cfg.url, timeout=settings.INTEGRATION_HTTP_TIMEOUT_SECONDS)
    try:
        series = await client.query_range(METRIC_QUERIES[metric], minutes=minutes, step=step)
        return {"metric": metric, "minutes": minutes, "series": series}
    except PrometheusError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.put("/grafana/config", summary="Configure Grafana URL and backend-only service account token")
def save_grafana_config(
    payload: UrlConfigRequest,
    store: RuntimeStore = Depends(get_runtime_store),
    actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    updated = store.update_config(
        "grafana",
        url=payload.url,
        secret=payload.token,
        clear_secret=payload.clear_token,
    )
    store.record_activity(
        activity_type="grafana.configured",
        description=f"Updated Grafana URL ({payload.url}).",
        status="success",
        actor=actor,
    )
    return {"config": updated}


@router.post("/grafana/test", summary="Test Grafana API connectivity")
async def test_grafana(
    store: RuntimeStore = Depends(get_runtime_store),
    settings: Settings = Depends(get_settings),
) -> dict[str, object]:
    cfg = store.get_config("grafana")
    client = GrafanaClient(cfg.url, cfg.get_secret(), timeout=settings.INTEGRATION_HTTP_TIMEOUT_SECONDS)
    try:
        res = await client.test_connection()
        store.set_connection_status("grafana", "connected", None)
        return res
    except GrafanaError as exc:
        store.set_connection_status("grafana", "disconnected", exc.message)
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.get("/grafana/dashboards", summary="List dashboards discovered from Grafana")
async def list_grafana_dashboards(
    store: RuntimeStore = Depends(get_runtime_store),
    settings: Settings = Depends(get_settings),
    _actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    cfg = store.get_config("grafana")
    client = GrafanaClient(cfg.url, cfg.get_secret(), timeout=settings.INTEGRATION_HTTP_TIMEOUT_SECONDS)
    try:
        items = await client.list_dashboards()
        store.set_connection_status("grafana", "connected", None)
        return {"dashboards": items, "count": len(items)}
    except GrafanaError as exc:
        store.set_connection_status("grafana", "disconnected", exc.message)
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.put("/alertmanager/config", summary="Configure Alertmanager HTTP API URL")
def save_alertmanager_config(
    payload: UrlConfigRequest,
    store: RuntimeStore = Depends(get_runtime_store),
    actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    updated = store.update_config("alertmanager", url=payload.url)
    store.record_activity(
        activity_type="alertmanager.configured",
        description=f"Updated Alertmanager URL ({payload.url}).",
        status="success",
        actor=actor,
    )
    return {"config": updated}


@router.post("/alertmanager/test", summary="Test Alertmanager API connectivity")
async def test_alertmanager(
    store: RuntimeStore = Depends(get_runtime_store),
    settings: Settings = Depends(get_settings),
) -> dict[str, object]:
    cfg = store.get_config("alertmanager")
    client = AlertmanagerClient(cfg.url, timeout=settings.INTEGRATION_HTTP_TIMEOUT_SECONDS)
    try:
        res = await client.test_connection()
        store.set_connection_status("alertmanager", "connected", None)
        return res
    except AlertmanagerError as exc:
        store.set_connection_status("alertmanager", "disconnected", exc.message)
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.get("/alertmanager/alerts", summary="List active alerts from Alertmanager")
async def list_alerts(
    store: RuntimeStore = Depends(get_runtime_store),
    settings: Settings = Depends(get_settings),
    _actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    cfg = store.get_config("alertmanager")
    client = AlertmanagerClient(cfg.url, timeout=settings.INTEGRATION_HTTP_TIMEOUT_SECONDS)
    try:
        alerts = await client.list_alerts()
        store.set_connection_status("alertmanager", "connected", None)
        return {"alerts": alerts, "count": len(alerts)}
    except AlertmanagerError as exc:
        store.set_connection_status("alertmanager", "disconnected", exc.message)
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
