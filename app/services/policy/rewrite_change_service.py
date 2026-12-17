"""Sequential policy changes; the caller owns the aggregate lock and transaction."""

from copy import deepcopy
from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

import sqlalchemy as sa

import models
from app.extensions import db
from app.utils.core.optimistic_locking import increment_version

from . import rewrite_lines
from .rewrite_auto_quote_service import (
    PolicyRewriteQuoteError,
    financial_basis_matches,
    has_financial_correction,
    json_safe,
    saved_financial_amounts,
    snapshot_named_insureds,
)

TORONTO = ZoneInfo("America/Toronto")
MONEY_FIELDS = ("gross_commission", "brokerage_amount", "branch_amount", "agent_amount")
ADDRESS_FIELDS = ("address1", "address2", "city", "province", "postal_code")


def resolve_policy_addresses(account, information):
    mailing = {
        field: getattr(account, field)
        if information.get("mailing_same_as_account", True)
        else information.get(f"mailing_{field}")
        for field in ADDRESS_FIELDS
    }
    risk = (
        dict(mailing)
        if information.get("risk_same_as_mailing", True)
        else {field: information.get(f"risk_{field}") for field in ADDRESS_FIELDS}
    )
    return {"mailing": mailing, "risk": risk}


def local_time(value):
    return value.astimezone(TORONTO).strftime("%Y-%m-%dT%H:%M") if value else None


def toronto_instant(value):
    try:
        aware = value.replace(tzinfo=TORONTO)
        utc_value = aware.astimezone(UTC)
        round_trip = utc_value.astimezone(TORONTO).replace(tzinfo=None)
    except OverflowError as exc:
        raise PolicyRewriteQuoteError("This timestamp is out of the supported date range.") from exc
    if round_trip != value:
        raise PolicyRewriteQuoteError("This Toronto time does not exist due to daylight saving time.")
    if aware.utcoffset() != value.replace(tzinfo=TORONTO, fold=1).utcoffset():
        raise PolicyRewriteQuoteError("This Toronto time is ambiguous due to daylight saving time. Select an unambiguous time.")
    return utc_value


def active_tip(quote):
    return db.session.execute(active_changes(quote)).scalars().first()


def active_changes(quote):
    from .rewrite_cancellation_service import active_cancellation

    stmt = sa.select(models.PolicyRewriteChange).where(
        models.PolicyRewriteChange.quote_id == quote.id,
        models.PolicyRewriteChange.status == "issued",
    )
    cancellation = active_cancellation(quote)
    if cancellation and cancellation.affected_change_ids:
        stmt = stmt.where(
            models.PolicyRewriteChange.id.notin_(cancellation.affected_change_ids)
        )
    return stmt.order_by(
        models.PolicyRewriteChange.effective_at.desc(),
        models.PolicyRewriteChange.id.desc(),
    )


def issued_snapshot(quote, change=None):
    change_id = change.id if change else None
    revision = db.session.execute(
        sa.select(models.PolicyRewriteRevision).where(
            models.PolicyRewriteRevision.quote_id == quote.id,
            models.PolicyRewriteRevision.change_id == change_id,
            models.PolicyRewriteRevision.revision_type == ("change_issue" if change else "issue"),
        )
    ).scalar_one_or_none()
    if revision is None:
        raise PolicyRewriteQuoteError("The issued contract snapshot is missing.", 409)
    asset_revision = db.session.execute(
        sa.select(models.PolicyRewriteRevision)
        .where(
            models.PolicyRewriteRevision.quote_id == quote.id,
            models.PolicyRewriteRevision.change_id == change_id,
            models.PolicyRewriteRevision.revision_type.in_(("asset_baseline", "asset_edit")),
        )
        .order_by(
            models.PolicyRewriteRevision.quote_version.desc(),
            models.PolicyRewriteRevision.id.desc(),
        )
    ).scalars().first()
    if asset_revision is not None:
        revision = asset_revision
    snapshot = deepcopy(revision.contract_snapshot)
    snapshot.pop("_change", None)
    return snapshot


