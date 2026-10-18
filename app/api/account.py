from flask import jsonify, request
import logging
logger = logging.getLogger(__name__)
from apifairy import authenticate, body, response, other_responses
from marshmallow import ValidationError
from app.extensions import db, limiter
from app.utils.pagination import paginate, get_sort_params, apply_sorting
from app.utils.filters import apply_filters
from app.utils.query_optimization import optimize_client_query
from app.utils.optimistic_locking import check_version, increment_version, VersionMismatchError, add_version_to_dict
from app.utils.audit import create_audit_log, log_merge
from app.auth import token_auth
from . import api_bp
from .schemas import AccountSchema
import models
import json
from datetime import date
import sqlalchemy as sa
from app.utils.document_service import DocumentService
from app.auth import get_current_user
from .utils import apply_account_visibility, account_in_scope

client_schema = AccountSchema()
clients_schema = AccountSchema(many=True)


def _account_fields_to_include(include_policies=False, include_quotes=False):
    """Shared field list for AccountSchema(only=...) — keeps list/detail views in sync."""
    fields = [
        'customer_code', 'name', 'customer_type', 'contact',
        'primary_phone', 'primary_email', 'phones', 'emails',
        'address1', 'address2', 'city', 'province', 'postal_code',
        'active', 'is_prospect', 'lifecycle_status', 'source', 'prospect_stage',
        'created_at', 'updated_at', 'version'
    ]
    if include_policies:
        fields.append('policies')
        fields.extend(['total_premium', 'total_premium_formatted',
                       'total_commission', 'total_commission_formatted'])
    if include_quotes:
        fields.append('quotes')
    return fields


