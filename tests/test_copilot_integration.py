from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlparse

from cryptography.fernet import Fernet

import models
from app.services.copilot import github_oauth_service
from app.services.google import oauth_service as google_oauth_service


def _copilot_state_cookies(state: str) -> dict[str, str]:
    payload = github_oauth_service.verify_state_token(state) or {}
    return {
        google_oauth_service.OAUTH_STATE_COOKIE: google_oauth_service.make_oauth_cookie_value(
            str(payload.get("nonce") or "")
        )
    }


def configure_copilot(app, monkeypatch):
    monkeypatch.setitem(app.config, "GITHUB_COPILOT_CLIENT_ID", "github-client-id")
    monkeypatch.setitem(app.config, "GITHUB_COPILOT_CLIENT_SECRET", "github-client-secret")
    monkeypatch.setitem(
        app.config,
        "GITHUB_COPILOT_REDIRECT_URI",
        "https://api.example.test/api/copilot/github/callback",
    )
    monkeypatch.setitem(
        app.config,
        "COPILOT_TOKEN_ENCRYPTION_KEY",
        Fernet.generate_key().decode("ascii"),
    )


def connect_test_account(app, asgi_client, test_user, monkeypatch):
    configure_copilot(app, monkeypatch)
    monkeypatch.setattr(
        github_oauth_service,
        "exchange_code",
        lambda code: {"access_token": "github-access-secret"},
    )
    monkeypatch.setattr(
        github_oauth_service,
        "get_github_user",
        lambda access_token: {"id": 45678, "login": "campaign-test"},
    )
    with app.app_context():
        state = github_oauth_service.make_state_token(test_user.id)
        cookies = _copilot_state_cookies(state)
    response = asgi_client.get(
        "/api/copilot/github/callback",
        params={"code": "single-use-code", "state": state},
        cookies=cookies,
        follow_redirects=False,
    )
    assert response.status_code == 302
    assert "copilot_connected=1" in response.headers["location"]
    from app.extensions import db as _db

    _db.session.remove()


def test_copilot_github_endpoints_require_authentication(asgi_client):
    assert asgi_client.get("/api/copilot/github/status").status_code == 401
    assert asgi_client.get("/api/copilot/github/connect-url").status_code == 401
    assert asgi_client.delete("/api/copilot/github/disconnect").status_code == 401


def test_connect_url_contains_user_bound_state_and_configured_callback(
    app, asgi_client, auth_headers, test_user, monkeypatch,
):
    configure_copilot(app, monkeypatch)
    response = asgi_client.get("/api/copilot/github/connect-url", headers=auth_headers)
    assert response.status_code == 200

    authorization_url = response.json()["auth_url"]
    query = parse_qs(urlparse(authorization_url).query)
    assert urlparse(authorization_url).netloc == "github.com"
    assert query["client_id"] == ["github-client-id"]
    assert query["redirect_uri"] == ["https://api.example.test/api/copilot/github/callback"]
    state = github_oauth_service.verify_state_token(query["state"][0])
    assert state["user_id"] == test_user.id
    assert state["purpose"] == "github_copilot_link"


def test_callback_encrypts_tokens_and_status_never_returns_credentials(
    app, asgi_client, auth_headers, test_user, db, monkeypatch,
):
    configure_copilot(app, monkeypatch)
    monkeypatch.setattr(
        github_oauth_service,
        "exchange_code",
        lambda code: {
            "access_token": "github-access-secret",
            "refresh_token": "github-refresh-secret",
            "expires_in": 3600,
            "refresh_token_expires_in": 7200,
        },
    )
    monkeypatch.setattr(
        github_oauth_service,
        "get_github_user",
        lambda access_token: {"id": 12345, "login": "kevin-martel"},
    )
    with app.app_context():
        state = github_oauth_service.make_state_token(test_user.id)
        cookies = _copilot_state_cookies(state)

    callback = asgi_client.get(
        "/api/copilot/github/callback",
        params={"code": "single-use-code", "state": state},
        cookies=cookies,
        follow_redirects=False,
    )
    assert callback.status_code == 302
    assert "copilot_connected=1" in callback.headers["location"]

    with app.app_context():
        db.session.expire_all()
        user = db.session.get(models.User, test_user.id)
        assert user.github_copilot_access_token != "github-access-secret"
        assert user.github_copilot_refresh_token != "github-refresh-secret"
        assert github_oauth_service.decrypt_token(user.github_copilot_access_token) == "github-access-secret"
        assert github_oauth_service.decrypt_token(user.github_copilot_refresh_token) == "github-refresh-secret"
        assert user.github_copilot_username == "kevin-martel"
        assert user.github_copilot_access_token_expires_at is not None

    status = asgi_client.get("/api/copilot/github/status", headers=auth_headers)
    assert status.status_code == 200
    status_data = status.json()
    assert status_data["configured"] is True
    assert status_data["connected"] is True
    assert status_data["username"] == "kevin-martel"
    assert status_data["connected_at"]
    assert "github-access-secret" not in status.text
    assert "github-refresh-secret" not in status.text


