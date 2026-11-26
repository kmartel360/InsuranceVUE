"""
DEPRECATED(modernization): Replaced by ``app/routers/activities.py`` (FastAPI)
and ``app/services/crm/activity_service.py``.

No longer imported by ``app/api/__init__.py`` and will be deleted during cleanup.
"""
from flask import jsonify, request, make_response, abort
from apifairy import authenticate, body, response, other_responses
from datetime import datetime, timedelta
from marshmallow import ValidationError
from app.extensions import db
from app.utils.pagination import paginate, get_sort_params, apply_sorting
from app.utils.filters import apply_filters
from app.auth import get_current_user
from app.services.google import calendar_service
from . import api_bp
from .schemas import ClientActivitySchema
from .utils import apply_activity_visibility, activity_in_scope, account_in_scope
import models


activity_schema = ClientActivitySchema()
activities_schema = ClientActivitySchema(many=True)


@api_bp.route('/activities', methods=['GET'])
@other_responses({500: 'Internal server error'})
def get_activities():
    """
    Get all client activities with optional pagination, filtering, and sorting.
    
    Query Parameters:
    - page: Page number for pagination
    - limit: Items per page (max 500, default 50)
    - sort: Sort field (created_at, follow_up_date, priority, status)
    - order: Sort order (asc, desc)
    - include: Comma-separated includes (client, policy, document, created_by)
    - filter[field_operator]=value: Advanced filtering
    
    Examples:
    - /activities?filter[client_customer_code_eq]=123456
    - /activities?filter[status_eq]=open&sort=follow_up_date&order=asc
    - /activities?filter[activity_type_eq]=policy_change&include=policy
    """
    use_pagination = request.args.get('page') is not None or request.args.get('limit') is not None
    
    # Parse includes
    include = (request.args.get('include') or '').lower()
    include_client = 'client' in include
    include_policy = 'policy' in include
    include_document = 'document' in include
    include_created_by = 'created_by' in include
    include_closed_by = 'closed_by' in include
    
    # Get sort parameters
    sort_field, sort_order = get_sort_params(
        allowed_fields=['created_at', 'follow_up_date', 'priority', 'status', 'activity_type', 'updated_at'],
        default_sort='created_at',
        default_order='desc'
    )
    
    # Build query with eager loading
    query = models.ClientActivity.query
    query = apply_activity_visibility(query, get_current_user())
    
    if include_client:
        query = query.options(db.joinedload(models.ClientActivity.client))
    if include_policy:
        query = query.options(db.joinedload(models.ClientActivity.policy))
    if include_document:
        query = query.options(db.joinedload(models.ClientActivity.document))
    if include_created_by:
        query = query.options(db.joinedload(models.ClientActivity.created_by))
    if include_closed_by:
        query = query.options(db.joinedload(models.ClientActivity.closed_by))
    
    # Apply filters
    query = apply_filters(
        query,
        models.ClientActivity,
        allowed_fields=[
            'client_customer_code', 'status', 'activity_type', 'priority', 'source',
            'related_policy_id', 'related_document_id', 'created_by_user_id',
            'follow_up_date', 'created_at', 'closed_at'
        ]
    )
    
    # Apply sorting with nulls last for follow_up_date
    if sort_field == 'follow_up_date':
        field = getattr(models.ClientActivity, sort_field)
        if sort_order == 'desc':
            query = query.order_by(field.desc().nullslast())
        else:
            query = query.order_by(field.asc().nullslast())
    else:
        query = apply_sorting(query, models.ClientActivity, sort_field, sort_order)
    
    if use_pagination:
        pagination_result = paginate(query)
        result = activities_schema.dump(pagination_result.items)
        response_data = pagination_result.to_dict()
        response_data['data'] = result
        return jsonify(response_data)
    else:
        activities = query.all()
        return jsonify(activities_schema.dump(activities))


@api_bp.route('/activities/<int:id>', methods=['GET'])
@response(activity_schema)
@other_responses({404: 'Activity not found'})
def get_activity(id):
    """Get a single activity by ID with all related data"""
    activity = models.ClientActivity.query.options(
        db.joinedload(models.ClientActivity.client),
        db.joinedload(models.ClientActivity.policy),
        db.joinedload(models.ClientActivity.document),
        db.joinedload(models.ClientActivity.created_by),
        db.joinedload(models.ClientActivity.closed_by)
    ).get_or_404(id)
    if not activity_in_scope(get_current_user(), activity):
        abort(404)
    return activity


