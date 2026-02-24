from flask import jsonify, request
from apifairy import authenticate, body, response, other_responses
from app.extensions import db
from app.utils.pagination import paginate, get_sort_params, apply_sorting
from app.utils.filters import apply_filters
from app.utils.query_optimization import optimize_policy_query
from app.utils.optimistic_locking import check_version, increment_version, VersionMismatchError
from app.utils.business.event_handler import PolicyEventHandler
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

    # Load validated data into the existing instance using Marshmallow
    policy_schema.load(data, instance=existing_policy, partial=True)
    
    try:
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500
    
    return jsonify(policy_schema.dump(existing_policy))


@api_bp.route('/policies/<int:id>/issue', methods=['POST'])
@other_responses({404: 'Policy not found', 400: 'Policy already issued or no commission agreement', 500: 'Internal server error'})
def issue_policy(id):
    """
    Issue a quoted policy.

    Sets issued_at, syncs the NBS event fields from current policy state,
    runs the commission calculator, and writes ledger entries.
    """
    from datetime import datetime
    from app.services.commission_calculator import CommissionCalculator, CommissionCalculationError
    from app.services import ledger_service as _ledger_service

    policy = models.Policy.query.get_or_404(id)

    if policy.issued_at is not None:
        return jsonify({'error': 'Policy is already issued'}), 400

    policy.issued_at = datetime.utcnow()
    db.session.flush()

    # Find the original NBS event and sync current policy values into it
    nbs_event = models.PolicyEvent.query.filter_by(
        policy_id=policy.id, transaction_type='NBS'
    ).first()

    if nbs_event:
        nbs_event.premium = policy.premium
        nbs_event.commission_agreement_id = policy.commission_agreement_id
        nbs_event.insurance_company_id = policy.insurance_company_id
        nbs_event.line_of_business_id = policy.line_of_business_id
        db.session.flush()

        # Run commission calculation if there is an agreement
        if policy.commission_agreement_id:
            _current_user = get_current_user()
            _uid = _current_user.id if _current_user else policy.writing_user_id
            try:
                CommissionCalculator.calculate_for_policy_event(
                    event=nbs_event, user_id=_uid, commit=False
                )
            except CommissionCalculationError as ce:
                db.session.rollback()
                return jsonify({'error': f'Commission calculation failed: {str(ce)}'}), 400

        # Write ledger entries now that the policy is issued
        _ledger_service.write_transaction_entries(policy, nbs_event)

    try:
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

    return jsonify({'success': True, 'policy': policy_schema.dump(policy)})


@api_bp.route('/policies/<int:id>', methods=['DELETE'])
@other_responses({404: 'Policy not found'})
def delete_policy(id):
    """Delete a policy"""
    policy = models.Policy.query.get_or_404(id)
    db.session.delete(policy)
    db.session.commit()
    return '', 204


