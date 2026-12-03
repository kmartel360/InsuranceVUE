"""Independent insurer-issued renewal terms; no mutation of expiring coverage."""

from copy import deepcopy
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import sqlalchemy as sa

import models
from app.extensions import db
from app.utils.core.optimistic_locking import increment_version

from . import rewrite_change_service as changes
from . import rewrite_lines
from .rewrite_auto_quote_service import (
    PolicyRewriteQuoteError,
    contract_snapshot,
    issue_reviewed_quote,
    json_safe,
    resolve_commission_basis,
)
from .rewrite_cancellation_service import active_cancellation


def source_contract(predecessor):
    return changes.issued_snapshot(predecessor, changes.active_tip(predecessor))


def require_predecessor(predecessor):
    if predecessor.status != "issued":
        raise PolicyRewriteQuoteError("Only an issued term can be renewed.", 409)
    if predecessor.is_historical_stub:
        raise PolicyRewriteQuoteError("Historical stub terms cannot be renewed.", 409)
    if active_cancellation(predecessor):
        raise PolicyRewriteQuoteError("Restore the predecessor's cancellation before preparing or issuing a renewal.", 409)
    if db.session.execute(
        sa.select(models.PolicyRewriteQuote.id).where(
            models.PolicyRewriteQuote.renewal_of_id == predecessor.id,
            models.PolicyRewriteQuote.status == "issued",
        )
    ).first():
        raise PolicyRewriteQuoteError("This term already has an issued renewal.", 409)


def issuance_available_from(start_date):
    return start_date - timedelta(days=45)


def require_issue_window(start_date):
    if datetime.now(changes.TORONTO).date() < issuance_available_from(start_date):
        raise PolicyRewriteQuoteError(f"Renewal can be issued from {issuance_available_from(start_date).isoformat()} (45 days before renewal).", 409)


def agreement_options(predecessor, account):
    options = []
    agreements = db.session.execute(
        sa.select(models.CommissionCompanyAgreement)
        .where(
            models.CommissionCompanyAgreement.insurance_company_id == predecessor.insurance_company_id,
            models.CommissionCompanyAgreement.line_of_business_id == predecessor.line_of_business_id,
        )
        .order_by(models.CommissionCompanyAgreement.id)
    ).scalars().all()
    for agreement in agreements:
        try:
            basis, _, _, _ = resolve_commission_basis(account, predecessor.insurance_company_id, predecessor.line_of_business_id, agreement.id, predecessor.expiry_date, transaction_type="RWL")
        except PolicyRewriteQuoteError as error:
            options.append({"id": agreement.id, "eligible": False, "eligibility_error": str(error)})
        else:
            options.append({"id": agreement.id, "eligible": True, "commission_basis": basis})
    eligible = [row for row in options if row["eligible"]]
    current = next((row for row in eligible if row["id"] == predecessor.commission_agreement_id), None)
    if current is None:
        company = predecessor.commission_basis["company"]
        equivalent = [row for row in eligible if row["commission_basis"]["company"]["label"] == company["label"] and Decimal(row["commission_basis"]["company"]["rate"]) == Decimal(company["rate"])]
        same_series = [row for row in eligible if company["label"] and row["commission_basis"]["company"]["label"] == company["label"]]
        current = equivalent[0] if len(equivalent) == 1 else same_series[0] if len(same_series) == 1 else eligible[0] if len(eligible) == 1 else None
    return options, current["id"] if current else None


def validate_draft(quote, account, data=None, *, for_issue=False):
    predecessor = db.session.execute(
        sa.select(models.PolicyRewriteQuote)
        .where(
            models.PolicyRewriteQuote.id == quote.renewal_of_id,
            models.PolicyRewriteQuote.client_customer_code == quote.client_customer_code,
        )
        .with_for_update()
    ).scalar_one_or_none()
    if predecessor is None:
        raise PolicyRewriteQuoteError("The renewal predecessor is missing.", 409)
    require_predecessor(predecessor)
    if source_contract(predecessor) != quote.renewal_source_snapshot:
        raise PolicyRewriteQuoteError("Expiring coverage changed. Retain this stale draft and start a fresh renewal; reapply edits explicitly.", 409)
    candidate = data if data is not None else {
        key: getattr(quote, key) for key in (
            "start_date", "expiry_date", "policy_number", "insurance_company_id", "line_of_business_id",
        )
    }
    if (
        candidate["start_date"] != predecessor.expiry_date
        or candidate["policy_number"] != predecessor.policy_number
        or candidate["insurance_company_id"] != predecessor.insurance_company_id
        or candidate["line_of_business_id"] != predecessor.line_of_business_id
    ):
        raise PolicyRewriteQuoteError("Renewal must retain insurer, policy number and line of business and start at predecessor expiry.")
    if data is not None and data["premium"] is None:
        raise PolicyRewriteQuoteError("Renewal premium cannot be cleared; the insurer-issued amount must be known.")
    if quote.premium is None and data is None:
        raise PolicyRewriteQuoteError("An insurer-issued renewal must have a known premium, including zero.")
    if quote.insurer_issued_at and quote.insurer_issued_at > datetime.now(UTC):
        raise PolicyRewriteQuoteError("Actual insurer issuance cannot be in the future.")
    line = db.session.get(models.LineOfBusiness, quote.line_of_business_id)
    rewrite_lines.validate_term(line, quote.contract_data, quote.start_date, quote.expiry_date)
    if for_issue:
        rewrite_lines.validate_contract(
            account, line, quote.named_insureds, quote.contract_data,
            for_review=True, validated=True,
        )
    if for_issue:
        require_issue_window(quote.start_date)
    return predecessor


