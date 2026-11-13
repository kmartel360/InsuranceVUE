"""Import issued legacy policy chains into the isolated rewrite data model."""

from __future__ import annotations

import json
from copy import deepcopy
from datetime import date, datetime, time
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import null

import models
from app.extensions import db
from app.services.policy.rewrite_auto_quote_service import (
    PolicyRewriteQuoteError,
    contract_snapshot,
    snapshot_named_insureds,
)
from app.services.policy.rewrite_lines import adapter_for
from app.services.policy.rewrite_rollout import (
    GLOBAL_POLICY_REWRITE_SETTING,
    is_policy_rewrite_globally_enabled,
)
from app.utils.optimistic_locking import increment_version


CENT = Decimal("0.01")
EXCLUDED_TERM_IDS = frozenset({155})
OPENING_TYPES = frozenset({"NBS", "RWL", "REW"})
CHANGE_TYPES = frozenset({"PCH", "RII"})
LIFECYCLE_TYPES = frozenset({"XLC", "REI"})
IGNORED_TYPES = frozenset({"LAP", "NRW"})
SUPPORTED_TYPES = OPENING_TYPES | CHANGE_TYPES | LIFECYCLE_TYPES | IGNORED_TYPES
REWRITE_TYPE_BY_LEGACY = {"REW": "RWL", "RII": "PCH", "REI": "XLC_REV"}
MONEY_FIELDS = ("gross_commission", "brokerage_amount", "branch_amount", "agent_amount")
TORONTO = ZoneInfo("America/Toronto")


class LegacyImportError(Exception):
    """A chain cannot be imported without an explicit data correction."""


def _when(value: date | datetime | None, fallback: date) -> datetime:
    if isinstance(value, datetime):
        return value.replace(tzinfo=TORONTO) if value.tzinfo is None else value
    return datetime.combine(value or fallback, time(0, 1), tzinfo=TORONTO)


def _money(value) -> Decimal:
    return Decimal(value or 0).quantize(CENT)


def _source_transactions(term):
    return sorted(
        (row for row in term.transactions if row.deleted_at is None),
        key=lambda row: (row.start_date or date.min, row.id),
    )


def _eligible_term(term):
    return (
        term.id not in EXCLUDED_TERM_IDS
        and term.issued_at is not None
        and term.policy_status not in {"quote", "pending"}
    )


def _allocations(transaction):
    rows = models.CommissionAllocation.query.filter_by(transaction_id=transaction.id).all()
    by_type = {row.recipient_type: row for row in rows}
    if len(rows) != 3 or set(by_type) != {"brokerage", "branch", "agent"}:
        raise LegacyImportError(
            f"Transaction {transaction.id} must have exactly one brokerage, branch, and agent allocation."
        )
    percentages = [Decimal(row.percentage) for row in rows]
    amounts = [Decimal(row.amount) for row in rows if row.amount is not None]
    if any(not value.is_finite() for value in percentages + amounts):
        raise LegacyImportError(f"Transaction {transaction.id} has non-finite commission allocations.")
    if any(value < 0 or value > 100 for value in percentages):
        raise LegacyImportError(f"Transaction {transaction.id} has an allocation percentage outside 0-100%.")
    if len(amounts) != len(rows):
        raise LegacyImportError(f"Transaction {transaction.id} has an allocation without an amount.")
    if transaction.gross_commission is None:
        raise LegacyImportError(f"Transaction {transaction.id} has no recorded gross commission.")
    gross_commission = Decimal(transaction.gross_commission)
    if not gross_commission.is_finite():
        raise LegacyImportError(f"Transaction {transaction.id} has non-finite gross commission.")
    if abs(sum(amounts, Decimal("0")) - gross_commission) > CENT:
        raise LegacyImportError(
            f"Transaction {transaction.id} allocation amounts do not total gross commission within $0.01."
        )
    return by_type


def _agreement_active_on(agreement, effective_date):
    return bool(
        agreement
        and agreement.is_active
        and (agreement.effective_date is None or agreement.effective_date <= effective_date)
        and (agreement.end_date is None or agreement.end_date >= effective_date)
    )


def _agreement_for_transaction(term, transaction):
    agreement_id = term.commission_agreement_id or transaction.commission_agreement_id
    agreement = db.session.get(models.CommissionCompanyAgreement, agreement_id) if agreement_id else None
    if agreement is None and transaction.commission_agreement_id:
        agreement = db.session.get(models.CommissionCompanyAgreement, transaction.commission_agreement_id)
    if agreement is None:
        agreement = (
            models.CommissionCompanyAgreement.query.filter_by(
                insurance_company_id=term.insurance_company_id,
                line_of_business_id=term.line_of_business_id,
            )
            .order_by(models.CommissionCompanyAgreement.effective_date.desc(), models.CommissionCompanyAgreement.id.desc())
            .first()
        )
    if agreement is None:
        raise LegacyImportError(f"Term {term.id} has no insurer commission agreement to snapshot.")
    if agreement.insurance_company_id != term.insurance_company_id:
        raise LegacyImportError(f"Term {term.id} insurer agreement does not match its insurer.")
    if agreement.line_of_business_id != term.line_of_business_id:
        raise LegacyImportError(f"Term {term.id} insurer agreement does not match its line of business.")
    return agreement


def _agreement_reference(model, filters, transaction_type, effective_date, target_percentage):
    candidates = model.query.filter_by(**filters, transaction_type=transaction_type).all()
    if not candidates:
        return None

    matching = [row for row in candidates if _agreement_active_on(row, effective_date)]
    if target_percentage is not None:
        matching = [
            row for row in matching
            if Decimal(
                row.brokerage_percentage if isinstance(row, models.BrokerageBranchAgreement)
                else row.user_percentage
            ) == target_percentage
        ]
    if len(matching) == 1:
        return matching[0]
    if matching:
        return max(matching, key=lambda row: (row.effective_date or date.min, row.id))

    # Keep a reference to a historical agreement when none applied on the imported date.
    historical = [row for row in candidates if row.end_date is None or row.end_date <= effective_date]
    return max(historical, key=lambda row: (row.end_date or date.min, row.id)) if historical else None


