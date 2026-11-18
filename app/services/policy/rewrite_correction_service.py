"""Audited administrative corrections; caller owns the aggregate lock and commit."""

from copy import deepcopy
from decimal import Decimal

import models
from app.extensions import db
from app.utils.core.audit import create_audit_log
from app.utils.optimistic_locking import check_version, increment_version
from .rewrite_auto_quote_service import (
    PolicyRewriteQuoteError, commission_amounts, json_safe, validate_financial_basis,
)
from .rewrite_change_service import MONEY_FIELDS

LEDGERS = {
    "policy": models.PolicyRewriteTransaction,
    "lifecycle": models.PolicyRewriteLifecycleTransaction,
}


def ledger_for(row):
    return "policy" if isinstance(row, models.PolicyRewriteTransaction) else "lifecycle"


def transaction_state(row):
    return json_safe({
        "id": row.id, "ledger": ledger_for(row),
        "transaction_type": row.transaction_type,
        "effective_date": row.effective_date,
        "premium": row.premium, "statement_month": row.statement_month,
        "status": row.status,
        "agreement_snapshot": deepcopy(row.agreement_snapshot),
        **{field: getattr(row, field) for field in MONEY_FIELDS},
        "reconciled": row.reconciled,
        "reconciled_at": row.reconciled_at,
        "reconciled_by": row.reconciled_by,
    })


def source_key(row):
    if isinstance(row, models.PolicyRewriteTransaction):
        return ("policy", row.reversal_of_id) if row.reversal_of_id else None
    if row.inverse_of_id:
        return "lifecycle", row.inverse_of_id
    source_id = row.original_change_transaction_id or row.renewal_transaction_id
    return ("policy", source_id) if source_id else None


def financial_rows(quote, *, lock=False):
    rows = []
    for model in LEDGERS.values():
        query = model.query.filter_by(quote_id=quote.id).order_by(model.id)
        rows.extend((query.with_for_update() if lock else query).all())
    return rows


def draft_renewals(quote, *, lock=False):
    query = models.PolicyRewriteQuote.query.filter_by(
        renewal_of_id=quote.id, status="quote",
    ).order_by(models.PolicyRewriteQuote.id)
    return (query.with_for_update() if lock else query).all()


def require_issued(quote):
    if quote.status != "issued":
        raise PolicyRewriteQuoteError("Administrative corrections require an issued policy.", 409)


