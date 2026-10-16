"""
Google Calendar integration — OAuth2 flow + Calendar API proxy.

OAuth flow:
  GET /api/google-calendar/auth-url   → returns Google authorization URL (JWT-protected)
  GET /auth/google-calendar/callback  → handles Google redirect, stores tokens, redirects to frontend

Calendar API:
  GET    /api/google-calendar/status      → { connected, email }
  GET    /api/google-calendar/events      → list events from Google for a date range
  POST   /api/google-calendar/events      → create an event in Google Calendar
  DELETE /api/google-calendar/disconnect  → revoke & clear stored tokens
"""

from __future__ import annotations

import logging
import os
import secrets
from datetime import datetime, timezone

import jwt
from flask import Blueprint, current_app, g, jsonify, redirect, request

from app.extensions import db
import models

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Blueprints
# ---------------------------------------------------------------------------

# Public OAuth callback — registered at app level with prefix /auth
google_calendar_oauth_bp = Blueprint(
    'google_calendar_oauth', __name__, url_prefix='/auth'
)

# Protected API routes — registered as sub-blueprint on api_bp with prefix /google-calendar
google_calendar_api_bp = Blueprint(
    'google_calendar_api', __name__, url_prefix='/google-calendar'
)

# ---------------------------------------------------------------------------
# OAuth helpers
# ---------------------------------------------------------------------------

_SCOPES = [
    'openid',
    'https://www.googleapis.com/auth/userinfo.email',
    'https://www.googleapis.com/auth/calendar.readonly',
    'https://www.googleapis.com/auth/calendar.events',
    'https://www.googleapis.com/auth/contacts',
]


def _build_google_auth_url(state: str) -> str:
    """Build Google OAuth2 authorization URL."""
    from google_auth_oauthlib.flow import Flow

    client_config = {
        'web': {
            'client_id': current_app.config['GOOGLE_CLIENT_ID'],
            'client_secret': current_app.config['GOOGLE_CLIENT_SECRET'],
            'auth_uri': 'https://accounts.google.com/o/oauth2/auth',
            'token_uri': 'https://oauth2.googleapis.com/token',
            'redirect_uris': [current_app.config['GOOGLE_REDIRECT_URI']],
        }
    }
    flow = Flow.from_client_config(client_config, scopes=_SCOPES)
    flow.redirect_uri = current_app.config['GOOGLE_REDIRECT_URI']
    auth_url, _ = flow.authorization_url(
        access_type='offline',
        include_granted_scopes='true',
        prompt='consent',
        state=state,
    )
    return auth_url


def _make_state_token(user_id: int) -> str:
    """Create a short-lived JWT to carry user identity through the OAuth state param."""
    payload = {
        'user_id': user_id,
        'nonce': secrets.token_hex(16),
        'exp': datetime.now(timezone.utc).timestamp() + 600,  # 10-minute window
    }
    return jwt.encode(payload, current_app.config['SECRET_KEY'], algorithm='HS256')


def _verify_state_token(token: str) -> int | None:
    """Verify state JWT and return user_id, or None if invalid/expired."""
    try:
        payload = jwt.decode(
            token,
            current_app.config['SECRET_KEY'],
            algorithms=['HS256'],
            options={'require': ['exp', 'user_id', 'nonce']},
        )
        return payload['user_id']
    except Exception as e:
        logger.warning(f'OAuth state token validation failed: {e}')
        return None


