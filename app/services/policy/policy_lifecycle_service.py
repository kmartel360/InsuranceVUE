"""
Policy Lifecycle Service
========================
Orchestrates high-level policy lifecycle workflows.

Handles workflows that span multiple models/services:
- issue():          Set issued_at, sync NBS event, calculate commission, write ledger
- perform_action(): Route renewal / cancel / reinstate / lapse / non-renew / policy-change
- hard_delete():    FK-cascade purge (admin only)

Design notes
------------
* ``issue()`` and ``perform_action()`` flush but do **not** commit — committing is
  the route's responsibility so that the DB write and HTTP response stay coupled.
* ``hard_delete()`` commits internally because its cascade spans multiple tables and
  the route has no other DB work to do after the delete.
* ``PolicyLifecycleError`` carries a ``status_code`` so routes can map it to the
  right HTTP status without inspecting the message text.
"""
from __future__ import annotations

import logging
import re
from datetime import datetime, date, timezone
from decimal import Decimal
from typing import Optional, Tuple
from marshmallow import ValidationError

import models
from app.extensions import db
from app.services.policy.policy_event_handler import PolicyEventHandler
from app.services.commission_calculator import CommissionCalculator, CommissionCalculationError
from app.services import ledger_service
# PolicySchema is imported here rather than inside _renew() to keep imports
# at module level. The circular dependency (services → api.schemas → models)
# is safe because `from __future__ import annotations` defers all annotation
# evaluation and models is already fully imported by the time the app starts.
from app.api.schemas import PolicySchema
from app.services.policy import history_service
from app.services.policy.renewal_snapshot_service import ADDRESS_FIELDS, copy_coverage

logger = logging.getLogger(__name__)


