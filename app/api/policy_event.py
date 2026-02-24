from flask import jsonify, request
from apifairy import authenticate, body, response, other_responses
from app.extensions import db
from . import api_bp
from .schemas import PolicyEventSchema, PolicySchema
from app.utils.business.event_handler import PolicyEventHandler
from app.utils.document_service import DocumentService
from app.services import ledger_service
from app.auth import get_current_user
from decimal import Decimal
from datetime import date
import models
import logging

logger = logging.getLogger(__name__)

policy_event_schema = PolicyEventSchema()
policy_events_schema = PolicyEventSchema(many=True)
policy_schema = PolicySchema()


@api_bp.route('/policy-events', methods=['GET'])
@response(policy_events_schema)
@other_responses({500: 'Internal server error'})
def get_policy_events():
    """Get all policy events.

    Optional query parameters for filtering and manual-match search:
    - search: filter by policy_number (case-insensitive substring)
    - statement_month: filter by statement_month (YYYY-MM)
    - policy_id: filter by policy_id
    - per_page: limit results (default 100)
    """
    query = models.PolicyEvent.query.filter_by(deleted_at=None) if hasattr(models.PolicyEvent, 'deleted_at') else models.PolicyEvent.query

    search = request.args.get('search')
    if search:
        query = query.filter(models.PolicyEvent.policy_number.ilike(f'%{search}%'))

    statement_month = request.args.get('statement_month')
    if statement_month:
        query = query.filter(models.PolicyEvent.statement_month == statement_month)

    policy_id = request.args.get('policy_id', type=int)
    if policy_id:
        query = query.filter(models.PolicyEvent.policy_id == policy_id)

    per_page = request.args.get('per_page', 100, type=int)
    events = query.order_by(models.PolicyEvent.transaction_date.desc()).limit(per_page).all()
    return events


@api_bp.route('/policy-events/<int:id>', methods=['GET'])
@response(policy_event_schema)
@other_responses({404: 'Policy event not found'})
def get_policy_event(id):
    """Get a policy event by ID"""
    event = models.PolicyEvent.query.get_or_404(id)
    return event


