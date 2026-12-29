from __future__ import annotations

from typing import Any

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError, NoCredentialsError, ProfileNotFound


class AwsIntegrationError(Exception):
    """Sanitized AWS error without leaking account secrets or credentials."""

    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class AwsClientAdapter:
    """Boto3 wrapper supporting IAM roles, env vars, and local shared profiles."""

    def __init__(
        self,
        region: str = "ap-south-1",
        profile: str = "",
        timeout: int = 15,
        session_override: Any = None,
    ) -> None:
        self.region = region.strip() or "ap-south-1"
        self.profile = profile.strip()
        self.timeout = timeout
        self._session_override = session_override

    def _boto_config(self) -> Config:
        return Config(
            region_name=self.region,
            connect_timeout=self.timeout,
            read_timeout=self.timeout,
            retries={"max_attempts": 2, "mode": "standard"},
        )

    def _get_session(self) -> Any:
        if self._session_override is not None:
            return self._session_override
        try:
            if self.profile:
                return boto3.Session(profile_name=self.profile, region_name=self.region)
            return boto3.Session(region_name=self.region)
        except ProfileNotFound as exc:
            raise AwsIntegrationError(
                f"AWS profile '{self.profile}' was not found on the backend host.",
                status_code=400,
            ) from exc

    def _handle_aws_error(self, exc: Exception, context: str) -> AwsIntegrationError:
        if isinstance(exc, NoCredentialsError):
            return AwsIntegrationError(
                "No AWS credentials found. Attach an IAM role, configure environment variables, or set AWS_PROFILE.",
                status_code=400,
            )
        if isinstance(exc, ClientError):
            code = exc.response.get("Error", {}).get("Code", "ClientError")
            msg = exc.response.get("Error", {}).get("Message", "AWS API call failed.")
            if code in {"UnauthorizedOperation", "AccessDenied", "AccessDeniedException"}:
                return AwsIntegrationError(
                    f"AWS denied permission ({code}) during {context}. Verify least-privilege IAM policy.",
                    status_code=502,
                )
            if code in {"ExpiredToken", "ExpiredTokenException", "InvalidClientTokenId"}:
                return AwsIntegrationError(
                    f"AWS credentials are expired or invalid ({code}).", status_code=502
                )
            return AwsIntegrationError(f"AWS {code} during {context}: {msg}", status_code=502)
        if isinstance(exc, BotoCoreError):
            return AwsIntegrationError(
                f"AWS connectivity error during {context}: {exc.__class__.__name__}.",
                status_code=502,
            )
        return AwsIntegrationError(f"AWS error during {context}: {exc.__class__.__name__}.", 502)

    def test_connection(self) -> dict[str, Any]:
        try:
            session = self._get_session()
            sts = session.client("sts", config=self._boto_config())
            identity = sts.get_caller_identity()
            account = str(identity.get("Account", ""))
            masked_account = f"****{account[-4:]}" if len(account) >= 4 else account
            return {
                "connected": True,
                "status": "connected",
                "account_masked": masked_account,
                "arn": identity.get("Arn"),
                "region": self.region,
                "auth_source": f"profile:{self.profile}" if self.profile else "default_chain (IAM role / env)",
            }
        except AwsIntegrationError:
            raise
        except Exception as exc:
            raise self._handle_aws_error(exc, "STS identity check") from exc

    def list_instances(self) -> list[dict[str, Any]]:
        try:
            session = self._get_session()
            ec2 = session.client("ec2", config=self._boto_config())

            status_map: dict[str, dict[str, str]] = {}
            try:
                status_resp = ec2.describe_instance_status(IncludeAllInstances=True)
                for st in status_resp.get("InstanceStatuses", []) or []:
                    status_map[st["InstanceId"]] = {
                        "system_status": (st.get("SystemStatus") or {}).get("Status", "unknown"),
                        "instance_status": (st.get("InstanceStatus") or {}).get("Status", "unknown"),
                    }
            except Exception:
                pass

            paginator = ec2.get_paginator("describe_instances")
            instances: list[dict[str, Any]] = []
            for page in paginator.paginate():
                for reservation in page.get("Reservations", []) or []:
                    for inst in reservation.get("Instances", []) or []:
                        inst_id = inst.get("InstanceId", "")
                        tags = {
                            t.get("Key"): t.get("Value")
                            for t in inst.get("Tags") or []
                            if t.get("Key")
                        }
                        checks = status_map.get(inst_id, {})
                        instances.append(
                            {
                                "instance_id": inst_id,
                                "name": tags.get("Name") or inst_id,
                                "instance_type": inst.get("InstanceType"),
                                "state": (inst.get("State") or {}).get("Name", "unknown"),
                                "availability_zone": (inst.get("Placement") or {}).get("AvailabilityZone"),
                                "public_ip": inst.get("PublicIpAddress"),
                                "private_ip": inst.get("PrivateIpAddress"),
                                "launch_time": inst["LaunchTime"].isoformat() if inst.get("LaunchTime") else None,
                                "system_status": checks.get("system_status", "not_available"),
                                "instance_status": checks.get("instance_status", "not_available"),
                                "tags": tags,
                            }
                        )
            return instances
        except AwsIntegrationError:
            raise
        except Exception as exc:
            raise self._handle_aws_error(exc, "EC2 describe_instances") from exc

    def instance_action(self, instance_id: str, action: str) -> dict[str, Any]:
        # Intentionally NO terminate action exposed.
        if action not in {"start", "stop", "reboot"}:
            raise AwsIntegrationError(
                f"Unsupported EC2 action '{action}'. Only start, stop, and reboot are permitted.",
                status_code=400,
            )
        try:
            session = self._get_session()
            ec2 = session.client("ec2", config=self._boto_config())
            if action == "start":
                ec2.start_instances(InstanceIds=[instance_id])
                state_after = "starting"
            elif action == "stop":
                ec2.stop_instances(InstanceIds=[instance_id])
                state_after = "stopping"
            else:
                ec2.reboot_instances(InstanceIds=[instance_id])
                state_after = "rebooting"
            return {
                "instance_id": instance_id,
                "action": action,
                "requested_state": state_after,
                "completed": True,
            }
        except AwsIntegrationError:
            raise
        except Exception as exc:
            raise self._handle_aws_error(exc, f"EC2 {action} on {instance_id}") from exc

    def list_ecr_repositories(self) -> list[dict[str, Any]]:
        try:
            session = self._get_session()
            ecr = session.client("ecr", config=self._boto_config())
            resp = ecr.describe_repositories()
            repos: list[dict[str, Any]] = []
            for r in resp.get("repositories", []) or []:
                repos.append(
                    {
                        "repository_name": r.get("repositoryName"),
                        "repository_uri": r.get("repositoryUri"),
                        "repository_arn": r.get("repositoryArn"),
                        "created_at": r["createdAt"].isoformat() if r.get("createdAt") else None,
                        "image_tag_mutability": r.get("imageTagMutability"),
                    }
                )
            return repos
        except AwsIntegrationError:
            raise
        except Exception as exc:
            raise self._handle_aws_error(exc, "ECR describe_repositories") from exc

    def list_ecr_images(self, repository_name: str) -> list[dict[str, Any]]:
        try:
            session = self._get_session()
            ecr = session.client("ecr", config=self._boto_config())
            resp = ecr.describe_images(repositoryName=repository_name, maxResults=100)
            images: list[dict[str, Any]] = []
            for img in resp.get("imageDetails", []) or []:
                images.append(
                    {
                        "repository_name": repository_name,
                        "image_digest": img.get("imageDigest"),
                        "image_tags": img.get("imageTags") or ["<untagged>"],
                        "size_bytes": img.get("imageSizeInBytes", 0),
                        "pushed_at": img["imagePushedAt"].isoformat() if img.get("imagePushedAt") else None,
                    }
                )
            return images
        except AwsIntegrationError:
            raise
        except Exception as exc:
            raise self._handle_aws_error(exc, f"ECR describe_images for {repository_name}") from exc
