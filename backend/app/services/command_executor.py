from __future__ import annotations

import re
import subprocess
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# Strict safe argument patterns — shell metacharacters are rejected outright.
SAFE_TARGET_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}$")
SAFE_TAG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}$")
FORBIDDEN_CHARS = set(";|&`$><\n\r\\'\"")


class CommandExecutionError(Exception):
    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


ALLOWED_COMMANDS: dict[str, dict[str, Any]] = {
    "docker_ps": {
        "display": "docker ps",
        "description": "List running and stopped Docker containers.",
        "args": ["docker", "ps", "-a", "--format", "table {{.ID}}\t{{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}"],
        "requires_target": False,
        "destructive": False,
    },
    "docker_images": {
        "display": "docker images",
        "description": "List local Docker images.",
        "args": ["docker", "images", "--format", "table {{.Repository}}\t{{.Tag}}\t{{.ID}}\t{{.Size}}"],
        "requires_target": False,
        "destructive": False,
    },
    "docker_version": {
        "display": "docker version",
        "description": "Display Docker client and server versions.",
        "args": ["docker", "version"],
        "requires_target": False,
        "destructive": False,
    },
    "docker_network_ls": {
        "display": "docker network ls",
        "description": "List Docker networks.",
        "args": ["docker", "network", "ls"],
        "requires_target": False,
        "destructive": False,
    },
    "docker_volume_ls": {
        "display": "docker volume ls",
        "description": "List Docker volumes.",
        "args": ["docker", "volume", "ls"],
        "requires_target": False,
        "destructive": False,
    },
    "docker_inspect": {
        "display": "docker inspect <target>",
        "description": "Inspect a specific container or image.",
        "args": ["docker", "inspect"],
        "requires_target": True,
        "destructive": False,
    },
    "docker_logs": {
        "display": "docker logs --tail 200 <container>",
        "description": "Fetch recent logs from a specific container.",
        "args": ["docker", "logs", "--tail", "200"],
        "requires_target": True,
        "destructive": False,
    },
    "docker_stats": {
        "display": "docker stats --no-stream",
        "description": "Show a single snapshot of container CPU/memory usage.",
        "args": ["docker", "stats", "--no-stream"],
        "requires_target": False,
        "destructive": False,
    },
    "docker_pull": {
        "display": "docker pull <image:tag>",
        "description": "Pull a Docker image from a configured registry.",
        "args": ["docker", "pull"],
        "requires_target": True,
        "destructive": True,
    },
    "docker_build": {
        "display": "docker build -t <tag> <authorized_dir>",
        "description": "Build an image from an authorized directory inside DOCKER_ALLOWED_BUILD_ROOTS.",
        "args": ["docker", "build"],
        "requires_target": True,
        "requires_build_path": True,
        "destructive": True,
    },
    "docker_compose_ps": {
        "display": "docker compose ps",
        "description": "List Docker Compose service statuses inside an authorized directory.",
        "args": ["docker", "compose", "ps"],
        "requires_target": False,
        "requires_build_path": True,
        "destructive": False,
    },
}


def list_allowed_commands() -> list[dict[str, Any]]:
    return [
        {
            "command_id": key,
            "display": spec["display"],
            "description": spec["description"],
            "requires_target": spec["requires_target"],
            "requires_build_path": bool(spec.get("requires_build_path", False)),
            "destructive": spec["destructive"],
        }
        for key, spec in ALLOWED_COMMANDS.items()
    ]


def _validate_target(value: str | None) -> str:
    cleaned = (value or "").strip()
    if not cleaned:
        raise CommandExecutionError("A target identifier or image tag is required.", 400)
    if any(ch in FORBIDDEN_CHARS for ch in cleaned) or ".." in cleaned:
        raise CommandExecutionError(
            "Target contains forbidden characters or path traversal sequences.", 400
        )
    if not SAFE_TARGET_RE.match(cleaned):
        raise CommandExecutionError("Target does not match allowed safe format.", 400)
    return cleaned


