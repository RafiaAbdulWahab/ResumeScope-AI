"""Per-IP sliding-window in-memory rate limiter (no external dependencies)."""

from __future__ import annotations

import math
import threading
import time
from collections import deque

from fastapi import HTTPException, Request

from app.config import settings


class SlidingWindowLimiter:
    """Thread-safe fixed-key sliding window using monotonic timestamps."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()
        self.last_retry_after: float = 0.0

    def allow(self, key: str, limit: int | None = None, window: int | None = None) -> tuple[bool, float]:
        limit = settings.rate_limit_requests if limit is None else limit
        window = settings.rate_limit_window_seconds if window is None else window
        if limit <= 0:
            return False, float(max(window, 1))
        now = time.monotonic()
        cutoff = now - window
        with self._lock:
            hits = self._hits.setdefault(key, deque())
            while hits and hits[0] <= cutoff:
                hits.popleft()
            if len(hits) >= limit:
                retry_after = max(0.0, hits[0] + window - now)
                self.last_retry_after = retry_after
                return False, retry_after
            hits.append(now)
            return True, 0.0

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()
        self.last_retry_after = 0.0


limiter = SlidingWindowLimiter()


def client_ip(request: Request) -> str:
    """Return the client IP, honoring X-Forwarded-For only when TRUST_PROXY=true."""
    if settings.trust_proxy:
        forwarded = request.headers.get("x-forwarded-for", "")
        if forwarded:
            first = forwarded.split(",", 1)[0].strip()
            if first:
                return first
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def rate_limit_dependency(request: Request) -> None:
    """FastAPI dependency applied to analysis endpoints."""
    allowed, retry_after = limiter.allow(client_ip(request))
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail=(
                f"Rate limit exceeded ({settings.rate_limit_requests} requests per "
                f"{settings.rate_limit_window_seconds} seconds). Please try again shortly."
            ),
            headers={"Retry-After": str(max(1, math.ceil(retry_after)))},
        )
