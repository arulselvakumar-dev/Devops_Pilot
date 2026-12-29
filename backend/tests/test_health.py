from __future__ import annotations

from fastapi.testclient import TestClient


def test_app_root_and_security_headers(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    body = response.json()
    assert body["service"] == "DevOpsPilot"
    assert "X-Request-ID" in response.headers
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"


def test_health_endpoint(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "healthy"
    assert body["service"] == "DevOpsPilot"
    assert isinstance(body["uptime_seconds"], (int, float))


def test_database_health_endpoint_healthy(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr("app.api.v1.health.check_database_connection", lambda _s: (True, None))
    response = client.get("/api/v1/health/database")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "healthy"
    assert body["connected"] is True
    assert body["error"] is None
