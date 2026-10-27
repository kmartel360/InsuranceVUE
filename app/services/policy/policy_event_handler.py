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

Pass ``user_id`` in ``event_data`` to credit the writing agent; falls back to
``policy.writing_user_id`` / ``policy.servicing_user_id`` automatically.

Note: this module's class/function names (``PolicyEventHandler``,
``create_activity_for_policy_event``) are kept for backward compatibility with
existing import sites even though the underlying model is now ``PolicyTransaction``
(``PolicyEvent`` was dropped in the Phase C rewrite — see
``design_docs/policy/POLICY_LIFECYCLE_REWRITE_PLAN.md``).
"""

from __future__ import annotations

import logging
import re
from decimal import Decimal
from datetime import date, datetime
from typing import Dict, List, Optional, Tuple

from models import (
    db, PolicyTerm, PolicyTransaction, BillingLedger, StatementItem, AutoPolicy, HomePolicy,
    CommissionCompanyAgreement,
)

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

    # These types carry no premium — skip the commission calculator entirely.
    # XLC is intentionally NOT here: cancellations carry a negative return premium so
    # the calculator produces a negative commission that reduces net earnings.
    NO_COMMISSION_TYPES = {'NRW', 'LAP'}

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
        # 1. Validate required fields
        transaction_type = event_data.get('transaction_type')
        if not transaction_type:
            raise ValueError("transaction_type is required")
        transaction_type = transaction_type.upper()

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

        # 2. Validate and normalise statement_month to YYYY-MM string.
        statement_month = event_data.get('statement_month')
        statement_month_str = None
        if statement_month:
            if isinstance(statement_month, date):
                statement_month_str = statement_month.isoformat()[:7]
            elif isinstance(statement_month, str):
                if re.match(r'^\d{4}-\d{2}-\d{2}$', statement_month):
                    statement_month_str = statement_month[:7]
                elif re.match(r'^\d{4}-\d{2}$', statement_month):
                    statement_month_str = statement_month
                else:
                    raise ValueError("statement_month must be in YYYY-MM or YYYY-MM-DD format")
            else:
                raise ValueError("statement_month must be a string in YYYY-MM format")

        # 3. REW special case: delete existing RWL transactions on the same date.
        if transaction_type == 'REW':
            existing_rwl = PolicyTransaction.query.filter(
                PolicyTransaction.policy_id == policy.id,
                PolicyTransaction.transaction_type == 'RWL',
                PolicyTransaction.start_date == start_date,
            ).all()
            for ev in existing_rwl:
                self._nullify_event_fk_references(ev.id)
                db.session.delete(ev)
            if existing_rwl:
                db.session.flush()

        # 4. Extract and validate premium.
        premium_val = event_data.get('premium')
        if premium_val is not None:
            if isinstance(premium_val, (int, float)):
                premium_val = Decimal(str(premium_val))
            elif not isinstance(premium_val, Decimal):
                try:
                    premium_val = Decimal(str(premium_val))
                except Exception:
                    premium_val = None

        # XLC return premiums must be zero or negative.
        if transaction_type == 'XLC' and premium_val is not None and premium_val > 0:
            raise ValueError(
                'Cancellation (XLC) premium must be zero or negative (return/refund amount).'
            )

        # 5. Extract commission_rate.
        commission_rate = event_data.get('commission_rate')
        if commission_rate is not None:
            if isinstance(commission_rate, (int, float)):
                commission_rate = Decimal(str(commission_rate))
            elif not isinstance(commission_rate, Decimal):
                try:
                    commission_rate = Decimal(str(commission_rate))
                except Exception:
                    commission_rate = None

        resolved_agreement_id = event_data.get('commission_agreement_id') or policy.commission_agreement_id
        if commission_rate is None and resolved_agreement_id:
            # Callers (e.g. PolicyActionDialog) only send commission_agreement_id, never
            # a rate — derive the displayed rate from the actual agreement so it's never
            # NULL/stale relative to what the commission calculator below applies.
            _agreement = CommissionCompanyAgreement.query.get(resolved_agreement_id)
            if _agreement:
                commission_rate = _agreement.commission_rate

        # 6. Preserve explicitly-provided actual_commission.
        actual_commission = event_data.get('actual_commission')
        if actual_commission is not None:
            if isinstance(actual_commission, (int, float)):
                actual_commission = Decimal(str(actual_commission))
            elif not isinstance(actual_commission, Decimal):
                try:
                    actual_commission = Decimal(str(actual_commission))
                except Exception:
                    actual_commission = None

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
        status = 'pending' if not policy.issued_at else 'confirmed'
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
            branch_id=event_data.get('branch_id') or policy.branch_id,
            writing_user_id=event_data.get('writing_user_id') or policy.writing_user_id,
            notes=event_data.get('notes'),
            status=status,
        )
        db.session.add(transaction)
        db.session.flush()  # Materialise transaction.id

        # 9. Run the three-way commission calculator.
        #    NRW/LAP carry no premium — skip the calculator entirely.
        #    Unissued NBS (quotes) also skip — commission runs at issue() time.
        _is_unissued_nbs = (
            transaction_type == 'NBS' and getattr(policy, 'issued_at', None) is None
        )
        if transaction_type not in self.NO_COMMISSION_TYPES and not _is_unissued_nbs:
            from app.services.commissions.commission_calculator import CommissionCalculator
            _calc_user_id = (
                event_data.get('user_id')
                or event_data.get('writing_user_id')
                or policy.writing_user_id
                or policy.servicing_user_id
            )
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

        # 11. Update policy.latest_premium.
        if transaction_type in self.REPLACE_TYPES:
            if premium_val is not None:
                policy.latest_premium = premium_val
        elif transaction_type in self.DELTA_TYPES:
            current = policy.latest_premium or policy.premium or Decimal('0')
            if premium_val is not None:
                policy.latest_premium = current + premium_val

        # 12. Update policy.is_active, policy_status, and term_type.
        if transaction_type in self.CANCEL_TYPES:
            policy.is_active = False
            policy.policy_status = self.POLICY_STATUS_MAP.get(transaction_type, 'cancelled')
            if transaction_type == 'XLC':
                policy.cancellation_date = start_date
        elif transaction_type in self.REINSTATE_TYPES:
            policy.is_active = True
            policy.policy_status = 'active'
        elif transaction_type in self.REPLACE_TYPES:
            policy.is_active = True
            policy.policy_status = 'active'
            if transaction_type == 'NBS':
                policy.term_type = 'NBS'
            else:
                policy.term_type = 'RWL'
                policy.is_renewal = True

        # 12b. Keep the identity's current-term cache in sync with this in-place
        # status/term_type change (the identity itself was already attached by
        # create_for_new_term/attach_renewal_term — this just refreshes the cache).
        self._sync_identity_current_term(policy)

        # 12c. Mirror the status onto the linked AutoPolicy/HomePolicy module record, if any.
        self._sync_auto_policy_status(policy)
        self._sync_home_policy_status(policy)

        # 13. Aggregate policy.actual_commission from all transactions.
        policy.actual_commission = sum(
            (e.actual_commission or Decimal('0')) for e in policy.transactions
        )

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

        # 14. Rebuild events_json cache.
        self._rebuild_events_json(policy)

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
        events = PolicyTransaction.query.filter(
            PolicyTransaction.policy_id == policy.id
        ).order_by(
            PolicyTransaction.start_date.asc(),
            PolicyTransaction.id.asc(),
        ).all()

        if not events:
            policy.latest_premium = policy.premium or Decimal('0')
            policy.actual_commission = Decimal('0')
            policy.events_json = {}
            policy.is_renewal = self._determine_is_renewal(policy)
            policy.term_type = 'RWL' if policy.is_renewal else 'NBS'
            newer_term = PolicyTerm.query.filter(
                PolicyTerm.policy_id == policy.policy_id,
                PolicyTerm.id != policy.id,
                PolicyTerm.start_date > policy.start_date,
            ).first()
            if newer_term:
                policy.is_active = False
                policy.policy_status = 'renewed'
                self._sync_identity_current_term(newer_term)
            else:
                policy.is_active = True
                policy.policy_status = 'active'
                self._sync_identity_current_term(policy)
            self._sync_auto_policy_status(policy)
            self._sync_home_policy_status(policy)
            return

        latest_premium = policy.premium or Decimal('0')
        is_active = True
        last_cancel_type = None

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
            elif tx_type in self.REINSTATE_TYPES:
                is_active = True
                last_cancel_type = None

        policy.latest_premium = latest_premium
        policy.is_active = is_active

        if not is_active and last_cancel_type:
            policy.policy_status = self.POLICY_STATUS_MAP.get(last_cancel_type, 'cancelled')
        elif is_active:
            newer_term = PolicyTerm.query.filter(
                PolicyTerm.policy_id == policy.policy_id,
                PolicyTerm.id != policy.id,
                PolicyTerm.start_date > policy.start_date,
            ).first()
            if newer_term:
                policy.is_active = False
                policy.policy_status = 'renewed'
                self._sync_identity_current_term(newer_term)
            else:
                policy.policy_status = 'active'
                self._sync_identity_current_term(policy)

        policy.actual_commission = sum(
            (ev.actual_commission or Decimal('0')) for ev in events
        )
        policy.is_renewal = self._determine_is_renewal(policy, events)
        policy.term_type = 'RWL' if policy.is_renewal else 'NBS'

        # Unissued quotes must remain 'pending' regardless of event replay.
        if getattr(policy, 'issued_at', None) is None:
            policy.policy_status = 'pending'

        self._sync_auto_policy_status(policy)
        self._sync_home_policy_status(policy)
        self._rebuild_events_json(policy)

    # ------------------------------------------------------------------
    # Event deletion
    # ------------------------------------------------------------------

    def delete_event(self, event: PolicyTransaction) -> None:
        """Delete a transaction and recalculate parent policy state.

        * **NBS** — deletes the policy record (NBS creates the policy).
        * **RWL** — deletes the renewal term and reactivates the prior term.
        * All others — removes the transaction and rebuilds policy state.
        """
        policy = PolicyTerm.query.get(event.policy_id)
        transaction_type = event.transaction_type.upper()

        self._nullify_event_fk_references(event.id)

        if transaction_type == 'NBS':
            event_count = PolicyTransaction.query.filter_by(policy_id=policy.id).count()
            db.session.delete(event)
            if event_count == 1 and policy:
                db.session.delete(policy)
            db.session.flush()
            if event_count > 1 and policy:
                self.rebuild_policy_state(policy)

        elif transaction_type == 'RWL':
            event_count = PolicyTransaction.query.filter_by(policy_id=policy.id).count()
            if event_count == 1 and policy:
                previous_policy = PolicyTerm.query.filter(
                    PolicyTerm.policy_id == policy.policy_id,
                    PolicyTerm.id != policy.id,
                    PolicyTerm.policy_status == 'renewed',
                    PolicyTerm.start_date < policy.start_date,
                ).order_by(PolicyTerm.start_date.desc()).first()
                db.session.delete(event)
                db.session.delete(policy)
                db.session.flush()
                if previous_policy:
                    previous_policy.is_active = True
                    previous_policy.policy_status = 'active'
                    self._sync_identity_current_term(previous_policy)
                    db.session.flush()
            else:
                db.session.delete(event)
                db.session.flush()
                if policy:
                    self.rebuild_policy_state(policy)

        else:
            self._revert_auto_change_if_linked(event)
            db.session.delete(event)
            db.session.flush()
            if policy:
                self.rebuild_policy_state(policy)

    def _revert_auto_change_if_linked(self, event: PolicyTransaction) -> None:
        """If event has a linked AutoChangeLog, reverse its effect and delete the log.

        Raises ValueError if that log isn't the most recent one for its policy —
        reversing it would corrupt whatever a newer change did on top of it.
        """
        import models as _models
        from app.services.auto_policy.state_service import AutoPolicyStateService

        log = _models.AutoChangeLog.query.filter_by(linked_policy_event_id=event.id).first()
        if not log:
            return
        if not AutoPolicyStateService.is_latest_change_log(log.id):
            raise ValueError(
                "Cannot delete this event: a newer auto policy change exists on top of it. Undo that change first."
            )
        AutoPolicyStateService.undo_change_log(log.id)
        db.session.flush()

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _determine_is_renewal(
        self,
        policy: PolicyTerm,
        events: Optional[List[PolicyTransaction]] = None,
    ) -> bool:
        """Return ``True`` if *policy* is a renewal term.

        Checks (in order):
        1. An earlier term with the same ``policy_number`` exists in the DB.
        2. The first event's ``transaction_type`` is not ``'NBS'``.
        """
        if policy.policy_id:
            earlier = PolicyTerm.query.filter(
                PolicyTerm.policy_id == policy.policy_id,
                PolicyTerm.id != policy.id,
                PolicyTerm.start_date < policy.start_date,
            ).first()
            if earlier:
                return True

        if events is None:
            events = PolicyTransaction.query.filter(
                PolicyTransaction.policy_id == policy.id
            ).order_by(
                PolicyTransaction.start_date.asc(),
                PolicyTransaction.id.asc(),
            ).all()

        if events:
            tx_type = events[0].transaction_type.upper() if events[0].transaction_type else ''
            return tx_type != 'NBS'

        return False

    def _sync_identity_current_term(self, policy: PolicyTerm) -> None:
        """Point this policy's identity at it as the current term and refresh
        the cached display fields (no-op if the policy has no identity yet)."""
        identity = getattr(policy, 'identity', None)
        if identity:
            identity.current_term_id = policy.id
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

    def _nullify_event_fk_references(self, event_id: int) -> None:
        """NULL FK references to a PolicyTransaction before it's deleted.

        CommissionAllocation rows cascade-delete with the PolicyTransaction itself,
        so they aren't handled here.
        """
        db.session.query(BillingLedger).filter_by(
            policy_event_id=event_id
        ).update({'policy_event_id': None}, synchronize_session=False)
        db.session.query(StatementItem).filter_by(
            policy_event_id=event_id
        ).update({'policy_event_id': None}, synchronize_session=False)

    def _rebuild_events_json(self, policy: PolicyTerm) -> None:
        """Rebuild ``policy.events_json`` cache from all events.

        Events are ordered by ``transaction_date`` (nulls last), then
        ``start_date``, then ``id``.
        """
        events = PolicyTransaction.query.filter(
            PolicyTransaction.policy_id == policy.id
        ).order_by(
            PolicyTransaction.transaction_date.asc().nullslast(),
            PolicyTransaction.start_date.asc().nullslast(),
            PolicyTransaction.id.asc(),
        ).all()

        if not events:
            policy.events_json = {}
            return

        events_list = []
        for event in events:
            # statement_month is a String(7) column — always a str or None
            sm = str(event.statement_month)[:7] if event.statement_month else None
            events_list.append({
                'id': event.id,
                'policy_number': event.policy_number,
                'transaction_type': event.transaction_type,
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
