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

        raw_tx_date = body.get('transaction_date')
        raw_stmt_month = body.get('statement_month')
        body_agreement_id = body.get('commission_agreement_id')
        body_notes = body.get('notes')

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
            if not re.match(r'^\d{4}-\d{2}$', str(raw_stmt_month)):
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

        _uid = current_user.id if current_user else policy.writing_user_id

        # Find the pre-existing NBS transaction (created when quote was saved)
        nbs_event = models.PolicyTransaction.query.filter_by(
            policy_id=policy.id, transaction_type='NBS'
        ).first()

        if nbs_event:
            # Sync current policy values into the NBS transaction
            nbs_event.premium = policy.premium
            nbs_event.commission_agreement_id = policy.commission_agreement_id
            nbs_event.insurance_company_id = policy.insurance_company_id
            nbs_event.line_of_business_id = policy.line_of_business_id
            if tx_date:
                nbs_event.transaction_date = tx_date
            if stmt_month:
                nbs_event.statement_month = stmt_month
            if body_notes is not None:
                nbs_event.notes = body_notes

            db.session.flush()

            if policy.commission_agreement_id:
                try:
                    CommissionCalculator.calculate_for_transaction(
                        transaction=nbs_event, user_id=_uid, commit=False
                    )
                except CommissionCalculationError as ce:
                    raise PolicyLifecycleError(
                        f'Commission calculation failed: {ce}'
                    )

            policy.actual_commission = sum(
                (e.actual_commission or Decimal('0')) for e in policy.transactions
            )
            ledger_service.write_transaction_entries(policy, nbs_event)

        else:
            # Quote was created without an NBS transaction — create one now at issue time
            _today = date.today()
            _event_data = {
                'transaction_type': 'NBS',
                'start_date': policy.start_date or _today,
                'expiry_date': policy.expiry_date,
                'transaction_date': tx_date or _today,
                'premium': float(policy.premium or 0),
                'commission_rate': float(policy.commission_rate or 0),
                'commission_agreement_id': policy.commission_agreement_id,
                'statement_month': stmt_month or _today.strftime('%Y-%m'),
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
            ledger_service.write_transaction_entries(policy, nbs_event)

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
        models.BillingLedger.query.filter_by(
            policy_event_id=nbs_event.id
        ).update({'policy_event_id': None}, synchronize_session=False)
        models.StatementItem.query.filter_by(
            policy_event_id=nbs_event.id
        ).update({'policy_event_id': None}, synchronize_session=False)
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
        statement_month = data.get('statement_month')

        # Field validation
        if action == 'renewal' and not start_date:
            raise PolicyLifecycleError('start_date is required for renewal')
        if action == 'policy_change' and not statement_month:
            raise PolicyLifecycleError('statement_month is required for policy change')
        if action in ('cancel', 'reinstate') and not start_date:
            raise PolicyLifecycleError(f'start_date is required for {action}')
        # Premium can be null for policy_change (e.g. a minor endorsement awaiting
        # insurer confirmation, or address changes that may carry no premium impact
        # at all) — statement_month is still required so it slots into month-end
        # reconciliation, where a null premium can be checked against the statement.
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
        resolved_branch_id = current_user.branch_id if current_user else None
        if not resolved_branch_id and current_user:
            _uca = models.UserCommissionAgreement.query.filter_by(
                user_id=current_user.id, is_active=True
            ).order_by(models.UserCommissionAgreement.id.desc()).first()
            if _uca:
                resolved_branch_id = _uca.branch_id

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
                'latest_premium': data.get('premium'),
                'commission_rate': commission_rate,
                'is_renewal': True,
                'is_active': True,
                'policy_status': 'active',
                'term_type': 'RWL',
                'branch_id': policy.branch_id or resolved_branch_id,
                'writing_user_id': current_user_id or policy.writing_user_id,
                'servicing_user_id': policy.servicing_user_id,
                'billing_type': policy.billing_type or 'company_bill',
                'commission_agreement_id': resolved_agreement_id,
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

        # Copy v2 commercial coverage (+ locations) to new term
        old_coverage_v2 = models.CommercialPolicyCoverage.query.filter_by(policy_id=policy.id).first()
        if old_coverage_v2:
            new_coverage_v2 = models.CommercialPolicyCoverage(
                policy_id=new_policy.id,
                client_customer_code=old_coverage_v2.client_customer_code,
                status=old_coverage_v2.status,
                application_type_id=old_coverage_v2.application_type_id,
                description_of_operations=old_coverage_v2.description_of_operations,
                construction_type=old_coverage_v2.construction_type,
                year_built=old_coverage_v2.year_built,
                square_footage=old_coverage_v2.square_footage,
                number_of_employees=old_coverage_v2.number_of_employees,
                occupancy_type=old_coverage_v2.occupancy_type,
                sprinklered=old_coverage_v2.sprinklered,
                coverage_data=old_coverage_v2.coverage_data,
                attached_specialty_steps=old_coverage_v2.attached_specialty_steps,
                insurance_company_id=old_coverage_v2.insurance_company_id,
            )
            db.session.add(new_coverage_v2)
            db.session.flush()  # materialise new_coverage_v2.id for the locations' FK

            old_locations = models.CommercialPolicyCoverageLocation.query.filter_by(
                coverage_id=old_coverage_v2.id
            ).order_by(models.CommercialPolicyCoverageLocation.order_position).all()
            for loc in old_locations:
                db.session.add(models.CommercialPolicyCoverageLocation(
                    coverage_id=new_coverage_v2.id,
                    order_position=loc.order_position,
                    address_line1=loc.address_line1,
                    city=loc.city,
                    province=loc.province,
                    postal_code=loc.postal_code,
                    broad_form_all_risk=loc.broad_form_all_risk,
                    named_perils=loc.named_perils,
                    actual_cash_value=loc.actual_cash_value,
                    replacement_cost=loc.replacement_cost,
                    delete_same_site_clause=loc.delete_same_site_clause,
                    sewer_backup=loc.sewer_backup,
                    flood=loc.flood,
                    earthquake=loc.earthquake,
                    blanket_coverage=loc.blanket_coverage,
                    stated_amount_waiver=loc.stated_amount_waiver,
                    bylaws=loc.bylaws,
                    extension_endorsement=loc.extension_endorsement,
                    building_coverage=loc.building_coverage,
                    building_deductible=loc.building_deductible,
                    building_coinsurance=loc.building_coinsurance,
                    building_limit=loc.building_limit,
                    contents_coverage=loc.contents_coverage,
                    contents_deductible=loc.contents_deductible,
                    equipment_limit=loc.equipment_limit,
                    tenants_improvements_limit=loc.tenants_improvements_limit,
                    stock_acv_limit=loc.stock_acv_limit,
                    customers_goods_limit=loc.customers_goods_limit,
                    contents_total=loc.contents_total,
                    condo_coverage=loc.condo_coverage,
                    condo_a_deductible=loc.condo_a_deductible,
                    condo_a_limit=loc.condo_a_limit,
                    condo_b_deductible=loc.condo_b_deductible,
                    condo_b_limit=loc.condo_b_limit,
                    condo_c_deductible=loc.condo_c_deductible,
                    condo_c_limit=loc.condo_c_limit,
                    edp_coverage=loc.edp_coverage,
                    edp_deductible=loc.edp_deductible,
                    edp_limit=loc.edp_limit,
                    off_premises_laptops=loc.off_premises_laptops,
                    number_of_laptops=loc.number_of_laptops,
                    laptop_value=loc.laptop_value,
                    sign_floater=loc.sign_floater,
                    sign_floater_deductible=loc.sign_floater_deductible,
                    sign_floater_limit=loc.sign_floater_limit,
                ))


        # Copy named insureds to the new term.
        # Prefer the explicit selection from the action payload; fall back to copying
        # from the old term so that insureds are never silently lost on renewal.
        named_insured_ids = data.get('named_insured_ids')
        if named_insured_ids is not None:
            # Use the IDs the user selected in the dialog
            for mid in named_insured_ids:
                db.session.add(models.PolicyInsured(
                    policy_id=new_policy.id,
                    member_id=mid,
                    role='named_insured',
                ))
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

        events = models.PolicyTransaction.query.filter_by(policy_id=policy_id).all()
        event_ids = [e.id for e in events]

        alloc_count  = models.CommissionAllocation.query.filter(
            models.CommissionAllocation.transaction_id.in_(event_ids)
        ).count() if event_ids else 0
        ledger_count = models.BillingLedger.query.filter_by(policy_id=policy_id).count()

        # Look for a prior term in the same identity chain marked 'renewed'
        identity = policy.identity
        prior_term = None
        if policy.policy_id:
            prior_term = (
                models.PolicyTerm.query
                .filter(
                    models.PolicyTerm.policy_id == policy.policy_id,
                    models.PolicyTerm.id != policy_id,
                    models.PolicyTerm.policy_status == 'renewed',
                )
                .order_by(models.PolicyTerm.start_date.desc())
                .first()
            )

        try:
            # 1. NULL statement-item references to these events and this policy
            if event_ids:
                models.StatementItem.query.filter(
                    models.StatementItem.policy_event_id.in_(event_ids)
                ).update({'policy_event_id': None}, synchronize_session=False)
            models.StatementItem.query.filter(
                models.StatementItem.policy_id == policy_id
            ).update({'policy_id': None}, synchronize_session=False)

            # 2. Delete PolicyTransaction rows (cascade-deletes CommissionAllocations)
            if event_ids:
                models.PolicyTransaction.query.filter(
                    models.PolicyTransaction.id.in_(event_ids)
                ).delete(synchronize_session=False)

            # 3. Delete ledger entries and activities
            models.BillingLedger.query.filter_by(
                policy_id=policy_id
            ).delete(synchronize_session=False)
            models.ClientActivity.query.filter_by(
                related_policy_id=policy_id
            ).delete(synchronize_session=False)

            # 4. Delete the policy itself (its transactions were already deleted above)
            db.session.delete(policy)

            # 5. Restore prior term if found, and keep the identity invariant intact
            prior_term_info = None
            if prior_term:
                prior_term.policy_status = 'active'
                prior_term.is_active = True
                db.session.add(prior_term)
                if identity:
                    identity.current_term_id = prior_term.id
                    identity.refresh_cache_from_term(prior_term)
                prior_term_info = {
                    'id': prior_term.id,
                    'policy_number': prior_term.policy_number,
                    'term_type': prior_term.term_type,
                    'start_date': (
                        prior_term.start_date.isoformat()
                        if prior_term.start_date else None
                    ),
                }
            elif identity and not models.PolicyTerm.query.filter(
                models.PolicyTerm.policy_id == policy.policy_id,
                models.PolicyTerm.id != policy_id,
            ).first():
                # No other term left in the chain — the identity is now orphaned.
                db.session.delete(identity)

            db.session.commit()

        except Exception as exc:
            db.session.rollback()
            logger.exception('hard_delete failed for policy %s', policy_id)
            raise PolicyLifecycleError(f'Delete failed: {exc}', status_code=500)

        return {
            'deleted': {
                'policy_id': policy_id,
                'policy_number': policy.policy_number,
                'term_type': policy.term_type,
                'events': len(event_ids),
                'commission_allocations': alloc_count,
                'ledger_entries': ledger_count,
            },
            'prior_term_restored': prior_term_info,
        }
