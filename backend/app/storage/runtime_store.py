from __future__ import annotations

import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any

from fastapi import Depends, Request

from app.core.config import Settings, get_settings
from app.core.security import decode_access_token

MAX_HISTORY_RECORDS = 200


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class IntegrationRuntimeConfig:
    """Non-secret config metadata plus backend-only in-memory secret values."""

    service: str
    url: str = ""
    username: str = ""
    region: str = ""
    profile: str = ""
    extra: dict[str, Any] = field(default_factory=dict)
    # Secrets live strictly in process memory — never persisted to disk or returned to clients.
    _secret: str = field(default="", repr=False)
    last_status: str = "not_configured"
    last_checked_at: str | None = None
    last_error: str | None = None
    updated_at: str = field(default_factory=_utc_now_iso)

    @property
    def has_secret(self) -> bool:
        return bool(self._secret)

    def set_secret(self, value: str) -> None:
        self._secret = value

    def get_secret(self) -> str:
        return self._secret

    def to_public_dict(self) -> dict[str, Any]:
        return {
            "service": self.service,
            "url": self.url or None,
            "username": self.username or None,
            "region": self.region or None,
            "profile": self.profile or None,
            "extra": self.extra,
            "has_secret": self.has_secret,
            "status": self.last_status,
            "last_checked_at": self.last_checked_at,
            "last_error": self.last_error,
            "updated_at": self.updated_at,
        }