@api_bp.route('/policies/<int:id>/actions', methods=['POST'])
@other_responses({404: 'Policy not found', 400: 'Invalid action or missing required fields', 422: 'Validation error'})
def perform_policy_action(id):
    """
    Perform an action on a policy (renewal, policy change, cancellation, reinstatement).
    
    Request body should contain:
    - action: 'renewal' (RWL), 'policy_change' (PCH), 'cancel' (XLC), 'reinstate' (REI)
    - start_date: Date of the action (required)
    - premium: Premium amount (optional for cancel/reinstate, required for renewal/change)
    - commission_rate: Commission rate (optional)
    - statement_month: Statement month in YYYY-MM format (optional)
    - transaction_date: Transaction date (optional)
    - activity: Optional activity tracking parameters (status, priority, description, follow_up_date)
    """
    policy = models.Policy.query.get_or_404(id)
    
    # Validate request data with Marshmallow schema
    try:
        data = policy_action_schema.load(request.get_json())
        print(f"=== Policy Action Request ===")
        print(f"Action: {data['action']}")
        print(f"Policy ID: {id}")
        print(f"Activity params: {data.get('activity')}")
        print(f"Full data: {data}")
    except ValidationError as err:
        return jsonify({'error': 'Validation failed', 'details': err.messages}), 422
    
    action = data['action']
    
    # Map action names to transaction types
    action_map = {
        'renewal': 'RWL',
        'policy_change': 'PCH',
        'cancel': 'XLC',
        'reinstate': 'REI',
        'non_renew': 'NRW',
        'lapse': 'LAP',
    }
    
    transaction_type = action_map[action]
    
    # Validate required fields based on action type
    start_date = data.get('start_date')
    statement_month = data.get('statement_month')
    
    # For renewals, start_date is required (new term start date)
    if action == 'renewal':
        if not start_date:
            return jsonify({'error': 'start_date is required for renewal'}), 400
    
    # For policy changes, statement_month is required (not start_date)
    if action == 'policy_change':
        if not statement_month:
            return jsonify({'error': 'statement_month is required for policy change'}), 400
    
    # For cancel and reinstate, start_date is required
    if action in ['cancel', 'reinstate']:
        if not start_date:
            return jsonify({'error': f'start_date is required for {action}'}), 400
    
    # For renewal and policy_change, premium is required
    # non_renew and lapse end the term with no new premium
    if action in ['renewal', 'policy_change']:
        if 'premium' not in data or data['premium'] is None:
            return jsonify({'error': f'premium is required for {action}'}), 400

    # For non_renew/lapse, default start_date to policy expiry_date if not provided
    if action in ['non_renew', 'lapse'] and not start_date:
        start_date = policy.expiry_date.isoformat() if policy.expiry_date else None
    
    # Prepare event data
    # For policy changes, if no start_date provided, use the policy's current start_date
    if action == 'policy_change' and not start_date:
        start_date = policy.start_date.isoformat() if policy.start_date else None
    
    event_data = {
        'transaction_type': transaction_type,
        'start_date': start_date,
        'premium': data.get('premium'),
        'commission_rate': data.get('commission_rate'),
        'commission_agreement_id': data.get('commission_agreement_id'),
        'statement_month': data.get('statement_month'),
        'transaction_date': data.get('transaction_date'),
        'expiry_date': data.get('expiry_date'),
        'notes': data.get('notes'),
    }
    
    # Extract activity tracking parameters if provided
    if 'activity' in data:
        event_data['activity_params'] = data['activity']
    
    try:
        handler = PolicyEventHandler()
        
        # Get current user for commission attribution
        _current_user = get_current_user()
        _current_user_id = _current_user.id if _current_user else None
        event_data['user_id'] = _current_user_id

        # Resolve current user's branch (User.branch_id → UCA fallback)
        _resolved_branch_id = (_current_user.branch_id if _current_user else None)
        if not _resolved_branch_id and _current_user:
            _uca = UserCommissionAgreement.query.filter_by(
                user_id=_current_user.id, is_active=True
            ).order_by(UserCommissionAgreement.id.desc()).first()
            if _uca:
                _resolved_branch_id = _uca.branch_id
        
        # RENEWAL: Create a new policy record for the new term
        if action == 'renewal':
            # Parse dates
            if isinstance(start_date, str):
                start_date_obj = datetime.strptime(start_date, '%Y-%m-%d').date()
            else:
                start_date_obj = start_date
                
            expiry_date = data.get('expiry_date')
            if expiry_date:
                if isinstance(expiry_date, str):
                    expiry_date_obj = datetime.strptime(expiry_date, '%Y-%m-%d').date()
                else:
                    expiry_date_obj = expiry_date
            else:
                # Default: one year from start date
                from datetime import timedelta
                expiry_date_obj = start_date_obj.replace(year=start_date_obj.year + 1)
            
            # Handle statement_month - ensure it's in YYYY-MM format
            statement_month = data.get('statement_month')
            statement_month_date = None
            if statement_month:
                # If it's already a date object, use it
                if isinstance(statement_month, date):
                    statement_month_date = statement_month
                # If it's a string, parse it
                elif isinstance(statement_month, str) and statement_month.strip():
                    try:
                        if len(statement_month) == 10:  # YYYY-MM-DD
                            statement_month_date = datetime.strptime(statement_month, '%Y-%m-%d').date()
                        elif len(statement_month) == 7:  # YYYY-MM
                            statement_month_date = datetime.strptime(statement_month + '-18', '%Y-%m-%d').date()
                    except ValueError as e:
                        # Log and skip invalid statement_month
                        statement_month_date = None
            
            # Get commission rate from line_of_business if not provided
            commission_rate = data.get('commission_rate')
            if not commission_rate and policy.line_of_business_rel:
                commission_rate = policy.line_of_business_rel.commission_rate
            elif not commission_rate:
                commission_rate = policy.commission_rate or 0
            
            # Create new policy for the new term using schema
            new_policy_data = {
                'client_customer_code': policy.client_customer_code,
                'policy_number': policy.policy_number,
                'line_of_business_id': policy.line_of_business_id,
                'insurance_company_id': policy.insurance_company_id,
                'start_date': start_date_obj,
                'expiry_date': expiry_date_obj,
                'premium': data.get('premium'),
                'latest_premium': data.get('premium'),
                'commission_rate': commission_rate,
                'is_renewal': True,
                'is_active': True,
                'statement_month': statement_month_date,
                # Carry forward assignment/billing fields from the previous term
                'branch_id': policy.branch_id or _resolved_branch_id,
                'writing_user_id': _current_user_id or policy.writing_user_id,
                'servicing_user_id': policy.servicing_user_id,
                'billing_type': policy.billing_type or 'company_bill',
                'commission_agreement_id': data.get('commission_agreement_id') or policy.commission_agreement_id,
            }
            new_policy = policy_schema.load(new_policy_data, session=db.session)
            db.session.add(new_policy)
            db.session.flush()  # Get new_policy.id
            
            # Copy commercial coverage from old policy to new policy
            old_commercial_coverage = models.CommercialCoverage.query.filter_by(policy_id=policy.id).first()
            if old_commercial_coverage:
                new_commercial_coverage = models.CommercialCoverage(
                    policy_id=new_policy.id,
                    liability_data=old_commercial_coverage.liability_data,
                    property_data=old_commercial_coverage.property_data,
                    additional_coverages=old_commercial_coverage.additional_coverages,
                    custom_coverages=old_commercial_coverage.custom_coverages,
                    description_of_operations=old_commercial_coverage.description_of_operations,
                    insurance_company_id=old_commercial_coverage.insurance_company_id
                )
                db.session.add(new_commercial_coverage)
            
            # Copy auto coverage from old policy to new policy
            old_auto_coverage = models.AutoCoverage.query.filter_by(policy_id=policy.id).first()
            if old_auto_coverage:
                new_auto_coverage = models.AutoCoverage(
                    policy_id=new_policy.id,
                    drivers=old_auto_coverage.drivers,
                    vehicles=old_auto_coverage.vehicles,
                    coverages=old_auto_coverage.coverages,
                    endorsements=old_auto_coverage.endorsements
                )
                db.session.add(new_auto_coverage)
            
            # Mark the old policy term as inactive
            policy.is_active = False
            db.session.add(policy)
            
            # Create RWL event for the renewal - use event_data as base to preserve validated data
            rwl_event_data = {
                **event_data,  # Include all validated fields (activity_params, premium, etc.)
                'transaction_type': 'RWL',  # Override with renewal transaction type
                'start_date': start_date_obj.isoformat(),
                'expiry_date': expiry_date_obj.isoformat() if expiry_date_obj else None,
                'commission_rate': commission_rate,  # Use calculated commission rate
            }
            
            event = handler.create_event(new_policy, rwl_event_data)
            db.session.commit()
            
            # Return the new policy data using schema
            policy_data = policy_schema.dump(new_policy)
            # Add created event details
            policy_data['created_event'] = {
                'id': event.id,
                'transaction_type': event.transaction_type,
                'start_date': event.start_date.isoformat() if event.start_date else None,
                'premium': float(event.premium) if event.premium else None,
                'actual_commission': float(event.actual_commission) if event.actual_commission else None
            }
            
        # NON-RENEWAL ACTIONS: Update existing policy with event
        else:
            event = handler.create_event(policy, event_data)
            db.session.commit()
            
            # Return updated policy with events using schema
            policy_data = policy_schema.dump(policy)
            # Add created event details
            policy_data['created_event'] = {
                'id': event.id,
                'transaction_type': event.transaction_type,
                'start_date': event.start_date.isoformat() if event.start_date else None,
                'premium': float(event.premium) if event.premium else None,
                'actual_commission': float(event.actual_commission) if event.actual_commission else None
            }
        
        return jsonify(policy_data), 200
    
    except ValueError as e:
        db.session.rollback()
        import traceback
        traceback.print_exc()
        return jsonify({'error': f'Validation error: {str(e)}'}), 400
    except Exception as e:
        db.session.rollback()
        import traceback
        traceback.print_exc()
        return jsonify({'error': f'Failed to perform action: {str(e)}'}), 500
