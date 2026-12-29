from __future__ import annotations

from typing import Any

TROUBLESHOOTING_RULES: list[dict[str, Any]] = [
    {
        "category": "jenkins",
        "keywords": ["jenkins", "crumb", "401", "403", "groovy", "executor", "queue"],
        "summary": "Jenkins CI connectivity, authentication, or build pipeline failure.",
        "possible_causes": [
            "Invalid or revoked Jenkins API token (or password used instead of token).",
            "Jenkins CSRF protection enabled without a matching crumb/session.",
            "Dedicated Jenkins account lacks Job/Build or Overall/Read permissions.",
            "Groovy syntax error, missing credentials ID, or offline build agent.",
        ],
        "diagnostic_checks": [
            "Run Test Connection on the Jenkins page to verify auth and version headers.",
            "Inspect Jenkins build console logs around the first error line.",
            "Confirm build agent executors are online and match pipeline agent labels.",
        ],
        "safe_commands": [
            "Review Jenkinsfile stage syntax in Git before re-triggering.",
            "Use the DevOpsPilot Jenkins Console Viewer to inspect progressiveText output.",
        ],
        "resolution_steps": [
            "1. Rotate/verify the Jenkins API token in backend configuration (never in frontend).",
            "2. Confirm folder/job RBAC permissions for the service account.",
            "3. Fix pipeline stage or parameter errors in the repository and trigger a fresh build.",
        ],
    },
    {
        "category": "docker_build",
        "keywords": ["dockerfile", "build failed", "no space left", "docker build", "manifest unknown"],
        "summary": "Docker image build or registry image reference failure.",
        "possible_causes": [
            "Invalid Dockerfile instruction or missing file in build context.",
            "Exhausted disk space on the Docker host.",
            "Private base image pull failed due to missing/expired registry authentication.",
            "Build path outside authorized DOCKER_ALLOWED_BUILD_ROOTS.",
        ],
        "diagnostic_checks": [
            "Inspect Docker version and disk usage on the host.",
            "Verify the Dockerfile and .dockerignore exist in the authorized build directory.",
            "Confirm base image tags exist and are pinned accurately.",
        ],
        "safe_commands": ["docker version", "docker images", "docker ps -a"],
        "resolution_steps": [
            "1. Re-run with corrected Dockerfile paths and verify DOCKER_ALLOWED_BUILD_ROOTS.",
            "2. Check registry login state on the build host (or CI agent for ECR).",
            "3. Reclaim unused layers manually only after reviewing images.",
        ],
    },
    {
        "category": "container_startup",
        "keywords": ["container", "exit code", "oom", "137", "139", "port is already allocated", "crash"],
        "summary": "Docker container crashed on startup or failed to bind resources.",
        "possible_causes": [
            "Missing required environment variable or invalid application config (exit code 1).",
            "Out-of-memory termination by Linux OOM killer (exit code 137).",
            "Host port conflict with another running process or container.",
            "Incorrect volume mount permissions or missing dependency service.",
        ],
        "diagnostic_checks": [
            "Inspect container exit code, restart count, and OOMKilled flag.",
            "Read the last 200 lines of container stdout/stderr logs.",
            "Check published port mappings across existing containers.",
        ],
        "safe_commands": ["docker ps", "docker logs --tail 200 <container>", "docker inspect <container>", "docker stats --no-stream"],
        "resolution_steps": [
            "1. Fix missing config/env variables or port mapping conflict.",
            "2. Increase memory limit if OOMKilled is true.",
            "3. Restart the container and verify health endpoint response.",
        ],
    },
    {
        "category": "ec2_connection",
        "keywords": ["ec2", "aws", "nocredentials", "unauthorizedoperation", "accessdenied", "expiredtoken", "boto3"],
        "summary": "AWS authentication, IAM permission, or EC2 connectivity failure.",
        "possible_causes": [
            "Missing IAM Instance Profile, AWS_PROFILE, or environment credentials.",
            "Expired temporary STS/SSO session token.",
            "IAM policy missing required EC2/ECR describe or lifecycle action.",
            "Selected AWS region does not contain the target instance or repository.",
        ],
        "diagnostic_checks": [
            "Run AWS Connection Test (STS GetCallerIdentity) on the AWS Infrastructure page.",
            "Compare selected AWS region against the EC2 instance's region.",
            "Check CloudTrail or exact denied action code.",
        ],
        "safe_commands": ["Verify AWS region and IAM policy grants (avoid AdministratorAccess)."],
        "resolution_steps": [
            "1. Re-authenticate local AWS SSO/profile or attach EC2 IAM role.",
            "2. Add only the minimal missing IAM action (least privilege).",
            "3. Refresh EC2 instance list and verify system/instance status checks.",
        ],
    },
    {
        "category": "deployment_or_health",
        "keywords": ["deployment", "ecr", "rollback", "health check", "502", "503", "connection refused"],
        "summary": "Deployment prerequisite, ECR verification, or application health-check failure.",
        "possible_causes": [
            "Jenkins build succeeded without pushing the expected tag to Amazon ECR.",
            "Target EC2 instance is stopped or unreachable.",
            "Application binds to 127.0.0.1 instead of 0.0.0.0 inside container.",
            "Security group or reverse proxy blocks health-check port.",
        ],
        "diagnostic_checks": [
            "Verify the exact image tag exists inside the Amazon ECR repository.",
            "Confirm EC2 instance state is 'running' and status checks pass.",
            "Inspect container logs and health endpoint URL.",
        ],
        "safe_commands": ["docker ps", "docker logs --tail 200 <container>"],
        "resolution_steps": [
            "1. Confirm CI pipeline tags and pushes the expected image to ECR.",
            "2. Verify target port binding, environment variables, and Security Group rules.",
            "3. If a previous verified deployment exists, trigger a confirmed rollback.",
        ],
    },
    {
        "category": "prometheus",
        "keywords": ["prometheus", "grafana", "alertmanager", "loki", "scrape", "metric", "promql", "logql"],
        "summary": "Observability stack connectivity, scraping, or query failure.",
        "possible_causes": [
            "Prometheus/Grafana/Alertmanager/Loki service is stopped or unreachable on configured URL.",
            "Internal firewall or Security Group blocks scrape ports (9090, 9100, 8080, 9093, 3100).",
            "Grafana service account token missing or expired.",
            "Host clock skew causing empty range query results.",
        ],
        "diagnostic_checks": [
            "Run Test Connection for each monitoring component on the Monitoring / Logs page.",
            "Verify Node Exporter and cAdvisor targets are 'up' in Prometheus.",
            "Confirm host NTP time synchronization.",
        ],
        "safe_commands": ["Verify container status with docker ps (never expose monitoring ports publicly)."],
        "resolution_steps": [
            "1. Confirm URLs include the correct scheme/port and are reachable from the backend host.",
            "2. Rotate Grafana service account token if 401/403 is returned.",
            "3. Re-test metric/log queries after fixing target connectivity.",
        ],
    },
]