def _commission_basis(term, account, transaction, transaction_type, *, effective_date=None):
    company_agreement = _agreement_for_transaction(term, transaction)
    allocation_rows = _allocations(transaction) if transaction else None
    if allocation_rows:
        brokerage_pct = Decimal(allocation_rows["brokerage"].percentage)
        branch_pct = Decimal(allocation_rows["branch"].percentage)
        agent_pct = Decimal(allocation_rows["agent"].percentage)
    else:
        brokerage_pct = branch_pct = agent_pct = None
    allocation_percentage_total = (
        brokerage_pct + branch_pct + agent_pct
        if allocation_rows else None
    )
    reconstruct_rounded_split = (
        allocation_percentage_total is not None
        and allocation_percentage_total != Decimal("100.00")
    )

    effective_date = effective_date or term.start_date
    company_rate = (
        Decimal(transaction.commission_rate)
        if transaction and transaction.commission_rate is not None
        else Decimal(company_agreement.commission_rate)
    )
    if not company_rate.is_finite() or not Decimal("0") <= company_rate <= Decimal("1"):
        raise LegacyImportError(f"Term {term.id} has an invalid commission rate.")

    transaction_type = transaction_type if transaction_type in {"NBS", "RWL"} else (
        term.term_type if term.term_type in {"NBS", "RWL"} else "NBS"
    )
    brokerage_agreement = _agreement_reference(
        models.BrokerageBranchAgreement,
        {"brokerage_id": account.brokerage_id, "branch_id": account.branch_id},
        transaction_type,
        effective_date,
        None if reconstruct_rounded_split else brokerage_pct,
    )
    user_agreement = _agreement_reference(
        models.UserCommissionAgreement,
        {"branch_id": account.branch_id, "user_id": account.writing_user_id},
        transaction_type,
        effective_date,
        None if reconstruct_rounded_split else agent_pct,
    )

    source = "legacy_agreement"
    if brokerage_pct is None or branch_pct is None or agent_pct is None:
        if brokerage_agreement is None or user_agreement is None:
            raise LegacyImportError(
                f"Term {term.id} has no legacy allocations or historical agreements for its commission split."
            )
        brokerage_pct = Decimal(brokerage_agreement.brokerage_percentage)
        agent_pct = Decimal(user_agreement.user_percentage)
        branch_pct = Decimal("100") - brokerage_pct - agent_pct
        source = "legacy_agreement_fallback"
    elif reconstruct_rounded_split:
        if (
            _agreement_active_on(brokerage_agreement, effective_date)
            and _agreement_active_on(user_agreement, effective_date)
        ):
            brokerage_pct = Decimal(brokerage_agreement.brokerage_percentage)
            agent_pct = Decimal(user_agreement.user_percentage)
            branch_pct = Decimal("100") - brokerage_pct - agent_pct
            source = "legacy_agreement_rounding"
        else:
            raise LegacyImportError(
                f"Term {term.id} has rounded allocation percentages and no active agreements "
                "to establish its commission split."
            )
    elif (
        brokerage_agreement is None
        or user_agreement is None
        or not (
            _agreement_active_on(brokerage_agreement, effective_date)
            and _agreement_active_on(user_agreement, effective_date)
        )
    ):
        source = "legacy_allocation"

    if min(brokerage_pct, branch_pct, agent_pct) < 0 or brokerage_pct + branch_pct + agent_pct != Decimal("100.00"):
        raise LegacyImportError(f"Term {term.id} commission split does not total 100%.")
    company = company_agreement.insurance_company
    line = db.session.get(models.LineOfBusiness, term.line_of_business_id)
    basis = {
        "company": {
            "id": company_agreement.id,
            "name": company.name,
            "rate": str(company_rate),
            "effective_date": company_agreement.effective_date.isoformat(),
            "label": company_agreement.label,
        },
        "line_of_business": {"id": line.id, "name": line.name},
        "brokerage": {
            "agreement_id": brokerage_agreement.id if brokerage_agreement else None,
            "id": account.brokerage_id,
            "percentage": str(brokerage_pct),
        },
        "branch": {"id": account.branch_id, "percentage": str(branch_pct)},
        "agent": {
            "agreement_id": user_agreement.id if user_agreement else None,
            "id": account.writing_user_id,
            "percentage": str(agent_pct),
            "allow_chargeback": user_agreement.allow_chargeback if user_agreement else True,
        },
        "transaction_type": transaction_type,
        "effective_date": effective_date.isoformat(),
        "source": source,
    }
    if transaction_type == "RWL":
        basis["insurer_agreement_date"] = effective_date.isoformat()
    return basis, company_agreement, brokerage_agreement, user_agreement


def _transaction_basis(quote, transaction):
    basis = deepcopy(quote.commission_basis)
    if transaction.commission_rate is not None:
        basis["company"]["rate"] = str(Decimal(transaction.commission_rate))
    allocations = _allocations(transaction)
    for tier in ("brokerage", "branch", "agent"):
        basis[tier]["percentage"] = str(Decimal(allocations[tier].percentage))
    return basis


def _term_named_insureds(term):
    links = models.PolicyInsured.query.filter_by(policy_id=term.id).order_by(models.PolicyInsured.id).all()
    member_ids = [row.member_id for row in links]
    if not member_ids:
        raise LegacyImportError(f"Term {term.id} has no named insureds.")
    try:
        return snapshot_named_insureds(term.account_rel, member_ids)
    except PolicyRewriteQuoteError as exc:
        active_error = exc
    # Historical terms keep the insured recorded at the time, even if that member's
    # link to this account has since ended. Members never linked to the account still block.
    links = (
        models.AccountMemberLink.query.filter(
            models.AccountMemberLink.customer_code == term.client_customer_code,
            models.AccountMemberLink.member_id.in_(member_ids),
            models.AccountMemberLink.member_type.in_(["insured", "entity"]),
        )
        .join(models.AccountMember)
        .all()
    )
    members = {link.member_id: link.member for link in links}
    if len(members) != len(set(member_ids)):
        raise LegacyImportError(
            f"Term {term.id}: Every named insured must be an insured or entity linked to this account."
        ) from active_error
    return [
        {
            "member_id": members[member_id].id,
            "company_name": members[member_id].company_name,
            "first_name": members[member_id].first_name,
            "last_name": members[member_id].last_name,
            "date_of_birth": members[member_id].dob.isoformat() if members[member_id].dob else None,
        }
        for member_id in member_ids
    ]


def _empty_contract(line):
    adapter = adapter_for(line)
    if adapter.key == "auto":
        return {"vehicles": [], "drivers": []}
    if adapter.key == "home":
        return {"schema_version": 2, "locations": []}
    if adapter.key == "commercial":
        return adapter.bind_line(line, adapter.load_contract({"commercial_schema_version": 1}))
    if adapter.key in {"template", "form"}:
        if adapter.bind_line is None:
            raise LegacyImportError(f"The {line.name} {adapter.key} adapter cannot bind an empty contract.")
        contract = {"specialty_step_ids": [], "values": {}} if adapter.key == "template" else {}
        try:
            return adapter.bind_line(line, contract)
        except PolicyRewriteQuoteError as exc:
            raise LegacyImportError(f"The {line.name} contract could not be initialized: {exc}") from exc
    raise LegacyImportError(f"Unsupported adapter {adapter.key!r} for line {line.name}.")