@api_bp.route('/accounts', methods=['GET'])
@other_responses({500: 'Internal server error'})
@limiter.limit('300 per hour')
def get_clients():
    """
    
    Query Parameters:
    - page: Page number for pagination
    - limit: Items per page (max 500, default 50)
    - sort: Sort field (name, customer_code, created_at, updated_at)
    - order: Sort order (asc, desc)
    - include: Comma-separated includes (policies, events)
    - filter[field_operator]=value: Advanced filtering
    
    Examples:
    - /clients?page=1&limit=20&sort=name&order=asc
    - /clients?include=policies
    - /clients?filter[active_eq]=true&filter[province_eq]=ON
    - /clients?filter[customer_type_eq]=personal&filter[city_contains]=Toronto
    """
    # Check if pagination is requested
    use_pagination = request.args.get('page') is not None or request.args.get('limit') is not None
    
    # Parse include parameter
    include = (request.args.get('include') or '').lower()
    include_policies = 'policies' in include or 'policy' in include
    include_events = 'events' in include or 'event' in include
    
    # Get sort parameters
    sort_field, sort_order = get_sort_params(
        allowed_fields=['name', 'customer_code', 'created_at', 'updated_at', 'customer_type', 'province', 'city'],
        default_sort='name',
        default_order='asc'
    )
    
    # Build query with optimization
    clients_q = apply_account_visibility(models.Account.query, get_current_user())
    
    if include_policies:
        clients_q = optimize_client_query(clients_q, include_policies=True, include_events=include_events)
    
    # Apply filters
    clients_q = apply_filters(
        clients_q,
        models.Account,
        allowed_fields=['name', 'customer_code', 'active', 
                        'province', 'city', 'customer_type', 'created_at', 'updated_at',
                        'postal_code']
    )
    
    # Default to active-only unless the caller explicitly filtered on 'active'
    # (deactivated accounts are soft-deleted, not removed — see delete_client()).
    if 'filter[active]' not in request.args:
        clients_q = clients_q.filter(models.Account.active == True)
    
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
            expiring_policies = db.session.query(models.PolicyTerm.client_customer_code).filter(
                and_(
                    models.PolicyTerm.expiry_date.isnot(None),
                    models.PolicyTerm.expiry_date >= today,
                    models.PolicyTerm.expiry_date <= cutoff_date
                )
            ).distinct().subquery()
            
            clients_q = clients_q.filter(models.Account.customer_code.in_(db.session.query(expiring_policies)))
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
                models.PolicyTerm.client_customer_code,
                func.sum(
                    case(
                        (models.PolicyTerm.latest_premium.isnot(None), models.PolicyTerm.latest_premium),
                        else_=func.coalesce(models.PolicyTerm.premium, 0)
                    )
                ).label('total_premium')
            ).group_by(models.PolicyTerm.client_customer_code).subquery()
            
            clients_q = clients_q.join(
                premium_subquery,
                models.Account.customer_code == premium_subquery.c.client_customer_code
            ).filter(premium_subquery.c.total_premium >= min_premium)
        except (ValueError, TypeError):
            pass
    
    # Custom filter: missing_auto_or_home (has auto but no home, or home but no auto)
    if request.args.get('filter[missing_auto_or_home]') == 'true':
        # Resolve LOB IDs by name so we never rely on hardcoded integer PKs
        auto_lob_ids = db.session.query(models.LineOfBusiness.id).filter(
            func.lower(models.LineOfBusiness.name).in_(
                ['auto', 'automobile', 'personal auto']
            )
        )
        home_lob_ids = db.session.query(models.LineOfBusiness.id).filter(
            func.lower(models.LineOfBusiness.name).in_(
                ['home', 'homeowners', 'tenant', 'condo']
            )
        )

        has_auto = db.session.query(models.PolicyTerm.client_customer_code).filter(
            models.PolicyTerm.line_of_business_id.in_(auto_lob_ids)
        ).distinct().subquery()

        has_home = db.session.query(models.PolicyTerm.client_customer_code).filter(
            models.PolicyTerm.line_of_business_id.in_(home_lob_ids)
        ).distinct().subquery()
        
        # Filter: (has auto AND not has home) OR (has home AND not has auto)
        clients_q = clients_q.filter(
            or_(
                and_(
                    models.Account.customer_code.in_(db.session.query(has_auto)),
                    ~models.Account.customer_code.in_(db.session.query(has_home))
                ),
                and_(
                    models.Account.customer_code.in_(db.session.query(has_home)),
                    ~models.Account.customer_code.in_(db.session.query(has_auto))
                )
            )
        )
    
    # Apply sorting
    clients_q = apply_sorting(clients_q, models.Account, sort_field, sort_order)
    
    # Build dynamic field list based on includes
    fields_to_include = _account_fields_to_include(include_policies=include_policies)
    
    if use_pagination:
        # Paginated response
        pagination_result = paginate(clients_q)
        
        # Serialize with schema - create instance with 'only' parameter
        schema_instance = AccountSchema(many=True, only=fields_to_include)
        result = schema_instance.dump(pagination_result.items)
        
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
        schema_instance = AccountSchema(many=True, only=fields_to_include)
        result = schema_instance.dump(clients)
        return jsonify({'data': result, 'total': len(result)})


