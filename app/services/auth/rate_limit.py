"""Sliding-window rate limiting dependency for FastAPI Auth endpoints.

Uses an atomic Redis ZSET Lua script when ``REDIS_URL`` is configured so rate
limits are shared across all Gunicorn/Uvicorn workers, with an automatic
thread-safe in-memory fallback when Redis is unconfigured or transiently
unavailable.

Honors ``RATELIMIT_ENABLED`` (disabled in ``TestConfig``, enabled by default in
dev/prod) and emits structured ``auth.rate_limit.exceeded`` security warnings.
"""

from __future__ import annotations

import contextlib
import hashlib
import ipaddress
import math
import os
import threading
import time
import uuid
from collections import deque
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

    _MAX_KEYS = 10_000

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._hits: dict[tuple[str, str], deque[float]] = {}

    def _prune_stale_unlocked(self, now: float, max_age: float) -> None:
        cutoff = now - max_age
        stale = [k for k, q in self._hits.items() if not q or q[-1] <= cutoff]
        for k in stale:
            del self._hits[k]
        # Hard cap to prevent unbounded memory growth under rotating-IP floods.
        while len(self._hits) >= self._MAX_KEYS:
            oldest_key = next(iter(self._hits))
            del self._hits[oldest_key]

    def check(self, bucket: str, client_ip: str, *, limit: int, window_seconds: int) -> tuple[bool, int]:
        now = time.monotonic()
        cutoff = now - window_seconds
        key = (bucket, client_ip)
        with self._lock:
            entries = self._hits.get(key)
            if entries is not None:
                while entries and entries[0] <= cutoff:
                    entries.popleft()
                if not entries:
                    del self._hits[key]
                    entries = None
            if entries is not None and len(entries) >= limit:
                retry_after = max(1, int(window_seconds - (now - entries[0])) + 1)
                return False, retry_after
            if entries is None:
                if len(self._hits) >= self._MAX_KEYS:
                    self._prune_stale_unlocked(now, max(window_seconds, 3600))
                entries = deque()
                self._hits[key] = entries
            entries.append(now)
            return True, 0

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()

    def clear_key(self, bucket: str, identifier: str) -> None:
        with self._lock:
            self._hits.pop((bucket, identifier), None)

    def count(self, bucket: str, identifier: str, *, window_seconds: int) -> tuple[int, int]:
        now = time.monotonic()
        cutoff = now - window_seconds
        key = (bucket, identifier)
        with self._lock:
            entries = self._hits.get(key)
            if not entries:
                return 0, 0
            while entries and entries[0] <= cutoff:
                entries.popleft()
            if not entries:
                del self._hits[key]
                return 0, 0
            retry_after = max(1, int(window_seconds - (now - entries[0])) + 1)
            return len(entries), retry_after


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


def _trust_cloudflare_header() -> bool:
    return os.environ.get("TRUST_CLOUDFLARE_HEADER", "").strip().lower() in ("1", "true", "yes")


def _client_ip(request: Request) -> str:
    """Resolve the real client IP while preventing ``X-Forwarded-For`` spoofing.

    Forwarded headers are only honored when the immediate peer IP belongs to
    ``TRUSTED_PROXY_IPS`` (loopback + RFC1918 Docker/LAN ranges by default).
    ``CF-Connecting-IP`` is only honored when ``TRUST_CLOUDFLARE_HEADER=true``
    so non-Cloudflare reverse proxies cannot be bypassed by spoofed headers.
    For ``X-Forwarded-For``, hops are walked right-to-left so client-supplied
    leftmost spoofed entries are ignored.
    """
    peer_host = request.client.host if (request.client and request.client.host) else ""
    trusted = _trusted_proxy_networks()

    if peer_host and _is_trusted_proxy(peer_host, trusted):
        if _trust_cloudflare_header():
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


def _rate_limit_enabled() -> bool:
    enabled = get_config("RATELIMIT_ENABLED", True)
    return not (enabled is False or str(enabled).lower() in ("false", "0", "no"))