def convert_imported_commercial(*, line_id, operator, commit=False):
    """Replace imported builder assets with blank coded Commercial contracts."""
    from sqlalchemy.exc import SQLAlchemyError

    def replace_contract(snapshot, contract):
        if (
            not isinstance(snapshot, dict)
            or not isinstance(snapshot.get("contract_data"), dict)
            or snapshot.get("line_of_business_id") != line_id
        ):
            raise LegacyImportError("An imported snapshot is invalid or belongs to another line.")
        return {**deepcopy(snapshot), "contract_data": deepcopy(contract)}

    report = {
        "mode": "commit" if commit else "dry_run",
        "line_id": line_id,
        "converted": 0,
        "already_coded": 0,
        "snapshots": 0,
    }
    try:
        if not operator or not operator.strip():
            raise LegacyImportError("An operator is required for the conversion audit.")
        line = db.session.query(models.LineOfBusiness).filter_by(id=line_id).with_for_update().one_or_none()
        if line is None or adapter_for(line).key != "commercial":
            raise LegacyImportError("Select a line configured for the coded Commercial contract.")
        quotes = models.PolicyRewriteQuote.query.filter_by(
            line_of_business_id=line_id, import_source="legacy_import",
        ).order_by(models.PolicyRewriteQuote.id).with_for_update().all()
        for quote in quotes:
            source_adapter = adapter_for(line, require_active=False, contract=quote.contract_data)
            if (
                isinstance(quote.contract_data, dict)
                and "commercial_schema_version" in quote.contract_data
            ):
                report["already_coded"] += 1
                continue
            if (
                source_adapter.key not in {"form", "template"}
                or not quote.assets_unrecorded
                or quote.status != "issued"
            ):
                raise LegacyImportError(
                    f"Quote {quote.id} is not an issued import with unrecorded builder assets."
                )
            previous_version = quote.version
            adapter = adapter_for(line)
            contract = adapter.snapshot_contract(quote.account, _empty_contract(line))
            quote.contract_data = deepcopy(contract)
            if quote.renewal_source_snapshot is not None:
                quote.renewal_source_snapshot = replace_contract(quote.renewal_source_snapshot, contract)
                report["snapshots"] += 1
            for model in (
                models.PolicyRewriteRevision, models.PolicyRewriteChange, models.PolicyRewriteCancellation,
            ):
                for row in model.query.filter_by(quote_id=quote.id).with_for_update():
                    row.contract_snapshot = replace_contract(row.contract_snapshot, contract)
                    report["snapshots"] += 1
            db.session.add(models.AuditLog(
                operator=operator.strip(),
                operation="update",
                entity_type="policy_rewrite_quote",
                entity_id=str(quote.id),
                changes=json.dumps({
                    "previous_version": previous_version,
                    "from_contract_type": source_adapter.key,
                    "to_contract_type": "commercial",
                    "changed_fields": ["contract_data", "imported_asset_snapshots"],
                }),
                note="Approved replacement of unrecorded imported assets with the coded Commercial form; financial records unchanged.",
                timestamp=datetime.utcnow(),
            ))
            report["converted"] += 1
        db.session.flush()
        if commit:
            db.session.commit()
        else:
            db.session.rollback()
        return report
    except (LegacyImportError, PolicyRewriteQuoteError, SQLAlchemyError):
        db.session.rollback()
        raise


def _policy_information(term):
    return {
        "mailing_same_as_account": bool(term.mailing_same_as_account),
        "mailing_address1": term.mailing_address1,
        "mailing_address2": term.mailing_address2,
        "mailing_city": term.mailing_city,
        "mailing_province": term.mailing_province,
        "mailing_postal_code": term.mailing_postal_code,
        "risk_same_as_mailing": bool(term.risk_same_as_mailing),
        "risk_address1": term.risk_address1,
        "risk_address2": term.risk_address2,
        "risk_city": term.risk_city,
        "risk_province": term.risk_province,
        "risk_postal_code": term.risk_postal_code,
    }


def _renewal_status(term, transactions):
    if any(row.transaction_type == "NRW" for row in transactions):
        return "non_renewed"
    if any(row.transaction_type == "LAP" for row in transactions):
        return "lost"
    if term.policy_status == "renewed":
        return "renewed"
    if term.policy_status in {"lapsed", "expired"}:
        return "lost"
    if term.policy_status == "non_renewed":
        return "non_renewed"
    return term.renewal_status if term.renewal_status in {
        "pending", "contacted", "quoted", "renewed", "lost", "non_renewed",
    } else "pending"


def _effective_date(transaction, term):
    if transaction.start_date is None:
        raise LegacyImportError(f"Transaction {transaction.id} has no effective date.")
    return transaction.start_date


def _validate_financial(transaction):
    if transaction.status != "confirmed":
        raise LegacyImportError(f"Financial transaction {transaction.id} is not confirmed.")
    if transaction.start_date is None:
        raise LegacyImportError(f"Financial transaction {transaction.id} has no effective date.")
    if transaction.premium is None or not transaction.statement_month:
        raise LegacyImportError(f"Financial transaction {transaction.id} is missing premium or statement month.")
    if transaction.gross_commission is None:
        raise LegacyImportError(f"Financial transaction {transaction.id} has no recorded gross commission.")
    if any(
        value is None or not Decimal(value).is_finite()
        for value in (transaction.premium, transaction.gross_commission)
    ):
        raise LegacyImportError(f"Financial transaction {transaction.id} has non-finite financial amounts.")
    if transaction.commission_rate is not None:
        rate = Decimal(transaction.commission_rate)
        if not rate.is_finite() or not Decimal("0") <= rate <= Decimal("1"):
            raise LegacyImportError(f"Financial transaction {transaction.id} has an invalid commission rate.")
    rows = _allocations(transaction)
    if any(row.amount is None for row in rows.values()):
        raise LegacyImportError(f"Financial transaction {transaction.id} has an allocation without an amount.")
    return rows