@api_bp.route('/accounts/search', methods=['GET'])
@limiter.limit('120 per hour')
def search_clients():
    """
        Quick search for clients (typeahead/search results).

        Auth:
        - Requires a valid JWT Bearer token (this is an `/api/*` endpoint and is not public).

        Query Parameters:
        - q (string, required): Search query string. If blank or < 2 chars, returns `[]`.
        - limit (int, optional): Max results to return (default 10, max 50).

        Search Behavior (case-insensitive partial matches):
        - Clients by: name, customer code, phone, email
        - Clients by policy number: joins policies and matches policy_number

        Response:
        - 200 OK
        - JSON array of lightweight result objects:
            {
                "customer_code": "436718",
                "name": "Kevin Martel",
                "phone": "555-1234",
                "city": "Toronto",
                "province": "ON",
                "matching_policy": "ABC123" | null
            }

        Examples:
        - /clients/search?q=john
        - /clients/search?q=555-1234&limit=5
        - /clients/search?q=ABC123
    """
    query = request.args.get('q', '').strip()
    limit = min(int(request.args.get('limit', 10)), 50)
    
    if not query or len(query) < 2:
        return jsonify([])
    
    current_user = get_current_user()
    search_term = f"%{query}%"
    # Deactivated accounts are soft-deleted (active=False) and excluded by default.
    include_inactive = request.args.get('include_inactive', '').lower() in ('1', 'true')
    
    # Search by client name, customer code, phone, or email
    # Note: We select specific columns (excluding JSON fields) to avoid PostgreSQL UNION issues with JSON types
    # Digit-normalised phone search: strip separators so "5194444444" matches "519-444-4444"
    import re as _re
    digits_only = _re.sub(r'\D', '', query)
    normalized_phone = sa.func.replace(
        sa.func.replace(
            sa.func.replace(
                sa.func.replace(sa.cast(models.Account.phones, sa.Text), '-', ''),
            ' ', ''),
        '(', ''),
    ')', '')

    clients_q = db.session.query(
        models.Account.customer_code,
        models.Account.customer_type,
        models.Account.name,
        models.Account.contact,
        models.Account.address1,
        models.Account.address2,
        models.Account.city,
        models.Account.province,
        models.Account.postal_code,
        models.Account.active,
        models.Account.created_at,
        models.Account.updated_at,
        models.Account._version
    ).filter(
        db.or_(
            models.Account.name.ilike(search_term),
            models.Account.customer_code.ilike(search_term),
            # JSON fields (phones/emails) - cast to text for broad substring match
            sa.cast(models.Account.phones, sa.Text).ilike(search_term),
            sa.cast(models.Account.emails, sa.Text).ilike(search_term),
            # Digit-normalised phone: allows "5194444444" to match "519-444-4444"
            *([normalized_phone.ilike(f'%{digits_only}%')] if len(digits_only) >= 4 else []),
        )
    )
    if not include_inactive:
        clients_q = clients_q.filter(models.Account.active == True)
    clients_q = apply_account_visibility(clients_q, current_user)
    
    # Also search by policy number
    policy_clients = db.session.query(
        models.Account.customer_code,
        models.Account.customer_type,
        models.Account.name,
        models.Account.contact,
        models.Account.address1,
        models.Account.address2,
        models.Account.city,
        models.Account.province,
        models.Account.postal_code,
        models.Account.active,
        models.Account.created_at,
        models.Account.updated_at,
        models.Account._version
    ).join(models.PolicyTerm).filter(
        models.PolicyTerm.policy_number.ilike(search_term)
    ).distinct()
    if not include_inactive:
        policy_clients = policy_clients.filter(models.Account.active == True)
    policy_clients = apply_account_visibility(policy_clients, current_user)
    
    # Combine results - get customer codes from union, then fetch full client objects
    combined_query = clients_q.union(policy_clients).limit(limit)
    
    # Extract customer codes from the result tuples
    result_tuples = combined_query.all()
    customer_codes = [row[0] for row in result_tuples]  # First column is customer_code
    
    # Now fetch full client objects (including JSON fields) using the customer codes
    all_clients = models.Account.query.filter(models.Account.customer_code.in_(customer_codes)).all()
    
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
            'customer_type': client.customer_type,
            'name': client.name,
            'email': client.primary_email,
            'phone': client.primary_phone,
            'city': client.city,
            'province': client.province,
            'matching_policy': matching_policy
        })
    
    return jsonify(results)


