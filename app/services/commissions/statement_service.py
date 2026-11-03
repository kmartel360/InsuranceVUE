"""
Statement Service
=================
Business logic for insurer statement creation, auto-matching, manual
matching, and reconciliation.

Reconciliation flow
-------------------
1. create_statement()          – create header
2. add_items()                 – load line items (manual entry or parsed from file)
3. auto_match()                – attempt system match by policy_number + month
4. manual_match_item()         – user resolves unmatched / disputed items
5. reconcile_statement()       – finalise: write COMMISSION_RECEIVED ledger
                                 entries, mark statement reconciled
"""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from typing import List, Optional

from app.extensions import db
from app.services.policy.ledger_service import _to_decimal


# ---------------------------------------------------------------------------
# Statement CRUD
# ---------------------------------------------------------------------------

def create_statement(insurance_company_id: int, statement_month: str,
                     statement_date=None, reported_premium=None,
                     reported_commission=None, file_name: str = None,
                     notes: str = None, uploaded_by: int = None):
    """
    Create an InsurerStatement header.  Raises ValueError if one already
    exists for this company + month.
    """
    from models import InsurerStatement

    existing = InsurerStatement.query.filter_by(
        insurance_company_id=insurance_company_id,
        statement_month=statement_month,
    ).first()
    if existing:
        raise ValueError(
            f'Statement for company {insurance_company_id} month {statement_month} already exists '
            f'(id={existing.id})'
        )

    stmt = InsurerStatement(
        insurance_company_id=insurance_company_id,
        statement_month=statement_month,
        statement_date=statement_date,
        reported_premium=reported_premium,
        reported_commission=reported_commission,
        file_name=file_name,
        notes=notes,
        uploaded_by=uploaded_by,
        status='uploaded',
    )
    db.session.add(stmt)
    db.session.flush()
    return stmt


def add_items(statement_id: int, items: List[dict]) -> List:
    """
    Bulk-add line items to a statement.

    Each dict in `items` must contain:
        raw_policy_number, raw_commission

    Optional keys:
        raw_transaction_type, raw_premium, raw_commission_rate, raw_insured_name, notes

    Returns list of created StatementItem objects.
    """
    from models import StatementItem, InsurerStatement

    stmt = InsurerStatement.query.get(statement_id)
    if not stmt:
        raise ValueError(f'Statement {statement_id} not found')
    if stmt.status == 'reconciled':
        raise ValueError('Cannot add items to a reconciled statement')

    created = []
    for row in items:
        item = StatementItem(
            statement_id=statement_id,
            raw_policy_number=str(row['raw_policy_number']).strip(),
            raw_transaction_type=row.get('raw_transaction_type'),
            raw_premium=row.get('raw_premium'),
            raw_commission_rate=row.get('raw_commission_rate'),
            raw_commission=row['raw_commission'],
            raw_insured_name=row.get('raw_insured_name'),
            notes=row.get('notes'),
            match_status='unmatched',
        )
        db.session.add(item)
        created.append(item)

    db.session.flush()
    return created


# ---------------------------------------------------------------------------
# Auto-matching
# ---------------------------------------------------------------------------

def _lock_statement(statement_id):
    from models import InsurerStatement
    stmt = InsurerStatement.query.filter_by(id=statement_id).with_for_update().first()
    if stmt is None:
        raise ValueError(f'Statement {statement_id} not found')
    db.session.refresh(stmt)
    if stmt.reconciled_at is not None or stmt.status == 'reconciled':
        raise ValueError('Cannot modify a closed statement')
    return stmt


def _lock_events(event_ids):
    from models import PolicyTransaction, PolicyTerm
    from app.services.policy.history_service import lock_term, lock_transaction
    events = PolicyTransaction.query.filter(PolicyTransaction.id.in_(event_ids)).all()
    terms = PolicyTerm.query.filter(
        PolicyTerm.id.in_({event.policy_id for event in events}),
    ).order_by(PolicyTerm.policy_id, PolicyTerm.id).all()
    for term in terms:
        lock_term(term)
    for event in sorted(events, key=lambda row: row.id):
        lock_transaction(event)


