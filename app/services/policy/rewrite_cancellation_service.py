"""Rewrite-only cancellation commands; caller locks the quote and commits audit."""

from copy import deepcopy
from datetime import UTC, datetime, time, timedelta
from decimal import Decimal

import sqlalchemy as sa

import models
from app.extensions import db
from app.utils.core.optimistic_locking import increment_version

from . import rewrite_change_service as changes
from . import rewrite_lines
from .rewrite_auto_quote_service import (
    PolicyRewriteQuoteError,
    financial_basis_matches,
    has_financial_correction,
    opening_transaction_type,
    saved_financial_amounts,
)


def active_cancellation(quote):
    return db.session.execute(
        sa.select(models.PolicyRewriteCancellation).where(
            models.PolicyRewriteCancellation.quote_id == quote.id,
            models.PolicyRewriteCancellation.restored_at.is_(None),
        )
    ).scalar_one_or_none()


def transactions(quote):
    return list(
        db.session.execute(
            sa.select(models.PolicyRewriteLifecycleTransaction)
            .where(models.PolicyRewriteLifecycleTransaction.quote_id == quote.id)
            .order_by(models.PolicyRewriteLifecycleTransaction.id)
        )
        .scalars()
        .all()
    )


def require_change_allowed(quote, change=None):
    if quote.is_historical_stub:
        raise PolicyRewriteQuoteError(
            "Historical stub terms are read-only and cannot have policy changes.", 409
        )
    if active_cancellation(quote):
        raise PolicyRewriteQuoteError("This policy is recorded as cancelled. Withdraw or reinstate cancellation before making policy changes.", 409)
    if change:
        cancellations = db.session.execute(
            sa.select(models.PolicyRewriteCancellation).where(
                models.PolicyRewriteCancellation.quote_id == quote.id
            )
        ).scalars().all()
        for cancellation in cancellations:
            if change.id in cancellation.invalidated_draft_ids:
                raise PolicyRewriteQuoteError("Cancellation invalidated this draft. Keep it for reference and start a fresh draft after restoration.", 409)


_UNSET = object()


def coverage_state(quote, now=None, *, cancellation=_UNSET):
    now = now or datetime.now(UTC)
    if cancellation is _UNSET:
        cancellation = active_cancellation(quote)
    start = datetime.combine(quote.start_date, time(0, 1), changes.TORONTO)
    expiry = datetime.combine(quote.expiry_date, time(0, 1), changes.TORONTO)
    return {
        "recorded_status": "cancelled" if cancellation else quote.status,
        "cancellation_id": cancellation.id if cancellation else None,
        "cancellation_effective_at": changes.local_time(cancellation.effective_at) if cancellation else None,
        "in_force": quote.status == "issued" and start <= now < expiry and (
            cancellation is None or now < cancellation.effective_at
        ),
        "term_state": (
            "withdrawn" if quote.status == "withdrawn"
            else "quote" if quote.status == "quote"
            else "cancelled" if cancellation and now >= cancellation.effective_at
            else "expired" if now >= expiry
            else "future" if now < start else "in_force"
        ),
    }


