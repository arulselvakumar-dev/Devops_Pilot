from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import register_and_get_csrf


def test_dashboard_overview_reports_honest_unavailable_states(
    client: TestClient,
    owner_credentials: dict[str, str],
) -> None:
    register_and_get_csrf(client, owner_credentials)

    res = client.get("/api/v1/dashboard/overview")
    assert res.status_code == 200
    data = res.json()

    assert data["backend_status"] == "healthy"
    assert data["database_status"] == "healthy"
    assert data["total_configured_integrations"] == 0

    # Zero fabricated stats
    assert data["total_deployments"]["value"] is None
    assert data["total_deployments"]["status"] == "data_unavailable"
    assert data["successful_deployments"]["value"] is None
    assert data["failed_deployments"]["value"] is None
    assert data["running_containers"]["status"] == "not_connected"
    assert data["jenkins_status"]["status"] == "not_connected"
    assert data["aws_connection_status"]["status"] == "not_connected"
    assert data["monitoring_status"]["status"] == "not_connected"
    assert len(data["integrations"]) == 6


def test_dashboard_activities_returns_real_persisted_events(
    client: TestClient,
    owner_credentials: dict[str, str],
) -> None:
    register_and_get_csrf(client, owner_credentials)

    res = client.get("/api/v1/dashboard/activities")
    assert res.status_code == 200
    activities = res.json()
    assert len(activities) >= 1
    assert activities[0]["activity_type"] == "auth.owner_registered"
