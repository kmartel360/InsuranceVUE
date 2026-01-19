from flask import jsonify, request
from apifairy import authenticate, body, response, other_responses
from app.extensions import db
from . import api_bp
from .schemas import PolicyEventSchema
from app.utils.business.event_handler import PolicyEventHandler
from decimal import Decimal
from datetime import date
import models

policy_event_schema = PolicyEventSchema()
policy_events_schema = PolicyEventSchema(many=True)


@api_bp.route('/policy-events', methods=['GET'])
@response(policy_events_schema)
def get_policy_events():
    """Get all policy events"""
    events = models.PolicyEvent.query.all()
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
                lob = models.Policy_Type.query.get(data['line_of_business_id'])
                if lob and lob.commission_rate:
                    commission_rate = float(lob.commission_rate)
                else:
                    commission_rate = 0
            else:
                commission_rate = float(commission_rate)
            
            # Create the policy
            policy = models.Policy(
                policy_number=data['policy_number'],
                client_customer_code=data['client_customer_code'],
                insurance_company_id=insurance_company_id,
                line_of_business_id=data['line_of_business_id'],
                start_date=start_date,
                expiry_date=expiry_date,
                premium=float(data['premium']),
                latest_premium=float(data['premium']),
                commission_rate=commission_rate,
                is_active=True,
                is_renewal=is_renewal
            )
            
            db.session.add(policy)
            db.session.flush()  # Get policy ID
            
            # Mark previous policy as inactive when creating a renewal
            if is_renewal and previous_policy:
                previous_policy.is_active = False
                db.session.add(previous_policy)
            
            # Create event (NBS for new business, RWL for renewals)
            event = handler.create_event(
                policy=policy,
                event_data={
                    'transaction_type': transaction_type,  # 'NBS' or 'RWL'
                    'start_date': start_date,
                    'expiry_date': expiry_date,
                    'transaction_date': transaction_date,
                    'premium': float(data['premium']),
                    'commission_rate': commission_rate,
                    'statement_month': data['statement_month']
                }
            )
            
            db.session.commit()
            
            # Return created policy with event
            return jsonify({
                'message': f'Policy and {transaction_type} event created successfully',
                'policy': {
                    'id': policy.id,
                    'policy_number': policy.policy_number,
                    'client_customer_code': policy.client_customer_code,
                    'insurance_company_id': policy.insurance_company_id,
                    'line_of_business_id': policy.line_of_business_id,
                    'start_date': policy.start_date.isoformat(),
                    'expiry_date': policy.expiry_date.isoformat(),
                    'premium': float(policy.premium),
                    'latest_premium': float(policy.latest_premium),
                    'actual_commission': float(policy.actual_commission) if policy.actual_commission else None,
                    'is_active': policy.is_active
                },
                'event': {
                    'id': event.id,
                    'transaction_type': event.transaction_type,
                    'start_date': event.start_date.isoformat(),
                    'expiry_date': event.expiry_date.isoformat(),
                    'premium': float(event.premium),
                    'commission_rate': float(event.commission_rate),
                    'actual_commission': float(event.actual_commission) if event.actual_commission else None
                }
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
                    'commission_rate': float(data['commission_rate']),
                    'statement_month': data['statement_month']
                }
            )
            
            db.session.commit()
            
            # Return created event with updated policy state
            return jsonify({
                'message': f'{transaction_type} event created successfully',
                'event': {
                    'id': event.id,
                    'transaction_type': event.transaction_type,
                    'start_date': event.start_date.isoformat(),
                    'expiry_date': event.expiry_date.isoformat(),
                    'premium': float(event.premium),
                    'commission_rate': float(event.commission_rate),
                    'actual_commission': float(event.actual_commission) if event.actual_commission else None
                },
                'policy': {
                    'id': policy.id,
                    'is_active': policy.is_active,
                    'premium': float(policy.premium) if policy.premium else None,
                    'latest_premium': float(policy.latest_premium) if policy.latest_premium else None,
                    'actual_commission': float(policy.actual_commission) if policy.actual_commission else None
                }
            }), 201
            
    except ValueError as e:
        db.session.rollback()
        return jsonify({'error': f'Invalid data format: {str(e)}'}), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Failed to create event: {str(e)}'}), 500


