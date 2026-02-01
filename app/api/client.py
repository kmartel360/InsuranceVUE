from flask import jsonify, request
from apifairy import authenticate, body, response, other_responses
from app.extensions import db
from app.utils.pagination import paginate, get_sort_params, apply_sorting
from app.utils.filters import apply_filters
from app.utils.query_optimization import optimize_client_query
from app.utils.optimistic_locking import check_version, increment_version, VersionMismatchError, add_version_to_dict
from app.utils.audit import create_audit_log, log_merge
from app.auth import token_auth
from . import api_bp
from .schemas import ClientSchema, TodoItemSchema
import models
import traceback
import json
from datetime import date

client_schema = ClientSchema()
clients_schema = ClientSchema(many=True)
todo_schema = TodoItemSchema()
todos_schema = TodoItemSchema(many=True)


@api_bp.route('/clients', methods=['GET'])
@other_responses({500: 'Internal server error'})
def get_clients():
    """
    Get all clients with optional pagination, filtering, sorting, and includes.
    
    Query Parameters:
    - page: Page number for pagination
    - limit: Items per page (max 500, default 50)
    - sort: Sort field (name, customer_code, created_at, updated_at)
    - order: Sort order (asc, desc)
    - include: Comma-separated includes (policies, todos, events)
    - filter[field_operator]=value: Advanced filtering
    
    Examples:
    - /clients?page=1&limit=20&sort=name&order=asc
    - /clients?include=policies,todos
    - /clients?filter[active_eq]=true&filter[province_eq]=ON
    - /clients?filter[customer_type_eq]=personal&filter[city_contains]=Toronto
    """
    # Check if pagination is requested
    use_pagination = request.args.get('page') is not None or request.args.get('limit') is not None
    
    # Parse include parameter
    include = (request.args.get('include') or '').lower()
    include_policies = 'policies' in include or 'policy' in include
    include_todos = 'todos' in include or 'todo' in include
    include_events = 'events' in include or 'event' in include
    
    # Get sort parameters
    sort_field, sort_order = get_sort_params(
        allowed_fields=['name', 'customer_code', 'created_at', 'updated_at', 'customer_type', 'province', 'city'],
        default_sort='name',
        default_order='asc'
    )
    
    # Build query with optimization
    clients_q = models.Client.query
    
    if include_policies:
        clients_q = optimize_client_query(clients_q, include_policies=True, include_events=include_events)
    
    # Apply filters
    clients_q = apply_filters(
        clients_q,
        models.Client,
        allowed_fields=['name', 'customer_code', 'email', 'phone', 'active', 
                        'province', 'city', 'customer_type', 'created_at', 'updated_at',
                        'first_name', 'last_name', 'company_name', 'postal_code']
    )
    
    # Apply custom filters
    from datetime import datetime, timedelta
    from sqlalchemy import and_, or_, func
    
    # Custom filter: renewal_window (policies expiring in next N days)
    renewal_window = request.args.get('filter[renewal_window]')
    if renewal_window:
        try:
            days = int(renewal_window)
            cutoff_date = datetime.now().date() + timedelta(days=days)
            today = datetime.now().date()
            
            # Subquery to find clients with policies expiring in the window
            expiring_policies = db.session.query(models.Policy.client_customer_code).filter(
                and_(
                    models.Policy.expiry_date.isnot(None),
                    models.Policy.expiry_date >= today,
                    models.Policy.expiry_date <= cutoff_date
                )
            ).distinct().subquery()
            
            clients_q = clients_q.filter(models.Client.customer_code.in_(db.session.query(expiring_policies)))
        except (ValueError, TypeError):
            pass
    
    # Custom filter: total_premium (calculated from policies)
    total_premium_gte = request.args.get('filter[total_premium_gte]')
    if total_premium_gte:
        try:
            min_premium = float(total_premium_gte)
            
            # Subquery to calculate total premium per client
            from sqlalchemy import case
            premium_subquery = db.session.query(
                models.Policy.client_customer_code,
                func.sum(
                    case(
                        (models.Policy.latest_premium.isnot(None), models.Policy.latest_premium),
                        else_=func.coalesce(models.Policy.premium, 0)
                    )
                ).label('total_premium')
            ).group_by(models.Policy.client_customer_code).subquery()
            
            clients_q = clients_q.join(
                premium_subquery,
                models.Client.customer_code == premium_subquery.c.client_customer_code
            ).filter(premium_subquery.c.total_premium >= min_premium)
        except (ValueError, TypeError):
            pass
    
    # Custom filter: missing_auto_or_home (has auto but no home, or home but no auto)
    if request.args.get('filter[missing_auto_or_home]') == 'true':
        # Subquery to get clients with auto policies (line_of_business_id = 4)
        has_auto = db.session.query(models.Policy.client_customer_code).filter(
            models.Policy.line_of_business_id == 4
        ).distinct().subquery()
        
        # Subquery to get clients with home policies (line_of_business_id = 7)
        has_home = db.session.query(models.Policy.client_customer_code).filter(
            models.Policy.line_of_business_id == 7
        ).distinct().subquery()
        
        # Filter: (has auto AND not has home) OR (has home AND not has auto)
        clients_q = clients_q.filter(
            or_(
                and_(
                    models.Client.customer_code.in_(db.session.query(has_auto)),
                    ~models.Client.customer_code.in_(db.session.query(has_home))
                ),
                and_(
                    models.Client.customer_code.in_(db.session.query(has_home)),
                    ~models.Client.customer_code.in_(db.session.query(has_auto))
                )
            )
        )
    
    # Apply sorting
    clients_q = apply_sorting(clients_q, models.Client, sort_field, sort_order)
    
    if use_pagination:
        # Paginated response
        pagination_result = paginate(clients_q)
        
        # Serialize with includes
        result = []
        for c in pagination_result.items:
            cd = _serialize_client(c, include_policies, include_todos, include_events)
            result.append(cd)
        
        # Build response with top-level total for easier access
        response_data = pagination_result.to_dict()
        response_data['data'] = result
        response_data['total'] = pagination_result.total
        response_data['page'] = pagination_result.page
        response_data['per_page'] = pagination_result.limit
        return jsonify(response_data)
    else:
        # Non-paginated response (all results)
        clients = clients_q.all()
        result = [_serialize_client(c, include_policies, include_todos, include_events) for c in clients]
        return jsonify({'data': result, 'total': len(result)})


