import logging
from flask import jsonify, request
from apifairy import authenticate, body, response, other_responses
from app.extensions import db
from app.utils.pagination import paginate, get_sort_params, apply_sorting
from app.utils.filters import apply_filters
from app.utils.query_optimization import optimize_policy_query
from app.utils.optimistic_locking import check_version, increment_version, VersionMismatchError
from app.utils.document_service import DocumentService
from app.auth import get_current_user
from models import UserCommissionAgreement
from . import api_bp
from .schemas import PolicySchema, PolicyActionSchema
from marshmallow import ValidationError
import models
from datetime import datetime, date
from decimal import Decimal

policy_schema = PolicySchema()
policies_schema = PolicySchema(many=True)
policy_action_schema = PolicyActionSchema()
logger = logging.getLogger(__name__)


@api_bp.route('/policies', methods=['GET'])
@other_responses({500: 'Internal server error'})
def get_policies():
    """
    Get all policies with optional pagination, filtering, sorting, and includes.
    
    Query Parameters:
    - customer_code: Filter by client customer code (simple format)
    - page: Page number for pagination
    - limit: Items per page (max 500, default 50)
    - sort: Sort field (policy_number, start_date, expiry_date, created_at)
    - order: Sort order (asc, desc)
    - include: Comma-separated includes (client, events)
    - filter[field_operator]=value: Advanced filtering
    
    Examples:
    - /policies?customer_code=123456
    - /policies?filter[client_customer_code_eq]=123456
    - /policies?filter[is_active_eq]=true&sort=expiry_date&order=asc
    - /policies?include=client,events&page=1&limit=20
    """
    use_pagination = request.args.get('page') is not None or request.args.get('limit') is not None
    
    # Parse includes
    include = (request.args.get('include') or '').lower()
    include_client = 'client' in include
    include_events = 'events' in include or 'event' in include
    
    # Get sort parameters
    sort_field, sort_order = get_sort_params(
        allowed_fields=['policy_number', 'start_date', 'expiry_date', 'created_at', 'premium'],
        default_sort='policy_number',
        default_order='asc'
    )
    
    # Build query with optimization
    policies_q = models.Policy.query
    policies_q = optimize_policy_query(policies_q, include_events=include_events, include_client=include_client)
    
    # Support simple customer_code parameter for backward compatibility
    customer_code = request.args.get('customer_code')
    if customer_code:
        policies_q = policies_q.filter(models.Policy.client_customer_code == customer_code)
    
    # Apply filters
    policies_q = apply_filters(
        policies_q,
        models.Policy,
        allowed_fields=['client_customer_code', 'policy_number', 'line_of_business_id',
                        'start_date', 'expiry_date', 'is_active', 'insurance_company_id',
                        'premium', 'commission_rate', 'statement_month', 'created_at']
    )
    
    # Apply sorting
    policies_q = apply_sorting(policies_q, models.Policy, sort_field, sort_order)
    
    if use_pagination:
        pagination_result = paginate(policies_q)
        # Serialize using schema
        result = policies_schema.dump(pagination_result.items)
        response_data = pagination_result.to_dict()
        response_data['data'] = result
        return jsonify(response_data)
    else:
        policies = policies_q.all()
        return jsonify(policies_schema.dump(policies))


@api_bp.route('/policies/<int:id>', methods=['GET'])
@response(policy_schema)
@other_responses({404: 'Policy not found'})
def get_policy(id):
    """Get a policy by ID"""
    policy = models.Policy.query.get_or_404(id)
    return policy


@api_bp.route('/policies', methods=['POST'])
@body(policy_schema)
@response(policy_schema, 201)
def create_policy(policy):
    """Create a new policy"""
    # Auto-fill branch_id / writing_user_id from the logged-in user when not provided
    current_user = get_current_user()
    if current_user:
        # Resolve branch_id: prefer current_user.branch_id, fall back to UCA table
        resolved_branch_id = current_user.branch_id
        if not resolved_branch_id:
            uca = UserCommissionAgreement.query.filter_by(
                user_id=current_user.id, is_active=True
            ).order_by(UserCommissionAgreement.id.desc()).first()
            if uca:
                resolved_branch_id = uca.branch_id
        if not policy.branch_id and resolved_branch_id:
            policy.branch_id = resolved_branch_id
        if not policy.writing_user_id:
            policy.writing_user_id = current_user.id
    # New policies start as quotes (unissued) — mark status clearly so the
    # nightly expiry job and reporting filters can exclude them.
    policy.policy_status = 'pending'
    db.session.add(policy)
    db.session.commit()
    
    # Create directory structure for the new policy
    try:
        client = models.Client.query.filter_by(customer_code=policy.client_customer_code).first()
        if client:
            # Use client.name field directly
            client_name = client.name or policy.client_customer_code
            DocumentService.create_policy_directory(
                client_customer_code=client.customer_code,
                client_name=client_name,
                policy_number=policy.policy_number
            )
    except Exception as e:
        # Log error but don't fail policy creation
        print(f"Warning: Could not create policy directory: {e}")
    
    return policy