@api_bp.route('/activities', methods=['POST'])
@other_responses({400: 'Invalid data', 500: 'Internal server error'})
def create_activity():
    """
    Create a new activity (client-linked or standalone general task).
    Sets created_by_user_id from current user automatically and optionally syncs
    to the user's connected Google Calendar when `sync_to_google` is true.
    """
    raw = dict(request.get_json(silent=True) or {})
    sync_to_google = raw.pop('sync_to_google', None)
    if raw.get('client_customer_code') == '':
        raw['client_customer_code'] = None

    try:
        activity = activity_schema.load(raw)
    except ValidationError as err:
        return jsonify({'error': 'Validation failed', 'details': err.messages}), 422

    current_user = get_current_user()
    if current_user:
        activity.created_by_user_id = current_user.id

    if activity.client_customer_code:
        client = models.Account.query.filter_by(customer_code=activity.client_customer_code).first()
        if not client or not account_in_scope(current_user, client):
            return jsonify({'error': 'Client not found'}), 404
    else:
        activity.client_customer_code = None
        activity.related_policy_id = None

    db.session.add(activity)
    db.session.flush()
    if sync_to_google is True:
        calendar_service.sync_activity_to_google(current_user, activity, sync_enabled=True)
    db.session.commit()

    activity = models.ClientActivity.query.options(
        db.joinedload(models.ClientActivity.client),
        db.joinedload(models.ClientActivity.policy),
        db.joinedload(models.ClientActivity.created_by),
        db.joinedload(models.ClientActivity.closed_by),
    ).get(activity.id)
    return jsonify(activity_schema.dump(activity)), 201


@api_bp.route('/activities/<int:id>', methods=['PUT'])
@other_responses({404: 'Activity not found', 400: 'Invalid data', 500: 'Internal server error'})
def update_activity(id):
    """
    Update an existing activity.
    Handles status changes automatically (sets closed_at, closed_by_user_id)
    and keeps any linked Google Calendar event in sync.
    """
    current_user = get_current_user()
    activity = models.ClientActivity.query.get_or_404(id)
    if not activity_in_scope(current_user, activity):
        abort(404)
    data = dict(request.get_json(silent=True) or {})
    sync_to_google = data.pop('sync_to_google', None)
    if 'client_customer_code' in data and data['client_customer_code'] == '':
        data['client_customer_code'] = None

    old_status = activity.status

    try:
        activity = activity_schema.load(data, instance=activity, partial=True)
    except ValidationError as err:
        return jsonify({'error': 'Validation failed', 'details': err.messages}), 422

    if activity.client_customer_code:
        client = models.Account.query.filter_by(customer_code=activity.client_customer_code).first()
        if not client or not account_in_scope(current_user, client):
            return jsonify({'error': 'Client not found'}), 404
    else:
        activity.client_customer_code = None
        activity.related_policy_id = None

    # Handle status change to closed
    if old_status != 'closed' and activity.status == 'closed':
        activity.closed_at = datetime.utcnow()
        if current_user:
            activity.closed_by_user_id = current_user.id

    # Handle status change to open (reopen)
    if old_status == 'closed' and activity.status == 'open':
        activity.closed_at = None
        activity.closed_by_user_id = None

    db.session.flush()
    calendar_service.sync_activity_to_google(
        current_user,
        activity,
        sync_enabled=sync_to_google if isinstance(sync_to_google, bool) else None,
    )
    db.session.commit()

    # Reload with relationships
    activity = models.ClientActivity.query.options(
        db.joinedload(models.ClientActivity.client),
        db.joinedload(models.ClientActivity.policy),
        db.joinedload(models.ClientActivity.created_by),
        db.joinedload(models.ClientActivity.closed_by)
    ).get(id)

    return jsonify(activity_schema.dump(activity))


@api_bp.route('/activities/<int:id>', methods=['DELETE'])
@other_responses({404: 'Activity not found', 500: 'Internal server error'})
def delete_activity(id):
    """Delete an activity and best-effort remove any linked Google Calendar event."""
    current_user = get_current_user()
    activity = models.ClientActivity.query.get_or_404(id)
    if not activity_in_scope(current_user, activity):
        abort(404)
    calendar_service.delete_activity_google_event(current_user, activity)
    db.session.delete(activity)
    db.session.commit()
    return '', 204