def auto_match(statement_id: int) -> dict:
    """
    Attempt to automatically match unmatched statement items to PolicyTransaction
    records using:
        policy_number + statement_month (+ transaction_type if provided)

    Returns summary dict:
        { 'matched': int, 'unmatched': int, 'discrepancies': int }
    """
    from models import StatementItem, InsurerStatement, PolicyTerm, PolicyTransaction

    stmt = _lock_statement(statement_id)
    # Lock all candidate chains before any item so multi-policy statements use
    # the same chain -> transaction -> item ordering as manual edits/deletions.
    candidates = PolicyTransaction.query.join(PolicyTerm).filter(
        PolicyTerm.insurance_company_id == stmt.insurance_company_id,
        PolicyTransaction.statement_month == stmt.statement_month,
    ).all()
    _lock_events([event.id for event in candidates])

    matched = unmatched = discrepancies = 0

    items = StatementItem.query.filter_by(
        statement_id=statement_id,
        match_status='unmatched',
    ).with_for_update().populate_existing().all()

    for item in items:
        # Find a policy by number
        policy = PolicyTerm.query.filter_by(
            policy_number=item.raw_policy_number,
            insurance_company_id=stmt.insurance_company_id,
        ).first()

        if not policy:
            unmatched += 1
            continue

        # Find best matching event in the same statement month
        event_q = PolicyTransaction.query.filter(
            PolicyTransaction.policy_id == policy.id,
            PolicyTransaction.statement_month == stmt.statement_month,
            PolicyTransaction.deleted_at.is_(None),
        )
        if item.raw_transaction_type:
            event_q = event_q.filter(
                PolicyTransaction.transaction_type == item.raw_transaction_type.upper()
            )

        event = event_q.order_by(PolicyTransaction.transaction_date.desc()).first()

        if not event:
            unmatched += 1
            continue

        # Calculate expected commission from the event
        expected = (_to_decimal(event.premium) * _to_decimal(event.commission_rate)).quantize(
            Decimal('0.01'), rounding=ROUND_HALF_UP
        )
        raw = _to_decimal(item.raw_commission)
        discrepancy = (raw - expected).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

        item.policy_id       = policy.id
        item.policy_event_id = event.id
        item.match_status    = 'auto'
        item.discrepancy_amount = discrepancy if discrepancy != 0 else None

        matched += 1
        if discrepancy != 0:
            discrepancies += 1

    db.session.flush()

    # Update statement status
    if stmt.status == 'uploaded':
        stmt.status = 'in_review'

    return {'matched': matched, 'unmatched': unmatched, 'discrepancies': discrepancies}


# ---------------------------------------------------------------------------
# Manual match / unmatch
# ---------------------------------------------------------------------------

def manual_match_item(item_id: int, policy_event_id: int,
                      notes: str = None) -> 'StatementItem':
    """
    Manually link a statement item to a PolicyTransaction.
    Recalculates the discrepancy amount.
    """
    from models import StatementItem, PolicyTransaction

    item  = StatementItem.query.get(item_id)
    event = PolicyTransaction.query.get(policy_event_id)

    if not item:
        raise ValueError(f'Statement item {item_id} not found')
    if not event:
        raise ValueError(f'Policy event {policy_event_id} not found')
    _lock_statement(item.statement_id)
    _lock_events([event.id, item.policy_event_id])
    db.session.refresh(item, with_for_update=True)

    expected = (_to_decimal(event.premium) * _to_decimal(event.commission_rate)).quantize(
        Decimal('0.01'), rounding=ROUND_HALF_UP
    )
    raw = _to_decimal(item.raw_commission)
    discrepancy = raw - expected

    item.policy_id        = event.policy_id
    item.policy_event_id  = policy_event_id
    item.match_status     = 'manual'
    item.discrepancy_amount = discrepancy if discrepancy != 0 else None
    if notes:
        item.notes = notes

    db.session.flush()
    return item


def unmatch_item(item_id: int) -> 'StatementItem':
    """Remove match linkage so an item can be re-matched."""
    from models import StatementItem

    item = StatementItem.query.get(item_id)
    if not item:
        raise ValueError(f'Statement item {item_id} not found')
    _lock_statement(item.statement_id)
    _lock_events([item.policy_event_id])
    db.session.refresh(item, with_for_update=True)

    item.policy_id        = None
    item.policy_event_id  = None
    item.match_status     = 'unmatched'
    item.discrepancy_amount = None
    item.ledger_entry_id  = None
    db.session.flush()
    return item