@api_bp.route('/policy-events', methods=['POST'])
@other_responses({400: 'Invalid event data', 404: 'Policy or client not found'})
def create_policy_event():
    """
    Create a new policy event using PolicyEventHandler.
    
    For NBS events: Creates a new policy + event
    For other events: Adds event to existing policy
    
    Required fields:
    - transaction_type: Event type (NBS, RWL, PCH, XLC, REI, etc.)
    - start_date: Event start date (YYYY-MM-DD)
    - expiry_date: Event expiry date (YYYY-MM-DD)
    - premium: Premium amount
    - commission_rate: Commission rate (0-100)
    - statement_month: Statement month (YYYY-MM or YYYY-MM-DD)
    
    For NBS (new policy):
    - client_customer_code: Client customer code
    - policy_number: Unique policy number
    - insurance_company_id: Insurance company ID
    - line_of_business_id: Line of business ID
    
    For other events (existing policy):
    - policy_id: ID of existing policy
    
    Optional:
    - transaction_date: Transaction date (defaults to start_date)
    """
    data = request.get_json()
    
    if not data:
        return jsonify({'error': 'No data provided'}), 400
    
    # Validate required fields
    required_fields = ['transaction_type', 'start_date', 'expiry_date', 
                      'premium', 'statement_month']
    missing = [f for f in required_fields if f not in data]
    if missing:
        return jsonify({'error': f'Missing required fields: {", ".join(missing)}'}), 400
    
    transaction_type = data['transaction_type'].upper()
    
    try:
        # Convert date strings to date objects
        start_date = data['start_date']
        if isinstance(start_date, str):
            start_date = date.fromisoformat(start_date)
        
        expiry_date = data['expiry_date']
        if isinstance(expiry_date, str):
            expiry_date = date.fromisoformat(expiry_date)
        
        # Handle optional transaction_date - default to start_date if empty
        transaction_date = data.get('transaction_date')
        if not transaction_date or transaction_date == '':
            transaction_date = start_date
        elif isinstance(transaction_date, str):
            transaction_date = date.fromisoformat(transaction_date)
        
        handler = PolicyEventHandler()
        
        # Get current user for commission attribution
        _current_user = get_current_user()
        _current_user_id = _current_user.id if _current_user else None
        
        # Handle NBS (New Business) - creates new policy
        # Also handle renewals flagged with is_renewal=True
        if transaction_type == 'NBS':
            is_renewal = data.get('is_renewal', False)
            
            # For renewals, change transaction type to RWL
            if is_renewal:
                transaction_type = 'RWL'
            
            # Validate NBS-specific fields
            nbs_required = ['client_customer_code', 'policy_number', 'line_of_business_id']
            
            # For non-renewals, insurance_company_id is required
            if not is_renewal:
                nbs_required.append('insurance_company_id')
            
            missing_nbs = [f for f in nbs_required if f not in data]
            if missing_nbs:
                return jsonify({'error': f'{"RWL" if is_renewal else "NBS"} requires: {", ".join(missing_nbs)}'}), 400
            
            # Verify client exists
            client = models.Client.query.get(data['client_customer_code'])
            if not client:
                return jsonify({'error': f'Client {data["client_customer_code"]} not found'}), 404
            
            # For renewals, get insurance_company_id from previous policy with same policy_number
            insurance_company_id = data.get('insurance_company_id')
            previous_policy = None
            if is_renewal and not insurance_company_id:
                previous_policy = models.Policy.query.filter_by(
                    policy_number=data['policy_number']
                ).order_by(models.Policy.start_date.desc()).first()
                
                if previous_policy:
                    insurance_company_id = previous_policy.insurance_company_id
                else:
                    return jsonify({'error': f'No previous policy found for renewal of {data["policy_number"]}'}), 400
            elif is_renewal:
                # If insurance_company_id was provided, still need to fetch previous policy to mark inactive
                previous_policy = models.Policy.query.filter_by(
                    policy_number=data['policy_number']
                ).order_by(models.Policy.start_date.desc()).first()
            
            # For non-renewals, check if policy number already exists
            if not is_renewal:
                existing = models.Policy.query.filter_by(policy_number=data['policy_number']).first()
                if existing:
                    return jsonify({'error': f'Policy number {data["policy_number"]} already exists'}), 400
            
            # Get commission rate from line_of_business if not provided
            commission_rate = data.get('commission_rate')
            if not commission_rate:
                lob = models.LineOfBusiness.query.get(data['line_of_business_id'])
                if lob and lob.commission_rate:
                    commission_rate = float(lob.commission_rate)
                else:
                    commission_rate = 0
            else:
                commission_rate = float(commission_rate)
            
            # Resolve branch/user: use explicit payload values, else fall back to current user
            _branch_id = data.get('branch_id') or (_current_user.branch_id if _current_user else None)
            _writing_user_id = data.get('writing_user_id') or (_current_user.id if _current_user else None)
            _commission_agreement_id = data.get('commission_agreement_id')

            # Create the policy using schema
            policy_data = {
                'policy_number': data['policy_number'],
                'client_customer_code': data['client_customer_code'],
                'insurance_company_id': insurance_company_id,
                'line_of_business_id': data['line_of_business_id'],
                'start_date': start_date,
                'expiry_date': expiry_date,
                'premium': data['premium'],
                'latest_premium': data['premium'],
                'commission_rate': commission_rate,
                'commission_agreement_id': _commission_agreement_id,
                'branch_id': _branch_id,
                'writing_user_id': _writing_user_id,
                'is_active': True,
                'is_renewal': is_renewal,
                'term_type': 'RWL' if is_renewal else 'NBS'
            }
            policy = policy_schema.load(policy_data, session=db.session)
            
            db.session.add(policy)
            db.session.flush()  # Get policy ID
            
            # Mark previous policy as inactive when creating a renewal
            if is_renewal and previous_policy:
                previous_policy.is_active = False
                db.session.add(previous_policy)
            
            # Create event (NBS for new business, RWL for renewals)
            event_data = {
                'transaction_type': transaction_type,  # 'NBS' or 'RWL'
                'start_date': start_date,
                'expiry_date': expiry_date,
                'transaction_date': transaction_date,
                'premium': float(data['premium']),
                'commission_rate': commission_rate,
                'commission_agreement_id': _commission_agreement_id,
                'statement_month': data['statement_month'],
                'user_id': _current_user_id,  # for commission attribution
            }
            
            # Include activity tracking parameters if provided
            if 'activity' in data:
                event_data['activity_params'] = data['activity']
            
            event = handler.create_event(policy=policy, event_data=event_data)

            # Write ledger entries only for issued policies (not quotes)
            if getattr(policy, 'issued_at', None) is not None:
                ledger_service.write_transaction_entries(policy, event)

            db.session.commit()
            
            # Create directory structure for the new policy
            try:
                directory = DocumentService.create_policy_directory(
                    client_customer_code=client.customer_code,
                    client_name=client.name,
                    policy_number=policy.policy_number
                )
                logger.info(f"Created directory structure for policy {policy.policy_number} at {directory}")
            except Exception as e:
                # Log error but don't fail policy creation
                logger.error(f"Failed to create directory for policy {policy.policy_number}: {e}", exc_info=True)
            
            # Return created policy with event using schemas
            return jsonify({
                'message': f'Policy and {transaction_type} event created successfully',
                'policy': policy_schema.dump(policy),
                'event': policy_event_schema.dump(event)
            }), 201
        
        else:
            # Handle other event types - requires existing policy
            if 'policy_id' not in data:
                return jsonify({'error': 'policy_id required for non-NBS events'}), 400
            
            policy = models.Policy.query.get(data['policy_id'])
            if not policy:
                return jsonify({'error': f'Policy {data["policy_id"]} not found'}), 404
            
            # Create event using handler
            event = handler.create_event(
                policy=policy,
                event_data={
                    'transaction_type': transaction_type,
                    'start_date': start_date,
                    'expiry_date': expiry_date,
                    'transaction_date': transaction_date,
                    'premium': float(data['premium']),
                    'commission_rate': float(data.get('commission_rate', 0)),
                    'commission_agreement_id': data.get('commission_agreement_id'),
                    'statement_month': data['statement_month'],
                    'user_id': _current_user_id,  # for commission attribution
                }
            )

            # Write ledger entries for this transaction (same DB transaction)
            ledger_service.write_transaction_entries(policy, event)

            db.session.commit()

            # Return created event with updated policy state using schemas
            return jsonify({
                'message': f'{transaction_type} event created successfully',
                'event': policy_event_schema.dump(event),
                'policy': policy_schema.dump(policy)
            }), 201
            
    except ValueError as e:
        db.session.rollback()
        return jsonify({'error': f'Invalid data format: {str(e)}'}), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Failed to create event: {str(e)}'}), 500


