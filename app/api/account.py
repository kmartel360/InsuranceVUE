"""DEPRECATED(modernization): Superseded by FastAPI router ``app/routers/accounts.py``
and ``app/services/crm/account_crm_service.py`` (Track A Slice A4a).

The legacy ``POST /api/accounts/<customer_code>/policies`` convenience shim has been
relocated to ``app/api/policy_event.py``; this module is unregistered from
``app/api/__init__.py`` and kept temporarily for reference until final Flask removal.
"""

from flask import abort, jsonify, request
import logging
logger = logging.getLogger(__name__)
from apifairy import authenticate, body, response, other_responses
from marshmallow import ValidationError
from werkzeug.exceptions import HTTPException
from app.extensions import db, limiter
from app.utils.pagination import paginate, get_sort_params, apply_sorting
from app.utils.filters import apply_filters
from app.utils.query_optimization import (
    load_commercial_coverage_flags, optimize_client_query,
)
from app.utils.optimistic_locking import (
    check_version, increment_version, VersionMismatchError, add_version_to_dict,
    database_version_conflict, required_version, version_conflict_response,
)
from sqlalchemy.orm.exc import StaleDataError
from app.utils.audit import create_audit_log
from app.auth import token_auth
from . import api_bp
from .schemas import AccountCreateSchema, AccountMergeSchema, AccountSchema
from app.services.merge_service import account_merge_plan, merge_accounts, MergePreviewChanged
import models
import json
from datetime import date
import sqlalchemy as sa
from sqlalchemy.exc import IntegrityError
from app.utils.document_service import DocumentService
from app.auth import get_current_user
from .utils import ApiError, apply_account_visibility, account_in_scope, require_admin

client_schema = AccountSchema(session=db.session)
clients_schema = AccountSchema(many=True)
account_create_schema = AccountCreateSchema()


def _account_fields_to_include(include_policies=False, include_quotes=False, include_edit_fields=False):
    """Shared field list for AccountSchema(only=...) — keeps list/detail views in sync."""
    fields = [
        'customer_code', 'name', 'customer_type', 'contact',
        'primary_phone', 'primary_email', 'phones', 'emails',
        'address1', 'address2', 'city', 'province', 'postal_code',
        'active', 'is_prospect', 'lifecycle_status', 'source', 'prospect_stage',
        'created_at', 'updated_at', 'version'
    ]
    if include_edit_fields:
        fields.extend([
            'notes', 'brokerage_id', 'branch_id', 'writing_user_id',
            'follow_up_date', 'do_not_solicit', 'estimated_annual_premium',
            'converted_from_prospect_id',
            'policy_rewrite_enabled', 'policy_rewrite_available',
            'policy_rewrite_global_enabled',
            'is_test_data',
        ])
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
    include = {
        item.strip().lower()
        for item in (request.args.get('include') or '').split(',')
        if item.strip()
    }
    include_policies = bool({'policies', 'policy'} & include)
    include_events = bool({'events', 'event'} & include)
    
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
        if include_policies:
            load_commercial_coverage_flags([
                term for client in pagination_result.items
                for term in client.policy_terms
            ])
        
        # Serialize with schema - create instance with 'only' parameter
        schema_instance = AccountSchema(
            many=True, only=fields_to_include, include_events=include_events,
        )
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
        if include_policies:
            load_commercial_coverage_flags([
                term for client in clients for term in client.policy_terms
            ])
        schema_instance = AccountSchema(
            many=True, only=fields_to_include, include_events=include_events,
        )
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
    # Parse include parameter
    include_param = {
        item.strip().lower()
        for item in (request.args.get('include') or '').split(',')
        if item.strip()
    }
    include_policies = bool({'policies', 'policy'} & include_param)
    include_events = bool({'events', 'event'} & include_param)
    include_quotes = bool({'quotes', 'quote'} & include_param)

    query = optimize_client_query(
        models.Account.query,
        include_policies=include_policies,
        include_events=include_events,
    )
    
    client = query.filter_by(customer_code=customer_code).first_or_404()
    if not account_in_scope(get_current_user(), client):
        from flask import abort
        abort(404)
    if include_policies:
        load_commercial_coverage_flags(client.policy_terms)
    
    # Build dynamic field list based on includes
    fields_to_include = _account_fields_to_include(
        include_policies=include_policies, include_quotes=include_quotes, include_edit_fields=True,
    )
    
    # Serialize using schema with dynamic field selection - create instance with 'only' parameter
    schema_instance = AccountSchema(
        only=fields_to_include, include_events=include_events,
    )
    return jsonify(schema_instance.dump(client))