class RuntimeStore:
    """Thread-safe volatile in-memory store for database-free development mode.

    IMPORTANT: All data stored here is lost when the backend process restarts.
    Existing SQLAlchemy models and Alembic migrations remain preserved so
    PostgreSQL can be enabled later via DATABASE_ENABLED=true.
    """

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        hydrate_defaults: bool = True,
    ) -> None:
        self._lock = threading.RLock()
        self._configs: dict[str, IntegrationRuntimeConfig] = {}
        self._command_history: list[dict[str, Any]] = []
        self._deployments: list[dict[str, Any]] = []
        self._activities: list[dict[str, Any]] = []
        self._hydrate_from_settings(settings, hydrate_defaults=hydrate_defaults)

    def _hydrate_from_settings(
        self,
        settings: Settings | None,
        *,
        hydrate_defaults: bool = True,
    ) -> None:
        cfg = settings
        # In multi-user public-registration mode, NEVER leak server env secrets or
        # operator-configured tool URLs into freshly created per-user workspaces.
        allow_env_hydration = hydrate_defaults and cfg is not None

        jenkins_url = (cfg.JENKINS_URL if allow_env_hydration else "").strip().rstrip("/")
        jenkins_user = (cfg.JENKINS_USERNAME if allow_env_hydration else "").strip()
        jenkins_token = (cfg.JENKINS_API_TOKEN if allow_env_hydration else "").strip()
        self._configs["jenkins"] = IntegrationRuntimeConfig(
            service="jenkins",
            url=jenkins_url,
            username=jenkins_user,
            _secret=jenkins_token,
            last_status="disconnected" if jenkins_url else "not_configured",
        )

        gh_url = (cfg.GITHUB_API_URL if allow_env_hydration else "https://api.github.com").strip().rstrip("/")
        gh_token = (cfg.GITHUB_TOKEN if allow_env_hydration else "").strip()
        self._configs["github"] = IntegrationRuntimeConfig(
            service="github",
            url=gh_url,
            _secret=gh_token,
            last_status="disconnected" if gh_token else "not_configured",
        )

        raw_docker_host = (cfg.DOCKER_HOST if cfg is not None else "").strip()
        docker_host = (
            raw_docker_host
            if allow_env_hydration or raw_docker_host == "tcp://docker-proxy:2375"
            else ""
        )
        self._configs["docker"] = IntegrationRuntimeConfig(
            service="docker",
            url=docker_host,
            last_status="disconnected" if docker_host else "not_configured",
        )

        aws_region = (cfg.AWS_REGION if cfg is not None else "ap-south-1").strip()
        aws_profile = (cfg.AWS_PROFILE if allow_env_hydration else "").strip()
        self._configs["aws"] = IntegrationRuntimeConfig(
            service="aws",
            region=aws_region,
            profile=aws_profile,
            last_status="disconnected" if aws_region else "not_configured",
        )

        prom_url = (cfg.PROMETHEUS_URL if allow_env_hydration else "").strip().rstrip("/")
        self._configs["prometheus"] = IntegrationRuntimeConfig(
            service="prometheus",
            url=prom_url,
            last_status="disconnected" if prom_url else "not_configured",
        )

        graf_url = (cfg.GRAFANA_URL if allow_env_hydration else "").strip().rstrip("/")
        graf_token = (cfg.GRAFANA_SERVICE_ACCOUNT_TOKEN if allow_env_hydration else "").strip()
        self._configs["grafana"] = IntegrationRuntimeConfig(
            service="grafana",
            url=graf_url,
            _secret=graf_token,
            last_status="disconnected" if graf_url else "not_configured",
        )

        am_url = (cfg.ALERTMANAGER_URL if allow_env_hydration else "").strip().rstrip("/")
        self._configs["alertmanager"] = IntegrationRuntimeConfig(
            service="alertmanager",
            url=am_url,
            last_status="disconnected" if am_url else "not_configured",
        )

        loki_url = (cfg.LOKI_URL if allow_env_hydration else "").strip().rstrip("/")
        self._configs["loki"] = IntegrationRuntimeConfig(
            service="loki",
            url=loki_url,
            last_status="disconnected" if loki_url else "not_configured",
        )

    def storage_metadata(self, database_enabled: bool = False) -> dict[str, Any]:
        if database_enabled:
            return {
                "storage_mode": "postgresql",
                "persistent": True,
                "notice": None,
            }
        return {
            "storage_mode": "in_memory",
            "persistent": False,
            "notice": (
                "Database Disabled (In-Memory Development Mode): runtime configs, "
                "command logs, deployment history, and activity entries are temporary "
                "and will be cleared when the backend restarts."
            ),
        }

    # --- Integration Configs ---
    def get_config(self, service: str) -> IntegrationRuntimeConfig:
        with self._lock:
            if service not in self._configs:
                self._configs[service] = IntegrationRuntimeConfig(service=service)
            return self._configs[service]

    def list_public_configs(self) -> list[dict[str, Any]]:
        with self._lock:
            return [cfg.to_public_dict() for cfg in self._configs.values()]

    def update_config(
        self,
        service: str,
        *,
        url: str | None = None,
        username: str | None = None,
        region: str | None = None,
        profile: str | None = None,
        secret: str | None = None,
        extra: dict[str, Any] | None = None,
        clear_secret: bool = False,
    ) -> dict[str, Any]:
        with self._lock:
            cfg = self.get_config(service)
            if url is not None:
                cfg.url = url.strip().rstrip("/")
            if username is not None:
                cfg.username = username.strip()
            if region is not None:
                cfg.region = region.strip()
            if profile is not None:
                cfg.profile = profile.strip()
            if extra is not None:
                cfg.extra = dict(extra)
            if clear_secret:
                cfg.set_secret("")
            elif secret is not None and secret != "":
                cfg.set_secret(secret)
            cfg.last_status = "disconnected" if (cfg.url or cfg.region or cfg.profile) else "not_configured"
            cfg.last_error = None
            cfg.updated_at = _utc_now_iso()
            return cfg.to_public_dict()

    def set_connection_status(
        self, service: str, status: str, error: str | None = None
    ) -> None:
        with self._lock:
            cfg = self.get_config(service)
            cfg.last_status = status
            cfg.last_checked_at = _utc_now_iso()
            cfg.last_error = error

    # --- Activities / Audit Log ---
    def record_activity(
        self,
        *,
        activity_type: str,
        description: str,
        status: str = "success",
        actor: str = "local-dev-operator",
    ) -> dict[str, Any]:
        entry = {
            "id": str(uuid.uuid4()),
            "activity_type": activity_type,
            "description": description[:500],
            "status": status,
            "actor": actor,
            "created_at": _utc_now_iso(),
        }
        with self._lock:
            self._activities.insert(0, entry)
            del self._activities[MAX_HISTORY_RECORDS:]
        return entry

    def list_activities(self, limit: int = 30) -> list[dict[str, Any]]:
        bounded = max(1, min(limit, MAX_HISTORY_RECORDS))
        with self._lock:
            return list(self._activities[:bounded])

    # --- Command Execution History ---
    def record_command(self, record: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            self._command_history.insert(0, record)
            del self._command_history[MAX_HISTORY_RECORDS:]
        return record

    def list_commands(self, limit: int = 50) -> list[dict[str, Any]]:
        bounded = max(1, min(limit, MAX_HISTORY_RECORDS))
        with self._lock:
            return list(self._command_history[:bounded])

    # --- Deployment History ---
    def save_deployment(self, record: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            for idx, existing in enumerate(self._deployments):
                if existing["id"] == record["id"]:
                    self._deployments[idx] = record
                    return record
            self._deployments.insert(0, record)
            del self._deployments[MAX_HISTORY_RECORDS:]
        return record

    def get_deployment(self, deployment_id: str) -> dict[str, Any] | None:
        with self._lock:
            for item in self._deployments:
                if item["id"] == deployment_id:
                    return dict(item)
        return None

    def list_deployments(self, limit: int = 50) -> list[dict[str, Any]]:
        bounded = max(1, min(limit, MAX_HISTORY_RECORDS))
        with self._lock:
            return [dict(item) for item in self._deployments[:bounded]]

    def reset(self, settings: Settings | None = None) -> None:
        """Reset all volatile state (used by automated tests)."""
        with self._lock:
            self._configs.clear()
            self._command_history.clear()
            self._deployments.clear()
            self._activities.clear()
            self._hydrate_from_settings(settings)


class UserStoreRegistry:
    """Thread-safe registry mapping each authenticated user ID to an isolated RuntimeStore."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._stores: dict[str, RuntimeStore] = {}

    def get(
        self,
        key: str,
        settings: Settings | None = None,
        *,
        hydrate_defaults: bool = True,
    ) -> RuntimeStore:
        with self._lock:
            store = self._stores.get(key)
            if store is None:
                store = RuntimeStore(settings, hydrate_defaults=hydrate_defaults)
                self._stores[key] = store
            return store

    def clear(self) -> None:
        with self._lock:
            self._stores.clear()


@lru_cache(maxsize=1)
def _get_default_registry() -> UserStoreRegistry:
    return UserStoreRegistry()


def get_runtime_store(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> RuntimeStore:
    """Resolve an isolated RuntimeStore for the authenticated caller."""
    registry: UserStoreRegistry = getattr(
        request.app.state, "store_registry", None
    ) or _get_default_registry()

    enforce_auth = settings.DATABASE_ENABLED or settings.APP_ENV == "production"
    if not enforce_auth:
        return registry.get("__preview__", settings, hydrate_defaults=True)

    token = request.cookies.get(settings.AUTH_COOKIE_NAME)
    if not token:
        return RuntimeStore(settings, hydrate_defaults=False)

    try:
        payload = decode_access_token(token, settings)
        user_id = str(payload.get("sub") or "").strip()
        if not user_id:
            return RuntimeStore(settings, hydrate_defaults=False)
    except Exception:
        return RuntimeStore(settings, hydrate_defaults=False)

    return registry.get(
        user_id,
        settings,
        hydrate_defaults=not settings.ALLOW_PUBLIC_REGISTRATION,
    )
