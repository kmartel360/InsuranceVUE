"""Integration tests for FastAPI GET /auth/google/callback (login, login_link, connect)."""

from __future__ import annotations

from datetime import datetime, timedelta
from types import SimpleNamespace

import models
from app.services.google import oauth_service


def test_google_callback_rejects_error_missing_and_invalid_state(asgi_client, app, monkeypatch):
    monkeypatch.setitem(app.config, "FRONTEND_URL", "https://app.example.test")

    denied = asgi_client.get("/auth/google/callback?error=access_denied", follow_redirects=False)
    assert denied.status_code == 302
    assert denied.headers["location"] == "https://app.example.test/account-settings?google_error=access_denied"

    missing = asgi_client.get("/auth/google/callback", follow_redirects=False)
    assert missing.status_code == 302
    assert missing.headers["location"] == "https://app.example.test/account-settings?google_error=invalid_response"

    bad_state = asgi_client.get("/auth/google/callback?code=abc&state=invalid", follow_redirects=False)
    assert bad_state.status_code == 302
    assert bad_state.headers["location"] == "https://app.example.test/account-settings?google_error=state_invalid"


def _state_cookies(state: str) -> dict[str, str]:
    payload = oauth_service.verify_state_token(state) or {}
    return {
        oauth_service.OAUTH_STATE_COOKIE: oauth_service.make_oauth_cookie_value(
            str(payload.get("nonce") or "")
        )
    }


def test_google_callback_login_link_and_signin_sets_fastapi_cookies(
    asgi_client, app, db, test_user, monkeypatch,
):
    monkeypatch.setitem(app.config, "FRONTEND_URL", "https://app.example.test")
    monkeypatch.setattr(
        oauth_service,
        "exchange_code_for_credentials",
        lambda code, state, scopes=None: SimpleNamespace(
            token="google-access",
            refresh_token="google-refresh",
            expiry=datetime.utcnow() + timedelta(hours=1),
        ),
    )
    monkeypatch.setattr(
        oauth_service,
        "get_userinfo",
        lambda creds: {"id": "google-sub-999", "email": "agent.google@example.test"},
    )

    # 1. Link Google Sign-In identity (purpose='login_link')
    with app.app_context():
        link_state = oauth_service.make_state_token(test_user.id, purpose="login_link")
        link_cookies = _state_cookies(link_state)
    link_resp = asgi_client.get(
        f"/auth/google/callback?code=ok-code&state={link_state}",
        cookies=link_cookies,
        follow_redirects=False,
    )
    assert link_resp.status_code == 302
    assert (
        link_resp.headers["location"]
        == "https://app.example.test/account-settings?tab=integrations&google_signin_linked=1"
    )
    db.session.expire_all()
    refreshed = db.session.get(models.User, test_user.id)
    assert refreshed.google_sub == "google-sub-999"
    assert refreshed.google_login_email == "agent.google@example.test"

    # 2. Sign in with Google (purpose='login') -> sets access_token, csrf_token, refresh_token cookies
    with app.app_context():
        login_state = oauth_service.make_state_token(None, purpose="login")
        login_cookies = _state_cookies(login_state)
    login_resp = asgi_client.get(
        f"/auth/google/callback?code=ok-code-2&state={login_state}",
        cookies=login_cookies,
        follow_redirects=False,
    )
    assert login_resp.status_code == 302
    assert login_resp.headers["location"] == "https://app.example.test/dashboard?google_login=1"
    set_cookie_header = " ".join(login_resp.headers.get_list("set-cookie"))
    assert "access_token=" in set_cookie_header
    assert "csrf_token=" in set_cookie_header
    assert "refresh_token=" in set_cookie_header


def test_google_callback_login_rejects_unlinked_account(asgi_client, app, monkeypatch):
    monkeypatch.setitem(app.config, "FRONTEND_URL", "https://app.example.test")
    monkeypatch.setattr(
        oauth_service,
        "exchange_code_for_credentials",
        lambda code, state, scopes=None: SimpleNamespace(token="t", refresh_token="r", expiry=None),
    )
    monkeypatch.setattr(
        oauth_service,
        "get_userinfo",
        lambda creds: {"id": "unknown-sub-000", "email": "stranger@example.test"},
    )
    with app.app_context():
        login_state = oauth_service.make_state_token(None, purpose="login")
        login_cookies = _state_cookies(login_state)
    resp = asgi_client.get(
        f"/auth/google/callback?code=ok-code&state={login_state}",
        cookies=login_cookies,
        follow_redirects=False,
    )
    assert resp.status_code == 302
    assert resp.headers["location"] == "https://app.example.test/login?google_error=account_not_linked"


def test_google_callback_connect_saves_tokens_and_handles_duplicate_invalid_grant(
    asgi_client, app, db, test_user, monkeypatch,
):
    monkeypatch.setitem(app.config, "FRONTEND_URL", "https://app.example.test")
    monkeypatch.setattr(
        oauth_service,
        "exchange_code_for_credentials",
        lambda code, state, scopes=None: SimpleNamespace(
            token="cal-access",
            refresh_token="cal-refresh",
            expiry=datetime.utcnow() + timedelta(hours=1),
        ),
    )
    monkeypatch.setattr(
        oauth_service,
        "get_userinfo",
        lambda creds: {"email": "calendar@example.test"},
    )

    with app.app_context():
        connect_state = oauth_service.make_state_token(test_user.id, purpose="connect")
        connect_cookies = _state_cookies(connect_state)

    ok = asgi_client.get(
        f"/auth/google/callback?code=cal-code&state={connect_state}",
        cookies=connect_cookies,
        follow_redirects=False,
    )
    assert ok.status_code == 302
    assert ok.headers["location"] == "https://app.example.test/account-settings?google_connected=1"

    # Tokens are stored encrypted at rest (never plaintext) and decrypt cleanly
    db.session.expire_all()
    saved = db.session.get(models.User, test_user.id)
    assert saved.google_calendar_access_token != "cal-access"
    assert saved.google_calendar_refresh_token != "cal-refresh"
    with app.app_context():
        assert oauth_service.decrypt_google_token(saved.google_calendar_access_token) == "cal-access"
        assert oauth_service.decrypt_google_token(saved.google_calendar_refresh_token) == "cal-refresh"

    # Duplicate browser retry with matching cookie is treated as success because tokens exist
    class InvalidGrantError(Exception):
        pass

    def _raise_invalid_grant(*_args, **_kwargs):
        raise InvalidGrantError("already redeemed")

    monkeypatch.setattr(oauth_service, "exchange_code_for_credentials", _raise_invalid_grant)
    retry = asgi_client.get(
        f"/auth/google/callback?code=cal-code&state={connect_state}",
        cookies=connect_cookies,
        follow_redirects=False,
    )
    assert retry.status_code == 302
    assert retry.headers["location"] == "https://app.example.test/account-settings?google_connected=1"
