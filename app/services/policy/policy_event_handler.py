"""
PolicyEventHandler — Core business logic for PolicyTransaction lifecycle management.
==============================================================================
This module is the single source of truth for all policy-transaction business logic.

Schema notes
------------
* ``Client`` uses ``customer_code`` (String(6)) as primary key — not an integer id.
* ``PolicyTransaction.statement_month`` is String(7) in ``YYYY-MM`` format.
* ``PolicyTerm`` fields: ``latest_premium``, ``is_active``, ``actual_commission``,
  ``events_json``, ``is_renewal``.

Commission system integration
------------------------------
When a ``PolicyTransaction`` is created, ``CommissionCalculator`` is invoked to apply
the three-way split (brokerage / branch / user) using ``BrokerageBranchAgreements``
and ``UserCommissionAgreements``.  Every transaction that carries a premium *must* be
tied to a ``CommissionCompanyAgreement``; if none is configured for the transaction's
company/LOB combination, ``CommissionCalculationError`` is raised.

``event_data.user_id`` records the processing operator. Commissions belong to
the assigned writing agent, independently of the operator.

Note: this module's class/function names (``PolicyEventHandler``,
``create_activity_for_policy_event``) are kept for backward compatibility with
existing import sites even though the underlying model is now ``PolicyTransaction``
(``PolicyEvent`` was dropped in the Phase C rewrite — see
``design_docs/policy/POLICY_LIFECYCLE_REWRITE_PLAN.md``).
"""

from __future__ import annotations

import logging
from decimal import Decimal
from datetime import datetime
from typing import Dict, List

from models import (
    db, PolicyTerm, PolicyTransaction, AutoPolicy, HomePolicy,
    CommissionCompanyAgreement,
)
from app.services.policy import history_service
from app.services.policy.confirmation_service import confirmation_status, is_financially_ready

logger = logging.getLogger(__name__)