def edit_transaction(quote, ledger, transaction_id, data):
    require_issued(quote)
    rows = financial_rows(quote, lock=True)
    by_key = {(ledger_for(row), row.id): row for row in rows}
    target = by_key.get((ledger, transaction_id))
    if target is None:
        raise PolicyRewriteQuoteError("Transaction not found.", 404)
    if target.status == "confirmed" and data["statement_month"] is None:
        raise PolicyRewriteQuoteError("A confirmed transaction requires a statement month.")
    if target.status == "pending" and data["statement_month"] is not None:
        raise PolicyRewriteQuoteError("Use Confirm financials to finalize a pending transaction.")
    if target.status == "confirmed" and data["premium"] is None:
        raise PolicyRewriteQuoteError("A confirmed transaction requires a known premium.")
    if target.transaction_type in ("NBS", "RWL") and (
        data["premium"] is None or data["premium"] < 0
    ):
        raise PolicyRewriteQuoteError("Opening premium must be known and nonnegative.")

    basis = deepcopy(target.agreement_snapshot)
    basis["company"]["rate"] = str(data["insurer_rate"])
    for tier in ("brokerage", "agent"):
        basis[tier]["percentage"] = str(data[f"{tier}_percentage"])
    basis["branch"]["percentage"] = str(
        Decimal("100") - data["brokerage_percentage"] - data["agent_percentage"]
    )
    # Compare numeric rates, not their JSON string formatting.
    amounts_changed = target.premium != data["premium"] or any(
        Decimal(target.agreement_snapshot[tier][field]) != Decimal(basis[tier][field])
        for tier, field in (
            ("company", "rate"), ("brokerage", "percentage"),
            ("agent", "percentage"),
        )
    )
    if amounts_changed:
        validate_financial_basis(basis)
    if source_key(target) and amounts_changed:
        raise PolicyRewriteQuoteError(
            "Correct amounts and rates on the original transaction; its linked inverses update together. "
            "This inverse's statement month can be edited independently.", 409,
        )
    if not amounts_changed and target.statement_month == data["statement_month"]:
        raise PolicyRewriteQuoteError("No transaction values changed.")

    affected = [target]
    if amounts_changed:
        for row in affected:
            children = [child for child in rows if source_key(child) == (ledger_for(row), row.id)]
            if any(child in affected for child in children):
                raise PolicyRewriteQuoteError("The financial inverse links contain a cycle.", 409)
            affected.extend(children)
    if any(row.reconciled for row in affected) and not data["clear_reconciliation"]:
        raise PolicyRewriteQuoteError(
            "Confirm that reconciliation will be cleared on every affected reconciled transaction.", 409,
        )
    before = {(ledger_for(row), row.id): transaction_state(row) for row in affected}
    target.statement_month = data["statement_month"]
    if amounts_changed:
        target.premium = data["premium"]
        target.agreement_snapshot = basis
        if target.status == "confirmed":
            for field, amount in zip(MONEY_FIELDS, commission_amounts(target.premium, basis)):
                setattr(target, field, amount)
        for row in affected[1:]:
            source = by_key[source_key(row)]
            row.premium = -source.premium if source.premium is not None else None
            row.agreement_snapshot = deepcopy(source.agreement_snapshot)
            if row.status == "confirmed":
                if source.status != "confirmed":
                    raise PolicyRewriteQuoteError("A confirmed inverse has an unconfirmed source.", 409)
                for field in MONEY_FIELDS:
                    setattr(row, field, -getattr(source, field))
    increment_version(quote)
    for row in affected:
        row.reconciled = False
        row.reconciled_at = None
        row.reconciled_by = None
        create_audit_log(
            db, operation="update", entity_type=f"policy_rewrite_{ledger_for(row)}_correction",
            entity_id=row.id,
            changes={
                "quote_id": quote.id, "previous_version": data["version"], "version": quote.version,
                "reason": data["reason"], "source": {"ledger": ledger, "id": target.id},
                "before": before[(ledger_for(row), row.id)], "after": transaction_state(row),
            },
            note="Policy-rewrite transaction corrected.",
        )
    db.session.flush()
    return affected


def _chain_root(quote):
    seen = set()
    while quote.renewal_of_id is not None:
        if quote.id in seen:
            raise PolicyRewriteQuoteError("The renewal chain contains a cycle.", 409)
        seen.add(quote.id)
        quote = db.session.get(models.PolicyRewriteQuote, quote.renewal_of_id)
        if quote is None:
            raise PolicyRewriteQuoteError("The renewal predecessor is missing.", 409)
    return quote.id


def edit_policy_number(quote, data):
    require_issued(quote)
    previous = quote.policy_number
    number = data["policy_number"]
    if previous == number:
        raise PolicyRewriteQuoteError("The policy number has not changed.")
    conflicts = models.PolicyRewriteQuote.query.filter(
        models.PolicyRewriteQuote.status == "issued",
        models.PolicyRewriteQuote.policy_number == number,
        models.PolicyRewriteQuote.id != quote.id,
    ).all()
    if any(_chain_root(other) != _chain_root(quote) for other in conflicts):
        raise PolicyRewriteQuoteError("This policy number belongs to another policy chain.", 409)
    drafts = {row.id: row for row in draft_renewals(quote, lock=True)}
    for selected in data["draft_renewals"]:
        draft = drafts.get(selected["id"])
        if draft is None:
            raise PolicyRewriteQuoteError("A selected renewal is no longer a draft of this term.", 409)
        check_version(draft, selected["version"])
    previous_numbers = {quote.id: previous, **{row.id: row.policy_number for row in drafts.values()}}
    quote.policy_number = number
    increment_version(quote)
    changed = [quote]
    for selected in data["draft_renewals"]:
        draft = drafts[selected["id"]]
        draft.policy_number = number
        increment_version(draft)
        changed.append(draft)
    for row in changed:
        create_audit_log(
            db, operation="update", entity_type="policy_rewrite_quote", entity_id=row.id,
            changes={
                "action": "correct_policy_number", "source_quote_id": quote.id,
                "previous_version": row.version - 1, "version": row.version,
                "reason": data["reason"],
                "before": {"policy_number": previous_numbers[row.id]},
                "after": {"policy_number": number},
            },
            note="Policy-rewrite policy number corrected.",
        )
    db.session.flush()
    return changed
