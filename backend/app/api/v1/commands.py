from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.core.config import Settings, get_settings
from app.core.dependencies import require_operator_actor
from app.services.command_executor import (
    CommandExecutionError,
    execute_allowlisted_command,
    list_allowed_commands,
)
from app.storage.runtime_store import RuntimeStore, get_runtime_store

router = APIRouter(prefix="/commands", tags=["Command Execution Manager"])


class CommandRunRequest(BaseModel):
    command_id: str = Field(..., min_length=1, max_length=64)
    target: str | None = Field(default=None, max_length=128)
    build_path: str | None = Field(default=None, max_length=512)
    confirm: bool = False


@router.get("/allowed", summary="List strictly allowlisted safe Docker commands")
def get_allowed_commands(
    _actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    return {"commands": list_allowed_commands()}


@router.post("/execute", summary="Execute a strictly allowlisted command with shell=False")
def run_command(
    payload: CommandRunRequest,
    settings: Settings = Depends(get_settings),
    store: RuntimeStore = Depends(get_runtime_store),
    actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    try:
        record = execute_allowlisted_command(
            payload.command_id,
            target=payload.target,
            build_path=payload.build_path,
            allowed_build_roots=settings.allowed_build_roots_list,
            confirmed=payload.confirm,
            timeout_seconds=settings.COMMAND_TIMEOUT_SECONDS,
            actor=actor,
        )
    except CommandExecutionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    store.record_command(record)
    store.record_activity(
        activity_type=f"command.{payload.command_id}",
        description=f"Executed allowlisted command '{record['display']}' ({record['status']}).",
        status="success" if record["status"] == "success" else "failed",
        actor=actor,
    )
    return record


@router.get("/history", summary="List recent command executions (in-memory in no-DB mode)")
def get_command_history(
    limit: int = Query(default=30, ge=1, le=200),
    store: RuntimeStore = Depends(get_runtime_store),
    settings: Settings = Depends(get_settings),
    _actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    return {
        "storage": store.storage_metadata(settings.DATABASE_ENABLED),
        "history": store.list_commands(limit=limit),
    }