class PolicyEventHandler:
    """Core engine for PolicyTransaction lifecycle management.

    Handles:
    - Transaction creation with transaction-type business logic
    - Premium calculations (replace vs delta)
    - Active-state management (cancellations and reinstatements)
    - Commission calculations and aggregations
    - REW special case (deleting existing RWL transactions on the same date)
    - Policy state reconstruction from transaction history
    """

    # Transaction type categories
    REPLACE_TYPES     = {'NBS', 'RWL', 'RII', 'REW'}   # Replace baseline premium
    DELTA_TYPES       = {'PCH'}                          # Add delta to current premium
    CANCEL_TYPES      = {'XLC', 'NRW', 'LAP'}           # Mark policy as inactive
    REINSTATE_TYPES   = {'REI'}                          # Mark policy as active

    # Maps transaction_type → transaction_category stored on PolicyTransaction
    TRANSACTION_CATEGORY_MAP = {
        'NBS': 'inception',       'RWL': 'inception',   'REW': 'inception',
        'PCH': 'endorsement',
        'RII': 'inception',       'REI': 'reinstatement',
        'XLC': 'cancellation',
        'NRW': 'non_renewal',     'LAP': 'non_renewal',
    }

    # Maps transaction_type → policy_status value
    POLICY_STATUS_MAP = {
        'XLC': 'cancelled',
        'NRW': 'non_renewed',
        'LAP': 'lapsed',
        'REI': 'active',
    }

    # Maps PolicyTerm.policy_status → the linked AutoPolicy's narrower
    # quote/active/cancelled/expired vocabulary (Finding #3 fix — keeps the
    # Auto Policy module's status from drifting out of step with the main
    # Policy once bound, since PolicyTerm is the lifecycle source of truth).
    AUTO_POLICY_STATUS_MAP = {
        'active': 'active',
        'cancelled': 'cancelled',
        'non_renewed': 'cancelled',
        'lapsed': 'cancelled',
    }

    # Same mapping, for the linked HomePolicy's quote/active/cancelled/expired
    # vocabulary — mirrors AUTO_POLICY_STATUS_MAP exactly for Home/Auto parity.
    HOME_POLICY_STATUS_MAP = {
        'active': 'active',
        'cancelled': 'cancelled',
        'non_renewed': 'cancelled',
        'lapsed': 'cancelled',
    }

    # ------------------------------------------------------------------
    # Event creation
    # ------------------------------------------------------------------

    def create_event(self, policy: PolicyTerm, event_data: Dict) -> PolicyTransaction:
        """Create a ``PolicyTransaction`` and atomically update policy state.

        Args:
            policy:     ``PolicyTerm`` instance to attach the event to.
            event_data: Dict with keys:

                * ``transaction_type`` *(required)* — NBS, RWL, RII, REW, PCH,
                  XLC, REI, NRW, LAP, etc.
                * ``start_date`` *(required)* — date of transaction.
                * ``premium`` — premium amount.
                * ``commission_rate`` — rate as decimal.
                * ``actual_commission`` — actual commission paid.
                * ``statement_month`` — string in ``YYYY-MM`` format.
                * ``line_of_business_id`` — LOB foreign key.
                * ``insurance_company_id`` — insurance company foreign key.
                * ``transaction_date`` — when the transaction actually occurred.
                * ``expiry_date`` — coverage expiry date.

        Returns:
            ``PolicyTransaction`` instance (flushed but not committed).

        Raises:
            ValueError: Invalid transaction type or missing required fields.
        """
        history_service.require_current_term(policy)
        # 1. Validate required fields
        transaction_type = event_data.get('transaction_type')
        if not transaction_type:
            raise ValueError("transaction_type is required")
        transaction_type = transaction_type.upper()
        if transaction_type not in PolicyTransaction.TRANSACTION_TYPES:
            raise ValueError(f"Unsupported transaction_type: {transaction_type}")

        # Non-NBS events cannot be created on an unissued policy (quote).
        if transaction_type != 'NBS' and getattr(policy, 'issued_at', None) is None:
            raise ValueError(
                'Cannot create events on an unissued policy. Issue the policy first.'
            )

        start_date = event_data.get('start_date')
        if not start_date:
            raise ValueError("start_date is required")
        if isinstance(start_date, str):
            try:
                start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
            except ValueError:
                raise ValueError("start_date must be in YYYY-MM-DD format")

        # 3. REW special case: delete existing RWL transactions on the same date.
        if transaction_type == 'REW':
            existing_rwl = PolicyTransaction.query.filter(
                PolicyTransaction.policy_id == policy.id,
                PolicyTransaction.transaction_type == 'RWL',
                PolicyTransaction.start_date == start_date,
            ).all()
            for ev in existing_rwl:
                history_service.require_mutable_transaction(ev)
                from models import AutoChangeLog, HomePolicyChangeLog, CommercialCoverageChangeLog
                if any(model.query.filter_by(linked_policy_event_id=ev.id).first() for model in (
                    AutoChangeLog, HomePolicyChangeLog, CommercialCoverageChangeLog,
                )):
                    raise history_service.PolicyHistoryError(
                        "A renewal linked to coverage changes cannot be replaced by a rewrite. Use an audited correction."
                    )
            for ev in existing_rwl:
                history_service.audit_history("replace", "policy_transaction", ev.id, history_service.row_snapshot(ev))
                history_service.delete_transaction_ledger(ev)
                db.session.delete(ev)
            if existing_rwl:
                db.session.flush()

        # 4. Extract and validate premium.
        from app.api.schemas import TransactionFinancialInputsSchema
        financial_inputs = TransactionFinancialInputsSchema().load({
            'premium': event_data.get('premium'),
            'commission_rate': event_data.get('commission_rate'),
            'actual_commission': event_data.get('actual_commission'),
            'statement_month': event_data.get('statement_month'),
        })
        premium_val = financial_inputs['premium']
        statement_month_str = financial_inputs['statement_month']

        # XLC return premiums must be zero or negative.
        if transaction_type == 'XLC' and premium_val is not None and premium_val > 0:
            raise ValueError(
                'Cancellation (XLC) premium must be zero or negative (return/refund amount).'
            )

        # 5. Extract commission_rate.
        commission_rate = financial_inputs['commission_rate']

        resolved_agreement_id = event_data.get('commission_agreement_id') or policy.commission_agreement_id
        if commission_rate is None and resolved_agreement_id:
            # Callers (e.g. PolicyActionDialog) only send commission_agreement_id, never
            # a rate — derive the displayed rate from the actual agreement so it's never
            # NULL/stale relative to what the commission calculator below applies.
            _agreement = CommissionCompanyAgreement.query.get(resolved_agreement_id)
            if _agreement:
                commission_rate = _agreement.commission_rate

        # 6. Preserve explicitly-provided actual_commission.
        actual_commission = financial_inputs['actual_commission']

        # 7. Parse transaction_date.
        transaction_date = event_data.get('transaction_date')
        if transaction_date and isinstance(transaction_date, str):
            try:
                transaction_date = datetime.strptime(transaction_date, '%Y-%m-%d').date()
            except ValueError:
                transaction_date = None

        # 7b. Parse expiry_date.
        expiry_date = event_data.get('expiry_date')
        if expiry_date and isinstance(expiry_date, str):
            try:
                expiry_date = datetime.strptime(expiry_date, '%Y-%m-%d').date()
            except ValueError:
                expiry_date = None

        # 8. Create PolicyTransaction.
        transaction = PolicyTransaction(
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
            line_of_business_id=(
                event_data.get('line_of_business_id') or policy.line_of_business_id
            ),
            insurance_company_id=(
                event_data.get('insurance_company_id') or policy.insurance_company_id
            ),
            commission_agreement_id=resolved_agreement_id,
            branch_id=policy.branch_id,
            writing_user_id=policy.writing_user_id,
            processed_by_user_id=event_data.get('user_id'),
            notes=event_data.get('notes'),
            status='pending',
        )
        transaction.status = confirmation_status(policy, transaction)
        db.session.add(transaction)
        db.session.flush()  # Materialise transaction.id

        # 9. Only complete financial transactions allocate commission.
        if is_financially_ready(policy, transaction):
            from app.services.commissions.commission_calculator import CommissionCalculator
            _calc_user_id = history_service.writing_user(policy)
            CommissionCalculator.calculate_for_transaction(
                transaction=transaction,
                user_id=_calc_user_id,
                commit=False,
            )

        # 10. Create activity for this policy transaction.
        try:
            activity_params = event_data.get('activity_params')
            create_activity_for_policy_event(policy, transaction, transaction_type, activity_params)
        except Exception:
            logger.warning(
                "Failed to create activity for policy transaction %s", transaction.id, exc_info=True
            )

        self.rebuild_policy_state(policy)

        # 13b. Auto-fill client broker ownership on NBS/RWL/REW if not already set.
        if transaction_type in ('NBS', 'RWL', 'REW') and (
            policy.branch_id or policy.writing_user_id
        ):
            from models import Client as _Client
            _client = _Client.query.get(policy.client_customer_code)
            if _client and _client.branch_id is None:
                _client.branch_id = policy.branch_id
                _client.writing_user_id = policy.writing_user_id
                if policy.branch_id:
                    from models import Branch as _Branch
                    _br = _Branch.query.get(policy.branch_id)
                    if _br:
                        _client.brokerage_id = _br.brokerage_id

        return transaction

    # ------------------------------------------------------------------
    # State reconstruction
    # ------------------------------------------------------------------

    def rebuild_policy_state(self, policy: PolicyTerm) -> None:
        """Recalculate policy state from all existing events.

        Used after bulk imports or data restoration.  Updates:

        * ``policy.latest_premium``
        * ``policy.is_active``
        * ``policy.actual_commission``
        * ``policy.events_json``
        * ``policy.is_renewal``
        """
        identity, _ = history_service.lock_term(policy)
        is_current = identity.current_term_id == policy.id
        db.session.flush()
        events = PolicyTransaction.query.filter(
            PolicyTransaction.policy_id == policy.id,
            PolicyTransaction.deleted_at.is_(None),
        ).order_by(
            PolicyTransaction.start_date.asc().nullsfirst(),
            PolicyTransaction.id.asc(),
        ).all()

        latest_premium = policy.premium or Decimal('0')
        is_active = True
        last_cancel_type = None
        cancellation_date = None

        for event in events:
            tx_type = event.transaction_type.upper() if event.transaction_type else ''
            if tx_type in self.REPLACE_TYPES:
                if event.premium is not None:
                    latest_premium = event.premium
            elif tx_type in self.DELTA_TYPES:
                if event.premium is not None:
                    latest_premium = latest_premium + event.premium
            if tx_type in self.CANCEL_TYPES:
                is_active = False
                last_cancel_type = tx_type
                cancellation_date = event.start_date if tx_type == 'XLC' else None
            elif tx_type in self.REINSTATE_TYPES or tx_type in self.REPLACE_TYPES:
                is_active = True
                last_cancel_type = None
                cancellation_date = None

        policy.latest_premium = latest_premium
        policy.is_active = is_active if is_current else False

        if not is_current:
            policy.policy_status = 'renewed'
        elif not is_active and last_cancel_type:
            policy.policy_status = self.POLICY_STATUS_MAP.get(last_cancel_type, 'cancelled')
        elif is_active:
            policy.policy_status = 'active'

        policy.actual_commission = sum(
            (ev.actual_commission or Decimal('0')) for ev in events
        )
        policy.cancellation_date = cancellation_date
        # Term origin belongs to the chain transition, not the last restatement.
        if policy.term_type not in {'NBS', 'RWL'}:
            origin = next((ev.transaction_type for ev in events if ev.transaction_type in {'NBS', 'RWL'}), None)
            policy.term_type = origin or ('RWL' if policy.is_renewal else 'NBS')
        policy.is_renewal = policy.term_type == 'RWL'

        # Unissued quotes must remain 'pending' regardless of event replay.
        if getattr(policy, 'issued_at', None) is None:
            policy.policy_status = 'pending'

        self._sync_identity_current_term(policy)
        if is_current:
            self._sync_auto_policy_status(policy)
            self._sync_home_policy_status(policy)
        self._rebuild_events_json(policy, events)

    # ------------------------------------------------------------------
    # Event deletion
    # ------------------------------------------------------------------

    def delete_event(self, event: PolicyTransaction) -> None:
        """Delete a transaction and recalculate parent policy state.

        * **NBS** — deletes the policy record (NBS creates the policy).
        * **RWL** — deletes the renewal term and reactivates the prior term.
        * All others — removes the transaction and rebuilds policy state.
        """
        policy = history_service.require_mutable_transaction(event)
        transaction_type = event.transaction_type.upper()
        if transaction_type in ('NBS', 'RWL'):
            if PolicyTransaction.query.filter(
                PolicyTransaction.policy_id == policy.id, PolicyTransaction.id != event.id,
            ).first():
                raise history_service.PolicyHistoryError(
                    f"Delete the other transactions before deleting this {transaction_type} inception transaction."
                )
            history_service.delete_term(policy)
            return
        before = {
            "transaction": history_service.row_snapshot(event),
            "ledger": [history_service.row_snapshot(row) for row in event.ledger_entries],
            "allocations": [history_service.row_snapshot(row) for row in event.allocations],
        }
        self._revert_auto_change_if_linked(event)
        self._revert_home_change_if_linked(event)
        from models import CommercialCoverageChangeLog
        if CommercialCoverageChangeLog.query.filter_by(linked_policy_event_id=event.id).first():
            raise history_service.PolicyHistoryError(
                "This transaction has a linked commercial coverage change. Use its correction workflow; deletion is not supported."
            )
        history_service.delete_transaction_ledger(event)
        db.session.delete(event)
        db.session.flush()
        self.rebuild_policy_state(policy)
        history_service.audit_history("delete", "policy_transaction", event.id, before)

    def _revert_auto_change_if_linked(self, event: PolicyTransaction) -> None:
        """If event has a linked AutoChangeLog, reverse its effect and delete the log.

        Raises ValueError if that log isn't the most recent one for its policy —
        reversing it would corrupt whatever a newer change did on top of it.
        """
        import models as _models
        from app.services.auto_policy.state_service import AutoPolicyStateService

        logs = _models.AutoChangeLog.query.filter_by(linked_policy_event_id=event.id).order_by(
            _models.AutoChangeLog.id.desc(),
        ).all()
        for log in logs:
            _models.AutoPolicy.query.filter_by(id=log.auto_policy_id).with_for_update().one()
            if not AutoPolicyStateService.is_latest_change_log(log.id):
                raise ValueError(
                    "Cannot delete this event: a newer auto policy change exists on top of it. Undo that change first."
                )
            AutoPolicyStateService.undo_change_log(log.id)
            db.session.flush()

    def _revert_home_change_if_linked(self, event: PolicyTransaction) -> None:
        from models import HomePolicyChangeLog
        from app.services.home_policy.state_service import HomePolicyStateService

        logs = HomePolicyChangeLog.query.filter_by(linked_policy_event_id=event.id).all()
        for log in sorted(logs, key=lambda row: row.id, reverse=True):
            HomePolicy.query.filter_by(id=log.home_policy_id).with_for_update().one()
            if not HomePolicyStateService.is_latest_change_log(log.id):
                raise history_service.PolicyHistoryError(
                    "Cannot delete this event: a newer Home policy change exists. Undo newer changes first."
                )
            if log.before_state is not None:
                HomePolicyStateService.undo_change_log(log.id)
            else:
                db.session.delete(log)
            db.session.flush()

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _sync_identity_current_term(self, policy: PolicyTerm) -> None:
        """Refresh display fields only when this term is already current."""
        identity = getattr(policy, 'identity', None)
        if identity and identity.current_term_id == policy.id:
            identity.refresh_cache_from_term(policy)

    def _sync_auto_policy_status(self, policy: PolicyTerm) -> None:
        """Mirror ``policy.policy_status`` onto the linked ``AutoPolicy`` record.

        No-op if the policy has no linked AutoPolicy, or its status has no
        mapping (e.g. ``'pending'``/``'renewed'`` — a renewed term's AutoPolicy
        mirror, if any, stays on whatever the new term's status syncs it to).
        """
        if not policy.auto_policy_id:
            return
        mapped = self.AUTO_POLICY_STATUS_MAP.get(policy.policy_status)
        if not mapped:
            return
        auto_policy = AutoPolicy.query.get(policy.auto_policy_id)
        if auto_policy and auto_policy.policy_status != mapped:
            auto_policy.policy_status = mapped

    def _sync_home_policy_status(self, policy: PolicyTerm) -> None:
        """Mirror ``policy.policy_status`` onto the linked ``HomePolicy`` record.

        No-op if the policy has no linked HomePolicy, or its status has no
        mapping. Mirrors ``_sync_auto_policy_status`` exactly.
        """
        if not policy.home_policy_id:
            return
        mapped = self.HOME_POLICY_STATUS_MAP.get(policy.policy_status)
        if not mapped:
            return
        home_policy = HomePolicy.query.get(policy.home_policy_id)
        if home_policy and home_policy.policy_status != mapped:
            home_policy.policy_status = mapped

    def _rebuild_events_json(self, policy: PolicyTerm, events: List[PolicyTransaction]) -> None:
        """Cache the same effective-date/ID-ordered history used for projection."""

        events_list = []
        for event in events:
            # statement_month is a String(7) column — always a str or None
            sm = str(event.statement_month)[:7] if event.statement_month else None
            events_list.append({
                'id': event.id,
                'policy_number': event.policy_number,
                'transaction_type': event.transaction_type,
                'status': event.status,
                'start_date': event.start_date.isoformat() if event.start_date else None,
                'expiry_date': event.expiry_date.isoformat() if event.expiry_date else None,
                'transaction_date': (
                    event.transaction_date.isoformat() if event.transaction_date else None
                ),
                'premium': float(event.premium) if event.premium is not None else None,
                'commission_rate': (
                    float(event.commission_rate) if event.commission_rate is not None else None
                ),
                'actual_commission': (
                    float(event.actual_commission) if event.actual_commission is not None else None
                ),
                'statement_month': sm,
                'line_of_business_id': event.line_of_business_id,
                'insurance_company_id': event.insurance_company_id,
                'notes': event.notes,
            })

        policy.events_json = {
            'events': events_list,
            'is_active': policy.is_active,
            'latest_premium': float(policy.latest_premium) if policy.latest_premium else 0,
        }


