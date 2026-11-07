"""Sequential Auto changes; the caller owns the aggregate lock and transaction."""

from copy import deepcopy
from datetime import datetime, time, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

import models
from app.extensions import db
from app.utils.optimistic_locking import increment_version
from .rewrite_auto_quote_service import (
    PolicyRewriteQuoteError, saved_financial_amounts, snapshot_named_insureds,
    snapshot_auto_drivers, validate_auto_contract,
)

TORONTO = ZoneInfo("America/Toronto")
MONEY_FIELDS = ("gross_commission", "brokerage_amount", "branch_amount", "agent_amount")


def local_time(value):
    return value.astimezone(TORONTO).strftime("%Y-%m-%dT%H:%M") if value else None


def toronto_instant(value):
    aware = value.replace(tzinfo=TORONTO)
    if aware.astimezone(timezone.utc).astimezone(TORONTO).replace(tzinfo=None) != value:
        raise PolicyRewriteQuoteError("This Toronto time does not exist due to daylight saving time.")
    if aware.utcoffset() != value.replace(tzinfo=TORONTO, fold=1).utcoffset():
        raise PolicyRewriteQuoteError("This Toronto time is ambiguous due to daylight saving time. Select an unambiguous time.")
    return aware.astimezone(timezone.utc)


def active_tip(quote):
    return active_changes(quote).first()


def active_changes(quote):
    from .rewrite_cancellation_service import active_cancellation

    query = models.PolicyRewriteChange.query.filter_by(
        quote_id=quote.id, status="issued",
    )
    cancellation = active_cancellation(quote)
    if cancellation and cancellation.affected_change_ids:
        query = query.filter(models.PolicyRewriteChange.id.notin_(cancellation.affected_change_ids))
    return query.order_by(models.PolicyRewriteChange.effective_at.desc(), models.PolicyRewriteChange.id.desc())


def issued_snapshot(quote, change=None):
    revision = models.PolicyRewriteRevision.query.filter_by(
        quote_id=quote.id,
        change_id=change.id if change else None,
        revision_type="change_issue" if change else "issue",
    ).one_or_none()
    if revision is None:
        raise PolicyRewriteQuoteError("The issued contract snapshot is missing.", 409)
    snapshot = deepcopy(revision.contract_snapshot)
    snapshot.pop("_change", None)
    return snapshot


def validate_sequence(quote, change, user):
    from app.api.utils import user_is_admin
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
    tip = active_tip(quote)
    change = models.PolicyRewriteChange(
        quote_id=quote.id, source_change_id=tip.id if tip else None,
        status="draft", effective_at=toronto_instant(effective_at),
        contract_snapshot=issued_snapshot(quote, tip), created_by_user_id=user.id,
    )
    validate_sequence(quote, change, user)
    db.session.add(change)
    increment_version(quote)
    db.session.flush()
    return change


def withdraw_change(quote, change):
    if change.status != "draft" or change.issued_at is not None:
        raise PolicyRewriteQuoteError("Only a draft policy change can be withdrawn.", 409)
    if models.PolicyRewriteTransaction.query.filter_by(quote_id=quote.id, change_id=change.id).first() is not None:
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
    contract = data["auto_contract"]
    baseline_drivers = {row["member_id"]: row for row in issued_snapshot(quote, tip)["auto_contract"]["drivers"]}
    for driver in contract["drivers"]:
        baseline = baseline_drivers.get(driver["member_id"])
        if baseline:
            if "suspensions" not in baseline and driver.get("suspensions") in (None, []):
                driver.pop("suspensions", None)
            if "vehicle_assignments" not in baseline and driver.get("vehicle_assignments") is None:
                driver.pop("vehicle_assignments", None)
        if baseline and baseline.get("vehicle_assignments") is None:
            assignments = [{
                "vehicle_key": baseline["principal_vehicle_key"], "role": baseline["role"],
            }] if baseline.get("principal_vehicle_key") and baseline.get("role") else []
            if driver.get("vehicle_assignments") == assignments:
                # Preserve equivalent recorded roles; editor formatting is not new coverage.
                if "vehicle_assignments" in baseline:
                    driver["vehicle_assignments"] = None
                else:
                    driver.pop("vehicle_assignments", None)
                driver["role"] = baseline.get("role")
                driver["principal_vehicle_key"] = baseline.get("principal_vehicle_key")
    validate_auto_contract(account, snapshot["named_insureds"], contract)
    source_drivers = {row["member_id"]: row for row in snapshot["auto_contract"]["drivers"]}
    snapshot_auto_drivers(account, contract)
    for driver in contract["drivers"]:
        old = source_drivers.get(driver["member_id"])
        if old and "member_snapshot" in old:
            driver["member_snapshot"] = deepcopy(old["member_snapshot"])
    snapshot["auto_contract"] = json_safe(contract)
    existing_information = {
        key: snapshot["policy_information"].get(key, True if key in ("mailing_same_as_account", "risk_same_as_mailing") else None)
        for key in data["policy_information"]
    }
    if data["policy_information"] != existing_information:
        information = data["policy_information"]
        fields = ("address1", "address2", "city", "province", "postal_code")
        mailing = {
            field: getattr(account, field) if information["mailing_same_as_account"] else information[f"mailing_{field}"]
            for field in fields
        }
        risk = dict(mailing) if information["risk_same_as_mailing"] else {
            field: information[f"risk_{field}"] for field in fields
        }
        snapshot["policy_information"] = information
        snapshot["resolved_addresses"] = {"mailing": mailing, "risk": risk}
    change.contract_snapshot = snapshot
    change.premium = data["premium"]
    change.notes = data["notes"]
    increment_version(quote)


