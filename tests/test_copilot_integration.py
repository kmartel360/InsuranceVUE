from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from urllib.parse import parse_qs, urlparse

from cryptography.fernet import Fernet
import pytest

from app.services.copilot import campaign_copy_service
from app.services.copilot import github_oauth_service
import models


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
    response = asgi_client.get(
        "/api/copilot/github/callback",
        params={"code": "single-use-code", "state": state},
        follow_redirects=False,
    )
    assert response.status_code == 302
    assert "copilot_connected=1" in response.headers["location"]
    from flask import has_app_context
    from app.extensions import db as _db

    if has_app_context():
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

    callback = asgi_client.get(
        "/api/copilot/github/callback",
        params={"code": "single-use-code", "state": state},
        follow_redirects=False,
    )
    assert callback.status_code == 302
    assert "copilot_connected=1" in callback.headers["location"]

    with app.app_context():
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

    response = asgi_client.get(
        "/api/copilot/github/callback",
        params={"code": "single-use-code", "state": state},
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


def test_campaign_copy_requires_a_connected_account_and_valid_brief(
    app, asgi_client, auth_headers, test_user, db, monkeypatch,
):
    configure_copilot(app, monkeypatch)
    response = asgi_client.post(
        "/api/copilot/github/campaign-copy",
        headers=auth_headers,
        json={
            "brief": "Valid brief for testing disconnected state",
            "audience": "home",
            "platforms": ["facebook"],
        },
    )
    assert response.status_code == 409

    connect_test_account(app, asgi_client, test_user, monkeypatch)
    status = asgi_client.get("/api/copilot/github/status", headers=auth_headers)
    assert status.json()["connected"] is True, status.json()
    response = asgi_client.post(
        "/api/copilot/github/campaign-copy",
        headers=auth_headers,
        json={
            "brief": "too short",
            "audience": "home",
            "platforms": ["facebook", "facebook"],
        },
    )
    assert response.status_code == 422


def test_campaign_copy_returns_editable_copy_without_saving_a_post(
    app, asgi_client, auth_headers, test_user, db, monkeypatch,
):
    connect_test_account(app, asgi_client, test_user, monkeypatch)
    monkeypatch.setattr(
        campaign_copy_service,
        "generate_campaign_copy",
        lambda user_id, brief: {
            "title": "Review your seasonal risks",
            "caption": "Speak with your broker about changes in your household.",
        },
    )
    response = asgi_client.post(
        "/api/copilot/github/campaign-copy",
        headers=auth_headers,
        json={
            "brief": "Encourage homeowners to review seasonal risks",
            "audience": "home",
            "platforms": ["facebook"],
            "tone": "professional",
        },
    )
    assert response.status_code == 200
    assert response.json()["data"] == {
        "title": "Review your seasonal risks",
        "caption": "Speak with your broker about changes in your household.",
    }
    assert db.session.query(models.SocialPostDraft).filter_by(user_id=test_user.id).count() == 0


def test_campaign_copy_deadline_returns_controlled_error(app, monkeypatch):
    async def timeout_immediately(coroutine, *, timeout):
        coroutine.close()
        assert timeout == 40
        raise TimeoutError

    monkeypatch.setattr(campaign_copy_service.asyncio, "wait_for", timeout_immediately)
    with app.app_context(), pytest.raises(github_oauth_service.CopilotIntegrationError, match="timed out"):
        campaign_copy_service.generate_campaign_copy(17, {
            "brief": "Review winter risks",
            "audience": "home",
            "platforms": ["facebook"],
            "tone": "professional",
        })


def test_campaign_copy_uses_isolated_tool_free_copilot_session(app, monkeypatch):
    response = SimpleNamespace(
        data=SimpleNamespace(content='{"title":"Review your home risks","caption":"Talk with your broker."}')
    )
    captured = {}

    class FakeSession:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def send_and_wait(self, prompt, **kwargs):
            captured["prompt"] = prompt
            captured["response_schema"] = kwargs["response_schema"]
            return response

    class FakeClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def create_session(self, **kwargs):
            captured["session"] = kwargs
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=1) as executor:
                captured["token"] = executor.submit(kwargs["github_token_provider"], {}).result()
            return FakeSession()

    fake_client = FakeClient()
    monkeypatch.setattr(campaign_copy_service, "CopilotClient", lambda **kwargs: captured.update(client=kwargs) or fake_client)
    def provide_token(user_id, args):
        from flask import current_app
        assert current_app._get_current_object() is app
        assert user_id == 17
        return {"kind": "token", "accessToken": "test-only-token", "expiresIn": 3600}

    monkeypatch.setattr(campaign_copy_service, "provide_github_token", provide_token)

    with app.app_context():
        generated = campaign_copy_service.generate_campaign_copy(17, {
            "brief": "Invite homeowners to review winter risks",
            "audience": "home",
            "platforms": ["facebook"],
            "tone": "professional",
        })

    assert generated == {"title": "Review your home risks", "caption": "Talk with your broker."}
    assert captured["token"]["accessToken"] == "test-only-token"
    assert captured["client"]["mode"] == "empty"
    assert captured["client"]["use_logged_in_user"] is False
    assert captured["session"]["available_tools"] == []
    assert captured["session"]["session_id"].startswith("campaign-17-")
    assert callable(captured["session"]["github_token_provider"])
    assert captured["session"]["enable_session_store"] is False
    assert captured["response_schema"]["additionalProperties"] is False
    assert "winter risks" in captured["prompt"]


def test_github_token_provider_refreshes_and_reencrypts_expiring_access_token(
    app, test_user, db, monkeypatch,
):
    configure_copilot(app, monkeypatch)
    with app.app_context():
        user = db.session.get(models.User, test_user.id)
        user.github_copilot_access_token = github_oauth_service.encrypt_token("old-access")
        user.github_copilot_refresh_token = github_oauth_service.encrypt_token("old-refresh")
        user.github_copilot_access_token_expires_at = (
            datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(minutes=2)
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