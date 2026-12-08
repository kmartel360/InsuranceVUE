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
    _active_on,
    _transaction_type_matches,
    contract_snapshot,
    issue_reviewed_quote,
    json_safe,
    resolve_commission_basis,
    snapshot_named_insureds,
)
from .rewrite_cancellation_service import active_cancellation

MAX_OPEN_RENEWAL_DRAFTS_PER_PREDECESSOR = 5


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
        .order_by(
            models.CommissionCompanyAgreement.priority.desc(),
            models.CommissionCompanyAgreement.id.asc(),
        )
    ).scalars().all()
    if not agreements:
        return options, None

    # Hoist shared account/org/LOB/BBA/UCA prerequisite lookups out of the agreement loop.
    start_date = predecessor.expiry_date
    shared_error = None
    brokerage_agreement = None
    user_agreement = None
    line_of_business = None
    company_name = None
    brokerage_pct = Decimal("0")
    agent_pct = Decimal("0")
    branch_pct = Decimal("0")

    if not account.brokerage_id or not account.branch_id or not account.writing_user_id:
        shared_error = "The account must have a brokerage, branch, and writing agent before a policy-rewrite quote can be created."
    else:
        brokerage = db.session.get(models.Brokerage, account.brokerage_id)
        branch = db.session.get(models.Branch, account.branch_id)
        writing_user = db.session.get(models.User, account.writing_user_id)
        if not brokerage or not brokerage.is_active:
            shared_error = "The account brokerage must be active before a policy-rewrite quote or renewal can be created."
        elif not branch or branch.brokerage_id != account.brokerage_id or not branch.is_active:
            shared_error = "The account branch must be active and belong to its assigned brokerage before a policy-rewrite quote can be created."
        elif not writing_user or not writing_user.active:
            shared_error = "The account writing agent must be active before a policy-rewrite quote or renewal can be created."
        else:
            line_of_business = db.session.execute(
                sa.select(models.LineOfBusiness).where(
                    models.LineOfBusiness.id == predecessor.line_of_business_id,
                    models.LineOfBusiness.is_active.is_(True),
                )
            ).scalar_one_or_none()
            if not line_of_business or not rewrite_lines.is_supported(line_of_business):
                shared_error = "Select an active supported rewrite line of business."
            else:
                bba_matches = [
                    row
                    for row in db.session.execute(
                        sa.select(models.BrokerageBranchAgreement).where(
                            models.BrokerageBranchAgreement.brokerage_id == account.brokerage_id,
                            models.BrokerageBranchAgreement.branch_id == account.branch_id,
                            models.BrokerageBranchAgreement.transaction_type == "RWL",
                            models.BrokerageBranchAgreement.is_active.is_(True),
                        )
                    ).scalars().all()
                    if _active_on(row, start_date)
                ]
                uca_matches = [
                    row
                    for row in db.session.execute(
                        sa.select(models.UserCommissionAgreement).where(
                            models.UserCommissionAgreement.branch_id == account.branch_id,
                            models.UserCommissionAgreement.user_id == account.writing_user_id,
                            models.UserCommissionAgreement.transaction_type == "RWL",
                            models.UserCommissionAgreement.is_active.is_(True),
                        )
                    ).scalars().all()
                    if _active_on(row, start_date)
                ]
                if len(bba_matches) != 1:
                    shared_error = "Exactly one active RWL brokerage/branch agreement must apply on the term start date."
                elif len(uca_matches) != 1:
                    shared_error = "Exactly one active RWL writing-agent agreement must apply on the term start date."
                else:
                    brokerage_agreement = bba_matches[0]
                    user_agreement = uca_matches[0]
                    brokerage_pct = Decimal(brokerage_agreement.brokerage_percentage)
                    agent_pct = Decimal(user_agreement.user_percentage)
                    branch_pct = Decimal("100") - brokerage_pct - agent_pct
                    if branch_pct < 0:
                        shared_error = "The RWL brokerage and writing-agent percentages exceed 100%."
                    else:
                        insurer = db.session.get(models.InsuranceCompany, predecessor.insurance_company_id)
                        company_name = insurer.name if insurer else None

    for agreement in agreements:
        if shared_error is not None:
            options.append({"id": agreement.id, "eligible": False, "eligibility_error": shared_error})
            continue
        if (
            not _transaction_type_matches(agreement.transaction_types, "RWL")
            or agreement.effective_date > start_date
            or (agreement.end_date and agreement.end_date < start_date)
        ):
            options.append({
                "id": agreement.id,
                "eligible": False,
                "eligibility_error": f"The selected insurer agreement is not eligible for this {line_of_business.name} RWL agreement date.",
            })
            continue
        if agreement.criteria:
            options.append({
                "id": agreement.id,
                "eligible": False,
                "eligibility_error": "The selected insurer agreement has underwriting criteria that this rewrite quote flow cannot yet evaluate.",
            })
            continue
        basis = {
            "company": {
                "id": agreement.id,
                "name": company_name,
                "rate": str(Decimal(agreement.commission_rate)),
                "effective_date": agreement.effective_date.isoformat(),
                "label": agreement.label,
            },
            "line_of_business": {
                "id": line_of_business.id,
                "name": line_of_business.name,
                "coverage_type": line_of_business.coverage_type,
            },
            "brokerage": {
                "agreement_id": brokerage_agreement.id,
                "id": account.brokerage_id,
                "percentage": str(brokerage_pct),
            },
            "branch": {
                "id": account.branch_id,
                "percentage": str(branch_pct),
            },
            "agent": {
                "agreement_id": user_agreement.id,
                "id": account.writing_user_id,
                "percentage": str(agent_pct),
                "allow_chargeback": user_agreement.allow_chargeback,
            },
            "insurer_agreement_date": start_date.isoformat(),
            "transaction_type": "RWL",
            "effective_date": start_date.isoformat(),
        }
        options.append({"id": agreement.id, "eligible": True, "commission_basis": basis})

    eligible = [row for row in options if row["eligible"]]
    current = next((row for row in eligible if row["id"] == predecessor.commission_agreement_id), None)
    if current is None:
        company = (predecessor.commission_basis or {}).get("company") or {}
        prev_label = company.get("label")
        prev_rate = company.get("rate")
        equivalent = [
            row
            for row in eligible
            if prev_rate is not None
            and row["commission_basis"]["company"].get("label") == prev_label
            and Decimal(row["commission_basis"]["company"]["rate"]) == Decimal(str(prev_rate))
        ]
        same_series = [
            row
            for row in eligible
            if prev_label and row["commission_basis"]["company"].get("label") == prev_label
        ]
        current = equivalent[0] if len(equivalent) == 1 else same_series[0] if len(same_series) == 1 else eligible[0] if len(eligible) == 1 else None
    return options, current["id"] if current else None


