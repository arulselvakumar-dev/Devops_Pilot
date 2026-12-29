from __future__ import annotations

import asyncio
from typing import Any
from urllib.parse import quote

import httpx


class JenkinsError(Exception):
    """Sanitized Jenkins integration error safe to return to API clients."""

    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _encode_job_path(job_name: str) -> str:
    """Convert 'folder/job' into Jenkins REST path 'job/folder/job/job'."""
    parts = [segment for segment in job_name.strip("/").split("/") if segment]
    if not parts:
        raise JenkinsError("Job name cannot be empty.", status_code=400)
    return "/".join(f"job/{quote(part, safe='')}" for part in parts)


class JenkinsClient:
    """Async REST API adapter for Jenkins with CSRF crumb support and timeouts."""

    def __init__(
        self,
        base_url: str,
        username: str = "",
        api_token: str = "",
        timeout: float = 15.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.base_url = base_url.strip().rstrip("/")
        self.username = username.strip()
        self.api_token = api_token.strip()
        self.timeout = timeout
        self.transport = transport

    def _auth(self) -> tuple[str, str] | None:
        if self.username and self.api_token:
            return (self.username, self.api_token)
        return None

    def _ensure_configured(self) -> None:
        if not self.base_url:
            raise JenkinsError(
                "Jenkins URL is not configured. Configure it before connecting.",
                status_code=400,
            )

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            base_url=self.base_url,
            auth=self._auth(),
            timeout=self.timeout,
            follow_redirects=False,
            transport=self.transport,
        )

    def _map_http_error(self, response: httpx.Response, context: str) -> JenkinsError:
        code = response.status_code
        if code == 401:
            return JenkinsError(
                "Jenkins rejected authentication (401). Verify username and API token.",
                status_code=502,
            )
        if code == 403:
            return JenkinsError(
                f"Jenkins denied access (403) during {context}. Check user permissions or CSRF crumb settings.",
                status_code=502,
            )
        if code == 404:
            return JenkinsError(
                f"Requested Jenkins resource was not found (404) during {context}.",
                status_code=404,
            )
        return JenkinsError(
            f"Jenkins returned HTTP {code} during {context}.",
            status_code=502,
        )

    async def _fetch_crumb(self, client: httpx.AsyncClient) -> dict[str, str]:
        """Fetch Jenkins CSRF crumb if enabled; degrade gracefully if endpoint unsupported."""
        try:
            res = await client.get("/crumbIssuer/api/json")
            if res.status_code == 200:
                data = res.json()
                field_name = data.get("crumbRequestField")
                crumb_val = data.get("crumb")
                if field_name and crumb_val:
                    return {str(field_name): str(crumb_val)}
        except (httpx.HTTPError, ValueError):
            pass
        return {}

    async def test_connection(self) -> dict[str, Any]:
        """Verify reachability, authentication, and detect Jenkins version/mode."""
        self._ensure_configured()
        try:
            async with self._client() as client:
                res = await client.get(
                    "/api/json?tree=mode,nodeDescription,nodeName,numExecutors,quietingDown,useSecurity"
                )
                if res.status_code >= 400:
                    raise self._map_http_error(res, "connection test")
                info = res.json()
                return {
                    "connected": True,
                    "status": "connected",
                    "jenkins_version": res.headers.get("X-Jenkins"),
                    "mode": info.get("mode"),
                    "node_name": info.get("nodeName") or "built-in",
                    "node_description": info.get("nodeDescription"),
                    "num_executors": info.get("numExecutors"),
                    "quieting_down": info.get("quietingDown", False),
                    "use_security": info.get("useSecurity"),
                    "url": self.base_url,
                }
        except JenkinsError:
            raise
        except httpx.TimeoutException as exc:
            raise JenkinsError("Connection to Jenkins timed out.", status_code=504) from exc
        except httpx.HTTPError as exc:
            raise JenkinsError(
                f"Unable to reach Jenkins at {self.base_url}: {exc.__class__.__name__}.",
                status_code=502,
            ) from exc

    async def list_jobs(self) -> list[dict[str, Any]]:
        """List available top-level jobs and summarize health/build status."""
        self._ensure_configured()
        tree = "jobs[name,url,color,buildable,description,lastBuild[number,result,timestamp,duration]]"
        try:
            async with self._client() as client:
                res = await client.get(f"/api/json?tree={tree}")
                if res.status_code >= 400:
                    raise self._map_http_error(res, "job listing")
                data = res.json()
                jobs: list[dict[str, Any]] = []
                for raw in data.get("jobs", []):
                    last_build = raw.get("lastBuild") or {}
                    jobs.append(
                        {
                            "name": raw.get("name"),
                            "url": raw.get("url"),
                            "color": raw.get("color"),
                            "buildable": raw.get("buildable", False),
                            "description": raw.get("description") or "",
                            "last_build": {
                                "number": last_build.get("number"),
                                "result": last_build.get("result") or ("BUILDING" if str(raw.get("color", "")).endswith("_anime") else None),
                                "timestamp": last_build.get("timestamp"),
                                "duration_ms": last_build.get("duration"),
                            }
                            if last_build
                            else None,
                        }
                    )
                return jobs
        except JenkinsError:
            raise
        except httpx.TimeoutException as exc:
            raise JenkinsError("Jenkins job listing timed out.", status_code=504) from exc
        except httpx.HTTPError as exc:
            raise JenkinsError(
                f"Failed to fetch Jenkins jobs: {exc.__class__.__name__}.",
                status_code=502,
            ) from exc

    async def get_job_details(self, job_name: str) -> dict[str, Any]:
        """Fetch job metadata, parameters, recent builds, and Git SCM info."""
        self._ensure_configured()
        job_path = _encode_job_path(job_name)
        tree = (
            "name,url,color,buildable,description,inQueue,"
            "property[parameterDefinitions[name,type,description,choices,defaultParameterValue[value]]],"
            "builds[number,result,timestamp,duration,url,building]{0,20},"
            "lastBuild[number,actions[lastBuiltRevision[SHA1,branch[name]],remoteUrls]]"
        )
        try:
            async with self._client() as client:
                res = await client.get(f"/{job_path}/api/json?tree={tree}")
                if res.status_code >= 400:
                    raise self._map_http_error(res, f"job details for '{job_name}'")
                raw = res.json()

                parameters: list[dict[str, Any]] = []
                for prop in raw.get("property", []) or []:
                    for param in prop.get("parameterDefinitions", []) or []:
                        default_obj = param.get("defaultParameterValue") or {}
                        parameters.append(
                            {
                                "name": param.get("name"),
                                "type": param.get("type"),
                                "description": param.get("description") or "",
                                "default": default_obj.get("value"),
                                "choices": param.get("choices"),
                            }
                        )

                git_info: dict[str, Any] | None = None
                last_build = raw.get("lastBuild") or {}
                for action in last_build.get("actions", []) or []:
                    if not isinstance(action, dict):
                        continue
                    remote_urls = action.get("remoteUrls")
                    revision = action.get("lastBuiltRevision")
                    if remote_urls or revision:
                        branches = (revision or {}).get("branch") or []
                        git_info = {
                            "repositories": remote_urls or [],
                            "commit_sha": (revision or {}).get("SHA1"),
                            "branches": [b.get("name") for b in branches if isinstance(b, dict)],
                        }
                        break

                builds = [
                    {
                        "number": b.get("number"),
                        "result": b.get("result") or ("BUILDING" if b.get("building") else "UNKNOWN"),
                        "building": bool(b.get("building")),
                        "timestamp": b.get("timestamp"),
                        "duration_ms": b.get("duration"),
                        "url": b.get("url"),
                    }
                    for b in raw.get("builds", []) or []
                ]

                return {
                    "name": raw.get("name"),
                    "url": raw.get("url"),
                    "color": raw.get("color"),
                    "buildable": raw.get("buildable", False),
                    "description": raw.get("description") or "",
                    "in_queue": bool(raw.get("inQueue")),
                    "parameters": parameters,
                    "recent_builds": builds,
                    "git": git_info,
                }
        except JenkinsError:
            raise
        except httpx.TimeoutException as exc:
            raise JenkinsError("Timed out fetching Jenkins job details.", status_code=504) from exc
        except httpx.HTTPError as exc:
            raise JenkinsError(
                f"Failed to fetch job details: {exc.__class__.__name__}.",
                status_code=502,
            ) from exc

    async def trigger_build(
        self,
        job_name: str,
        parameters: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """Trigger a standard or parameterized build and return queue metadata."""
        self._ensure_configured()
        job_path = _encode_job_path(job_name)
        endpoint = f"/{job_path}/buildWithParameters" if parameters else f"/{job_path}/build"
        try:
            async with self._client() as client:
                headers = await self._fetch_crumb(client)
                res = await client.post(
                    endpoint,
                    data=parameters or None,
                    headers=headers,
                )
                if res.status_code not in {200, 201, 202, 302}:
                    raise self._map_http_error(res, f"build trigger for '{job_name}'")
                queue_url = res.headers.get("Location")
                queue_id: str | None = None
                if queue_url:
                    parts = [p for p in queue_url.rstrip("/").split("/") if p]
                    if parts and parts[-1].isdigit():
                        queue_id = parts[-1]
                return {
                    "triggered": True,
                    "job_name": job_name,
                    "queue_id": queue_id,
                    "queue_url": queue_url,
                    "parameters_count": len(parameters or {}),
                }
        except JenkinsError:
            raise
        except httpx.TimeoutException as exc:
            raise JenkinsError("Timed out triggering Jenkins build.", status_code=504) from exc
        except httpx.HTTPError as exc:
            raise JenkinsError(
                f"Failed to trigger Jenkins build: {exc.__class__.__name__}.",
                status_code=502,
            ) from exc

    async def poll_queue_item(
        self, queue_id: str, max_attempts: int = 5, interval_seconds: float = 1.0
    ) -> dict[str, Any]:
        """Poll Jenkins queue item until a build starts or attempts exhaust."""
        self._ensure_configured()
        if not queue_id.isdigit():
            raise JenkinsError("Invalid Jenkins queue ID.", status_code=400)
        try:
            async with self._client() as client:
                for attempt in range(max(1, min(max_attempts, 15))):
                    res = await client.get(f"/queue/item/{queue_id}/api/json")
                    if res.status_code == 404:
                        return {"queue_id": queue_id, "status": "not_found", "build_number": None}
                    if res.status_code >= 400:
                        raise self._map_http_error(res, f"queue poll {queue_id}")
                    data = res.json()
                    executable = data.get("executable") or {}
                    if executable.get("number") is not None:
                        return {
                            "queue_id": queue_id,
                            "status": "started",
                            "build_number": executable.get("number"),
                            "build_url": executable.get("url"),
                        }
                    if data.get("cancelled"):
                        return {
                            "queue_id": queue_id,
                            "status": "cancelled",
                            "why": data.get("why"),
                            "build_number": None,
                        }
                    if attempt < max_attempts - 1 and interval_seconds > 0:
                        await asyncio.sleep(interval_seconds)
                return {
                    "queue_id": queue_id,
                    "status": "queued",
                    "why": data.get("why") if "data" in locals() else None,
                    "build_number": None,
                }
        except JenkinsError:
            raise
        except httpx.TimeoutException as exc:
            raise JenkinsError("Timed out polling Jenkins queue.", status_code=504) from exc
        except httpx.HTTPError as exc:
            raise JenkinsError(
                f"Failed to poll Jenkins queue: {exc.__class__.__name__}.",
                status_code=502,
            ) from exc

    async def get_build_details(self, job_name: str, build_number: int) -> dict[str, Any]:
        """Fetch build status, duration, git info, and optional Pipeline stages."""
        self._ensure_configured()
        job_path = _encode_job_path(job_name)
        try:
            async with self._client() as client:
                res = await client.get(
                    f"/{job_path}/{build_number}/api/json"
                    "?tree=number,result,building,timestamp,duration,estimatedDuration,url,"
                    "actions[lastBuiltRevision[SHA1,branch[name]],remoteUrls,causes[shortDescription]]"
                )
                if res.status_code >= 400:
                    raise self._map_http_error(res, f"build #{build_number}")
                raw = res.json()

                causes: list[str] = []
                git_info: dict[str, Any] | None = None
                for action in raw.get("actions", []) or []:
                    if not isinstance(action, dict):
                        continue
                    for cause in action.get("causes", []) or []:
                        if isinstance(cause, dict) and cause.get("shortDescription"):
                            causes.append(str(cause["shortDescription"]))
                    if action.get("remoteUrls") or action.get("lastBuiltRevision"):
                        rev = action.get("lastBuiltRevision") or {}
                        git_info = {
                            "repositories": action.get("remoteUrls") or [],
                            "commit_sha": rev.get("SHA1"),
                            "branches": [
                                b.get("name")
                                for b in rev.get("branch") or []
                                if isinstance(b, dict)
                            ],
                        }

                # Optional Pipeline Stage View API (requires workflow-api / pipeline-stage-view plugin)
                stages: list[dict[str, Any]] = []
                stages_supported = False
                try:
                    wf_res = await client.get(f"/{job_path}/{build_number}/wfapi/describe")
                    if wf_res.status_code == 200:
                        stages_supported = True
                        wf_data = wf_res.json()
                        for stage in wf_data.get("stages", []) or []:
                            stages.append(
                                {
                                    "id": stage.get("id"),
                                    "name": stage.get("name"),
                                    "status": stage.get("status"),
                                    "duration_ms": stage.get("durationMillis"),
                                }
                            )
                except (httpx.HTTPError, ValueError):
                    stages_supported = False

                return {
                    "job_name": job_name,
                    "number": raw.get("number"),
                    "result": raw.get("result") or ("BUILDING" if raw.get("building") else "UNKNOWN"),
                    "building": bool(raw.get("building")),
                    "timestamp": raw.get("timestamp"),
                    "duration_ms": raw.get("duration"),
                    "estimated_duration_ms": raw.get("estimatedDuration"),
                    "url": raw.get("url"),
                    "causes": causes,
                    "git": git_info,
                    "stages_supported": stages_supported,
                    "stages": stages,
                    "stages_note": None
                    if stages_supported
                    else "Pipeline Stage View API (/wfapi/describe) is not supported on this job or plugin is not installed.",
                }
        except JenkinsError:
            raise
        except httpx.TimeoutException as exc:
            raise JenkinsError("Timed out fetching Jenkins build details.", status_code=504) from exc
        except httpx.HTTPError as exc:
            raise JenkinsError(
                f"Failed to fetch Jenkins build details: {exc.__class__.__name__}.",
                status_code=502,
            ) from exc

    async def get_console_output(
        self, job_name: str, build_number: int, start: int = 0
    ) -> dict[str, Any]:
        """Fetch progressive console text output for a Jenkins build."""
        self._ensure_configured()
        job_path = _encode_job_path(job_name)
        offset = max(0, start)
        try:
            async with self._client() as client:
                res = await client.get(
                    f"/{job_path}/{build_number}/logText/progressiveText?start={offset}"
                )
                if res.status_code >= 400:
                    raise self._map_http_error(res, f"console log for build #{build_number}")
                next_offset = int(res.headers.get("X-Text-Size", offset))
                more_data = res.headers.get("X-More-Data", "false").lower() == "true"
                # Cap returned chunk to keep UI responsive
                text_body = res.text[-100_000:] if len(res.text) > 100_000 else res.text
                return {
                    "job_name": job_name,
                    "build_number": build_number,
                    "text": text_body,
                    "next_offset": next_offset,
                    "more_data": more_data,
                    "truncated": len(res.text) > 100_000,
                }
        except JenkinsError:
            raise
        except httpx.TimeoutException as exc:
            raise JenkinsError("Timed out fetching Jenkins console log.", status_code=504) from exc
        except httpx.HTTPError as exc:
            raise JenkinsError(
                f"Failed to fetch Jenkins console output: {exc.__class__.__name__}.",
                status_code=502,
            ) from exc