@api_bp.route('/activities/bulk-close', methods=['POST'])
@other_responses({400: 'Invalid data', 500: 'Internal server error'})
def bulk_close_activities():
    """
    Close multiple activities at once.
    
    Request body:
    {
        "activity_ids": [1, 2, 3, 4, 5]
    }
    """
    data = request.get_json()
    activity_ids = data.get('activity_ids', [])
    
    if not activity_ids:
        return jsonify({'error': 'No activity IDs provided'}), 400
    
    # Get current user
    current_user = get_current_user()
    
    # Update activities
    activities = models.ClientActivity.query.filter(
        models.ClientActivity.id.in_(activity_ids),
        models.ClientActivity.status == 'open'
    )
    activities = apply_activity_visibility(activities, current_user).all()
    
    closed_count = 0
    for activity in activities:
        activity.status = 'closed'
        activity.closed_at = datetime.utcnow()
        if current_user:
            activity.closed_by_user_id = current_user.id
        closed_count += 1
    
    db.session.commit()
    
    return jsonify({
        'message': f'Successfully closed {closed_count} activities',
        'closed_count': closed_count
    })


@api_bp.route('/activities/bulk-open', methods=['POST'])
@other_responses({400: 'Invalid data', 500: 'Internal server error'})
def bulk_open_activities():
    """
    Reopen multiple closed activities at once.
    
    Request body:
    {
        "activity_ids": [1, 2, 3, 4, 5]
    }
    """
    data = request.get_json()
    activity_ids = data.get('activity_ids', [])
    
    if not activity_ids:
        return jsonify({'error': 'No activity IDs provided'}), 400
    
    # Update activities
    activities = models.ClientActivity.query.filter(
        models.ClientActivity.id.in_(activity_ids),
        models.ClientActivity.status == 'closed'
    )
    activities = apply_activity_visibility(activities, get_current_user()).all()
    
    opened_count = 0
    for activity in activities:
        activity.status = 'open'
        activity.closed_at = None
        activity.closed_by_user_id = None
        opened_count += 1
    
    db.session.commit()
    
    return jsonify({
        'message': f'Successfully reopened {opened_count} activities',
        'opened_count': opened_count
    })


@api_bp.route('/activities/statistics', methods=['GET'])
@other_responses({500: 'Internal server error'})
def get_activity_statistics():
    """
    Get activity statistics for dashboard widgets.
    
    Returns:
    - Total activities count
    - Open activities count
    - Overdue follow-ups count
    - Upcoming follow-ups (next 7 days)
    - Activities by type
    - Activities by priority
    """
    from datetime import date, timedelta
    from sqlalchemy import func
    
    today = date.today()
    week_from_now = today + timedelta(days=7)
    current_user = get_current_user()

    # Total and open activities
    total_count = apply_activity_visibility(models.ClientActivity.query, current_user).count()
    open_count = apply_activity_visibility(
        models.ClientActivity.query.filter_by(status='open'), current_user
    ).count()
    
    # Overdue follow-ups (open activities with past follow_up_date)
    overdue_count = apply_activity_visibility(
        models.ClientActivity.query.filter(
            models.ClientActivity.status == 'open',
            models.ClientActivity.follow_up_date < today
        ),
        current_user,
    ).count()
    
    # Upcoming follow-ups (next 7 days)
    upcoming_count = apply_activity_visibility(
        models.ClientActivity.query.filter(
            models.ClientActivity.status == 'open',
            models.ClientActivity.follow_up_date >= today,
            models.ClientActivity.follow_up_date <= week_from_now
        ),
        current_user,
    ).count()
    
    # Activities by type
    type_stats = apply_activity_visibility(
        db.session.query(
            models.ClientActivity.activity_type,
            func.count(models.ClientActivity.id).label('count')
        ),
        current_user,
    ).group_by(models.ClientActivity.activity_type).all()
    
    # Activities by priority (open only)
    priority_stats = apply_activity_visibility(
        db.session.query(
            models.ClientActivity.priority,
            func.count(models.ClientActivity.id).label('count')
        ).filter(
            models.ClientActivity.status == 'open'
        ),
        current_user,
    ).group_by(models.ClientActivity.priority).all()
    
    return jsonify({
        'total_activities': total_count,
        'open_activities': open_count,
        'closed_activities': total_count - open_count,
        'overdue_followups': overdue_count,
        'upcoming_followups': upcoming_count,
        'by_type': [{'activity_type': t[0], 'count': t[1]} for t in type_stats],
        'by_priority': [{'priority': p[0], 'count': p[1]} for p in priority_stats],
    })