def validate_sequence(quote, change, user):
    from app.services.auth.rbac import user_is_admin

    from .rewrite_cancellation_service import require_change_allowed

    require_change_allowed(quote, change)

    if quote.status != "issued":
        raise PolicyRewriteQuoteError("Issue this policy before starting a policy change.", 409)
    start = datetime.combine(quote.start_date, time(0, 1), TORONTO)
    end = datetime.combine(quote.expiry_date, time(0, 1), TORONTO)
    if not start <= change.effective_at < end:
        raise PolicyRewriteQuoteError("The change must take effect within the policy term.")
    if change.effective_at.astimezone(TORONTO).date() < datetime.now(TORONTO).date() - timedelta(days=90):
        if not user_is_admin(user):
            raise PolicyRewriteQuoteError("An administrator is required for changes backdated more than 90 days.", 403)
    tip = active_tip(quote)
    if tip and change.effective_at < tip.effective_at:
        raise PolicyRewriteQuoteError(
            f"Reverse later change #{tip.id} explicitly before entering an earlier change. Later coverage is never overwritten automatically.", 409,
        )
    if change.source_change_id != (tip.id if tip else None):
        raise PolicyRewriteQuoteError(
            "This draft is based on superseded coverage. Keep it for reference and start a new draft from the current contract; no edits were overwritten.", 409,
        )
    return tip


def start_change(quote, effective_at, user):
    from .rewrite_cancellation_service import require_change_allowed

    require_change_allowed(quote)
    if quote.status != "issued":
        raise PolicyRewriteQuoteError("Issue this policy before starting a policy change.", 409)
    tip = active_tip(quote)
    snapshot = issued_snapshot(quote, tip)
    if isinstance(quote.commission_basis, dict) and quote.commission_basis:
        snapshot["commission_basis"] = deepcopy(quote.commission_basis)
    rewrite_lines.contract_for_snapshot(quote, snapshot)
    change = models.PolicyRewriteChange(
        quote_id=quote.id, source_change_id=tip.id if tip else None,
        status="draft", effective_at=toronto_instant(effective_at),
        contract_snapshot=snapshot, created_by_user_id=user.id,
    )
    validate_sequence(quote, change, user)
    db.session.add(change)
    increment_version(quote)
    db.session.flush()
    return change


def withdraw_change(quote, change):
    if quote.is_historical_stub:
        raise PolicyRewriteQuoteError("Historical stub terms are read-only.", 409)
    if change.status != "draft" or change.issued_at is not None:
        raise PolicyRewriteQuoteError("Only a draft policy change can be withdrawn.", 409)
    if db.session.execute(
        sa.select(models.PolicyRewriteTransaction.id).where(
            models.PolicyRewriteTransaction.quote_id == quote.id,
            models.PolicyRewriteTransaction.change_id == change.id,
        )
    ).first() is not None:
        raise PolicyRewriteQuoteError("A policy change with financial transactions cannot be withdrawn.", 409)
    change.status = "withdrawn"
    increment_version(quote)