# ---------------------------------------------------------------------------
# Module-level helpers (also exported via event_handler.py shim)
# ---------------------------------------------------------------------------

def rebuild_policy_state(policy: PolicyTerm) -> None:
    """Convenience wrapper — calls ``PolicyEventHandler().rebuild_policy_state()``."""
    PolicyEventHandler().rebuild_policy_state(policy)


def create_activity_for_policy_event(
    policy: PolicyTerm,
    event: PolicyTransaction,
    transaction_type: str,
    activity_params: dict = None,
) -> None:
    """Create a ``ClientActivity`` when a policy transaction occurs.

    Provides a client-centric audit trail of policy changes.  Silently ignored
    if there is no active request context (e.g. background tasks).
    """
    from models import ClientActivity

    # Map canonical transaction types → activity metadata
    activity_mapping = {
        'NBS': {
            'activity_type': 'policy_change',
            'title': 'New Policy Created',
            'description': f'New policy {policy.policy_number} created',
        },
        'RWL': {
            'activity_type': 'policy_renewal',
            'title': 'Policy Renewed',
            'description': f'Policy {policy.policy_number} renewed',
        },
        'RII': {
            'activity_type': 'policy_renewal',
            'title': 'Policy Renewed (Insurer)',
            'description': f'Policy {policy.policy_number} renewed with insurer changes',
        },
        'REW': {
            'activity_type': 'policy_renewal',
            'title': 'Policy Rewritten',
            'description': f'Policy {policy.policy_number} rewritten',
        },
        'PCH': {
            'activity_type': 'policy_change',
            'title': 'Policy Changed',
            'description': f'Policy {policy.policy_number} modified (premium change)',
        },
        'XLC': {
            'activity_type': 'policy_cancellation',
            'title': 'Policy Cancelled',
            'description': f'Policy {policy.policy_number} cancelled',
        },
        'REI': {
            'activity_type': 'policy_change',
            'title': 'Policy Reinstated',
            'description': f'Policy {policy.policy_number} reinstated',
        },
        'NRW': {
            'activity_type': 'policy_change',
            'title': 'Policy Non-Renewed',
            'description': f'Policy {policy.policy_number} marked as non-renewal',
        },
        'LAP': {
            'activity_type': 'policy_change',
            'title': 'Policy Lapsed',
            'description': f'Policy {policy.policy_number} lapsed',
        },
    }

    mapping = activity_mapping.get(transaction_type.upper()) or {
        'activity_type': 'policy_change',
        'title': f'Policy Updated ({transaction_type})',
        'description': (
            f'Policy {policy.policy_number} updated with transaction type {transaction_type}'
        ),
    }

    current_user = None
    try:
        from app.auth import get_current_user
        current_user = get_current_user()
    except Exception:
        pass  # No request context or auth not available

    if activity_params is None:
        activity_params = {}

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
        created_by_user_id=current_user.id if current_user else None,
    )
    db.session.add(activity)