# ── iCal helpers ──────────────────────────────────────────────────────────────

def _ical_escape(text):
    """Escape special characters per RFC 5545."""
    if not text:
        return ''
    text = str(text)
    text = text.replace('\\', '\\\\')
    text = text.replace(';', '\\;')
    text = text.replace(',', '\\,')
    text = text.replace('\n', '\\n')
    text = text.replace('\r', '')
    return text


def _fold_line(line):
    """Fold long iCal lines at 75 octets per RFC 5545."""
    if len(line.encode('utf-8')) <= 75:
        return line
    result = []
    encoded = line.encode('utf-8')
    while len(encoded) > 75:
        chunk = encoded[:75].decode('utf-8', errors='ignore')
        result.append(chunk)
        encoded = encoded[75:]
        encoded = b' ' + encoded
    result.append(encoded.decode('utf-8'))
    return '\r\n'.join(result)


@api_bp.route('/activities/export.ics', methods=['GET'])
def export_activities_ics():
    """
    Export activities as iCalendar (.ics) format.
    Only exports activities that have a follow_up_date set.
    Supports same filter params as GET /activities.
    """
    from app.utils.filters import apply_filters as _apply_filters

    query = models.ClientActivity.query.options(
        db.joinedload(models.ClientActivity.client),
        db.joinedload(models.ClientActivity.policy),
    ).filter(models.ClientActivity.follow_up_date.isnot(None))
    query = apply_activity_visibility(query, get_current_user())

    query = _apply_filters(
        query,
        models.ClientActivity,
        allowed_fields=[
            'client_customer_code', 'status', 'activity_type', 'priority',
            'follow_up_date', 'created_at',
        ]
    )

    activities = query.order_by(models.ClientActivity.follow_up_date.asc()).limit(2000).all()

    priority_to_ical = {'urgent': 1, 'high': 3, 'medium': 5, 'low': 9}

    lines = [
        'BEGIN:VCALENDAR',
        'VERSION:2.0',
        'PRODID:-//Insurance Client Management//Activities//EN',
        'CALSCALE:GREGORIAN',
        'METHOD:PUBLISH',
        'X-WR-CALNAME:ICM Activities',
        'X-WR-TIMEZONE:UTC',
    ]

    for a in activities:
        client_name = a.client.name if a.client else a.client_customer_code
        policy_number = a.policy.policy_number if a.policy else None
        dt = a.follow_up_date
        dt_str = dt.strftime('%Y%m%d')
        dt_end_str = (dt + timedelta(days=1)).strftime('%Y%m%d')
        dtstamp = (a.created_at or datetime.utcnow()).strftime('%Y%m%dT%H%M%SZ')
        status_str = 'COMPLETED' if a.status == 'closed' else 'NEEDS-ACTION'
        priority_val = priority_to_ical.get(a.priority, 5)

        desc_parts = []
        if client_name:
            desc_parts.append(f'Client: {client_name}')
        if policy_number:
            desc_parts.append(f'Policy: {policy_number}')
        if a.description:
            desc_parts.append(a.description)
        if a.notes:
            desc_parts.append(f'Notes: {a.notes}')
        description = '\\n'.join(_ical_escape(p) for p in desc_parts)

        lines += [
            'BEGIN:VEVENT',
            f'UID:activity-{a.id}@insurance-client-management',
            f'DTSTAMP:{dtstamp}',
            f'DTSTART;VALUE=DATE:{dt_str}',
            f'DTEND;VALUE=DATE:{dt_end_str}',
            f'SUMMARY:{_ical_escape(a.title)}',
            f'DESCRIPTION:{description}',
            f'CATEGORIES:{a.activity_type.upper()},{a.priority.upper()}',
            f'PRIORITY:{priority_val}',
            f'STATUS:{status_str}',
            'END:VEVENT',
        ]

    lines.append('END:VCALENDAR')
    ics_content = '\r\n'.join(_fold_line(l) for l in lines) + '\r\n'

    resp = make_response(ics_content)
    resp.headers['Content-Type'] = 'text/calendar; charset=utf-8'
    resp.headers['Content-Disposition'] = 'attachment; filename="activities.ics"'
    return resp
