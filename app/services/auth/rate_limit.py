"""Sliding-window rate limiting dependency for FastAPI Auth endpoints.

Uses an atomic Redis ZSET Lua script when ``REDIS_URL`` is configured so rate
limits are shared across all Gunicorn/Uvicorn workers, with an automatic
thread-safe in-memory fallback when Redis is unconfigured or transiently
unavailable.

Honors ``RATELIMIT_ENABLED`` (disabled in ``TestConfig``, enabled by default in
dev/prod) and emits structured ``auth.rate_limit.exceeded`` security warnings.
"""

from __future__ import annotations

import ipaddress
import math
import os
import threading
import time
import uuid
from collections import defaultdict, deque
from collections.abc import Callable
from typing import Any

from fastapi import HTTPException, Request, status

from app.config import get_config
from app.observability import get_logger
from app.services.redis_client import get_redis_client

logger = get_logger(__name__)

_REDIS_KEY_PREFIX = "insure:ratelimit:"
_DEFAULT_TRUSTED_PROXIES = "127.0.0.0/8,::1/128,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16"

_IPNetwork = ipaddress.IPv4Network | ipaddress.IPv6Network
_IPAddress = ipaddress.IPv4Address | ipaddress.IPv6Address

# Atomic sliding-window counter in Redis using a ZSET of request timestamps (ms).
# KEYS[1] = bucket key
# ARGV[1] = now_ms
# ARGV[2] = window_ms
# ARGV[3] = limit
# ARGV[4] = unique member id
# Returns {allowed (1|0), retry_after_seconds}
_SLIDING_WINDOW_LUA = """
local key = KEYS[1]
local now_ms = tonumber(ARGV[1])
local window_ms = tonumber(ARGV[2])
local limit = tonumber(ARGV[3])
local member = ARGV[4]

local cutoff = now_ms - window_ms
redis.call('ZREMRANGEBYSCORE', key, '-inf', cutoff)

local count = redis.call('ZCARD', key)
if count >= limit then
    local oldest = redis.call('ZRANGE', key, 0, 0, 'WITHSCORES')
    local retry_ms = window_ms
    if oldest and oldest[2] then
        retry_ms = (tonumber(oldest[2]) + window_ms) - now_ms
    end
    local retry_sec = math.max(1, math.ceil(retry_ms / 1000))
    return {0, retry_sec}
end

redis.call('ZADD', key, now_ms, member)
redis.call('PEXPIRE', key, window_ms + 1000)
return {1, 0}
"""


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
    """Clear all recorded in-memory hits (intended for unit tests)."""
    _default_limiter.reset()


def _check_redis_limit(
    bucket: str,
    client_ip: str,
    *,
    limit: int,
    window_seconds: int,
) -> tuple[bool, int] | None:
    """Attempt an atomic Redis check; returns ``None`` if Redis is unavailable."""
    client = get_redis_client()
    if client is None:
        return None

    key = f"{_REDIS_KEY_PREFIX}{bucket}:{client_ip}"
    now_ms = int(time.time() * 1000)
    window_ms = window_seconds * 1000
    member = f"{now_ms}:{uuid.uuid4().hex}"
    try:
        raw_result: Any = client.eval(
            _SLIDING_WINDOW_LUA,
            1,
            key,
            now_ms,
            window_ms,
            limit,
            member,
        )
        if isinstance(raw_result, (list, tuple)) and len(raw_result) >= 2:
            allowed = bool(int(raw_result[0]))
            retry_after = max(0, int(math.ceil(float(raw_result[1]))))
            return allowed, retry_after
    except Exception as exc:
        logger.warning(
            "auth.rate_limit.redis_fallback",
            bucket=bucket,
            error=exc.__class__.__name__,
        )
    return None


def _parse_ip(raw: str) -> _IPAddress | None:
    try:
        return ipaddress.ip_address(raw.strip())
    except ValueError:
        return None


def _trusted_proxy_networks() -> tuple[_IPNetwork, ...]:
    raw = os.environ.get("TRUSTED_PROXY_IPS", _DEFAULT_TRUSTED_PROXIES).strip()
    if not raw or raw.lower() == "none":
        return ()
    networks: list[_IPNetwork] = []
    for entry in raw.split(","):
        token = entry.strip()
        if not token:
            continue
        try:
            networks.append(ipaddress.ip_network(token, strict=False))
        except ValueError:
            logger.warning("auth.rate_limit.invalid_trusted_proxy", entry=token)
    return tuple(networks)


def _is_trusted_proxy(ip_str: str, trusted: tuple[_IPNetwork, ...]) -> bool:
    if not trusted:
        return False
    addr = _parse_ip(ip_str)
    if addr is None:
        return False
    return any(addr in net for net in trusted)


def _client_ip(request: Request) -> str:
    """Resolve the real client IP while preventing ``X-Forwarded-For`` spoofing.

    Forwarded headers (``CF-Connecting-IP``, ``X-Forwarded-For``) are only
    honored when the immediate peer IP belongs to ``TRUSTED_PROXY_IPS``
    (loopback + RFC1918 Docker/LAN ranges by default). For ``X-Forwarded-For``,
    hops are walked right-to-left so client-supplied leftmost spoofed entries
    are ignored.
    """
    peer_host = request.client.host if (request.client and request.client.host) else ""
    trusted = _trusted_proxy_networks()

    if peer_host and _is_trusted_proxy(peer_host, trusted):
        cf_ip = request.headers.get("cf-connecting-ip", "").strip()
        if cf_ip and _parse_ip(cf_ip) is not None:
            return cf_ip

        forwarded = request.headers.get("x-forwarded-for", "")
        if forwarded:
            hops = [part.strip() for part in forwarded.split(",") if part.strip()]
            for hop in reversed(hops):
                if _parse_ip(hop) is not None and not _is_trusted_proxy(hop, trusted):
                    return hop
            # All hops were trusted proxies; fall back to leftmost valid IP
            for hop in hops:
                if _parse_ip(hop) is not None:
                    return hop

    return peer_host or "unknown"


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
            scoped_bucket = f"{bucket}:{window_seconds}s"
            redis_outcome = _check_redis_limit(
                scoped_bucket,
                ip,
                limit=max_hits,
                window_seconds=window_seconds,
            )
            if redis_outcome is not None:
                allowed, retry_after = redis_outcome
                backend = "redis"
            else:
                allowed, retry_after = _default_limiter.check(
                    scoped_bucket,
                    ip,
                    limit=max_hits,
                    window_seconds=window_seconds,
                )
                backend = "memory"

            if not allowed:
                logger.warning(
                    "auth.rate_limit.exceeded",
                    bucket=bucket,
                    client_ip=ip,
                    limit=max_hits,
                    window_seconds=window_seconds,
                    retry_after=retry_after,
                    backend=backend,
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
