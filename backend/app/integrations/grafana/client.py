from __future__ import annotations

from typing import Any

import httpx


class GrafanaError(Exception):
    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class GrafanaClient:
    """Async adapter for Grafana health checks and dashboard discovery."""

    def __init__(
        self,
        base_url: str,
        service_account_token: str = "",
        timeout: float = 15.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.base_url = base_url.strip().rstrip("/")
        self.token = service_account_token.strip()
        self.timeout = timeout
        self.transport = transport

    def _ensure_configured(self) -> None:
        if not self.base_url:
            raise GrafanaError("Grafana URL is not configured.", status_code=400)

    def _headers(self) -> dict[str, str]:
        if self.token:
            return {"Authorization": f"Bearer {self.token}"}
        return {}

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            base_url=self.base_url,
            headers=self._headers(),
            timeout=self.timeout,
            transport=self.transport,
        )

    async def test_connection(self) -> dict[str, Any]:
        self._ensure_configured()
        try:
            async with self._client() as client:
                res = await client.get("/api/health")
                if res.status_code == 401:
                    raise GrafanaError("Grafana rejected authentication (401). Check service account token.")
                if res.status_code >= 400:
                    raise GrafanaError(f"Grafana health endpoint returned HTTP {res.status_code}.")
                data = res.json()
                return {
                    "connected": True,
                    "status": "connected",
                    "url": self.base_url,
                    "version": data.get("version"),
                    "database": data.get("database"),
                }
        except GrafanaError:
            raise
        except httpx.TimeoutException as exc:
            raise GrafanaError("Connection to Grafana timed out.", 504) from exc
        except httpx.HTTPError as exc:
            raise GrafanaError(
                f"Unable to reach Grafana at {self.base_url}: {exc.__class__.__name__}.",
                502,
            ) from exc

    async def list_dashboards(self) -> list[dict[str, Any]]:
        self._ensure_configured()
        try:
            async with self._client() as client:
                res = await client.get("/api/search", params={"type": "dash-db"})
                if res.status_code == 401:
                    raise GrafanaError("Grafana rejected authentication (401). Check service account token.")
                if res.status_code == 403:
                    raise GrafanaError("Grafana service account lacks dashboard read permission (403).")
                if res.status_code >= 400:
                    raise GrafanaError(f"Grafana dashboard search returned HTTP {res.status_code}.")
                items: list[dict[str, Any]] = []
                for d in res.json():
                    rel_url = d.get("url") or ""
                    items.append(
                        {
                            "uid": d.get("uid"),
                            "title": d.get("title"),
                            "folder_title": d.get("folderTitle") or "General",
                            "tags": d.get("tags") or [],
                            "url": f"{self.base_url}{rel_url}" if rel_url.startswith("/") else rel_url,
                        }
                    )
                return items
        except GrafanaError:
            raise
        except httpx.TimeoutException as exc:
            raise GrafanaError("Grafana dashboard listing timed out.", 504) from exc
        except httpx.HTTPError as exc:
            raise GrafanaError(f"Failed to list Grafana dashboards: {exc.__class__.__name__}.", 502) from exc
