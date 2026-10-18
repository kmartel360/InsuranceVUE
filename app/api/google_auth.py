"""
Shared Google OAuth callback — handles the single redirect_uri registered with
Google for all three purposes (connect, login_link, login), dispatched by the
`purpose` claim in the `state` JWT. OAuth plumbing (auth URLs, token exchange,
credential refresh) lives in app/services/google/oauth_service.py; the
Calendar and Contacts APIs that use the resulting stored credentials live in
app/api/google_calendar.py and app/api/google_contacts.py respectively.

Routes:
  GET /auth/google/callback  → handles Google redirect for all three OAuth purposes:
                                 connect    — Calendar/Contacts connect (stores tokens)
                                 login_link — link google_sub for Sign in with Google (app/auth.py)
                                 login      — unauthenticated sign-in attempt (app/auth.py)
"""

from __future__ import annotations

import logging
import os

from flask import Blueprint, redirect, request

from app.extensions import db
from app.services.google import oauth_service
from app.services.google.logging_setup import get_google_auth_logger
import models

logger = logging.getLogger(__name__)

# Frontend base URL that OAuth redirects send the browser back to.
# Reads the same FRONTEND_URL env var used for password-reset emails (app/auth.py)
# instead of a hardcoded value — must match the actual deployed frontend domain
# (e.g. https://insure.kmartel.com on remote dev, api.kmartel.com is the backend there).
_FRONTEND_BASE = os.environ.get('FRONTEND_URL', 'https://insure.kmartel.com').rstrip('/')

# Registered at app level with prefix /auth — this is the single redirect_uri
# configured in Google Cloud Console and GOOGLE_REDIRECT_URI.
google_auth_bp = Blueprint('google_auth', __name__, url_prefix='/auth')


@google_auth_bp.route('/google/callback')
def oauth_callback():
    """Handle redirect from Google — dispatches to the right handler by `state.purpose`."""
    # Flask sits behind an HTTPS-terminating nginx proxy; the internal request
    # scheme appears as HTTP.  requests-oauthlib raises InsecureTransportError
    # unless this flag is set.  The actual transport is HTTPS at the edge.
    os.environ.setdefault('OAUTHLIB_INSECURE_TRANSPORT', '1')
    # include_granted_scopes='true' makes Google return every scope the user has
    # ever granted (not just the ones requested this flow), which almost always
    # differs from our requested scope list — oauthlib raises a bare `Warning`
    # exception on that mismatch unless told to relax the check.
    os.environ.setdefault('OAUTHLIB_RELAX_TOKEN_SCOPE', '1')

    gauth_log = get_google_auth_logger()
    gauth_log.info(
        'oauth_callback: incoming request args=%s remote_addr=%s',
        {k: ('<redacted>' if k in ('code', 'state') else v) for k, v in request.args.items()},
        request.remote_addr,
    )

    error = request.args.get('error')
    if error:
        logger.warning('Google OAuth denied: %s', error)
        gauth_log.warning('oauth_callback: Google returned error=%s full_args=%s', error, dict(request.args))
        return redirect(f'{_FRONTEND_BASE}/account-settings?google_error=access_denied')

    code  = request.args.get('code', '')
    state = request.args.get('state', '')

    if not code or not state:
        logger.warning('Google OAuth callback missing code or state params')
        gauth_log.error('oauth_callback: missing code or state (code_present=%s state_present=%s)', bool(code), bool(state))
        return redirect(f'{_FRONTEND_BASE}/account-settings?google_error=invalid_response')

    state_payload = oauth_service.verify_state_token(state)
    if not state_payload:
        logger.warning('Google OAuth: invalid or expired state token')
        gauth_log.error('oauth_callback: invalid or expired state token (state_len=%s)', len(state))
        return redirect(f'{_FRONTEND_BASE}/account-settings?google_error=state_invalid')

    purpose = state_payload.get('purpose', 'connect')
    user_id = state_payload.get('user_id')
    gauth_log.info('oauth_callback: dispatching purpose=%s user_id=%s', purpose, user_id)

    if purpose == 'login_link':
        return _handle_login_link_callback(code, state, user_id)
    if purpose == 'login':
        return _handle_login_callback(code, state)
    return _handle_connect_callback(code, state, user_id)


