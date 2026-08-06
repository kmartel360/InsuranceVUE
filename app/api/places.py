"""
Server-side proxy for Google Places Autocomplete and Details.

Proxying through Flask keeps the API key out of the browser, removes any
HTTP-referrer restrictions, and ensures the feature works regardless of the
origin the client is loaded from (browser, Tauri WebView, etc.).
"""
import requests
from flask import Blueprint, request, jsonify, current_app, g

places_bp = Blueprint('places', __name__, url_prefix='/places')

_AUTOCOMPLETE_URL = 'https://maps.googleapis.com/maps/api/place/autocomplete/json'
_DETAILS_URL      = 'https://maps.googleapis.com/maps/api/place/details/json'


@places_bp.get('/autocomplete')
def autocomplete():
    if not getattr(g, 'current_user', None):
        return jsonify({'success': False, 'error': 'Authentication required'}), 401

    input_text = (request.args.get('input') or '').strip()
    if len(input_text) < 3:
        return jsonify({'success': True, 'data': []})

    key = current_app.config.get('GOOGLE_MAPS_KEY', '')
    if not key:
        return jsonify({'success': False, 'error': 'GOOGLE_MAPS_KEY not configured'}), 503

    try:
        resp = requests.get(
            _AUTOCOMPLETE_URL,
            params={
                'input': input_text,
                'components': 'country:ca',
                'types': 'address',
                'key': key,
            },
            timeout=5,
        )
        resp.raise_for_status()
    except requests.RequestException as exc:
        current_app.logger.error('[places] autocomplete request failed: %s', exc)
        return jsonify({'success': False, 'error': 'upstream request failed'}), 502

    body = resp.json()
    status = body.get('status')
    if status not in ('OK', 'ZERO_RESULTS'):
        current_app.logger.error('[places] autocomplete status=%s', status)
        return jsonify({'success': False, 'error': status}), 502

    predictions = [
        {'description': p['description'], 'place_id': p['place_id']}
        for p in body.get('predictions', [])
    ]
    return jsonify({'success': True, 'data': predictions})


@places_bp.get('/details')
def details():
    if not getattr(g, 'current_user', None):
        return jsonify({'success': False, 'error': 'Authentication required'}), 401

    place_id = (request.args.get('place_id') or '').strip()
    if not place_id:
        return jsonify({'success': False, 'error': 'place_id is required'}), 400

    key = current_app.config.get('GOOGLE_MAPS_KEY', '')
    if not key:
        return jsonify({'success': False, 'error': 'GOOGLE_MAPS_KEY not configured'}), 503

    try:
        resp = requests.get(
            _DETAILS_URL,
            params={
                'place_id': place_id,
                'fields': 'address_components,name',
                'key': key,
            },
            timeout=5,
        )
        resp.raise_for_status()
    except requests.RequestException as exc:
        current_app.logger.error('[places] details request failed: %s', exc)
        return jsonify({'success': False, 'error': 'upstream request failed'}), 502

    body = resp.json()
    status = body.get('status')
    if status != 'OK':
        current_app.logger.error('[places] details status=%s', status)
        return jsonify({'success': False, 'error': status}), 502

    return jsonify({'success': True, 'data': body.get('result', {})})
