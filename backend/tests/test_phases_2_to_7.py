from __future__ import annotations

from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import httpx
import pytest
from botocore.exceptions import ClientError, NoCredentialsError
from docker.errors import NotFound as DockerNotFound
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.integrations.aws.client import AwsClientAdapter, AwsIntegrationError
from app.integrations.docker.client import DockerClientAdapter, DockerIntegrationError
from app.integrations.alertmanager.client import AlertmanagerClient
from app.integrations.github.client import GitHubClient
from app.integrations.grafana.client import GrafanaClient
from app.integrations.jenkins.client import JenkinsClient, JenkinsError
from app.integrations.loki.client import LokiClient
from app.integrations.prometheus.client import PrometheusClient
from app.main import create_app
from app.services.command_executor import (
    CommandExecutionError,
    build_command_argv,
    execute_allowlisted_command,
    list_allowed_commands,
)
from app.services.deployment_orchestrator import run_deployment_orchestration, run_rollback
from app.services.troubleshooting_service import analyze_issue
from app.storage.runtime_store import RuntimeStore


def _no_db_settings(**overrides) -> Settings:
    data = {
        "APP_ENV": "development",
        "DATABASE_ENABLED": False,
        "DATABASE_URL": "",
        "JWT_SECRET_KEY": "test-phase2to7-secret-key-at-least-32-chars-long",
        "CORS_ORIGINS": "http://localhost:5173",
        "COOKIE_SECURE": False,
        "RATE_LIMIT_ENABLED": False,
        # Isolate unit tests from CI runner environment variables (e.g. Jenkins injects JENKINS_URL)
        "JENKINS_URL": "",
        "JENKINS_USERNAME": "",
        "JENKINS_API_TOKEN": "",
        "GITHUB_TOKEN": "",
        "DOCKER_HOST": "",
        "PROMETHEUS_URL": "",
        "GRAFANA_URL": "",
        "GRAFANA_SERVICE_ACCOUNT_TOKEN": "",
        "ALERTMANAGER_URL": "",
        "LOKI_URL": "",
    }
    data.update(overrides)
    return Settings(_env_file=None, **data)


# --- Phase 2: Jenkins & GitHub ---
@pytest.mark.anyio
async def test_jenkins_connection_jobs_trigger_and_console_mock() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/api/json" and "jobs[" not in str(request.url.query):
            return httpx.Response(
                200,
                json={"mode": "NORMAL", "nodeName": "built-in", "numExecutors": 2, "useSecurity": True},
                headers={"X-Jenkins": "2.462.3"},
            )
        if path == "/api/json":
            return httpx.Response(
                200,
                json={
                    "jobs": [
                        {
                            "name": "backend-ci",
                            "url": "https://jenkins.example.com/job/backend-ci/",
                            "color": "blue",
                            "buildable": True,
                            "lastBuild": {"number": 42, "result": "SUCCESS", "duration": 12000, "timestamp": 1000},
                        }
                    ]
                },
            )
        if path == "/crumbIssuer/api/json":
            return httpx.Response(200, json={"crumbRequestField": "Jenkins-Crumb", "crumb": "abc123"})
        if path == "/job/backend-ci/buildWithParameters" and request.method == "POST":
            assert request.headers.get("Jenkins-Crumb") == "abc123"
            return httpx.Response(201, headers={"Location": "https://jenkins.example.com/queue/item/99/"})
        if path == "/queue/item/99/api/json":
            return httpx.Response(
                200,
                json={"executable": {"number": 43, "url": "https://jenkins.example.com/job/backend-ci/43/"}},
            )
        if path == "/job/backend-ci/43/logText/progressiveText":
            return httpx.Response(
                200,
                text="Started by user devops\nBuild succeeded\n",
                headers={"X-Text-Size": "40", "X-More-Data": "false"},
            )
        return httpx.Response(404)

    jk = JenkinsClient(
        "https://jenkins.example.com",
        "ci_user",
        "secret_token_never_leaked",
        transport=httpx.MockTransport(handler),
    )
    info = await jk.test_connection()
    assert info["connected"] is True
    assert info["jenkins_version"] == "2.462.3"

    jobs = await jk.list_jobs()
    assert jobs[0]["name"] == "backend-ci"
    assert jobs[0]["last_build"]["number"] == 42

    trig = await jk.trigger_build("backend-ci", {"BRANCH": "main"})
    assert trig["queue_id"] == "99"

    polled = await jk.poll_queue_item("99", max_attempts=1, interval_seconds=0)
    assert polled["status"] == "started"
    assert polled["build_number"] == 43

    console = await jk.get_console_output("backend-ci", 43)
    assert "Build succeeded" in console["text"]


@pytest.mark.anyio
async def test_jenkins_invalid_credentials_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401)

    jk = JenkinsClient(
        "https://jenkins.example.com",
        "bad",
        "bad",
        transport=httpx.MockTransport(handler),
    )
    with pytest.raises(JenkinsError) as exc:
        await jk.test_connection()
    assert "401" in exc.value.message