def _handle_connect_callback(code: str, state: str, user_id: int | None):
    """purpose='connect' — Calendar/Contacts integration (original behavior)."""
    gauth_log = get_google_auth_logger()
    user = models.User.query.get(user_id) if user_id else None
    if not user or not user.active:
        gauth_log.error('_handle_connect_callback: user_not_found (user_id=%s active=%s)', user_id, getattr(user, 'active', None))
        return redirect(f'{_FRONTEND_BASE}/account-settings?google_error=user_not_found')

    # Exchange authorization code for tokens
    try:
        creds = oauth_service.exchange_code_for_credentials(code, state)

        user.google_calendar_access_token  = creds.token
        user.google_calendar_refresh_token = creds.refresh_token
        user.google_calendar_token_expiry  = creds.expiry

        # Fetch the connected Google account email (best-effort; non-fatal)
        try:
            user_info = oauth_service.get_userinfo(creds)
            user.google_calendar_email = user_info.get('email')
        except Exception as email_exc:
            logger.warning('Could not fetch Google user email for user %s: %s', user_id, email_exc)
            gauth_log.exception('_handle_connect_callback: get_userinfo failed for user %s', user_id)
            user.google_calendar_email = None

        db.session.commit()
        logger.info('User %s connected Google Calendar (%s)', user.id, user.google_calendar_email)
        gauth_log.info('_handle_connect_callback: SUCCESS user=%s email=%s', user.id, user.google_calendar_email)
    except Exception as exc:
        exc_type = type(exc).__name__
        db.session.rollback()
        # Authorization codes are single-use. A slow token exchange (fetch_token + the
        # userinfo lookup both round-trip to Google) can make the browser/proxy retry the
        # callback GET, so a second request redeems an already-used code and Google replies
        # invalid_grant — even though the first request already succeeded and saved tokens.
        # Treat that specific case as success instead of surfacing a false failure.
        if exc_type == 'InvalidGrantError':
            fresh_user = models.User.query.get(user_id)
            if fresh_user and fresh_user.google_calendar_refresh_token:
                logger.warning(
                    'Google OAuth invalid_grant for user %s but tokens are already present '
                    '(duplicate callback request) — treating as success', user_id
                )
                gauth_log.warning(
                    '_handle_connect_callback: invalid_grant treated as success (duplicate callback) user=%s', user_id,
                )
                return redirect(f'{_FRONTEND_BASE}/account-settings?google_connected=1')
        logger.exception('Google OAuth token exchange failed for user %s (%s): %s', user_id, exc_type, exc)
        gauth_log.exception('_handle_connect_callback: token exchange FAILED user=%s exc_type=%s', user_id, exc_type)
        return redirect(f'{_FRONTEND_BASE}/account-settings?google_error=token_exchange_failed&hint={exc_type}')

    return redirect(f'{_FRONTEND_BASE}/account-settings?google_connected=1')


def _handle_login_link_callback(code: str, state: str, user_id: int | None):
    """purpose='login_link' — user is already logged in, linking google_sub for Sign in with Google."""
    gauth_log = get_google_auth_logger()
    user = models.User.query.get(user_id) if user_id else None
    if not user or not user.active:
        gauth_log.error('_handle_login_link_callback: user_not_found (user_id=%s active=%s)', user_id, getattr(user, 'active', None))
        return redirect(f'{_FRONTEND_BASE}/account-settings?tab=integrations&google_signin_error=user_not_found')

    try:
        creds = oauth_service.exchange_code_for_credentials(code, state, scopes=oauth_service.LOGIN_SCOPES)
        info = oauth_service.get_userinfo(creds)
        sub   = info.get('id')
        email = info.get('email')
    except Exception as exc:
        db.session.rollback()
        logger.exception('Google sign-in link failed for user %s: %s', user_id, exc)
        gauth_log.exception('_handle_login_link_callback: token exchange/userinfo FAILED user=%s', user_id)
        return redirect(f'{_FRONTEND_BASE}/account-settings?tab=integrations&google_signin_error=token_exchange_failed')

    if not sub:
        gauth_log.error('_handle_login_link_callback: userinfo response missing sub (user=%s info=%s)', user_id, info)
        return redirect(f'{_FRONTEND_BASE}/account-settings?tab=integrations&google_signin_error=invalid_response')

    existing = models.User.query.filter_by(google_sub=sub).first()
    if existing and existing.id != user.id:
        logger.warning('Google sub %s already linked to a different user (attempted by user %s)', sub, user_id)
        gauth_log.warning('_handle_login_link_callback: sub %s already linked to user %s (attempted by %s)', sub, existing.id, user_id)
        return redirect(f'{_FRONTEND_BASE}/account-settings?tab=integrations&google_signin_error=already_linked')

    user.google_sub = sub
    user.google_login_email = email
    db.session.commit()
    logger.info('User %s linked Google Sign-In (%s)', user.id, email)
    gauth_log.info('_handle_login_link_callback: SUCCESS user=%s email=%s', user.id, email)
    return redirect(f'{_FRONTEND_BASE}/account-settings?tab=integrations&google_signin_linked=1')


def _handle_login_callback(code: str, state: str):
    """purpose='login' — unauthenticated sign-in attempt via Google. No self-registration:
    an unrecognized Google account is rejected rather than creating a new User."""
    gauth_log = get_google_auth_logger()
    try:
        creds = oauth_service.exchange_code_for_credentials(code, state, scopes=oauth_service.LOGIN_SCOPES)
        info = oauth_service.get_userinfo(creds)
        sub = info.get('id')
    except Exception as exc:
        logger.exception('Google sign-in token exchange failed: %s', exc)
        gauth_log.exception('_handle_login_callback: token exchange/userinfo FAILED')
        return redirect(f'{_FRONTEND_BASE}/login?google_error=token_exchange_failed')

    if not sub:
        gauth_log.error('_handle_login_callback: userinfo response missing sub (info=%s)', info)
        return redirect(f'{_FRONTEND_BASE}/login?google_error=invalid_response')

    user = models.User.query.filter_by(google_sub=sub).first()
    if not user or not user.active:
        logger.info('Google sign-in attempt by unlinked/unknown Google account (sub=%s)', sub)
        gauth_log.warning('_handle_login_callback: unlinked/unknown Google account (sub=%s)', sub)
        return redirect(f'{_FRONTEND_BASE}/login?google_error=account_not_linked')

    from app.auth import generate_token, generate_refresh_token, _set_auth_cookies

    access_token = generate_token(user)
    refresh_token = generate_refresh_token(user)

    resp = redirect(f'{_FRONTEND_BASE}/accounts?google_login=1')
    _set_auth_cookies(resp, access_token, refresh_token, remember_me=True)
    logger.info('User %s signed in via Google', user.id)
    gauth_log.info('_handle_login_callback: SUCCESS user=%s', user.id)
    return resp