def analyze_issue(error_text: str, category: str | None = None) -> dict[str, Any]:
    """Match an error message or category against curated safe DevOps runbooks."""
    normalized = (error_text or "").strip().lower()
    if category:
        matched = next(
            (rule for rule in TROUBLESHOOTING_RULES if rule["category"] == category.lower()),
            None,
        )
        if matched:
            return {
                "category": matched["category"],
                "input_summary": (error_text or "").strip()[:300] or None,
                "error_summary": matched["summary"],
                "possible_causes": matched["possible_causes"],
                "diagnostic_checks": matched["diagnostic_checks"],
                "safe_commands": matched["safe_commands"],
                "resolution_steps": matched["resolution_steps"],
                "auto_remediation": "disabled (manual confirmation required)",
            }

    best_rule = None
    best_score = 0
    for rule in TROUBLESHOOTING_RULES:
        score = sum(1 for kw in rule["keywords"] if kw in normalized)
        if score > best_score:
            best_score = score
            best_rule = rule

    if best_rule is not None:
        return {
            "category": best_rule["category"],
            "input_summary": (error_text or "").strip()[:300] or None,
            "error_summary": best_rule["summary"],
            "possible_causes": best_rule["possible_causes"],
            "diagnostic_checks": best_rule["diagnostic_checks"],
            "safe_commands": best_rule["safe_commands"],
            "resolution_steps": best_rule["resolution_steps"],
            "auto_remediation": "disabled (manual confirmation required)",
        }

    return {
        "category": "general",
        "input_summary": (error_text or "").strip()[:300] or None,
        "error_summary": "General DevOps integration or runtime error.",
        "possible_causes": [
            "Downstream service is unreachable, misconfigured, or returned an unexpected error.",
            "Missing credentials, expired token, or insufficient permissions.",
            "Network timeout or firewall/security group restriction.",
        ],
        "diagnostic_checks": [
            "Check backend logs using the X-Request-ID correlation reference.",
            "Verify endpoint URLs and connection tests on the Integrations page.",
            "Inspect downstream service status and recent configuration changes.",
        ],
        "safe_commands": ["docker ps", "docker version"],
        "resolution_steps": [
            "1. Select a specific error category (jenkins, docker_build, container_startup, ec2_connection, deployment_or_health, prometheus).",
            "2. Review the exact sanitized error message returned by the backend.",
            "3. Resolve root cause safely without committing secrets or executing destructive commands blindly.",
        ],
        "auto_remediation": "disabled (manual confirmation required)",
    }


def list_categories() -> list[dict[str, str]]:
    return [
        {"category": rule["category"], "summary": rule["summary"]}
        for rule in TROUBLESHOOTING_RULES
    ]
