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

import base64
import hashlib
import hmac
import logging
import secrets
import threading
import time
from datetime import UTC, datetime
from typing import Any, Literal, NoReturn

import jwt
from cryptography.fernet import Fernet, InvalidToken
from google.auth.exceptions import RefreshError

import models
from app.config import get_config, is_development_env
from app.extensions import db
from app.services.google.logging_setup import get_google_auth_logger
from app.services.integrations.crypto import (
    IntegrationCryptoError,
    decrypt_secret,
    encrypt_secret,
    is_encryption_configured,
)
from app.services.redis_client import get_redis_client

logger = logging.getLogger(__name__)

_TOKEN_ENC_PREFIX = "enc:v1:"
OAUTH_STATE_COOKIE = "oauth_state_binding"
_OAUTH_NONCE_TTL_SECONDS = 660
_OAUTH_NONCE_REDIS_PREFIX = "insure:oauth_nonce:"
_consumed_nonces_lock = threading.Lock()
_consumed_nonces: dict[str, float] = {}


def _require_oauth_secret() -> str:
    """Return configured SECRET_KEY or fail closed when missing."""
    secret = str(get_config("SECRET_KEY", "") or "").strip()
    if not secret:
        raise RuntimeError("SECRET_KEY is not configured")
    return secret


def _fallback_google_fernet() -> Fernet:
    """Derive a deterministic Fernet key from SECRET_KEY when INTEGRATION_ENCRYPTION_KEY is unset."""
    secret = _require_oauth_secret()
    digest = hashlib.sha256(f"google-oauth-token:{secret}".encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_google_token(token: str | None) -> str | None:
    """Encrypt a Google OAuth token for at-rest database storage."""
    if not token:
        return None
    if token.startswith(_TOKEN_ENC_PREFIX):
        return token
    if is_encryption_configured():
        ciphertext = encrypt_secret(token)
        return f"{_TOKEN_ENC_PREFIX}{ciphertext}" if ciphertext else None
    ciphertext = _fallback_google_fernet().encrypt(token.encode("utf-8")).decode("ascii")
    return f"{_TOKEN_ENC_PREFIX}{ciphertext}"


def decrypt_google_token(stored: str | None) -> str | None:
    """Decrypt a stored Google OAuth token (transparently tolerating legacy plaintext rows)."""
    if not stored:
        return None
    if not stored.startswith(_TOKEN_ENC_PREFIX):
        return stored
    raw_ct = stored[len(_TOKEN_ENC_PREFIX):]
    if is_encryption_configured():
        try:
            return decrypt_secret(raw_ct)
        except IntegrationCryptoError:
            pass
    try:
        return _fallback_google_fernet().decrypt(raw_ct.encode("ascii")).decode("utf-8")
    except (InvalidToken, UnicodeEncodeError):
        logger.warning("Failed to decrypt stored Google OAuth token")
        return None


def make_pkce_verifier() -> str:
    """Generate an RFC 7636 PKCE code_verifier (43-128 URL-safe chars)."""
    return secrets.token_urlsafe(64)


def make_oauth_cookie_value(nonce: str, *, code_verifier: str | None = None) -> str:
    """Sign an HttpOnly cookie payload binding the browser session to an OAuth state nonce (+ optional PKCE verifier)."""
    payload: dict[str, Any] = {
        "nonce": nonce,
        "exp": datetime.now(UTC).timestamp() + 600,
    }
    if code_verifier:
        payload["cv"] = code_verifier
    return jwt.encode(payload, _require_oauth_secret(), algorithm="HS256")


def verify_oauth_cookie_value(
    cookie_value: str | None,
    expected_nonce: str | None,
) -> tuple[bool, str | None]:
    """Verify that the HttpOnly OAuth state cookie matches ``expected_nonce``."""
    if not cookie_value or not expected_nonce:
        return False, None
    try:
        payload = jwt.decode(
            cookie_value,
            _require_oauth_secret(),
            algorithms=["HS256"],
            options={"require": ["exp", "nonce"]},
        )
    except Exception:
        return False, None
    cookie_nonce = str(payload.get("nonce") or "")
    if not cookie_nonce or not hmac.compare_digest(cookie_nonce, str(expected_nonce)):
        return False, None
    cv = payload.get("cv")
    return True, (str(cv) if isinstance(cv, str) and cv else None)


def _oauth_cookie_samesite(secure: bool) -> Literal["none", "lax"]:
    # Google OAuth returns via a top-level GET redirect, so Lax works under
    # same-origin deployments (Strict would drop the cookie on callback).
    raw = str(get_config("COOKIE_SAMESITE", "lax") or "lax").strip().lower()
    if raw == "none" and secure:
        return "none"
    return "lax"


def set_oauth_state_cookie(
    response: Any,
    nonce: str,
    *,
    code_verifier: str | None = None,
) -> None:
    """Bind the initiating browser to this OAuth flow via an HttpOnly cookie."""
    secure = not is_development_env()
    samesite = _oauth_cookie_samesite(secure)
    response.set_cookie(
        key=OAUTH_STATE_COOKIE,
        value=make_oauth_cookie_value(nonce, code_verifier=code_verifier),
        httponly=True,
        secure=secure,
        samesite=samesite,
        max_age=600,
        path="/",
    )


def clear_oauth_state_cookie(response: Any) -> None:
    """Expire the short-lived OAuth state cookie after callback completion."""
    secure = not is_development_env()
    samesite = _oauth_cookie_samesite(secure)
    response.delete_cookie(
        key=OAUTH_STATE_COOKIE,
        httponly=True,
        secure=secure,
        samesite=samesite,
        path="/",
    )


def consume_oauth_nonce(nonce: str | None) -> bool:
    """Atomically mark an OAuth state nonce as consumed. Returns False if already used."""
    if not nonce:
        return False
    client = get_redis_client()
    if client is not None:
        try:
            key = f"{_OAUTH_NONCE_REDIS_PREFIX}{nonce}"
            created = client.set(key, "1", nx=True, ex=_OAUTH_NONCE_TTL_SECONDS)
            return bool(created)
        except Exception:
            pass

    now = time.monotonic()
    with _consumed_nonces_lock:
        expired = [k for k, exp in _consumed_nonces.items() if exp <= now]
        for k in expired:
            del _consumed_nonces[k]
        if nonce in _consumed_nonces:
            return False
        _consumed_nonces[nonce] = now + _OAUTH_NONCE_TTL_SECONDS
        return True


def reset_oauth_nonces() -> None:
    """Clear in-memory consumed OAuth nonces (intended for unit tests)."""
    with _consumed_nonces_lock:
        _consumed_nonces.clear()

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
    client_id = get_config('GOOGLE_CLIENT_ID', '')
    client_secret = get_config('GOOGLE_CLIENT_SECRET', '')
    redirect_uri = get_config('GOOGLE_REDIRECT_URI', '')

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


def build_auth_url(
    state: str,
    scopes: list[str] = CALENDAR_CONTACTS_SCOPES,
    *,
    code_verifier: str | None = None,
) -> str:
    """Build a Google OAuth2 authorization URL for the given scopes (with PKCE when verifier supplied)."""
    from google_auth_oauthlib.flow import Flow

    gauth_log = get_google_auth_logger()
    gauth_log.debug('build_auth_url: scopes=%s', scopes)
    try:
        flow_kwargs: dict[str, Any] = {"autogenerate_code_verifier": False}
        if code_verifier:
            flow_kwargs["code_verifier"] = code_verifier
        flow = Flow.from_client_config(_client_config(), scopes=scopes, **flow_kwargs)
        flow.redirect_uri = get_config('GOOGLE_REDIRECT_URI', '')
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


def exchange_code_for_credentials(
    code: str,
    state: str,
    scopes: list[str] = CALENDAR_CONTACTS_SCOPES,
    *,
    code_verifier: str | None = None,
):
    """Exchange an authorization code for Credentials. Raises on failure (caller logs/handles)."""
    from google_auth_oauthlib.flow import Flow

    gauth_log = get_google_auth_logger()
    gauth_log.debug(
        'exchange_code_for_credentials: scopes=%s code_len=%s redirect_uri=%s',
        scopes, len(code) if code else 0, get_config('GOOGLE_REDIRECT_URI'),
    )
    try:
        flow_kwargs: dict[str, Any] = {"state": state, "autogenerate_code_verifier": False}
        if code_verifier:
            flow_kwargs["code_verifier"] = code_verifier
        flow = Flow.from_client_config(_client_config(), scopes=scopes, **flow_kwargs)
        flow.redirect_uri = get_config('GOOGLE_REDIRECT_URI', '')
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
        'exp': datetime.now(UTC).timestamp() + 600,  # 10-minute window
    }
    return jwt.encode(payload, _require_oauth_secret(), algorithm='HS256')