@pytest.mark.anyio
async def test_github_connection_and_branches_mock() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/user":
            return httpx.Response(200, json={"login": "octocat"}, headers={"X-RateLimit-Remaining": "4999"})
        if request.url.path == "/repos/octocat/demo/branches":
            return httpx.Response(200, json=[{"name": "main", "commit": {"sha": "deadbeef"}, "protected": True}])
        return httpx.Response(404)

    gh = GitHubClient(token="dummy-test-token", transport=httpx.MockTransport(handler))
    res = await gh.test_connection()
    assert res["connected"] is True
    assert res["login"] == "octocat"
    branches = await gh.list_branches("octocat", "demo")
    assert branches[0]["name"] == "main"


# --- Phase 3: Docker & Safe Command Execution ---
def test_docker_adapter_mock_and_security_rules() -> None:
    fake_client = MagicMock()
    fake_client.ping.return_value = True
    fake_client.version.return_value = {"Version": "27.3.1", "ApiVersion": "1.47"}
    fake_client.info.return_value = {"OperatingSystem": "Linux", "Architecture": "x86_64", "Containers": 2, "ContainersRunning": 1, "Images": 4}

    fake_container = MagicMock()
    fake_container.short_id = "abc123"
    fake_container.id = "abc123def456"
    fake_container.name = "web"
    fake_container.status = "running"
    fake_container.image.tags = ["nginx:1.27"]
    fake_container.attrs = {"Created": "2026-01-01", "Config": {"Image": "nginx:1.27"}, "NetworkSettings": {"Ports": {}}}
    fake_container.logs.return_value = b"nginx started\n"
    fake_client.containers.list.return_value = [fake_container]
    fake_client.containers.get.return_value = fake_container

    adapter = DockerClientAdapter(client_override=fake_client)
    info = adapter.test_connection()
    assert info["connected"] is True
    assert info["version"] == "27.3.1"

    containers = adapter.list_containers()
    assert containers[0]["name"] == "web"
    assert containers[0]["image"] == "nginx:1.27"

    # Regression: deleted/pruned image (c.image raises 404) must not crash list_containers
    type(fake_container).image = property(
        lambda _self: (_ for _ in ()).throw(DockerNotFound("No such image"))
    )
    containers_with_missing_img = adapter.list_containers()
    assert containers_with_missing_img[0]["image"] == "nginx:1.27"

    logs = adapter.get_container_logs("abc123")
    assert "nginx started" in logs["logs"]

    # Port 2375 unencrypted TCP blocked for arbitrary/spoofed hosts
    for blocked_url in [
        "tcp://10.0.0.5:2375",
        "tcp://docker-proxy.evil.com:2375",
        "tcp://evil@docker-proxy:2375",
        "tcp://docker-proxy:2375/extra",
    ]:
        unsafe = DockerClientAdapter(base_url=blocked_url)
        with pytest.raises(DockerIntegrationError) as exc:
            unsafe.test_connection()
        assert "2375" in exc.value.message

    # Internal Compose read-only docker-proxy hostname IS permitted
    with patch("app.integrations.docker.client.docker.DockerClient") as mock_dc:
        mock_dc.return_value = fake_client
        proxy_adapter = DockerClientAdapter(base_url="tcp://docker-proxy:2375")
        assert proxy_adapter.test_connection()["connected"] is True
        mock_dc.assert_called_once_with(base_url="tcp://docker-proxy:2375", timeout=15)

    # Read-only proxy 403 maps cleanly on mutating container actions
    from docker.errors import APIError
    from requests import Response

    resp_403 = Response()
    resp_403.status_code = 403
    fake_container.stop.side_effect = APIError("Forbidden", response=resp_403)
    with pytest.raises(DockerIntegrationError) as exc_ro:
        adapter.container_action("abc123", "stop")
    assert exc_ro.value.status_code == 403
    assert "read-only" in exc_ro.value.message.lower()

    # Missing container returns 404
    fake_client.containers.get.side_effect = DockerNotFound("missing")
    with pytest.raises(DockerIntegrationError) as exc2:
        adapter.get_container_details("missing")
    assert exc2.value.status_code == 404