@api_bp.route('/policies/<int:id>', methods=['PUT'])
@other_responses({404: 'Policy not found', 400: 'Invalid policy data', 500: 'Internal server error'})
def update_policy(id):
    """Update a policy - allows partial updates"""
    existing_policy = models.Policy.query.get_or_404(id)
    
    data = request.get_json()
    if not data:
        return jsonify({'error': 'No data provided'}), 400
    
    # Validate with schema (partial=True allows updating only some fields)
    errors = policy_schema.validate(data, partial=True)
    if errors:
        return jsonify(errors), 400

    # Once a policy is issued, lock commission agreement / company / LOB to preserve ledger integrity
    if existing_policy.issued_at is not None:
        locked_fields = {'commission_agreement_id', 'insurance_company_id', 'line_of_business_id'}
        changed_locked = locked_fields.intersection(data.keys())
        if changed_locked:
            return jsonify({
                'error': 'Cannot modify issued policy',
                'message': f'Fields {sorted(changed_locked)} cannot be changed after a policy has been issued.'
            }), 400

    # Capture old policy number before any changes — needed for directory rename
    old_policy_number = existing_policy.policy_number

    # Load validated data into the existing instance using Marshmallow
    policy_schema.load(data, instance=existing_policy, partial=True)

    try:
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        logger.exception('Failed to update policy')
        return jsonify({'error': 'An unexpected error occurred'}), 500

    # Rename the on-disk folder if the policy number changed (best-effort).
    new_policy_number = existing_policy.policy_number
    if (
        old_policy_number
        and new_policy_number
        and old_policy_number != new_policy_number
    ):
        try:
            client = models.Client.query.filter_by(
                customer_code=existing_policy.client_customer_code
            ).first()
            client_name = client.name if client else existing_policy.client_customer_code
            _, files_moved = DocumentService.rename_policy_folder(
                client_customer_code=existing_policy.client_customer_code,
                client_name=client_name,
                old_policy_number=old_policy_number,
                new_policy_number=new_policy_number,
            )
            if files_moved:
                db.session.commit()  # persist Document.file_path updates
        except Exception:
            logger.exception(
                'Failed to rename policy folder from %s to %s (non-fatal)',
                old_policy_number, new_policy_number,
            )

    return jsonify(policy_schema.dump(existing_policy))


@api_bp.route('/policies/<int:id>/issue', methods=['POST'])
@other_responses({404: 'Policy not found', 400: 'Policy already issued or no commission agreement', 500: 'Internal server error'})
def issue_policy(id):
    """
    Issue a quoted policy.

    Sets issued_at, syncs the NBS event fields from current policy state,
    runs the commission calculator, and writes ledger entries.
    """
    from app.services.policy_lifecycle_service import PolicyLifecycleService, PolicyLifecycleError

    policy = models.Policy.query.get_or_404(id)

    # Capture pre-issue policy number — needed to rename the on-disk folder if it changes.
    pre_issue_policy_number = policy.policy_number
    body = request.get_json(silent=True) or {}

    try:
        PolicyLifecycleService.issue(policy, body, get_current_user())
    except PolicyLifecycleError as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), e.status_code
    except Exception:
        db.session.rollback()
        logger.exception('Failed to issue policy')
        return jsonify({'error': 'An unexpected error occurred'}), 500

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        logger.exception('Failed to issue policy')
        return jsonify({'error': 'An unexpected error occurred'}), 500

    # Rename the on-disk folder when the policy number changed at issue time.
    # This is a best-effort operation — a failure does NOT roll back the issue.
    if pre_issue_policy_number and policy.policy_number != pre_issue_policy_number:
        try:
            client = models.Client.query.filter_by(
                customer_code=policy.client_customer_code
            ).first()
            client_name = client.name if client else policy.client_customer_code
            _, files_moved = DocumentService.rename_policy_folder(
                client_customer_code=policy.client_customer_code,
                client_name=client_name,
                old_policy_number=pre_issue_policy_number,
                new_policy_number=policy.policy_number,
            )
            if files_moved:
                db.session.commit()  # persist Document.file_path updates
        except Exception:
            logger.exception(
                'Failed to rename policy folder from %s to %s (non-fatal)',
                pre_issue_policy_number, policy.policy_number,
            )

    return jsonify({'success': True, 'policy': policy_schema.dump(policy)})