def update_change(quote, change, data, account, user):
    if change.status != "draft":
        raise PolicyRewriteQuoteError("Only a draft policy change can be edited.", 409)
    change.effective_at = toronto_instant(data["effective_at"])
    tip = validate_sequence(quote, change, user)
    snapshot = deepcopy(change.contract_snapshot)
    source_insureds = {row["member_id"]: row for row in snapshot["named_insureds"]}
    new_insureds = snapshot_named_insureds(account, data["named_insured_ids"])
    snapshot["named_insureds"] = [deepcopy(source_insureds.get(row["member_id"], row)) for row in new_insureds]
    baseline_snapshot = issued_snapshot(quote, tip)
    _, baseline_contract = rewrite_lines.contract_for_snapshot(quote, baseline_snapshot)
    _, source_contract = rewrite_lines.contract_for_snapshot(quote, snapshot)
    contract = rewrite_lines.prepare_change_contract(
        account, db.session.get(models.LineOfBusiness, quote.line_of_business_id),
        snapshot["named_insureds"], baseline_contract, source_contract, data["contract_data"],
    )
    snapshot["contract_data"] = json_safe(contract)
    existing_information = {
        key: snapshot["policy_information"].get(key, True if key in ("mailing_same_as_account", "risk_same_as_mailing") else None)
        for key in data["policy_information"]
    }
    if data["policy_information"] != existing_information or data.get("refresh_account_address"):
        information = data["policy_information"]
        resolved = resolve_policy_addresses(account, information)
        snapshot["policy_information"] = information
        snapshot["resolved_addresses"] = resolved
        if isinstance(snapshot["contract_data"], dict) and isinstance(snapshot["contract_data"].get("postal_address"), dict):
            snapshot["contract_data"]["postal_address"] = deepcopy(resolved["mailing"])
    change.contract_snapshot = snapshot
    change.premium = data["premium"]
    change.notes = data["notes"]
    increment_version(quote)


def review_change(quote, change, account, user):
    if change.status != "draft":
        raise PolicyRewriteQuoteError("Only a draft policy change can be reviewed.", 409)
    tip = validate_sequence(quote, change, user)
    if not change.contract_snapshot.get("named_insureds"):
        raise PolicyRewriteQuoteError("At least one named insured is required to review a policy change.")
    snapshot_named_insureds(account, [row["member_id"] for row in change.contract_snapshot["named_insureds"]])
    line = db.session.get(models.LineOfBusiness, quote.line_of_business_id)
    source = issued_snapshot(quote, tip)
    rewrite_lines.validate_contract(
        account, line, change.contract_snapshot["named_insureds"],
        deepcopy(change.contract_snapshot["contract_data"]), for_review=False, validated=True,
        source_contract=source.get("contract_data"),
    )
    frozen_contract = rewrite_lines.freeze_locked_values(
        account, line, deepcopy(change.contract_snapshot["contract_data"])
    )
    has_contract_diff = not (
        rewrite_lines.contracts_equal(line, source["contract_data"], frozen_contract)
        and all(
            source.get(key) == change.contract_snapshot.get(key)
            for key in ("named_insureds", "policy_information", "resolved_addresses")
        )
    )
    has_financial_or_note = change.premium is not None or bool((change.notes or "").strip())
    if not has_contract_diff and not has_financial_or_note:
        raise PolicyRewriteQuoteError(
            "Enter a contract change, change premium, or notes before issuing a policy change."
        )
    revision = db.session.execute(
        sa.select(models.PolicyRewriteRevision).where(
            models.PolicyRewriteRevision.quote_id == quote.id,
            models.PolicyRewriteRevision.change_id == change.id,
            models.PolicyRewriteRevision.quote_version == quote.version,
            models.PolicyRewriteRevision.revision_type == "change_review",
        )
    ).scalar_one_or_none()
    if revision is None:
        snapshot = deepcopy(change.contract_snapshot)
        snapshot["contract_data"] = json_safe(frozen_contract)
        change.contract_snapshot = deepcopy(snapshot)
        snapshot["_change"] = {
            "id": change.id, "effective_at": local_time(change.effective_at),
            "premium": str(change.premium) if change.premium is not None else None,
            "notes": change.notes, "source_change_id": change.source_change_id,
        }
        revision = models.PolicyRewriteRevision(
            quote_id=quote.id, change_id=change.id, quote_version=quote.version,
            revision_type="change_review", contract_snapshot=snapshot,
            created_by_user_id=user.id,
        )
        db.session.add(revision)
    return revision


def change_amounts(transaction, snapshot):
    basis_snapshot = {
        "premium": str(transaction.premium),
        "start_date": transaction.effective_date.isoformat(),
        "commission_basis": snapshot["commission_basis"],
    }
    return saved_financial_amounts(
        transaction, basis_snapshot, expected_type="PCH",
        allow_corrections=has_financial_correction(transaction, basis_only=True),
    )


