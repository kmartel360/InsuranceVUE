"""
PolicyEventHandler - Unified business logic for PolicyEvent lifecycle management.

This handler consolidates all event-related business logic into a single source of truth,
replacing duplicated code across imports, API endpoints, and data management.

Adapted for current schema:
- Client uses customer_code (String(6)) as primary key, not integer id
- PolicyEvent.statement_month is String(7) in YYYY-MM format
- Policy model fields: latest_premium, is_active, actual_commission, events_json, is_renewal
Commission System Integration:
- When a PolicyEvent is created, CommissionCalculator is invoked to apply the three-way
  split (brokerage / branch / user) using BrokerageBranchAgreements and UserCommissionAgreements.
- Every event MUST be tied to a CommissionCompanyAgreement. If no agreement is configured
  for the event's company/LOB combination, CommissionCalculationError is raised.
- Pass `user_id` in event_data to credit the writing agent; falls back to
  policy.writing_user_id / policy.servicing_user_id automatically."""

from decimal import Decimal
from datetime import date, datetime
from typing import Dict, Optional, List
import json
import re

from models import db, Policy, PolicyEvent, CommissionCalculation, BillingLedger, StatementItem
from sqlalchemy import func


class PolicyEventHandler:
    """
    Unified business logic for PolicyEvent lifecycle management.
    
    Handles:
    - Event creation with transaction type logic
    - Premium calculations (replace vs delta)
    - Active state management (cancellations and reinstatements)
    - Commission calculations and aggregations
    - REW special case (deleting existing RWL events)
    - Policy state reconstruction from event history
    """
    
    # Transaction type categories
    REPLACE_TYPES = {'NBS', 'RWL', 'RII', 'REW'}  # Replace baseline premium
    DELTA_TYPES = {'PCH'}  # Add delta to current premium
    CANCEL_TYPES = {'XLC', 'NRW', 'LAP'}  # Mark policy as inactive
    REINSTATE_TYPES = {'REI'}  # Mark policy as active
    # These types create no premium/commission — skip the commission calculator.
    # XLC is intentionally NOT here: cancellations carry a negative return premium so
    # the calculator naturally produces a negative commission that reduces the agent's
    # net earnings in CommissionCalculation and policy.actual_commission.
    NO_COMMISSION_TYPES = {'NRW', 'LAP'}

    # Maps transaction_type → transaction_category stored on PolicyEvent
    TRANSACTION_CATEGORY_MAP = {
        'NBS': 'inception', 'RWL': 'inception', 'REW': 'inception',
        'PCH': 'endorsement',
        'RII': 'inception', 'REI': 'reinstatement',
        'XLC': 'cancellation',
        'NRW': 'non_renewal',
        'LAP': 'non_renewal',
    }

    # Maps transaction_type → policy_status value
    POLICY_STATUS_MAP = {
        'XLC': 'cancelled',
        'NRW': 'non_renewed',
        'LAP': 'lapsed',
        'REI': 'active',
    }
    
    def __init__(self):
        """Initialize handler."""
        pass
    
    def create_event(self, policy: Policy, event_data: Dict) -> PolicyEvent:
        """
        Create PolicyEvent and atomically update policy state.
        
        Args:
            policy: Policy instance to attach event to
            event_data: Dict with keys:
                - transaction_type (required): NBS, RWL, RII, REW, PCH, XLC, CANCEL, REI, REINSTATE, etc.
                - start_date (required): Date of transaction (PolicyEvent.start_date)
                - premium (optional): Premium amount
                - commission_rate (optional): Commission rate as decimal
                - actual_commission (optional): Actual commission paid
                - statement_month (optional): String in YYYY-MM format
                - line_of_business_id (optional): LOB foreign key
                - insurance_company_id (optional): Insurance company foreign key
                - transaction_date (optional): Date transaction actually occurred
        
        Returns:
            PolicyEvent instance (flushed but not committed)
        
        Raises:
            ValueError: Invalid transaction type or missing required fields
        """
        # 1. Validate required fields
        transaction_type = event_data.get('transaction_type')
        if not transaction_type:
            raise ValueError("transaction_type is required")
        
        transaction_type = transaction_type.upper()

        # Guard: non-NBS events cannot be created on an unissued policy (quote).
        # Issue the policy first, then add events.
        if transaction_type != 'NBS' and getattr(policy, 'issued_at', None) is None:
            raise ValueError(
                'Cannot create events on an unissued policy. Issue the policy first.'
            )

        start_date = event_data.get('start_date')
        if not start_date:
            raise ValueError("start_date is required")
        
        # Convert start_date to date object if needed
        if isinstance(start_date, str):
            try:
                start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
            except ValueError:
                raise ValueError("start_date must be in YYYY-MM-DD format")
        
        # 2. Handle statement_month - convert to date object with day 18
        statement_month = event_data.get('statement_month')
        statement_month_date = None
        if statement_month:
            if isinstance(statement_month, date):
                statement_month_date = statement_month
            elif isinstance(statement_month, str):
                # Parse various formats to date with day 18
                if re.match(r'^\d{4}-\d{2}-\d{2}$', statement_month):
                    # Already YYYY-MM-DD
                    statement_month_date = datetime.strptime(statement_month, '%Y-%m-%d').date()
                elif re.match(r'^\d{4}-\d{2}$', statement_month):
                    # YYYY-MM format, add day 18
                    statement_month_date = datetime.strptime(statement_month + '-18', '%Y-%m-%d').date()
                else:
                    raise ValueError("statement_month must be in YYYY-MM or YYYY-MM-DD format")
        
        # 3. Handle REW special case: Delete existing RWL events on the same date
        if transaction_type == 'REW':
            existing_rwl_events = PolicyEvent.query.filter(
                PolicyEvent.policy_id == policy.id,
                PolicyEvent.transaction_type == 'RWL',
                PolicyEvent.start_date == start_date
            ).all()
            
            for event in existing_rwl_events:
                # NULL FK references before deleting so DB constraints don't block us
                self._nullify_event_fk_references(event.id)
                db.session.delete(event)

            if existing_rwl_events:
                db.session.flush()
        
        # 4. Extract and validate premium
        premium_val = event_data.get('premium')
        if premium_val is not None:
            if isinstance(premium_val, (int, float)):
                premium_val = Decimal(str(premium_val))
            elif not isinstance(premium_val, Decimal):
                try:
                    premium_val = Decimal(str(premium_val))
                except:
                    premium_val = None

        # XLC (cancellation) return premiums must be zero or negative.
        # A positive value would indicate a charge rather than a refund.
        if transaction_type == 'XLC' and premium_val is not None and premium_val > 0:
            raise ValueError(
                'Cancellation (XLC) premium must be zero or negative (return/refund amount).'
            )
        
        # 5. Extract commission_rate
        commission_rate = event_data.get('commission_rate')
        if commission_rate is not None:
            if isinstance(commission_rate, (int, float)):
                commission_rate = Decimal(str(commission_rate))
            elif not isinstance(commission_rate, Decimal):
                try:
                    commission_rate = Decimal(str(commission_rate))
                except:
                    commission_rate = None
        
        # 6. Preserve explicitly-provided actual_commission; the new commission calculator
        #    (called after flush below) will override this with a structured calculation.
        actual_commission = event_data.get('actual_commission')
        if actual_commission is not None:
            if isinstance(actual_commission, (int, float)):
                actual_commission = Decimal(str(actual_commission))
            elif not isinstance(actual_commission, Decimal):
                try:
                    actual_commission = Decimal(str(actual_commission))
                except:
                    actual_commission = None
        # 7. Handle transaction_date
        transaction_date = event_data.get('transaction_date')
        if transaction_date and isinstance(transaction_date, str):
            try:
                transaction_date = datetime.strptime(transaction_date, '%Y-%m-%d').date()
            except ValueError:
                transaction_date = None
        
        # 7b. Handle expiry_date
        expiry_date = event_data.get('expiry_date')
        if expiry_date and isinstance(expiry_date, str):
            try:
                expiry_date = datetime.strptime(expiry_date, '%Y-%m-%d').date()
            except ValueError:
                expiry_date = None
        
        # 8. Create PolicyEvent
        # Convert statement_month_date to YYYY-MM string format for VARCHAR(7) column
        statement_month_str = None
        if statement_month_date:
            statement_month_str = statement_month_date.strftime('%Y-%m')
        
        event = PolicyEvent(
            policy_id=policy.id,
            client_customer_code=policy.client_customer_code,
            policy_number=policy.policy_number,
            transaction_type=transaction_type,
            transaction_category=self.TRANSACTION_CATEGORY_MAP.get(transaction_type),
            start_date=start_date,
            expiry_date=expiry_date,
            transaction_date=transaction_date,
            premium=premium_val,
            commission_rate=commission_rate,
            actual_commission=actual_commission,
            statement_month=statement_month_str,
            line_of_business_id=event_data.get('line_of_business_id') or policy.line_of_business_id,
            insurance_company_id=event_data.get('insurance_company_id') or policy.insurance_company_id,
            commission_agreement_id=event_data.get('commission_agreement_id') or policy.commission_agreement_id,
            branch_id=event_data.get('branch_id') or policy.branch_id,
            writing_user_id=event_data.get('writing_user_id') or policy.writing_user_id,
            notes=event_data.get('notes'),
        )
        
        db.session.add(event)
        db.session.flush()  # Get event.id before using it
        
        # 9. Run the three-way commission calculator.
        #     Priority: explicit commission_agreement_id → auto-matched CompanyAgreement
        #               Structure split: BrokerageBranchAgreement + UserCommissionAgreement
        #     If no CommissionCompanyAgreement is found for this company/LOB, raises
        #     CommissionCalculationError — callers must handle or let it propagate.
        #     NRW/LAP events carry no premium, skip the calculator entirely.
        # Skip commission calc for unissued NBS events (quotes) — commission runs at issue time.
        _is_unissued_nbs = (transaction_type == 'NBS' and getattr(policy, 'issued_at', None) is None)
        if transaction_type not in self.NO_COMMISSION_TYPES and not _is_unissued_nbs:
            from app.services.commission_calculator import CommissionCalculator
            # Prefer explicit user_id in event_data, then fall back to policy fields
            _calc_user_id = (
                event_data.get('user_id')
                or event_data.get('writing_user_id')
                or policy.writing_user_id
                or policy.servicing_user_id
            )
            CommissionCalculator.calculate_for_policy_event(
                event=event,
                user_id=_calc_user_id,
                commit=False  # caller owns the transaction
            )
        
        # 10. Create activity for this policy event
        try:
            activity_params = event_data.get('activity_params')
            create_activity_for_policy_event(policy, event, transaction_type, activity_params)
        except Exception as e:
            # Log error but don't fail the event creation
            print(f"Warning: Failed to create activity for policy event: {e}")
        
        # 11. Update policy.latest_premium based on transaction type
        if transaction_type in self.REPLACE_TYPES:
            # NBS/RWL/RII/REW: Replace baseline premium
            if premium_val is not None:
                policy.latest_premium = premium_val
        elif transaction_type in self.DELTA_TYPES:
            # PCH: Add delta to current premium
            current = policy.latest_premium or policy.premium or Decimal('0')
            if premium_val is not None:
                policy.latest_premium = current + premium_val
        
        # 12. Update policy.is_active, policy_status, and term_type based on transaction type
        if transaction_type in self.CANCEL_TYPES:
            # XLC/NRW/LAP: Mark policy as inactive
            policy.is_active = False
            policy.policy_status = self.POLICY_STATUS_MAP.get(transaction_type, 'cancelled')
            # Record effective cancellation date on the policy for XLC
            if transaction_type == 'XLC':
                policy.cancellation_date = start_date
        elif transaction_type in self.REINSTATE_TYPES:
            # REI: Mark policy as active again
            policy.is_active = True
            policy.policy_status = 'active'
        elif transaction_type in self.REPLACE_TYPES:
            # NBS/RWL/RII/REW: Ensure policy is active and set term_type
            policy.is_active = True
            policy.policy_status = 'active'
            if transaction_type == 'NBS':
                policy.term_type = 'NBS'
            else:
                # RWL/REW/RII are all renewal-family types — always RWL
                policy.term_type = 'RWL'
                policy.is_renewal = True
        
        # 13. Aggregate policy.actual_commission from all events
        total_actual_commission = db.session.query(
            func.sum(PolicyEvent.actual_commission)
        ).filter(
            PolicyEvent.policy_id == policy.id
        ).scalar() or Decimal('0')
        
        policy.actual_commission = total_actual_commission
        
        # 13b. Auto-fill client broker ownership on NBS/RWL if not already set
        if transaction_type in ('NBS', 'RWL', 'REW') and (policy.branch_id or policy.writing_user_id):
            from models import Client as _Client, Brokerage as _Brokerage
            _client = _Client.query.get(policy.client_customer_code)
            if _client and _client.branch_id is None:
                _client.branch_id       = policy.branch_id
                _client.writing_user_id = policy.writing_user_id
                # Resolve brokerage from branch
                if policy.branch_id:
                    from models import Branch as _Branch
                    _br = _Branch.query.get(policy.branch_id)
                    if _br:
                        _client.brokerage_id = _br.brokerage_id

        # 14. Update policy.events_json cache
        self._rebuild_events_json(policy)
        
        return event
    
    def rebuild_policy_state(self, policy: Policy) -> None:
        """
        Recalculate policy state from all existing events.
        Used after bulk imports or data restoration.
        
        Updates:
            - policy.latest_premium (from event sequence)
            - policy.is_active (from latest XLC/REI)
            - policy.actual_commission (SUM of all events)
            - policy.events_json (cache rebuild)
            - policy.is_renewal (from event history or policy number)
        """
        # Query all events for this policy, ordered by start_date
        events = PolicyEvent.query.filter(
            PolicyEvent.policy_id == policy.id
        ).order_by(
            PolicyEvent.start_date.asc(),
            PolicyEvent.id.asc()
        ).all()
        
        if not events:
            # No events — check if this term was superseded by a renewal
            policy.latest_premium = policy.premium or Decimal('0')
            policy.actual_commission = Decimal('0')
            policy.events_json = {}
            policy.is_renewal = self._determine_is_renewal(policy)
            policy.term_type = 'RWL' if policy.is_renewal else 'NBS'
            # A newer term for the same policy_number means this one was renewed
            newer_term = Policy.query.filter(
                Policy.policy_number == policy.policy_number,
                Policy.id != policy.id,
                Policy.start_date > policy.start_date
            ).first()
            if newer_term:
                policy.is_active = False
                policy.policy_status = 'renewed'
            else:
                policy.is_active = True
                policy.policy_status = 'active'
            return
        
        # Initialize state
        latest_premium = policy.premium or Decimal('0')
        is_active = True
        last_cancel_type = None
        
        # Process events in chronological order
        for event in events:
            tx_type = event.transaction_type.upper() if event.transaction_type else ''
            
            # Update premium based on transaction type
            if tx_type in self.REPLACE_TYPES:
                if event.premium is not None:
                    latest_premium = event.premium
            elif tx_type in self.DELTA_TYPES:
                if event.premium is not None:
                    latest_premium = latest_premium + event.premium
            
            # Update active state
            if tx_type in self.CANCEL_TYPES:
                is_active = False
                last_cancel_type = tx_type
            elif tx_type in self.REINSTATE_TYPES:
                is_active = True
                last_cancel_type = None
        
        # Apply calculated state
        policy.latest_premium = latest_premium
        policy.is_active = is_active
        
        # Derive policy_status from final event state
        if not is_active and last_cancel_type:
            policy.policy_status = self.POLICY_STATUS_MAP.get(last_cancel_type, 'cancelled')
        elif is_active:
            # Active from event history — check if superseded by a newer renewal term
            newer_term = Policy.query.filter(
                Policy.policy_number == policy.policy_number,
                Policy.id != policy.id,
                Policy.start_date > policy.start_date
            ).first()
            if newer_term:
                policy.is_active = False
                policy.policy_status = 'renewed'
            else:
                policy.policy_status = 'active'
        
        # Aggregate actual_commission
        total_actual_commission = sum(
            (event.actual_commission or Decimal('0')) for event in events
        )
        policy.actual_commission = total_actual_commission
        
        # Determine is_renewal from event history
        policy.is_renewal = self._determine_is_renewal(policy, events)
        policy.term_type = 'RWL' if policy.is_renewal else 'NBS'

        # Preserve pending status for unissued quotes: event replay would set 'active'
        # but an unissued policy should always remain 'pending'.
        if getattr(policy, 'issued_at', None) is None:
            policy.policy_status = 'pending'

        # Rebuild events_json cache
        self._rebuild_events_json(policy)
    
    def _determine_is_renewal(self, policy: Policy, events: Optional[List[PolicyEvent]] = None) -> bool:
        """
        Determine if policy is a renewal based on:
        1. Another policy with same policy_number but earlier start_date exists
        2. First event transaction_type is not NBS (fallback)
        
        Args:
            policy: Policy instance to check
            events: Optional list of events (already queried); if None, will query
        
        Returns:
            True if renewal, False if new business
        """
        # Check if another policy with same policy_number and earlier start_date exists
        if policy.policy_number:
            earlier_policy = Policy.query.filter(
                Policy.policy_number == policy.policy_number,
                Policy.id != policy.id,
                Policy.start_date < policy.start_date
            ).first()
            
            if earlier_policy:
                return True
        
        # Fallback: Check first event transaction_type
        if events is None:
            events = PolicyEvent.query.filter(
                PolicyEvent.policy_id == policy.id
            ).order_by(
                PolicyEvent.start_date.asc(),
                PolicyEvent.id.asc()
            ).all()
        
        if events:
            first_event = events[0]
            tx_type = first_event.transaction_type.upper() if first_event.transaction_type else ''
            # If not NBS, consider it a renewal
            return tx_type != 'NBS'
        
        # No events and no earlier policy = new business
        return False
    
    def _nullify_event_fk_references(self, event_id: int) -> None:
        """
        Explicitly NULL out all FK references to a PolicyEvent before deleting it.
        This guards against databases where ON DELETE SET NULL DDL was not applied.
        """
        db.session.query(CommissionCalculation).filter_by(
            policy_event_id=event_id
        ).update({'policy_event_id': None}, synchronize_session=False)

        db.session.query(BillingLedger).filter_by(
            policy_event_id=event_id
        ).update({'policy_event_id': None}, synchronize_session=False)

        db.session.query(StatementItem).filter_by(
            policy_event_id=event_id
        ).update({'policy_event_id': None}, synchronize_session=False)

    def delete_event(self, event: PolicyEvent) -> None:
        """
        Delete event and recalculate parent policy state.
        For NBS events, also deletes the policy record since NBS creates the policy.
        For RWL events, also deletes the policy record since RWL creates a new policy term,
        and reactivates the previous policy term.
        
        Args:
            event: PolicyEvent to delete
        """
        policy = Policy.query.get(event.policy_id)
        transaction_type = event.transaction_type.upper()

        # Always NULL FK references before deleting so DB constraints don't block us
        self._nullify_event_fk_references(event.id)

        # If deleting an NBS event, delete the entire policy
        # NBS is the event that creates the policy, so without it the policy shouldn't exist
        if transaction_type == 'NBS':
            # Check if this is the only event on the policy
            event_count = PolicyEvent.query.filter_by(policy_id=policy.id).count()
            
            if event_count == 1:
                # Only one event (the NBS), delete the entire policy
                db.session.delete(event)
                if policy:
                    db.session.delete(policy)
                db.session.flush()
            else:
                # Multiple events exist - this shouldn't normally happen with proper NBS usage
                # but handle it by just deleting the event and rebuilding
                db.session.delete(event)
                db.session.flush()
                if policy:
                    self.rebuild_policy_state(policy)
        elif transaction_type == 'RWL':
            # RWL creates a new policy term, so deleting it should:
            # 1. Delete the new policy term
            # 2. Reactivate the previous policy term
            
            # Check if this is the only event on this policy (should be for clean RWL)
            event_count = PolicyEvent.query.filter_by(policy_id=policy.id).count()
            
            if event_count == 1 and policy:
                # Find the previous policy term (same policy_number, earlier start_date, inactive)
                previous_policy = Policy.query.filter(
                    Policy.policy_number == policy.policy_number,
                    Policy.id != policy.id,
                    Policy.is_active == False,
                    Policy.start_date < policy.start_date
                ).order_by(Policy.start_date.desc()).first()
                
                # Delete the renewal policy and event
                db.session.delete(event)
                db.session.delete(policy)
                db.session.flush()
                
                # Reactivate the previous policy term
                if previous_policy:
                    previous_policy.is_active = True
                    previous_policy.policy_status = 'active'
                    db.session.flush()
            else:
                # Multiple events on this renewal term - just delete the event and rebuild
                db.session.delete(event)
                db.session.flush()
                if policy:
                    self.rebuild_policy_state(policy)
        else:
            # Normal event deletion - just remove event and rebuild policy state
            db.session.delete(event)
            db.session.flush()
            if policy:
                self.rebuild_policy_state(policy)
    
    def _rebuild_events_json(self, policy: Policy) -> None:
        """
        Rebuild policy.events_json cache from all events.
        
        Events are sorted sequentially by:
        1. transaction_date (if available) - when the transaction actually occurred
        2. start_date (fallback) - when coverage began
        3. id (tiebreaker) - for same-day transactions
        
        Args:
            policy: Policy instance to update
        """
        events = PolicyEvent.query.filter(
            PolicyEvent.policy_id == policy.id
        ).order_by(
            PolicyEvent.transaction_date.asc().nullslast(),
            PolicyEvent.start_date.asc().nullslast(),
            PolicyEvent.id.asc()
        ).all()
        
        if not events:
            policy.events_json = {}
            return
        
        # Build events array
        events_list = []
        for event in events:
            # Handle dates - convert to ISO string
            start_date_str = event.start_date.isoformat() if event.start_date else None
            transaction_date_str = event.transaction_date.isoformat() if event.transaction_date else None
            expiry_date_str = event.expiry_date.isoformat() if event.expiry_date else None
            
            # Handle statement_month - it should be a string, but convert if it's a date object
            if event.statement_month:
                if isinstance(event.statement_month, date):
                    statement_month_str = event.statement_month.isoformat()[:7]  # Get YYYY-MM part
                else:
                    statement_month_str = str(event.statement_month)[:7] if event.statement_month else None
            else:
                statement_month_str = None
            
            events_list.append({
                'id': event.id,
                'policy_number': event.policy_number,
                'transaction_type': event.transaction_type,
                'start_date': start_date_str,
                'expiry_date': expiry_date_str,
                'transaction_date': transaction_date_str,
                'premium': float(event.premium) if event.premium else None,
                'commission_rate': float(event.commission_rate) if event.commission_rate else None,
                'actual_commission': float(event.actual_commission) if event.actual_commission else None,
                'statement_month': statement_month_str,
                'line_of_business_id': event.line_of_business_id,
                'insurance_company_id': event.insurance_company_id,
                'notes': event.notes,
            })
        
        # Store as dict (JSON column will serialize it)
        policy.events_json = {
            'events': events_list,
            'is_active': policy.is_active,
            'latest_premium': float(policy.latest_premium) if policy.latest_premium else 0
        }