class PolicyLifecycleError(Exception):
    """Raised for expected policy lifecycle failures."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


class PolicyLifecycleService:
    """Service layer for policy lifecycle workflows.

    Routes call these methods and own the commit (except hard_delete).
    """

    # ── Issue ──────────────────────────────────────────────────────────────

    @classmethod
    def issue(
        cls,
        policy: models.PolicyTerm,
        body: dict,
        current_user=None,
    ) -> models.PolicyTerm:
        """Issue a quoted policy.

        Sets ``issued_at``, syncs the NBS event fields from the current policy
        state, runs the commission calculator, and writes ledger entries.
        Flushes but does **not** commit.

        Args:
            policy:       The unissued :class:`~models.PolicyTerm` instance.
            body:         Optional request body dict (transaction_date, statement_month,
                          commission_agreement_id, notes).
            current_user: Authenticated :class:`~models.User`, or ``None``.

        Returns:
            The same ``policy`` instance, now with ``issued_at`` set.

        Raises:
            :class:`PolicyLifecycleError`: Already issued, bad date format, or
                                           commission calculation failure.
        """
        if policy.issued_at is not None:
            raise PolicyLifecycleError('Policy is already issued')
        if policy.premium is None:
            raise PolicyLifecycleError('A known premium is required to issue a policy; zero is valid.')
        try:
            history_service.require_mutable_term(policy)
            _uid = history_service.writing_user(policy)
        except history_service.PolicyHistoryError as exc:
            raise PolicyLifecycleError(str(exc)) from exc

        raw_tx_date = body.get('transaction_date')
        raw_stmt_month = body.get('statement_month')
        body_agreement_id = body.get('commission_agreement_id')
        body_notes = body.get('notes')
        from app.services.policy.policy_edit_service import validate_context
        try:
            validate_context(policy, {
                'insurance_company_id': policy.insurance_company_id,
                'line_of_business_id': policy.line_of_business_id,
                'commission_agreement_id': body_agreement_id if body_agreement_id is not None else policy.commission_agreement_id,
            }, current_user)
        except ValidationError as exc:
            raise PolicyLifecycleError(f'Invalid policy context: {exc.messages}') from exc

        # Parse transaction_date
        tx_date = None
        if raw_tx_date:
            try:
                tx_date = date.fromisoformat(raw_tx_date)
            except (ValueError, TypeError):
                raise PolicyLifecycleError(
                    'Invalid transaction_date format, expected YYYY-MM-DD'
                )

        # Validate statement_month
        stmt_month = None
        if raw_stmt_month:
            if not re.match(r'^\d{4}-(0[1-9]|1[0-2])$', str(raw_stmt_month)):
                raise PolicyLifecycleError(
                    'Invalid statement_month format, expected YYYY-MM'
                )
            stmt_month = raw_stmt_month

        # Override commission agreement if provided
        if body_agreement_id is not None:
            policy.commission_agreement_id = body_agreement_id
            db.session.flush()

        policy.issued_at = datetime.now(timezone.utc)
        policy.policy_status = 'active'
        if not policy.term_type:
            policy.term_type = 'NBS'
        if policy.is_renewal is None:
            policy.is_renewal = policy.term_type == 'RWL'
        if policy.identity:
            policy.identity.refresh_cache_from_term(policy)
        db.session.flush()

        # Keep the linked AutoPolicy module record's status in step with the
        # main Policy so its "quote"/"active" vocabulary stays accurate
        # regardless of which UI issued the policy.
        if policy.auto_policy_id:
            auto_policy = models.AutoPolicy.query.get(policy.auto_policy_id)
            if auto_policy and auto_policy.policy_status != 'active':
                auto_policy.policy_status = 'active'
                db.session.flush()
        if policy.home_policy_id:
            home_policy = models.HomePolicy.query.get(policy.home_policy_id)
            if home_policy:
                home_policy.policy_status = 'active'

        # Find the pre-existing NBS transaction (created when quote was saved)
        nbs_event = models.PolicyTransaction.query.filter_by(
            policy_id=policy.id, transaction_type='NBS'
        ).first()

        if nbs_event:
            # Sync current policy values into the NBS transaction
            nbs_event.premium = policy.premium
            nbs_event.policy_number = policy.policy_number
            nbs_event.start_date = policy.start_date
            nbs_event.expiry_date = policy.expiry_date
            nbs_event.commission_agreement_id = policy.commission_agreement_id
            nbs_event.insurance_company_id = policy.insurance_company_id
            nbs_event.line_of_business_id = policy.line_of_business_id
            nbs_event.writing_user_id = policy.writing_user_id
            nbs_event.branch_id = policy.branch_id
            nbs_event.processed_by_user_id = current_user.id if current_user else None
            if tx_date:
                nbs_event.transaction_date = tx_date
            if stmt_month:
                nbs_event.statement_month = stmt_month
            if body_notes is not None:
                nbs_event.notes = body_notes

            db.session.flush()

            from app.services.policy.confirmation_service import confirmation_status, is_financially_ready, clear_finances
            nbs_event.status = confirmation_status(policy, nbs_event)
            if is_financially_ready(policy, nbs_event):
                try:
                    CommissionCalculator.calculate_for_transaction(
                        transaction=nbs_event, user_id=_uid, commit=False
                    )
                except CommissionCalculationError as ce:
                    raise PolicyLifecycleError(
                        f'Commission calculation failed: {ce}'
                    )
            else:
                clear_finances(nbs_event)

            policy.actual_commission = sum(
                (e.actual_commission or Decimal('0')) for e in policy.transactions
            )
            ledger_service.write_transaction_entries(
                policy, nbs_event, created_by=current_user.id if current_user else None,
            )

        else:
            # Quote was created without an NBS transaction — create one now at issue time
            _today = date.today()
            _event_data = {
                'transaction_type': 'NBS',
                'start_date': policy.start_date or _today,
                'expiry_date': policy.expiry_date,
                'transaction_date': tx_date or _today,
                'premium': policy.premium,
                'commission_rate': float(policy.commission_rate or 0),
                'commission_agreement_id': policy.commission_agreement_id,
                'statement_month': stmt_month,
                'line_of_business_id': policy.line_of_business_id,
                'insurance_company_id': policy.insurance_company_id,
            }
            if body_notes is not None:
                _event_data['notes'] = body_notes
            if current_user:
                _event_data['user_id'] = current_user.id

            try:
                nbs_event = PolicyEventHandler().create_event(
                    policy=policy, event_data=_event_data
                )
            except CommissionCalculationError as ce:
                raise PolicyLifecycleError(f'Commission calculation failed: {ce}')

            db.session.flush()

            policy.actual_commission = sum(
                (e.actual_commission or Decimal('0')) for e in policy.transactions
            )
            ledger_service.write_transaction_entries(
                policy, nbs_event, created_by=current_user.id if current_user else None,
            )

        PolicyEventHandler().rebuild_policy_state(policy)
        return policy

    # ── Revert to quote ─────────────────────────────────────────────────────

    @classmethod
    def revert_to_quote(cls, policy: models.PolicyTerm) -> models.PolicyTerm:
        """Undo an accidental issue, restoring the policy to quote status.

        Unlike deleting the NBS event (which deletes the whole Policy, since
        NBS is what created it), this keeps the Policy row and its NBS event —
        only the financial side-effects of ``issue()`` are undone: the mirrored
        ``PolicyTransaction`` (and its ``CommissionAllocation`` rows) and the
        ``BillingLedger`` entries written at issue time. Flushes but does
        **not** commit.

        Raises:
            :class:`PolicyLifecycleError`: Not issued, other events exist besides
                the initial NBS, the policy has already been renewed, or the
                transaction has already been reconciled against a statement.
        """
        try:
            history_service.require_mutable_term(policy)
        except history_service.PolicyHistoryError as exc:
            raise PolicyLifecycleError(str(exc)) from exc
        if policy.issued_at is None:
            raise PolicyLifecycleError('Policy is already a quote')

        events = models.PolicyTransaction.query.filter_by(policy_id=policy.id).all()
        other_events = [e for e in events if (e.transaction_type or '').upper() != 'NBS']
        if other_events:
            raise PolicyLifecycleError(
                f'Cannot revert — {len(other_events)} other policy event(s) exist on this '
                'policy. Delete those first before reverting to a quote.'
            )

        nbs_event = next((e for e in events if (e.transaction_type or '').upper() == 'NBS'), None)
        if not nbs_event:
            raise PolicyLifecycleError('No NBS event found on this policy')

        # Any other term in this identity chain is necessarily a later renewal
        # term — this policy's own event set is NBS-only, so it can't be one itself.
        if policy.policy_id and models.PolicyTerm.query.filter(
            models.PolicyTerm.policy_id == policy.policy_id,
            models.PolicyTerm.id != policy.id,
        ).first():
            raise PolicyLifecycleError(
                'This policy has already been renewed — cannot revert to a quote.'
            )

        if models.BillingLedger.query.filter_by(policy_id=policy.id, reconciled=True).first():
            raise PolicyLifecycleError(
                'This policy has reconciled billing ledger entries — cannot revert to a quote.'
            )
        if models.StatementItem.query.filter_by(policy_event_id=nbs_event.id).first():
            raise PolicyLifecycleError(
                'This transaction has already been matched to an insurer statement — '
                'cannot revert to a quote.'
            )

        # Undo the commission calculation — cascade-deletes CommissionAllocation rows
        # by deleting the NBS PolicyTransaction itself. Ledger/statement FK references
        # to it are cleared first so the delete doesn't violate any FK constraint.
        before = {
            "term": history_service.row_snapshot(policy),
            "transaction": history_service.row_snapshot(nbs_event),
            "allocations": [history_service.row_snapshot(row) for row in nbs_event.allocations],
            "ledger": [history_service.row_snapshot(row) for row in nbs_event.ledger_entries],
        }
        before["coverage_links"] = history_service.detach_coverage_events([nbs_event.id])
        history_service.delete_transaction_ledger(nbs_event)
        db.session.delete(nbs_event)

        # Undo the ledger entries written by issue()'s write_transaction_entries() call.
        models.BillingLedger.query.filter_by(policy_id=policy.id).delete(synchronize_session=False)

        policy.actual_commission = None
        policy.issued_at = None
        policy.policy_status = 'pending'
        if policy.identity:
            policy.identity.refresh_cache_from_term(policy)

        if policy.auto_policy_id:
            auto_policy = models.AutoPolicy.query.get(policy.auto_policy_id)
            if auto_policy and auto_policy.policy_status != 'quote':
                auto_policy.policy_status = 'quote'
        if policy.home_policy_id:
            home_policy = models.HomePolicy.query.get(policy.home_policy_id)
            if home_policy:
                home_policy.policy_status = 'quote'

        history_service.audit_history("revert", "policy", policy.id, before)
        PolicyEventHandler().rebuild_policy_state(policy)
        db.session.flush()
        return policy

    # ── Policy actions ─────────────────────────────────────────────────────

    @classmethod
    def perform_action(
        cls,
        policy: models.PolicyTerm,
        data: dict,
        current_user=None,
    ) -> Tuple[models.PolicyTerm, models.PolicyTransaction]:
        """Perform a lifecycle action on a policy.

        Args:
            policy:       The current policy term.
            data:         Validated action payload (output of ``PolicyActionSchema.load``).
            current_user: Authenticated :class:`~models.User`, or ``None``.

        Returns:
            ``(active_policy, event)`` flushed but not committed.
            For renewal ``active_policy`` is the **new** term; for all other actions
            it is the same policy passed in.

        Raises:
            :class:`PolicyLifecycleError`: Validation failure or missing required fields.
        """
        try:
            history_service.require_current_term(policy)
        except history_service.PolicyHistoryError as exc:
            raise PolicyLifecycleError(str(exc)) from exc
        if policy.issued_at is None:
            raise PolicyLifecycleError(
                'Cannot perform actions on an unissued policy (quote). Issue the policy first.'
            )

        action = data['action']

        # A 'renewed' term is an old term superseded by a later renewal — it must
        # never accept another lifecycle action (reinstating it would create two
        # simultaneously-active Policy rows sharing the same policy_number).
        if policy.policy_status == 'renewed':
            raise PolicyLifecycleError(
                'This policy term has been superseded by a later renewal and no longer accepts actions.'
            )

        if action == 'reinstate':
            if policy.is_active:
                raise PolicyLifecycleError(
                    'Policy is not cancelled — cannot reinstate an active policy.'
                )
        elif not policy.is_active:
            raise PolicyLifecycleError(
                f'Cannot {action} a policy that is not currently active (current status: {policy.policy_status}).'
            )
        action_map = {
            'renewal': 'RWL',
            'policy_change': 'PCH',
            'cancel': 'XLC',
            'reinstate': 'REI',
            'non_renew': 'NRW',
            'lapse': 'LAP',
        }
        transaction_type = action_map[action]

        start_date = data.get('start_date')

        # Field validation
        if action == 'renewal' and not start_date:
            raise PolicyLifecycleError('start_date is required for renewal')
        if action in ('cancel', 'reinstate') and not start_date:
            raise PolicyLifecycleError(f'start_date is required for {action}')
        # Unknown financial inputs remain pending until both premium and month exist.
        if action == 'renewal' and data.get('premium') is None:
            raise PolicyLifecycleError('premium is required for renewal')

        # Default start_date for non_renew / lapse
        if action in ('non_renew', 'lapse') and not start_date:
            start_date = policy.expiry_date.isoformat() if policy.expiry_date else None

        # Default start_date for policy_change
        if action == 'policy_change' and not start_date:
            start_date = policy.start_date.isoformat() if policy.start_date else None

        _current_user_id = current_user.id if current_user else None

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
            'user_id': _current_user_id,
        }
        if 'activity' in data:
            event_data['activity_params'] = data['activity']

        handler = PolicyEventHandler()

        if action == 'renewal':
            return cls._renew(
                policy, data, event_data,
                _current_user_id, current_user, handler,
            )

        # All non-renewal actions: attach event to the existing policy
        try:
            event = handler.create_event(policy, event_data)
        except CommissionCalculationError as ce:
            raise PolicyLifecycleError(f'Commission calculation failed: {ce}')
        # NRW/LAP carry no premium. A policy_change with premium still unknown also
        # skips ledger entries for now — update_policy_event() writes them once the
        # real premium is confirmed via the edit-transaction flow.
        if ledger_service.should_write_ledger_entries(policy, event):
            ledger_service.write_transaction_entries(policy, event)
        return policy, event

    @classmethod
    def _renew(
        cls,
        policy: models.PolicyTerm,
        data: dict,
        event_data: dict,
        current_user_id: Optional[int],
        current_user,
        handler: PolicyEventHandler,
    ) -> Tuple[models.PolicyTerm, models.PolicyTransaction]:
        """Create a new policy term for renewal and attach the RWL event."""
        # PolicySchema imported at module level (top of file) — no inline import needed

        # Resolve branch_id for the new term: User.branch_id → UCA fallback.
        # This lookup only runs for renewals so it does not add unnecessary queries
        # on cancellations, endorsements, etc.
        resolved_branch_id = policy.branch_id

        start_date = data['start_date']
        start_date_obj = (
            date.fromisoformat(start_date)
            if isinstance(start_date, str) else start_date
        )

        expiry_date = data.get('expiry_date')
        if expiry_date:
            expiry_date_obj = (
                date.fromisoformat(expiry_date)
                if isinstance(expiry_date, str) else expiry_date
            )
        else:
            expiry_date_obj = start_date_obj.replace(year=start_date_obj.year + 1)

        resolved_agreement_id = data.get('commission_agreement_id') or policy.commission_agreement_id

        if data.get('commission_rate') is not None:
            # Explicit rate override takes precedence (manual rate entry)
            commission_rate = data['commission_rate']
        elif resolved_agreement_id:
            # Derive the displayed rate from the agreement actually used for
            # calculation (the frontend only sends commission_agreement_id, not a
            # rate) — otherwise this falls back to the OLD term's stale rate even
            # when the renewal was switched onto a different-rate agreement, and
            # the UI (Account Detail / Earnings) ends up showing the wrong %
            # despite the underlying dollar calculation being correct.
            _agreement = models.CommissionCompanyAgreement.query.get(resolved_agreement_id)
            commission_rate = _agreement.commission_rate if _agreement else (policy.commission_rate or 0)
        else:
            commission_rate = policy.commission_rate or 0

        policy_schema = PolicySchema()
        new_policy = policy_schema.load(
            {
                'client_customer_code': policy.client_customer_code,
                'policy_number': policy.policy_number,
                'line_of_business_id': policy.line_of_business_id,
                'insurance_company_id': policy.insurance_company_id,
                'start_date': start_date_obj,
                'expiry_date': expiry_date_obj,
                'premium': data.get('premium'),
                'commission_rate': commission_rate,
                'branch_id': policy.branch_id or resolved_branch_id,
                'writing_user_id': policy.writing_user_id,
                'servicing_user_id': policy.servicing_user_id,
                'billing_type': policy.billing_type or 'company_bill',
                'commission_agreement_id': resolved_agreement_id,
                **{field: getattr(policy, field) for field in ADDRESS_FIELDS},
            },
            session=db.session,
        )
        # issued_at is dump_only in the schema — set directly on the model
        new_policy.issued_at = datetime.now(timezone.utc)
        new_policy.is_active = True
        new_policy.is_renewal = True
        new_policy.policy_status = 'active'
        new_policy.term_type = 'RWL'

        # Mark old term as renewed BEFORE inserting the new (active) term — both
        # share the same policy_number, and ix_policy_unique_active_policy_number
        # (partial unique index on policy_number WHERE is_active=true) would
        # otherwise reject the new term's insert while the old one is still active.
        policy.is_active = False
        policy.policy_status = 'renewed'
        db.session.flush()

        models.Policy.attach_renewal_term(policy, new_policy)  # adds+flushes new_policy.id too

        copy_coverage(policy, new_policy)

        # Copy named insureds to the new term.
        # Prefer the explicit selection from the action payload; fall back to copying
        # from the old term so that insureds are never silently lost on renewal.
        named_insured_ids = data.get('named_insured_ids')
        if named_insured_ids is not None:
            from app.api.schemas import PolicyInsuredReplacementSchema
            from app.services.policy.policy_insured_service import replace_policy_insureds
            selection = PolicyInsuredReplacementSchema().load({"member_ids": named_insured_ids})
            replace_policy_insureds(new_policy, selection["member_ids"])
        else:
            # Fall back: copy from old term
            for pi in (policy.policy_insureds or []):
                db.session.add(models.PolicyInsured(
                    policy_id=new_policy.id,
                    member_id=pi.member_id,
                    role=pi.role,
                ))

        # Create RWL event on the new term
        rwl_event_data = {
            **event_data,
            'transaction_type': 'RWL',
            'start_date': start_date_obj.isoformat(),
            'expiry_date': expiry_date_obj.isoformat() if expiry_date_obj else None,
            'commission_rate': commission_rate,
        }
        try:
            event = handler.create_event(new_policy, rwl_event_data)
        except CommissionCalculationError as ce:
            raise PolicyLifecycleError(f'Commission calculation failed: {ce}')
        if ledger_service.should_write_ledger_entries(new_policy, event):
            ledger_service.write_transaction_entries(new_policy, event)
        handler.rebuild_policy_state(policy)
        history_service.audit_history(
            "renew", "policy", new_policy.id, {"source_term_id": policy.id},
            auto_policy_id=new_policy.auto_policy_id, home_policy_id=new_policy.home_policy_id,
        )
        return new_policy, event

    # ── Hard delete ────────────────────────────────────────────────────────

    @classmethod
    def hard_delete(cls, policy_id: int) -> dict:
        """Permanently purge a policy and all associated records.

        NULLs FK references in the correct order, deletes all related records,
        then restores the prior term if one was marked ``'renewed'``.
        **Commits the transaction internally.**

        Args:
            policy_id: Primary key of the policy to purge.

        Returns:
            Summary dict with ``deleted`` counts and ``prior_term_restored`` info.

        Raises:
            :class:`PolicyLifecycleError`: Policy not found (404) or DB error (500).
        """
        policy = models.PolicyTerm.query.get(policy_id)
        if not policy:
            raise PolicyLifecycleError(f'Policy {policy_id} not found', status_code=404)

        try:
            result = history_service.delete_term(policy)
            db.session.commit()
        except history_service.PolicyHistoryError as exc:
            db.session.rollback()
            raise PolicyLifecycleError(str(exc)) from exc
        except Exception as exc:
            db.session.rollback()
            logger.exception('hard_delete failed for policy %s', policy_id)
            raise PolicyLifecycleError(f'Delete failed: {exc}', status_code=500)

        return result