def json_safe(value):
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if hasattr(value, "isoformat"):
        return value.isoformat()
    if isinstance(value, dict):
        return {key: json_safe(item) for key, item in value.items()}
    if isinstance(value, list):
        return [json_safe(item) for item in value]
    return value


def review_change(quote, change, account, user):
    if change.status != "draft":
        raise PolicyRewriteQuoteError("Only a draft policy change can be reviewed.", 409)
    tip = validate_sequence(quote, change, user)
    snapshot_named_insureds(account, [row["member_id"] for row in change.contract_snapshot["named_insureds"]])
    validate_auto_contract(account, change.contract_snapshot["named_insureds"], deepcopy(change.contract_snapshot["auto_contract"]), for_review=True)
    source = issued_snapshot(quote, tip)
    if all(source.get(key) == change.contract_snapshot.get(key) for key in ("auto_contract", "named_insureds", "policy_information", "resolved_addresses")):
        raise PolicyRewriteQuoteError("There are no contract changes to issue. Typo corrections and financial-only adjustments are not policy changes.")
    revision = models.PolicyRewriteRevision.query.filter_by(
        quote_id=quote.id, change_id=change.id, quote_version=quote.version, revision_type="change_review",
    ).one_or_none()
    if revision is None:
        snapshot = deepcopy(change.contract_snapshot)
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
    return saved_financial_amounts(transaction, basis_snapshot, expected_type="PCH")


def issue_change(quote, change, data, user):
    if change.status != "draft":
        raise PolicyRewriteQuoteError("This policy change is no longer a draft.", 409)
    validate_sequence(quote, change, user)
    snapshot_named_insureds(quote.account, [row["member_id"] for row in change.contract_snapshot["named_insureds"]])
    validate_auto_contract(quote.account, change.contract_snapshot["named_insureds"], deepcopy(change.contract_snapshot["auto_contract"]), for_review=True)
    review = models.PolicyRewriteRevision.query.filter_by(
        quote_id=quote.id, change_id=change.id, quote_version=quote.version, revision_type="change_review",
    ).one_or_none()
    if review is None:
        raise PolicyRewriteQuoteError("Review this draft against the current policy version before issue.", 409)
    now = datetime.now(timezone.utc)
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


def reverse_change(quote, change, data):
    from .rewrite_cancellation_service import require_change_allowed

    require_change_allowed(quote, change)
    tip = active_tip(quote)
    if change.status != "issued" or tip is None or tip.id != change.id:
        raise PolicyRewriteQuoteError("Reverse issued changes in reverse sequence, latest first.", 409)
    original = models.PolicyRewriteTransaction.query.filter_by(
        quote_id=quote.id, change_id=change.id, transaction_type="PCH",
    ).one_or_none()
    if original is None:
        raise PolicyRewriteQuoteError("The original change transaction is missing.", 409)
    snapshot = issued_snapshot(quote, change)
    if (
        original.agreement_snapshot != snapshot["commission_basis"]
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
    change.reversed_at = datetime.now(timezone.utc)
    db.session.add(reversal)
    increment_version(quote)
    db.session.flush()
    return reversal


def finalize_change_transaction(quote, transaction, data):
    if quote.status != "issued":
        raise PolicyRewriteQuoteError("Issue this policy before finalizing change financials.", 409)
    if transaction.status != "pending":
        raise PolicyRewriteQuoteError("Finalized financials are read-only.", 409)
    issue = models.PolicyRewriteRevision.query.filter_by(
        quote_id=quote.id, change_id=transaction.change_id, revision_type="change_issue",
    ).one_or_none()
    if issue is None or issue.contract_snapshot["commission_basis"] != transaction.agreement_snapshot:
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
        reversal = models.PolicyRewriteTransaction.query.filter_by(reversal_of_id=transaction.id).one_or_none()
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