def _term_blockers(chain, terms):
    errors = []
    account = models.Account.query.filter_by(customer_code=chain.client_customer_code).one_or_none()
    if account is None:
        return ["The policy's account no longer exists."]
    if not all((account.brokerage_id, account.branch_id, account.writing_user_id)):
        errors.append("The account must have a brokerage, branch, and writing agent.")

    for term in terms:
        if term.start_date is None or term.expiry_date is None or term.expiry_date <= term.start_date:
            errors.append(f"Term {term.id} has invalid term dates.")
        if term.premium is not None:
            opening_premium = Decimal(term.premium)
            if not opening_premium.is_finite():
                errors.append(f"Term {term.id} has a non-finite opening premium.")
            elif opening_premium < 0:
                errors.append(f"Term {term.id} has a negative opening premium.")
        if not term.insurance_company_id or not term.line_of_business_id:
            errors.append(f"Term {term.id} is missing its insurer or line of business.")
            continue
        line = db.session.get(models.LineOfBusiness, term.line_of_business_id)
        try:
            adapter_for(line)
        except PolicyRewriteQuoteError as exc:
            errors.append(f"Term {term.id}: {exc}")

        source_rows = _source_transactions(term)
        openings = [row for row in source_rows if row.transaction_type in OPENING_TYPES]
        if len(openings) > 1:
            errors.append(f"Term {term.id} has more than one opening transaction.")
        if openings and openings[0].premium is not None:
            opening_premium = Decimal(openings[0].premium)
            if not opening_premium.is_finite():
                errors.append(f"Term {term.id} has a non-finite opening transaction premium.")
            elif opening_premium < 0:
                errors.append(f"Term {term.id} has a negative opening transaction premium.")
        if openings and openings[0].premium is not None and term.premium is not None and Decimal(openings[0].premium) != Decimal(term.premium):
            errors.append(f"Term {term.id} opening amount does not match the legacy term premium.")
        for transaction in source_rows:
            if transaction.transaction_type not in SUPPORTED_TYPES:
                errors.append(f"Transaction {transaction.id} has unsupported type {transaction.transaction_type}.")
            elif transaction.transaction_type in IGNORED_TYPES:
                has_allocations = models.CommissionAllocation.query.filter_by(
                    transaction_id=transaction.id,
                ).first() is not None
                if transaction.premium is not None or transaction.gross_commission is not None or has_allocations:
                    errors.append(
                        f"Ignored transaction {transaction.id} has financial data that cannot be imported."
                    )
            else:
                try:
                    _validate_financial(transaction)
                except LegacyImportError as exc:
                    errors.append(str(exc))
        if not openings:
            # The opening is intentionally synthesized as an unrecorded zero.
            if term.premium not in (None, Decimal("0"), Decimal("0.00")):
                errors.append(f"Term {term.id} has no opening transaction but a nonzero opening premium.")
        try:
            _term_named_insureds(term)
        except LegacyImportError as exc:
            errors.append(str(exc))

        xlc = None
        cancellation_open = False
        for row in source_rows:
            if row.transaction_type == "XLC":
                if cancellation_open:
                    errors.append(f"Term {term.id} has a second cancellation before restoration.")
                cancellation_open = True
                xlc = row
            elif row.transaction_type == "REI":
                if not cancellation_open or xlc is None:
                    errors.append(f"REI transaction {row.id} has no preceding unrestored XLC.")
                elif row.premium is None or xlc.premium is None or Decimal(row.premium) != -Decimal(xlc.premium):
                    errors.append(f"REI transaction {row.id} does not exactly reverse XLC {xlc.id}.")
                else:
                    try:
                        reinstatement_allocations = _allocations(row)
                        cancellation_allocations = _allocations(xlc)
                        if (
                            Decimal(row.gross_commission) != -Decimal(xlc.gross_commission)
                            or any(
                                Decimal(reinstatement_allocations[tier].amount)
                                != -Decimal(cancellation_allocations[tier].amount)
                                for tier in ("brokerage", "branch", "agent")
                            )
                        ):
                            errors.append(f"REI transaction {row.id} does not exactly reverse XLC {xlc.id} commissions.")
                    except (LegacyImportError, TypeError):
                        errors.append(f"REI transaction {row.id} has incomplete reversal allocations.")
                cancellation_open = False
                xlc = None
        try:
            representative = openings[0] if openings else next(
                (row for row in source_rows if row.transaction_type not in IGNORED_TYPES), None
            )
            basis_type = (
                "RWL" if (openings and openings[0].transaction_type in {"RWL", "REW"})
                or (not openings and term.term_type == "RWL") else "NBS"
            )
            _commission_basis(term, account, representative, basis_type)
        except (LegacyImportError, AttributeError) as exc:
            errors.append(str(exc))

    return list(dict.fromkeys(errors))


