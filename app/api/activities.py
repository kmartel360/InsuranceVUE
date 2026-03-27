"""
Client Activity API endpoints.
Provides CRUD operations for tracking client interactions and activities.
"""
from flask import jsonify, request
from apifairy import authenticate, body, response, other_responses
from datetime import datetime
from marshmallow import ValidationError
from app.extensions import db
from app.utils.pagination import paginate, get_sort_params, apply_sorting
from app.utils.filters import apply_filters
from app.auth import get_current_user
from . import api_bp
from .schemas import ClientActivitySchema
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
    return activity


@api_bp.route('/activities', methods=['POST'])
@body(activity_schema)
@response(activity_schema, 201)
@other_responses({400: 'Invalid data', 500: 'Internal server error'})
def create_activity(activity):
    """
    Create a new activity.
    Sets created_by_user_id from current user automatically.
    """
    # Set created_by from current user
    current_user = get_current_user()
    if current_user:
        activity.created_by_user_id = current_user.id
    
    # Validate client exists
    client = models.Client.query.filter_by(customer_code=activity.client_customer_code).first()
    if not client:
        return jsonify({'error': 'Client not found'}), 404
    
    db.session.add(activity)
    db.session.commit()
    return activity


@api_bp.route('/activities/<int:id>', methods=['PUT'])
@other_responses({404: 'Activity not found', 400: 'Invalid data', 500: 'Internal server error'})
def update_activity(id):
    """
    Update an existing activity.
    Handles status changes automatically (sets closed_at, closed_by_user_id).
    """
    activity = models.ClientActivity.query.get_or_404(id)
    data = request.get_json()
    
    # Validate partial update
    errors = activity_schema.validate(data, partial=True)
    if errors:
        return jsonify({'errors': errors}), 400
    
    # Track status change
    old_status = activity.status
    
    # Load data into instance
    try:
        activity = activity_schema.load(data, instance=activity, partial=True)
    except ValidationError as err:
        return jsonify({'error': 'Validation failed', 'details': err.messages}), 422
    
    # Handle status change to closed
    if old_status != 'closed' and activity.status == 'closed':
        activity.closed_at = datetime.utcnow()
        current_user = get_current_user()
        if current_user:
            activity.closed_by_user_id = current_user.id
    
    # Handle status change to open (reopen)
    if old_status == 'closed' and activity.status == 'open':
        activity.closed_at = None
        activity.closed_by_user_id = None
    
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
    """Delete an activity"""
    activity = models.ClientActivity.query.get_or_404(id)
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
    ).all()
    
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
    ).all()
    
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
    
    # Total and open activities
    total_count = models.ClientActivity.query.count()
    open_count = models.ClientActivity.query.filter_by(status='open').count()
    
    # Overdue follow-ups (open activities with past follow_up_date)
    overdue_count = models.ClientActivity.query.filter(
        models.ClientActivity.status == 'open',
        models.ClientActivity.follow_up_date < today
    ).count()
    
    # Upcoming follow-ups (next 7 days)
    upcoming_count = models.ClientActivity.query.filter(
        models.ClientActivity.status == 'open',
        models.ClientActivity.follow_up_date >= today,
        models.ClientActivity.follow_up_date <= week_from_now
    ).count()
    
    # Activities by type
    type_stats = db.session.query(
        models.ClientActivity.activity_type,
        func.count(models.ClientActivity.id).label('count')
    ).group_by(models.ClientActivity.activity_type).all()
    
    # Activities by priority (open only)
    priority_stats = db.session.query(
        models.ClientActivity.priority,
        func.count(models.ClientActivity.id).label('count')
    ).filter(
        models.ClientActivity.status == 'open'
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