def preview(quote, data, user):
    from app.services.auth.rbac import user_is_admin

    if quote.status != "issued":
        raise PolicyRewriteQuoteError("Only an issued policy can be cancelled.", 409)
    if quote.is_historical_stub:
        raise PolicyRewriteQuoteError("Historical stub terms cannot be cancelled.", 409)
    if active_cancellation(quote):
        raise PolicyRewriteQuoteError("This term already has a recorded cancellation.", 409)
    # Block cancelling a predecessor term while an active issued renewal exists (Decision A4).
    issued_renewal = db.session.execute(
        sa.select(models.PolicyRewriteQuote).where(
            models.PolicyRewriteQuote.renewal_of_id == quote.id,
            models.PolicyRewriteQuote.status == "issued",
        )
    ).scalar_one_or_none()
    if issued_renewal is not None and active_cancellation(issued_renewal) is None:
        raise PolicyRewriteQuoteError(
            "Cancel the issued renewal term before cancelling this predecessor term.", 409
        )
    effective = changes.toronto_instant(data["effective_at"])
    start = datetime.combine(quote.start_date, time(0, 1), changes.TORONTO)
    end = datetime.combine(quote.expiry_date, time(0, 1), changes.TORONTO)
    if not start <= effective < end:
        raise PolicyRewriteQuoteError("Cancellation must take effect within the original term.")
    if effective.astimezone(changes.TORONTO).date() < datetime.now(changes.TORONTO).date() - timedelta(days=90):
        if not user_is_admin(user):
            raise PolicyRewriteQuoteError("An administrator is required for cancellation backdated more than 90 days.", 403)
    affected = db.session.execute(
        sa.select(models.PolicyRewriteChange)
        .where(
            models.PolicyRewriteChange.quote_id == quote.id,
            models.PolicyRewriteChange.status == "issued",
            models.PolicyRewriteChange.effective_at >= effective,
        )
        .order_by(models.PolicyRewriteChange.effective_at.desc(), models.PolicyRewriteChange.id.desc())
    ).scalars().all()
    earlier = db.session.execute(
        sa.select(models.PolicyRewriteChange)
        .where(
            models.PolicyRewriteChange.quote_id == quote.id,
            models.PolicyRewriteChange.status == "issued",
            models.PolicyRewriteChange.effective_at < effective,
        )
        .order_by(models.PolicyRewriteChange.effective_at.desc(), models.PolicyRewriteChange.id.desc())
    ).scalars().first()
    snapshot = changes.issued_snapshot(quote, earlier)
    if isinstance(quote.commission_basis, dict) and quote.commission_basis:
        snapshot["commission_basis"] = deepcopy(quote.commission_basis)
    rewrite_lines.contract_for_snapshot(quote, snapshot)
    return effective, affected, snapshot


def make_transaction(quote, cancellation, kind, premium, effective_date, **links):
    source = None
    if links.get("inverse_of_id"):
        source = db.session.get(models.PolicyRewriteLifecycleTransaction, links["inverse_of_id"])
    elif links.get("adjustment_of_id"):
        source = db.session.get(models.PolicyRewriteLifecycleTransaction, links["adjustment_of_id"])
    elif links.get("original_change_transaction_id") or links.get("renewal_transaction_id"):
        source = db.session.get(
            models.PolicyRewriteTransaction,
            links.get("original_change_transaction_id") or links["renewal_transaction_id"],
        )
    row = models.PolicyRewriteLifecycleTransaction(
        quote_id=quote.id, cancellation_id=cancellation.id, transaction_type=kind,
        premium=premium, effective_date=effective_date, status="pending",
        agreement_snapshot=deepcopy(
            source.agreement_snapshot if source else cancellation.contract_snapshot["commission_basis"]
        ), **links,
    )
    db.session.add(row)
    return row


def inverse_source(row):
    if row.renewal_transaction_id:
        source = db.session.get(models.PolicyRewriteTransaction, row.renewal_transaction_id)
        expected = "RWL"
    elif row.original_change_transaction_id:
        source = db.session.get(models.PolicyRewriteTransaction, row.original_change_transaction_id)
        expected = "PCH"
    elif row.inverse_of_id:
        source = db.session.get(models.PolicyRewriteLifecycleTransaction, row.inverse_of_id)
        expected = "XLC" if row.transaction_type == "XLC_REV" else "PCH_VOID"
    else:
        return None
    if (
        source is None or source.quote_id != row.quote_id or source.transaction_type != expected
        or source.effective_date != row.effective_date or source.agreement_snapshot != row.agreement_snapshot
        or (row.inverse_of_id and source.cancellation_id != row.cancellation_id)
    ):
        raise PolicyRewriteQuoteError("The linked financial source does not match the saved cancellation.", 409)
    return source


def confirm(row, premium, month):
    cancellation = db.session.get(models.PolicyRewriteCancellation, row.cancellation_id)
    if row.status != "pending":
        raise PolicyRewriteQuoteError("Financials are already confirmed. Use Edit transactions for an audited correction.", 409)
    source = inverse_source(row)
    expected_basis = cancellation.contract_snapshot["commission_basis"]
    if row.adjustment_of_id:
        adj_target = db.session.get(models.PolicyRewriteLifecycleTransaction, row.adjustment_of_id)
        if adj_target is not None:
            expected_basis = adj_target.agreement_snapshot
    if source is None and not financial_basis_matches(row, expected_basis):
        raise PolicyRewriteQuoteError("Financial basis does not match cancellation evidence.", 409)
    if source:
        if source.status != "confirmed":
            raise PolicyRewriteQuoteError("Confirm the original financial transaction before its inverse.", 409)
        if premium != -source.premium:
            raise PolicyRewriteQuoteError("The linked inverse must exactly negate its original premium.", 409)
        amounts = [-getattr(source, field) for field in changes.MONEY_FIELDS]
    else:
        if row.transaction_type == "XLC" and cancellation.restored_at and premium != row.premium:
            raise PolicyRewriteQuoteError("Restored cancellation amounts are locked; record a separate linked adjustment.", 409)
        if row.transaction_type == "ADJ" and premium != row.premium:
            raise PolicyRewriteQuoteError("The adjustment amount is fixed; confirm its recorded amount.", 409)
        row.premium = premium
        amounts = saved_financial_amounts(row, {
            "premium": str(premium), "start_date": row.effective_date.isoformat(),
            "commission_basis": row.agreement_snapshot,
        }, expected_type=row.transaction_type)
    row.premium = premium
    row.statement_month = month
    row.status = "confirmed"
    for field, amount in zip(changes.MONEY_FIELDS, amounts):
        setattr(row, field, amount)
    db.session.flush()
    propagate_inverse_premiums(row)