@api_bp.route('/clients/search', methods=['GET'])
def search_clients():
    """
    Quick search for clients by name, policy number, or phone.
    
    Query Parameters:
    - q: Search query string
    - limit: Maximum results to return (default 10, max 50)
    
    Examples:
    - /clients/search?q=john
    - /clients/search?q=555-1234&limit=5
    """
    query = request.args.get('q', '').strip()
    limit = min(int(request.args.get('limit', 10)), 50)
    
    if not query or len(query) < 2:
        return jsonify([])
    
    search_term = f"%{query}%"
    
    # Search by client name, customer code, phone, or email
    # Note: We select specific columns (excluding JSON fields) to avoid PostgreSQL UNION issues with JSON types
    clients_q = db.session.query(
        models.Client.customer_code,
        models.Client.customer_type,
        models.Client.name,
        models.Client.first_name,
        models.Client.last_name,
        models.Client.first_name_2,
        models.Client.last_name_2,
        models.Client.company_name,
        models.Client.contact,
        models.Client.phone,
        models.Client.email,
        models.Client.address,
        models.Client.address1,
        models.Client.address2,
        models.Client.city,
        models.Client.province,
        models.Client.postal_code,
        models.Client.active,
        models.Client.created_at,
        models.Client.updated_at,
        models.Client._version
    ).filter(
        db.or_(
            models.Client.name.ilike(search_term),
            models.Client.customer_code.ilike(search_term),
            models.Client.phone.ilike(search_term),
            models.Client.email.ilike(search_term)
        )
    )
    
    # Also search by policy number
    policy_clients = db.session.query(
        models.Client.customer_code,
        models.Client.customer_type,
        models.Client.name,
        models.Client.first_name,
        models.Client.last_name,
        models.Client.first_name_2,
        models.Client.last_name_2,
        models.Client.company_name,
        models.Client.contact,
        models.Client.phone,
        models.Client.email,
        models.Client.address,
        models.Client.address1,
        models.Client.address2,
        models.Client.city,
        models.Client.province,
        models.Client.postal_code,
        models.Client.active,
        models.Client.created_at,
        models.Client.updated_at,
        models.Client._version
    ).join(models.Policy).filter(
        models.Policy.policy_number.ilike(search_term)
    ).distinct()
    
    # Combine results - get customer codes from union, then fetch full client objects
    combined_query = clients_q.union(policy_clients).limit(limit)
    
    # Extract customer codes from the result tuples
    result_tuples = combined_query.all()
    customer_codes = [row[0] for row in result_tuples]  # First column is customer_code
    
    # Now fetch full client objects (including JSON fields) using the customer codes
    all_clients = models.Client.query.filter(models.Client.customer_code.in_(customer_codes)).all()
    
    results = []
    for client in all_clients:
        # Find matching policy if search matched a policy number
        matching_policy = None
        if client.policies:
            for policy in client.policies:
                if policy.policy_number and query.lower() in policy.policy_number.lower():
                    matching_policy = policy.policy_number
                    break
        
        results.append({
            'customer_code': client.customer_code,
            'name': client.name,
            'phone': client.phone,
            'city': client.city,
            'province': client.province,
            'matching_policy': matching_policy
        })
    
    return jsonify(results)


