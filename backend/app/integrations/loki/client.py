from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any

import httpx


class LokiError(Exception):
    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class LokiClient:
    """Async read-only adapter for Grafana Loki log queries and label discovery."""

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
            raise LokiError("Loki URL is not configured.", status_code=400)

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
                res = await client.get("/ready")
                if res.status_code >= 400:
                    raise LokiError(f"Loki readiness check returned HTTP {res.status_code}.")
                return {
                    "connected": True,
                    "status": "connected",
                    "url": self.base_url,
                    "ready_text": res.text.strip()[:100],
                }
        except LokiError:
            raise
        except httpx.TimeoutException as exc:
            raise LokiError("Connection to Loki timed out.", 504) from exc
        except httpx.HTTPError as exc:
            raise LokiError(
                f"Unable to reach Loki at {self.base_url}: {exc.__class__.__name__}.",
                502,
            ) from exc

    async def list_label_values(self, label: str = "service") -> list[str]:
        self._ensure_configured()
        try:
            async with self._client() as client:
                res = await client.get(f"/loki/api/v1/label/{label}/values")
                if res.status_code >= 400:
                    return []
                return list((res.json() or {}).get("data") or [])
        except (httpx.HTTPError, ValueError):
            return []

    async def query_logs(
        self,
        *,
        logql: str,
        minutes: int = 60,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        self._ensure_configured()
        if not logql.strip():
            raise LokiError("A LogQL stream selector query is required.", status_code=400)
        bounded_limit = max(1, min(limit, 500))
        end_ns = int(time.time() * 1_000_000_000)
        start_ns = end_ns - max(1, min(minutes, 1440)) * 60 * 1_000_000_000

        try:
            async with self._client() as client:
                res = await client.get(
                    "/loki/api/v1/query_range",
                    params={
                        "query": logql.strip(),
                        "start": str(start_ns),
                        "end": str(end_ns),
                        "limit": bounded_limit,
                        "direction": "backward",
                    },
                )
                if res.status_code >= 400:
                    raise LokiError(f"Loki query returned HTTP {res.status_code}.")
                payload = res.json()
                streams = (payload.get("data") or {}).get("result") or []
                entries: list[dict[str, Any]] = []
                for stream in streams:
                    labels = stream.get("stream") or {}
                    for ts_ns, line in stream.get("values") or []:
                        iso_ts = datetime.fromtimestamp(
                            int(ts_ns) / 1_000_000_000, tz=timezone.utc
                        ).isoformat()
                        entries.append(
                            {
                                "timestamp": iso_ts,
                                "labels": labels,
                                "line": str(line)[:4000],
                            }
                        )
                entries.sort(key=lambda item: item["timestamp"], reverse=True)
                return entries[:bounded_limit]
        except LokiError:
            raise
        except (ValueError, KeyError) as exc:
            raise LokiError("Unexpected Loki query response format.", 502) from exc
        except httpx.TimeoutException as exc:
            raise LokiError("Loki log query timed out.", 504) from exc
        except httpx.HTTPError as exc:
            raise LokiError(f"Loki query failed: {exc.__class__.__name__}.", 502) from exc
