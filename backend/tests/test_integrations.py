from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import register_and_get_csrf


def test_integrations_crud_and_secret_rejection(
    client: TestClient,
    owner_credentials: dict[str, str],
) -> None:
    csrf = register_and_get_csrf(client, owner_credentials)
    headers = {"X-CSRF-Token": csrf}

    # Empty initially
    initial = client.get("/api/v1/integrations")
    assert initial.status_code == 200
    assert initial.json() == []

    # Reject raw token-like credential_reference
    secret_attempt = client.post(
        "/api/v1/integrations",
        headers=headers,
        json={
            "integration_type": "github",
            "connection_name": "Personal GitHub",
            "endpoint_url": "https://api.github.com",
            "credential_reference": "ghp_1234567890abcdefghij",
        },
    )
    assert secret_attempt.status_code == 422

    # Reject embedded credentials in endpoint_url
    embedded_creds = client.post(
        "/api/v1/integrations",
        headers=headers,
        json={
            "integration_type": "jenkins",
            "connection_name": "Main Jenkins",
            "endpoint_url": "https://admin:secret@jenkins.local:8080",
            "credential_reference": "JENKINS_API_TOKEN",
        },
    )
    assert embedded_creds.status_code == 422

    # Create valid non-secret config
    create_res = client.post(
        "/api/v1/integrations",
        headers=headers,
        json={
            "integration_type": "jenkins",
            "connection_name": "Primary Jenkins",
            "endpoint_url": "https://jenkins.example.local",
            "credential_reference": "JENKINS_API_TOKEN",
        },
    )
    assert create_res.status_code == 201
    created = create_res.json()
    assert created["connection_status"] == "not_connected"
    integration_id = created["id"]

    # Get by ID
    get_res = client.get(f"/api/v1/integrations/{integration_id}")
    assert get_res.status_code == 200
    assert get_res.json()["connection_name"] == "Primary Jenkins"

    # CSRF enforced on DELETE
    assert client.delete(f"/api/v1/integrations/{integration_id}").status_code == 403

    # Delete succeeds
    del_res = client.delete(
        f"/api/v1/integrations/{integration_id}", headers=headers
    )
    assert del_res.status_code == 204
    assert client.get(f"/api/v1/integrations/{integration_id}").status_code == 404