def issue_change(quote, change, data, user):
    if change.status != "draft":
        raise PolicyRewriteQuoteError("This policy change is no longer a draft.", 409)
    tip = validate_sequence(quote, change, user)
    if not change.contract_snapshot.get("named_insureds"):
        raise PolicyRewriteQuoteError("At least one named insured is required to issue a policy change.")
    snapshot_named_insureds(quote.account, [row["member_id"] for row in change.contract_snapshot["named_insureds"]])
    line = db.session.get(models.LineOfBusiness, quote.line_of_business_id)
    source = issued_snapshot(quote, tip)
    rewrite_lines.validate_contract(
        quote.account, line, change.contract_snapshot["named_insureds"],
        deepcopy(change.contract_snapshot["contract_data"]), for_review=False, validated=True,
        source_contract=source.get("contract_data"),
    )
    review = db.session.execute(
        sa.select(models.PolicyRewriteRevision).where(
            models.PolicyRewriteRevision.quote_id == quote.id,
            models.PolicyRewriteRevision.change_id == change.id,
            models.PolicyRewriteRevision.quote_version == quote.version,
            models.PolicyRewriteRevision.revision_type == "change_review",
        )
    ).scalar_one_or_none()
    if review is None:
        raise PolicyRewriteQuoteError("Review this draft against the current policy version before issue.", 409)
    now = datetime.now(UTC)
    bound_at = toronto_instant(data["bound_at"]) if data["bound_at"] else now
    if bound_at > now:
        raise PolicyRewriteQuoteError("The actual binding time cannot be in the future.")
    transaction = models.PolicyRewriteTransaction(
        quote_id=quote.id, change_id=change.id, transaction_type="PCH",
        effective_date=change.effective_at.astimezone(TORONTO).date(),
        premium=change.premium, status="pending",
        agreement_snapshot=deepcopy(review.contract_snapshot["commission_basis"]),
    )
    if data["financials"] is not None:
        if transaction.premium is None:
            raise PolicyRewriteQuoteError("Enter the insurer's signed change premium, including $0, before finalizing.")
        amounts = change_amounts(transaction, review.contract_snapshot)
        transaction.statement_month = data["financials"]["statement_month"]
        transaction.status = "confirmed"
        for field, amount in zip(MONEY_FIELDS, amounts):
            setattr(transaction, field, amount)
    change.status = "issued"
    change.issued_at = now
    change.bound_at = bound_at
    db.session.add(transaction)
    db.session.add(models.PolicyRewriteRevision(
        quote_id=quote.id, change_id=change.id, quote_version=quote.version,
        revision_type="change_issue", contract_snapshot=deepcopy(review.contract_snapshot),
        created_by_user_id=user.id,
    ))
    increment_version(quote)
    db.session.flush()
    return transaction


def reverse_change(quote, change, data, user=None):
    from app.services.auth.rbac import user_is_admin

    from .rewrite_cancellation_service import require_change_allowed

    require_change_allowed(quote, change)
    if (
        user is not None
        and change.effective_at.astimezone(TORONTO).date() < datetime.now(TORONTO).date() - timedelta(days=90)
        and not user_is_admin(user)
    ):
        raise PolicyRewriteQuoteError(
            "An administrator is required to reverse changes backdated more than 90 days.", 403
        )
    tip = active_tip(quote)
    if change.status != "issued" or tip is None or tip.id != change.id:
        raise PolicyRewriteQuoteError("Reverse issued changes in reverse sequence, latest first.", 409)
    original = db.session.execute(
        sa.select(models.PolicyRewriteTransaction).where(
            models.PolicyRewriteTransaction.quote_id == quote.id,
            models.PolicyRewriteTransaction.change_id == change.id,
            models.PolicyRewriteTransaction.transaction_type == "PCH",
        )
    ).scalar_one_or_none()
    if original is None:
        raise PolicyRewriteQuoteError("The original change transaction is missing.", 409)
    snapshot = issued_snapshot(quote, change)
    if (
        not financial_basis_matches(original, snapshot["commission_basis"])
        or original.effective_date != change.effective_at.astimezone(TORONTO).date()
    ):
        raise PolicyRewriteQuoteError("The original transaction does not match the saved change.", 409)
    reversal = models.PolicyRewriteTransaction(
        quote_id=quote.id, change_id=change.id, reversal_of_id=original.id,
        transaction_type="PCH_REV", effective_date=original.effective_date,
        premium=-original.premium if original.premium is not None else None,
        status="pending", agreement_snapshot=deepcopy(original.agreement_snapshot),
    )
    if data["financials"] is not None:
        if original.status != "confirmed":
            raise PolicyRewriteQuoteError("Finalize the original transaction first, or leave this reversal's financials pending.", 409)
        for field in MONEY_FIELDS:
            setattr(reversal, field, -getattr(original, field))
        reversal.statement_month = data["financials"]["statement_month"]
        reversal.status = "confirmed"
    change.status = "reversed"
    change.reversed_at = datetime.now(UTC)
    db.session.add(reversal)
    increment_version(quote)
    db.session.flush()
    return reversal