def test_command_allowlist_and_injection_prevention() -> None:
    allowed = list_allowed_commands()
    assert any(c["command_id"] == "docker_ps" for c in allowed)
    assert any(c["command_id"] == "docker_compose_ps" for c in allowed)

    # Disallowed arbitrary command rejected
    with pytest.raises(CommandExecutionError) as exc:
        build_command_argv("rm_rf_root")
    assert exc.value.status_code == 403

    # Shell injection metacharacters rejected
    for bad_target in ["web; rm -rf /", "web && whoami", "$(id)", "../etc/passwd", "web|cat"]:
        with pytest.raises(CommandExecutionError):
            build_command_argv("docker_logs", target=bad_target)

    # Destructive command requires confirmation
    with pytest.raises(CommandExecutionError) as exc_confirm:
        build_command_argv("docker_pull", target="nginx:1.27", confirmed=False)
    assert "confirmation" in exc_confirm.value.message.lower()

    # Valid confirmed pull produces safe argv array
    argv, cwd, _ = build_command_argv("docker_pull", target="nginx:1.27", confirmed=True)
    assert argv == ["docker", "pull", "nginx:1.27"]
    assert cwd is None

    # Execute unknown command via high-level API helper raises 403
    with pytest.raises(CommandExecutionError):
        execute_allowlisted_command("bash")


# --- Phase 4: AWS EC2 & ECR ---
def test_aws_adapter_mock_and_error_handling() -> None:
    mock_session = MagicMock()
    mock_sts = MagicMock()
    mock_sts.get_caller_identity.return_value = {"Account": "123456789012", "Arn": "arn:aws:iam::123456789012:role/devopspilot"}

    mock_ec2 = MagicMock()
    mock_ec2.describe_instance_status.return_value = {
        "InstanceStatuses": [
            {"InstanceId": "i-0123456789abcdef0", "SystemStatus": {"Status": "ok"}, "InstanceStatus": {"Status": "ok"}}
        ]
    }
    mock_paginator = MagicMock()
    mock_paginator.paginate.return_value = [
        {
            "Reservations": [
                {
                    "Instances": [
                        {
                            "InstanceId": "i-0123456789abcdef0",
                            "InstanceType": "t3.medium",
                            "State": {"Name": "running"},
                            "Placement": {"AvailabilityZone": "ap-south-1a"},
                            "PrivateIpAddress": "10.0.1.10",
                            "LaunchTime": datetime(2026, 1, 1, tzinfo=timezone.utc),
                            "Tags": [{"Key": "Name", "Value": "devopspilot-host"}],
                        }
                    ]
                }
            ]
        }
    ]
    mock_ec2.get_paginator.return_value = mock_paginator

    mock_ecr = MagicMock()
    mock_ecr.describe_repositories.return_value = {
        "repositories": [
            {
                "repositoryName": "devopspilot-api",
                "repositoryUri": "123456789012.dkr.ecr.ap-south-1.amazonaws.com/devopspilot-api",
                "repositoryArn": "arn:aws:ecr:ap-south-1:123456789012:repository/devopspilot-api",
                "imageTagMutability": "IMMUTABLE",
                "createdAt": datetime(2026, 1, 1, tzinfo=timezone.utc),
            }
        ]
    }
    mock_ecr.describe_images.return_value = {
        "imageDetails": [
            {
                "imageDigest": "sha256:abcdef1234567890",
                "imageTags": ["v1.0.0"],
                "imageSizeInBytes": 123456,
                "imagePushedAt": datetime(2026, 1, 2, tzinfo=timezone.utc),
            }
        ]
    }

    def client_factory(service_name, config=None):
        return {"sts": mock_sts, "ec2": mock_ec2, "ecr": mock_ecr}[service_name]

    mock_session.client.side_effect = client_factory
    aws = AwsClientAdapter(region="ap-south-1", session_override=mock_session)

    conn = aws.test_connection()
    assert conn["connected"] is True
    assert conn["account_masked"] == "****9012"

    instances = aws.list_instances()
    assert instances[0]["name"] == "devopspilot-host"
    assert instances[0]["system_status"] == "ok"

    repos = aws.list_ecr_repositories()
    assert repos[0]["repository_name"] == "devopspilot-api"

    images = aws.list_ecr_images("devopspilot-api")
    assert images[0]["image_tags"] == ["v1.0.0"]

    # Terminate is explicitly forbidden
    with pytest.raises(AwsIntegrationError):
        aws.instance_action("i-0123456789abcdef0", "terminate")

    # NoCredentialsError mapped cleanly
    mock_sts.get_caller_identity.side_effect = NoCredentialsError()
    with pytest.raises(AwsIntegrationError) as exc:
        aws.test_connection()
    assert "credentials" in exc.value.message.lower()

    # AccessDenied mapped cleanly
    mock_sts.get_caller_identity.side_effect = ClientError(
        {"Error": {"Code": "AccessDenied", "Message": "Denied"}}, "GetCallerIdentity"
    )
    with pytest.raises(AwsIntegrationError) as exc2:
        aws.test_connection()
    assert "AccessDenied" in exc2.value.message


