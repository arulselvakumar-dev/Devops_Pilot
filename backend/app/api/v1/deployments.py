from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, field_validator

from app.core.config import Settings, get_settings
from app.core.dependencies import require_operator_actor
from app.services.deployment_orchestrator import run_deployment_orchestration, run_rollback
from app.storage.runtime_store import RuntimeStore, get_runtime_store
from app.utils.validators import validate_endpoint_url

router = APIRouter(prefix="/deployments", tags=["Deployments"])


class DeploymentRunRequest(BaseModel):
    repository: str = Field(..., min_length=1, max_length=255)
    branch: str = Field(default="main", min_length=1, max_length=120)
    jenkins_job: str = Field(..., min_length=1, max_length=255)
    ecr_repository: str = Field(..., min_length=1, max_length=255)
    image_tag: str = Field(..., min_length=1, max_length=128)
    target_ec2_instance_id: str = Field(..., min_length=3, max_length=64)
    health_check_url: str | None = Field(default=None, max_length=512)
    confirm: bool = False

    @field_validator("health_check_url")
    @classmethod
    def check_health_url(cls, value: str | None) -> str | None:
        return validate_endpoint_url(value)


class RollbackRequest(BaseModel):
    confirm: bool = False


@router.get("", summary="List deployment history (in-memory in no-DB mode)")
def list_deployments(
    limit: int = Query(default=50, ge=1, le=200),
    store: RuntimeStore = Depends(get_runtime_store),
    settings: Settings = Depends(get_settings),
    _actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    return {
        "storage": store.storage_metadata(settings.DATABASE_ENABLED),
        "deployments": store.list_deployments(limit=limit),
    }


@router.post("/execute", summary="Validate prerequisites and run deployment orchestration")
async def trigger_deployment(
    payload: DeploymentRunRequest,
    store: RuntimeStore = Depends(get_runtime_store),
    actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    if not payload.confirm:
        raise HTTPException(
            status_code=400,
            detail="Deployment execution requires explicit confirmation (confirm=true).",
        )
    return await run_deployment_orchestration(
        store=store,
        repository=payload.repository.strip(),
        branch=payload.branch.strip(),
        jenkins_job=payload.jenkins_job.strip(),
        ecr_repository=payload.ecr_repository.strip(),
        image_tag=payload.image_tag.strip(),
        target_ec2_instance_id=payload.target_ec2_instance_id.strip(),
        health_check_url=payload.health_check_url,
        actor=actor,
    )


@router.post("/{deployment_id}/rollback", summary="Validate and execute controlled rollback")
async def rollback_deployment(
    deployment_id: str,
    payload: RollbackRequest,
    store: RuntimeStore = Depends(get_runtime_store),
    actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    try:
        return await run_rollback(
            store=store,
            previous_deployment_id=deployment_id,
            confirmed=payload.confirm,
            actor=actor,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/{deployment_id}", summary="Get details and stage timeline for a deployment")
def get_deployment_detail(
    deployment_id: str,
    store: RuntimeStore = Depends(get_runtime_store),
    _actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    item = store.get_deployment(deployment_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Deployment record not found.")
    return item