@api_bp.route('/accounts/<customer_code>', methods=['GET'])
@limiter.limit('300 per hour')
@other_responses({404: 'Client not found', 500: 'Internal server error'})
def get_client(customer_code):
    """
    Get a client by customer code with optional includes.
    
    Query Parameters:
    - include: Comma-separated includes (policies, events, quotes)
    
    Examples:
    - /clients/123456
    - /clients/123456?include=policies
    - /clients/123456?include=policies,events
    - /clients/123456?include=quotes
    """
    from sqlalchemy.orm import joinedload
    
    # Parse include parameter
    include_param = (request.args.get('include') or '').lower()
    include_policies = 'policies' in include_param or 'policy' in include_param
    include_events = 'events' in include_param or 'event' in include_param
    include_quotes = 'quotes' in include_param or 'quote' in include_param
    
    # Build query with eager loading for requested includes
    # Note: AccountSchema's "policies" field actually serializes Account.policy_terms
    # (see schemas.py), not Account.policies (the separate Policy anchor model) — the
    # eager-load path must match that relationship.
    query = models.Account.query
    if include_policies:
        query = query.options(
            joinedload(models.Account.policy_terms)
            .joinedload(models.PolicyTerm.line_of_business_rel),
            joinedload(models.Account.policy_terms)
            .joinedload(models.PolicyTerm.insurance_company_rel)
        )
        if include_events:
            query = query.options(
                joinedload(models.Account.policy_terms)
                .joinedload(models.PolicyTerm.transactions)
            )
    
    client = query.filter_by(customer_code=customer_code).first_or_404()
    if not account_in_scope(get_current_user(), client):
        from flask import abort
        abort(404)
    
    # Build dynamic field list based on includes
    fields_to_include = _account_fields_to_include(include_policies=include_policies, include_quotes=include_quotes)
    
    # Serialize using schema with dynamic field selection - create instance with 'only' parameter
    schema_instance = AccountSchema(only=fields_to_include)
    return jsonify(schema_instance.dump(client))


@api_bp.route('/accounts/generate-code', methods=['GET'])
@limiter.limit('120 per hour')
def generate_customer_code():
    """Generate a unique 6-digit customer code that doesn't already exist."""
    return jsonify({'success': True, 'data': {'customer_code': models.Account.generate_customer_code()}})


@api_bp.route('/accounts', methods=['POST'])
@limiter.limit('60 per hour')
@body(client_schema)
@response(client_schema, 201)
@other_responses({400: 'Invalid request data', 409: 'Client already exists', 500: 'Internal server error'})
def create_client(client):
    """Create a new client"""
    db.session.add(client)
    db.session.commit()
    return client


@api_bp.route('/accounts/<customer_code>', methods=['PUT'])
@limiter.limit('120 per hour')
@other_responses({400: 'Invalid request data', 404: 'Client not found', 409: 'Version conflict', 500: 'Internal server error'})
def update_client(customer_code):
    """
    Update a client with optimistic locking support.
    
    Include 'version' in request body for optimistic locking.
    Returns 409 Conflict if version mismatch.
    """
    existing_client = models.Account.query.get_or_404(customer_code)
    if not account_in_scope(get_current_user(), existing_client):
        from flask import abort
        abort(404)
    
    # Get and validate request data using the schema
    request_data = request.get_json() or {}
    if not request_data:
        return jsonify({'error': 'No data provided'}), 400
    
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
    
    # Capture old name before update for potential directory rename
    old_name = existing_client.name

    # Track changes for audit (capture old values before update)
    changes = {}
    for field in ['customer_type', 'name', 'contact',
                  'phones', 'emails',
                  'address1', 'address2', 'city', 'province',
                  'postal_code', 'active']:
        if field in request_data:
            old_value = getattr(existing_client, field)
            new_value = request_data[field]
            
            # Track changes (special handling for JSON fields)
            if field in ['phones', 'emails'] or old_value != new_value:
                changes[field] = {'old': old_value, 'new': new_value}
    
    # Use Marshmallow to update the client instance
    try:
        client_schema.load(request_data, instance=existing_client, partial=True, session=db.session)
    except ValidationError as err:
        return jsonify({'error': 'Validation failed', 'details': err.messages}), 422
    
    # Increment version
    increment_version(existing_client)
    
    db.session.commit()

    # If the name changed, rename the client document directory on disk
    new_name = existing_client.name
    if 'name' in changes and old_name != new_name:
        client_docs_base = DocumentService._get_upload_dir()
        if client_docs_base.exists():
            old_sanitized = DocumentService.sanitize_client_name(old_name)
            new_sanitized = DocumentService.sanitize_client_name(new_name)
            old_dir_name = f"{old_sanitized}_{customer_code}"
            new_dir_name = f"{new_sanitized}_{customer_code}"
            old_dir = client_docs_base / old_dir_name
            new_dir = client_docs_base / new_dir_name
            if old_dir.exists() and not new_dir.exists():
                old_dir.rename(new_dir)
                # Update Document.file_path records so existing documents remain
                # accessible after the directory rename.
                from models import Document as _Doc
                for doc in _Doc.query.filter_by(client_customer_code=customer_code).all():
                    normalized = doc.file_path.replace('\\', '/')
                    if f'/{old_dir_name}/' in normalized:
                        doc.file_path = normalized.replace(
                            f'/{old_dir_name}/', f'/{new_dir_name}/', 1
                        )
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