# --- Phase 5: Monitoring & Loki ---
@pytest.mark.anyio
async def test_monitoring_clients_mock() -> None:
    def prom_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/-/ready":
            return httpx.Response(200, text="Prometheus Server is Ready.")
        if request.url.path == "/api/v1/targets":
            return httpx.Response(200, json={"data": {"activeTargets": [{"health": "up"}, {"health": "down"}]}})
        if request.url.path == "/api/v1/query":
            return httpx.Response(200, json={"status": "success", "data": {"result": [{"metric": {"instance": "node1"}, "value": [1700000000, "42.5"]}]}})
        return httpx.Response(404)

    prom = PrometheusClient("http://prom.local:9090", transport=httpx.MockTransport(prom_handler))
    assert (await prom.test_connection())["up_targets"] == 1
    assert (await prom.query_instant("up"))[0]["value"] == 42.5

    def graf_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/health":
            return httpx.Response(200, json={"version": "11.4.0", "database": "ok"})
        if request.url.path == "/api/search":
            return httpx.Response(200, json=[{"uid": "ec2-ov", "title": "EC2 Overview", "url": "/d/ec2-ov/ec2"}])
        return httpx.Response(404)

    graf = GrafanaClient("http://graf.local:3000", "tok", transport=httpx.MockTransport(graf_handler))
    assert (await graf.test_connection())["version"] == "11.4.0"
    assert (await graf.list_dashboards())[0]["uid"] == "ec2-ov"

    def am_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v2/alerts":
            return httpx.Response(200, json=[{"fingerprint": "fp1", "labels": {"alertname": "HighCPU", "severity": "warning"}, "status": {"state": "active"}, "annotations": {"summary": "CPU > 85%"}}])
        return httpx.Response(200, json={"versionInfo": {"version": "0.27"}, "cluster": {"status": "ready"}})

    am = AlertmanagerClient("http://am.local:9093", transport=httpx.MockTransport(am_handler))
    assert (await am.test_connection())["connected"] is True
    assert (await am.list_alerts())[0]["name"] == "HighCPU"

    def loki_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/ready":
            return httpx.Response(200, text="ready")
        if request.url.path == "/loki/api/v1/query_range":
            return httpx.Response(200, json={"data": {"result": [{"stream": {"service": "api"}, "values": [["1700000000000000000", "server started"]]}]}})
        return httpx.Response(404)

    loki = LokiClient("http://loki.local:3100", transport=httpx.MockTransport(loki_handler))
    assert (await loki.test_connection())["connected"] is True
    logs = await loki.query_logs(logql='{service="api"}')
    assert logs[0]["line"] == "server started"