@api_bp.route('/policies/<int:id>', methods=['DELETE'])
@other_responses({404: 'Policy not found'})
def delete_policy(id):
    """Delete a policy.

    If the deleted policy was the current renewal term, the prior term
    (policy_status='renewed') is reactivated so it isn't orphaned.
    """
    policy = models.Policy.query.get_or_404(id)

    # Restore the most-recent prior term if this was a renewal
    if policy.policy_number:
        prior_term = (
            models.Policy.query
            .filter(
                models.Policy.policy_number == policy.policy_number,
                models.Policy.id != id,
                models.Policy.policy_status == 'renewed',
            )
            .order_by(models.Policy.start_date.desc())
            .first()
        )
        if prior_term:
            prior_term.is_active = True
            prior_term.policy_status = 'active'

    db.session.delete(policy)
    db.session.commit()
    return '', 204


@api_bp.route('/admin/policies/<int:id>/hard-delete', methods=['POST'])
@other_responses({403: 'Admin access required', 404: 'Policy not found'})
def admin_hard_delete_policy(id):
    """
    Permanently purge a policy and all associated records.
    Admin-only. Deletes all events, commission calculations, ledger entries, and the policy itself.
    """
    from app.services.policy_lifecycle_service import PolicyLifecycleService, PolicyLifecycleError

    current_user = get_current_user()
    if not current_user or not current_user.is_admin:
        return jsonify({'error': 'Admin access required'}), 403

    try:
        result = PolicyLifecycleService.hard_delete(id)
    except PolicyLifecycleError as e:
        return jsonify({'error': str(e)}), e.status_code

    return jsonify({'success': True, **result}), 200


# ── Policy Insureds ───────────────────────────────────────────────────────────

@api_bp.route('/policies/<int:id>/insureds', methods=['GET'])
@other_responses({404: 'Policy not found'})
def get_policy_insureds(id):
    """Get the named insured member list for a policy."""
    policy = models.Policy.query.get_or_404(id)
    rows = models.PolicyInsured.query.filter_by(policy_id=policy.id).all()
    return jsonify({
        'success': True,
        'data': [{'id': r.id, 'member_id': r.member_id, 'role': r.role} for r in rows],
    })


@api_bp.route('/policies/<int:id>/insureds', methods=['PUT'])
@other_responses({404: 'Policy not found', 400: 'Invalid request'})
def update_policy_insureds(id):
    """Replace the named insured list for a policy (full replace)."""
    policy = models.Policy.query.get_or_404(id)
    data = request.get_json() or {}
    member_ids = data.get('member_ids', [])

    if not isinstance(member_ids, list):
        return jsonify({'error': 'member_ids must be a list'}), 400

    models.PolicyInsured.query.filter_by(policy_id=policy.id).delete()

    added = 0
    for mid in member_ids:
        member = models.AccountMember.query.filter_by(
            id=mid, customer_code=policy.client_customer_code
        ).first()
        if member:
            db.session.add(models.PolicyInsured(
                policy_id=policy.id,
                member_id=member.id,
                role='named_insured',
            ))
            added += 1

    db.session.commit()
    return jsonify({'success': True, 'count': added})


@api_bp.route('/policies/<int:id>/actions', methods=['POST'])
@other_responses({404: 'Policy not found', 400: 'Invalid action or missing required fields', 422: 'Validation error'})
def perform_policy_action(id):
    """
    Perform an action on a policy (renewal, policy change, cancellation, reinstatement).

    Request body should contain:
    - action: 'renewal' (RWL), 'policy_change' (PCH), 'cancel' (XLC), 'reinstate' (REI),
              'non_renew' (NRW), 'lapse' (LAP)
    - start_date: Date of the action (required for most actions)
    - premium: Premium amount (required for renewal/policy_change)
    - commission_rate: Commission rate (optional)
    - statement_month: Statement month in YYYY-MM format (optional)
    - transaction_date: Transaction date (optional)
    - activity: Optional activity tracking parameters
    """
    from app.services.policy_lifecycle_service import PolicyLifecycleService, PolicyLifecycleError

    policy = models.Policy.query.get_or_404(id)

    try:
        data = policy_action_schema.load(request.get_json())
    except ValidationError as err:
        return jsonify({'error': 'Validation failed', 'details': err.messages}), 422

    try:
        active_policy, event = PolicyLifecycleService.perform_action(
            policy, data, get_current_user()
        )
        db.session.commit()
    except PolicyLifecycleError as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), e.status_code
    except ValueError as e:
        db.session.rollback()
        return jsonify({'error': f'Validation error: {str(e)}'}), 400
    except Exception:
        db.session.rollback()
        logger.exception('Policy action failed')
        return jsonify({'error': 'Failed to perform action'}), 500

    policy_data = policy_schema.dump(active_policy)
    policy_data['created_event'] = {
        'id': event.id,
        'transaction_type': event.transaction_type,
        'start_date': event.start_date.isoformat() if event.start_date else None,
        'premium': float(event.premium) if event.premium else None,
        'actual_commission': float(event.actual_commission) if event.actual_commission else None,
    }
    return jsonify(policy_data), 200
