"""Business rules for quotes, commission basis, and issuance in the policy-rewrite workflow."""

from copy import deepcopy
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

import sqlalchemy as sa

import models
from app.extensions import db
from app.utils.core.optimistic_locking import increment_version

CENT = Decimal("0.01")


def json_safe(value):
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, dict):
        return {key: json_safe(item) for key, item in value.items()}
    if isinstance(value, list):
        return [json_safe(item) for item in value]
    return value


def _normalize_policy_number(value):
    if value is None:
        return None
    cleaned = str(value).strip()
    return cleaned or None


def prepare_quote_data(account, data, user_id, *, renewal=None):
    from app.services.policy import rewrite_lines

    if not getattr(account, "active", True):
        raise PolicyRewriteQuoteError(
            "Cannot create or edit a quote on a deactivated account.", 409
        )
    company = db.session.get(models.InsuranceCompany, data["insurance_company_id"])
    if not company:
        raise PolicyRewriteQuoteError("Select an active insurance company.")
    basis, company_agreement, brokerage_agreement, user_agreement = resolve_commission_basis(
        account, data["insurance_company_id"], data["line_of_business_id"],
        data["commission_agreement_id"], data["start_date"],
        **({"transaction_type": "RWL", "insurer_date": data["start_date"]} if renewal else {}),
    )
    line = db.session.get(models.LineOfBusiness, data["line_of_business_id"])
    named_insureds = snapshot_named_insureds(account, data["named_insured_ids"])
    contract = rewrite_lines.prepare_contract(
        account, line, named_insureds, data["contract_data"],
        adapter_key=data.get("contract_type"),
    )
    rewrite_lines.validate_term(line, contract, data["start_date"], data["expiry_date"])
    result = {
        "insurance_company_id": company.id,
        "line_of_business_id": data["line_of_business_id"],
        "commission_agreement_id": company_agreement.id,
        "brokerage_branch_agreement_id": brokerage_agreement.id,
        "user_commission_agreement_id": user_agreement.id,
        "brokerage_id": account.brokerage_id,
        "branch_id": account.branch_id,
        "writing_user_id": account.writing_user_id,
        "start_date": data["start_date"],
        "expiry_date": data["expiry_date"],
        "policy_number": _normalize_policy_number(data.get("policy_number")),
        "premium": data["premium"],
        "statement_month": data["statement_month"],
        "named_insureds": named_insureds,
        "contract_data": json_safe(contract),
        "commission_basis": basis,
        "notes": data["notes"],
        "created_by_user_id": user_id,
    }
    if "policy_information" in data:
        result["policy_information"] = data["policy_information"]
    return result


class PolicyRewriteQuoteError(Exception):
    def __init__(self, message, status_code=422):
        super().__init__(message)
        self.status_code = status_code


def opening_transaction_type(quote):
    """Return the recorded opening type, including imported root renewals."""
    if quote.import_source == "legacy_import":
        imported_type = (quote.commission_basis or {}).get("transaction_type")
        if imported_type in {"NBS", "RWL"}:
            return imported_type
    return "RWL" if quote.renewal_of_id else "NBS"


def assigned_office_details(commission_basis):
    brokerage_id = (commission_basis.get("brokerage") or {}).get("id")
    branch_id = (commission_basis.get("branch") or {}).get("id")
    brokerage = db.session.get(models.Brokerage, brokerage_id) if brokerage_id else None
    branch = db.session.get(models.Branch, branch_id) if branch_id else None
    return {
        "brokerage_name": brokerage.name if brokerage else None,
        "branch_address": {
            key: getattr(branch, key) if branch else None
            for key in ("address1", "address2", "city", "province", "postal_code")
        },
    }