# Convenience function for backward compatibility
def rebuild_policy_state(policy: Policy) -> None:
    """
    Backward compatibility wrapper for rebuild_policy_state.
    
    Args:
        policy: Policy instance to rebuild state for
    """
    handler = PolicyEventHandler()
    handler.rebuild_policy_state(policy)


def create_activity_for_policy_event(policy: Policy, event: PolicyEvent, transaction_type: str, 
                                      activity_params: dict = None) -> None:
    """
    Create a ClientActivity when a policy event occurs.
    This provides a client-centric view of policy changes.
    
    Args:
        policy: Policy instance
        event: PolicyEvent instance
        transaction_type: Transaction type (NBS, RWL, PCH, XLC, etc.)
        activity_params: Optional dict with status, priority, description, follow_up_date
    """
    from models import ClientActivity

    # Map transaction types to activity types and titles
    activity_mapping = {
        'NBS': {
            'activity_type': 'policy_change',
            'title': 'New Policy Created',
            'description': f'New policy {policy.policy_number} created'
        },
        'RWL': {
            'activity_type': 'policy_renewal',
            'title': 'Policy Renewed',
            'description': f'Policy {policy.policy_number} renewed'
        },
        'RII': {
            'activity_type': 'policy_renewal',
            'title': 'Policy Renewed (Insurer)',
            'description': f'Policy {policy.policy_number} renewed with insurer changes'
        },
        'REW': {
            'activity_type': 'policy_renewal',
            'title': 'Policy Rewritten',
            'description': f'Policy {policy.policy_number} rewritten'
        },
        'PCH': {
            'activity_type': 'policy_change',
            'title': 'Policy Changed',
            'description': f'Policy {policy.policy_number} modified (premium change)'
        },
        'XLC': {
            'activity_type': 'policy_cancellation',
            'title': 'Policy Cancelled',
            'description': f'Policy {policy.policy_number} cancelled'
        },
        'CANCEL': {
            'activity_type': 'policy_cancellation',
            'title': 'Policy Cancelled',
            'description': f'Policy {policy.policy_number} cancelled'
        },
        'REI': {
            'activity_type': 'policy_change',
            'title': 'Policy Reinstated',
            'description': f'Policy {policy.policy_number} reinstated'
        },
        'REINSTATE': {
            'activity_type': 'policy_change',
            'title': 'Policy Reinstated',
            'description': f'Policy {policy.policy_number} reinstated'
        },
        'REINSTATEMENT': {
            'activity_type': 'policy_change',
            'title': 'Policy Reinstated',
            'description': f'Policy {policy.policy_number} reinstated'
        }
    }
    
    mapping = activity_mapping.get(transaction_type.upper())
    if not mapping:
        # For unknown transaction types, create a generic policy_change activity
        mapping = {
            'activity_type': 'policy_change',
            'title': f'Policy Updated ({transaction_type})',
            'description': f'Policy {policy.policy_number} updated with transaction type {transaction_type}'
        }
    
    # Get current user if available
    current_user = None
    try:
        from app.auth import get_current_user
        current_user = get_current_user()
    except:
        # No request context or auth not available
        pass
    
    # Use provided activity params or defaults
    if activity_params is None:
        activity_params = {}
    
    # Create activity
    activity = ClientActivity(
        activity_type=mapping['activity_type'],
        source='system',
        title=mapping['title'],
        description=activity_params.get('description', mapping['description']),
        status=activity_params.get('status', 'closed'),
        priority=activity_params.get('priority', 'low'),
        follow_up_date=activity_params.get('follow_up_date'),
        client_customer_code=policy.client_customer_code,
        related_policy_id=policy.id,
        created_by_user_id=current_user.id if current_user else None
    )
    
    db.session.add(activity)
    # Note: Not committing here - let the caller commit the transaction