def _create_quote(term, account, predecessor, predecessor_snapshot, named_insureds, opening, *, stub=False):
    line = db.session.get(models.LineOfBusiness, term.line_of_business_id)
    source_transactions = _source_transactions(term)
    basis_source = opening or next(
        (row for row in source_transactions if row.transaction_type not in IGNORED_TYPES), None
    )
    opening_type = "RWL" if stub else (
        "RWL" if (opening and opening.transaction_type in {"RWL", "REW"})
        or (not opening and term.term_type == "RWL") else "NBS"
    )
    basis, company_agreement, brokerage_agreement, user_agreement = _commission_basis(
        term, account, basis_source, opening_type,
    )
    start_date = term.start_date
    expiry_date = term.expiry_date
    policy_number = term.policy_number
    is_unrecorded = opening is None
    if stub:
        prior_changes = [
            row for row in source_transactions
            if row.transaction_type == "PCH" and row.start_date and row.start_date < term.start_date
        ]
        if not prior_changes:
            raise LegacyImportError(f"Term {term.id} was selected for a stub without earlier changes.")
        start_date = min(row.start_date for row in prior_changes)
        expiry_date = term.start_date
        opening_type = "RWL"
        basis, company_agreement, brokerage_agreement, user_agreement = _commission_basis(
            term, account, basis_source, "RWL", effective_date=start_date,
        )
        basis["effective_date"] = start_date.isoformat()
        basis["insurer_agreement_date"] = start_date.isoformat()
        is_unrecorded = True

    if not start_date or not expiry_date or expiry_date <= start_date:
        raise LegacyImportError(f"Term {term.id} cannot produce a valid rewrite term.")

    quote = models.PolicyRewriteQuote(
        client_customer_code=account.customer_code,
        status="issued",
        renewal_status="renewed" if stub else _renewal_status(term, source_transactions),
        renewal_of_id=predecessor.id if predecessor else None,
        renewal_source_snapshot=deepcopy(predecessor_snapshot) if predecessor else null(),
        insurer_issued_at=None,
        policy_number=policy_number,
        insurance_company_id=term.insurance_company_id,
        line_of_business_id=term.line_of_business_id,
        commission_agreement_id=company_agreement.id,
        brokerage_branch_agreement_id=brokerage_agreement.id if brokerage_agreement else None,
        user_commission_agreement_id=user_agreement.id if user_agreement else None,
        brokerage_id=account.brokerage_id,
        branch_id=account.branch_id,
        writing_user_id=account.writing_user_id,
        start_date=start_date,
        expiry_date=expiry_date,
        premium=Decimal("0") if is_unrecorded else Decimal(opening.premium),
        statement_month=opening.statement_month if opening and not stub else None,
        named_insureds=deepcopy(named_insureds),
        contract_data=_empty_contract(line),
        policy_information=_policy_information(term),
        commission_basis=basis,
        notes="Imported from legacy policy term."
        + (" Historical prior-term stub; opening premium unrecorded." if stub else "")
        + "".join(
            f" {row.transaction_type} {row.start_date} retained as a renewal note."
            for row in source_transactions if row.transaction_type in IGNORED_TYPES
        ),
        issued_at=(datetime.combine(start_date, time.min) if stub else term.issued_at or datetime.combine(start_date, time.min)),
        issued_by_user_id=None,
        created_by_user_id=None,
        legacy_policy_term_id=None if stub else term.id,
        import_source="legacy_import",
        opening_premium_unrecorded=is_unrecorded,
        assets_unrecorded=True,
        is_historical_stub=stub,
    )
    db.session.add(quote)
    db.session.flush()
    snapshot = contract_snapshot(quote)
    db.session.add(models.PolicyRewriteRevision(
        quote_id=quote.id,
        quote_version=quote.version,
        revision_type="issue",
        contract_snapshot=deepcopy(snapshot),
        created_by_user_id=None,
    ))
    db.session.flush()
    opening_transaction = models.PolicyRewriteTransaction(
        quote_id=quote.id,
        transaction_type=opening_type,
        effective_date=start_date,
        premium=Decimal("0") if is_unrecorded else Decimal(opening.premium),
        statement_month=opening.statement_month if opening and not stub else None,
        status="pending" if is_unrecorded else "confirmed",
        agreement_snapshot=(
            _transaction_basis(quote, opening)
            if opening and not stub else deepcopy(basis)
        ),
        legacy_transaction_id=None if stub or is_unrecorded else opening.id,
    )
    if not is_unrecorded:
        opening_allocations = _validate_financial(opening)
        opening_transaction.gross_commission = Decimal(opening.gross_commission)
        opening_transaction.brokerage_amount = Decimal(opening_allocations["brokerage"].amount)
        opening_transaction.branch_amount = Decimal(opening_allocations["branch"].amount)
        opening_transaction.agent_amount = Decimal(opening_allocations["agent"].amount)
    db.session.add(opening_transaction)
    db.session.flush()
    return quote, snapshot


def _create_change(quote, source, snapshot):
    effective = _effective_date(source, quote)
    effective_at = _when(effective, quote.start_date)
    change = models.PolicyRewriteChange(
        quote_id=quote.id,
        status="issued",
        effective_at=effective_at,
        premium=source.premium,
        notes=source.notes,
        contract_snapshot=deepcopy(snapshot),
        issued_at=_when(source.transaction_date, effective),
        bound_at=_when(source.transaction_date, effective),
        legacy_transaction_id=source.id,
    )
    db.session.add(change)
    increment_version(quote)
    db.session.flush()
    db.session.add(models.PolicyRewriteRevision(
        quote_id=quote.id,
        change_id=change.id,
        quote_version=quote.version,
        revision_type="change_issue",
        contract_snapshot=deepcopy(snapshot),
        created_by_user_id=None,
    ))
    allocations = _validate_financial(source)
    transaction = models.PolicyRewriteTransaction(
        quote_id=quote.id,
        change_id=change.id,
        transaction_type="PCH",
        effective_date=effective,
        premium=source.premium,
        statement_month=source.statement_month,
        status="confirmed",
        gross_commission=source.gross_commission,
        brokerage_amount=allocations["brokerage"].amount,
        branch_amount=allocations["branch"].amount,
        agent_amount=allocations["agent"].amount,
        agreement_snapshot=_transaction_basis(quote, source),
        legacy_transaction_id=source.id,
    )
    db.session.add(transaction)
    db.session.flush()
    return change, transaction


def _create_cancellation(quote, source, snapshot, source_by_legacy_id):
    effective = _effective_date(source, quote)
    if not quote.start_date <= effective < quote.expiry_date:
        raise LegacyImportError(f"XLC transaction {source.id} is outside quote {quote.id}'s term.")
    effective_at = _when(effective, quote.start_date)
    cancellation = models.PolicyRewriteCancellation(
        quote_id=quote.id,
        effective_at=effective_at,
        cancellation_type="ordinary",
        bound_at=_when(source.transaction_date, effective),
        contract_snapshot=deepcopy(snapshot),
        affected_change_ids=[],
        invalidated_draft_ids=[],
        reason=source.notes,
        created_by_user_id=None,
    )
    db.session.add(cancellation)
    db.session.flush()
    allocations = _validate_financial(source)
    row = models.PolicyRewriteLifecycleTransaction(
        quote_id=quote.id,
        cancellation_id=cancellation.id,
        transaction_type="XLC",
        effective_date=effective,
        premium=source.premium,
        status="confirmed",
        statement_month=source.statement_month,
        gross_commission=source.gross_commission,
        brokerage_amount=allocations["brokerage"].amount,
        branch_amount=allocations["branch"].amount,
        agent_amount=allocations["agent"].amount,
        agreement_snapshot=_transaction_basis(quote, source),
        reason=source.notes,
        legacy_transaction_id=source.id,
    )
    db.session.add(row)
    db.session.flush()
    source_by_legacy_id[source.id] = (cancellation, row)
    return cancellation, row


def _restore_cancellation(quote, source, snapshot, source_by_legacy_id):
    candidates = [
        value for value in source_by_legacy_id.values()
        if value[0].quote_id == quote.id and value[0].restored_at is None
    ]
    if not candidates:
        raise LegacyImportError(f"REI transaction {source.id} has no active imported cancellation.")
    cancellation, original = candidates[-1]
    if source.premium is None or Decimal(source.premium) != -Decimal(original.premium):
        raise LegacyImportError(f"REI transaction {source.id} does not exactly reverse its XLC.")
    if source.statement_month is None:
        raise LegacyImportError(f"REI transaction {source.id} has no statement month.")
    cancellation.restored_at = _when(source.start_date, quote.start_date)
    cancellation.restoration_type = "reinstate"
    row = models.PolicyRewriteLifecycleTransaction(
        quote_id=quote.id,
        cancellation_id=cancellation.id,
        transaction_type="XLC_REV",
        effective_date=original.effective_date,
        premium=-Decimal(original.premium),
        status="confirmed",
        statement_month=source.statement_month,
        gross_commission=-Decimal(original.gross_commission),
        brokerage_amount=-Decimal(original.brokerage_amount),
        branch_amount=-Decimal(original.branch_amount),
        agent_amount=-Decimal(original.agent_amount),
        agreement_snapshot=deepcopy(original.agreement_snapshot),
        inverse_of_id=original.id,
        reason=source.notes,
        legacy_transaction_id=source.id,
    )
    db.session.add(row)
    db.session.flush()
    return cancellation, row