def propagate_inverse_premiums(source):
    if isinstance(source, models.PolicyRewriteTransaction):
        rows = db.session.execute(
            sa.select(models.PolicyRewriteLifecycleTransaction).where(
                (models.PolicyRewriteLifecycleTransaction.original_change_transaction_id == source.id)
                | (models.PolicyRewriteLifecycleTransaction.renewal_transaction_id == source.id)
            )
        ).scalars().all()
    else:
        rows = db.session.execute(
            sa.select(models.PolicyRewriteLifecycleTransaction).where(
                models.PolicyRewriteLifecycleTransaction.inverse_of_id == source.id
            )
        ).scalars().all()
    for row in rows:
        if row.status != "pending":
            raise PolicyRewriteQuoteError("The inverse is already confirmed; its original cannot change.", 409)
        row.premium = -source.premium if source.premium is not None else None
        db.session.flush()
        propagate_inverse_premiums(row)


def renewal_preview(quote, user):
    if opening_transaction_type(quote) != "RWL":
        raise PolicyRewriteQuoteError("Renewal Cancellation applies only to an issued renewal term.", 409)
    effective_at = datetime.combine(quote.start_date, time(0, 1))
    effective, affected, snapshot = preview(quote, {"effective_at": effective_at}, user)
    original = db.session.execute(
        sa.select(models.PolicyRewriteTransaction).where(
            models.PolicyRewriteTransaction.quote_id == quote.id,
            models.PolicyRewriteTransaction.transaction_type == "RWL",
        )
    ).scalar_one_or_none()
    opening = changes.issued_snapshot(quote)
    rewrite_lines.contract_for_snapshot(quote, opening)
    if original is None:
        raise PolicyRewriteQuoteError("The renewal opening transaction is missing.", 409)
    # Validate the immutable opening evidence even when finance is still pending.
    saved_financial_amounts(
        original, opening, expected_type="RWL", allow_corrections=has_financial_correction(original),
    )
    return effective, affected, snapshot, original


def cancel(quote, data, user, *, renewal=False):
    if renewal:
        effective, affected, snapshot, opening_transaction = renewal_preview(quote, user)
    else:
        opening_transaction = None
        effective, affected, snapshot = preview(quote, data, user)
    ids = [row.id for row in affected]
    if data["affected_change_ids"] != ids:
        raise PolicyRewriteQuoteError("Review the current cancellation impact and confirm its exact ordered change list.", 409)
    now = datetime.now(UTC)
    bound = changes.toronto_instant(data["bound_at"]) if data["bound_at"] else now
    if bound > now:
        raise PolicyRewriteQuoteError("Cancellation binding time cannot be in the future.")
    draft_change_ids = list(
        db.session.execute(
            sa.select(models.PolicyRewriteChange.id).where(
                models.PolicyRewriteChange.quote_id == quote.id,
                models.PolicyRewriteChange.status == "draft",
            )
        ).scalars().all()
    )
    cancellation = models.PolicyRewriteCancellation(
        quote_id=quote.id, effective_at=effective, bound_at=bound,
        cancellation_type="renewal" if renewal else "ordinary",
        contract_snapshot=snapshot, affected_change_ids=ids,
        invalidated_draft_ids=draft_change_ids,
        reason=data["reason"], created_by_user_id=user.id,
    )
    db.session.add(cancellation)
    db.session.flush()
    for change in affected:
        original = db.session.execute(
            sa.select(models.PolicyRewriteTransaction).where(
                models.PolicyRewriteTransaction.quote_id == quote.id,
                models.PolicyRewriteTransaction.change_id == change.id,
                models.PolicyRewriteTransaction.transaction_type == "PCH",
            )
        ).scalar_one_or_none()
        if original is None:
            raise PolicyRewriteQuoteError("A superseded change is missing its original financial transaction.", 409)
        change_snapshot = changes.issued_snapshot(quote, change)
        if (
            not financial_basis_matches(original, change_snapshot["commission_basis"])
            or original.effective_date != change.effective_at.astimezone(changes.TORONTO).date()
        ):
            raise PolicyRewriteQuoteError("The superseded change transaction does not match the saved contract.", 409)
        make_transaction(
            quote, cancellation, "PCH_VOID",
            -original.premium if original.premium is not None else None,
            original.effective_date, original_change_transaction_id=original.id,
        )
    row = make_transaction(
        quote, cancellation, "XLC",
        -opening_transaction.premium if renewal else data["premium"],
        effective.astimezone(changes.TORONTO).date(),
        **({"renewal_transaction_id": opening_transaction.id} if renewal else {}),
    )
    if data["financials"]:
        if row.premium is None:
            raise PolicyRewriteQuoteError("A known cancellation amount, including zero, is required for confirmation.")
        confirm(row, row.premium, data["financials"]["statement_month"])
    increment_version(quote)
    db.session.flush()
    return cancellation