def _account_key(email: str) -> str:
    return hashlib.sha256(email.strip().lower().encode()).hexdigest()[:24]


_ACCOUNT_LOGIN_BUCKET = "auth.login.account"
_ACCOUNT_LOGIN_MAX_FAILURES = 10
_ACCOUNT_LOGIN_WINDOW_SECONDS = 900  # 15 minutes


def check_account_login_limit(email: str) -> None:
    """Reject login attempts for an email that exceeded failed-attempt threshold."""
    if not _rate_limit_enabled() or not email.strip():
        return
    ident = _account_key(email)
    client = get_redis_client()
    if client is not None:
        key = f"{_REDIS_KEY_PREFIX}{_ACCOUNT_LOGIN_BUCKET}:{ident}"
        now_ms = int(time.time() * 1000)
        cutoff = now_ms - (_ACCOUNT_LOGIN_WINDOW_SECONDS * 1000)
        try:
            client.zremrangebyscore(key, "-inf", cutoff)
            count = int(client.zcard(key))
            if count >= _ACCOUNT_LOGIN_MAX_FAILURES:
                oldest = client.zrange(key, 0, 0, withscores=True)
                retry_after = _ACCOUNT_LOGIN_WINDOW_SECONDS
                if oldest:
                    retry_ms = (float(oldest[0][1]) + _ACCOUNT_LOGIN_WINDOW_SECONDS * 1000) - now_ms
                    retry_after = max(1, int(math.ceil(retry_ms / 1000)))
                logger.warning("auth.login.account_throttled", retry_after=retry_after)
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail={"error": "Too many failed login attempts for this account. Please try again later."},
                    headers={"Retry-After": str(retry_after)},
                )
            return
        except HTTPException:
            raise
        except Exception:
            pass

    count, retry_after = _default_limiter.count(
        _ACCOUNT_LOGIN_BUCKET,
        ident,
        window_seconds=_ACCOUNT_LOGIN_WINDOW_SECONDS,
    )
    if count >= _ACCOUNT_LOGIN_MAX_FAILURES:
        logger.warning("auth.login.account_throttled", retry_after=retry_after)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={"error": "Too many failed login attempts for this account. Please try again later."},
            headers={"Retry-After": str(retry_after)},
        )


def record_failed_login(email: str) -> None:
    """Record a failed login attempt for per-account brute-force protection."""
    if not _rate_limit_enabled() or not email.strip():
        return
    ident = _account_key(email)
    res = _check_redis_limit(
        _ACCOUNT_LOGIN_BUCKET,
        ident,
        limit=_ACCOUNT_LOGIN_MAX_FAILURES + 1,
        window_seconds=_ACCOUNT_LOGIN_WINDOW_SECONDS,
    )
    if res is None:
        _default_limiter.check(
            _ACCOUNT_LOGIN_BUCKET,
            ident,
            limit=_ACCOUNT_LOGIN_MAX_FAILURES + 1,
            window_seconds=_ACCOUNT_LOGIN_WINDOW_SECONDS,
        )


def clear_failed_logins(email: str) -> None:
    """Clear failed login counters after a successful authentication."""
    if not email.strip():
        return
    ident = _account_key(email)
    client = get_redis_client()
    if client is not None:
        with contextlib.suppress(Exception):
            client.delete(f"{_REDIS_KEY_PREFIX}{_ACCOUNT_LOGIN_BUCKET}:{ident}")
    _default_limiter.clear_key(_ACCOUNT_LOGIN_BUCKET, ident)


def rate_limit(
    bucket: str,
    *,
    limits: tuple[tuple[int, int], ...],
) -> Callable[[Request], None]:
    """Return a FastAPI dependency enforcing one or more ``(max_hits, window_seconds)`` rules."""

    def _dependency(request: Request) -> None:
        if not _rate_limit_enabled():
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