def _map_term_transactions(term, quote, snapshot, source_by_legacy_id, *, stub=False):
    for source in _source_transactions(term):
        if stub:
            if source.transaction_type == "PCH" and source.start_date and source.start_date < term.start_date:
                _create_change(quote, source, snapshot)
            continue
        if source.transaction_type in OPENING_TYPES:
            continue
        if source.transaction_type in CHANGE_TYPES:
            if source.transaction_type == "PCH" and source.start_date and source.start_date < term.start_date:
                continue
            _create_change(quote, source, snapshot)
        elif source.transaction_type == "XLC":
            _create_cancellation(quote, source, snapshot, source_by_legacy_id)
        elif source.transaction_type == "REI":
            _restore_cancellation(quote, source, snapshot, source_by_legacy_id)
        elif source.transaction_type in IGNORED_TYPES:
            continue
        else:
            raise LegacyImportError(
                f"Transaction {source.id} has unsupported type {source.transaction_type}."
            )


def _link_documents(term, quote):
    documents = models.Document.query.filter_by(policy_id=term.id).with_for_update().all()
    for document in documents:
        if document.policy_rewrite_quote_id not in (None, quote.id):
            raise LegacyImportError(
                f"Document {document.id} is already linked to a different rewrite quote."
            )
        document.policy_rewrite_quote_id = quote.id
        document.policy_id = None
    return len(documents)


def _reconcile_term(term, quote, *, source_ids=None):
    source_rows = _source_transactions(term)
    for source in source_rows:
        if source_ids is not None and source.id not in source_ids:
            continue
        if source.transaction_type in IGNORED_TYPES:
            continue
        if source.transaction_type in OPENING_TYPES | CHANGE_TYPES:
            target = models.PolicyRewriteTransaction.query.filter_by(
                legacy_transaction_id=source.id,
            ).one_or_none()
        else:
            target = models.PolicyRewriteLifecycleTransaction.query.filter_by(
                legacy_transaction_id=source.id,
            ).one_or_none()
        if target is None or target.quote_id != quote.id:
            raise LegacyImportError(f"Transaction {source.id} was not mapped exactly once.")
        expected_type = REWRITE_TYPE_BY_LEGACY.get(source.transaction_type, source.transaction_type)
        if target.transaction_type != expected_type:
            raise LegacyImportError(f"Transaction {source.id} mapped to the wrong rewrite type.")
        if target.premium is None or Decimal(target.premium) != Decimal(source.premium):
            raise LegacyImportError(f"Transaction {source.id} premium did not reconcile.")
        if source.transaction_type == "REI":
            cancellation = db.session.get(models.PolicyRewriteCancellation, target.cancellation_id)
            restored_date = cancellation.restored_at.date() if cancellation and cancellation.restored_at else None
            if restored_date != source.start_date:
                raise LegacyImportError(f"Transaction {source.id} restoration date did not reconcile.")
        elif target.effective_date != source.start_date:
            raise LegacyImportError(f"Transaction {source.id} effective date did not reconcile.")
        if target.statement_month != source.statement_month:
            raise LegacyImportError(f"Transaction {source.id} statement month did not reconcile.")
        target_basis = target.agreement_snapshot or {}
        target_rate = (target_basis.get("company") or {}).get("rate")
        if source.commission_rate is not None and (
            target_rate is None or Decimal(target_rate) != Decimal(source.commission_rate)
        ):
            raise LegacyImportError(f"Transaction {source.id} commission rate did not reconcile.")
        allocations = _allocations(source)
        if any(
            Decimal((target_basis.get(tier) or {}).get("percentage", "NaN"))
            != Decimal(allocations[tier].percentage)
            for tier in ("brokerage", "branch", "agent")
        ):
            raise LegacyImportError(f"Transaction {source.id} allocation percentages did not reconcile.")
        target_amounts = {
            "gross_commission": target.gross_commission,
            "brokerage_amount": target.brokerage_amount,
            "branch_amount": target.branch_amount,
            "agent_amount": target.agent_amount,
        }
        source_amounts = {
            "gross_commission": source.gross_commission,
            "brokerage_amount": allocations["brokerage"].amount,
            "branch_amount": allocations["branch"].amount,
            "agent_amount": allocations["agent"].amount,
        }
        if any(
            target_amounts[field] is None
            or Decimal(target_amounts[field]) != Decimal(source_amounts[field])
            for field in MONEY_FIELDS
        ):
            raise LegacyImportError(f"Transaction {source.id} commission amounts did not reconcile.")
        if source.transaction_type in {"PCH", "RII"}:
            rewrite_change = models.PolicyRewriteChange.query.filter_by(
                legacy_transaction_id=source.id,
            ).one_or_none()
            if rewrite_change is None or rewrite_change.quote_id != quote.id:
                raise LegacyImportError(f"Transaction {source.id} is missing its issued rewrite change.")


