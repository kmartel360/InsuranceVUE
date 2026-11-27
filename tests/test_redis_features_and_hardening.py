"""Tests for Redis rate limiting, JWT revocation fast-path, ASGI hardening, and LibreOffice isolation."""

from __future__ import annotations

import importlib
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
import redis
from fastapi import HTTPException
from fastapi.testclient import TestClient
from starlette.requests import Request

import models
from app.asgi import create_asgi_app
from app.services import redis_client
from app.services.auth import auth_service, token_blacklist_cache
from app.utils.documents import pdf_conversion

rate_limit_mod = importlib.import_module("app.services.auth.rate_limit")


class _MockRedisStore:
    """Minimal in-memory Redis double supporting eval, mget, set, and pipeline."""

    def __init__(self, *, fail_all: bool = False) -> None:
        self.fail_all = fail_all
        self.kv: dict[str, str] = {}
        self.zsets: dict[str, list[tuple[int, str]]] = {}
        self.mget_calls = 0

    def eval(self, _script: str, _numkeys: int, key: str, now_ms: int, window_ms: int, limit: int, member: str) -> list[int]:
        if self.fail_all:
            raise redis.ConnectionError("redis down")
        cutoff = now_ms - window_ms
        entries = [(ts, m) for ts, m in self.zsets.get(key, []) if ts > cutoff]
        if len(entries) >= limit:
            oldest_ts = min(ts for ts, _ in entries)
            retry_ms = (oldest_ts + window_ms) - now_ms
            retry_sec = max(1, (retry_ms + 999) // 1000)
            self.zsets[key] = entries
            return [0, retry_sec]
        entries.append((now_ms, member))
        self.zsets[key] = entries
        return [1, 0]

    def set(self, key: str, value: str, ex: int | None = None) -> bool:
        if self.fail_all:
            raise redis.ConnectionError("redis down")
        self.kv[key] = value
        return True

    def mget(self, *keys: str) -> list[str | None]:
        if self.fail_all:
            raise redis.ConnectionError("redis down")
        self.mget_calls += 1
        return [self.kv.get(k) for k in keys]

    def pipeline(self, transaction: bool = False) -> _MockPipeline:
        return _MockPipeline(self)

    def close(self) -> None:
        return None


class _MockPipeline:
    def __init__(self, store: _MockRedisStore) -> None:
        self._store = store
        self._ops: list[tuple[str, str]] = []

    def set(self, key: str, value: str, ex: int | None = None) -> _MockPipeline:
        self._ops.append((key, value))
        return self

    def execute(self) -> list[bool]:
        if self._store.fail_all:
            raise redis.ConnectionError("redis down")
        for key, value in self._ops:
            self._store.kv[key] = value
        return [True] * len(self._ops)


def _dummy_request(ip: str = "198.51.100.42") -> Request:
    scope: dict[str, Any] = {
        "type": "http",
        "method": "POST",
        "path": "/api/auth/login",
        "headers": [(b"x-forwarded-for", ip.encode())],
        "client": (ip, 12345),
    }
    return Request(scope)


# ---------------------------------------------------------------------------
# Redis-backed sliding-window rate limiter
# ---------------------------------------------------------------------------


def test_rate_limit_uses_redis_and_enforces_across_calls(monkeypatch):
    store = _MockRedisStore()
    monkeypatch.setattr(rate_limit_mod, "get_redis_client", lambda: store)
    monkeypatch.setattr(
        rate_limit_mod,
        "get_config",
        lambda key, default=None: True if key == "RATELIMIT_ENABLED" else default,
    )

    dep = rate_limit_mod.rate_limit("login_test", limits=((2, 60),))
    req = _dummy_request()

    dep(req)
    dep(req)
    with pytest.raises(HTTPException) as exc_info:
        dep(req)

    assert exc_info.value.status_code == 429
    assert exc_info.value.headers is not None
    assert int(exc_info.value.headers["Retry-After"]) >= 1
    assert any(k.startswith("insure:ratelimit:login_test:60s:") for k in store.zsets)


def test_rate_limit_falls_back_to_memory_when_redis_errors(monkeypatch):
    rate_limit_mod.reset_rate_limiter()
    store = _MockRedisStore(fail_all=True)
    monkeypatch.setattr(rate_limit_mod, "get_redis_client", lambda: store)
    monkeypatch.setattr(
        rate_limit_mod,
        "get_config",
        lambda key, default=None: True if key == "RATELIMIT_ENABLED" else default,
    )

    dep = rate_limit_mod.rate_limit("fallback_test", limits=((1, 60),))
    req = _dummy_request("203.0.113.9")

    dep(req)
    with pytest.raises(HTTPException) as exc_info:
        dep(req)
    assert exc_info.value.status_code == 429
    rate_limit_mod.reset_rate_limiter()


# ---------------------------------------------------------------------------
# Redis fast-path JWT revocation (TokenBlacklist)
# ---------------------------------------------------------------------------


def test_token_blacklist_redis_hydrates_and_serves_hot_path_without_db(db, test_user, monkeypatch):
    store = _MockRedisStore()
    monkeypatch.setattr(token_blacklist_cache, "get_redis_client", lambda: store)

    # Seed an existing DB revocation before Redis is warm
    entry = models.TokenBlacklist()
    entry.jti = "preexisting-revoked-jti"
    entry.user_id = test_user.id
    entry.revoked_at = datetime.now(UTC).replace(tzinfo=None)
    entry.expires_at = (datetime.now(UTC) + timedelta(hours=4)).replace(tzinfo=None)
    db.session.add(entry)
    db.session.commit()

    # Cold check hydrates from Postgres into Redis
    assert token_blacklist_cache.is_jti_revoked(db.session, "preexisting-revoked-jti") is True
    assert token_blacklist_cache._WARM_KEY in store.kv
    assert f"{token_blacklist_cache._KEY_PREFIX}preexisting-revoked-jti" in store.kv

    # Hot-path check for clean JTI must NOT query Postgres
    def _boom(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("DB should not be queried on warm Redis cache hit")

    monkeypatch.setattr(db.session, "execute", _boom)
    assert token_blacklist_cache.is_jti_revoked(db.session, "fresh-valid-jti") is False
    assert token_blacklist_cache.is_jti_revoked(db.session, "preexisting-revoked-jti") is True


def test_blacklist_access_token_mirrors_to_redis_immediately(db, test_user, monkeypatch):
    store = _MockRedisStore()
    store.kv[token_blacklist_cache._WARM_KEY] = "1"
    monkeypatch.setattr(token_blacklist_cache, "get_redis_client", lambda: store)

    token = auth_service.generate_access_token(test_user)
    auth_service.blacklist_access_token(db.session, token)
    db.session.commit()

    payload, reason = auth_service.verify_token_with_reason(db.session, token)
    assert payload is None
    assert reason == "TOKEN_REVOKED"
    assert len([k for k in store.kv if k != token_blacklist_cache._WARM_KEY]) == 1


# ---------------------------------------------------------------------------
# ASGI hardening: /healthz, /readyz, GZipMiddleware, MAX_CONTENT_LENGTH
# ---------------------------------------------------------------------------


def test_healthz_and_readyz_endpoints(asgi_client, monkeypatch):
    health_resp = asgi_client.get("/healthz")
    assert health_resp.status_code == 200
    assert health_resp.json() == {"status": "ok"}

    # Unconfigured Redis -> 200 ok
    monkeypatch.delenv("REDIS_URL", raising=False)
    redis_client.reset_redis_client()
    ready_ok = asgi_client.get("/readyz")
    assert ready_ok.status_code == 200
    body = ready_ok.json()
    assert body["status"] == "ok"
    assert body["checks"]["database"]["connected"] is True
    assert body["checks"]["redis"]["configured"] is False

    # Configured but unreachable Redis -> 200 degraded by default, 503 with strict=true
    monkeypatch.setattr(
        "app.asgi.check_redis_connection",
        lambda: {
            "configured": True,
            "connected": False,
            "latency_ms": None,
            "server_version": None,
            "error": "Connection refused",
        },
    )
    degraded = asgi_client.get("/readyz")
    assert degraded.status_code == 200
    assert degraded.json()["status"] == "degraded"

    strict_resp = asgi_client.get("/readyz?strict=true")
    assert strict_resp.status_code == 503
    assert strict_resp.json()["status"] == "unavailable"


def test_asgi_gzip_compresses_large_json_responses(asgi_client, admin_headers):
    resp = asgi_client.get(
        "/openapi.json",
        headers={**admin_headers, "Accept-Encoding": "gzip"},
    )
    assert resp.status_code == 200
    assert resp.headers.get("content-encoding") == "gzip"
    assert "paths" in resp.json()


def test_asgi_max_body_size_rejects_oversized_requests(app, monkeypatch):
    monkeypatch.setenv("MAX_REQUEST_BODY_BYTES", "128")
    asgi_app = create_asgi_app(app)

    with TestClient(asgi_app) as client:
        # Fast-path Content-Length rejection
        resp = client.post(
            "/api/auth/login",
            content=b"x" * 256,
            headers={
                "Content-Type": "application/json",
                "Origin": "https://insure.kmartel.com",
            },
        )
        assert resp.status_code == 413
        body = resp.json()
        assert body["success"] is False
        assert body["error"] == "Payload Too Large"
        assert resp.headers["x-content-type-options"] == "nosniff"
        assert resp.headers["access-control-allow-origin"] == "https://insure.kmartel.com"


# ---------------------------------------------------------------------------
# Per-call LibreOffice user profile isolation
# ---------------------------------------------------------------------------


def test_libreoffice_uses_unique_temporary_user_profile_per_call(tmp_path, monkeypatch):
    seen_profiles: list[str] = []

    def _fake_run(cmd: list[str], **_kwargs: Any) -> subprocess.CompletedProcess[str]:
        profile_arg = next(arg for arg in cmd if arg.startswith("-env:UserInstallation="))
        seen_profiles.append(profile_arg)
        outdir = Path(cmd[cmd.index("--outdir") + 1])
        src = Path(cmd[-1])
        (outdir / f"{src.stem}.pdf").write_bytes(b"%PDF-1.4\n")
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(subprocess, "run", _fake_run)

    docx1 = tmp_path / "one.docx"
    docx2 = tmp_path / "two.docx"
    docx1.write_bytes(b"PK")
    docx2.write_bytes(b"PK")

    assert pdf_conversion._docx_to_pdf_libreoffice(docx1, tmp_path / "one.pdf") is True
    assert pdf_conversion._docx_to_pdf_libreoffice(docx2, tmp_path / "two.pdf") is True

    assert len(seen_profiles) == 2
    assert seen_profiles[0] != seen_profiles[1]
    assert all(p.startswith("-env:UserInstallation=file://") for p in seen_profiles)
    assert all("libreoffice-profile-" in p for p in seen_profiles)


# ---------------------------------------------------------------------------
# Quick Wins: SQLAlchemy pool options, trusted proxy IP resolution, async SMTP
# ---------------------------------------------------------------------------


def test_sqlalchemy_engine_pool_options_hardened():
    from app.config import Config

    opts = Config.SQLALCHEMY_ENGINE_OPTIONS
    assert opts["pool_pre_ping"] is True
    assert opts["pool_recycle"] >= 300
    assert opts["pool_size"] >= 1
    assert opts["max_overflow"] >= 1
    assert opts["pool_timeout"] >= 5


def test_rate_limit_client_ip_blocks_spoofed_xff_and_honors_trusted_proxies(monkeypatch):
    def _req(peer: str, headers: list[tuple[bytes, bytes]]) -> Request:
        return Request(
            {
                "type": "http",
                "method": "POST",
                "path": "/api/auth/login",
                "headers": headers,
                "client": (peer, 50000),
            }
        )

    monkeypatch.delenv("TRUSTED_PROXY_IPS", raising=False)

    # Direct public peer cannot spoof X-Forwarded-For or CF-Connecting-IP
    untrusted = _req(
        "198.51.100.10",
        [(b"x-forwarded-for", b"9.9.9.9"), (b"cf-connecting-ip", b"8.8.8.8")],
    )
    assert rate_limit_mod._client_ip(untrusted) == "198.51.100.10"

    # Trusted Docker bridge proxy: walks XFF right-to-left, skipping trusted internal hops
    # and ignoring spoofed leftmost client-supplied IP (1.1.1.1)
    proxied_xff = _req(
        "172.18.0.2",
        [(b"x-forwarded-for", b"1.1.1.1, 203.0.113.55, 10.0.0.5")],
    )
    assert rate_limit_mod._client_ip(proxied_xff) == "203.0.113.55"

    # Trusted Docker bridge proxy: CF-Connecting-IP is ignored unless TRUST_CLOUDFLARE_HEADER=true
    monkeypatch.delenv("TRUST_CLOUDFLARE_HEADER", raising=False)
    proxied_cf = _req(
        "172.18.0.2",
        [(b"cf-connecting-ip", b"203.0.113.77"), (b"x-forwarded-for", b"1.1.1.1")],
    )
    assert rate_limit_mod._client_ip(proxied_cf) == "1.1.1.1"

    # When TRUST_CLOUDFLARE_HEADER=true, prefers CF-Connecting-IP from trusted proxies
    monkeypatch.setenv("TRUST_CLOUDFLARE_HEADER", "true")
    assert rate_limit_mod._client_ip(proxied_cf) == "203.0.113.77"

    # Disabling trusted proxies via TRUSTED_PROXY_IPS=none ignores all forwarded headers
    monkeypatch.setenv("TRUSTED_PROXY_IPS", "none")
    assert rate_limit_mod._client_ip(proxied_cf) == "172.18.0.2"


def test_forgot_password_offloads_smtp_to_background_tasks(asgi_client, db, test_user, monkeypatch):
    from fastapi import BackgroundTasks

    sent_calls: list[tuple[str, str, str | None]] = []

    def _fake_send(to_email: str, reset_token: str, *, frontend_url: str | None = None) -> None:
        sent_calls.append((to_email, reset_token, frontend_url))

    monkeypatch.setattr(auth_service, "_send_reset_email", _fake_send)

    # 1. Service-level check: enqueues task without sending inline
    bg = BackgroundTasks()
    msg = auth_service.request_password_reset(db.session, email=test_user.email, background_tasks=bg)
    assert "reset link" in msg
    assert len(bg.tasks) == 1
    assert sent_calls == []

    # 2. Full FastAPI route check: returns 200 and Starlette runs background task after response
    resp = asgi_client.post("/api/auth/forgot-password", json={"email": test_user.email})
    assert resp.status_code == 200
    assert len(sent_calls) == 1
    to_email, token, frontend_url = sent_calls[0]
    assert to_email == test_user.email
    assert token
    assert frontend_url

