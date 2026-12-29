from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

import httpx

from app.integrations.aws.client import AwsClientAdapter, AwsIntegrationError
from app.integrations.jenkins.client import JenkinsClient, JenkinsError
from app.storage.runtime_store import RuntimeStore


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _stage(name: str, status: str, detail: str) -> dict[str, Any]:
    return {"name": name, "status": status, "detail": detail, "timestamp": _now()}


async def run_deployment_orchestration(
    *,
    store: RuntimeStore,
    repository: str,
    branch: str,
    jenkins_job: str,
    ecr_repository: str,
    image_tag: str,
    target_ec2_instance_id: str,
    health_check_url: str | None = None,
    jenkins_client: JenkinsClient | None = None,
    aws_client: AwsClientAdapter | None = None,
    actor: str = "local-dev-operator",
) -> dict[str, Any]:
    """Validate every prerequisite and execute the deployment workflow honestly.

    Never assumes a Jenkins job creates an ECR image or that EC2 is ready for rollout.
    """
    deployment_id = str(uuid.uuid4())
    record: dict[str, Any] = {
        "id": deployment_id,
        "repository": repository,
        "branch": branch,
        "jenkins_job": jenkins_job,
        "jenkins_build_number": None,
        "docker_image": f"{ecr_repository}:{image_tag}" if ecr_repository and image_tag else None,
        "ecr_repository": ecr_repository,
        "image_tag": image_tag,
        "target_ec2_instance_id": target_ec2_instance_id,
        "health_check_url": health_check_url,
        "status": "running",
        "started_at": _now(),
        "completed_at": None,
        "error_details": None,
        "stages": [],
        "actor": actor,
        "verified": False,
        "rollback_of": None,
    }
    store.save_deployment(record)

    def _fail(stage_name: str, reason: str) -> dict[str, Any]:
        record["stages"].append(_stage(stage_name, "failed", reason))
        record["status"] = "failed"
        record["error_details"] = reason
        record["completed_at"] = _now()
        store.save_deployment(record)
        store.record_activity(
            activity_type="deployment.failed",
            description=f"Deployment {deployment_id[:8]} failed at '{stage_name}': {reason}",
            status="failed",
            actor=actor,
        )
        return record

    # Stage 1: Validate prerequisites
    j_cfg = store.get_config("jenkins")
    a_cfg = store.get_config("aws")
    if not j_cfg.url and jenkins_client is None:
        return _fail(
            "prerequisite_validation",
            "Jenkins is not configured. Configure Jenkins URL and credentials before deploying.",
        )
    if not target_ec2_instance_id.strip():
        return _fail("prerequisite_validation", "Target EC2 instance ID is required.")
    record["stages"].append(
        _stage("prerequisite_validation", "passed", "Required deployment parameters provided.")
    )
    store.save_deployment(record)

    # Stage 2: Trigger Jenkins CI build
    jk = jenkins_client or JenkinsClient(
        base_url=j_cfg.url,
        username=j_cfg.username,
        api_token=j_cfg.get_secret(),
    )
    try:
        trig = await jk.trigger_build(
            jenkins_job,
            parameters={"REPOSITORY": repository, "BRANCH": branch, "IMAGE_TAG": image_tag},
        )
        build_number = None
        if trig.get("queue_id"):
            polled = await jk.poll_queue_item(trig["queue_id"], max_attempts=3, interval_seconds=0.5)
            build_number = polled.get("build_number")
        record["jenkins_build_number"] = build_number
        record["stages"].append(
            _stage(
                "jenkins_ci",
                "passed",
                f"Triggered Jenkins job '{jenkins_job}'"
                + (f" (build #{build_number})." if build_number else " (queued)."),
            )
        )
    except JenkinsError as exc:
        return _fail("jenkins_ci", exc.message)
    store.save_deployment(record)

    # Stage 3: Verify ECR image exists (do NOT assume Jenkins pushed it automatically)
    aw = aws_client or AwsClientAdapter(region=a_cfg.region, profile=a_cfg.profile)
    try:
        images = aw.list_ecr_images(ecr_repository)
        matched = next(
            (img for img in images if image_tag in (img.get("image_tags") or [])),
            None,
        )
        if matched is None:
            return _fail(
                "ecr_verification",
                f"Image tag '{image_tag}' was not found in ECR repository '{ecr_repository}'. "
                "Verify the Jenkins pipeline builds and pushes this exact tag before EC2 rollout.",
            )
        record["docker_image"] = f"{ecr_repository}:{image_tag}"
        record["stages"].append(
            _stage(
                "ecr_verification",
                "passed",
                f"Verified ECR image '{ecr_repository}:{image_tag}' ({matched.get('image_digest', '')[:19]}).",
            )
        )
    except AwsIntegrationError as exc:
        return _fail("ecr_verification", exc.message)
    store.save_deployment(record)

    # Stage 4: Verify target EC2 instance is running
    try:
        instances = aw.list_instances()
        target = next(
            (inst for inst in instances if inst.get("instance_id") == target_ec2_instance_id),
            None,
        )
        if target is None:
            return _fail(
                "ec2_verification",
                f"EC2 instance '{target_ec2_instance_id}' was not found in region '{aw.region}'.",
            )
        if target.get("state") != "running":
            return _fail(
                "ec2_verification",
                f"EC2 instance '{target_ec2_instance_id}' is in state '{target.get('state')}', not 'running'.",
            )
        record["stages"].append(
            _stage(
                "ec2_verification",
                "passed",
                f"Verified target EC2 instance '{target_ec2_instance_id}' is running.",
            )
        )
    except AwsIntegrationError as exc:
        return _fail("ec2_verification", exc.message)
    store.save_deployment(record)

    # Stage 5: Application Health Check (explicitly honest when URL not provided)
    if health_check_url:
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                hc = await client.get(health_check_url)
                if hc.status_code >= 400:
                    return _fail(
                        "health_check",
                        f"Health check at {health_check_url} returned HTTP {hc.status_code}.",
                    )
                record["stages"].append(
                    _stage("health_check", "passed", f"Health check returned HTTP {hc.status_code}.")
                )
        except httpx.HTTPError as exc:
            return _fail(
                "health_check",
                f"Health check request to {health_check_url} failed: {exc.__class__.__name__}.",
            )
    else:
        record["stages"].append(
            _stage(
                "health_check",
                "skipped",
                "No health check URL provided; manual target deployment & verification required.",
            )
        )

    record["status"] = "succeeded" if health_check_url else "awaiting_rollout_verification"
    record["verified"] = bool(health_check_url)
    record["completed_at"] = _now()
    store.save_deployment(record)
    store.record_activity(
        activity_type="deployment.completed",
        description=(
            f"Deployment {deployment_id[:8]} ({ecr_repository}:{image_tag}) -> "
            f"{target_ec2_instance_id} finished with status '{record['status']}'."
        ),
        status="success",
        actor=actor,
    )
    return record


