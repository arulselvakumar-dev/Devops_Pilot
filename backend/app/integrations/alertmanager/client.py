from __future__ import annotations

from typing import Any

import httpx


class AlertmanagerError(Exception):
    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class AlertmanagerClient:
    """Async adapter for Alertmanager v2 active alerts API."""

    def __init__(
        self,
        base_url: str,
        timeout: float = 15.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.base_url = base_url.strip().rstrip("/")
        self.timeout = timeout
        self.transport = transport

    def _ensure_configured(self) -> None:
        if not self.base_url:
            raise AlertmanagerError("Alertmanager URL is not configured.", status_code=400)

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            base_url=self.base_url,
            timeout=self.timeout,
            transport=self.transport,
        )

    async def test_connection(self) -> dict[str, Any]:
        self._ensure_configured()
        try:
            async with self._client() as client:
                res = await client.get("/api/v2/status")
                if res.status_code >= 400:
                    raise AlertmanagerError(f"Alertmanager status returned HTTP {res.status_code}.")
                data = res.json()
                return {
                    "connected": True,
                    "status": "connected",
                    "url": self.base_url,
                    "version": (data.get("versionInfo") or {}).get("version"),
                    "cluster_status": (data.get("cluster") or {}).get("status"),
                }
        except AlertmanagerError:
            raise
        except httpx.TimeoutException as exc:
            raise AlertmanagerError("Connection to Alertmanager timed out.", 504) from exc
        except httpx.HTTPError as exc:
            raise AlertmanagerError(
                f"Unable to reach Alertmanager at {self.base_url}: {exc.__class__.__name__}.",
                502,
            ) from exc

    async def list_alerts(self) -> list[dict[str, Any]]:
        self._ensure_configured()
        try:
            async with self._client() as client:
                res = await client.get("/api/v2/alerts")
                if res.status_code >= 400:
                    raise AlertmanagerError(f"Alertmanager alerts API returned HTTP {res.status_code}.")
                alerts: list[dict[str, Any]] = []
                for raw in res.json():
                    labels = raw.get("labels") or {}
                    annotations = raw.get("annotations") or {}
                    status_obj = raw.get("status") or {}
                    alerts.append(
                        {
                            "fingerprint": raw.get("fingerprint"),
                            "name": labels.get("alertname", "UnnamedAlert"),
                            "severity": labels.get("severity", "unknown"),
                            "state": status_obj.get("state", "unknown"),
                            "summary": annotations.get("summary") or annotations.get("description") or "",
                            "description": annotations.get("description") or "",
                            "labels": labels,
                            "starts_at": raw.get("startsAt"),
                            "ends_at": raw.get("endsAt"),
                        }
                    )
                return alerts
        except AlertmanagerError:
            raise
        except httpx.TimeoutException as exc:
            raise AlertmanagerError("Alertmanager alerts request timed out.", 504) from exc
        except httpx.HTTPError as exc:
            raise AlertmanagerError(f"Failed to fetch Alertmanager alerts: {exc.__class__.__name__}.", 502) from exc
