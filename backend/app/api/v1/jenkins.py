from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, field_validator

from app.core.config import Settings, get_settings
from app.core.dependencies import require_operator_actor
from app.integrations.jenkins.client import JenkinsClient, JenkinsError
from app.storage.runtime_store import RuntimeStore, get_runtime_store
from app.utils.validators import validate_endpoint_url

router = APIRouter(prefix="/jenkins", tags=["Jenkins"])


class JenkinsConfigRequest(BaseModel):
    url: str = Field(..., min_length=1, max_length=512)
    username: str = Field(default="", max_length=120)
    api_token: str | None = Field(default=None, max_length=512)
    clear_token: bool = False

    @field_validator("url")
    @classmethod
    def check_url(cls, value: str) -> str:
        validated = validate_endpoint_url(value)
        if not validated:
            raise ValueError("A valid Jenkins HTTP/HTTPS URL is required.")
        return validated


class JenkinsBuildTriggerRequest(BaseModel):
    parameters: dict[str, str] | None = None


def _build_client(store: RuntimeStore, settings: Settings) -> JenkinsClient:
    cfg = store.get_config("jenkins")
    return JenkinsClient(
        base_url=cfg.url,
        username=cfg.username,
        api_token=cfg.get_secret(),
        timeout=settings.INTEGRATION_HTTP_TIMEOUT_SECONDS,
    )


@router.get("/config", summary="Get sanitized Jenkins configuration (token never returned)")
def get_jenkins_config(
    store: RuntimeStore = Depends(get_runtime_store),
    settings: Settings = Depends(get_settings),
    _actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    return {
        "config": store.get_config("jenkins").to_public_dict(),
        "storage": store.storage_metadata(settings.DATABASE_ENABLED),
    }


@router.put("/config", summary="Configure Jenkins URL, username, and backend-only API token")
def save_jenkins_config(
    payload: JenkinsConfigRequest,
    store: RuntimeStore = Depends(get_runtime_store),
    actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    updated = store.update_config(
        "jenkins",
        url=payload.url,
        username=payload.username,
        secret=payload.api_token,
        clear_secret=payload.clear_token,
    )
    store.record_activity(
        activity_type="jenkins.configured",
        description=f"Updated Jenkins configuration ({payload.url}).",
        status="success",
        actor=actor,
    )
    return {"config": updated}


@router.post("/test", summary="Test live connectivity to Jenkins REST API")
async def test_jenkins_connection(
    store: RuntimeStore = Depends(get_runtime_store),
    settings: Settings = Depends(get_settings),
    actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    client = _build_client(store, settings)
    try:
        info = await client.test_connection()
        store.set_connection_status("jenkins", "connected", None)
        store.record_activity(
            activity_type="jenkins.test",
            description="Jenkins connection test succeeded.",
            status="success",
            actor=actor,
        )
        return info
    except JenkinsError as exc:
        store.set_connection_status("jenkins", "disconnected", exc.message)
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.get("/jobs", summary="List available Jenkins jobs")
async def list_jenkins_jobs(
    store: RuntimeStore = Depends(get_runtime_store),
    settings: Settings = Depends(get_settings),
    _actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    client = _build_client(store, settings)
    try:
        jobs = await client.list_jobs()
        store.set_connection_status("jenkins", "connected", None)
        return {"jobs": jobs, "count": len(jobs)}
    except JenkinsError as exc:
        store.set_connection_status("jenkins", "disconnected", exc.message)
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.get("/jobs/{job_name:path}/builds/{build_number}/console", summary="Retrieve Jenkins build console logs")
async def get_jenkins_console(
    job_name: str,
    build_number: int,
    start: int = Query(default=0, ge=0),
    store: RuntimeStore = Depends(get_runtime_store),
    settings: Settings = Depends(get_settings),
    _actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    client = _build_client(store, settings)
    try:
        return await client.get_console_output(job_name, build_number, start=start)
    except JenkinsError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.get("/jobs/{job_name:path}/builds/{build_number}", summary="Fetch Jenkins build details & stages")
async def get_jenkins_build(
    job_name: str,
    build_number: int,
    store: RuntimeStore = Depends(get_runtime_store),
    settings: Settings = Depends(get_settings),
    _actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    client = _build_client(store, settings)
    try:
        return await client.get_build_details(job_name, build_number)
    except JenkinsError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.post("/jobs/{job_name:path}/build", summary="Trigger a Jenkins job (with optional parameters)")
async def trigger_jenkins_build(
    job_name: str,
    payload: JenkinsBuildTriggerRequest | None = None,
    store: RuntimeStore = Depends(get_runtime_store),
    settings: Settings = Depends(get_settings),
    actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    client = _build_client(store, settings)
    params = payload.parameters if payload else None
    try:
        result = await client.trigger_build(job_name, parameters=params)
        store.record_activity(
            activity_type="jenkins.build_triggered",
            description=f"Triggered Jenkins build for job '{job_name}'.",
            status="success",
            actor=actor,
        )
        return result
    except JenkinsError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.get("/jobs/{job_name:path}", summary="Fetch Jenkins job details, parameters, and recent builds")
async def get_jenkins_job(
    job_name: str,
    store: RuntimeStore = Depends(get_runtime_store),
    settings: Settings = Depends(get_settings),
    _actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    client = _build_client(store, settings)
    try:
        return await client.get_job_details(job_name)
    except JenkinsError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.get("/queue/{queue_id}", summary="Poll a Jenkins queue item until build starts")
async def poll_jenkins_queue(
    queue_id: str,
    max_attempts: int = Query(default=5, ge=1, le=15),
    store: RuntimeStore = Depends(get_runtime_store),
    settings: Settings = Depends(get_settings),
    _actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    client = _build_client(store, settings)
    try:
        return await client.poll_queue_item(queue_id, max_attempts=max_attempts, interval_seconds=1.0)
    except JenkinsError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