def verify_state_token(token: str) -> dict | None:
    """Verify state JWT and return its payload ({'user_id', 'purpose', ...}),
    or None if invalid/expired."""
    gauth_log = get_google_auth_logger()
    try:
        payload = jwt.decode(
            token,
            _require_oauth_secret(),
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

    raw_refresh = decrypt_google_token(user.google_calendar_refresh_token)
    if not raw_refresh:
        raise GoogleReauthRequired(
            'Your stored Google connection could not be decrypted. '
            'Reconnect Google to resume Calendar and Contacts sync.'
        )
    raw_access = decrypt_google_token(user.google_calendar_access_token)

    creds = Credentials(
        token=raw_access,
        refresh_token=raw_refresh,
        token_uri='https://oauth2.googleapis.com/token',
        client_id=get_config('GOOGLE_CLIENT_ID', ''),
        client_secret=get_config('GOOGLE_CLIENT_SECRET', ''),
        scopes=CALENDAR_CONTACTS_SCOPES,
        expiry=user.google_calendar_token_expiry,
    )

    if creds.expiry is not None and creds.valid:
        return creds

    try:
        creds.refresh(Request())
        user.google_calendar_access_token = encrypt_google_token(creds.token)
        if not user.google_calendar_refresh_token.startswith(_TOKEN_ENC_PREFIX):
            user.google_calendar_refresh_token = encrypt_google_token(raw_refresh)
        user.google_calendar_token_expiry = creds.expiry
        db.session.commit()
        return creds
    except RefreshError as exc:
        handle_refresh_error(user, exc)
