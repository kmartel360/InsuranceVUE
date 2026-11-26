"""
DEPRECATED(modernization): Unregistered from ``app/api/__init__.py`` and replaced
by ``app/routers/google_calendar.py`` + ``app/schemas/google_calendar.py``
(Track C, Slice C2). Retained temporarily for historical reference until final
Flask removal.

Google Calendar integration — Calendar API proxy using stored OAuth credentials.

Shared OAuth plumbing (auth URLs, token exchange, credential refresh) lives in
app/services/google/oauth_service.py; the single shared OAuth callback route
(dispatched by purpose: connect/login_link/login) lives in app/api/google_auth.py.

Calendar API (prefix: /api/google-calendar via api_bp sub-blueprint):
  GET    /auth-url      → returns Google authorization URL (JWT-protected, purpose=connect)
  GET    /status         → { connected, email }
  GET    /events         → list events from Google for a date range
  POST   /events         → create an event in Google Calendar
  DELETE /disconnect     → revoke & clear stored tokens
"""

from __future__ import annotations

import logging

from flask import Blueprint, current_app, g, jsonify, request
from google.auth.exceptions import RefreshError

from app.services.google import calendar_service, oauth_service
from app.services.google.oauth_service import GoogleReauthRequired
import models

logger = logging.getLogger(__name__)

# Protected API routes — registered as sub-blueprint on api_bp with prefix /google-calendar
google_calendar_api_bp = Blueprint(
    'google_calendar_api', __name__, url_prefix='/google-calendar'
)


@google_calendar_api_bp.errorhandler(GoogleReauthRequired)
def handle_google_reauth(exc):
    return jsonify({'success': False, 'error': 'REAUTH_REQUIRED', 'message': str(exc)}), 403


# OAuth helpers (state token, auth URL, token refresh) live in
# app.services.google.oauth_service — shared with google_contacts.py.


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

    state = oauth_service.make_state_token(user.id, purpose='connect')
    auth_url = oauth_service.build_auth_url(state)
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

    try:
        creds = oauth_service.get_credentials(user)
    except GoogleReauthRequired as exc:
        return jsonify({'success': False, 'error': 'REAUTH_REQUIRED', 'message': str(exc)}), 403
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
    except RefreshError as exc:
        oauth_service.handle_refresh_error(user, exc)
    except Exception as exc:
        logger.exception('Failed to fetch Google Calendar events for user %s', user.id)
        return jsonify({'success': False, 'error': str(exc)}), 500


@google_calendar_api_bp.route('/events', methods=['POST'])
def create_event():
    """
    Create an event in the user's primary Google Calendar.
    Body: { title, start, end, allDay, description, location, timeZone }
    """
    user, err = _require_auth()
    if err:
        return err

    if not user.google_calendar_refresh_token:
        return jsonify({'success': False, 'error': 'Google Calendar not connected'}), 400

    body = request.get_json(silent=True) or {}
    title       = (body.get('title') or '').strip() or 'New Event'
    start_str   = body.get('start')
    end_str     = body.get('end')
    all_day     = bool(body.get('allDay', False))
    description = body.get('description') or ''
    location    = body.get('location') or ''
    time_zone   = body.get('timeZone')

    if not start_str:
        return jsonify({'error': 'start is required'}), 400

    try:
        created = calendar_service.create_google_event(
            user,
            title=title,
            start_str=start_str,
            end_str=end_str,
            all_day=all_day,
            description=description,
            location=location,
            time_zone=time_zone,
        )
        return jsonify({'success': True, 'data': created}), 201
    except GoogleReauthRequired as exc:
        return jsonify({'success': False, 'error': 'REAUTH_REQUIRED', 'message': str(exc)}), 403
    except ValueError as exc:
        return jsonify({'success': False, 'error': str(exc)}), 401
    except Exception as exc:
        logger.exception('Failed to create Google Calendar event for user %s', user.id)
        return jsonify({'success': False, 'error': str(exc)}), 500


@google_calendar_api_bp.route('/events/<event_id>', methods=['PATCH'])
def update_event(event_id):
    """
    Update an existing event in the user's primary Google Calendar.
    Body: { title?, start?, end?, allDay?, description?, location?, timeZone? }
    """
    user, err = _require_auth()
    if err:
        return err

    if not user.google_calendar_refresh_token:
        return jsonify({'success': False, 'error': 'Google Calendar not connected'}), 400

    body = request.get_json(silent=True) or {}
    try:
        updated = calendar_service.update_google_event(
            user,
            event_id,
            title=body.get('title'),
            start_str=body.get('start'),
            end_str=body.get('end'),
            all_day=bool(body.get('allDay', False)),
            description=body.get('description'),
            location=body.get('location'),
            time_zone=body.get('timeZone'),
        )
        return jsonify({'success': True, 'data': updated})
    except GoogleReauthRequired as exc:
        return jsonify({'success': False, 'error': 'REAUTH_REQUIRED', 'message': str(exc)}), 403
    except ValueError as exc:
        return jsonify({'success': False, 'error': str(exc)}), 401
    except Exception as exc:
        logger.exception('Failed to update Google Calendar event %s for user %s', event_id, user.id)
        return jsonify({'success': False, 'error': str(exc)}), 500


@google_calendar_api_bp.route('/events/<event_id>', methods=['DELETE'])
def delete_event(event_id):
    """Delete an event from the user's primary Google Calendar."""
    user, err = _require_auth()
    if err:
        return err

    if not user.google_calendar_refresh_token:
        return jsonify({'success': False, 'error': 'Google Calendar not connected'}), 400

    try:
        calendar_service.delete_google_event(user, event_id)
        return jsonify({'success': True})
    except GoogleReauthRequired as exc:
        return jsonify({'success': False, 'error': 'REAUTH_REQUIRED', 'message': str(exc)}), 403
    except ValueError as exc:
        return jsonify({'success': False, 'error': str(exc)}), 401
    except Exception as exc:
        logger.exception('Failed to delete Google Calendar event %s for user %s', event_id, user.id)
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

    oauth_service.clear_tokens(user)

    return jsonify({'success': True, 'message': 'Google Calendar disconnected'})
