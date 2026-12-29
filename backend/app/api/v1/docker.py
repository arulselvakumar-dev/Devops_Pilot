from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.core.config import Settings, get_settings
from app.core.dependencies import require_operator_actor
from app.integrations.docker.client import DockerClientAdapter, DockerIntegrationError
from app.storage.runtime_store import RuntimeStore, get_runtime_store

router = APIRouter(prefix="/docker", tags=["Docker"])


class DockerConfigRequest(BaseModel):
    host: str = Field(default="", max_length=512)


class ContainerActionRequest(BaseModel):
    action: Literal["start", "stop", "restart", "remove"]
    confirm: bool = False


class ContainerCreateRequest(BaseModel):
    image: str = Field(..., min_length=1, max_length=255)
    name: str = Field(..., min_length=2, max_length=128)
    ports: dict[str, int] | None = None
    restart_policy: Literal["no", "unless-stopped", "on-failure", "always"] = "no"


class ImagePullRequest(BaseModel):
    repository: str = Field(..., min_length=1, max_length=255)
    tag: str = Field(default="latest", min_length=1, max_length=128)


class ImageBuildRequest(BaseModel):
    build_path: str = Field(..., min_length=1, max_length=512)
    tag: str = Field(..., min_length=1, max_length=255)
    confirm: bool = False


def _adapter(store: RuntimeStore, settings: Settings) -> DockerClientAdapter:
    cfg = store.get_config("docker")
    return DockerClientAdapter(
        base_url=cfg.url,
        timeout=int(settings.INTEGRATION_HTTP_TIMEOUT_SECONDS),
        allowed_build_roots=settings.allowed_build_roots_list,
    )