# ─────────────────────────────────────────────────────────────────────────────
# API-facing wrappers (PolicyEventError + PolicyEventService)
# ─────────────────────────────────────────────────────────────────────────────
"""
Policy Event Service
====================
Business logic for PolicyEvent creation.

Routes in ``app/api/policy_event.py`` are thin: they parse the request,
call this service, then serialise and return the response.  All DB-touching
logic lives here.

Design notes
------------
* Methods flush but do **not** commit — committing is the route's
  responsibility so that the DB write and HTTP response stay coupled.
* ``PolicyEventError`` carries a ``status_code`` so the route can map it to
  the right HTTP status without inspecting the message text.
* Directory creation (a post-commit filesystem side-effect) is intentionally
  kept in the route, not here.
"""

import logging
from datetime import date
from typing import Optional, Tuple

import models
from app.extensions import db
from app.services import ledger_service

logger = logging.getLogger(__name__)


class PolicyEventError(Exception):
    """Raised for expected policy-event failures (bad input, conflicts, etc.)."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


class PolicyEventService:
    """Service layer for creating and managing policy events.

    All public methods flush the session but do **not** commit — that is the
    caller's responsibility.
    """

    # Fields required for every event type
    # expiry_date is intentionally excluded — it is only meaningful for NBS/RWL and is
    # optional for endorsements (PCH), cancellations (XLC/NRW/LAP) and reinstatements (REI).
    _BASE_REQUIRED = ['transaction_type', 'start_date', 'premium', 'statement_month']

    # Extra fields required only for NBS (creates a brand-new policy)
    _NBS_REQUIRED = ['client_customer_code', 'policy_number', 'insurance_company_id', 'line_of_business_id']

    # ── Private helpers ────────────────────────────────────────────────────

    @staticmethod
    def _parse_date(value, field_name: str) -> date:
        """Coerce *value* to a :class:`datetime.date`; raise :class:`PolicyEventError` on failure."""
        if isinstance(value, date):
            return value
        try:
            return date.fromisoformat(str(value))
        except (ValueError, TypeError):
            raise PolicyEventError(f"Invalid date format for '{field_name}': expected YYYY-MM-DD")

    @classmethod
    def _validate_base(cls, data: dict) -> None:
        """Raise :class:`PolicyEventError` if any base-required fields are absent."""
        missing = [f for f in cls._BASE_REQUIRED if f not in data]
        if missing:
            raise PolicyEventError(f"Missing required fields: {', '.join(missing)}")

    # ── Public API ─────────────────────────────────────────────────────────

    @classmethod
    def create_new_business(
        cls,
        data: dict,
        current_user=None,
    ) -> Tuple[models.Policy, models.PolicyEvent]:
        """Create a new :class:`~models.Policy` and its ``NBS`` :class:`~models.PolicyEvent`.

        Args:
            data:         Validated request payload (dict).
            current_user: Authenticated :class:`~models.User`, or ``None`` for anonymous/system
                          operations.

        Returns:
            ``(policy, event)`` — both flushed but not yet committed.

        Raises:
            :class:`PolicyEventError`: Validation failure, duplicate policy number, or
                                       client not found.
        """
        # Avoid circular import: PolicySchema imports db which imports extensions
        from app.api.schemas import PolicySchema

        cls._validate_base(data)

        missing_nbs = [f for f in cls._NBS_REQUIRED if f not in data]
        if missing_nbs:
            raise PolicyEventError(f"NBS requires: {', '.join(missing_nbs)}")

        # Client must exist
        client = models.Client.query.get(data['client_customer_code'])
        if not client:
            raise PolicyEventError(
                f"Client {data['client_customer_code']} not found",
                status_code=404,
            )

        # Policy number must be unique
        if models.Policy.query.filter_by(policy_number=data['policy_number']).first():
            raise PolicyEventError(f"Policy number {data['policy_number']} already exists")

        # Date parsing
        start_date = cls._parse_date(data['start_date'], 'start_date')
        expiry_date = cls._parse_date(data['expiry_date'], 'expiry_date')
        tx_date_raw = data.get('transaction_date')
        transaction_date = cls._parse_date(tx_date_raw, 'transaction_date') if tx_date_raw else start_date

        # Branch / writing-user resolution: explicit payload values take precedence
        branch_id = data.get('branch_id') or (current_user.branch_id if current_user else None)
        writing_user_id = data.get('writing_user_id') or (current_user.id if current_user else None)
        commission_agreement_id = data.get('commission_agreement_id')
        commission_rate = float(data.get('commission_rate') or 0)

        # Build policy via schema (handles field coercions and relationships)
        policy_schema = PolicySchema()
        policy = policy_schema.load(
            {
                'policy_number': data['policy_number'],
                'client_customer_code': data['client_customer_code'],
                'insurance_company_id': data['insurance_company_id'],
                'line_of_business_id': data['line_of_business_id'],
                'start_date': start_date,
                'expiry_date': expiry_date,
                'premium': data['premium'],
                'latest_premium': data['premium'],
                'commission_rate': commission_rate,
                'commission_agreement_id': commission_agreement_id,
                'branch_id': branch_id,
                'writing_user_id': writing_user_id,
                'is_active': True,
                'is_renewal': False,
                'term_type': 'NBS',
                'policy_status': 'pending',  # unissued quote — issue() sets 'active'
            },
            session=db.session,
        )
        db.session.add(policy)
        db.session.flush()  # materialise policy.id before creating the event

        event_data: dict = {
            'transaction_type': 'NBS',
            'start_date': start_date,
            'expiry_date': expiry_date,
            'transaction_date': transaction_date,
            'premium': float(data['premium']),
            'commission_rate': commission_rate,
            'commission_agreement_id': commission_agreement_id,
            'statement_month': data['statement_month'],
            'user_id': current_user.id if current_user else None,
        }
        if 'activity' in data:
            event_data['activity_params'] = data['activity']

        handler = PolicyEventHandler()
        event = handler.create_event(policy=policy, event_data=event_data)

        # Ledger entries only apply to issued (non-quote) policies
        if getattr(policy, 'issued_at', None) is not None:
            ledger_service.write_transaction_entries(policy, event)

        return policy, event

    @classmethod
    def create_event(
        cls,
        data: dict,
        current_user=None,
    ) -> Tuple[models.Policy, models.PolicyEvent]:
        """Add a non-NBS event to an existing :class:`~models.Policy`.

        Args:
            data:         Validated request payload (dict).
                          Must include ``policy_id``.
            current_user: Authenticated :class:`~models.User`, or ``None``.

        Returns:
            ``(policy, event)`` — both flushed but not yet committed.

        Raises:
            :class:`PolicyEventError`: Missing ``policy_id`` or policy not found.
        """
        cls._validate_base(data)

        if 'policy_id' not in data:
            raise PolicyEventError("policy_id required for non-NBS events")

        policy = models.Policy.query.get(data['policy_id'])
        if not policy:
            raise PolicyEventError(f"Policy {data['policy_id']} not found", status_code=404)

        tx_type = data['transaction_type'].upper()
        start_date = cls._parse_date(data['start_date'], 'start_date')
        expiry_date = cls._parse_date(data['expiry_date'], 'expiry_date')
        tx_date_raw = data.get('transaction_date')
        transaction_date = cls._parse_date(tx_date_raw, 'transaction_date') if tx_date_raw else start_date

        handler = PolicyEventHandler()
        event = handler.create_event(
            policy=policy,
            event_data={
                'transaction_type': tx_type,
                'start_date': start_date,
                'expiry_date': expiry_date,
                'transaction_date': transaction_date,
                'premium': float(data['premium']),
                'commission_rate': float(data.get('commission_rate', 0)),
                'commission_agreement_id': data.get('commission_agreement_id'),
                'statement_month': data['statement_month'],
                'notes': data.get('notes'),
                'user_id': current_user.id if current_user else None,
                'activity_params': data.get('activity'),
            },
        )

        ledger_service.write_transaction_entries(policy, event)

        return policy, event