@api_bp.route('/clients/<customer_code>', methods=['GET'])
# @response(client_schema)  # Disabled - we handle serialization manually for includes
@other_responses({404: 'Client not found', 500: 'Internal server error'})
def get_client(customer_code):
    """
    Get a client by customer code with optional includes.
    
    Query Parameters:
    - include: Comma-separated includes (policies, todos, events)
    
    Examples:
    - /clients/123456
    - /clients/123456?include=policies
    - /clients/123456?include=policies,todos,events
    """
    client = models.Client.query.get_or_404(customer_code)
    
    # Parse include parameter
    include = (request.args.get('include') or '').lower()
    include_policies = 'policies' in include or 'policy' in include
    include_todos = 'todos' in include or 'todo' in include
    include_events = 'events' in include or 'event' in include
    
    # Serialize with includes
    client_data = _serialize_client(client, include_policies, include_todos, include_events)
    
    # Return jsonified data since we handle serialization manually
    return jsonify(client_data)


@api_bp.route('/clients', methods=['POST'])
@body(client_schema)
@response(client_schema, 201)
@other_responses({400: 'Invalid request data', 409: 'Client already exists', 500: 'Internal server error'})
def create_client(client):
    """Create a new client"""
    db.session.add(client)
    db.session.commit()
    return client


@api_bp.route('/clients/<customer_code>', methods=['PUT'])
@other_responses({400: 'Invalid request data', 404: 'Client not found', 409: 'Version conflict', 500: 'Internal server error'})
def update_client(customer_code):
    """
    Update a client with optimistic locking support.
    
    Include 'version' in request body for optimistic locking.
    Returns 409 Conflict if version mismatch.
    """
    existing_client = models.Client.query.get_or_404(customer_code)
    
    # Get and validate request data using the schema
    request_data = request.get_json() or {}
    if not request_data:
        return jsonify({'error': 'No data provided'}), 400
    
    # Validate with marshmallow schema (partial=True for updates)
    errors = client_schema.validate(request_data, partial=True)
    if errors:
        return jsonify({'error': 'Validation failed', 'details': errors}), 400
    
    # Check version if provided (optimistic locking)
    if 'version' in request_data:
        try:
            check_version(existing_client, request_data['version'])
        except VersionMismatchError as e:
            return {
                'error': 'Version conflict',
                'message': 'Client was modified by another user',
                'current_version': e.current_version,
                'provided_version': e.provided_version,
            }, 409
    
    # Track changes for audit
    changes = {}
    
    # Update fields
    for field in ['customer_type', 'name', 'first_name', 'last_name', 'first_name_2', 
                  'last_name_2', 'company_name', 'contact', 'phone', 'email', 
                  'phones', 'emails',
                  'address', 'address1', 'address2', 'city', 'province', 
                  'postal_code', 'active']:
        if field in request_data:
            old_value = getattr(existing_client, field)
            new_value = request_data[field]
            
            # Special handling for JSON fields - always update them
            if field in ['phones', 'emails']:
                changes[field] = {'old': old_value, 'new': new_value}
                setattr(existing_client, field, new_value)
            elif old_value != new_value:
                changes[field] = {'old': old_value, 'new': new_value}
                setattr(existing_client, field, new_value)
    
    # Increment version
    increment_version(existing_client)
    
    db.session.commit()
    
    # Log the update
    if changes:
        create_audit_log(
            db,
            operation='update',
            entity_type='client',
            entity_id=customer_code,
            changes=changes,
            note=f"Updated {len(changes)} field(s)"
        )
        db.session.commit()

    # Serialize and return the updated client
    return jsonify(client_schema.dump(existing_client))