# ---------------------------------------------------------------------------
# Reconciliation
# ---------------------------------------------------------------------------

def reconcile_statement(statement_id: int, user_id: int = None,
                        allow_unmatched: bool = False) -> dict:
    """
    Finalise a statement:
    1. Optionally reject if unmatched items remain.
    2. For each matched item write a COMMISSION_RECEIVED BillingLedger entry.
    3. Mark the statement reconciled (or discrepancy if any differences).

    Args:
        statement_id:   statement to finalise
        user_id:        user performing reconciliation
        allow_unmatched: if False (default) raises ValueError if any
                         items are still unmatched

    Returns summary dict.
    """
    from models import InsurerStatement, StatementItem, BillingLedger

    stmt = _lock_statement(statement_id)

    items = StatementItem.query.filter_by(statement_id=statement_id).all()
    _lock_events([item.policy_event_id for item in items])
    items = StatementItem.query.filter_by(statement_id=statement_id).with_for_update().populate_existing().all()
    unmatched_items = [i for i in items if i.match_status == 'unmatched']

    if unmatched_items and not allow_unmatched:
        raise ValueError(
            f'{len(unmatched_items)} item(s) are still unmatched. '
            'Resolve them or pass allow_unmatched=True to close anyway.'
        )

    ledger_entries_written = 0
    discrepancy_total = Decimal('0')

    for item in items:
        if item.match_status == 'unmatched':
            continue  # skip if allow_unmatched was True

        # Write COMMISSION_RECEIVED ledger entry
        entry = BillingLedger(
            policy_id=item.policy_id,
            policy_event_id=item.policy_event_id,
            insurance_company_id=stmt.insurance_company_id,
            entry_type='COMMISSION_RECEIVED',
            amount=_to_decimal(item.raw_commission),
            entry_date=stmt.statement_date or datetime.utcnow().date(),
            statement_month=stmt.statement_month,
            reconciled=True,
            notes=f'From statement {stmt.statement_month} (id={statement_id})',
            created_by=user_id,
        )
        db.session.add(entry)
        db.session.flush()

        item.ledger_entry_id = entry.id
        ledger_entries_written += 1

        if item.discrepancy_amount:
            discrepancy_total += _to_decimal(item.discrepancy_amount)

    # Finalise statement status
    now = datetime.utcnow()
    has_discrepancy = discrepancy_total != 0 or bool(unmatched_items)
    stmt.status        = 'discrepancy' if has_discrepancy else 'reconciled'
    stmt.reconciled_at = now
    stmt.reconciled_by = user_id

    db.session.flush()

    return {
        'statement_id': statement_id,
        'status': stmt.status,
        'ledger_entries_written': ledger_entries_written,
        'discrepancy_total': float(discrepancy_total),
        'unmatched_remaining': len(unmatched_items),
    }


# ---------------------------------------------------------------------------
# Queries
# ---------------------------------------------------------------------------

def get_statement_summary(statement_id: int) -> dict:
    """Return a summary with match and discrepancy stats."""
    from models import InsurerStatement, StatementItem
    from sqlalchemy import func

    stmt = InsurerStatement.query.get(statement_id)
    if not stmt:
        raise ValueError(f'Statement {statement_id} not found')

    totals = db.session.query(
        func.count(StatementItem.id).label('total'),
        func.sum(
            db.case((StatementItem.match_status != 'unmatched', 1), else_=0)
        ).label('matched'),
        func.sum(StatementItem.raw_commission).label('raw_commission_total'),
        func.sum(StatementItem.discrepancy_amount).label('discrepancy_total'),
    ).filter(StatementItem.statement_id == statement_id).one()

    return {
        **stmt.to_dict(),
        'stats': {
            'total_items': totals.total or 0,
            'matched_items': totals.matched or 0,
            'unmatched_items': (totals.total or 0) - (totals.matched or 0),
            'raw_commission_total': float(totals.raw_commission_total or 0),
            'discrepancy_total': float(totals.discrepancy_total or 0),
        }
    }