def validate_draft(quote, account, data=None, *, for_issue=False):
    if not account.active:
        raise PolicyRewriteQuoteError("Cannot update or issue a renewal on a deactivated account.", 409)
    predecessor = db.session.execute(
        sa.select(models.PolicyRewriteQuote)
        .where(
            models.PolicyRewriteQuote.id == quote.renewal_of_id,
            models.PolicyRewriteQuote.client_customer_code == quote.client_customer_code,
        )
        .with_for_update()
        .execution_options(populate_existing=True)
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
        or (candidate["policy_number"] or "").strip() != (predecessor.policy_number or "").strip()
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
    rewrite_lines.validate_term(
        line, quote.contract_data, candidate["start_date"], candidate["expiry_date"], is_renewal=True
    )
    if for_issue:
        snapshot_named_insureds(account, [row["member_id"] for row in (quote.named_insureds or [])])
        source_data = (
            quote.renewal_source_snapshot.get("contract_data")
            if isinstance(quote.renewal_source_snapshot, dict)
            else None
        )
        rewrite_lines.validate_contract(
            account, line, quote.named_insureds, quote.contract_data,
            for_review=False, validated=True, source_contract=source_data,
        )
        require_issue_window(quote.start_date)
    return predecessor


def create(predecessor, account, data, user, *, direct_issue=False):
    if not account.active:
        raise PolicyRewriteQuoteError("Cannot create or issue a renewal on a deactivated account.", 409)
    require_predecessor(predecessor)
    if not direct_issue:
        open_drafts = db.session.execute(
            sa.select(sa.func.count(models.PolicyRewriteQuote.id)).where(
                models.PolicyRewriteQuote.renewal_of_id == predecessor.id,
                models.PolicyRewriteQuote.status == "quote",
            )
        ).scalar() or 0
        if open_drafts >= MAX_OPEN_RENEWAL_DRAFTS_PER_PREDECESSOR:
            raise PolicyRewriteQuoteError(
                f"This term already has {MAX_OPEN_RENEWAL_DRAFTS_PER_PREDECESSOR} open renewal drafts. Withdraw an unused draft before creating another.",
                409,
            )
    stripped_policy_number = (predecessor.policy_number or "").strip()
    if not stripped_policy_number:
        raise PolicyRewriteQuoteError("A policy number is required before renewal.")
    issuance = changes.toronto_instant(data["insurer_issued_at"]) if data.get("insurer_issued_at") else None
    if issuance and issuance > datetime.now(UTC):
        raise PolicyRewriteQuoteError("Actual insurer issuance cannot be in the future.")
    if data["expiry_date"] <= predecessor.expiry_date:
        raise PolicyRewriteQuoteError("Renewal expiry must be after its contiguous start.")
    line = db.session.get(models.LineOfBusiness, predecessor.line_of_business_id)
    snapshot = source_contract(predecessor)
    _, source_data = rewrite_lines.contract_for_snapshot(predecessor, snapshot)
    contract_data = rewrite_lines.copy_contract_for_renewal(line, source_data)
    rewrite_lines.validate_term(
        line, contract_data, predecessor.expiry_date, data["expiry_date"], is_renewal=True
    )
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
        renewal_source_snapshot=deepcopy(snapshot), policy_number=stripped_policy_number,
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
    require_issue_window(predecessor.expiry_date)
    renewal = create(predecessor, account, data, user, direct_issue=True)
    line = db.session.get(models.LineOfBusiness, renewal.line_of_business_id)
    snapshot_named_insureds(account, [row["member_id"] for row in (renewal.named_insureds or [])])
    source_data = (
        renewal.renewal_source_snapshot.get("contract_data")
        if isinstance(renewal.renewal_source_snapshot, dict)
        else None
    )
    rewrite_lines.validate_contract(
        account, line, renewal.named_insureds, renewal.contract_data,
        for_review=False, validated=True, source_contract=source_data,
    )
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