@api_bp.route('/policy-events/<int:id>', methods=['PUT'])
@other_responses({404: 'Policy event not found', 400: 'Invalid event data', 500: 'Internal server error'})
def update_policy_event(id):
    """Update a policy event using PolicyEventHandler to rebuild policy state"""
    event = models.PolicyEvent.query.get_or_404(id)
    data = request.get_json()
    
    if not data:
        return jsonify({'error': 'No data provided'}), 400
    
    try:
        # Validate with schema (partial=True for updates)
        errors = policy_event_schema.validate(data, partial=True)
        if errors:
            return jsonify({'error': 'Validation failed', 'details': errors}), 400
        
        # Track if policy_number changed
        policy_number_changed = 'policy_number' in data
        old_policy_number = event.policy_number
        
        # Use Marshmallow to update the event instance
        policy_event_schema.load(data, instance=event, partial=True, session=db.session)
        
        # If policy_number was updated, also update it on the parent Policy record
        if policy_number_changed:
            policy = models.Policy.query.get(event.policy_id)
            if policy:
                policy.policy_number = event.policy_number
        
        db.session.flush()

        # Re-run commission calculator when the event has an agreement tied to it.
        # This ensures actual_commission reflects any premium change.
        # Skip for unissued policies — commission runs at issue time.
        _policy_for_check = models.Policy.query.get(event.policy_id)
        _policy_is_issued = getattr(_policy_for_check, 'issued_at', None) is not None
        if event.commission_agreement_id and _policy_is_issued:
            from app.services.commission_calculator import CommissionCalculator, CommissionCalculationError
            _pol = models.Policy.query.get(event.policy_id)
            _uid = _pol.writing_user_id if _pol else None
            try:
                CommissionCalculator.calculate_for_policy_event(event=event, user_id=_uid, commit=False)
            except CommissionCalculationError as _ce:
                db.session.rollback()
                return jsonify({'error': f'Commission recalculation failed: {str(_ce)}'}), 400

        # Rebuild policy state
        policy = models.Policy.query.get(event.policy_id)
        if policy:
            handler = PolicyEventHandler()
            handler.rebuild_policy_state(policy)
        
        db.session.commit()
        
        # Return updated event using schema
        return jsonify({
            'message': 'Event updated successfully',
            'event': policy_event_schema.dump(event)
        }), 200
        
    except ValueError as e:
        db.session.rollback()
        return jsonify({'error': f'Invalid data format: {str(e)}'}), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Failed to update event: {str(e)}'}), 500