@router.get("/config", summary="Get sanitized Docker host configuration")
def get_docker_config(
    store: RuntimeStore = Depends(get_runtime_store),
    settings: Settings = Depends(get_settings),
    _actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    return {
        "config": store.get_config("docker").to_public_dict(),
        "allowed_build_roots_configured": bool(settings.allowed_build_roots_list),
    }


@router.put("/config", summary="Configure Docker Engine endpoint (no unencrypted port 2375)")
def save_docker_config(
    payload: DockerConfigRequest,
    store: RuntimeStore = Depends(get_runtime_store),
    actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    if payload.host.startswith("tcp://") and ":2375" in payload.host:
        raise HTTPException(
            status_code=400,
            detail="Unencrypted Docker TCP port 2375 is blocked by security policy.",
        )
    updated = store.update_config("docker", url=payload.host)
    store.record_activity(
        activity_type="docker.configured",
        description="Updated Docker Engine host configuration.",
        status="success",
        actor=actor,
    )
    return {"config": updated}


@router.post("/test", summary="Test Docker Engine API connection and fetch version/info")
def test_docker(
    store: RuntimeStore = Depends(get_runtime_store),
    settings: Settings = Depends(get_settings),
    actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    try:
        info = _adapter(store, settings).test_connection()
        store.set_connection_status("docker", "connected", None)
        store.record_activity(
            activity_type="docker.test",
            description="Docker connection test succeeded.",
            status="success",
            actor=actor,
        )
        return info
    except DockerIntegrationError as exc:
        store.set_connection_status("docker", "disconnected", exc.message)
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.get("/containers", summary="List Docker containers")
def list_containers(
    all_containers: bool = Query(default=True),
    store: RuntimeStore = Depends(get_runtime_store),
    settings: Settings = Depends(get_settings),
    _actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    try:
        items = _adapter(store, settings).list_containers(all_containers=all_containers)
        store.set_connection_status("docker", "connected", None)
        return {"containers": items, "count": len(items)}
    except DockerIntegrationError as exc:
        store.set_connection_status("docker", "disconnected", exc.message)
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.post("/containers", summary="Create a Docker container using validated configuration")
def create_container(
    payload: ContainerCreateRequest,
    store: RuntimeStore = Depends(get_runtime_store),
    settings: Settings = Depends(get_settings),
    actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    try:
        result = _adapter(store, settings).create_container(
            image=payload.image,
            name=payload.name,
            ports=payload.ports,
            restart_policy=payload.restart_policy,
        )
        store.record_activity(
            activity_type="docker.container_created",
            description=f"Created container '{payload.name}' from '{payload.image}'.",
            status="success",
            actor=actor,
        )
        return result
    except DockerIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.get("/containers/{container_id}", summary="Inspect Docker container details")
def inspect_container(
    container_id: str,
    store: RuntimeStore = Depends(get_runtime_store),
    settings: Settings = Depends(get_settings),
    _actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    try:
        return _adapter(store, settings).get_container_details(container_id)
    except DockerIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.post("/containers/{container_id}/action", summary="Start, stop, restart, or remove container")
def container_action(
    container_id: str,
    payload: ContainerActionRequest,
    store: RuntimeStore = Depends(get_runtime_store),
    settings: Settings = Depends(get_settings),
    actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    if payload.action == "remove" and not payload.confirm:
        raise HTTPException(
            status_code=400,
            detail="Removing a container requires explicit confirmation (confirm=true).",
        )
    try:
        result = _adapter(store, settings).container_action(container_id, payload.action)
        store.record_activity(
            activity_type=f"docker.container_{payload.action}",
            description=f"Executed '{payload.action}' on container '{container_id}'.",
            status="success",
            actor=actor,
        )
        return result
    except DockerIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.get("/containers/{container_id}/logs", summary="Fetch Docker container logs")
def container_logs(
    container_id: str,
    tail: int = Query(default=200, ge=1, le=2000),
    store: RuntimeStore = Depends(get_runtime_store),
    settings: Settings = Depends(get_settings),
    _actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    try:
        return _adapter(store, settings).get_container_logs(container_id, tail=tail)
    except DockerIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.get("/containers/{container_id}/stats", summary="Fetch container CPU and memory stats snapshot")
def container_stats(
    container_id: str,
    store: RuntimeStore = Depends(get_runtime_store),
    settings: Settings = Depends(get_settings),
    _actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    try:
        return _adapter(store, settings).get_container_stats(container_id)
    except DockerIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.get("/images", summary="List local Docker images")
def list_images(
    store: RuntimeStore = Depends(get_runtime_store),
    settings: Settings = Depends(get_settings),
    _actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    try:
        items = _adapter(store, settings).list_images()
        return {"images": items, "count": len(items)}
    except DockerIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.post("/images/pull", summary="Pull a Docker image")
def pull_image(
    payload: ImagePullRequest,
    store: RuntimeStore = Depends(get_runtime_store),
    settings: Settings = Depends(get_settings),
    actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    try:
        res = _adapter(store, settings).pull_image(payload.repository, payload.tag)
        store.record_activity(
            activity_type="docker.image_pulled",
            description=f"Pulled Docker image '{payload.repository}:{payload.tag}'.",
            status="success",
            actor=actor,
        )
        return res
    except DockerIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.post("/images/build", summary="Build image from an authorized project directory")
def build_image(
    payload: ImageBuildRequest,
    store: RuntimeStore = Depends(get_runtime_store),
    settings: Settings = Depends(get_settings),
    actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    if not payload.confirm:
        raise HTTPException(
            status_code=400,
            detail="Docker build requires explicit confirmation (confirm=true).",
        )
    try:
        res = _adapter(store, settings).build_image(payload.build_path, payload.tag)
        store.record_activity(
            activity_type="docker.image_built",
            description=f"Built Docker image '{payload.tag}'.",
            status="success",
            actor=actor,
        )
        return res
    except DockerIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.delete("/images/{image_id:path}", summary="Remove a Docker image with confirmation")
def remove_image(
    image_id: str,
    confirm: bool = Query(default=False),
    store: RuntimeStore = Depends(get_runtime_store),
    settings: Settings = Depends(get_settings),
    actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    if not confirm:
        raise HTTPException(
            status_code=400,
            detail="Removing an image requires explicit confirmation (confirm=true).",
        )
    try:
        res = _adapter(store, settings).remove_image(image_id)
        store.record_activity(
            activity_type="docker.image_removed",
            description=f"Removed Docker image '{image_id}'.",
            status="success",
            actor=actor,
        )
        return res
    except DockerIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.get("/networks", summary="List Docker networks")
def list_networks(
    store: RuntimeStore = Depends(get_runtime_store),
    settings: Settings = Depends(get_settings),
    _actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    try:
        items = _adapter(store, settings).list_networks()
        return {"networks": items, "count": len(items)}
    except DockerIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.get("/volumes", summary="List Docker volumes")
def list_volumes(
    store: RuntimeStore = Depends(get_runtime_store),
    settings: Settings = Depends(get_settings),
    _actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    try:
        items = _adapter(store, settings).list_volumes()
        return {"volumes": items, "count": len(items)}
    except DockerIntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