def _import_chain(chain, operator):
    account = (
        models.Account.query.filter_by(customer_code=chain.client_customer_code)
        .with_for_update()
        .one_or_none()
    )
    if account is None:
        raise LegacyImportError(f"Account {chain.client_customer_code} no longer exists.")
    terms = [
        term for term in models.PolicyTerm.query.filter_by(policy_id=chain.id).order_by(
            models.PolicyTerm.term_sequence, models.PolicyTerm.start_date, models.PolicyTerm.id,
        ).all()
        if _eligible_term(term)
    ]
    if not terms:
        return {"chain_id": chain.id, "policy_number": chain.policy_number, "status": "skipped", "reason": "No issued terms in scope."}
    blockers = _term_blockers(chain, terms)
    if blockers:
        raise LegacyImportError("; ".join(blockers))
    already = {
        row.legacy_policy_term_id
        for row in models.PolicyRewriteQuote.query.filter(
            models.PolicyRewriteQuote.legacy_policy_term_id.in_([term.id for term in terms])
        ).all()
    }
    if already:
        if len(already) == len(terms):
            return {"chain_id": chain.id, "policy_number": chain.policy_number, "status": "skipped", "reason": "Already imported."}
        raise LegacyImportError(
            f"Chain {chain.id} is partially imported ({len(already)}/{len(terms)} terms); reconcile before rerunning."
        )

    named_by_term = {term.id: _term_named_insureds(term) for term in terms}
    first = terms[0]
    first_transactions = _source_transactions(first)
    prior_changes = [
        row for row in first_transactions
        if row.transaction_type == "PCH" and row.start_date and row.start_date < first.start_date
    ]
    predecessor = None
    predecessor_snapshot = None
    source_by_legacy_id = {}
    created_quotes = []
    imported_tx_count = 0
    document_count = 0

    if prior_changes:
        stub_opening = None
        stub, stub_snapshot = _create_quote(
            first, account, None, None, named_by_term[first.id], stub_opening, stub=True,
        )
        created_quotes.append(stub)
        _map_term_transactions(first, stub, stub_snapshot, source_by_legacy_id, stub=True)
        _reconcile_term(first, stub, source_ids={row.id for row in prior_changes})
        predecessor, predecessor_snapshot = stub, stub_snapshot
        imported_tx_count += 1 + len(prior_changes)

    for term in terms:
        source_rows = _source_transactions(term)
        openings = [row for row in source_rows if row.transaction_type in OPENING_TYPES]
        opening = openings[0] if openings else None
        quote, snapshot = _create_quote(
            term, account, predecessor, predecessor_snapshot,
            named_by_term[term.id], opening,
        )
        created_quotes.append(quote)
        _map_term_transactions(term, quote, snapshot, source_by_legacy_id)
        document_count += _link_documents(term, quote)
        excluded_legacy_ids = {row.id for row in prior_changes} if term.id == first.id else set()
        _reconcile_term(term, quote, source_ids=(
            {row.id for row in source_rows if row.id not in excluded_legacy_ids}
        ))
        imported_tx_count += 1 + sum(
            row.id not in excluded_legacy_ids
            and row.transaction_type not in OPENING_TYPES | IGNORED_TYPES
            for row in source_rows
        )
        predecessor, predecessor_snapshot = quote, snapshot
    enrollment = "already_enabled"
    if not account.policy_rewrite_enabled:
        account.policy_rewrite_enabled = True
        enrollment = "enable"
        db.session.add(models.AuditLog(
            operator=operator,
            operation="update",
            entity_type="account",
            entity_id=account.customer_code,
            changes=json.dumps({
                "policy_rewrite_enabled": {"old": False, "new": True},
            }),
            note="Enabled by legacy import.",
        ))

    db.session.add(models.AuditLog(
        operator=operator,
        operation="create",
        entity_type="policy_rewrite_import",
        entity_id=str(chain.id),
        changes=json.dumps({
            "legacy_policy_id": chain.id,
            "policy_number": chain.policy_number,
            "terms_imported": len(terms),
            "historical_stubs": int(bool(prior_changes)),
            "transactions_imported": imported_tx_count,
            "documents_linked": document_count,
            "account_enrollment": enrollment,
        }),
        note="Legacy policy chain imported into Policy Rewrite.",
    ))
    db.session.flush()
    return {
        "chain_id": chain.id,
        "policy_number": chain.policy_number,
        "account_code": account.customer_code,
        "status": "imported",
        "terms_imported": len(terms),
        "historical_stubs": int(bool(prior_changes)),
        "transactions_imported": imported_tx_count,
        "documents_linked": document_count,
        "account_enrollment": enrollment,
        "rewrite_quote_ids": [quote.id for quote in created_quotes],
    }


def _candidate_chain_ids(account_code=None, chain_id=None):
    query = models.Policy.query
    if chain_id is not None:
        query = query.filter(models.Policy.id == chain_id)
    if account_code is not None:
        query = query.filter(models.Policy.client_customer_code == account_code)
    return [row[0] for row in query.with_entities(models.Policy.id).order_by(models.Policy.id).all()]


def run_import(*, operator, commit=False, account_code=None, chain_id=None):
    """Run a dry-run or per-chain commit. The caller owns report serialization."""
    if not operator or not operator.strip():
        raise LegacyImportError("An operator is required for every import run.")
    chain_ids = _candidate_chain_ids(account_code, chain_id)
    db.session.rollback()
    switch_enabled = is_policy_rewrite_globally_enabled()
    db.session.rollback()

    results = []
    for identifier in chain_ids:
        try:
            if commit:
                with db.session.begin():
                    if not is_policy_rewrite_globally_enabled(lock=True):
                        raise LegacyImportError(
                            f"The global {GLOBAL_POLICY_REWRITE_SETTING} switch is off; no chain was imported."
                        )
                    chain = db.session.get(models.Policy, identifier)
                    if chain is None:
                        raise LegacyImportError(f"Legacy chain {identifier} disappeared.")
                    result = _import_chain(chain, operator.strip())
                results.append(result)
            else:
                transaction = db.session.begin_nested()
                try:
                    chain = db.session.get(models.Policy, identifier)
                    if chain is None:
                        raise LegacyImportError(f"Legacy chain {identifier} disappeared.")
                    result = _import_chain(chain, operator.strip())
                finally:
                    transaction.rollback()
                if result["status"] == "imported":
                    result["status"] = "ready"
                    result.pop("rewrite_quote_ids", None)
                results.append(result)
        except LegacyImportError as exc:
            db.session.rollback()
            results.append({
                "chain_id": identifier,
                "status": "blocked",
                "errors": [str(exc)],
            })
    db.session.rollback()
    return {
        "mode": "commit" if commit else "dry_run",
        "global_switch_enabled": switch_enabled,
        "candidate_chains": len(chain_ids),
        "imported": sum(row["status"] == "imported" for row in results),
        "ready": sum(row["status"] == "ready" for row in results),
        "skipped": sum(row["status"] == "skipped" for row in results),
        "blocked": sum(row["status"] == "blocked" for row in results),
        "chains": results,
    }