@api_bp.route('/accounts/generate-code', methods=['GET'])
@limiter.limit('120 per hour')
def generate_customer_code():
    """Generate a unique 6-digit customer code that doesn't already exist."""
    return jsonify({'success': True, 'data': {'customer_code': models.Account.generate_customer_code()}})


@api_bp.route('/accounts/<customer_code>/policy-rewrite', methods=['PUT'])
@limiter.limit('60 per hour')
def update_account_policy_rewrite_enrollment(customer_code):
    """Enable or disable pilot enrollment for an account; administrators only."""
    admin_error = require_admin()
    if admin_error:
        return admin_error

    from .schemas import AccountPolicyRewriteEnrollmentSchema
    from app.services.policy.rewrite_rollout import (
        is_policy_rewrite_available,
        is_policy_rewrite_globally_enabled,
    )

    try:
        data = AccountPolicyRewriteEnrollmentSchema().load(request.get_json(silent=True) or {})
    except ValidationError as err:
        return jsonify({'error': 'Validation failed', 'details': err.messages}), 422

    account = (
        models.Account.query.filter_by(customer_code=customer_code)
        .with_for_update()
        .first_or_404()
    )

    try:
        check_version(account, data['version'])
        old_value = account.policy_rewrite_enabled
        if data['enabled'] and not old_value and not is_policy_rewrite_globally_enabled(
            lock=True
        ):
            db.session.rollback()
            return jsonify({
                'error': 'Policy rewrite pilot is disabled',
                'message': 'The global pilot switch must be enabled before enrolling accounts.',
            }), 409
        if old_value != data['enabled']:
            account.policy_rewrite_enabled = data['enabled']
            create_audit_log(
                db,
                operation='update',
                entity_type='account',
                entity_id=account.customer_code,
                changes={
                    'policy_rewrite_enabled': {
                        'old': old_value,
                        'new': data['enabled'],
                    }
                },
                note='Policy rewrite pilot enrollment changed.',
            )
            db.session.commit()
        else:
            db.session.rollback()
    except VersionMismatchError as err:
        db.session.rollback()
        return version_conflict_response(err)
    except StaleDataError:
        db.session.rollback()
        return database_version_conflict()
    except Exception:
        db.session.rollback()
        logger.exception("Policy rewrite pilot enrollment update failed")
        return jsonify({
            'error': 'Policy rewrite enrollment update failed',
            'message': 'No changes were saved.',
        }), 500

    return jsonify({
        'success': True,
        'data': {
            'policy_rewrite_enabled': account.policy_rewrite_enabled,
            'policy_rewrite_available': is_policy_rewrite_available(account),
            'policy_rewrite_global_enabled': is_policy_rewrite_globally_enabled(),
            'version': account.version,
        },
    })


