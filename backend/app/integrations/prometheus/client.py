from __future__ import annotations

import time
from typing import Any

import httpx


class PrometheusError(Exception):
    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


# Curated, read-only PromQL templates for standard Node Exporter metrics.
METRIC_QUERIES: dict[str, str] = {
    "cpu_percent": '100 - (avg by (instance) (rate(node_cpu_seconds_total{mode="idle"}[5m])) * 100)',
    "memory_percent": '(1 - (node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes)) * 100',
    "disk_percent": '(1 - (node_filesystem_avail_bytes{fstype!~"tmpfs|overlay"} / node_filesystem_size_bytes{fstype!~"tmpfs|overlay"})) * 100',
    "instance_up": "up",
    "network_rx_bps": 'rate(node_network_receive_bytes_total{device!="lo"}[5m])',
    "network_tx_bps": 'rate(node_network_transmit_bytes_total{device!="lo"}[5m])',
}


class PrometheusClient:
    """Async read-only adapter for the Prometheus HTTP API."""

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
            raise PrometheusError("Prometheus URL is not configured.", status_code=400)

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
                ready = await client.get("/-/ready")
                if ready.status_code >= 400:
                    raise PrometheusError(f"Prometheus readiness check returned HTTP {ready.status_code}.")
                targets_res = await client.get("/api/v1/targets")
                active_targets = 0
                up_targets = 0
                if targets_res.status_code == 200:
                    active = (targets_res.json().get("data") or {}).get("activeTargets") or []
                    active_targets = len(active)
                    up_targets = sum(1 for t in active if t.get("health") == "up")
                return {
                    "connected": True,
                    "status": "connected",
                    "url": self.base_url,
                    "active_targets": active_targets,
                    "up_targets": up_targets,
                }
        except PrometheusError:
            raise
        except httpx.TimeoutException as exc:
            raise PrometheusError("Connection to Prometheus timed out.", 504) from exc
        except httpx.HTTPError as exc:
            raise PrometheusError(
                f"Unable to reach Prometheus at {self.base_url}: {exc.__class__.__name__}.",
                502,
            ) from exc

    async def query_instant(self, promql: str) -> list[dict[str, Any]]:
        self._ensure_configured()
        try:
            async with self._client() as client:
                res = await client.get("/api/v1/query", params={"query": promql})
                if res.status_code >= 400:
                    raise PrometheusError(f"Prometheus query returned HTTP {res.status_code}.")
                payload = res.json()
                if payload.get("status") != "success":
                    raise PrometheusError(payload.get("error") or "Prometheus query failed.")
                results = (payload.get("data") or {}).get("result") or []
                return [
                    {
                        "metric": item.get("metric") or {},
                        "timestamp": item["value"][0] if item.get("value") else None,
                        "value": float(item["value"][1]) if item.get("value") else None,
                    }
                    for item in results
                ]
        except PrometheusError:
            raise
        except (ValueError, KeyError, IndexError) as exc:
            raise PrometheusError("Unexpected Prometheus query response format.", 502) from exc
        except httpx.TimeoutException as exc:
            raise PrometheusError("Prometheus query timed out.", 504) from exc
        except httpx.HTTPError as exc:
            raise PrometheusError(f"Prometheus request failed: {exc.__class__.__name__}.", 502) from exc

    async def query_range(
        self,
        promql: str,
        minutes: int = 60,
        step: str = "60s",
    ) -> list[dict[str, Any]]:
        self._ensure_configured()
        end = int(time.time())
        start = end - max(5, min(minutes, 1440)) * 60
        try:
            async with self._client() as client:
                res = await client.get(
                    "/api/v1/query_range",
                    params={"query": promql, "start": start, "end": end, "step": step},
                )
                if res.status_code >= 400:
                    raise PrometheusError(f"Prometheus range query returned HTTP {res.status_code}.")
                payload = res.json()
                if payload.get("status") != "success":
                    raise PrometheusError(payload.get("error") or "Prometheus range query failed.")
                results = (payload.get("data") or {}).get("result") or []
                series: list[dict[str, Any]] = []
                for item in results[:10]:
                    series.append(
                        {
                            "metric": item.get("metric") or {},
                            "points": [
                                {"timestamp": pt[0], "value": float(pt[1])}
                                for pt in (item.get("values") or [])[-120:]
                            ],
                        }
                    )
                return series
        except PrometheusError:
            raise
        except (ValueError, KeyError, IndexError) as exc:
            raise PrometheusError("Unexpected Prometheus range response format.", 502) from exc
        except httpx.TimeoutException as exc:
            raise PrometheusError("Prometheus range query timed out.", 504) from exc
        except httpx.HTTPError as exc:
            raise PrometheusError(f"Prometheus range request failed: {exc.__class__.__name__}.", 502) from exc

    async def get_summary_metrics(self) -> dict[str, Any]:
        """Query standard metrics without crashing if an exporter metric is absent."""
        summary: dict[str, Any] = {}
        for key, query in METRIC_QUERIES.items():
            summary[key] = await self.query_instant(query)
        return summary
