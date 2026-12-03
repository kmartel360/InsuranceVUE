"""Audited administrative corrections; caller owns the aggregate lock and commit."""

from copy import deepcopy
from decimal import Decimal

import sqlalchemy as sa

import models
from app.extensions import db
from app.utils.core.audit import create_audit_log
from app.utils.core.optimistic_locking import check_version, increment_version

from .rewrite_auto_quote_service import (
    PolicyRewriteQuoteError,
    _transaction_type_matches,
    commission_amounts,
    json_safe,
    opening_transaction_type,
    validate_financial_basis,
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
        stmt = sa.select(model).where(model.quote_id == quote.id).order_by(model.id)
        if lock:
            stmt = stmt.with_for_update()
        rows.extend(db.session.execute(stmt).scalars().all())
    return rows


def draft_renewals(quote, *, lock=False):
    stmt = (
        sa.select(models.PolicyRewriteQuote)
        .where(
            models.PolicyRewriteQuote.renewal_of_id == quote.id,
            models.PolicyRewriteQuote.status == "quote",
        )
        .order_by(models.PolicyRewriteQuote.id)
    )
    if lock:
        stmt = stmt.with_for_update().execution_options(populate_existing=True)
    return db.session.execute(stmt).scalars().all()


def insurer_agreements(quote):
    rows = db.session.execute(
        sa.select(models.CommissionCompanyAgreement)
        .where(
            models.CommissionCompanyAgreement.insurance_company_id == quote.insurance_company_id,
            models.CommissionCompanyAgreement.line_of_business_id == quote.line_of_business_id,
        )
        .order_by(models.CommissionCompanyAgreement.id)
    ).scalars().all()
    return [
        {
            "id": row.id,
            "insurance_company_id": row.insurance_company_id,
            "insurance_company_name": row.insurance_company.name if row.insurance_company else None,
            "line_of_business_id": row.line_of_business_id,
            "label": row.label,
            "commission_rate": str(Decimal(row.commission_rate)),
            "transaction_types": row.transaction_types,
            "effective_date": row.effective_date.isoformat() if row.effective_date else None,
            "end_date": row.end_date.isoformat() if row.end_date else None,
        }
        for row in rows
    ]


def require_issued(quote):
    if quote.status != "issued":
        raise PolicyRewriteQuoteError("Administrative corrections require an issued policy.", 409)
    if quote.is_historical_stub:
        raise PolicyRewriteQuoteError(
            "Historical stub terms are read-only and cannot be corrected.", 409
        )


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
    agreement_id = data.get("commission_agreement_id")
    current_company = basis.get("company") or {}
    current_agreement_id = current_company.get("id")
    agreement_changed = agreement_id is not None and agreement_id != current_agreement_id
    if agreement_changed:
        agreement = db.session.execute(
            sa.select(models.CommissionCompanyAgreement).where(
                models.CommissionCompanyAgreement.id == agreement_id,
                models.CommissionCompanyAgreement.insurance_company_id == quote.insurance_company_id,
                models.CommissionCompanyAgreement.line_of_business_id == quote.line_of_business_id,
            )
        ).scalar_one_or_none()
        expected_tx_type = (
            target.transaction_type
            if target.transaction_type in ("NBS", "RWL")
            else opening_transaction_type(quote)
        )
        effective_ref_date = quote.start_date
        if (
            agreement is None
            or not _transaction_type_matches(agreement.transaction_types, expected_tx_type)
            or (agreement.effective_date and agreement.effective_date > effective_ref_date)
            or (agreement.end_date and agreement.end_date < effective_ref_date)
        ):
            raise PolicyRewriteQuoteError(
                "Select an eligible insurer commission agreement for this policy's insurer, line of business, and effective date.",
            )
        if agreement.criteria:
            raise PolicyRewriteQuoteError(
                "The selected insurer agreement has underwriting criteria that cannot be evaluated automatically.",
            )
        basis["company"] = {
            "id": agreement.id,
            "name": agreement.insurance_company.name if agreement.insurance_company else current_company.get("name"),
            "rate": str(Decimal(agreement.commission_rate)),
            "effective_date": agreement.effective_date.isoformat() if agreement.effective_date else None,
            "label": agreement.label,
        }
    premium_changed = target.premium != data["premium"]
    amounts_changed = premium_changed or agreement_changed
    if amounts_changed:
        validate_financial_basis(basis)
    if source_key(target) and amounts_changed:
        raise PolicyRewriteQuoteError(
            "Correct premium and insurer agreement on the original transaction; its linked inverses update together. "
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
        if target.transaction_type in ("NBS", "RWL"):
            if premium_changed and quote.opening_premium_unrecorded:
                quote.opening_premium_unrecorded = False
            if agreement_changed:
                # Propagate corrected opening insurer agreement to quote basis so future
                # endorsements, cancellations, and renewals inherit the corrected rate.
                quote.commission_agreement_id = agreement.id
                quote.commission_basis = deepcopy(basis)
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


def edit_policy_number_with_previous(quote, data):
    require_issued(quote)
    previous = quote.policy_number
    number = data["policy_number"]
    if previous == number:
        raise PolicyRewriteQuoteError("The policy number has not changed.")
    conflicts = db.session.execute(
        sa.select(models.PolicyRewriteQuote)
        .where(
            models.PolicyRewriteQuote.status == "issued",
            models.PolicyRewriteQuote.insurance_company_id == quote.insurance_company_id,
            models.PolicyRewriteQuote.policy_number == number,
            models.PolicyRewriteQuote.id != quote.id,
        )
        .with_for_update()
    ).scalars().all()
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
    return changed, previous_numbers


def edit_policy_number(quote, data):
    changed, _ = edit_policy_number_with_previous(quote, data)
    return changed
