from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator

from app.core.config import Settings, get_settings
from app.core.dependencies import require_operator_actor
from app.integrations.github.client import GitHubClient, GitHubError
from app.storage.runtime_store import RuntimeStore, get_runtime_store
from app.utils.validators import validate_endpoint_url

router = APIRouter(prefix="/github", tags=["GitHub"])


class GitHubConfigRequest(BaseModel):
    url: str = Field(default="https://api.github.com", max_length=512)
    token: str | None = Field(default=None, max_length=512)
    clear_token: bool = False

    @field_validator("url")
    @classmethod
    def check_url(cls, value: str) -> str:
        validated = validate_endpoint_url(value)
        if not validated:
            raise ValueError("Valid GitHub API URL required.")
        return validated


def _build_client(store: RuntimeStore, settings: Settings) -> GitHubClient:
    cfg = store.get_config("github")
    return GitHubClient(
        api_url=cfg.url or "https://api.github.com",
        token=cfg.get_secret(),
        timeout=settings.INTEGRATION_HTTP_TIMEOUT_SECONDS,
    )


@router.get("/config", summary="Get sanitized GitHub API configuration")
def get_github_config(
    store: RuntimeStore = Depends(get_runtime_store),
    _actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    return {"config": store.get_config("github").to_public_dict()}


@router.put("/config", summary="Configure GitHub API URL and backend-only read token")
def save_github_config(
    payload: GitHubConfigRequest,
    store: RuntimeStore = Depends(get_runtime_store),
    actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    updated = store.update_config(
        "github",
        url=payload.url,
        secret=payload.token,
        clear_secret=payload.clear_token,
    )
    store.record_activity(
        activity_type="github.configured",
        description="Updated GitHub API configuration.",
        status="success",
        actor=actor,
    )
    return {"config": updated}


@router.post("/test", summary="Test GitHub API connectivity")
async def test_github(
    store: RuntimeStore = Depends(get_runtime_store),
    settings: Settings = Depends(get_settings),
) -> dict[str, object]:
    client = _build_client(store, settings)
    try:
        info = await client.test_connection()
        store.set_connection_status("github", "connected", None)
        return info
    except GitHubError as exc:
        store.set_connection_status("github", "disconnected", exc.message)
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.get("/repos", summary="List accessible GitHub repositories")
async def list_repos(
    store: RuntimeStore = Depends(get_runtime_store),
    settings: Settings = Depends(get_settings),
    _actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    client = _build_client(store, settings)
    try:
        repos = await client.list_repositories()
        return {"repositories": repos, "count": len(repos)}
    except GitHubError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.get("/repos/{owner}/{repo}/branches", summary="List branches for a GitHub repository")
async def list_repo_branches(
    owner: str,
    repo: str,
    store: RuntimeStore = Depends(get_runtime_store),
    settings: Settings = Depends(get_settings),
    _actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    client = _build_client(store, settings)
    try:
        branches = await client.list_branches(owner, repo)
        return {"branches": branches, "count": len(branches)}
    except GitHubError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
