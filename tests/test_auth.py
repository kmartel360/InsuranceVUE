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
