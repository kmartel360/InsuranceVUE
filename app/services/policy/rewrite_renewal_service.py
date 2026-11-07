"""Independent insurer-issued renewal terms; no mutation of expiring coverage."""

from copy import deepcopy
from datetime import datetime, timezone

import models
from app.extensions import db
from app.utils.optimistic_locking import increment_version
from . import rewrite_change_service as changes
from .rewrite_cancellation_service import active_cancellation
from .rewrite_auto_quote_service import PolicyRewriteQuoteError, resolve_commission_basis, validate_personal_auto_term


def source_contract(predecessor):
    return changes.issued_snapshot(predecessor, changes.active_tip(predecessor))


def require_predecessor(predecessor):
    if predecessor.status != "issued":
        raise PolicyRewriteQuoteError("Only an issued term can be renewed.", 409)
    if active_cancellation(predecessor):
        raise PolicyRewriteQuoteError("Restore the predecessor's cancellation before preparing or issuing a renewal.", 409)
    if models.PolicyRewriteQuote.query.filter_by(renewal_of_id=predecessor.id, status="issued").first():
        raise PolicyRewriteQuoteError("This term already has an issued renewal.", 409)


def validate_draft(quote, account, data=None):
    predecessor = models.PolicyRewriteQuote.query.filter_by(
        id=quote.renewal_of_id, client_customer_code=quote.client_customer_code,
    ).with_for_update().one_or_none()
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
    if quote.insurer_issued_at > datetime.now(timezone.utc):
        raise PolicyRewriteQuoteError("Actual insurer issuance cannot be in the future.")
    return predecessor


def create(predecessor, account, data, user):
    require_predecessor(predecessor)
    issuance = changes.toronto_instant(data["insurer_issued_at"])
    if issuance > datetime.now(timezone.utc):
        raise PolicyRewriteQuoteError("Actual insurer issuance cannot be in the future.")
    if data["expiry_date"] <= predecessor.expiry_date:
        raise PolicyRewriteQuoteError("Renewal expiry must be after its contiguous start.")
    validate_personal_auto_term(predecessor.line_of_business_id, predecessor.expiry_date, data["expiry_date"], source_contract(predecessor)["auto_contract"])
    basis, company, brokerage, agent = resolve_commission_basis(
        account, predecessor.insurance_company_id, predecessor.line_of_business_id,
        data["commission_agreement_id"], predecessor.expiry_date,
        transaction_type="RWL", insurer_date=issuance.astimezone(changes.TORONTO).date(),
    )
    snapshot = source_contract(predecessor)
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
        auto_contract=deepcopy(snapshot["auto_contract"]),
        policy_information=deepcopy(snapshot["policy_information"]),
        created_by_user_id=user.id,
    )
    db.session.add(quote)
    increment_version(predecessor)
    db.session.flush()
    return quote