def create(predecessor, account, data, user):
    require_predecessor(predecessor)
    issuance = changes.toronto_instant(data["insurer_issued_at"]) if data.get("insurer_issued_at") else None
    if issuance and issuance > datetime.now(UTC):
        raise PolicyRewriteQuoteError("Actual insurer issuance cannot be in the future.")
    if data["expiry_date"] <= predecessor.expiry_date:
        raise PolicyRewriteQuoteError("Renewal expiry must be after its contiguous start.")
    line = db.session.get(models.LineOfBusiness, predecessor.line_of_business_id)
    snapshot = source_contract(predecessor)
    _, source_data = rewrite_lines.contract_for_snapshot(predecessor, snapshot)
    contract_data = rewrite_lines.copy_contract_for_renewal(line, source_data)
    rewrite_lines.validate_term(line, contract_data, predecessor.expiry_date, data["expiry_date"])
    agreement_id = data.get("commission_agreement_id")
    if agreement_id is None:
        _, agreement_id = agreement_options(predecessor, account)
    if agreement_id is None:
        raise PolicyRewriteQuoteError("Select an eligible renewal agreement in advanced renewal options.")
    basis, company, brokerage, agent = resolve_commission_basis(
        account, predecessor.insurance_company_id, predecessor.line_of_business_id,
        agreement_id, predecessor.expiry_date, transaction_type="RWL",
    )
    quote = models.PolicyRewriteQuote(
        client_customer_code=account.customer_code, status="quote",
        renewal_of_id=predecessor.id, insurer_issued_at=issuance,
        renewal_source_snapshot=deepcopy(snapshot), policy_number=predecessor.policy_number,
        insurance_company_id=predecessor.insurance_company_id,
        line_of_business_id=predecessor.line_of_business_id,
        commission_agreement_id=company.id, brokerage_branch_agreement_id=brokerage.id,
        user_commission_agreement_id=agent.id, brokerage_id=account.brokerage_id,
        branch_id=account.branch_id, writing_user_id=account.writing_user_id,
        start_date=predecessor.expiry_date, expiry_date=data["expiry_date"],
        premium=data["premium"], commission_basis=basis,
        named_insureds=deepcopy(snapshot["named_insureds"]),
        contract_data=contract_data,
        policy_information=deepcopy(snapshot["policy_information"]),
        assets_unrecorded=predecessor.assets_unrecorded,
        created_by_user_id=user.id,
    )
    db.session.add(quote)
    increment_version(predecessor)
    db.session.flush()
    return quote


def renew_and_issue(predecessor, account, data, user):
    if predecessor.assets_unrecorded:
        raise PolicyRewriteQuoteError(
            "Record the policy assets before issuing this renewal.", 422
        )
    require_issue_window(predecessor.expiry_date)
    renewal = create(predecessor, account, data, user)
    validate_draft(renewal, account, for_issue=True)
    if not renewal.policy_number or not renewal.policy_number.strip():
        raise PolicyRewriteQuoteError("A policy number is required before renewal.")
    line = db.session.get(models.LineOfBusiness, renewal.line_of_business_id)
    frozen_contract = json_safe(
        rewrite_lines.freeze_locked_values(account, line, renewal.contract_data)
    )
    renewal.contract_data = frozen_contract
    snapshot = contract_snapshot(renewal)
    snapshot["contract_data"] = deepcopy(frozen_contract)
    review = models.PolicyRewriteRevision(
        quote_id=renewal.id, quote_version=renewal.version, revision_type="review",
        contract_snapshot=deepcopy(snapshot), created_by_user_id=user.id,
    )
    db.session.add(review)
    statement_month = data["financials"]["statement_month"] if data["financials"] else None
    transaction = issue_reviewed_quote(renewal, snapshot, user, statement_month, datetime.now(UTC).replace(tzinfo=None))
    return renewal, transaction