@api_bp.route('/clients/<customer_code>', methods=['DELETE'])
@response(None, 204)
@other_responses({404: 'Client not found', 500: 'Internal server error'})
def delete_client(customer_code):
    """Delete a client"""
    client = models.Client.query.get_or_404(customer_code)
    
    # Log the deletion
    create_audit_log(
        db,
        operation='delete',
        entity_type='client',
        entity_id=customer_code,
        note=f"Deleted client: {client.name}"
    )
    
    db.session.delete(client)
    db.session.commit()
    return '', 204


@api_bp.route('/clients/<customer_code>/todos', methods=['GET'])
@response(todos_schema)
def get_client_todos(customer_code):
    """
    Get all todos for a specific client.
    
    Nested resource endpoint for convenience.
    Also supports filtering via /todos?filter[client_customer_code_eq]=<code>
    """
    # Verify client exists
    models.Client.query.get_or_404(customer_code)
    
    # Get todos for this client
    todos = (
        models.TodoItem.query
        .filter_by(client_customer_code=customer_code)
        .order_by(
            models.TodoItem.follow_up_date.asc().nullslast(),
            models.TodoItem.created_at.desc().nullslast()
        )
        .all()
    )
    
    return todos


@api_bp.route('/clients/<customer_code>/policies', methods=['POST'])
@other_responses({404: 'Client not found', 400: 'Invalid policy data'})
def create_client_policy(customer_code):
    """
    Create a new policy for a client with NBS event.
    
    Convenience endpoint - delegates to POST /api/policy-events with NBS type.
    POST to /clients/<customer_code>/policies
    
    Required fields:
    - policy_number: Unique policy number
    - insurance_company_id: Insurance company ID
    - line_of_business_id: Line of business ID
    - start_date: Policy start date (YYYY-MM-DD)
    - expiry_date: Policy expiry date (YYYY-MM-DD)
    - premium: Policy premium amount
    - commission_rate: Commission rate (0-100)
    - statement_month: Statement month (YYYY-MM or YYYY-MM-DD)
    
    Optional fields:
    - transaction_date: Transaction date (defaults to start_date)
    """
    # Verify client exists
    client = models.Client.query.get_or_404(customer_code)
    
    # Get request data
    data = request.get_json()
    
    if not data:
        return jsonify({'error': 'No data provided'}), 400
    
    # Add client_customer_code and transaction_type for NBS
    data['client_customer_code'] = customer_code
    data['transaction_type'] = 'NBS'
    
    # Delegate to the policy_event endpoint
    from .policy_event import create_policy_event
    return create_policy_event()