@api_bp.route('/accounts', methods=['POST'])
@limiter.limit('60 per hour')
@body(account_create_schema)
@response(client_schema, 201)
@other_responses({400: 'Invalid request data', 409: 'Client already exists', 422: 'Invalid ownership', 500: 'Internal server error'})
def create_client(data):
    """Create a new client"""
    from app.services.account_service import assign_creation_ownership
    from app.services import member_service

    member_commands = data.pop('members', [])
    customer_code = data.get('customer_code')
    if db.session.get(models.Account, customer_code) is not None:
        abort(409, description='Account already exists. Choose a different customer code.')
    client = models.Account(**data)
    try:
        assign_creation_ownership(client, get_current_user())
    except ValidationError as err:
        db.session.rollback()
        raise ApiError(422, {
            'success': False, 'error': 'Validation failed',
            'message': ' '.join(message for messages in err.messages.values() for message in messages),
            'details': err.messages,
        })
    try:
        db.session.add(client)
        db.session.flush()
        create_audit_log(
            db, operation='create', entity_type='account', entity_id=client.customer_code,
            changes={'ownership': {
                'branch_id': client.branch_id, 'brokerage_id': client.brokerage_id,
                'writing_user_id': client.writing_user_id,
            }},
        )
        for index, member_command in enumerate(member_commands):
            member, link = member_service.create_link(
                client.customer_code, member_command, client.version,
            )
            if link is None:
                raise ValidationError({
                    'members': {index: ['This Member is already linked to the new Account.']},
                })
            db.session.flush()
        db.session.commit()
    except ValidationError as err:
        db.session.rollback()
        raise ApiError(422, {
            'success': False, 'error': 'Validation failed',
            'message': 'The Account and its initial Members were not saved.',
            'details': err.messages,
        })
    except IntegrityError as err:
        db.session.rollback()
        constraint = getattr(getattr(err.orig, 'diag', None), 'constraint_name', None)
        if constraint == 'account_pkey':
            abort(409, description='Account already exists. Choose a different customer code.')
        logger.exception("Account creation failed on a database constraint")
        raise
    except Exception:
        db.session.rollback()
        raise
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

    from app.api.schemas import AccountUpdateInputSchema
    from app.services.account_service import validated_ownership_update
    from app.services.member_service import account_source_member, lock_context, validate_account_edit, sync_account
    try:
        expected_version = required_version(request_data)
        data = AccountUpdateInputSchema().load(
            {key: value for key, value in request_data.items() if key != 'version'},
            partial=True, session=db.session,
        )
        lock_context(account_codes=[customer_code])
        check_version(existing_client, expected_version)
        validate_account_edit(existing_client, data)
        ownership = validated_ownership_update(existing_client, data, get_current_user())
        data.update(ownership)
        ownership_changes = {
            key: {'old': getattr(existing_client, key), 'new': value}
            for key, value in ownership.items() if getattr(existing_client, key) != value
        }
    except ValidationError as err:
        db.session.rollback()
        return jsonify({'error': 'Validation failed', 'details': err.messages}), 422
    except VersionMismatchError as err:
        db.session.rollback()
        return version_conflict_response(err)
    except Exception:
        db.session.rollback()
        logger.exception("Account update validation or locking failed")
        return jsonify({'error': 'Account update failed', 'message': 'No changes were saved.'}), 500
    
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
    
    # Validated dictionaries do not mutate the row on partial validation failure.
    try:
        if ownership_changes:
            create_audit_log(
                db, operation='update', entity_type='account', entity_id=customer_code,
                changes=ownership_changes, note='Account ownership assignment.',
            )
        with db.session.no_autoflush:
            had_address_source = account_source_member(existing_client) is not None if 'customer_type' in data else False
            for field, value in data.items():
                setattr(existing_client, field, value)
            if 'customer_type' in data:
                sync_account(existing_client, clear_missing_address=had_address_source)
        db.session.commit()
    except ValidationError as err:
        db.session.rollback()
        return jsonify({'error': 'Validation failed', 'details': err.messages}), 422
    except VersionMismatchError as err:
        db.session.rollback()
        return version_conflict_response(err)
    except StaleDataError:
        return database_version_conflict()
    except Exception:
        db.session.rollback()
        logger.exception("Account update failed")
        return jsonify({'error': 'Account update failed', 'message': 'No changes were saved.'}), 500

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
    body = request.get_json(silent=True) or {}
    from app.services.member_service import lock_context
    try:
        expected_version = required_version(body)
        lock_context(account_codes=[customer_code])
        check_version(client, expected_version)
    except ValidationError as err:
        db.session.rollback()
        return jsonify({'success': False, 'error': 'Validation failed', 'details': err.messages}), 422
    except VersionMismatchError as err:
        db.session.rollback()
        return version_conflict_response(err)
    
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
        db.session.commit()
    except StaleDataError:
        return database_version_conflict()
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
@other_responses({404: 'Client not found', 400: 'Invalid merge', 422: 'Invalid payload', 500: 'Merge failed'})
def merge_clients(customer_code, other_code):
    """Preview or atomically merge every Account reference into the survivor."""
    from flask import abort

    if customer_code == other_code:
        return jsonify({
            'success': False, 'error': 'Invalid merge', 'message': 'Cannot merge an Account with itself.',
        }), 400
    try:
        raw_data = request.get_json() if request.data else {}
        data = AccountMergeSchema().load(raw_data)
    except ValidationError as err:
        return jsonify({'success': False, 'error': 'Validation failed', 'details': err.messages}), 422
    try:
        accounts = models.Account.query.filter(
            models.Account.customer_code.in_([customer_code, other_code]),
        ).order_by(models.Account.customer_code).populate_existing().with_for_update().all()
        by_code = {row.customer_code: row for row in accounts}
        user = get_current_user()
        if len(by_code) != 2 or not all(account_in_scope(user, row) for row in accounts):
            db.session.rollback()
            abort(404)
        target, source = by_code[customer_code], by_code[other_code]
        plan = account_merge_plan(target, source, lock=True)
        if data['dry_run'] or request.args.get('dry_run') in ('1', 'true', 'True'):
            return jsonify({'dry_run': True, 'preview': plan[0]})
        target_version = required_version(raw_data, 'target_version')
        source_version = required_version(raw_data, 'source_version')
        check_version(target, target_version)
        check_version(source, source_version)
        preview = merge_accounts(target, source, plan, data.get('preview_token'))
        db.session.commit()
        return jsonify({
            'status': 'merged',
            'message': f'Merged client {other_code} into {customer_code}',
            'details': preview,
        })
    except MergePreviewChanged as err:
        db.session.rollback()
        return jsonify({'success': False, 'error': 'Merge preview changed', 'message': str(err)}), 400
    except VersionMismatchError as err:
        db.session.rollback()
        return version_conflict_response(err)
    except ValidationError as err:
        db.session.rollback()
        return jsonify({'success': False, 'error': 'Validation failed', 'details': err.messages}), 422
    except HTTPException:
        db.session.rollback()
        raise
    except StaleDataError:
        return database_version_conflict()
    except Exception:
        db.session.rollback()
        logger.exception('Failed to merge Accounts')
        return jsonify({
            'success': False, 'error': 'Merge failed',
            'message': 'The Account merge failed. No merge changes were saved.',
        }), 500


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
    try:
        expected_version = required_version(data)
        client = (
            models.Account.query.filter_by(customer_code=old_customer_code)
            .with_for_update()
            .populate_existing()
            .first_or_404()
        )
        check_version(client, expected_version)
    except ValidationError as err:
        db.session.rollback()
        return jsonify({'success': False, 'error': 'Validation failed', 'details': err.messages}), 422
    except VersionMismatchError as err:
        db.session.rollback()
        return version_conflict_response(err)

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
    Return recorded agent financial history for an Account.

    Only issued terms and confirmed/paid financial transactions contribute.
    Missing recorded amounts are an integrity error, never a gross/zero estimate.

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
    from app.services.policy.confirmation_service import NONFINANCIAL_TYPES

    # Verify client exists
    models.Account.query.filter_by(customer_code=customer_code).first_or_404()

    events = (
        models.PolicyTransaction.query
        .join(models.PolicyTerm, models.PolicyTransaction.policy_id == models.PolicyTerm.id)
        .filter(
            models.PolicyTransaction.client_customer_code == customer_code,
            models.PolicyTransaction.deleted_at == None,
            models.PolicyTerm.issued_at.isnot(None),
            models.PolicyTransaction.status.in_(('confirmed', 'paid')),
            models.PolicyTransaction.transaction_type.notin_(NONFINANCIAL_TYPES),
        )
        .options(
            db.joinedload(models.PolicyTransaction.line_of_business_rel),
            db.joinedload(models.PolicyTransaction.insurance_company_rel),
            db.joinedload(models.PolicyTransaction.policy),
        )
        .order_by(models.PolicyTransaction.transaction_date.desc().nullslast())
        .all()
    )

    incomplete = [
        ev.id for ev in events
        if ev.actual_commission is None or ev.premium is None
    ]
    if incomplete:
        logger.error(
            "Incomplete financial history for Account %s; transaction IDs: %s",
            customer_code, incomplete,
        )
        return jsonify({
            'success': False,
            'error': 'Incomplete financial history',
            'message': (
                'Recorded agent commission or premium is missing for confirmed financial '
                f'transactions: {", ".join(map(str, incomplete))}. '
                'Correct the transaction history before viewing financial totals; '
                'insurer gross commission is not substituted.'
            ),
        }), 422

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
        comm = float(ev.actual_commission)
        prem = float(ev.premium)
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
        entry['total_premium'] += float(ev.premium)
        entry['total_commission'] += float(ev.actual_commission)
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
            'premium': round(float(ev.premium), 2),
            'commission': round(float(ev.actual_commission), 2),
            'statement_month': ev.statement_month,
        })

    lifetime_commission = round(sum(t['commission'] for t in transactions if t['commission'] is not None), 2)
    lifetime_premium = round(sum(t['premium'] for t in transactions if t['premium'] is not None), 2)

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