def drift_report(*, account_code=None, chain_id=None):
    """Compare imported legacy terms and financials with their current source rows."""
    query = models.PolicyRewriteQuote.query.filter_by(import_source="legacy_import")
    if account_code is not None:
        query = query.filter(models.PolicyRewriteQuote.client_customer_code == account_code)
    all_quotes = query.order_by(models.PolicyRewriteQuote.id).all()
    imported_quotes = [row for row in all_quotes if row.legacy_policy_term_id is not None]
    if chain_id is not None:
        term_ids = {
            row.id for row in models.PolicyTerm.query.filter_by(policy_id=chain_id).all()
        }
        imported_quotes = [row for row in imported_quotes if row.legacy_policy_term_id in term_ids]

    differences = []
    imported_terms_by_chain = {}
    for quote in imported_quotes:
        term = db.session.get(models.PolicyTerm, quote.legacy_policy_term_id)
        if term is None:
            differences.append({"legacy_policy_term_id": quote.legacy_policy_term_id, "rewrite_quote_id": quote.id, "field": "legacy_term", "legacy": None, "rewrite": "present"})
            continue
        imported_terms_by_chain.setdefault(term.policy_id, set()).add(term.id)
        for field in ("policy_number", "start_date", "expiry_date", "premium"):
            legacy = getattr(term, field)
            rewrite = getattr(quote, field)
            if isinstance(legacy, date):
                legacy = legacy.isoformat()
            if isinstance(rewrite, date):
                rewrite = rewrite.isoformat()
            if legacy is not None and str(legacy) != str(rewrite):
                differences.append({
                    "legacy_policy_term_id": term.id,
                    "rewrite_quote_id": quote.id,
                    "field": field,
                    "legacy": str(legacy) if legacy is not None else None,
                    "rewrite": str(rewrite) if rewrite is not None else None,
                })
        expected_renewal_status = _renewal_status(term, _source_transactions(term))
        if expected_renewal_status != quote.renewal_status:
            differences.append({
                "legacy_policy_term_id": term.id,
                "rewrite_quote_id": quote.id,
                "field": "renewal_status",
                "legacy": expected_renewal_status,
                "rewrite": quote.renewal_status,
            })
        stub_id = quote.renewal_of_id
        stub = next(
            (row for row in all_quotes if row.id == stub_id and row.is_historical_stub),
            None,
        )
        related_quote_ids = [quote.id] + ([stub.id] if stub else [])
        legacy_transactions = {
            row.id: row for row in _source_transactions(term)
            if row.transaction_type not in IGNORED_TYPES
        }
        rewrite_transactions = {
            row.legacy_transaction_id: row
            for row in models.PolicyRewriteTransaction.query.filter(
                models.PolicyRewriteTransaction.quote_id.in_(related_quote_ids),
            ).all()
            if row.legacy_transaction_id is not None
        }
        lifecycle = {
            row.legacy_transaction_id: row
            for row in models.PolicyRewriteLifecycleTransaction.query.filter(
                models.PolicyRewriteLifecycleTransaction.quote_id.in_(related_quote_ids),
            ).all()
            if row.legacy_transaction_id is not None
        }
        mapped_changes = {
            row.legacy_transaction_id: row
            for row in models.PolicyRewriteChange.query.filter(
                models.PolicyRewriteChange.quote_id.in_(related_quote_ids),
            ).all()
            if row.legacy_transaction_id is not None
        }
        rewrite_by_source = {**rewrite_transactions, **lifecycle}
        for legacy_id in sorted(set(legacy_transactions) | set(rewrite_by_source)):
            legacy = legacy_transactions.get(legacy_id)
            rewrite = rewrite_by_source.get(legacy_id)
            if legacy is None or rewrite is None:
                differences.append({
                    "legacy_policy_term_id": term.id, "legacy_transaction_id": legacy_id,
                    "field": "transaction_presence", "legacy": legacy is not None, "rewrite": rewrite is not None,
                })
                continue
            legacy_type = REWRITE_TYPE_BY_LEGACY.get(legacy.transaction_type, legacy.transaction_type)
            rewrite_type = rewrite.transaction_type
            rewrite_effective_date = rewrite.effective_date
            if legacy.transaction_type == "REI":
                cancellation = db.session.get(
                    models.PolicyRewriteCancellation, rewrite.cancellation_id,
                )
                rewrite_effective_date = (
                    cancellation.restored_at.date()
                    if cancellation and cancellation.restored_at else None
                )
            fields = {
                "transaction_type": (legacy_type, rewrite_type),
                "premium": (str(legacy.premium) if legacy.premium is not None else None,
                            str(rewrite.premium) if rewrite.premium is not None else None),
                "effective_date": (
                    legacy.start_date.isoformat() if legacy.start_date else None,
                    rewrite_effective_date.isoformat() if rewrite_effective_date else None,
                ),
                "statement_month": (legacy.statement_month, rewrite.statement_month),
            }
            if legacy.transaction_type in {"PCH", "RII"}:
                rewrite_change = mapped_changes.get(legacy_id)
                fields["change_presence"] = (True, rewrite_change is not None)
            legacy_allocations = {
                row.recipient_type: row
                for row in models.CommissionAllocation.query.filter_by(
                    transaction_id=legacy_id,
                ).all()
            }
            target_amounts = {
                "gross_commission": rewrite.gross_commission,
                "brokerage_amount": rewrite.brokerage_amount,
                "branch_amount": rewrite.branch_amount,
                "agent_amount": rewrite.agent_amount,
            }
            source_amounts = {
                "gross_commission": legacy.gross_commission,
                "brokerage_amount": getattr(legacy_allocations.get("brokerage"), "amount", None),
                "branch_amount": getattr(legacy_allocations.get("branch"), "amount", None),
                "agent_amount": getattr(legacy_allocations.get("agent"), "amount", None),
            }
            for field in MONEY_FIELDS:
                fields[field] = (
                    str(source_amounts[field]) if source_amounts[field] is not None else None,
                    str(target_amounts[field]) if target_amounts[field] is not None else None,
                )
            rewrite_basis = rewrite.agreement_snapshot or {}
            source_rate = legacy.commission_rate
            target_rate = (rewrite_basis.get("company") or {}).get("rate")
            fields["commission_rate"] = (
                str(source_rate) if source_rate is not None else None,
                str(target_rate) if target_rate is not None else None,
            )
            for tier in ("brokerage", "branch", "agent"):
                source_percentage = getattr(legacy_allocations.get(tier), "percentage", None)
                target_percentage = (rewrite_basis.get(tier) or {}).get("percentage")
                fields[f"{tier}_percentage"] = (
                    str(source_percentage) if source_percentage is not None else None,
                    str(target_percentage) if target_percentage is not None else None,
                )
            for field, (legacy_value, rewrite_value) in fields.items():
                if legacy_value != rewrite_value:
                    differences.append({
                        "legacy_policy_term_id": term.id,
                        "legacy_transaction_id": legacy_id,
                        "field": field,
                        "legacy": legacy_value,
                        "rewrite": rewrite_value,
                    })

    for policy_id, imported_term_ids in imported_terms_by_chain.items():
        legacy_terms = models.PolicyTerm.query.filter_by(policy_id=policy_id).all()
        for term in legacy_terms:
            if _eligible_term(term) and term.id not in imported_term_ids:
                differences.append({
                    "legacy_policy_term_id": term.id,
                    "field": "legacy_term_presence",
                    "legacy": "present",
                    "rewrite": "missing",
                })

    return {
        "mode": "drift_report",
        "imported_terms_checked": len(imported_quotes),
        "differences": differences,
    }