@api_bp.route('/clients/<customer_code>/merge/<other_code>', methods=['POST'])
@other_responses({404: 'Client not found', 400: 'Invalid merge', 500: 'Merge failed'})
def merge_clients(customer_code, other_code):
    """
    Merge one client into another.
    
    POST to /clients/<target_code>/merge/<source_code>
    - Moves all policies, events, and todos from source to target
    - Deletes the source client
    - Logs the merge in audit trail
    
    Query Parameters:
    - dry_run=true: Preview the merge without executing
    
    Request Body (optional):
    - dry_run: boolean - Same as query param
    
    Returns:
    - Preview if dry_run=true
    - Merge result if executed
    """
    target = models.Client.query.get_or_404(customer_code)
    other = models.Client.query.get_or_404(other_code)
    
    # Check for dry_run flag
    dry_run = False
    if request.args.get('dry_run') in ('1', 'true', 'True'):
        dry_run = True
    
    try:
        data = request.get_json(silent=True) or {}
        if isinstance(data, dict) and data.get('dry_run'):
            dry_run = True
    except Exception:
        pass
    
    # Prepare affected records
    policies = models.Policy.query.filter_by(client_customer_code=other.customer_code).all()
    policy_ids = [p.id for p in policies]
    
    events = models.PolicyEvent.query.filter_by(client_customer_code=other.customer_code).all()
    event_ids = [e.id for e in events]
    
    todos = models.TodoItem.query.filter_by(client_customer_code=other.customer_code).all()
    todo_ids = [t.id for t in todos]
    
    preview = {
        'target_customer_code': target.customer_code,
        'target_name': target.name,
        'other_customer_code': other.customer_code,
        'other_name': other.name,
        'policies_count': len(policy_ids),
        'policy_ids_sample': policy_ids[:20],
        'events_count': len(event_ids),
        'event_ids_sample': event_ids[:50],
        'todos_count': len(todo_ids),
        'todo_ids_sample': todo_ids[:20],
    }
    
    # If dry_run, return preview without modifying DB
    if dry_run:
        return jsonify({'dry_run': True, 'preview': preview})
    
    # Execute the merge
    try:
        # Use bulk SQL UPDATE for better performance
        # Update policies
        if policy_ids:
            db.session.execute(
                db.update(models.Policy).
                where(models.Policy.id.in_(policy_ids)).
                values(client_customer_code=target.customer_code)
            )
        
        # Update events
        if event_ids:
            db.session.execute(
                db.update(models.PolicyEvent).
                where(models.PolicyEvent.id.in_(event_ids)).
                values(client_customer_code=target.customer_code)
            )
        
        # Update todos
        if todo_ids:
            db.session.execute(
                db.update(models.TodoItem).
                where(models.TodoItem.id.in_(todo_ids)).
                values(client_customer_code=target.customer_code)
            )
        
        db.session.commit()
        
        # Delete the source client
        db.session.delete(other)
        db.session.commit()
        
        # Log the merge
        log_merge(
            db,
            target_id=target.customer_code,
            merged_id=other.customer_code,
            affected_records={
                'policies': policy_ids,
                'events': event_ids,
                'todos': todo_ids
            },
            note=f"Merged client {other.customer_code} ({other.name}) into {target.customer_code} ({target.name})"
        )
        db.session.commit()
        
        return jsonify({
            'status': 'merged',
            'message': f'Merged client {other.customer_code} into {target.customer_code}',
            'details': preview
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'error': 'Failed to merge',
            'message': str(e),
            'traceback': traceback.format_exc()
        }), 500


def _format_currency(amount):
    """Format amount as currency string."""
    try:
        return f"${float(amount):,.2f}"
    except Exception:
        return "$0.00"