# --- Phase 6: Deployment Orchestration, Rollback & Troubleshooting ---
@pytest.mark.anyio
async def test_deployment_validation_failure_and_rollback() -> None:
    store = RuntimeStore(_no_db_settings())

    # Fails honestly when Jenkins isn't configured
    failed = await run_deployment_orchestration(
        store=store,
        repository="owner/app",
        branch="main",
        jenkins_job="app-ci",
        ecr_repository="app-repo",
        image_tag="v1.0.0",
        target_ec2_instance_id="i-12345",
    )
    assert failed["status"] == "failed"
    assert "Jenkins is not configured" in failed["error_details"]

    # Succeeds validation through mocked Jenkins + AWS (missing health URL stays honest!)
    fake_jk = MagicMock()
    async def _trig(*a, **kw):
        return {"triggered": True, "queue_id": "1"}
    async def _poll(*a, **kw):
        return {"status": "started", "build_number": 7}
    fake_jk.trigger_build = _trig
    fake_jk.poll_queue_item = _poll

    fake_aws = MagicMock()
    fake_aws.region = "ap-south-1"
    fake_aws.list_ecr_images.return_value = [{"image_tags": ["v1.0.0"], "image_digest": "sha256:1234567890"}]
    fake_aws.list_instances.return_value = [{"instance_id": "i-12345", "state": "running"}]

    dep = await run_deployment_orchestration(
        store=store,
        repository="owner/app",
        branch="main",
        jenkins_job="app-ci",
        ecr_repository="app-repo",
        image_tag="v1.0.0",
        target_ec2_instance_id="i-12345",
        jenkins_client=fake_jk,
        aws_client=fake_aws,
    )
    assert dep["status"] == "awaiting_rollout_verification"
    assert dep["jenkins_build_number"] == 7

    # Rollback requires confirmation
    with pytest.raises(ValueError):
        await run_rollback(store=store, previous_deployment_id=dep["id"], confirmed=False, aws_client=fake_aws)

    rb = await run_rollback(store=store, previous_deployment_id=dep["id"], confirmed=True, aws_client=fake_aws)
    assert rb["status"] == "rollback_ready"
    assert rb["rollback_of"] == dep["id"]


def test_troubleshooting_analyzer() -> None:
    res = analyze_issue("Jenkins returned 403 No valid crumb included")
    assert res["category"] == "jenkins"
    assert "disabled" in res["auto_remediation"]

    oom = analyze_issue("Container exited with exit code 137 OOM")
    assert oom["category"] == "container_startup"


# --- Phase 7: API Security, Readiness, Rate Limiting & Secret Masking ---
def test_api_no_secret_leak_readiness_and_confirmations() -> None:
    app = create_app(_no_db_settings())
    with TestClient(app) as client:
        # Readiness check
        ready = client.get("/api/v1/health/ready")
        assert ready.status_code == 200
        assert ready.json()["status"] == "ready"

        # Save Jenkins config with secret; API must never return the token
        save = client.put(
            "/api/v1/jenkins/config",
            json={"url": "https://jenkins.example.com", "username": "ci", "api_token": "SUPER_SECRET_TOKEN_XYZ"},
        )
        assert save.status_code == 200
        assert "SUPER_SECRET_TOKEN_XYZ" not in save.text
        assert save.json()["config"]["has_secret"] is True

        # Command execute rejects unknown commands and unconfirmed destructive commands
        assert client.post("/api/v1/commands/execute", json={"command_id": "cat_etc_passwd"}).status_code == 403
        assert client.post("/api/v1/commands/execute", json={"command_id": "docker_pull", "target": "alpine:3.20", "confirm": False}).status_code == 400

        # Container remove & EC2 stop require confirmation
        assert client.post("/api/v1/docker/containers/abc/action", json={"action": "remove", "confirm": False}).status_code == 400
        assert client.post("/api/v1/aws/ec2/instances/i-123/action", json={"action": "stop", "confirm": False}).status_code == 400

        # Deployment trigger requires confirmation
        dep = client.post(
            "/api/v1/deployments/execute",
            json={
                "repository": "o/r",
                "branch": "main",
                "jenkins_job": "j",
                "ecr_repository": "r",
                "image_tag": "v1",
                "target_ec2_instance_id": "i-123",
                "confirm": False,
            },
        )
        assert dep.status_code == 400


def test_rate_limiter_blocks_excess_requests() -> None:
    app = create_app(_no_db_settings(RATE_LIMIT_ENABLED=True, RATE_LIMIT_PER_MINUTE=10))
    with TestClient(app) as client:
        statuses = [client.get("/api/v1/commands/allowed").status_code for _ in range(12)]
        assert 429 in statuses


def test_privileged_endpoints_require_auth_when_db_enabled() -> None:
    app = create_app(
        Settings(
            APP_ENV="test",
            DATABASE_ENABLED=True,
            DATABASE_URL="sqlite+pysqlite:///:memory:",
            JWT_SECRET_KEY="test-auth-required-secret-key-at-least-32-chars",
            CORS_ORIGINS="http://localhost:5173",
            COOKIE_SECURE=False,
        )
    )
    with TestClient(app) as client:
        assert client.get("/api/v1/jenkins/config").status_code == 401
        assert client.get("/api/v1/docker/config").status_code == 401
        assert client.get("/api/v1/aws/config").status_code == 401
        assert client.get("/api/v1/commands/allowed").status_code == 401
