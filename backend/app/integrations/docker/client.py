from __future__ import annotations

from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import docker
from docker.errors import APIError, DockerException, ImageNotFound, NotFound


def _is_allowed_internal_proxy(base_url: str) -> bool:
    """Allow unencrypted TCP 2375 strictly for the private Compose docker-proxy service."""
    parsed = urlparse(base_url)
    return (
        parsed.scheme == "tcp"
        and parsed.hostname == "docker-proxy"
        and parsed.port == 2375
        and parsed.username is None
        and parsed.password is None
        and parsed.path in {"", "/"}
        and not parsed.query
        and not parsed.fragment
    )


class DockerIntegrationError(Exception):
    """Sanitized Docker Engine API error."""

    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class DockerClientAdapter:
    """Wrapper over Docker SDK for Python keeping the socket strictly backend-side."""

    def __init__(
        self,
        base_url: str = "",
        timeout: int = 15,
        allowed_build_roots: list[str] | None = None,
        client_override: Any = None,
    ) -> None:
        self.base_url = base_url.strip()
        self.timeout = timeout
        self.allowed_build_roots = [
            Path(root).resolve() for root in (allowed_build_roots or [])
        ]
        self._client_override = client_override

    def _get_client(self) -> Any:
        if self._client_override is not None:
            return self._client_override
        try:
            if self.base_url:
                if (
                    self.base_url.startswith("tcp://")
                    and ":2375" in self.base_url
                    and not _is_allowed_internal_proxy(self.base_url)
                ):
                    raise DockerIntegrationError(
                        "Unencrypted Docker TCP port 2375 is blocked by security policy. "
                        "Use a local socket/npipe, internal docker-proxy, or TLS-secured endpoint.",
                        status_code=400,
                    )
                return docker.DockerClient(base_url=self.base_url, timeout=self.timeout)
            return docker.from_env(timeout=self.timeout)
        except DockerIntegrationError:
            raise
        except DockerException as exc:
            raise DockerIntegrationError(
                f"Unable to initialize Docker client: {exc.__class__.__name__}. "
                "Verify Docker Engine is running.",
                status_code=502,
            ) from exc

    def _validate_build_dir(self, build_path: str) -> Path:
        if not self.allowed_build_roots:
            raise DockerIntegrationError(
                "Docker builds are disabled until DOCKER_ALLOWED_BUILD_ROOTS is configured on the backend.",
                status_code=403,
            )
        target = Path(build_path).resolve()
        if not target.exists() or not target.is_dir():
            raise DockerIntegrationError("Build directory does not exist.", status_code=400)
        for root in self.allowed_build_roots:
            try:
                target.relative_to(root)
                return target
            except ValueError:
                continue
        raise DockerIntegrationError(
            "Build path is outside authorized DOCKER_ALLOWED_BUILD_ROOTS.",
            status_code=403,
        )

    def test_connection(self) -> dict[str, Any]:
        try:
            client = self._get_client()
            client.ping()
            version = client.version()
            info = client.info()
            return {
                "connected": True,
                "status": "connected",
                "version": version.get("Version"),
                "api_version": version.get("ApiVersion"),
                "os": info.get("OperatingSystem"),
                "architecture": info.get("Architecture"),
                "containers_total": info.get("Containers", 0),
                "containers_running": info.get("ContainersRunning", 0),
                "images": info.get("Images", 0),
                "server_name": info.get("Name"),
            }
        except DockerIntegrationError:
            raise
        except (APIError, DockerException) as exc:
            raise DockerIntegrationError(
                f"Docker connection failed: {exc.__class__.__name__}. Verify Docker daemon is running.",
                status_code=502,
            ) from exc

    def list_containers(self, all_containers: bool = True) -> list[dict[str, Any]]:
        try:
            client = self._get_client()
            result: list[dict[str, Any]] = []
            for c in client.containers.list(all=all_containers):
                attrs = c.attrs or {}
                # Read image reference directly from container attrs to avoid N+1
                # GET /images/<id>/json calls that 404 on pruned or dangling images.
                image_ref = (
                    (attrs.get("Config") or {}).get("Image")
                    or attrs.get("Image")
                    or "<unknown>"
                )
                result.append(
                    {
                        "id": c.short_id,
                        "full_id": c.id,
                        "name": c.name,
                        "status": c.status,
                        "image": image_ref,
                        "created": attrs.get("Created"),
                        "ports": (attrs.get("NetworkSettings") or {}).get("Ports") or {},
                    }
                )
            return result
        except DockerIntegrationError:
            raise
        except (APIError, DockerException) as exc:
            raise DockerIntegrationError(f"Failed to list containers: {exc}", 502) from exc

    def get_container_details(self, container_id: str) -> dict[str, Any]:
        try:
            client = self._get_client()
            c = client.containers.get(container_id)
            attrs = c.attrs or {}
            state = attrs.get("State") or {}
            return {
                "id": c.short_id,
                "full_id": c.id,
                "name": c.name,
                "status": c.status,
                "image": attrs.get("Config", {}).get("Image"),
                "created": attrs.get("Created"),
                "started_at": state.get("StartedAt"),
                "exit_code": state.get("ExitCode"),
                "oom_killed": state.get("OOMKilled", False),
                "restart_count": attrs.get("RestartCount", 0),
                "ports": attrs.get("NetworkSettings", {}).get("Ports") or {},
                "networks": list((attrs.get("NetworkSettings", {}).get("Networks") or {}).keys()),
                "mounts": [
                    {
                        "type": m.get("Type"),
                        "source": m.get("Source"),
                        "destination": m.get("Destination"),
                        "rw": m.get("RW"),
                    }
                    for m in attrs.get("Mounts") or []
                ],
                # Environment values intentionally excluded to prevent leaking secrets.
                "env_keys": [
                    item.split("=", 1)[0]
                    for item in (attrs.get("Config", {}).get("Env") or [])
                    if isinstance(item, str) and "=" in item
                ],
            }
        except NotFound as exc:
            raise DockerIntegrationError(f"Container '{container_id}' not found.", 404) from exc
        except DockerIntegrationError:
            raise
        except (APIError, DockerException) as exc:
            raise DockerIntegrationError(f"Failed to inspect container: {exc}", 502) from exc

    def container_action(self, container_id: str, action: str) -> dict[str, Any]:
        try:
            client = self._get_client()
            c = client.containers.get(container_id)
            if action == "start":
                c.start()
            elif action == "stop":
                c.stop(timeout=10)
            elif action == "restart":
                c.restart(timeout=10)
            elif action == "remove":
                c.remove(force=False)
                return {"container_id": container_id, "action": "remove", "completed": True}
            else:
                raise DockerIntegrationError(f"Unsupported action '{action}'.", 400)
            c.reload()
            return {
                "container_id": c.short_id,
                "name": c.name,
                "action": action,
                "status": c.status,
                "completed": True,
            }
        except NotFound as exc:
            raise DockerIntegrationError(f"Container '{container_id}' not found.", 404) from exc
        except DockerIntegrationError:
            raise
        except APIError as exc:
            if getattr(exc, "status_code", None) == 403:
                raise DockerIntegrationError(
                    f"Docker action '{action}' is blocked by the read-only socket proxy policy.",
                    status_code=403,
                ) from exc
            raise DockerIntegrationError(
                f"Docker rejected {action} on '{container_id}': {exc.explanation or exc}",
                status_code=409,
            ) from exc
        except DockerException as exc:
            raise DockerIntegrationError(f"Container {action} failed: {exc}", 502) from exc

    def get_container_logs(self, container_id: str, tail: int = 200) -> dict[str, Any]:
        bounded_tail = max(1, min(tail, 2000))
        try:
            client = self._get_client()
            c = client.containers.get(container_id)
            raw = c.logs(tail=bounded_tail, timestamps=True)
            text = raw.decode("utf-8", errors="replace") if isinstance(raw, (bytes, bytearray)) else str(raw)
            return {
                "container_id": c.short_id,
                "name": c.name,
                "tail": bounded_tail,
                "logs": text[-100_000:],
                "truncated": len(text) > 100_000,
            }
        except NotFound as exc:
            raise DockerIntegrationError(f"Container '{container_id}' not found.", 404) from exc
        except DockerIntegrationError:
            raise
        except (APIError, DockerException) as exc:
            raise DockerIntegrationError(f"Failed to read container logs: {exc}", 502) from exc

    def get_container_stats(self, container_id: str) -> dict[str, Any]:
        try:
            client = self._get_client()
            c = client.containers.get(container_id)
            stats = c.stats(stream=False)
            cpu_stats = stats.get("cpu_stats") or {}
            precpu_stats = stats.get("precpu_stats") or {}
            cpu_delta = (cpu_stats.get("cpu_usage") or {}).get("total_usage", 0) - (
                precpu_stats.get("cpu_usage") or {}
            ).get("total_usage", 0)
            sys_delta = cpu_stats.get("system_cpu_usage", 0) - precpu_stats.get("system_cpu_usage", 0)
            online_cpus = cpu_stats.get("online_cpus") or len(
                (cpu_stats.get("cpu_usage") or {}).get("percpu_usage") or [1]
            )
            cpu_percent = round((cpu_delta / sys_delta) * online_cpus * 100.0, 2) if sys_delta > 0 and cpu_delta >= 0 else 0.0
            mem_stats = stats.get("memory_stats") or {}
            mem_usage = mem_stats.get("usage", 0)
            mem_limit = mem_stats.get("limit", 0)
            mem_percent = round((mem_usage / mem_limit) * 100.0, 2) if mem_limit > 0 else 0.0
            return {
                "container_id": c.short_id,
                "name": c.name,
                "cpu_percent": cpu_percent,
                "memory_usage_bytes": mem_usage,
                "memory_limit_bytes": mem_limit,
                "memory_percent": mem_percent,
            }
        except NotFound as exc:
            raise DockerIntegrationError(f"Container '{container_id}' not found.", 404) from exc
        except DockerIntegrationError:
            raise
        except (APIError, DockerException) as exc:
            raise DockerIntegrationError(f"Failed to read container stats: {exc}", 502) from exc

    def create_container(
        self,
        *,
        image: str,
        name: str,
        ports: dict[str, int] | None = None,
        restart_policy: str = "no",
    ) -> dict[str, Any]:
        try:
            client = self._get_client()
            c = client.containers.create(
                image=image,
                name=name,
                ports=ports or None,
                restart_policy={"Name": restart_policy} if restart_policy != "no" else None,
            )
            return {
                "id": c.short_id,
                "full_id": c.id,
                "name": c.name,
                "image": image,
                "status": c.status,
                "created": True,
            }
        except ImageNotFound as exc:
            raise DockerIntegrationError(
                f"Image '{image}' not found locally. Pull or build it first.", 404
            ) from exc
        except DockerIntegrationError:
            raise
        except (APIError, DockerException) as exc:
            raise DockerIntegrationError(f"Failed to create container: {exc}", 502) from exc

    def list_images(self) -> list[dict[str, Any]]:
        try:
            client = self._get_client()
            items: list[dict[str, Any]] = []
            for img in client.images.list():
                attrs = img.attrs or {}
                items.append(
                    {
                        "id": img.short_id,
                        "full_id": img.id,
                        "tags": img.tags or ["<none>:<none>"],
                        "size_bytes": attrs.get("Size", 0),
                        "created": attrs.get("Created"),
                        "architecture": attrs.get("Architecture"),
                    }
                )
            return items
        except DockerIntegrationError:
            raise
        except (APIError, DockerException) as exc:
            raise DockerIntegrationError(f"Failed to list images: {exc}", 502) from exc

    def pull_image(self, repository: str, tag: str = "latest") -> dict[str, Any]:
        try:
            client = self._get_client()
            img = client.images.pull(repository, tag=tag)
            return {
                "id": img.short_id,
                "tags": img.tags,
                "pulled": True,
                "reference": f"{repository}:{tag}",
            }
        except DockerIntegrationError:
            raise
        except (APIError, DockerException) as exc:
            raise DockerIntegrationError(f"Failed to pull image '{repository}:{tag}': {exc}", 502) from exc

    def build_image(self, build_path: str, tag: str) -> dict[str, Any]:
        validated_dir = self._validate_build_dir(build_path)
        try:
            client = self._get_client()
            img, log_stream = client.images.build(path=str(validated_dir), tag=tag, rm=True)
            lines = [
                str(chunk.get("stream", "")).rstrip()
                for chunk in log_stream
                if isinstance(chunk, dict) and chunk.get("stream")
            ]
            return {
                "id": img.short_id,
                "tag": tag,
                "built": True,
                "logs": "\n".join(lines[-200:]),
            }
        except DockerIntegrationError:
            raise
        except (APIError, DockerException) as exc:
            raise DockerIntegrationError(f"Docker build failed: {exc}", 502) from exc

    def remove_image(self, image_id: str) -> dict[str, Any]:
        try:
            client = self._get_client()
            client.images.remove(image=image_id, force=False)
            return {"image_id": image_id, "removed": True}
        except ImageNotFound as exc:
            raise DockerIntegrationError(f"Image '{image_id}' not found.", 404) from exc
        except APIError as exc:
            raise DockerIntegrationError(
                f"Docker rejected removing image '{image_id}': {exc.explanation or exc}",
                status_code=409,
            ) from exc
        except DockerIntegrationError:
            raise
        except DockerException as exc:
            raise DockerIntegrationError(f"Failed to remove image: {exc}", 502) from exc

    def list_networks(self) -> list[dict[str, Any]]:
        try:
            client = self._get_client()
            return [
                {
                    "id": n.short_id,
                    "name": n.name,
                    "driver": (n.attrs or {}).get("Driver"),
                    "scope": (n.attrs or {}).get("Scope"),
                    "internal": bool((n.attrs or {}).get("Internal", False)),
                }
                for n in client.networks.list()
            ]
        except DockerIntegrationError:
            raise
        except (APIError, DockerException) as exc:
            raise DockerIntegrationError(f"Failed to list networks: {exc}", 502) from exc

    def list_volumes(self) -> list[dict[str, Any]]:
        try:
            client = self._get_client()
            return [
                {
                    "name": v.name,
                    "driver": (v.attrs or {}).get("Driver"),
                    "mountpoint": (v.attrs or {}).get("Mountpoint"),
                    "created_at": (v.attrs or {}).get("CreatedAt"),
                }
                for v in client.volumes.list()
            ]
        except DockerIntegrationError:
            raise
        except (APIError, DockerException) as exc:
            raise DockerIntegrationError(f"Failed to list volumes: {exc}", 502) from exc