@api_bp.route('/policy-events/<int:id>', methods=['PUT'])
@other_responses({404: 'Policy event not found', 400: 'Invalid event data'})
def update_policy_event(id):
    """Update a policy event using PolicyEventHandler to rebuild policy state"""
    event = models.PolicyEvent.query.get_or_404(id)
    data = request.get_json()
    
    if not data:
        return jsonify({'error': 'No data provided'}), 400
    
    try:
        # Update event fields (exclude transaction_type for safety)
        updateable_fields = ['start_date', 'expiry_date', 'transaction_date', 
                           'premium', 'commission_rate', 'statement_month', 'policy_number']
        
        for field in updateable_fields:
            if field in data:
                value = data[field]
                
                # Convert date strings to date objects
                if field in ['start_date', 'expiry_date', 'transaction_date'] and value:
                    if isinstance(value, str):
                        value = date.fromisoformat(value)
                
                # Convert commission_rate to decimal
                if field == 'commission_rate' and value is not None:
                    value = Decimal(str(value))

                # Convert premium to Decimal for consistent downstream math
                if field == 'premium' and value is not None:
                    value = Decimal(str(value))
                
                # Handle statement_month conversion
                if field == 'statement_month' and value:
                    if isinstance(value, str):
                        if len(value) == 7:  # YYYY-MM
                            value = value
                        elif len(value) == 10:  # YYYY-MM-DD
                            value = date.fromisoformat(value).strftime('%Y-%m')
                
                setattr(event, field, value)
        
        # Recalculate commission if premium or commission_rate changed
        if 'premium' in data or 'commission_rate' in data:
            if event.premium and event.commission_rate:
                from app.utils.business.event_handler import PolicyEventHandler
                handler = PolicyEventHandler()
                # Recalculate actual_commission: premium × rate × agent_share (65%)
                event.actual_commission = Decimal(str(event.premium)) * Decimal(str(event.commission_rate)) * handler.AGENT_SHARE
        
        # If policy_number was updated, also update it on the parent Policy record
        if 'policy_number' in data:
            policy = models.Policy.query.get(event.policy_id)
            if policy:
                policy.policy_number = data['policy_number']
        
        db.session.flush()
        
        # Rebuild policy state
        policy = models.Policy.query.get(event.policy_id)
        if policy:
            handler = PolicyEventHandler()
            handler.rebuild_policy_state(policy)
        
        db.session.commit()
        
        # Return updated event
        return jsonify({
            'message': 'Event updated successfully',
            'event': {
                'id': event.id,
                'policy_number': event.policy_number,
                'transaction_type': event.transaction_type,
                'start_date': event.start_date.isoformat() if event.start_date else None,
                'expiry_date': event.expiry_date.isoformat() if event.expiry_date else None,
                'transaction_date': event.transaction_date.isoformat() if event.transaction_date else None,
                'premium': float(event.premium) if event.premium else None,
                'commission_rate': float(event.commission_rate) if event.commission_rate else None,
                'actual_commission': float(event.actual_commission) if event.actual_commission else None,
                'statement_month': event.statement_month if event.statement_month else None
            }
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
        # Policy still exists - return updated policy data
        return jsonify({
            'message': 'Event deleted successfully',
            'policy_deleted': False,
            'policy': {
                'id': policy_after.id,
                'policy_number': policy_after.policy_number,
                'is_active': policy_after.is_active,
                'premium': float(policy_after.premium) if policy_after.premium else None,
                'latest_premium': float(policy_after.latest_premium) if policy_after.latest_premium else None,
                'actual_commission': float(policy_after.actual_commission) if policy_after.actual_commission else None
            }
        }), 200
    else:
        # Policy was deleted (NBS event removed)
        return jsonify({
            'message': f'{transaction_type} event and associated policy deleted successfully',
            'policy_deleted': True,
            'deleted_policy_id': policy_id,
            'deleted_policy_number': policy.policy_number if policy else None
        }), 200