def contract_snapshot(quote):
    from app.services.policy.rewrite_lines.commercial import broker_information

    information = quote.policy_information or {}
    address_fields = ("address1", "address2", "city", "province", "postal_code")
    baseline = quote.renewal_source_snapshot if quote.renewal_of_id else None
    mailing = {field: getattr(quote.account, field) if information.get("mailing_same_as_account", True) else information.get(f"mailing_{field}") for field in address_fields}
    risk = dict(mailing) if information.get("risk_same_as_mailing", True) else {field: information.get(f"risk_{field}") for field in address_fields}
    if baseline and information == baseline["policy_information"]:
        mailing = baseline["resolved_addresses"]["mailing"]
        risk = baseline["resolved_addresses"]["risk"]
    snapshot = {
        "quote_id": quote.id, "policy_number": quote.policy_number,
        "insurance_company_id": quote.insurance_company_id, "line_of_business_id": quote.line_of_business_id,
        "start_date": quote.start_date.isoformat(), "expiry_date": quote.expiry_date.isoformat(),
        "premium": str(quote.premium) if quote.premium is not None else None,
        "statement_month": quote.statement_month, "named_insureds": quote.named_insureds,
        "contract_data": quote.contract_data,
        "policy_information": information,
        "resolved_addresses": {"mailing": mailing, "risk": risk}, "commission_basis": quote.commission_basis,
        "document_details": {
            "account_primary_phone": quote.account.primary_phone,
            "assigned_office": assigned_office_details(quote.commission_basis),
            "broker_information": broker_information(
                (quote.commission_basis.get("branch") or {}).get("id"),
                (quote.commission_basis.get("agent") or {}).get("id"),
            ),
        },
        **({"_renewal": {"renewal_of_id": quote.renewal_of_id, "insurer_issued_at": quote.insurer_issued_at.isoformat() if quote.insurer_issued_at else None}} if quote.renewal_of_id else {}),
    }
    return snapshot


def issue_reviewed_quote(quote, snapshot, user, statement_month, issued_at):
    transaction = models.PolicyRewriteTransaction(
        quote_id=quote.id, transaction_type=opening_transaction_type(quote),
        effective_date=quote.start_date, premium=quote.premium, statement_month=statement_month,
        status="confirmed" if statement_month else "pending", agreement_snapshot=deepcopy(quote.commission_basis),
    )
    if statement_month:
        (
            transaction.gross_commission,
            transaction.brokerage_amount,
            transaction.branch_amount,
            transaction.agent_amount,
        ) = saved_financial_amounts(
            transaction, snapshot, expected_type=transaction.transaction_type
        )
    else:
        # Validate basis and contract alignment even when issuing with financials pending.
        saved_financial_amounts(
            transaction, snapshot, expected_type=transaction.transaction_type
        )
    revision = models.PolicyRewriteRevision(
        quote_id=quote.id, quote_version=quote.version, revision_type="issue",
        contract_snapshot=deepcopy(snapshot), created_by_user_id=user.id,
    )
    quote.status = "issued"
    quote.issued_at = issued_at
    quote.issued_by_user_id = user.id
    if quote.renewal_of_id is not None:
        predecessor = db.session.get(models.PolicyRewriteQuote, quote.renewal_of_id)
        if predecessor is not None and predecessor.renewal_status != "renewed":
            predecessor.renewal_status = "renewed"
    db.session.add_all([transaction, revision])
    db.session.flush()
    return transaction


def _active_on(agreement, effective_date):
    return bool(
        agreement.is_active
        and (agreement.effective_date is None or agreement.effective_date <= effective_date)
        and (agreement.end_date is None or agreement.end_date >= effective_date)
    )


def _transaction_type_matches(raw_types, transaction_type="NBS"):
    if raw_types is None:
        return True
    return transaction_type in {value.strip().upper() for value in raw_types.split(",")}


