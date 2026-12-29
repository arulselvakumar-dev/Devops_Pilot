from __future__ import annotations

from typing import Any

import httpx


class GitHubError(Exception):
    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class GitHubClient:
    """Read-only GitHub REST API client for repositories, branches, and commits."""

    def __init__(
        self,
        api_url: str = "https://api.github.com",
        token: str = "",
        timeout: float = 15.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.api_url = (api_url or "https://api.github.com").strip().rstrip("/")
        self.token = token.strip()
        self.timeout = timeout
        self.transport = transport

    def _headers(self) -> dict[str, str]:
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            base_url=self.api_url,
            headers=self._headers(),
            timeout=self.timeout,
            transport=self.transport,
        )

    def _map_error(self, res: httpx.Response, context: str) -> GitHubError:
        if res.status_code == 401:
            return GitHubError("GitHub rejected authentication (401). Check token.", 502)
        if res.status_code == 403:
            return GitHubError(
                f"GitHub denied access or rate-limited request (403) during {context}.", 502
            )
        if res.status_code == 404:
            return GitHubError(f"GitHub resource not found (404) during {context}.", 404)
        return GitHubError(f"GitHub API returned HTTP {res.status_code} during {context}.", 502)

    async def test_connection(self) -> dict[str, Any]:
        try:
            async with self._client() as client:
                endpoint = "/user" if self.token else "/rate_limit"
                res = await client.get(endpoint)
                if res.status_code >= 400:
                    raise self._map_error(res, "connection test")
                data = res.json()
                return {
                    "connected": True,
                    "authenticated": bool(self.token),
                    "login": data.get("login"),
                    "rate_limit_remaining": res.headers.get("X-RateLimit-Remaining"),
                }
        except GitHubError:
            raise
        except httpx.TimeoutException as exc:
            raise GitHubError("Connection to GitHub API timed out.", 504) from exc
        except httpx.HTTPError as exc:
            raise GitHubError(f"Unable to reach GitHub API: {exc.__class__.__name__}.", 502) from exc

    async def list_repositories(self, limit: int = 30) -> list[dict[str, Any]]:
        if not self.token:
            raise GitHubError(
                "GitHub token is required to list your repositories.", status_code=400
            )
        try:
            async with self._client() as client:
                res = await client.get(f"/user/repos?sort=updated&per_page={max(1, min(limit, 100))}")
                if res.status_code >= 400:
                    raise self._map_error(res, "repository listing")
                return [
                    {
                        "full_name": repo.get("full_name"),
                        "name": repo.get("name"),
                        "default_branch": repo.get("default_branch"),
                        "private": bool(repo.get("private")),
                        "html_url": repo.get("html_url"),
                        "updated_at": repo.get("updated_at"),
                    }
                    for repo in res.json()
                ]
        except GitHubError:
            raise
        except httpx.TimeoutException as exc:
            raise GitHubError("Timed out listing GitHub repositories.", 504) from exc
        except httpx.HTTPError as exc:
            raise GitHubError(f"Failed to list GitHub repos: {exc.__class__.__name__}.", 502) from exc

    async def list_branches(self, owner: str, repo: str) -> list[dict[str, Any]]:
        try:
            async with self._client() as client:
                res = await client.get(f"/repos/{owner}/{repo}/branches?per_page=100")
                if res.status_code >= 400:
                    raise self._map_error(res, f"branch listing for {owner}/{repo}")
                return [
                    {
                        "name": b.get("name"),
                        "commit_sha": (b.get("commit") or {}).get("sha"),
                        "protected": bool(b.get("protected")),
                    }
                    for b in res.json()
                ]
        except GitHubError:
            raise
        except httpx.TimeoutException as exc:
            raise GitHubError("Timed out listing branches.", 504) from exc
        except httpx.HTTPError as exc:
            raise GitHubError(f"Failed to list branches: {exc.__class__.__name__}.", 502) from exc