def _serialize_client(client, include_policies=False, include_todos=False, include_events=False):
    """
    Serialize client to dict with optional includes.
    
    Args:
        client: Client model instance
        include_policies: Include related policies
        include_todos: Include related todos
        include_events: Include policy events (requires include_policies=True)
        
    Returns:
        Dictionary representation of client
    """
    data = {
        'customer_code': client.customer_code,
        'name': client.name,
        'customer_type': client.customer_type,
        'first_name': client.first_name,
        'last_name': client.last_name,
        'first_name_2': client.first_name_2,
        'last_name_2': client.last_name_2,
        'company_name': client.company_name,
        'contact': client.contact,
        'phone': client.phone,
        'email': client.email,
        'phones': client.phones,
        'emails': client.emails,
        'address': client.address,
        'address1': client.address1,
        'address2': client.address2,
        'city': client.city,
        'province': client.province,
        'postal_code': client.postal_code,
        'active': client.active,
        'created_at': client.created_at.isoformat() if client.created_at else None,
        'updated_at': client.updated_at.isoformat() if client.updated_at else None,
    }
    
    # Add version for optimistic locking
    add_version_to_dict(client, data)
    
    # Include policies if requested
    if include_policies:
        from sqlalchemy.orm import joinedload
        policies = (
            models.Policy.query
            .options(
                joinedload(models.Policy.line_of_business_rel),
                joinedload(models.Policy.insurance_company_rel)
            )
            .filter_by(client_customer_code=client.customer_code)
            .order_by(models.Policy.policy_number.asc(), models.Policy.start_date.desc())
            .all()
        )
        
        data['policies'] = []
        total_premium = 0.0
        total_commission = 0.0
        
        for policy in policies:
            policy_data = {
                'id': policy.id,
                'policy_number': policy.policy_number,
                'start_date': policy.start_date.isoformat() if policy.start_date else None,
                'expiry_date': policy.expiry_date.isoformat() if policy.expiry_date else None,
                'premium': float(policy.premium or 0),
                'latest_premium': float(policy.latest_premium or 0),
                'commission_rate': float(policy.commission_rate or 0),
                'actual_commission': float(policy.actual_commission or 0) if policy.actual_commission else None,
                'is_active': policy.is_active,
                'line_of_business_id': policy.line_of_business_id,
                'insurance_company_id': policy.insurance_company_id,
                'has_commercial_coverage': policy.has_commercial_coverage,  # Add flag for commercial coverage
            }
            
            # Add line of business name if available
            if policy.line_of_business_rel:
                policy_data['line_of_business'] = policy.line_of_business_rel.name
            
            # Add insurance company name if available
            if policy.insurance_company_rel:
                policy_data['insurance_company'] = policy.insurance_company_rel.name
            
            # Include events if requested or if policies are included
            if include_events or include_policies:
                events = (
                    models.PolicyEvent.query
                    .filter_by(policy_id=policy.id)
                    .order_by(
                        models.PolicyEvent.start_date.asc(),
                        models.PolicyEvent.transaction_date.asc().nullslast(),
                        models.PolicyEvent.id.asc()
                    )
                    .all()
                )
                
                policy_data['events'] = [
                    {
                        'id': e.id,
                        'policy_number': e.policy_number,
                        'transaction_type': e.transaction_type,
                        'start_date': e.start_date.isoformat() if e.start_date else None,
                        'expiry_date': e.expiry_date.isoformat() if e.expiry_date else None,
                        'transaction_date': e.transaction_date.isoformat() if e.transaction_date else None,
                        'premium': float(e.premium or 0),
                        'commission_rate': float(e.commission_rate or 0),
                        'actual_commission': float(e.actual_commission or 0) if e.actual_commission else None,
                        'statement_month': e.statement_month,
                    }
                    for e in events
                ]
            
            # Accumulate totals (only for active policies)
            if policy.is_active:
                total_premium += float(policy.latest_premium or policy.premium or 0)
                total_commission += float(policy.actual_commission or 0) if policy.actual_commission else 0
            
            data['policies'].append(policy_data)
        
        # Add aggregated totals
        data['total_premium'] = round(total_premium, 2)
        data['total_premium_formatted'] = _format_currency(total_premium)
        data['total_commission'] = round(total_commission, 2)
        data['total_commission_formatted'] = _format_currency(total_commission)
    
    # Include todos if requested
    if include_todos:
        todos = (
            models.TodoItem.query
            .filter_by(client_customer_code=client.customer_code)
            .order_by(
                models.TodoItem.follow_up_date.asc().nullslast(),
                models.TodoItem.created_at.desc().nullslast()
            )
            .all()
        )
        
        data['todos'] = [
            {
                'id': t.id,
                'note': t.note,
                'description': t.description,
                'follow_up_date': t.follow_up_date.isoformat() if t.follow_up_date else None,
                'completed': t.completed,
                'completed_at': t.completed_at.isoformat() if t.completed_at else None,
                'priority': t.priority,
                'category': t.category,
                'status': t.status,  # Uses computed property from model
            }
            for t in todos
        ]
    
    return data


