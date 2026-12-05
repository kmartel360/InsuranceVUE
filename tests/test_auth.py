"""Auth & IAM tests covering FastAPI /api/auth/* routes, security hardening,
Authlib OIDC discovery, rate limiting, and the legacy Flask global JWT middleware.
"""

from __future__ import annotations

import os

import models
from app.services.auth import generate_access_token
from app.services.auth.rate_limit import reset_rate_limiter


def test_login_success(asgi_client, test_user):
    resp = asgi_client.post(
        "/api/auth/login",
        json={"email": "user@example.com", "password": "TestPass123!"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["user"]["email"] == "user@example.com"
    assert body["csrf_token"]
    assert body["access_token"]
    assert body["refresh_token"]
    set_cookies = resp.headers.get_list("set-cookie")
    assert any("access_token=" in cookie for cookie in set_cookies)
    assert any("csrf_token=" in cookie for cookie in set_cookies)


def test_login_wrong_password(asgi_client, test_user):
    resp = asgi_client.post(
        "/api/auth/login",
        json={"email": "user@example.com", "password": "wrong"},
    )
    assert resp.status_code == 401


def test_login_unknown_email(asgi_client):
    resp = asgi_client.post(
        "/api/auth/login",
        json={"email": "nobody@example.com", "password": "whatever"},
    )
    assert resp.status_code == 401


def test_login_inactive_user_rejected(asgi_client, make_user):
    make_user(email="inactive@example.com", password="TestPass123!", active=False)
    resp = asgi_client.post(
        "/api/auth/login",
        json={"email": "inactive@example.com", "password": "TestPass123!"},
    )
    assert resp.status_code == 401


def test_verify_and_logout_blacklist_access_token_and_revoke_refresh(asgi_client, test_user):
    login_resp = asgi_client.post(
        "/api/auth/login",
        json={"email": "user@example.com", "password": "TestPass123!"},
    )
    assert login_resp.status_code == 200
    tokens = login_resp.json()
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    verify_resp = asgi_client.get("/api/auth/verify", headers=headers)
    assert verify_resp.status_code == 200
    assert verify_resp.json()["user"]["email"] == "user@example.com"

    logout_resp = asgi_client.post(
        "/api/auth/logout",
        json={"refresh_token": tokens["refresh_token"]},
        headers=headers,
    )
    assert logout_resp.status_code == 200

    # Blacklisted access token must be rejected
    assert asgi_client.get("/api/auth/verify", headers=headers).status_code == 401
    # Revoked refresh token must be rejected
    assert asgi_client.post(
        "/api/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    ).status_code == 401


def test_logout_without_refresh_token_revokes_session_via_access_sid(asgi_client, test_user):
    """Browser logout omits the path-scoped refresh_token cookie; sid must still revoke it."""
    login_resp = asgi_client.post(
        "/api/auth/login",
        json={"email": "user@example.com", "password": "TestPass123!"},
    )
    assert login_resp.status_code == 200
    tokens = login_resp.json()
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    # Logout with NO refresh_token in body or cookie (mirrors real browser logout)
    logout_resp = asgi_client.post("/api/auth/logout", headers=headers)
    assert logout_resp.status_code == 200

    # Both the access token AND the underlying refresh session must be revoked
    assert asgi_client.get("/api/auth/verify", headers=headers).status_code == 401
    assert asgi_client.post(
        "/api/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    ).status_code == 401


def test_refresh_rotates_and_detects_reuse_in_production(asgi_client, test_user, monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    login_resp = asgi_client.post(
        "/api/auth/login",
        json={"email": "user@example.com", "password": "TestPass123!"},
    )
    assert login_resp.status_code == 200
    rt1 = login_resp.json()["refresh_token"]

    rotated = asgi_client.post("/api/auth/refresh", json={"refresh_token": rt1})
    assert rotated.status_code == 200
    rt2 = rotated.json()["refresh_token"]
    assert rt2 != rt1

    # Replaying the rotated (already revoked) rt1 invalidates ALL user refresh tokens (including rt2)
    replay = asgi_client.post("/api/auth/refresh", json={"refresh_token": rt1})
    assert replay.status_code == 401

    after_replay = asgi_client.post("/api/auth/refresh", json={"refresh_token": rt2})
    assert after_replay.status_code == 401


def test_password_reset_is_single_use_and_revokes_existing_refresh_tokens(asgi_client, db, test_user):
    login_resp = asgi_client.post(
        "/api/auth/login",
        json={"email": "user@example.com", "password": "TestPass123!"},
    )
    assert login_resp.status_code == 200
    old_refresh = login_resp.json()["refresh_token"]

    reset_token = generate_access_token(test_user, expiration_hours=1, token_type="password_reset")

    # Weak password rejected with 422 Marshmallow-compatible details dict
    weak = asgi_client.post(
        "/api/auth/reset-password",
        json={"reset_token": reset_token, "new_password": "short"},
    )
    assert weak.status_code == 422
    assert "new_password" in weak.json()["details"]

    # First reset succeeds
    ok = asgi_client.post(
        "/api/auth/reset-password",
        json={"reset_token": reset_token, "new_password": "NewStrongPassword123!"},
    )
    assert ok.status_code == 200

    # Replaying the same reset token must fail (single-use!)
    replay = asgi_client.post(
        "/api/auth/reset-password",
        json={"reset_token": reset_token, "new_password": "AnotherStrongPassword456!"},
    )
    assert replay.status_code == 401

    # Existing refresh token issued before password reset must now be revoked
    stale_refresh = asgi_client.post("/api/auth/refresh", json={"refresh_token": old_refresh})
    assert stale_refresh.status_code == 401

    # New password works for login
    new_login = asgi_client.post(
        "/api/auth/login",
        json={"email": "user@example.com", "password": "NewStrongPassword123!"},
    )
    assert new_login.status_code == 200


def test_auth_rate_limiter_enforces_429_when_enabled(asgi_client, app, monkeypatch):
    reset_rate_limiter()
    monkeypatch.setitem(app.config, "RATELIMIT_ENABLED", True)
    try:
        # /forgot-password allows 5 requests per minute
        for _ in range(5):
            r = asgi_client.post("/api/auth/forgot-password", json={"email": "nobody@example.com"})
            assert r.status_code == 200
        blocked = asgi_client.post("/api/auth/forgot-password", json={"email": "nobody@example.com"})
        assert blocked.status_code == 429
        assert "retry-after" in blocked.headers
    finally:
        reset_rate_limiter()
        os.environ.pop("RATELIMIT_ENABLED", None)


def test_google_status_and_unlink(asgi_client, db, auth_headers, test_user):
    test_user.google_sub = "google-sub-123"
    test_user.google_login_email = "user@gmail.com"
    db.session.commit()

    status_resp = asgi_client.get("/api/auth/google/status", headers=auth_headers)
    assert status_resp.status_code == 200
    assert status_resp.json() == {"linked": True, "email": "user@gmail.com"}

    unlink_resp = asgi_client.delete("/api/auth/google/unlink", headers=auth_headers)
    assert unlink_resp.status_code == 200
    refreshed = db.session.get(models.User, test_user.id)
    assert refreshed.google_sub is None
    assert refreshed.google_login_email is None


def test_api_route_without_token_is_rejected(asgi_client):
    """Protected /api/* routes must reject requests without a token."""
    resp = asgi_client.get("/api/document-categories")
    assert resp.status_code == 401


def test_api_route_with_bearer_token_succeeds(asgi_client, auth_headers):
    resp = asgi_client.get("/api/document-categories", headers=auth_headers)
    assert resp.status_code == 200


def test_api_route_with_garbage_token_is_rejected(asgi_client):
    resp = asgi_client.get("/api/document-categories", headers={"Authorization": "Bearer not-a-real-token"})
    assert resp.status_code == 401


def test_get_current_user_offloads_db_lookup_off_event_loop(monkeypatch, db, test_user):
    """Regression: get_current_user must run sync DB queries off the asyncio event loop.

    Running resolve_user_from_request synchronously on the event loop deadlocks
    the SQLAlchemy QueuePool when > (pool_size + max_overflow) concurrent
    requests arrive because waiting requests block get_db() teardowns.
    """
    import asyncio
    import threading
    from starlette.requests import Request
    from app.extensions import db
    from app.fastapi_deps import get_current_user
    from app.observability import get_actor_email, get_actor_id
    from app.services.auth.auth_service import generate_access_token

    token = generate_access_token(test_user)
    event_loop_thread_id = threading.get_ident()
    resolver_thread_ids: list[int] = []

    import app.fastapi_deps as deps_mod

    original_resolve = deps_mod.resolve_user_from_request

    def _spied_resolve(request, session):
        resolver_thread_ids.append(threading.get_ident())
        return original_resolve(request, session)

    monkeypatch.setattr(deps_mod, "resolve_user_from_request", _spied_resolve)

    async def _run():
        nonlocal event_loop_thread_id
        event_loop_thread_id = threading.get_ident()
        scope = {
            "type": "http",
            "method": "GET",
            "path": "/api/auth/verify",
            "headers": [(b"authorization", f"Bearer {token}".encode())],
            "query_string": b"",
        }
        request = Request(scope)
        with db.session_scope() as session:
            user = await get_current_user(request, session)
            return user.id, get_actor_id(), get_actor_email()

    resolved_user_id, actor_id, actor_email = asyncio.run(_run())
    assert resolved_user_id == test_user.id
    assert resolver_thread_ids, "resolve_user_from_request was not invoked"
    assert resolver_thread_ids[0] != event_loop_thread_id, (
        "resolve_user_from_request ran directly on the asyncio event loop thread!"
    )
    assert actor_id == test_user.id
    assert actor_email == test_user.email


def test_session_metadata_capture_and_admin_active_sessions_endpoint(
    asgi_client,
    make_user,
    monkeypatch,
):
    """Login captures device, IP, and trusted Cloudflare location; admin can list/revoke globally."""
    import importlib

    rl_mod = importlib.import_module("app.services.auth.rate_limit")
    sm_mod = importlib.import_module("app.services.auth.session_metadata")

    monkeypatch.setenv("TRUST_CLOUDFLARE_HEADER", "true")
    # Starlette's TestClient sets request.client.host="testclient"; simulate traffic
    # arriving from a trusted Docker/Cloudflare Tunnel proxy hop.
    monkeypatch.setattr(rl_mod, "_is_trusted_proxy", lambda host, nets: True)
    monkeypatch.setattr(sm_mod, "_is_trusted_proxy", lambda host, nets: True)

    admin = make_user(email="admin-sessions@example.com", password="AdminPass123!", is_admin=True)
    staff = make_user(email="staff-sessions@example.com", password="StaffPass123!", is_admin=False)

    staff_login = asgi_client.post(
        "/api/auth/login",
        json={"email": staff.email, "password": "StaffPass123!"},
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36",
            "CF-Connecting-IP": "198.51.100.42",
            "CF-IPCity": "Moncton",
            "CF-Region-Code": "NB",
            "CF-IPCountry": "CA",
        },
    )
    assert staff_login.status_code == 200
    staff_tokens = staff_login.json()
    staff_headers = {"Authorization": f"Bearer {staff_tokens['access_token']}"}

    # Self-service sessions endpoint includes device, location, IP, and last_seen_at
    my_sessions = asgi_client.get("/api/users/me/sessions", headers=staff_headers)
    assert my_sessions.status_code == 200
    rows = my_sessions.json()["data"]
    assert len(rows) == 1
    assert rows[0]["device_label"] == "Chrome on Windows"
    assert rows[0]["ip_address"] == "198.51.100.42"
    assert rows[0]["location"] == "Moncton, NB, CA"
    assert rows[0]["last_seen_at"] is not None
    assert rows[0]["last_seen_at"].endswith("Z")
    assert rows[0]["issued_at"].endswith("Z")
    assert rows[0]["is_current"] is True
    staff_session_id = rows[0]["id"]

    # Non-admin must be blocked from global admin sessions endpoint
    forbidden = asgi_client.get("/api/iam/sessions", headers=staff_headers)
    assert forbidden.status_code == 403

    # Admin login from Android WebView with spoofed headers disabled check separately
    admin_login = asgi_client.post(
        "/api/auth/login",
        json={"email": admin.email, "password": "AdminPass123!"},
        headers={
            "User-Agent": "Mozilla/5.0 (Linux; Android 14; Pixel 8 Build/UQ1A; wv) AppleWebKit/537.36 Version/4.0 Chrome/130.0.0.0 Mobile Safari/537.36",
            "CF-Connecting-IP": "203.0.113.9",
            "CF-IPCountry": "CA",
        },
    )
    assert admin_login.status_code == 200
    admin_headers = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}

    # Global admin sessions endpoint lists both logged-in users
    all_resp = asgi_client.get("/api/iam/sessions", headers=admin_headers)
    assert all_resp.status_code == 200
    body = all_resp.json()
    assert body["total"] >= 2
    assert body["unique_users"] >= 2
    by_email = {item["user_email"]: item for item in body["data"]}
    assert by_email[staff.email]["device_label"] == "Chrome on Windows"
    assert by_email[staff.email]["location"] == "Moncton, NB, CA"
    assert by_email[admin.email]["device_label"] == "Android App (WebView)"
    assert by_email[admin.email]["is_current"] is True

    # Search filter narrows by location/IP
    filtered = asgi_client.get("/api/iam/sessions?search=Moncton", headers=admin_headers)
    assert filtered.status_code == 200
    assert [r["user_email"] for r in filtered.json()["data"]] == [staff.email]

    # Admin can revoke a single session across users (with CSRF header for cookie session)
    admin_csrf = admin_login.json()["csrf_token"]
    del_resp = asgi_client.delete(
        f"/api/iam/sessions/{staff_session_id}",
        headers={**admin_headers, "X-CSRF-Token": admin_csrf},
    )
    assert del_resp.status_code == 200

    # Revoked session's refresh token must now fail (clear admin cookie jar first)
    asgi_client.cookies.clear()
    refresh_resp = asgi_client.post(
        "/api/auth/refresh",
        json={"refresh_token": staff_tokens["refresh_token"]},
    )
    assert refresh_resp.status_code == 401


def test_session_metadata_ignores_cloudflare_headers_when_untrusted(monkeypatch):
    """Spoofed CF-IPCity/CF-IPCountry headers are ignored when TRUST_CLOUDFLARE_HEADER is false."""
    from starlette.requests import Request
    from app.services.auth.session_metadata import extract_session_metadata

    monkeypatch.setenv("TRUST_CLOUDFLARE_HEADER", "false")
    scope = {
        "type": "http",
        "method": "POST",
        "path": "/api/auth/login",
        "client": ("192.168.0.50", 54321),
        "headers": [
            (b"user-agent", b"Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/605.1.15 Version/17.0 Safari/605.1.15"),
            (b"cf-connecting-ip", b"198.51.100.99"),
            (b"cf-ipcity", b"SpoofedCity"),
            (b"cf-ipcountry", b"ZZ"),
        ],
        "query_string": b"",
    }
    meta = extract_session_metadata(Request(scope))
    assert meta.ip_address == "192.168.0.50"
    assert meta.location == "Local network"
    assert meta.device_label == "Safari on macOS"


def test_browser_login_and_cookie_refresh_omit_tokens_and_block_dummy_body_bypass(
    asgi_client, make_user
):
    """M2-06 + second-pass: browser cookie flows omit raw JWTs and block dummy-body CSRF/cookie exfiltration."""
    user = make_user(email="cookie-flow@example.com", password="CookiePass123!", is_admin=False)

    asgi_client.cookies.clear()
    login_resp = asgi_client.post(
        "/api/auth/login",
        json={
            "email": user.email,
            "password": "CookiePass123!",
            "remember_me": True,
            "include_tokens": False,
        },
    )
    assert login_resp.status_code == 200, login_resp.text
    body = login_resp.json()
    assert body["access_token"] is None
    assert body["refresh_token"] is None
    csrf = body["csrf_token"]
    assert csrf

    # csrf_token cookie should live as long as the 30-day refresh cookie on remember_me=True
    set_cookies = login_resp.headers.get_list("set-cookie")
    csrf_cookie_header = next(h for h in set_cookies if h.startswith("csrf_token="))
    assert "Max-Age=2592000" in csrf_cookie_header

    # Cookie-based refresh without csrf_token cookie AND without allowed Origin must fail CSRF (403)
    saved_csrf = asgi_client.cookies.get("csrf_token")
    asgi_client.cookies.delete("csrf_token")
    missing_csrf_cookie = asgi_client.post("/api/auth/refresh")
    assert missing_csrf_cookie.status_code == 403
    if saved_csrf:
        asgi_client.cookies.set("csrf_token", saved_csrf)

    # Cookie-based refresh requires CSRF/Origin and also omits raw JWTs from JSON
    refresh_ok = asgi_client.post("/api/auth/refresh", headers={"X-CSRF-Token": csrf})
    assert refresh_ok.status_code == 200, refresh_ok.text
    refresh_body = refresh_ok.json()
    assert refresh_body["access_token"] is None
    assert refresh_body["refresh_token"] is None

    # Sending a dummy body refresh_token while cookies are present must NOT fall back to the HttpOnly cookie
    dummy_bypass = asgi_client.post(
        "/api/auth/refresh",
        json={"refresh_token": "not-a-valid-refresh-token"},
    )
    assert dummy_bypass.status_code == 401


def test_case_insensitive_login_and_inactive_user_password_reset_blocked(
    asgi_client, db, make_user, monkeypatch
):
    """M2-07 & M2-08: case-insensitive login works; deactivated users cannot request or complete password resets."""
    from app.services.auth import auth_service

    user = make_user(email="mixed.case@example.com", password="StrongPassword123!", is_admin=False)

    # Case-insensitive email login succeeds
    asgi_client.cookies.clear()
    login_resp = asgi_client.post(
        "/api/auth/login",
        json={"email": "MIXED.CASE@EXAMPLE.COM", "password": "StrongPassword123!"},
    )
    assert login_resp.status_code == 200, login_resp.text

    # Issue a valid reset token while active, then deactivate the user
    reset_token = auth_service.generate_access_token(
        user,
        expiration_hours=1,
        token_type="password_reset",
    )
    user.active = False
    db.session.commit()

    sent_emails: list[str] = []
    monkeypatch.setattr(
        auth_service,
        "_deliver_reset_email",
        lambda _user_id, to_email, *_args, **_kwargs: sent_emails.append(to_email),
    )

    # Requesting reset for deactivated user sends no email
    forgot_resp = asgi_client.post(
        "/api/auth/forgot-password",
        json={"email": "MIXED.CASE@EXAMPLE.COM"},
    )
    assert forgot_resp.status_code == 200
    assert sent_emails == []

    # Completing reset with a previously issued token fails for deactivated user
    reset_resp = asgi_client.post(
        "/api/auth/reset-password",
        json={"reset_token": reset_token, "new_password": "NewStrongPassword999!"},
    )
    assert reset_resp.status_code == 401


def test_redis_blacklist_write_failure_bypasses_warm_cache(db, test_user, monkeypatch):
    """M2-05: if Redis fails on revocation write, lookups bypass warm cache and check Postgres."""
    from datetime import UTC, datetime, timedelta
    import models
    from app.services.auth import token_blacklist_cache as cache_mod

    class _FlakyRedis:
        def __init__(self) -> None:
            self.deleted: list[str] = []

        def set(self, *_args, **_kwargs):
            raise RuntimeError("redis write timeout")

        def delete(self, key: str):
            self.deleted.append(key)

        def mget(self, *_keys):
            # Simulate stale warm cache that would falsely report not-revoked if queried
            return ["1", None]

    flaky = _FlakyRedis()
    monkeypatch.setattr(cache_mod, "get_redis_client", lambda: flaky)
    monkeypatch.setattr(cache_mod, "_jti_cache_bypass_until", 0.0)
    monkeypatch.setattr(cache_mod, "_sid_cache_bypass_until", 0.0)

    jti = "revoked-jti-redis-down"
    sid = "revoked-sid-redis-down"
    exp = datetime.now(UTC).replace(tzinfo=None) + timedelta(hours=1)
    db.session.add(models.TokenBlacklist(jti=jti, user_id=test_user.id, expires_at=exp))
    db.session.add(
        models.RefreshToken(
            jti=sid,
            user_id=test_user.id,
            expires_at=exp,
            revoked=True,
        )
    )
    db.session.commit()

    cache_mod.mark_jti_revoked_in_cache(jti, exp)
    cache_mod.mark_session_revoked_in_cache(sid, exp)
    assert cache_mod._WARM_KEY in flaky.deleted
    assert cache_mod._SID_WARM_KEY in flaky.deleted

    # Must bypass flaky Redis warm cache and detect both revocations in Postgres
    assert cache_mod.is_jti_revoked(db.session, jti) is True
    assert cache_mod.is_session_revoked(db.session, sid) is True


def test_cookie_samesite_defaults_to_lax_and_honors_override(monkeypatch):
    from app.routers.auth import _cookie_samesite
    from app.services.google.oauth_service import _oauth_cookie_samesite

    monkeypatch.delenv("COOKIE_SAMESITE", raising=False)
    assert _cookie_samesite(secure=True) == "lax"
    assert _cookie_samesite(secure=False) == "lax"
    assert _oauth_cookie_samesite(secure=True) == "lax"

    # Cross-origin override requires secure=True
    monkeypatch.setenv("COOKIE_SAMESITE", "none")
    assert _cookie_samesite(secure=True) == "none"
    assert _cookie_samesite(secure=False) == "lax"
    assert _oauth_cookie_samesite(secure=True) == "none"
    assert _oauth_cookie_samesite(secure=False) == "lax"

    # Strict applies to auth cookies while OAuth state stays Lax for top-level redirects
    monkeypatch.setenv("COOKIE_SAMESITE", "strict")
    assert _cookie_samesite(secure=True) == "strict"
    assert _oauth_cookie_samesite(secure=True) == "lax"