def resolve_commission_basis(account, company_id, line_of_business_id, agreement_id, start_date,
                             *, transaction_type="NBS", insurer_date=None):
    """Resolve exact opening agreements; insurer renewal eligibility uses issuance."""
    insurer_date = insurer_date or start_date
    if not account.brokerage_id or not account.branch_id or not account.writing_user_id:
        raise PolicyRewriteQuoteError(
            "The account must have a brokerage, branch, and writing agent before a policy-rewrite quote can be created."
        )

    brokerage = db.session.get(models.Brokerage, account.brokerage_id)
    if not brokerage or not brokerage.is_active:
        raise PolicyRewriteQuoteError(
            "The account brokerage must be active before a policy-rewrite quote or renewal can be created."
        )

    branch = db.session.get(models.Branch, account.branch_id)
    if not branch or branch.brokerage_id != account.brokerage_id or not branch.is_active:
        raise PolicyRewriteQuoteError(
            "The account branch must be active and belong to its assigned brokerage before a policy-rewrite quote can be created."
        )

    writing_user = db.session.get(models.User, account.writing_user_id)
    if not writing_user or not writing_user.active:
        raise PolicyRewriteQuoteError(
            "The account writing agent must be active before a policy-rewrite quote or renewal can be created."
        )

    line_of_business = db.session.execute(
        sa.select(models.LineOfBusiness).where(
            models.LineOfBusiness.id == line_of_business_id,
            models.LineOfBusiness.is_active.is_(True),
        )
    ).scalar_one_or_none()
    from app.services.policy.rewrite_lines import is_supported

    if not line_of_business or not is_supported(line_of_business):
        raise PolicyRewriteQuoteError("Select an active supported rewrite line of business.")

    company_agreement = db.session.execute(
        sa.select(models.CommissionCompanyAgreement).where(
            models.CommissionCompanyAgreement.id == agreement_id,
            models.CommissionCompanyAgreement.insurance_company_id == company_id,
            models.CommissionCompanyAgreement.line_of_business_id == line_of_business_id,
        )
    ).scalar_one_or_none()
    if (
        not company_agreement
        or not _transaction_type_matches(company_agreement.transaction_types, transaction_type)
        or company_agreement.effective_date > insurer_date
        or (company_agreement.end_date and company_agreement.end_date < insurer_date)
    ):
        raise PolicyRewriteQuoteError(
            f"The selected insurer agreement is not eligible for this {line_of_business.name} {transaction_type} agreement date."
        )
    if company_agreement.criteria:
        raise PolicyRewriteQuoteError(
            "The selected insurer agreement has underwriting criteria that this rewrite quote flow cannot yet evaluate."
        )

    bba_matches = db.session.execute(
        sa.select(models.BrokerageBranchAgreement).where(
            models.BrokerageBranchAgreement.brokerage_id == account.brokerage_id,
            models.BrokerageBranchAgreement.branch_id == account.branch_id,
            models.BrokerageBranchAgreement.transaction_type == transaction_type,
            models.BrokerageBranchAgreement.is_active.is_(True),
        )
    ).scalars().all()
    bba_matches = [row for row in bba_matches if _active_on(row, start_date)]
    if len(bba_matches) != 1:
        raise PolicyRewriteQuoteError(
            f"Exactly one active {transaction_type} brokerage/branch agreement must apply on the term start date."
        )
    brokerage_agreement = bba_matches[0]

    uca_matches = db.session.execute(
        sa.select(models.UserCommissionAgreement).where(
            models.UserCommissionAgreement.branch_id == account.branch_id,
            models.UserCommissionAgreement.user_id == account.writing_user_id,
            models.UserCommissionAgreement.transaction_type == transaction_type,
            models.UserCommissionAgreement.is_active.is_(True),
        )
    ).scalars().all()
    uca_matches = [row for row in uca_matches if _active_on(row, start_date)]
    if len(uca_matches) != 1:
        raise PolicyRewriteQuoteError(
            f"Exactly one active {transaction_type} writing-agent agreement must apply on the term start date."
        )
    user_agreement = uca_matches[0]

    brokerage_pct = Decimal(brokerage_agreement.brokerage_percentage)
    agent_pct = Decimal(user_agreement.user_percentage)
    branch_pct = Decimal("100") - brokerage_pct - agent_pct
    if branch_pct < 0:
        raise PolicyRewriteQuoteError(
            f"The {transaction_type} brokerage and writing-agent percentages exceed 100%."
        )

    return {
        "company": {
            "id": company_agreement.id,
            "name": company_agreement.insurance_company.name,
            "rate": str(Decimal(company_agreement.commission_rate)),
            "effective_date": company_agreement.effective_date.isoformat(),
            "label": company_agreement.label,
        },
        "line_of_business": {
            "id": line_of_business.id,
            "name": line_of_business.name,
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
        **({"insurer_agreement_date": insurer_date.isoformat()} if transaction_type == "RWL" else {}),
        "transaction_type": transaction_type,
        "effective_date": start_date.isoformat(),
    }, company_agreement, brokerage_agreement, user_agreement


def snapshot_named_insureds(account, member_ids):
    links = db.session.execute(
        sa.select(models.AccountMemberLink)
        .join(models.AccountMember)
        .where(
            models.AccountMemberLink.customer_code == account.customer_code,
            models.AccountMemberLink.member_id.in_(member_ids),
            models.AccountMemberLink.end_date.is_(None),
            models.AccountMemberLink.member_type.in_(["insured", "entity"]),
        )
    ).scalars().all()
    members = {link.member_id: link.member for link in links}
    if len(members) != len(member_ids):
        raise PolicyRewriteQuoteError(
            "Every named insured must be an active insured or entity linked to this account."
        )

    snapshots = []
    for member_id in member_ids:
        member = members[member_id]
        snapshots.append({
            "member_id": member.id,
            "company_name": member.company_name,
            "first_name": member.first_name,
            "last_name": member.last_name,
            "date_of_birth": member.dob.isoformat() if member.dob else None,
        })
    return snapshots


def snapshot_auto_drivers(account, auto_contract):
    member_ids = {driver["member_id"] for driver in auto_contract.get("drivers", [])}
    if not member_ids:
        return auto_contract
    active_links = db.session.execute(
        sa.select(models.AccountMemberLink)
        .join(models.AccountMember)
        .where(
            models.AccountMemberLink.customer_code == account.customer_code,
            models.AccountMemberLink.member_id.in_(member_ids),
            models.AccountMemberLink.end_date.is_(None),
        )
    ).scalars().all()
    members = {link.member_id: link.member for link in active_links}
    missing_ids = member_ids - set(members)
    if missing_ids:
        # Preserve/fallback for historical ended links (e.g. admin asset corrections or mid-term changes)
        historical_links = db.session.execute(
            sa.select(models.AccountMemberLink)
            .join(models.AccountMember)
            .where(
                models.AccountMemberLink.customer_code == account.customer_code,
                models.AccountMemberLink.member_id.in_(missing_ids),
            )
        ).scalars().all()
        for link in historical_links:
            members.setdefault(link.member_id, link.member)
    for driver in auto_contract["drivers"]:
        member_id = driver["member_id"]
        member = members.get(member_id)
        if member is None:
            if isinstance(driver.get("member_snapshot"), dict) and driver["member_snapshot"]:
                continue
            raise PolicyRewriteQuoteError(
                "Every Auto driver must be a member linked to this account."
            )
        driver["member_snapshot"] = {
            "company_name": member.company_name,
            "first_name": member.first_name,
            "last_name": member.last_name,
            "date_of_birth": member.dob.isoformat() if member.dob else None,
        }
    return auto_contract


def validate_auto_contract(
    account,
    named_insureds,
    auto_contract,
    *,
    for_review=False,
    allowed_existing_driver_ids: set[int] | None = None,
):
    from app.services.policy.rewrite_auto.driver_contract import (
        derive_driver_exclusions,
        validate_driver_assignments,
    )

    try:
        validate_driver_assignments(
            auto_contract.get("vehicles") or [], auto_contract.get("drivers") or [],
            vehicle_key="vehicle_key",
        )
    except ValueError as exc:
        raise PolicyRewriteQuoteError(str(exc)) from exc
    derive_driver_exclusions(
        auto_contract.get("vehicles") or [], auto_contract.get("drivers") or [],
        vehicle_key="vehicle_key",
    )
    member_ids = set(
        db.session.execute(
            sa.select(models.AccountMemberLink.member_id).where(
                models.AccountMemberLink.customer_code == account.customer_code,
                models.AccountMemberLink.end_date.is_(None),
            )
        ).scalars().all()
    )
    permitted_member_ids = member_ids | (allowed_existing_driver_ids or set())
    insured_ids = {member["member_id"] for member in named_insureds}
    vehicles = auto_contract.get("vehicles") or []
    vehicle_keys = {vehicle["vehicle_key"] for vehicle in vehicles}
    drivers = auto_contract.get("drivers") or []

    for driver in drivers:
        if driver["member_id"] not in permitted_member_ids:
            raise PolicyRewriteQuoteError(
                "Every Auto driver must be an active member linked to this account."
            )
        if driver.get("vehicle_assignments") is None and driver.get("principal_vehicle_key") and (
            driver["principal_vehicle_key"] not in vehicle_keys
        ):
            raise PolicyRewriteQuoteError(
                "A driver's principal vehicle must be included in the Auto contract."
            )

    physical_damage = {"collision", "comprehensive", "all_perils", "specified_perils"}
    for vehicle in vehicles:
        included = {
            coverage["coverage_code"]
            for coverage in vehicle.get("coverages", [])
            if coverage["state"] == "included"
        }
        selected = included.intersection(physical_damage)
        if "all_perils" in selected and len(selected) > 1:
            raise PolicyRewriteQuoteError(
                "All Perils cannot be combined with Collision, Comprehensive, or Specified Perils."
            )
        if "comprehensive" in selected and "specified_perils" in selected:
            raise PolicyRewriteQuoteError(
                "Comprehensive and Specified Perils cannot both be included."
            )

    if for_review and not insured_ids:
        raise PolicyRewriteQuoteError("At least one named insured is required to review an Auto quote.")
    if for_review and not vehicles:
        raise PolicyRewriteQuoteError("Add at least one vehicle before reviewing an Auto quote.")


def commission_amounts(premium, basis):
    gross = (Decimal(str(premium)) * Decimal(str(basis["company"]["rate"]))).quantize(
        CENT, rounding=ROUND_HALF_UP
    )
    brokerage = (gross * Decimal(str(basis["brokerage"]["percentage"])) / 100).quantize(
        CENT, rounding=ROUND_HALF_UP
    )
    allow_chargeback = (basis.get("agent") or {}).get("allow_chargeback", True)
    branch_pct = Decimal(str(basis["branch"]["percentage"]))
    if gross < 0 and allow_chargeback is False:
        agent = Decimal("0.00")
    elif branch_pct == 0:
        agent = gross - brokerage
    else:
        agent = (gross * Decimal(str(basis["agent"]["percentage"])) / 100).quantize(
            CENT, rounding=ROUND_HALF_UP
        )
    branch = gross - brokerage - agent
    return gross, brokerage, branch, agent


def financial_summary(transactions, *, opening_premium_unrecorded=False):
    complete = not opening_premium_unrecorded and (
        any(row.transaction_type in ("NBS", "RWL") for row in transactions)
        and all(row.premium is not None for row in transactions)
    )
    return {
        "premium_complete": complete,
        "net_term_premium": float(sum(row.premium for row in transactions)) if complete else None,
        "pending_transactions": sum(row.status == "pending" for row in transactions),
    }


def financial_basis_identity(basis):
    identity = deepcopy(basis)
    for field in ("id", "name", "rate", "effective_date", "label"):
        identity["company"].pop(field, None)
    for tier in ("brokerage", "branch", "agent"):
        identity[tier].pop("percentage", None)
    return identity


def _same_decimal_value(raw_value, target_value):
    if raw_value is None and target_value is None:
        return True
    if raw_value is None or target_value is None:
        return False
    try:
        return Decimal(str(raw_value)) == Decimal(str(target_value))
    except (InvalidOperation, ValueError, TypeError):
        return False


def has_financial_correction(transaction, *, basis_only=False):
    import json

    if transaction is None or transaction.id is None:
        return False
    ledger = "policy" if isinstance(transaction, models.PolicyRewriteTransaction) else "lifecycle"
    audit = db.session.execute(
        sa.select(models.AuditLog)
        .where(
            models.AuditLog.entity_type == f"policy_rewrite_{ledger}_correction",
            models.AuditLog.entity_id == str(transaction.id),
        )
        .order_by(models.AuditLog.id.desc())
    ).scalars().first()
    if audit is None or not audit.changes:
        return False
    try:
        correction = json.loads(audit.changes)
        after = correction["after"]
    except (TypeError, ValueError, KeyError):
        return False
    return (
        correction.get("quote_id") == transaction.quote_id
        and after.get("agreement_snapshot") == transaction.agreement_snapshot
        and (basis_only or _same_decimal_value(after.get("premium"), transaction.premium))
    )


def financial_basis_matches(transaction, original_basis):
    return transaction.agreement_snapshot == original_basis or (
        financial_basis_identity(transaction.agreement_snapshot) == financial_basis_identity(original_basis)
        and has_financial_correction(transaction, basis_only=True)
    )


def validate_financial_basis(basis):
    try:
        rate = Decimal(basis["company"]["rate"])
        shares = [Decimal(basis[tier]["percentage"]) for tier in ("brokerage", "branch", "agent")]
        if (
            not rate.is_finite() or not 0 <= rate <= 1
            or any(not share.is_finite() or not 0 <= share <= 100 for share in shares)
            or sum(shares) != 100
        ):
            raise PolicyRewriteQuoteError("The saved commission basis is invalid.", 409)
    except (InvalidOperation, KeyError, TypeError, ValueError) as exc:
        raise PolicyRewriteQuoteError("The saved commission basis is invalid.", 409) from exc


def saved_financial_amounts(transaction, snapshot, *, expected_type="NBS", allow_corrections=False):
    """Validate against the immutable contract before calculating its commissions."""
    try:
        basis = transaction.agreement_snapshot
        if (
            transaction.transaction_type != expected_type
            or (not allow_corrections and transaction.premium != Decimal(snapshot["premium"]))
            or transaction.effective_date.isoformat() != snapshot["start_date"]
            or (
                financial_basis_identity(basis) != financial_basis_identity(snapshot["commission_basis"])
                if allow_corrections else basis != snapshot["commission_basis"]
            )
        ):
            raise PolicyRewriteQuoteError(
                "The financial transaction does not match the issued contract. Review the stored records before finalizing.",
                409,
            )
        validate_financial_basis(basis)
        return commission_amounts(transaction.premium, basis)
    except (InvalidOperation, KeyError, TypeError, ValueError) as exc:
        raise PolicyRewriteQuoteError(
            "The saved financial inputs are invalid. Review the stored records before finalizing.", 409,
        ) from exc


def finalize_financials(quote, statement_month):
    """Finalize the existing NBS record under the caller's locked quote/version."""
    if quote.status != "issued":
        raise PolicyRewriteQuoteError("Issue this policy before finalizing financials.", 409)
    transaction = db.session.execute(
        sa.select(models.PolicyRewriteTransaction)
        .where(
            models.PolicyRewriteTransaction.quote_id == quote.id,
            models.PolicyRewriteTransaction.transaction_type == opening_transaction_type(quote),
        )
        .with_for_update()
    ).scalar_one_or_none()
    if transaction is None:
        raise PolicyRewriteQuoteError("The issued financial transaction is missing.", 409)
    if transaction.status != "pending":
        raise PolicyRewriteQuoteError("Financials are already finalized. Use Edit transactions for an audited correction.", 409)
    issue = db.session.execute(
        sa.select(models.PolicyRewriteRevision).where(
            models.PolicyRewriteRevision.quote_id == quote.id,
            models.PolicyRewriteRevision.revision_type == "issue",
        )
    ).scalar_one_or_none()
    if issue is None:
        raise PolicyRewriteQuoteError("The issued contract snapshot is missing.", 409)
    amounts = saved_financial_amounts(
        transaction, issue.contract_snapshot, expected_type=transaction.transaction_type,
        allow_corrections=has_financial_correction(transaction),
    )
    transaction.statement_month = statement_month
    (
        transaction.gross_commission,
        transaction.brokerage_amount,
        transaction.branch_amount,
        transaction.agent_amount,
    ) = amounts
    transaction.status = "confirmed"
    if quote.opening_premium_unrecorded:
        quote.opening_premium_unrecorded = False
    from .rewrite_cancellation_service import propagate_inverse_premiums

    db.session.flush()
    propagate_inverse_premiums(transaction)
    increment_version(quote)
    return transaction
