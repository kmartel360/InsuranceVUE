"""Shared Redis client lifecycle and connectivity verification helpers.

Reads ``REDIS_URL`` from the environment (for example
``redis://:<password>@redis:6379/0``). When ``REDIS_URL`` is unset, callers
receive ``None`` from :func:`get_redis_client` and a clean ``configured=False``
report from :func:`check_redis_connection` so local/dev and test environments
continue working without a Redis server.

Run directly to verify connectivity + read/write round-trip from the CLI or
inside Docker:

    python -m app.services.redis_client
"""

from __future__ import annotations

import contextlib
import json
import os
import sys
import threading
import time
import uuid
from typing import Any
from urllib.parse import urlparse

import redis
from dotenv import load_dotenv

from app.observability import get_logger

logger = get_logger(__name__)

_DEFAULT_SOCKET_TIMEOUT_SECONDS = 2.0
_PROBE_TTL_SECONDS = 15

_client_lock = threading.Lock()
_cached_url: str | None = None
_cached_client: redis.Redis | None = None


def get_redis_url() -> str:
    """Return the configured ``REDIS_URL`` string, or ``""`` when unset."""
    return os.environ.get("REDIS_URL", "").strip()


def _safe_target(redis_url: str) -> str:
    """Return ``host:port/db`` without credentials for logs and diagnostics."""
    try:
        parsed = urlparse(redis_url)
        host = parsed.hostname or "unknown"
        port = parsed.port or 6379
        db_part = parsed.path if parsed.path and parsed.path != "/" else "/0"
        return f"{host}:{port}{db_part}"
    except Exception:
        return "invalid-url"


def _sanitize_error(exc: Exception, redis_url: str) -> str:
    """Produce a safe, concise error description with any credentials stripped."""
    if isinstance(exc, redis.AuthenticationError):
        return "Authentication failed (verify REDIS_PASSWORD / REDIS_URL credentials)"
    if isinstance(exc, redis.TimeoutError):
        return "Connection timed out"

    message = str(exc).strip() or exc.__class__.__name__
    try:
        password = urlparse(redis_url).password
        if password:
            message = message.replace(password, "***")
    except Exception:
        pass
    return message[:200]


def get_redis_client(redis_url: str | None = None) -> redis.Redis | None:
    """Return a pooled :class:`redis.Redis` client, or ``None`` if unconfigured.

    When ``redis_url`` is omitted, a process-wide pooled client keyed by the
    current ``REDIS_URL`` env var is reused across requests. Passing an explicit
    ``redis_url`` creates a standalone client (intended for CLI checks/tests).
    """
    if redis_url is not None:
        cleaned = redis_url.strip()
        if not cleaned:
            return None
        return redis.Redis.from_url(
            cleaned,
            decode_responses=True,
            socket_connect_timeout=_DEFAULT_SOCKET_TIMEOUT_SECONDS,
            socket_timeout=_DEFAULT_SOCKET_TIMEOUT_SECONDS,
            health_check_interval=30,
        )

    url = get_redis_url()
    if not url:
        return None

    global _cached_client, _cached_url
    with _client_lock:
        if _cached_client is not None and _cached_url == url:
            return _cached_client
        if _cached_client is not None:
            with contextlib.suppress(Exception):
                _cached_client.close()
        _cached_client = redis.Redis.from_url(
            url,
            decode_responses=True,
            socket_connect_timeout=_DEFAULT_SOCKET_TIMEOUT_SECONDS,
            socket_timeout=_DEFAULT_SOCKET_TIMEOUT_SECONDS,
            health_check_interval=30,
        )
        _cached_url = url
        return _cached_client


def reset_redis_client() -> None:
    """Close and clear the cached Redis client (intended for tests/shutdown)."""
    global _cached_client, _cached_url
    with _client_lock:
        if _cached_client is not None:
            with contextlib.suppress(Exception):
                _cached_client.close()
        _cached_client = None
        _cached_url = None


def check_redis_connection(
    *,
    redis_url: str | None = None,
    verify_round_trip: bool = False,
) -> dict[str, Any]:
    """Verify Redis reachability via ``PING`` (and optional write/read probe).

    Never raises — always returns a structured status dictionary suitable for
    API health responses, startup logging, and CLI verification.
    """
    effective_url = get_redis_url() if redis_url is None else redis_url.strip()
    if not effective_url:
        return {
            "configured": False,
            "connected": False,
            "latency_ms": None,
            "server_version": None,
            "error": None,
        }

    client: redis.Redis | None = None
    owns_client = redis_url is not None
    started = time.perf_counter()
    try:
        client = get_redis_client(effective_url if owns_client else None)
        if client is None:
            return {
                "configured": False,
                "connected": False,
                "latency_ms": None,
                "server_version": None,
                "error": None,
            }

        pong = client.ping()
        if not pong:
            return {
                "configured": True,
                "connected": False,
                "latency_ms": None,
                "server_version": None,
                "error": "Redis PING returned falsy response",
            }

        if verify_round_trip:
            probe_key = f"insure:healthcheck:{uuid.uuid4().hex}"
            probe_val = "ok"
            client.set(probe_key, probe_val, ex=_PROBE_TTL_SECONDS)
            read_back = client.get(probe_key)
            client.delete(probe_key)
            if read_back != probe_val:
                return {
                    "configured": True,
                    "connected": False,
                    "latency_ms": None,
                    "server_version": None,
                    "error": "Redis read/write round-trip verification failed",
                }

        latency_ms = round((time.perf_counter() - started) * 1000, 2)

        server_version: str | None = None
        try:
            info = client.info("server")
            if isinstance(info, dict):
                raw_ver = info.get("redis_version")
                if raw_ver is not None:
                    server_version = str(raw_ver)
        except Exception:
            # INFO may be restricted by ACLs; PING already proved connectivity.
            server_version = None

        return {
            "configured": True,
            "connected": True,
            "latency_ms": latency_ms,
            "server_version": server_version,
            "error": None,
        }
    except Exception as exc:
        return {
            "configured": True,
            "connected": False,
            "latency_ms": None,
            "server_version": None,
            "error": _sanitize_error(exc, effective_url),
        }
    finally:
        if owns_client and client is not None:
            with contextlib.suppress(Exception):
                client.close()


def log_redis_startup_status() -> dict[str, Any]:
    """Check Redis at application startup and emit a structured log entry."""
    url = get_redis_url()
    status = check_redis_connection()
    if not status["configured"]:
        logger.info("redis.startup.not_configured")
    elif status["connected"]:
        logger.info(
            "redis.startup.connected",
            target=_safe_target(url),
            latency_ms=status["latency_ms"],
            server_version=status["server_version"],
        )
    else:
        logger.warning(
            "redis.startup.unavailable",
            target=_safe_target(url),
            error=status["error"],
        )
    return status


def _cli_main() -> int:
    load_dotenv()
    url = get_redis_url()
    result = check_redis_connection(verify_round_trip=True)
    output = {**result, "target": _safe_target(url) if url else None}
    print(json.dumps(output, indent=2))
    return 0 if result["connected"] else 1


if __name__ == "__main__":
    sys.exit(_cli_main())
