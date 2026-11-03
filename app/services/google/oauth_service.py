"""
Shared Google OAuth2 connection logic.

Single source of truth for building authorization URLs, the OAuth `state`
round trip, exchanging codes for tokens, and refreshing/validating stored
per-user credentials. Used by the Calendar integration
(`app/api/google_calendar.py`), the Contacts integration
(`app/api/google_contacts.py`), and the shared OAuth callback
(`app/api/google_auth.py`) — previously duplicated across these.

"Sign in with Google" requests its own, narrower scope list (openid/email/
profile only) via `build_auth_url(state, scopes=LOGIN_SCOPES)` rather than
reusing CALENDAR_CONTACTS_SCOPES — logging in doesn't need calendar/contacts
access. It shares the same OAuth *callback route* as Calendar/Contacts
(single redirect_uri registered with Google) — the signed `state` JWT's
`purpose` claim tells the callback which flow it's handling:
  - 'connect'    — Calendar/Contacts connect (existing, default)
  - 'login_link' — user is already logged in, linking google_sub for sign-in
  - 'login'      — unauthenticated sign-in attempt via Google
"""

from __future__ import annotations

import logging
import secrets
from datetime import datetime, timezone
from typing import NoReturn

import jwt
from flask import current_app
from google.auth.exceptions import RefreshError

from app.extensions import db
from app.services.google.logging_setup import get_google_auth_logger
import models

logger = logging.getLogger(__name__)

# Scopes requested when a user connects Google Calendar + Contacts sync.
CALENDAR_CONTACTS_SCOPES = [
    'openid',
    'https://www.googleapis.com/auth/userinfo.email',
    'https://www.googleapis.com/auth/calendar.readonly',
    'https://www.googleapis.com/auth/calendar.events',
    'https://www.googleapis.com/auth/contacts',
]

# Scopes requested for "Sign in with Google" — identity only, no data access.
LOGIN_SCOPES = [
    'openid',
    'https://www.googleapis.com/auth/userinfo.email',
    'https://www.googleapis.com/auth/userinfo.profile',
]


class GoogleReauthRequired(Exception):
    """Raised when stored credentials are invalid/revoked/missing a required
    scope — caller should surface a 'disconnect and reconnect' message."""


def _client_config() -> dict:
    client_id = current_app.config['GOOGLE_CLIENT_ID']
    client_secret = current_app.config['GOOGLE_CLIENT_SECRET']
    redirect_uri = current_app.config['GOOGLE_REDIRECT_URI']

    gauth_log = get_google_auth_logger()
    if not client_id or not client_secret:
        gauth_log.error(
            'Google OAuth misconfigured: client_id_set=%s client_secret_set=%s redirect_uri=%s',
            bool(client_id), bool(client_secret), redirect_uri,
        )
    else:
        gauth_log.debug('Building Google client config: redirect_uri=%s', redirect_uri)

    return {
        'web': {
            'client_id': client_id,
            'client_secret': client_secret,
            'auth_uri': 'https://accounts.google.com/o/oauth2/auth',
            'token_uri': 'https://oauth2.googleapis.com/token',
            'redirect_uris': [redirect_uri],
        }
    }


def build_auth_url(state: str, scopes: list[str] = CALENDAR_CONTACTS_SCOPES) -> str:
    """Build a Google OAuth2 authorization URL for the given scopes."""
    from google_auth_oauthlib.flow import Flow

    gauth_log = get_google_auth_logger()
    gauth_log.debug('build_auth_url: scopes=%s', scopes)
    try:
        # PKCE disabled: the auth-url build and token exchange happen in separate
        # HTTP requests (no shared session), so an auto-generated code_verifier here
        # would never match the one used at exchange time. The client_secret already
        # secures the exchange since this is a confidential (not public) client.
        flow = Flow.from_client_config(_client_config(), scopes=scopes, autogenerate_code_verifier=False)
        flow.redirect_uri = current_app.config['GOOGLE_REDIRECT_URI']
        auth_url, _ = flow.authorization_url(
            access_type='offline',
            include_granted_scopes='true',
            prompt='consent',
            state=state,
        )
        gauth_log.debug('build_auth_url: generated authorization URL successfully')
        return auth_url
    except Exception:
        gauth_log.exception('build_auth_url failed (scopes=%s)', scopes)
        raise