def finalize_change_transaction(quote, transaction, data):
    if quote.status != "issued":
        raise PolicyRewriteQuoteError("Issue this policy before finalizing change financials.", 409)
    if quote.is_historical_stub:
        raise PolicyRewriteQuoteError("Historical stub terms are read-only.", 409)
    if transaction.status != "pending":
        raise PolicyRewriteQuoteError("Financials are already confirmed. Use Edit transactions for an audited correction.", 409)
    issue = db.session.execute(
        sa.select(models.PolicyRewriteRevision).where(
            models.PolicyRewriteRevision.quote_id == quote.id,
            models.PolicyRewriteRevision.change_id == transaction.change_id,
            models.PolicyRewriteRevision.revision_type == "change_issue",
        )
    ).scalar_one_or_none()
    if issue is None or not financial_basis_matches(transaction, issue.contract_snapshot["commission_basis"]):
        raise PolicyRewriteQuoteError("The financial record does not match the saved change.", 409)
    if transaction.transaction_type == "PCH_REV":
        original = db.session.get(models.PolicyRewriteTransaction, transaction.reversal_of_id)
        if (
            original is None or original.quote_id != quote.id or original.change_id != transaction.change_id
            or original.transaction_type != "PCH" or original.status != "confirmed"
        ):
            raise PolicyRewriteQuoteError("Finalize the original change before its financial reversal.", 409)
        if original.agreement_snapshot != transaction.agreement_snapshot or original.effective_date != transaction.effective_date:
            raise PolicyRewriteQuoteError("The reversal does not match its original financial transaction.", 409)
        if data["premium"] != -original.premium:
            raise PolicyRewriteQuoteError("A reversal must exactly negate the original premium.", 409)
        amounts = [-getattr(original, field) for field in MONEY_FIELDS]
    else:
        if transaction.effective_date.isoformat() != issue.contract_snapshot["_change"]["effective_at"][:10]:
            raise PolicyRewriteQuoteError("The transaction effective date does not match the saved change.", 409)
        transaction.premium = data["premium"]
        amounts = change_amounts(transaction, issue.contract_snapshot)
        reversal = db.session.execute(
            sa.select(models.PolicyRewriteTransaction).where(
                models.PolicyRewriteTransaction.reversal_of_id == transaction.id
            )
        ).scalar_one_or_none()
        if reversal is not None:
            if reversal.status != "pending":
                raise PolicyRewriteQuoteError("The linked financial reversal is already finalized.", 409)
            reversal.premium = -data["premium"]
    transaction.premium = data["premium"]
    transaction.statement_month = data["statement_month"]
    transaction.status = "confirmed"
    for field, amount in zip(MONEY_FIELDS, amounts):
        setattr(transaction, field, amount)
    from .rewrite_cancellation_service import propagate_inverse_premiums

    db.session.flush()
    propagate_inverse_premiums(transaction)
    increment_version(quote)