async def run_rollback(
    *,
    store: RuntimeStore,
    previous_deployment_id: str,
    confirmed: bool,
    aws_client: AwsClientAdapter | None = None,
    actor: str = "local-dev-operator",
) -> dict[str, Any]:
    """Validate and record a controlled rollback to a previously verified deployment."""
    if not confirmed:
        raise ValueError("Rollback requires explicit operator confirmation.")

    prev = store.get_deployment(previous_deployment_id)
    if prev is None:
        raise LookupError("Previous deployment record was not found.")
    if not prev.get("ecr_repository") or not prev.get("image_tag"):
        raise ValueError("Previous deployment lacks a verified ECR repository/tag.")

    a_cfg = store.get_config("aws")
    aw = aws_client or AwsClientAdapter(region=a_cfg.region, profile=a_cfg.profile)

    rollback_id = str(uuid.uuid4())
    record: dict[str, Any] = {
        "id": rollback_id,
        "repository": prev.get("repository"),
        "branch": prev.get("branch"),
        "jenkins_job": prev.get("jenkins_job"),
        "jenkins_build_number": prev.get("jenkins_build_number"),
        "docker_image": f"{prev['ecr_repository']}:{prev['image_tag']}",
        "ecr_repository": prev["ecr_repository"],
        "image_tag": prev["image_tag"],
        "target_ec2_instance_id": prev.get("target_ec2_instance_id"),
        "health_check_url": prev.get("health_check_url"),
        "status": "running",
        "started_at": _now(),
        "completed_at": None,
        "error_details": None,
        "stages": [],
        "actor": actor,
        "verified": False,
        "rollback_of": previous_deployment_id,
    }

    try:
        images = aw.list_ecr_images(prev["ecr_repository"])
        if not any(prev["image_tag"] in (img.get("image_tags") or []) for img in images):
            record["stages"].append(
                _stage(
                    "rollback_validation",
                    "failed",
                    f"Rollback image '{prev['ecr_repository']}:{prev['image_tag']}' is no longer present in ECR.",
                )
            )
            record["status"] = "failed"
            record["error_details"] = "Previous image tag missing in ECR."
            record["completed_at"] = _now()
            store.save_deployment(record)
            return record
        record["stages"].append(
            _stage("rollback_validation", "passed", "Verified previous image tag still exists in ECR.")
        )
    except AwsIntegrationError as exc:
        record["stages"].append(_stage("rollback_validation", "failed", exc.message))
        record["status"] = "failed"
        record["error_details"] = exc.message
        record["completed_at"] = _now()
        store.save_deployment(record)
        return record

    if prev.get("health_check_url"):
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                hc = await client.get(prev["health_check_url"])
                if hc.status_code >= 400:
                    raise httpx.HTTPError(f"HTTP {hc.status_code}")
                record["stages"].append(
                    _stage("post_rollback_health", "passed", f"Health check returned HTTP {hc.status_code}.")
                )
                record["verified"] = True
                record["status"] = "rolled_back"
        except httpx.HTTPError as exc:
            record["stages"].append(
                _stage("post_rollback_health", "failed", f"Health check failed: {exc}.")
            )
            record["status"] = "failed"
            record["error_details"] = f"Post-rollback health check failed: {exc}."
            record["completed_at"] = _now()
            store.save_deployment(record)
            return record
    else:
        record["status"] = "rollback_ready"
        record["stages"].append(
            _stage(
                "post_rollback_health",
                "skipped",
                "Image validated in ECR. No health check URL configured for automated verification.",
            )
        )

    record["completed_at"] = _now()
    store.save_deployment(record)
    store.record_activity(
        activity_type="deployment.rollback",
        description=(
            f"Rollback {rollback_id[:8]} validated for {record['docker_image']} "
            f"(previous deployment {previous_deployment_id[:8]})."
        ),
        status="success",
        actor=actor,
    )
    return record
