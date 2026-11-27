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


def test_register_is_disabled(asgi_client):
    resp = asgi_client.post("/api/auth/register", json={})
    assert resp.status_code == 403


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


def test_refresh_rotates_and_detects_reuse_in_production(asgi_client, test_user, monkeypatch):
    monkeypatch.setenv("FLASK_ENV", "production")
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


def test_auth_providers_discovery_includes_authlib_oidc_when_configured(asgi_client, monkeypatch):
    base = asgi_client.get("/api/auth/providers")
    assert base.status_code == 200
    ids = [p["id"] for p in base.json()["providers"]]
    assert "password" in ids

    monkeypatch.setenv("OIDC_ISSUER_URL", "https://sso.example.com/realms/insure")
    monkeypatch.setenv("OIDC_CLIENT_ID", "insure-web")
    monkeypatch.setenv("OIDC_CLIENT_SECRET", "super-secret")
    monkeypatch.setenv("OIDC_PROVIDER_NAME", "Keycloak SSO")
    with_oidc = asgi_client.get("/api/auth/providers")
    assert with_oidc.status_code == 200
    providers = {p["id"]: p for p in with_oidc.json()["providers"]}
    assert providers["oidc"]["name"] == "Keycloak SSO"
    assert providers["oidc"]["kind"] == "oidc"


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
    resp = asgi_client.get("/api/document-templates")
    assert resp.status_code == 401


def test_api_route_with_bearer_token_succeeds(asgi_client, auth_headers):
    resp = asgi_client.get("/api/document-templates", headers=auth_headers)
    assert resp.status_code == 200


def test_api_route_with_garbage_token_is_rejected(asgi_client):
    resp = asgi_client.get("/api/document-templates", headers={"Authorization": "Bearer not-a-real-token"})
    assert resp.status_code == 401
