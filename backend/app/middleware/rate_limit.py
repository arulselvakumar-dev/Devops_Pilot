from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from fastapi import Request, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Lightweight sliding-window in-memory rate limiter per client IP.

    Protects API endpoints from burst abuse on single-node deployments.
    For multi-replica deployments, enforce rate limiting at Nginx/API gateway.
    """

    def __init__(self, app, requests_per_minute: int = 120, enabled: bool = True) -> None:
        super().__init__(app)
        self.limit = max(1, requests_per_minute)
        self.enabled = enabled
        self.window_seconds = 60.0
        self._lock = threading.Lock()
        self._buckets: dict[str, deque[float]] = defaultdict(deque)

    async def dispatch(self, request: Request, call_next):
        if not self.enabled or request.url.path in {"/", "/api/v1/health", "/api/v1/health/ready"}:
            return await call_next(request)

        client_ip = request.client.host if request.client else "unknown"
        now = time.monotonic()
        cutoff = now - self.window_seconds

        with self._lock:
            bucket = self._buckets[client_ip]
            while bucket and bucket[0] < cutoff:
                bucket.popleft()
            if len(bucket) >= self.limit:
                request_id = getattr(request.state, "request_id", "")
                return JSONResponse(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    content={
                        "detail": "Rate limit exceeded. Please wait before retrying.",
                        "error_code": "rate_limit_exceeded",
                        "request_id": request_id,
                    },
                    headers={"Retry-After": "60"},
                )
            bucket.append(now)

        return await call_next(request)
