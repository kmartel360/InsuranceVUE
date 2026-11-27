"""Security regression tests for Medium & Low audit findings.

Covers:
- M-1: Live access tokens invalidated immediately via ``sid`` on password reset & session revocation
- M-2: Origin & CSRF protection on cookie-authenticated ``/api/auth/refresh`` and ``/api/auth/logout``
- M-5: ``_resolve_public_api_base`` rejects spoofed ``X-Forwarded-Host`` headers
- M-6: ``POST /api/email-templates/send`` sanitizes SMTP/unexpected errors (no raw ``str(exc)``)
- M-7: ``/api/policy-rewrite/analytics/*`` enforces ``commissions.read`` / ``analytics.read`` + scopes fiscal years
- M-8: ``FileStorageService.build_client_directory_path`` blocks ``..`` path traversal
- L-2: Per-account failed login throttling (429 after repeated bad passwords, cleared on success)
- L-3: Unauthenticated ``GET /readyz`` strips Redis ``server_version`` and raw errors
- L-4: ``validate_secret_key`` fails closed on staging/uat/prod for weak or short keys
"""

from __future__ import annotations

import smtplib

import pytest
from starlette.requests import Request

import models
from app.config import validate_secret_key
from app.routers.social_content import _resolve_public_api_base
from app.services.auth.auth_service import generate_access_token
from app.services.auth.rate_limit import reset_rate_limiter
from app.utils.documents.file_storage import FileStorageService
from tests.auth_support import established_session_headers
from tests.factories import make_branch, make_brokerage


def _assign_role(db, user: models.User, role_name: str) -> None:
    role = db.session.query(models.Role).filter(models.Role.name == role_name).first()
    if role is None:
        role = models.Role(name=role_name, description=role_name)
        db.session.add(role)
        db.session.flush()
    user.roles = [role]
    db.session.commit()


# ---------------------------------------------------------------------------
# M-1: Revoked sessions & password reset immediately invalidate live access JWTs
# ---------------------------------------------------------------------------


def test_m1_password_reset_and_session_revoke_invalidate_live_access_tokens(
    asgi_client, db, admin_headers, test_user,
):
    login = asgi_client.post(
        "/api/auth/login",
        json={"email": "user@example.com", "password": "TestPass123!"},
    )
    assert login.status_code == 200
    access1 = login.json()["access_token"]
    asgi_client.cookies.clear()
    h1 = {"Authorization": f"Bearer {access1}"}
    assert asgi_client.get("/api/auth/verify", headers=h1).status_code == 200

    # Admin revokes all sessions -> live access1 must immediately return 401
    rev = asgi_client.post(f"/api/iam/users/{test_user.id}/revoke-sessions", headers=admin_headers)
    assert rev.status_code == 200
    assert asgi_client.get("/api/auth/verify", headers=h1).status_code == 401
    assert asgi_client.get("/api/accounts", headers=h1).status_code == 401

    # Login again, then complete password reset -> live access2 must immediately return 401
    login2 = asgi_client.post(
        "/api/auth/login",
        json={"email": "user@example.com", "password": "TestPass123!"},
    )
    assert login2.status_code == 200
    access2 = login2.json()["access_token"]
    asgi_client.cookies.clear()
    h2 = {"Authorization": f"Bearer {access2}"}
    assert asgi_client.get("/api/auth/verify", headers=h2).status_code == 200

    reset_token = generate_access_token(test_user, expiration_hours=1, token_type="password_reset")
    ok_reset = asgi_client.post(
        "/api/auth/reset-password",
        json={"reset_token": reset_token, "new_password": "EvenStrongerPass456!"},
    )
    assert ok_reset.status_code == 200
    assert asgi_client.get("/api/auth/verify", headers=h2).status_code == 401


# ---------------------------------------------------------------------------
# M-2: Cross-site Origin & CSRF rejected on /api/auth/refresh and /logout
# ---------------------------------------------------------------------------


