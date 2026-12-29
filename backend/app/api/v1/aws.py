from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.core.config import Settings, get_settings
from app.core.dependencies import require_operator_actor
from app.integrations.aws.client import AwsClientAdapter, AwsIntegrationError
from app.storage.runtime_store import RuntimeStore, get_runtime_store

router = APIRouter(prefix="/aws", tags=["AWS EC2 & ECR"])


class AwsConfigRequest(BaseModel):
    region: str = Field(..., min_length=4, max_length=32)
    profile: str = Field(default="", max_length=120)


class Ec2ActionRequest(BaseModel):
    action: Literal["start", "stop", "reboot"]
    confirm: bool = False


def _adapter(store: RuntimeStore, settings: Settings) -> AwsClientAdapter:
    cfg = store.get_config("aws")
    return AwsClientAdapter(
        region=cfg.region or settings.AWS_REGION,
        profile=cfg.profile,
        timeout=int(settings.INTEGRATION_HTTP_TIMEOUT_SECONDS),
    )


@router.get("/config", summary="Get sanitized AWS region and profile configuration")
def get_aws_config(
    store: RuntimeStore = Depends(get_runtime_store),
    _actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    return {"config": store.get_config("aws").to_public_dict()}


@router.put("/config", summary="Update AWS region and optional shared profile name")
def save_aws_config(
    payload: AwsConfigRequest,
    store: RuntimeStore = Depends(get_runtime_store),
    actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    updated = store.update_config("aws", region=payload.region, profile=payload.profile)
    store.record_activity(
        activity_type="aws.configured",
        description=f"Updated AWS config (region={payload.region}).",
        status="success",
        actor=actor,
    )
    return {"config": updated}


@router.post("/test", summary="Test AWS credentials via STS GetCallerIdentity")
def test_aws(
    store: RuntimeStore = Depends(get_runtime_store),
    settings: Settings = Depends(get_settings),
    actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    try:
        info = _adapter(store, settings).test_connection()
        store.set_connection_status("aws", "connected", None)
        store.record_activity(
            activity_type="aws.test",
            description=f"AWS STS identity check succeeded ({info.get('region')}).",
            status="success",
            actor=actor,
        )
        return info
    except AwsIntegrationError as exc:
        store.set_connection_status("aws", "disconnected", exc.message)
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.get("/ec2/instances", summary="List EC2 instances and status checks")
def list_ec2_instances(
    store: RuntimeStore = Depends(get_runtime_store),
    settings: Settings = Depends(get_settings),
    _actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    try:
        items = _adapter(store, settings).list_instances()
        store.set_connection_status("aws", "connected", None)
        return {"instances": items, "count": len(items), "region": store.get_config("aws").region}
    except AwsIntegrationError as exc:
        store.set_connection_status("aws", "disconnected", exc.message)
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.post("/ec2/instances/{instance_id}/action", summary="Start, stop, or reboot an EC2 instance (no terminate)")
def ec2_instance_action(
    instance_id: str,
    payload: Ec2ActionRequest,
    store: RuntimeStore = Depends(get_runtime_store),
    settings: Settings = Depends(get_settings),
    actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    if not payload.confirm:
        raise HTTPException(
            status_code=400,
            detail=f"EC2 {payload.action} requires explicit confirmation (confirm=true).",
        )
    try:
        res = _adapter(store, settings).instance_action(instance_id, payload.action)
        store.record_activity(
            activity_type=f"aws.ec2_{payload.action}",
            description=f"Requested EC2 {payload.action} on {instance_id}.",
            status="success",
            actor=actor,
        )
        return res
    except AwsIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.get("/ecr/repositories", summary="List Amazon ECR repositories")
def list_ecr_repos(
    store: RuntimeStore = Depends(get_runtime_store),
    settings: Settings = Depends(get_settings),
    _actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    try:
        repos = _adapter(store, settings).list_ecr_repositories()
        return {"repositories": repos, "count": len(repos)}
    except AwsIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.get("/ecr/repositories/{repository_name:path}/images", summary="List images and tags in an ECR repository")
def list_ecr_images(
    repository_name: str,
    store: RuntimeStore = Depends(get_runtime_store),
    settings: Settings = Depends(get_settings),
    _actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    try:
        images = _adapter(store, settings).list_ecr_images(repository_name)
        return {"images": images, "count": len(images)}
    except AwsIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