def _get_google_credentials(user: models.User):
    """
    Return a refreshed google.oauth2.credentials.Credentials object for user.
    Persists refreshed tokens back to DB. Returns None if not connected or refresh fails.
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
        scopes=_SCOPES,
    )

    # Refresh if expired or no access token
    if not creds.valid:
        try:
            creds.refresh(Request())
            user.google_calendar_access_token = creds.token
            user.google_calendar_token_expiry = creds.expiry
            db.session.commit()
        except Exception as exc:
            logger.warning('Google token refresh failed for user %s: %s', user.id, exc)
            if 'invalid_scope' in str(exc):
                # Token was issued before contacts scope was added — signal re-auth needed
                return 'REAUTH_REQUIRED'
            return None

    return creds


# ---------------------------------------------------------------------------
# OAuth routes (prefix: /auth)
# ---------------------------------------------------------------------------

@google_calendar_oauth_bp.route('/google-calendar/callback')
def oauth_callback():
    """Handle redirect from Google after user grants calendar access."""
    # Flask sits behind an HTTPS-terminating nginx proxy; the internal request
    # scheme appears as HTTP.  requests-oauthlib raises InsecureTransportError
    # unless this flag is set.  The actual transport is HTTPS at the edge.
    os.environ.setdefault('OAUTHLIB_INSECURE_TRANSPORT', '1')
    # include_granted_scopes='true' makes Google return every scope the user has
    # ever granted (not just the ones requested this flow), which almost always
    # differs from our requested _SCOPES list — oauthlib raises a bare `Warning`
    # exception on that mismatch unless told to relax the check.
    os.environ.setdefault('OAUTHLIB_RELAX_TOKEN_SCOPE', '1')

    error = request.args.get('error')
    if error:
        logger.warning('Google OAuth denied: %s', error)
        return redirect('https://insure.kmartel.com/account-settings?google_error=access_denied')

    code  = request.args.get('code', '')
    state = request.args.get('state', '')

    if not code or not state:
        logger.warning('Google OAuth callback missing code or state params')
        return redirect('https://insure.kmartel.com/account-settings?google_error=invalid_response')

    # Verify state token and recover user identity
    user_id = _verify_state_token(state)
    if not user_id:
        logger.warning('Google OAuth: invalid or expired state token')
        return redirect('https://insure.kmartel.com/account-settings?google_error=state_invalid')

    user = models.User.query.get(user_id)
    if not user or not user.active:
        return redirect('https://insure.kmartel.com/account-settings?google_error=user_not_found')

    # Exchange authorization code for tokens
    try:
        from google_auth_oauthlib.flow import Flow

        client_config = {
            'web': {
                'client_id': current_app.config['GOOGLE_CLIENT_ID'],
                'client_secret': current_app.config['GOOGLE_CLIENT_SECRET'],
                'auth_uri': 'https://accounts.google.com/o/oauth2/auth',
                'token_uri': 'https://oauth2.googleapis.com/token',
                'redirect_uris': [current_app.config['GOOGLE_REDIRECT_URI']],
            }
        }
        flow = Flow.from_client_config(client_config, scopes=_SCOPES, state=state)
        flow.redirect_uri = current_app.config['GOOGLE_REDIRECT_URI']
        flow.fetch_token(code=code)

        creds = flow.credentials
        user.google_calendar_access_token  = creds.token
        user.google_calendar_refresh_token = creds.refresh_token
        user.google_calendar_token_expiry  = creds.expiry

        # Fetch the connected Google account email (best-effort; non-fatal)
        try:
            from googleapiclient.discovery import build
            oauth2_service = build('oauth2', 'v2', credentials=creds)
            user_info = oauth2_service.userinfo().get().execute()
            user.google_calendar_email = user_info.get('email')
        except Exception as email_exc:
            logger.warning('Could not fetch Google user email for user %s: %s', user_id, email_exc)
            user.google_calendar_email = None

        db.session.commit()
        logger.info('User %s connected Google Calendar (%s)', user.id, user.google_calendar_email)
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
                return redirect('https://insure.kmartel.com/account-settings?google_connected=1')
        logger.exception('Google OAuth token exchange failed for user %s (%s): %s', user_id, exc_type, exc)
        return redirect(f'https://insure.kmartel.com/account-settings?google_error=token_exchange_failed&hint={exc_type}')

    return redirect('https://insure.kmartel.com/account-settings?google_connected=1')


# ---------------------------------------------------------------------------
# API routes (prefix: /api/google-calendar via api_bp sub-blueprint)
# ---------------------------------------------------------------------------

def _require_auth():
    user = getattr(g, 'current_user', None)
    if not user:
        return None, (jsonify({'error': 'Authentication required'}), 401)
    return user, None


@google_calendar_api_bp.route('/auth-url', methods=['GET'])
def get_auth_url():
    """Return Google OAuth authorization URL for the current user."""
    user, err = _require_auth()
    if err:
        return err

    if not current_app.config.get('GOOGLE_CLIENT_ID'):
        return jsonify({'error': 'Google Calendar integration not configured'}), 503

    state = _make_state_token(user.id)
    auth_url = _build_google_auth_url(state)
    return jsonify({'success': True, 'auth_url': auth_url})


@google_calendar_api_bp.route('/status', methods=['GET'])
def get_status():
    """Return whether the current user has connected Google Calendar."""
    user, err = _require_auth()
    if err:
        return err

    return jsonify({
        'success': True,
        'data': {
            'connected': bool(user.google_calendar_refresh_token),
            'email': user.google_calendar_email,
        }
    })


@google_calendar_api_bp.route('/events', methods=['GET'])
def list_events():
    """
    Fetch calendar events from Google Calendar for the current user.
    Query params: start (ISO), end (ISO)
    Returns FullCalendar-compatible event list.
    """
    user, err = _require_auth()
    if err:
        return err

    if not user.google_calendar_refresh_token:
        return jsonify({'success': False, 'error': 'Google Calendar not connected'}), 400

    creds = _get_google_credentials(user)
    if creds == 'REAUTH_REQUIRED':
        return jsonify({'success': False, 'error': 'REAUTH_REQUIRED', 'message': 'Your Google account needs to be reconnected to grant Contacts access. Please disconnect and reconnect your Google account.'}), 403
    if not creds:
        return jsonify({'success': False, 'error': 'Google Calendar token expired or revoked. Please reconnect.'}), 401

    start = request.args.get('start')
    end   = request.args.get('end')
    if not start or not end:
        return jsonify({'error': 'start and end query params are required'}), 400

    try:
        from googleapiclient.discovery import build

        def _rfc3339(s: str) -> str:
            """Ensure RFC 3339 format. Only appends Z when there is no timezone info at all."""
            if not s:
                return s
            # Already has Z or has a UTC offset like +05:00 / -04:00
            if s.endswith('Z') or (len(s) > 19 and s[-6] in ('+', '-')):
                return s
            return s + 'Z'

        service = build('calendar', 'v3', credentials=creds)
        result = service.events().list(
            calendarId='primary',
            timeMin=_rfc3339(start),
            timeMax=_rfc3339(end),
            singleEvents=True,
            orderBy='startTime',
            maxResults=500,
        ).execute()

        fc_events = []
        for ev in result.get('items', []):
            start_data = ev.get('start', {})
            end_data   = ev.get('end', {})
            all_day    = 'date' in start_data and 'dateTime' not in start_data

            fc_events.append({
                'id':              f"gcal-{ev['id']}",
                'title':           ev.get('summary', '(no title)'),
                'start':           start_data.get('dateTime') or start_data.get('date'),
                'end':             end_data.get('dateTime')   or end_data.get('date'),
                'allDay':          all_day,
                'color':           '#16a34a',   # green-700
                'contrastColor':   '#ffffff',
                'extendedProps': {
                    'source':      'google',
                    'gcal_id':     ev['id'],
                    'description': ev.get('description', ''),
                    'location':    ev.get('location', ''),
                    'html_link':   ev.get('htmlLink', ''),
                },
            })

        return jsonify({'success': True, 'data': fc_events})
    except Exception as exc:
        logger.exception('Failed to fetch Google Calendar events for user %s', user.id)
        return jsonify({'success': False, 'error': str(exc)}), 500


@google_calendar_api_bp.route('/events', methods=['POST'])
def create_event():
    """
    Create an event in the user's primary Google Calendar.
    Body: { title, start, end, allDay, description, location }
    """
    user, err = _require_auth()
    if err:
        return err

    if not user.google_calendar_refresh_token:
        return jsonify({'success': False, 'error': 'Google Calendar not connected'}), 400

    creds = _get_google_credentials(user)
    if creds == 'REAUTH_REQUIRED':
        return jsonify({'success': False, 'error': 'REAUTH_REQUIRED', 'message': 'Your Google account needs to be reconnected to grant Contacts access. Please disconnect and reconnect your Google account.'}), 403
    if not creds:
        return jsonify({'success': False, 'error': 'Google Calendar token expired or revoked. Please reconnect.'}), 401

    body = request.get_json(silent=True) or {}
    title       = body.get('title', 'New Event')
    start_str   = body.get('start')
    end_str     = body.get('end')
    all_day     = bool(body.get('allDay', False))
    description = body.get('description', '')
    location    = body.get('location', '')

    if not start_str:
        return jsonify({'error': 'start is required'}), 400

    try:
        from googleapiclient.discovery import build

        if all_day:
            event_body = {
                'summary':     title,
                'description': description,
                'location':    location,
                'start': {'date': start_str[:10]},
                'end':   {'date': (end_str or start_str)[:10]},
            }
        else:
            event_body = {
                'summary':     title,
                'description': description,
                'location':    location,
                'start': {'dateTime': start_str, 'timeZone': 'UTC'},
                'end':   {'dateTime': end_str or start_str, 'timeZone': 'UTC'},
            }

        service = build('calendar', 'v3', credentials=creds)
        created = service.events().insert(calendarId='primary', body=event_body).execute()

        return jsonify({'success': True, 'data': {'gcal_id': created['id'], 'html_link': created.get('htmlLink')}})
    except Exception as exc:
        logger.exception('Failed to create Google Calendar event for user %s', user.id)
        return jsonify({'success': False, 'error': str(exc)}), 500


@google_calendar_api_bp.route('/disconnect', methods=['DELETE'])
def disconnect():
    """Revoke Google Calendar access and clear stored tokens."""
    user, err = _require_auth()
    if err:
        return err

    if not user.google_calendar_refresh_token:
        return jsonify({'success': True, 'message': 'Not connected'})

    # Attempt to revoke the token with Google (best-effort)
    try:
        import requests as _req
        _req.post(
            'https://oauth2.googleapis.com/revoke',
            params={'token': user.google_calendar_refresh_token},
            headers={'Content-Type': 'application/x-www-form-urlencoded'},
            timeout=5,
        )
    except Exception:
        pass  # Revocation failure is non-fatal; clear locally regardless

    user.google_calendar_access_token  = None
    user.google_calendar_refresh_token = None
    user.google_calendar_token_expiry  = None
    user.google_calendar_email         = None
    db.session.commit()

    return jsonify({'success': True, 'message': 'Google Calendar disconnected'})
