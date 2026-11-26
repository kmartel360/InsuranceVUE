"""Sliding-window rate limiting dependency for FastAPI Auth endpoints.

Honors ``RATELIMIT_ENABLED`` (disabled in ``TestConfig``, enabled by default in
dev/prod) and emits structured ``auth.rate_limit.exceeded`` security warnings.
"""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from collections.abc import Callable

from fastapi import HTTPException, Request, status

from app.config import get_config
from app.observability import get_logger

logger = get_logger(__name__)


class SlidingWindowLimiter:
    """Thread-safe in-memory sliding-window counter keyed by (bucket, client_ip)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._hits: dict[tuple[str, str], deque[float]] = defaultdict(deque)

    def check(self, bucket: str, client_ip: str, *, limit: int, window_seconds: int) -> tuple[bool, int]:
        now = time.monotonic()
        cutoff = now - window_seconds
        key = (bucket, client_ip)
        with self._lock:
            entries = self._hits[key]
            while entries and entries[0] <= cutoff:
                entries.popleft()
            if len(entries) >= limit:
                retry_after = max(1, int(window_seconds - (now - entries[0])) + 1)
                return False, retry_after
            entries.append(now)
            return True, 0

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


_default_limiter = SlidingWindowLimiter()


def reset_rate_limiter() -> None:
    """Clear all recorded hits (intended for unit tests)."""
    _default_limiter.reset()


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        first = forwarded.split(",", 1)[0].strip()
        if first:
            return first
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def rate_limit(
    bucket: str,
    *,
    limits: tuple[tuple[int, int], ...],
) -> Callable[[Request], None]:
    """Return a FastAPI dependency enforcing one or more ``(max_hits, window_seconds)`` rules."""

    def _dependency(request: Request) -> None:
        enabled = get_config("RATELIMIT_ENABLED", True)
        if enabled is False or str(enabled).lower() in ("false", "0", "no"):
            return
        ip = _client_ip(request)
        for max_hits, window_seconds in limits:
            allowed, retry_after = _default_limiter.check(
                f"{bucket}:{window_seconds}s",
                ip,
                limit=max_hits,
                window_seconds=window_seconds,
            )
            if not allowed:
                logger.warning(
                    "auth.rate_limit.exceeded",
                    bucket=bucket,
                    client_ip=ip,
                    limit=max_hits,
                    window_seconds=window_seconds,
                    retry_after=retry_after,
                )
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail={
                        "success": False,
                        "error": "Too Many Requests",
                        "message": "Rate limit exceeded. Please try again shortly.",
                    },
                    headers={"Retry-After": str(retry_after)},
                )

    return _dependency