def restore(quote, cancellation, data, user):
    if quote.is_historical_stub:
        raise PolicyRewriteQuoteError("Historical stub terms are read-only.", 409)
    if cancellation.restored_at:
        raise PolicyRewriteQuoteError("This cancellation is already restored.", 409)
    rewrite_lines.contract_for_snapshot(quote, cancellation.contract_snapshot)
    now = datetime.now(UTC)
    expected_action = "rescind" if now < cancellation.effective_at else "reinstate"
    if data["action"] != expected_action:
        raise PolicyRewriteQuoteError(f"Use {expected_action} for this cancellation's effective date.", 409)
    originals = db.session.execute(
        sa.select(models.PolicyRewriteLifecycleTransaction)
        .where(
            models.PolicyRewriteLifecycleTransaction.cancellation_id == cancellation.id,
            models.PolicyRewriteLifecycleTransaction.transaction_type.in_(["XLC", "PCH_VOID"]),
        )
        .order_by(models.PolicyRewriteLifecycleTransaction.id)
    ).scalars().all()
    if sum(row.transaction_type == "XLC" for row in originals) != 1:
        raise PolicyRewriteQuoteError("The original cancellation transaction is missing.", 409)
    for original in originals:
        if original.transaction_type == "XLC" and original.premium is None:
            original.premium = Decimal("0")
        inverse = make_transaction(
            quote, cancellation, "XLC_REV" if original.transaction_type == "XLC" else "PCH_RESTORE",
            -original.premium if original.premium is not None else None,
            original.effective_date, inverse_of_id=original.id,
        )
        if original.transaction_type == "XLC" and data["financials"]:
            confirm(inverse, inverse.premium, data["financials"]["statement_month"])
    cancellation.restored_at = now
    cancellation.restoration_type = data["action"]
    cancellation.restored_by_user_id = user.id
    increment_version(quote)
    db.session.flush()


def finalize(quote, row, data):
    if quote.is_historical_stub:
        raise PolicyRewriteQuoteError("Historical stub terms are read-only.", 409)
    confirm(row, data["premium"], data["statement_month"])
    increment_version(quote)


def adjust(quote, target, data):
    if quote.is_historical_stub:
        raise PolicyRewriteQuoteError("Historical stub terms are read-only.", 409)
    if target.status != "confirmed":
        raise PolicyRewriteQuoteError("Confirm the original transaction before recording a linked adjustment.", 409)
    if target.transaction_type not in ("XLC", "XLC_REV"):
        raise PolicyRewriteQuoteError("Adjustments are supported for cancellation and restoration transactions only.", 409)
    cancellation = db.session.get(models.PolicyRewriteCancellation, target.cancellation_id)
    row = make_transaction(quote, cancellation, "ADJ", data["premium"], target.effective_date,
                           adjustment_of_id=target.id, reason=data["reason"])
    if data["financials"]:
        confirm(row, row.premium, data["financials"]["statement_month"])
    increment_version(quote)
    db.session.flush()
    return row