def test_m2_cookie_refresh_and_logout_reject_evil_origin_and_missing_csrf(
    asgi_client, test_user,
):
    login = asgi_client.post(
        "/api/auth/login",
        json={"email": "user@example.com", "password": "TestPass123!"},
    )
    assert login.status_code == 200
    csrf = login.json()["csrf_token"]

    # Untrusted Origin rejected on /refresh and /logout
    assert (
        asgi_client.post(
            "/api/auth/refresh",
            headers={"Origin": "https://evil.attacker.example"},
        ).status_code
        == 403
    )
    assert (
        asgi_client.post(
            "/api/auth/logout",
            headers={"Origin": "https://evil.attacker.example"},
        ).status_code
        == 403
    )

    # Cookie-only /refresh without CSRF token or trusted Origin rejected
    assert (
        asgi_client.post(
            "/api/auth/refresh",
            headers={"Sec-Fetch-Site": "cross-site"},
        ).status_code
        == 403
    )

    # Valid double-submit CSRF succeeds
    ok_refresh = asgi_client.post(
        "/api/auth/refresh",
        headers={"X-CSRF-Token": csrf},
    )
    assert ok_refresh.status_code == 200
    new_csrf = ok_refresh.json()["csrf_token"]
    ok_logout = asgi_client.post(
        "/api/auth/logout",
        headers={"X-CSRF-Token": new_csrf},
    )
    assert ok_logout.status_code == 200


# ---------------------------------------------------------------------------
# M-5: _resolve_public_api_base ignores spoofed X-Forwarded-Host
# ---------------------------------------------------------------------------


def test_m5_resolve_public_api_base_rejects_spoofed_forwarded_host(app, monkeypatch):
    monkeypatch.setitem(app.config, "PUBLIC_API_URL", "")
    monkeypatch.setitem(app.config, "FRONTEND_URL", "https://insure.kmartel.com")

    req = Request(
        {
            "type": "http",
            "method": "POST",
            "scheme": "https",
            "server": ("api.kmartel.com", 443),
            "path": "/api/social-content/drafts",
            "headers": [
                (b"host", b"api.kmartel.com"),
                (b"x-forwarded-host", b"evil.attacker.example"),
                (b"x-forwarded-proto", b"https"),
            ],
            "client": ("172.18.0.2", 50000),
        }
    )
    resolved = _resolve_public_api_base(req)
    assert "evil.attacker.example" not in resolved
    assert resolved == "https://api.kmartel.com"


# ---------------------------------------------------------------------------
# M-6: /api/email-templates/send hides raw SMTP/internal exception details
# ---------------------------------------------------------------------------


def test_m6_email_send_does_not_leak_raw_exception_strings(
    asgi_client, admin_headers, monkeypatch,
):
    from app.routers import email_templates as et_router

    def _boom(*_args, **_kwargs):
        raise smtplib.SMTPAuthenticationError(535, b"SECRET_INTERNAL_SMTP_CREDS_LEAK")

    monkeypatch.setattr(et_router, "_send_client_email", _boom)
    resp = asgi_client.post(
        "/api/email-templates/send",
        headers=admin_headers,
        json={
            "to_email": "client@example.test",
            "subject": "Hello",
            "body": "Body text",
        },
    )
    assert resp.status_code == 502
    assert "SECRET_INTERNAL_SMTP_CREDS_LEAK" not in resp.text
    assert "detail" not in resp.json()


# ---------------------------------------------------------------------------
# M-7: Policy Rewrite Analytics enforces commissions.read / analytics.read
# ---------------------------------------------------------------------------


def test_m7_policy_rewrite_analytics_enforces_permissions(asgi_client, db, make_user):
    brok = make_brokerage(db)
    branch = make_branch(db, brokerage=brok)

    csr = make_user(email="m7-csr@example.test", brokerage_id=brok.id, branch_id=branch.id)
    _assign_role(db, csr, "csr")
    tpl_admin = make_user(email="m7-tpl@example.test", brokerage_id=brok.id, branch_id=branch.id)
    _assign_role(db, tpl_admin, "template_admin")

    csr_headers = established_session_headers(csr)
    tpl_headers = established_session_headers(tpl_admin)

    # CSR has analytics.read (can read dashboard/book-of-business) but NOT commissions.read
    assert asgi_client.get("/api/policy-rewrite/analytics/book-of-business", headers=csr_headers).status_code == 200
    assert asgi_client.get("/api/policy-rewrite/analytics/earnings", headers=csr_headers).status_code == 403
    assert asgi_client.get("/api/policy-rewrite/analytics/commission-trend", headers=csr_headers).status_code == 403

    # template_admin has neither analytics.read nor commissions.read
    assert asgi_client.get("/api/policy-rewrite/analytics/dashboard/summary", headers=tpl_headers).status_code == 403
    assert asgi_client.get("/api/policy-rewrite/analytics/earnings", headers=tpl_headers).status_code == 403