@api_bp.route('/policy-events/<int:id>', methods=['DELETE'])
@other_responses({404: 'Policy event not found'})
def delete_policy_event(id):
    """Delete a policy event and rebuild policy state. For NBS events, also deletes the policy."""
    event = models.PolicyEvent.query.get_or_404(id)
    
    # Get policy info before deleting
    policy_id = event.policy_id
    transaction_type = event.transaction_type.upper() if event.transaction_type else ''
    policy = models.Policy.query.get(policy_id)
    
    # Check if this is an NBS or RWL event
    if transaction_type in ['NBS', 'RWL']:
        # Count other non-deleted events for this policy
        other_events_count = models.PolicyEvent.query.filter(
            models.PolicyEvent.policy_id == policy_id,
            models.PolicyEvent.id != id,
            models.PolicyEvent.deleted_at.is_(None)
        ).count()
        
        # If there are other events, prevent deletion
        if other_events_count > 0:
            return jsonify({
                'error': f'Cannot delete {transaction_type} event',
                'message': f'This {transaction_type} event has {other_events_count} other policy event(s) associated with it. Please delete those events first before deleting this {transaction_type} event.'
            }), 400
    
    # Use handler to properly delete event (and policy if NBS)
    handler = PolicyEventHandler()
    handler.delete_event(event)
    db.session.commit()
    
    # Check if policy still exists (it won't if NBS was deleted)
    policy_after = models.Policy.query.get(policy_id)
    
    if policy_after:
        # Policy still exists - return updated policy data using schema
        return jsonify({
            'message': 'Event deleted successfully',
            'policy_deleted': False,
            'policy': policy_schema.dump(policy_after)
        }), 200
    else:
        # Policy was deleted (NBS event removed)
        return jsonify({
            'message': f'{transaction_type} event and associated policy deleted successfully',
            'policy_deleted': True,
            'deleted_policy_id': policy_id,
            'deleted_policy_number': policy.policy_number if policy else None
        }), 200