def exchange_code_for_credentials(code: str, state: str, scopes: list[str] = CALENDAR_CONTACTS_SCOPES):
    """Exchange an authorization code for Credentials. Raises on failure (caller logs/handles)."""
    from google_auth_oauthlib.flow import Flow

    gauth_log = get_google_auth_logger()
    gauth_log.debug(
        'exchange_code_for_credentials: scopes=%s code_len=%s redirect_uri=%s',
        scopes, len(code) if code else 0, current_app.config.get('GOOGLE_REDIRECT_URI'),
    )
    try:
        flow = Flow.from_client_config(_client_config(), scopes=scopes, state=state, autogenerate_code_verifier=False)
        flow.redirect_uri = current_app.config['GOOGLE_REDIRECT_URI']
        flow.fetch_token(code=code)
        creds = flow.credentials
        gauth_log.info(
            'exchange_code_for_credentials: token exchange succeeded '
            '(has_access_token=%s has_refresh_token=%s granted_scopes=%s expiry=%s)',
            bool(creds.token), bool(creds.refresh_token), creds.scopes, creds.expiry,
        )
        return creds
    except Exception as exc:
        gauth_log.exception(
            'exchange_code_for_credentials FAILED: scopes=%s exc_type=%s', scopes, type(exc).__name__,
        )
        raise


def make_state_token(user_id: int | None = None, purpose: str = 'connect') -> str:
    """Create a short-lived JWT carrying intent through the OAuth state param.

    user_id is None for the unauthenticated 'login' purpose (no session yet).
    """
    payload = {
        'user_id': user_id,
        'purpose': purpose,
        'nonce': secrets.token_hex(16),
        'exp': datetime.now(timezone.utc).timestamp() + 600,  # 10-minute window
    }
    return jwt.encode(payload, current_app.config['SECRET_KEY'], algorithm='HS256')


def verify_state_token(token: str) -> dict | None:
    """Verify state JWT and return its payload ({'user_id', 'purpose', ...}),
    or None if invalid/expired."""
    gauth_log = get_google_auth_logger()
    try:
        payload = jwt.decode(
            token,
            current_app.config['SECRET_KEY'],
            algorithms=['HS256'],
            options={'require': ['exp', 'nonce']},
        )
        payload.setdefault('user_id', None)
        payload.setdefault('purpose', 'connect')
        gauth_log.debug(
            'verify_state_token: valid (purpose=%s user_id=%s)',
            payload.get('purpose'), payload.get('user_id'),
        )
        return payload
    except Exception as e:
        logger.warning(f'OAuth state token validation failed: {e}')
        gauth_log.exception('verify_state_token FAILED: %s', e)
        return None


def get_userinfo(creds) -> dict:
    """Fetch {'sub', 'email', 'name', 'picture'} for the Google account behind creds."""
    from googleapiclient.discovery import build

    gauth_log = get_google_auth_logger()
    try:
        oauth2_service = build('oauth2', 'v2', credentials=creds)
        info = oauth2_service.userinfo().get().execute()
        gauth_log.debug('get_userinfo: fetched (sub=%s email=%s)', info.get('id'), info.get('email'))
        return info
    except Exception:
        gauth_log.exception('get_userinfo FAILED')
        raise


def clear_tokens(user: models.User) -> None:
    """Null out all stored Google Calendar/Contacts token + email fields for a user."""
    user.google_calendar_access_token  = None
    user.google_calendar_refresh_token = None
    user.google_calendar_token_expiry  = None
    user.google_calendar_email         = None
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        logger.exception('Failed to clear Google credentials for user %s', user.id)
        raise


def handle_refresh_error(user: models.User, exc: RefreshError) -> NoReturn:
    """Translate permanent Google authorization failures, preserving transient errors."""
    logger.warning('Google token refresh failed for user %s: %s', user.id, exc)
    err_str = str(exc)
    if 'invalid_grant' in err_str or 'Token has been expired or revoked' in err_str:
        clear_tokens(user)
        raise GoogleReauthRequired(
            'Your Google connection has expired or been revoked. '
            'Reconnect Google to resume Calendar and Contacts sync.'
        ) from exc
    if 'invalid_scope' in err_str:
        raise GoogleReauthRequired(
            'Your Google connection needs additional permissions. '
            'Reconnect Google to grant Calendar and Contacts access.'
        ) from exc
    raise exc


def get_credentials(user: models.User):
    """
    Return a refreshed google.oauth2.credentials.Credentials object for user,
    or None if the user has never connected. Persists refreshed tokens back to DB.

    Raises GoogleReauthRequired if the stored refresh token is invalid, revoked,
    or missing a now-required scope.
    """
    if not user.google_calendar_refresh_token:
        return None

    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    creds = Credentials(
        token=user.google_calendar_access_token,
        refresh_token=user.google_calendar_refresh_token,
        token_uri='https://oauth2.googleapis.com/token',
        client_id=current_app.config['GOOGLE_CLIENT_ID'],
        client_secret=current_app.config['GOOGLE_CLIENT_SECRET'],
        scopes=CALENDAR_CONTACTS_SCOPES,
        expiry=user.google_calendar_token_expiry,
    )

    if creds.expiry is not None and creds.valid:
        return creds

    try:
        creds.refresh(Request())
        user.google_calendar_access_token = creds.token
        user.google_calendar_token_expiry = creds.expiry
        db.session.commit()
        return creds
    except RefreshError as exc:
        handle_refresh_error(user, exc)