@api_bp.route('/clients/<old_customer_code>/change-code', methods=['POST'])
@other_responses({404: 'Client not found', 400: 'Invalid request', 409: 'Customer code already exists'})
def change_customer_code(old_customer_code):
    """
    Change a client's customer code (primary key).
    
    This is a special operation that:
    1. Validates the new customer code doesn't already exist
    2. Updates all foreign key references in related tables (Policy, Document, Todo, ClientDocument)
    3. Updates the client's primary key
    4. Creates an audit log entry
    
    POST to /clients/<old_code>/change-code
    
    Request Body:
    {
        "new_customer_code": "654321"
    }
    
    Returns:
    {
        "message": "Customer code changed successfully",
        "old_code": "123456",
        "new_code": "654321",
        "affected_records": {
            "policies": 5,
            "documents": 10,
            "todos": 3,
            "client_documents": 8
        }
    }
    """
    # Get the existing client
    client = models.Client.query.get_or_404(old_customer_code)
    
    # Get request data
    data = request.get_json() or {}
    new_customer_code = data.get('new_customer_code')
    
    if not new_customer_code:
        return jsonify({'error': 'new_customer_code is required'}), 400
    
    # Validate new customer code format
    if not isinstance(new_customer_code, str) or not new_customer_code.isdigit() or len(new_customer_code) != 6:
        return jsonify({'error': 'new_customer_code must be exactly 6 digits'}), 400
    
    # Check if new code already exists
    if models.Client.query.get(new_customer_code):
        return jsonify({'error': f'Customer code {new_customer_code} already exists'}), 409
    
    # Can't change to the same code
    if old_customer_code == new_customer_code:
        return jsonify({'error': 'New customer code must be different from the old one'}), 400
    
    try:
        affected_records = {
            'policies': 0,
            'documents': 0,
            'todos': 0,
            'client_documents': 0,
            'policy_events': 0
        }
        
        # Step 1: Create a new client with the new customer code FIRST
        # This must happen before we can update foreign keys
        # Step 1: Create a new client with the new customer code FIRST
        # This must happen before we can update foreign keys
        new_client = models.Client(
            customer_code=new_customer_code,
            customer_type=client.customer_type,
            name=client.name,
            first_name=client.first_name,
            last_name=client.last_name,
            first_name_2=client.first_name_2,
            last_name_2=client.last_name_2,
            company_name=client.company_name,
            contact=client.contact,
            phone=client.phone,
            email=client.email,
            phones=client.phones,
            emails=client.emails,
            address=client.address,
            address1=client.address1,
            address2=client.address2,
            city=client.city,
            province=client.province,
            postal_code=client.postal_code,
            active=client.active,
            created_at=client.created_at,
            updated_at=date.today(),
            _version=client._version + 1
        )
        
        # Add and flush the new client to database (but don't commit yet)
        db.session.add(new_client)
        db.session.flush()  # This makes the new client available for FK references
        
        # Step 2: Now update all foreign keys to point to the new client
        # Update Policy foreign keys
        policies = models.Policy.query.filter_by(client_customer_code=old_customer_code).all()
        for policy in policies:
            policy.client_customer_code = new_customer_code
            affected_records['policies'] += 1
        
        # Update Document foreign keys
        documents = models.Document.query.filter_by(client_customer_code=old_customer_code).all()
        for document in documents:
            document.client_customer_code = new_customer_code
            affected_records['documents'] += 1
        
        # Update TodoItem foreign keys
        todos = models.TodoItem.query.filter_by(client_customer_code=old_customer_code).all()
        for todo in todos:
            todo.client_customer_code = new_customer_code
            affected_records['todos'] += 1
        
        # Update ClientDocument foreign keys
        client_documents = models.ClientDocument.query.filter_by(client_customer_code=old_customer_code).all()
        for client_doc in client_documents:
            client_doc.client_customer_code = new_customer_code
            affected_records['client_documents'] += 1
        
        # Update PolicyEvent foreign keys
        policy_events = models.PolicyEvent.query.filter_by(client_customer_code=old_customer_code).all()
        for policy_event in policy_events:
            policy_event.client_customer_code = new_customer_code
            affected_records['policy_events'] += 1
        
        # Step 3: Delete the old client record (all FKs already point to new client)
        db.session.delete(client)
        
        # Commit all changes
        db.session.commit()
        
        # Log the change
        create_audit_log(
            db,
            operation='customer_code_change',
            entity_type='client',
            entity_id=new_customer_code,
            changes={
                'old_customer_code': old_customer_code,
                'new_customer_code': new_customer_code,
                'affected_records': affected_records
            },
            note=f"Changed customer code from {old_customer_code} to {new_customer_code}"
        )
        db.session.commit()
        
        return jsonify({
            'message': 'Customer code changed successfully',
            'old_code': old_customer_code,
            'new_code': new_customer_code,
            'affected_records': affected_records
        }), 200
        
    except Exception as e:
        db.session.rollback()
        traceback.print_exc()
        return jsonify({
            'error': 'Failed to change customer code',
            'message': str(e)
        }), 500