@api_bp.route('/accounts/<customer_code>', methods=['DELETE'])
@limiter.limit('30 per hour')
@other_responses({404: 'Client not found', 500: 'Internal server error'})
def delete_client(customer_code):
    """Deactivate a client (soft delete — sets active=False; does not remove any data)"""
    client = models.Account.query.get_or_404(customer_code)
    if not account_in_scope(get_current_user(), client):
        from flask import abort
        abort(404)
    
    # Log the deactivation
    create_audit_log(
        db,
        operation='deactivate',
        entity_type='client',
        entity_id=customer_code,
        note=f"Deactivated client: {client.name}"
    )
    
    try:
        client.active = False
        increment_version(client)
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'An unexpected error occurred'}), 500
    
    return '', 204


@api_bp.route('/accounts/<customer_code>/policies', methods=['POST'])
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
    client = models.Account.query.get_or_404(customer_code)
    if not account_in_scope(get_current_user(), client):
        from flask import abort
        abort(404)
    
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


@api_bp.route('/accounts/<customer_code>/merge/<other_code>', methods=['POST'])
@other_responses({404: 'Client not found', 400: 'Invalid merge', 500: 'Merge failed'})
def merge_clients(customer_code, other_code):
    """
    Merge one client into another.
    
    POST to /clients/<target_code>/merge/<source_code>
    - Moves all policies, events, activities, and member/contact links from source to target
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
    target = models.Account.query.get_or_404(customer_code)
    other = models.Account.query.get_or_404(other_code)
    _current_user = get_current_user()
    if not (account_in_scope(_current_user, target) and account_in_scope(_current_user, other)):
        from flask import abort
        abort(404)
    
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
    policies = models.PolicyTerm.query.filter_by(client_customer_code=other.customer_code).all()
    policy_ids = [p.id for p in policies]
    
    events = models.PolicyTransaction.query.filter_by(client_customer_code=other.customer_code).all()
    event_ids = [e.id for e in events]
    
    activities = models.ClientActivity.query.filter_by(client_customer_code=other.customer_code).all()
    activity_ids = [a.id for a in activities]
    
    # AccountMemberLink rows for the source account. A link is only "moved"
    # if the target doesn't already have an active link to the same member —
    # ux_account_member_links_active forbids two active (customer_code, member_id)
    # rows, so a link that would collide is dropped instead (the member stays
    # linked to the merged account via the target's own existing link).
    member_links = models.AccountMemberLink.query.filter_by(customer_code=other.customer_code).all()
    target_active_member_ids = {
        link.member_id for link in models.AccountMemberLink.query.filter_by(
            customer_code=target.customer_code, end_date=None
        ).all()
    }
    member_link_ids_moved = []
    member_link_ids_duplicate = []
    for link in member_links:
        if link.end_date is None and link.member_id in target_active_member_ids:
            member_link_ids_duplicate.append(link.id)
        else:
            member_link_ids_moved.append(link.id)
    
    preview = {
        'target_customer_code': target.customer_code,
        'target_name': target.name,
        'other_customer_code': other.customer_code,
        'other_name': other.name,
        'policies_count': len(policy_ids),
        'policy_ids_sample': policy_ids[:20],
        'events_count': len(event_ids),
        'event_ids_sample': event_ids[:50],
        'activities_count': len(activity_ids),
        'activity_ids_sample': activity_ids[:20],
        'member_links_count': len(member_links),
        'member_links_moved_count': len(member_link_ids_moved),
        'member_links_duplicate_count': len(member_link_ids_duplicate),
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
                db.update(models.PolicyTerm).
                where(models.PolicyTerm.id.in_(policy_ids)).
                values(client_customer_code=target.customer_code)
            )
        
        # Update events
        if event_ids:
            db.session.execute(
                db.update(models.PolicyTransaction).
                where(models.PolicyTransaction.id.in_(event_ids)).
                values(client_customer_code=target.customer_code)
            )
        
        # Update activities
        if activity_ids:
            db.session.execute(
                db.update(models.ClientActivity).
                where(models.ClientActivity.id.in_(activity_ids)).
                values(client_customer_code=target.customer_code)
            )
        
        # Re-point AccountMemberLink rows that don't collide with a link the
        # target already has; duplicates are left pointing at the source and
        # are cascade-deleted when it's removed below (the member stays
        # linked via the target's existing active link).
        if member_link_ids_moved:
            db.session.execute(
                db.update(models.AccountMemberLink).
                where(models.AccountMemberLink.id.in_(member_link_ids_moved)).
                values(customer_code=target.customer_code)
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
                'activities': activity_ids,
                'member_links_moved': member_link_ids_moved,
                'member_links_duplicate': member_link_ids_duplicate,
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
        logger.exception('Failed to merge clients')
        return jsonify({'error': 'An unexpected error occurred'}), 500


@api_bp.route('/accounts/<old_customer_code>/change-code', methods=['POST'])
@other_responses({404: 'Client not found', 400: 'Invalid request', 409: 'Customer code already exists'})
def change_customer_code(old_customer_code):
    """
    Change a client's customer code (primary key).
    
    This is a special operation that:
    1. Validates the new customer code doesn't already exist
    2. Updates all foreign key references in related tables (Policy, Document, ClientDocument, PolicyTransaction, ClientActivity)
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
            "client_documents": 8,
            "policy_events": 2,
            "activities": 15
        }
    }
    """
    from .utils import require_admin
    err = require_admin()
    if err:
        return err

    # Get the existing client
    client = models.Account.query.get_or_404(old_customer_code)
    
    # Get request data
    data = request.get_json() or {}
    new_customer_code = data.get('new_customer_code')
    
    if not new_customer_code:
        return jsonify({'error': 'new_customer_code is required'}), 400
    
    # Validate new customer code format
    if not isinstance(new_customer_code, str) or not new_customer_code.isdigit() or len(new_customer_code) != 6:
        return jsonify({'error': 'new_customer_code must be exactly 6 digits'}), 400
    
    # Check if new code already exists
    if models.Account.query.get(new_customer_code):
        return jsonify({'error': f'Customer code {new_customer_code} already exists'}), 409
    
    # Can't change to the same code
    if old_customer_code == new_customer_code:
        return jsonify({'error': 'New customer code must be different from the old one'}), 400
    
    try:
        affected_records = {
            'policies': 0,
            'documents': 0,
            'client_documents': 0,
            'policy_events': 0,
            'activities': 0
        }
        
        # Step 1: Create a new client with the new customer code FIRST
        # This must happen before we can update foreign keys
        # Use schema to serialize existing client data
        client_data = client_schema.dump(client)
        
        # Remove dump_only and computed fields that can't be loaded
        fields_to_remove = [
            'version', 'primary_phone', 'primary_email', 'created_at', 'updated_at',
            'policies', 'total_premium', 'total_premium_formatted',
            'total_commission', 'total_commission_formatted',
            'account_members', 'client_contacts',
        ]
        for field in fields_to_remove:
            client_data.pop(field, None)
        
        # Ensure phones and emails have default values if null
        if client_data.get('phones') is None:
            client_data['phones'] = []
        if client_data.get('emails') is None:
            client_data['emails'] = []
        
        # Update the customer code
        client_data['customer_code'] = new_customer_code
        
        # Create new client using schema
        new_client = client_schema.load(client_data, session=db.session)
        new_client.created_at = client.created_at  # Preserve original creation date
        new_client.updated_at = date.today()  # Update the modification date
        new_client._version = client._version + 1  # Increment version
        
        # Add and flush the new client to database (but don't commit yet)
        db.session.add(new_client)
        db.session.flush()  # This makes the new client available for FK references
        
        # Step 2: Now update all foreign keys to point to the new client
        # Update Policy foreign keys
        policies = models.PolicyTerm.query.filter_by(client_customer_code=old_customer_code).all()
        for policy in policies:
            policy.client_customer_code = new_customer_code
            affected_records['policies'] += 1
        
        # Update Document foreign keys
        documents = models.Document.query.filter_by(client_customer_code=old_customer_code).all()
        for document in documents:
            document.client_customer_code = new_customer_code
            affected_records['documents'] += 1
        
        # Update ClientDocument foreign keys
        client_documents = models.ClientDocument.query.filter_by(client_customer_code=old_customer_code).all()
        for client_doc in client_documents:
            client_doc.client_customer_code = new_customer_code
            affected_records['client_documents'] += 1
        
        # Update PolicyTransaction foreign keys
        policy_events = models.PolicyTransaction.query.filter_by(client_customer_code=old_customer_code).all()
        for policy_event in policy_events:
            policy_event.client_customer_code = new_customer_code
            affected_records['policy_events'] += 1
        
        # Update ClientActivity foreign keys
        activities = models.ClientActivity.query.filter_by(client_customer_code=old_customer_code).all()
        for activity in activities:
            activity.client_customer_code = new_customer_code
            affected_records['activities'] += 1
        
        # Update AccountMemberLink foreign keys — this IS the authoritative
        # account/member association now. AccountMemberLink.customer_code has
        # ondelete='CASCADE' — if not re-pointed, all links (and the Contacts
        # list built from them) are wiped when the old client row is deleted.
        account_member_links = models.AccountMemberLink.query.filter_by(customer_code=old_customer_code).all()
        for link in account_member_links:
            link.customer_code = new_customer_code

        # Step 3: Flush all FK updates to DB, then delete the old client via raw SQL.
        # We must NOT use db.session.delete(client) here because SQLAlchemy's ORM
        # relationship management will try to SET NULL on all child FKs that are
        # nullable=False (Policy, etc.), causing a constraint
        # violation. Instead: flush the updates, expunge the old client from the
        # identity map, then delete with a raw statement so the ORM never touches
        # the relationship collections.
        db.session.flush()  # write all FK re-assignments to DB
        db.session.expunge(client)  # remove old client from identity map
        db.session.execute(
            sa.delete(models.Account).where(models.Account.customer_code == old_customer_code)
        )

        # Step 4: Rename client document directories on disk.
        dirs_renamed = DocumentService.rename_client_directory(
            old_customer_code, new_customer_code, client_name=client.name
        )
        affected_records['directories_renamed'] = dirs_renamed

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
        logger.exception('Failed to change customer code')
        return jsonify({'error': 'An unexpected error occurred'}), 500


# ── Client Financials ────────────────────────────────────────────────────────

@api_bp.route('/accounts/<customer_code>/financials', methods=['GET'])
def get_client_financials(customer_code):
    """
    Return financial history for a client.

    Response:
    {
      "success": true,
      "data": {
        "yearly_summary": [{"year": 2025, "new_biz_commission": 0.0, "renewal_commission": 0.0, "total_commission": 0.0, "total_premium": 0.0}],
        "policy_summary": [{"policy_number": "...", "line_of_business": "...", "insurance_company": "...", "total_premium": 0.0, "total_commission": 0.0, "first_date": "...", "last_date": "..."}],
        "transactions": [{"date": "...", "policy_number": "...", "type": "...", "lob": "...", "insurer": "...", "premium": 0.0, "commission": 0.0, "statement_month": "..."}],
        "lifetime_commission": 0.0,
        "lifetime_premium": 0.0
      }
    }
    """
    from sqlalchemy import func, case, Integer
    from decimal import Decimal

    # Verify client exists
    models.Account.query.filter_by(customer_code=customer_code).first_or_404()

    events = (
        models.PolicyTransaction.query
        .filter(
            models.PolicyTransaction.client_customer_code == customer_code,
            models.PolicyTransaction.deleted_at == None,
        )
        .options(
            db.joinedload(models.PolicyTransaction.line_of_business_rel),
            db.joinedload(models.PolicyTransaction.insurance_company_rel),
            db.joinedload(models.PolicyTransaction.policy),
        )
        .order_by(models.PolicyTransaction.transaction_date.desc().nullslast())
        .all()
    )

    # ── Year-by-year aggregation ─────────────────────────────────────────────
    yearly: dict[int, dict] = {}
    for ev in events:
        ref_date = ev.transaction_date or ev.start_date
        if ref_date is None:
            continue
        yr = ref_date.year
        if yr not in yearly:
            yearly[yr] = {'year': yr, 'new_biz_commission': 0.0, 'renewal_commission': 0.0,
                          'total_commission': 0.0, 'total_premium': 0.0}
        comm = float(ev.actual_commission or ev.commission_amount() or 0)
        prem = float(ev.premium or 0)
        yearly[yr]['total_commission'] += comm
        yearly[yr]['total_premium'] += prem
        tt = (ev.transaction_type or '').upper()
        if tt == 'RWL':
            yearly[yr]['renewal_commission'] += comm
        elif tt == 'NBS':
            yearly[yr]['new_biz_commission'] += comm
        else:
            # Non-NBS/RWL events (endorsements, reinstatements, cancellations, etc.)
            # attribute to whichever bucket matches the policy's own origin term,
            # same fallback used by CommissionCalculator for origin-type resolution.
            policy = ev.policy
            origin = (policy.term_type if policy else None) or ('RWL' if policy and policy.is_renewal else 'NBS')
            if origin == 'RWL':
                yearly[yr]['renewal_commission'] += comm
            else:
                yearly[yr]['new_biz_commission'] += comm

    for yr in yearly.values():
        for k in ('new_biz_commission', 'renewal_commission', 'total_commission', 'total_premium'):
            yr[k] = round(yr[k], 2)

    yearly_list = sorted(yearly.values(), key=lambda x: x['year'], reverse=True)

    # ── Per-policy summary ───────────────────────────────────────────────────
    policy_map: dict[str, dict] = {}
    for ev in events:
        pnum = ev.policy_number or ''
        if pnum not in policy_map:
            policy_map[pnum] = {
                'policy_number': pnum,
                'line_of_business': ev.line_of_business_rel.name if ev.line_of_business_rel else None,
                'insurance_company': ev.insurance_company_rel.name if ev.insurance_company_rel else None,
                'total_premium': 0.0,
                'total_commission': 0.0,
                'first_date': None,
                'last_date': None,
            }
        entry = policy_map[pnum]
        entry['total_premium'] += float(ev.premium or 0)
        entry['total_commission'] += float(ev.actual_commission or ev.commission_amount() or 0)
        ref_date = str(ev.transaction_date or ev.start_date or '')
        if ref_date:
            if entry['first_date'] is None or ref_date < entry['first_date']:
                entry['first_date'] = ref_date
            if entry['last_date'] is None or ref_date > entry['last_date']:
                entry['last_date'] = ref_date

    for p in policy_map.values():
        p['total_premium'] = round(p['total_premium'], 2)
        p['total_commission'] = round(p['total_commission'], 2)

    policy_list = sorted(policy_map.values(), key=lambda x: x['total_commission'], reverse=True)

    # ── Transaction list ─────────────────────────────────────────────────────
    transactions = []
    for ev in events:
        transactions.append({
            'id': ev.id,
            'date': str(ev.transaction_date or ev.start_date or ''),
            'policy_number': ev.policy_number,
            'type': ev.transaction_type,
            'lob': ev.line_of_business_rel.name if ev.line_of_business_rel else None,
            'insurer': ev.insurance_company_rel.name if ev.insurance_company_rel else None,
            'premium': round(float(ev.premium or 0), 2),
            'commission': round(float(ev.actual_commission or ev.commission_amount() or 0), 2),
            'statement_month': ev.statement_month,
        })

    lifetime_commission = round(sum(t['commission'] for t in transactions), 2)
    lifetime_premium = round(sum(t['premium'] for t in transactions), 2)

    return jsonify({
        'success': True,
        'data': {
            'yearly_summary': yearly_list,
            'policy_summary': policy_list,
            'transactions': transactions,
            'lifetime_commission': lifetime_commission,
            'lifetime_premium': lifetime_premium,
        }
    })