def test_callback_rejects_invalid_state(app, asgi_client, monkeypatch):
    monkeypatch.setitem(app.config, "FRONTEND_URL", "https://app.example.test")
    response = asgi_client.get(
        "/api/copilot/github/callback",
        params={"code": "single-use-code", "state": "invalid"},
        follow_redirects=False,
    )
    assert response.status_code == 302
    assert response.headers["location"].endswith(
        "/account-settings?tab=integrations&copilot_error=state_invalid"
    )


def test_callback_rejects_github_account_linked_to_another_user(
    app, asgi_client, test_user, make_user, db, monkeypatch,
):
    configure_copilot(app, monkeypatch)
    other_user = make_user(email="copilot-linked@example.test", github_copilot_user_id=12345)
    monkeypatch.setattr(
        github_oauth_service,
        "exchange_code",
        lambda code: {"access_token": "github-access-secret"},
    )
    monkeypatch.setattr(
        github_oauth_service,
        "get_github_user",
        lambda access_token: {"id": 12345, "login": "linked-account"},
    )
    with app.app_context():
        state = github_oauth_service.make_state_token(test_user.id)
        cookies = _copilot_state_cookies(state)

    response = asgi_client.get(
        "/api/copilot/github/callback",
        params={"code": "single-use-code", "state": state},
        cookies=cookies,
        follow_redirects=False,
    )
    assert response.status_code == 302
    assert "copilot_error=account_already_linked" in response.headers["location"]
    with app.app_context():
        assert db.session.get(models.User, other_user.id).github_copilot_user_id == 12345
        assert db.session.get(models.User, test_user.id).github_copilot_user_id is None


def test_disconnect_clears_all_linked_credentials(
    app, asgi_client, auth_headers, test_user, db, monkeypatch,
):
    configure_copilot(app, monkeypatch)
    with app.app_context():
        db.session.expire_all()
        user = db.session.get(models.User, test_user.id)
        user.github_copilot_access_token = github_oauth_service.encrypt_token("access")
        user.github_copilot_refresh_token = github_oauth_service.encrypt_token("refresh")
        user.github_copilot_username = "kevin-martel"
        user.github_copilot_user_id = 12345
        db.session.commit()

    response = asgi_client.delete("/api/copilot/github/disconnect", headers=auth_headers)
    assert response.status_code == 200
    assert response.json() == {"message": "GitHub Copilot account disconnected."}
    db.session.expire_all()
    user = db.session.get(models.User, test_user.id)
    assert user.github_copilot_access_token is None
    assert user.github_copilot_refresh_token is None
    status = asgi_client.get("/api/copilot/github/status", headers=auth_headers)
    assert status.json()["connected"] is False, status.json()
    assert status.json()["username"] is None


def test_github_token_provider_refreshes_and_reencrypts_expiring_access_token(
    app, test_user, db, monkeypatch,
):
    configure_copilot(app, monkeypatch)
    with app.app_context():
        db.session.expire_all()
        user = db.session.get(models.User, test_user.id)
        user.github_copilot_access_token = github_oauth_service.encrypt_token("old-access")
        user.github_copilot_refresh_token = github_oauth_service.encrypt_token("old-refresh")
        user.github_copilot_access_token_expires_at = (
            datetime.now(UTC).replace(tzinfo=None) + timedelta(minutes=2)
        )
        db.session.commit()

        monkeypatch.setattr(
            github_oauth_service,
            "refresh_access_token",
            lambda refresh_token: {
                "access_token": "new-access",
                "refresh_token": "new-refresh",
                "expires_in": 3600,
                "refresh_token_expires_in": 7200,
            },
        )
        provided = github_oauth_service.provide_github_token(test_user.id, None)

        assert provided["kind"] == "token"
        assert provided["accessToken"] == "new-access"
        assert provided["expiresIn"] > 3000
        db.session.expire_all()
        refreshed_user = db.session.get(models.User, test_user.id)
        assert github_oauth_service.decrypt_token(refreshed_user.github_copilot_access_token) == "new-access"
        assert github_oauth_service.decrypt_token(refreshed_user.github_copilot_refresh_token) == "new-refresh"