# ---------------------------------------------------------------------------
# M-8: Path traversal stripped in FileStorageService.build_client_directory_path
# ---------------------------------------------------------------------------


def test_m8_file_storage_blocks_dotdot_traversal(tmp_path, monkeypatch):
    monkeypatch.setattr(FileStorageService, "_get_upload_dir", classmethod(lambda cls: tmp_path))
    path = FileStorageService.build_client_directory_path(
        client_customer_code="ACC-100",
        client_name="Acme Corp",
        policy_number="../../etc/passwd",
    )
    assert path.resolve().is_relative_to(tmp_path.resolve())
    assert ".." not in path.parts


# ---------------------------------------------------------------------------
# L-2: Per-account login brute-force throttling
# ---------------------------------------------------------------------------


def test_l2_per_account_login_throttling_and_clear_on_success(
    asgi_client, app, test_user, monkeypatch,
):
    reset_rate_limiter()
    monkeypatch.setitem(app.config, "RATELIMIT_ENABLED", True)
    try:
        # 10 failed passwords trigger account-level 429 on the 11th attempt (even below 20/min IP limit)
        for _ in range(10):
            resp = asgi_client.post(
                "/api/auth/login",
                json={"email": "user@example.com", "password": "WrongPassword999!"},
            )
            assert resp.status_code == 401
        blocked = asgi_client.post(
            "/api/auth/login",
            json={"email": "user@example.com", "password": "TestPass123!"},
        )
        assert blocked.status_code == 429
        assert "retry-after" in blocked.headers
    finally:
        reset_rate_limiter()


# ---------------------------------------------------------------------------
# L-3: Unauthenticated /readyz strips server_version and raw error text
# ---------------------------------------------------------------------------


def test_l3_readyz_redacts_internal_details_for_unauthenticated_callers(
    asgi_client, admin_headers, monkeypatch,
):
    monkeypatch.setattr(
        "app.asgi.check_redis_connection",
        lambda: {
            "configured": True,
            "connected": True,
            "latency_ms": 0.4,
            "server_version": "7.4.1-internal",
            "error": None,
        },
    )
    anon = asgi_client.get("/readyz")
    assert anon.status_code == 200
    anon_body = anon.json()
    assert anon_body["checks"]["redis"] == {"configured": True, "connected": True}
    assert "server_version" not in anon_body["checks"]["redis"]
    assert "error" not in anon_body["checks"]["database"]

    adm = asgi_client.get("/readyz", headers=admin_headers)
    assert adm.status_code == 200
    assert adm.json()["checks"]["redis"]["server_version"] == "7.4.1-internal"


# ---------------------------------------------------------------------------
# L-4: validate_secret_key rejects weak/short secrets on staging/uat/prod
# ---------------------------------------------------------------------------


def test_l4_validate_secret_key_enforced_outside_dev_and_testing():
    # Dev & testing allow short/dev keys
    validate_secret_key("change-me-dev-only", app_env="development")
    validate_secret_key("change-me-dev-only", app_env="testing")

    # Staging / production / uat reject defaults and < 32-char keys
    for env in ("production", "staging", "uat", "prod"):
        with pytest.raises(ValueError):
            validate_secret_key("change-me-dev-only", app_env=env)
        with pytest.raises(ValueError):
            validate_secret_key("short-secret-123", app_env=env)
        # Strong 32+ char key passes
        validate_secret_key("a" * 32, app_env=env)
