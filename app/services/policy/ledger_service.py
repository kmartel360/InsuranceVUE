"""
Billing Ledger Service
======================
Generates and queries BillingLedger entries that track the financial
flow of every policy transaction.

Billing types
-------------
agency_bill  – Client pays full premium to brokerage.
               Brokerage holds the funds in trust and remits
               (premium − commission) to the insurer.

company_bill – Client pays the insurer directly.
               Insurer pays commission to brokerage on statement.

Entry types generated automatically on transaction creation:

  agency_bill:
      PREMIUM_RECEIVABLE  client owes brokerage the full premium
      COMMISSION_EARNED   brokerage's commission on this transaction
      REMITTANCE_DUE      net amount brokerage must remit to insurer

  company_bill:
      COMMISSION_EARNED   commission receivable from insurer

Entry types recorded later (payment / reconciliation):
      PREMIUM_RECEIVED    agency bill – cash received from client
      REMITTANCE_PAID     agency bill – remittance sent to insurer
      COMMISSION_RECEIVED company bill – commission cash from insurer

Signed amounts
--------------
Positive = normal entry. Negative = reversal (cancellations, etc.).
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import List, Optional

from app.extensions import db

# Import lazily inside methods to avoid circular imports at module load time
# (models ← app ← services ← models would be a cycle)


# XLC is NOT in REVERSAL_TYPES: cancellation events carry a negative premium at source,
# so the ledger amounts are already negative without any multiplier.
# CAN/CNL are legacy type codes that may arrive from older data paths.
REVERSAL_TYPES = {'CAN', 'CNL'}   # transaction types that reverse premium via multiplier


def _to_decimal(value) -> Decimal:
    """Safely coerce a value to Decimal."""
    if value is None:
        return Decimal('0')
    return Decimal(str(value))


# Transaction types that never carry a premium impact — ledger entries would
# be meaningless (zero-amount) noise for these.
NO_LEDGER_TYPES = {'NRW', 'LAP'}


def should_write_ledger_entries(policy, event) -> bool:
    """Canonical rule for whether a (policy, event) pair should get BillingLedger
    entries: the policy must be issued (not a quote), the transaction type must
    carry a premium impact, and the premium itself must be known.

    Used by every PolicyEvent creation entry point so the rule lives in exactly
    one place instead of being re-derived (inconsistently) at each call site.
    """
    if getattr(policy, 'issued_at', None) is None:
        return False
    if (getattr(event, 'transaction_type', '') or '').upper() in NO_LEDGER_TYPES:
        return False
    if getattr(event, 'premium', None) is None:
        return False
    return True


def write_transaction_entries(policy, event, created_by: Optional[int] = None) -> List:
    """
    Generate BillingLedger entries for a newly created (or updated) PolicyEvent.

    Adds entries to the SQLAlchemy session but does NOT commit – the caller
    is responsible for committing along with the event itself.

    Args:
        policy:      models.Policy instance (already has billing_type populated)
        event:       models.PolicyEvent instance (already flushed so it has an id)
        created_by:  user id to stamp on created_by, optional

    Returns:
        List of BillingLedger instances added to the session.
    """
    from models import BillingLedger, PolicyTransaction, CommissionAllocation  # local import to avoid circular dep

    billing_type = getattr(policy, 'billing_type', None) or 'company_bill'
    tx = (getattr(event, 'transaction_type', '') or '').upper()

    premium = _to_decimal(event.premium)
    commission_rate = _to_decimal(event.commission_rate)

    # Use PolicyTransaction.gross_commission if available — it reflects the
    # agreement rate applied by the calculator, not just event.commission_rate.
    pt = PolicyTransaction.query.get(event.id)
    if pt and pt.gross_commission is not None:
        commission = _to_decimal(pt.gross_commission)
    else:
        commission = (premium * commission_rate).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

    net_premium = premium - commission

    # Reversals get negative amounts
    multiplier = Decimal('-1') if tx in REVERSAL_TYPES else Decimal('1')

    entry_date = event.transaction_date or event.start_date
    # statement_month is stored as "YYYY-MM" string on PolicyEvent
    statement_month = getattr(event, 'statement_month', None)

    base = dict(
        policy_id=policy.id,
        policy_event_id=event.id,
        insurance_company_id=(
            event.insurance_company_id
            or getattr(policy, 'insurance_company_id', None)
        ),
        entry_date=entry_date,
        statement_month=statement_month,
        reconciled=False,
        created_by=created_by,
    )

    entries: List[BillingLedger] = []

    if billing_type == 'agency_bill':
        entries = [
            BillingLedger(
                **base,
                entry_type='PREMIUM_RECEIVABLE',
                amount=premium * multiplier,
                notes='Full premium receivable from client',
            ),
            BillingLedger(
                **base,
                entry_type='COMMISSION_EARNED',
                amount=commission * multiplier,
                notes=f'Commission at {float(commission_rate * 100):.2f}%',
            ),
            BillingLedger(
                **base,
                entry_type='REMITTANCE_DUE',
                amount=net_premium * multiplier,
                notes='Net premium due to insurer',
            ),
        ]
    else:  # company_bill
        entries = [
            BillingLedger(
                **base,
                entry_type='COMMISSION_EARNED',
                amount=commission * multiplier,
                notes=f'Commission at {float(commission_rate * 100):.2f}% receivable from insurer',
            ),
        ]

    for entry in entries:
        db.session.add(entry)

    return entries


def record_payment(policy_id: int, amount: Decimal,
                   entry_type: str, entry_date,
                   notes: str = '', created_by: Optional[int] = None):
    """
    Record a manual cash-movement entry (PREMIUM_RECEIVED, REMITTANCE_PAID,
    COMMISSION_RECEIVED).

    Args:
        policy_id:   Policy this payment belongs to
        amount:      Amount (positive)
        entry_type:  One of PREMIUM_RECEIVED, REMITTANCE_PAID, COMMISSION_RECEIVED
        entry_date:  Date of the payment
        notes:       Optional description
        created_by:  User who recorded it
    """
    from models import BillingLedger, Policy

    valid = {'PREMIUM_RECEIVED', 'REMITTANCE_PAID', 'COMMISSION_RECEIVED'}
    if entry_type not in valid:
        raise ValueError(f'entry_type must be one of {valid}')

    policy = Policy.query.get(policy_id)
    if policy is None:
        raise ValueError(f'Policy {policy_id} not found')

    entry = BillingLedger(
        policy_id=policy_id,
        insurance_company_id=policy.insurance_company_id,
        entry_type=entry_type,
        amount=_to_decimal(amount),
        entry_date=entry_date,
        reconciled=False,
        notes=notes,
        created_by=created_by,
    )
    db.session.add(entry)
    return entry


# ---------------------------------------------------------------------------
# Reporting helpers
# ---------------------------------------------------------------------------

def get_ar_balance(policy_id: int) -> Decimal:
    """
    Accounts-receivable balance for a single agency-bill policy.
    = PREMIUM_RECEIVABLE − PREMIUM_RECEIVED  (positive = still owed)
    """
    from models import BillingLedger
    from sqlalchemy import func

    row = db.session.query(
        func.sum(
            db.case(
                (BillingLedger.entry_type == 'PREMIUM_RECEIVABLE', BillingLedger.amount),
                (BillingLedger.entry_type == 'PREMIUM_RECEIVED',   -BillingLedger.amount),
                else_=Decimal('0'),
            )
        )
    ).filter(BillingLedger.policy_id == policy_id).scalar()

    return _to_decimal(row)


def get_trust_balance(insurance_company_id: Optional[int] = None) -> Decimal:
    """
    Trust-account balance = PREMIUM_RECEIVED − REMITTANCE_PAID (what we're
    still holding on behalf of the insurer for agency-bill policies).

    Pass insurance_company_id to scope to one insurer.
    """
    from models import BillingLedger
    from sqlalchemy import func

    q = db.session.query(
        func.sum(
            db.case(
                (BillingLedger.entry_type == 'PREMIUM_RECEIVED', BillingLedger.amount),
                (BillingLedger.entry_type == 'REMITTANCE_PAID',  -BillingLedger.amount),
                else_=Decimal('0'),
            )
        )
    )
    if insurance_company_id:
        q = q.filter(BillingLedger.insurance_company_id == insurance_company_id)

    return _to_decimal(q.scalar())


def get_commission_summary(start_date, end_date,
                           insurance_company_id: Optional[int] = None) -> dict:
    """
    Returns earned vs received commission totals for a date range.

    Args:
        start_date / end_date: entry_date range (inclusive)
        insurance_company_id:  optional filter

    Returns:
        {
            'earned':   Decimal,  # COMMISSION_EARNED in period
            'received': Decimal,  # COMMISSION_RECEIVED in period
            'outstanding': Decimal,
        }
    """
    from models import BillingLedger
    from sqlalchemy import func

    def _sum(entry_type):
        q = db.session.query(func.sum(BillingLedger.amount)).filter(
            BillingLedger.entry_type == entry_type,
            BillingLedger.entry_date >= start_date,
            BillingLedger.entry_date <= end_date,
        )
        if insurance_company_id:
            q = q.filter(BillingLedger.insurance_company_id == insurance_company_id)
        return _to_decimal(q.scalar())

    earned = _sum('COMMISSION_EARNED')
    received = _sum('COMMISSION_RECEIVED')
    return {
        'earned': earned,
        'received': received,
        'outstanding': earned - received,
    }


def backfill_ledger_entries(dry_run: bool = False) -> dict:
    """Idempotent backfill: write BillingLedger entries for every PolicyEvent
    that does not yet have any ledger rows.

    Args:
        dry_run: If True, reports counts without writing anything.

    Returns:
        Summary dict with keys: total_events, already_had_entries,
        processed, skipped, errors, dry_run.
    """
    from models import PolicyEvent, BillingLedger, Policy

    already_done = {
        row[0]
        for row in db.session.query(BillingLedger.policy_event_id)
                              .filter(BillingLedger.policy_event_id.isnot(None))
                              .all()
    }

    events = PolicyEvent.query.all()
    to_process = [e for e in events if e.id not in already_done]

    processed = 0
    skipped = 0
    errors = []

    for event in to_process:
        try:
            policy = Policy.query.get(event.policy_id)
            if policy is None:
                skipped += 1
                continue
            if not dry_run:
                write_transaction_entries(policy=policy, event=event, created_by='backfill')
            processed += 1
        except Exception as exc:
            errors.append({'event_id': event.id, 'error': str(exc)})
            skipped += 1

    if not dry_run:
        db.session.commit()

    return {
        'dry_run': dry_run,
        'total_events': len(events),
        'already_had_entries': len(already_done),
        'processed': processed,
        'skipped': skipped,
        'errors': errors,
    }


def get_remittance_summary(insurance_company_id: Optional[int] = None) -> dict:
    """
    What we owe the insurer vs what we've already paid.
    Scoped to agency-bill entries.

    Returns:
        {
            'due':  Decimal,
            'paid': Decimal,
            'outstanding': Decimal,
        }
    """
    from models import BillingLedger
    from sqlalchemy import func

    def _sum(entry_type):
        q = db.session.query(func.sum(BillingLedger.amount)).filter(
            BillingLedger.entry_type == entry_type,
        )
        if insurance_company_id:
            q = q.filter(BillingLedger.insurance_company_id == insurance_company_id)
        return _to_decimal(q.scalar())

    due = _sum('REMITTANCE_DUE')
    paid = _sum('REMITTANCE_PAID')
    return {
        'due': due,
        'paid': paid,
        'outstanding': due - paid,
    }
