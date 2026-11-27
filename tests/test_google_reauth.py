"""Google integration failures must not invalidate the application's session."""

from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from google.auth.exceptions import RefreshError
from google.oauth2.credentials import Credentials

from app import AppRuntime
from app.config import load_config_object
from app.fastapi_deps import get_current_user, get_db
from app.routers.google_calendar import router as google_calendar_router
from app.routers.google_contacts import router as google_contacts_router
from app.services.google import oauth_service


@pytest.fixture
def google_user():
    return SimpleNamespace(
        id=42,
        email='broker@example.com',
        active=True,
        is_admin=True,
        can_view_all_clients=True,
        roles=[],
        google_calendar_access_token='old-access-token',
        google_calendar_refresh_token='refresh-token',
        google_calendar_token_expiry=datetime.utcnow() - timedelta(hours=1),
        google_calendar_email='broker@example.com',
        google_sub='google-identity',
        google_login_email='broker@example.com',
    )


@pytest.fixture
def google_app(monkeypatch, google_user, tmp_path):
    config = load_config_object({
        "TESTING": True,
        "GOOGLE_CLIENT_ID": "client-id",
        "GOOGLE_CLIENT_SECRET": "client-secret",
    })
    application = AppRuntime(config=config, instance_path=tmp_path)
    monkeypatch.setenv('GOOGLE_CLIENT_ID', 'client-id')
    monkeypatch.setenv('GOOGLE_CLIENT_SECRET', 'client-secret')
    monkeypatch.setattr(oauth_service, 'db', SimpleNamespace(session=Mock()))
    monkeypatch.setattr(oauth_service, 'get_google_auth_logger', Mock())
    return application


@pytest.fixture
def google_client(google_app, google_user):
    fastapi_app = FastAPI()
    fastapi_app.state.cors_origins = []
    fastapi_app.state.runtime = google_app
    fastapi_app.include_router(google_calendar_router)
    fastapi_app.include_router(google_contacts_router)
    fastapi_app.dependency_overrides[get_current_user] = lambda: google_user
    fastapi_app.dependency_overrides[get_db] = lambda: Mock()
    return TestClient(fastapi_app)


def test_expired_credentials_are_refreshed_before_use(google_app, google_user, monkeypatch):
    refresh_mock = Mock()

    def refresh(creds, request):
        refresh_mock()
        creds.token = 'new-access-token'
        creds.expiry = datetime.utcnow() + timedelta(hours=1)

    monkeypatch.setattr(Credentials, 'refresh', refresh)
    with google_app.app_context():
        creds = oauth_service.get_credentials(google_user)

    refresh_mock.assert_called_once()
    assert creds.token == 'new-access-token'
    assert google_user.google_calendar_access_token != creds.token
    assert oauth_service.decrypt_google_token(google_user.google_calendar_access_token) == creds.token
    assert google_user.google_calendar_token_expiry == creds.expiry
    oauth_service.db.session.commit.assert_called_once()


@pytest.mark.parametrize('expiry', [None, datetime.utcnow() - timedelta(hours=1)])
@pytest.mark.parametrize('integration', ['calendar', 'contacts'])
def test_revoked_credentials_return_reauth(google_client, google_user, monkeypatch, expiry, integration):
    google_user.google_calendar_token_expiry = expiry
    monkeypatch.setattr(
        Credentials, 'refresh',
        Mock(side_effect=RefreshError('invalid_grant: Token has been expired or revoked.',
                                     {'error': 'invalid_grant'})),
    )
    if integration == 'calendar':
        response = google_client.get('/api/google-calendar/events?start=2026-11-01&end=2026-12-01')
    else:
        response = google_client.post('/api/google-contacts/sync')
    assert response.status_code == 403
    assert response.json()['error'] == 'REAUTH_REQUIRED'
    assert response.json()['success'] is False
    assert google_user.google_calendar_refresh_token is None
    assert google_user.google_sub == 'google-identity'
    assert google_user.google_login_email == 'broker@example.com'


@pytest.mark.parametrize('method', ['get', 'post'])
def test_revocation_during_calendar_request_returns_reauth(google_client, google_user, monkeypatch, method):
    monkeypatch.setattr(oauth_service, 'get_credentials', Mock(return_value=Mock()))
    build = Mock()
    events = build.return_value.events.return_value
    error = RefreshError('invalid_grant: Token has been expired or revoked.',
                         {'error': 'invalid_grant'})
    events.list.return_value.execute.side_effect = error
    events.insert.return_value.execute.side_effect = error
    monkeypatch.setattr('googleapiclient.discovery.build', build)

    if method == 'get':
        response = google_client.get('/api/google-calendar/events?start=2026-11-01&end=2026-12-01')
    else:
        response = google_client.post('/api/google-calendar/events', json={'start': '2026-11-01'})

    assert response.status_code == 403
    assert response.json()['error'] == 'REAUTH_REQUIRED'
    assert google_user.google_calendar_refresh_token is None


def test_unexpired_credentials_do_not_refresh(google_app, google_user, monkeypatch):
    google_user.google_calendar_token_expiry = datetime.utcnow() + timedelta(hours=1)
    refresh = Mock()
    monkeypatch.setattr(Credentials, 'refresh', refresh)
    with google_app.app_context():
        creds = oauth_service.get_credentials(google_user)
    assert creds.token == 'old-access-token'
    refresh.assert_not_called()


def test_missing_scope_returns_reauth_without_clearing_tokens(google_client, google_user, monkeypatch):
    monkeypatch.setattr(
        Credentials, 'refresh',
        Mock(side_effect=RefreshError('invalid_scope', {'error': 'invalid_scope'})),
    )
    response = google_client.get('/api/google-calendar/events?start=2026-11-01&end=2026-12-01')
    assert response.status_code == 403
    assert response.json()['error'] == 'REAUTH_REQUIRED'
    assert google_user.google_calendar_refresh_token == 'refresh-token'


def test_calendar_success_still_returns_events(google_client, monkeypatch):
    monkeypatch.setattr(oauth_service, 'get_credentials', Mock(return_value=Mock()))
    build = Mock()
    build.return_value.events.return_value.list.return_value.execute.return_value = {'items': []}
    monkeypatch.setattr('googleapiclient.discovery.build', build)
    response = google_client.get('/api/google-calendar/events?start=2026-11-01&end=2026-12-01')
    assert response.status_code == 200
    assert response.json() == {'success': True, 'data': []}


def test_transient_refresh_failure_is_not_reauth(google_app, google_user, monkeypatch):
    error = RefreshError('temporarily_unavailable', {'error': 'temporarily_unavailable'})
    monkeypatch.setattr(Credentials, 'refresh', Mock(side_effect=error))
    with google_app.app_context(), pytest.raises(RefreshError):
        oauth_service.get_credentials(google_user)
    assert google_user.google_calendar_refresh_token == 'refresh-token'


def test_token_cleanup_failure_is_not_silenced(google_app, google_user):
    oauth_service.db.session.commit.side_effect = RuntimeError('database unavailable')
    with google_app.app_context(), pytest.raises(RuntimeError, match='database unavailable'):
        oauth_service.clear_tokens(google_user)
    oauth_service.db.session.rollback.assert_called_once()