def _validate_authorized_dir(path_str: str | None, allowed_roots: list[str]) -> Path:
    if not path_str or not path_str.strip():
        raise CommandExecutionError("An authorized project directory path is required.", 400)
    if not allowed_roots:
        raise CommandExecutionError(
            "Directory-scoped Docker commands require DOCKER_ALLOWED_BUILD_ROOTS to be configured.",
            403,
        )
    target = Path(path_str.strip()).resolve()
    if not target.exists() or not target.is_dir():
        raise CommandExecutionError("Directory does not exist.", 400)
    for root in allowed_roots:
        root_path = Path(root).resolve()
        try:
            target.relative_to(root_path)
            return target
        except ValueError:
            continue
    raise CommandExecutionError(
        "Directory is outside DOCKER_ALLOWED_BUILD_ROOTS.", 403
    )


def build_command_argv(
    command_id: str,
    *,
    target: str | None = None,
    build_path: str | None = None,
    allowed_build_roots: list[str] | None = None,
    confirmed: bool = False,
) -> tuple[list[str], Path | None, dict[str, Any]]:
    """Build a strictly allowlisted argv list — never shell strings."""
    if command_id not in ALLOWED_COMMANDS:
        raise CommandExecutionError(
            f"Command '{command_id}' is not in the security allowlist. Arbitrary shell commands are forbidden.",
            status_code=403,
        )

    spec = ALLOWED_COMMANDS[command_id]
    if spec["destructive"] and not confirmed:
        raise CommandExecutionError(
            f"Command '{spec['display']}' modifies Docker state and requires explicit confirmation.",
            status_code=400,
        )

    argv = list(spec["args"])
    cwd: Path | None = None

    if command_id == "docker_build":
        tag = _validate_target(target)
        cwd = _validate_authorized_dir(build_path, allowed_build_roots or [])
        argv.extend(["-t", tag, "."])
    elif command_id == "docker_compose_ps":
        cwd = _validate_authorized_dir(build_path, allowed_build_roots or [])
    elif spec["requires_target"]:
        argv.append(_validate_target(target))
    elif target and target.strip():
        # Reject unexpected extra arguments for zero-arg commands.
        raise CommandExecutionError(
            f"Command '{spec['display']}' does not accept arguments.", 400
        )

    return argv, cwd, spec


def execute_allowlisted_command(
    command_id: str,
    *,
    target: str | None = None,
    build_path: str | None = None,
    allowed_build_roots: list[str] | None = None,
    confirmed: bool = False,
    timeout_seconds: int = 60,
    actor: str = "local-dev-operator",
) -> dict[str, Any]:
    """Execute an allowlisted Docker command safely with shell=False and timeout."""
    argv, cwd, spec = build_command_argv(
        command_id,
        target=target,
        build_path=build_path,
        allowed_build_roots=allowed_build_roots,
        confirmed=confirmed,
    )

    started_at = datetime.now(timezone.utc).isoformat()
    t0 = time.monotonic()

    try:
        completed = subprocess.run(
            argv,
            cwd=str(cwd) if cwd else None,
            shell=False,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            check=False,
        )
        duration_ms = round((time.monotonic() - t0) * 1000, 1)
        status = "success" if completed.returncode == 0 else "failed"
        stdout = (completed.stdout or "")[:50_000]
        stderr = (completed.stderr or "")[:50_000]
        exit_code = completed.returncode
    except FileNotFoundError:
        duration_ms = round((time.monotonic() - t0) * 1000, 1)
        status = "unavailable"
        stdout = ""
        stderr = "Docker CLI executable ('docker') was not found on the backend host PATH."
        exit_code = -1
    except subprocess.TimeoutExpired:
        duration_ms = round((time.monotonic() - t0) * 1000, 1)
        status = "timeout"
        stdout = ""
        stderr = f"Command timed out after {timeout_seconds} seconds."
        exit_code = -2

    return {
        "id": str(uuid.uuid4()),
        "command_id": command_id,
        "display": spec["display"],
        "target": target.strip() if target else None,
        "actor": actor,
        "status": status,
        "exit_code": exit_code,
        "stdout": stdout,
        "stderr": stderr,
        "duration_ms": duration_ms,
        "started_at": started_at,
    }
