"""Typed helper and query service for Policy Rewrite Quotes, Options & Serialization.

Shared by Track B Slice B2 (``app/routers/policy_rewrite.py``) and upcoming
Slice B3 lifecycle routers (changes, cancellations, corrections, renewals).
"""

from __future__ import annotations

import shutil
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

import sqlalchemy as sa
from sqlalchemy.orm import Session

import models
from app.services.auth.rbac import account_in_scope
from app.services.policy import rewrite_lines
from app.services.policy.rewrite_auto_quote_service import (
    PolicyRewriteQuoteError,
    financial_summary,
    opening_transaction_type,
    resolve_commission_basis,
)


def serialize_transaction(transaction: Any) -> dict[str, Any] | None:
    if transaction is None:
        return None
    return {
        "id": transaction.id,
        "transaction_type": transaction.transaction_type,
        "effective_date": transaction.effective_date.isoformat(),
        "premium": float(transaction.premium) if transaction.premium is not None else None,
        "statement_month": transaction.statement_month,
        "status": transaction.status,
        "insurer_rate": transaction.agreement_snapshot["company"]["rate"],
        "reconciled": transaction.reconciled,
        **{
            field: (
                float(getattr(transaction, field))
                if getattr(transaction, field) is not None
                else None
            )
            for field in ("gross_commission", "brokerage_amount", "branch_amount", "agent_amount")
        },
    }


def serialize_quote(
    session: Session,
    quote: Any,
    transaction: Any = None,
    transactions: list[Any] | None = None,
) -> dict[str, Any]:
    from app.services.policy import rewrite_cancellation_service as cancellations

    line = session.get(models.LineOfBusiness, quote.line_of_business_id)
    result: dict[str, Any] = {
        "id": quote.id,
        "version": quote.version,
        "client_customer_code": quote.client_customer_code,
        "status": quote.status,
        "opening_type": opening_transaction_type(quote),
        "renewal_of_id": quote.renewal_of_id,
        "insurer_issued_at": quote.insurer_issued_at.isoformat() if quote.insurer_issued_at else None,
        "import_source": quote.import_source,
        "opening_premium_unrecorded": quote.opening_premium_unrecorded,
        "assets_unrecorded": quote.assets_unrecorded,
        "is_historical_stub": quote.is_historical_stub,
        **cancellations.coverage_state(quote),
        "policy_number": quote.policy_number,
        "insurance_company_id": quote.insurance_company_id,
        "insurance_company_name": quote.commission_basis["company"]["name"],
        "line_of_business_id": quote.line_of_business_id,
        "line_of_business_name": quote.commission_basis["line_of_business"]["name"],
        "coverage_type": line.coverage_type if line else None,
        "contract_type": rewrite_lines.contract_type(line, quote.contract_data),
        "contract_warnings": rewrite_lines.contract_warnings(line, quote.contract_data),
        "line_of_business_segment": line.business_segment if line else None,
        "commission_agreement_id": quote.commission_agreement_id,
        "brokerage_branch_agreement_id": quote.brokerage_branch_agreement_id,
        "user_commission_agreement_id": quote.user_commission_agreement_id,
        "brokerage_id": quote.brokerage_id,
        "branch_id": quote.branch_id,
        "writing_user_id": quote.writing_user_id,
        "start_date": quote.start_date.isoformat(),
        "expiry_date": quote.expiry_date.isoformat(),
        "premium": float(quote.premium) if quote.premium is not None else None,
        "statement_month": quote.statement_month,
        "named_insureds": quote.named_insureds,
        "contract_data": quote.contract_data,
        "policy_information": quote.policy_information,
        "commission_basis": quote.commission_basis,
        "notes": quote.notes,
        "issued_at": quote.issued_at.isoformat() if quote.issued_at else None,
        "created_at": quote.created_at.isoformat() if quote.created_at else None,
        "updated_at": quote.updated_at.isoformat() if quote.updated_at else None,
        "transaction": serialize_transaction(transaction),
    }
    if "commercial_schema_version" in (quote.contract_data or {}):
        result["broker_information"] = rewrite_lines.commercial.broker_information(
            quote.branch_id, quote.writing_user_id
        )
    if transactions is not None:
        result["financial_summary"] = financial_summary(
            transactions + cancellations.transactions(quote),
            opening_premium_unrecorded=quote.opening_premium_unrecorded,
        )
    return result


def get_scoped_account(session: Session, *, user: models.User, customer_code: str) -> Any | None:
    account = session.get(models.Account, customer_code)
    if account is None or not account_in_scope(user, account):
        return None
    return account


def get_locked_account_quote(
    session: Session,
    *,
    user: models.User,
    customer_code: str,
    quote_id: int,
) -> Any | None:
    quote = session.execute(
        sa.select(models.PolicyRewriteQuote)
        .where(
            models.PolicyRewriteQuote.id == quote_id,
            models.PolicyRewriteQuote.client_customer_code == customer_code,
        )
        .with_for_update()
    ).scalar_one_or_none()
    if quote is None:
        return None
    if get_scoped_account(session, user=user, customer_code=customer_code) is None:
        return None
    return quote


def assets_ready_for_review(session: Session, account: Any, quote_data: dict[str, Any]) -> bool:
    line = session.get(models.LineOfBusiness, quote_data["line_of_business_id"])
    try:
        rewrite_lines.prepare_contract(
            account,
            line,
            quote_data["named_insureds"],
            quote_data["contract_data"],
            for_review=True,
            validated=True,
        )
    except PolicyRewriteQuoteError as error:
        if error.status_code == 422:
            return False
        raise
    return True


def build_quote_options(
    session: Session,
    *,
    account: Any,
    coverage_type: str,
    start_date: date,
) -> dict[str, Any]:
    stmt = sa.select(models.LineOfBusiness).where(models.LineOfBusiness.is_active.is_(True))
    if coverage_type == "form":
        stmt = stmt.join(
            models.CoverageBuilderRewriteForm,
            models.LineOfBusiness.coverage_builder_rewrite_form_id
            == models.CoverageBuilderRewriteForm.id,
        ).where(models.CoverageBuilderRewriteForm.published_version > 0)
    elif coverage_type == "template":
        stmt = stmt.join(
            models.CoverageTemplate,
            models.LineOfBusiness.coverage_template_id == models.CoverageTemplate.id,
        ).where(
            models.CoverageTemplate.is_active.is_(True),
            models.LineOfBusiness.coverage_builder_rewrite_form_id.is_(None),
        )
    elif coverage_type == "commercial":
        stmt = stmt.where(
            models.LineOfBusiness.business_segment == "commercial",
            sa.or_(
                models.LineOfBusiness.coverage_type.is_(None),
                models.LineOfBusiness.coverage_type.notin_(("auto", "home", "garage_auto")),
            ),
        )
    else:
        stmt = stmt.where(
            models.LineOfBusiness.coverage_type == coverage_type,
            models.LineOfBusiness.coverage_template_id.is_(None),
            models.LineOfBusiness.coverage_builder_rewrite_form_id.is_(None),
        )

    lines = list(session.execute(stmt.order_by(models.LineOfBusiness.name)).scalars().all())
    line_ids = [line.id for line in lines]
    lines_by_id = {line.id: line for line in lines}

    agreements: list[dict[str, Any]] = []
    if line_ids:
        rows = list(
            session.execute(
                sa.select(models.CommissionCompanyAgreement)
                .where(
                    models.CommissionCompanyAgreement.line_of_business_id.in_(line_ids),
                    models.CommissionCompanyAgreement.effective_date <= start_date,
                    sa.or_(
                        models.CommissionCompanyAgreement.end_date.is_(None),
                        models.CommissionCompanyAgreement.end_date >= start_date,
                    ),
                )
                .order_by(
                    models.CommissionCompanyAgreement.insurance_company_id,
                    models.CommissionCompanyAgreement.id,
                )
            )
            .scalars()
            .all()
        )
        company_ids = {row.insurance_company_id for row in rows}
        companies_by_id = (
            {
                company.id: company
                for company in session.execute(
                    sa.select(models.InsuranceCompany).where(
                        models.InsuranceCompany.id.in_(company_ids)
                    )
                )
                .scalars()
                .all()
            }
            if company_ids
            else {}
        )
        for row in rows:
            if not (
                row.transaction_types is None
                or "NBS" in {item.strip().upper() for item in row.transaction_types.split(",")}
            ):
                continue
            line = lines_by_id.get(row.line_of_business_id)
            company = companies_by_id.get(row.insurance_company_id)
            eligible = not bool(row.criteria)
            error_msg: str | None = None
            try:
                resolve_commission_basis(
                    account,
                    row.insurance_company_id,
                    row.line_of_business_id,
                    row.id,
                    start_date,
                )
            except PolicyRewriteQuoteError as err:
                eligible = False
                error_msg = str(err)
            agreements.append(
                {
                    "id": row.id,
                    "insurance_company_id": row.insurance_company_id,
                    "insurance_company_name": company.name if company else None,
                    "line_of_business_id": row.line_of_business_id,
                    "line_of_business_name": line.name if line else None,
                    "label": row.label,
                    "commission_rate": float(row.commission_rate),
                    "eligible": eligible,
                    "eligibility_error": error_msg,
                }
            )

    payload: dict[str, Any] = {
        "start_date": start_date.isoformat(),
        "agreements": agreements,
        "lines_of_business": [{"id": line.id, "name": line.name} for line in lines],
    }
    if coverage_type == "commercial":
        payload["broker_information"] = rewrite_lines.commercial.broker_information(
            account.branch_id, account.writing_user_id
        )
    return payload


def serialize_policy_form_for_account(account: Any, form_id: int | None, form_version: int | None) -> dict[str, Any]:
    from app.services import coverage_builder_rewrite_forms
    from app.services.coverage_builder_rewrite_source import build_source_context

    version = coverage_builder_rewrite_forms.get_published_version(form_id, form_version)
    if version is None:
        raise PolicyRewriteQuoteError("The pinned Coverage Builder Rewrite form was not found.", 409)
    return {
        "form": coverage_builder_rewrite_forms.serialize_policy_version(version),
        "source_context": build_source_context(account.customer_code),
    }


def list_account_quotes(
    session: Session,
    *,
    customer_code: str,
    coverage_type: str | None = None,
) -> list[dict[str, Any]]:
    stmt = sa.select(models.PolicyRewriteQuote).where(
        models.PolicyRewriteQuote.client_customer_code == customer_code
    )
    if coverage_type is not None:
        if coverage_type == "form":
            stmt = stmt.join(
                models.LineOfBusiness,
                models.PolicyRewriteQuote.line_of_business_id == models.LineOfBusiness.id,
            ).where(models.LineOfBusiness.coverage_builder_rewrite_form_id.is_not(None))
        elif coverage_type == "template":
            stmt = stmt.where(
                models.PolicyRewriteQuote.contract_data["template_version_id"]
                .as_string()
                .is_not(None)
            )
        elif coverage_type == "commercial":
            stmt = stmt.join(
                models.LineOfBusiness,
                models.PolicyRewriteQuote.line_of_business_id == models.LineOfBusiness.id,
            ).where(
                sa.or_(
                    models.PolicyRewriteQuote.contract_data["commercial_schema_version"]
                    .as_string()
                    .is_not(None),
                    sa.and_(
                        models.LineOfBusiness.business_segment == "commercial",
                        sa.or_(
                            models.LineOfBusiness.coverage_type.is_(None),
                            models.LineOfBusiness.coverage_type.notin_(("auto", "home", "garage_auto")),
                        ),
                    ),
                )
            )
        else:
            stmt = stmt.join(
                models.LineOfBusiness,
                models.PolicyRewriteQuote.line_of_business_id == models.LineOfBusiness.id,
            ).where(
                models.LineOfBusiness.coverage_type == coverage_type,
                models.LineOfBusiness.coverage_template_id.is_(None),
                models.LineOfBusiness.coverage_builder_rewrite_form_id.is_(None),
            )

    quotes = list(
        session.execute(
            stmt.order_by(
                models.PolicyRewriteQuote.updated_at.desc(),
                models.PolicyRewriteQuote.id.desc(),
            )
        )
        .scalars()
        .all()
    )
    tx_by_quote: dict[int, list[Any]] = {q.id: [] for q in quotes}
    if quotes:
        tx_rows = (
            session.execute(
                sa.select(models.PolicyRewriteTransaction).where(
                    models.PolicyRewriteTransaction.quote_id.in_([q.id for q in quotes])
                )
            )
            .scalars()
            .all()
        )
        for row in tx_rows:
            tx_by_quote[row.quote_id].append(row)

    return [
        serialize_quote(
            session,
            quote,
            next((row for row in tx_by_quote[quote.id] if row.transaction_type in ("NBS", "RWL")), None),
            tx_by_quote[quote.id],
        )
        for quote in quotes
    ]


_DRIVER_HISTORY_FIELDS = (
    "first_name",
    "last_name",
    "date_of_birth",
    "gender",
    "marital_status",
    "licence_number",
    "licence_province",
    "licence_class",
    "g1_date",
    "g2_date",
    "g_date",
    "drivers_training",
    "years_licensed",
    "role",
)


def _serialize_rewrite_driver_candidate(quote: Any, driver: dict[str, Any], member_id: int) -> dict[str, Any]:
    first_name = driver.get("first_name") or ""
    last_name = driver.get("last_name") or ""
    return {
        "id": quote.id,
        "member_id": member_id,
        "first_name": first_name,
        "last_name": last_name,
        "full_name": f"{first_name} {last_name}".strip(),
        "date_of_birth": driver.get("date_of_birth"),
        "gender": driver.get("gender"),
        "marital_status": driver.get("marital_status"),
        "licence_number": driver.get("licence_number"),
        "licence_province": driver.get("licence_province"),
        "licence_class": driver.get("licence_class"),
        "g1_date": driver.get("g1_date"),
        "g2_date": driver.get("g2_date"),
        "g_date": driver.get("g_date"),
        "drivers_training": driver.get("drivers_training"),
        "years_licensed": driver.get("years_licensed"),
        "role": driver.get("role"),
        "principal_vehicle_id": None,
        "added_date": driver.get("added_date"),
        "removed_date": driver.get("removed_date"),
        "occupation": driver.get("occupation"),
        "relationship": driver.get("relationship"),
        "retired": driver.get("retired"),
        "continuously_insured_since": driver.get("continuously_insured_since"),
        "current_company_since": driver.get("current_company_since"),
        "current_carrier": driver.get("current_carrier"),
        "convictions": list(driver.get("convictions") or []),
        "claims": list(driver.get("claims") or []),
        "lapses": list(driver.get("lapses") or []),
        "suspensions": list(driver.get("suspensions") or []),
        "vehicle_assignments": list(driver.get("vehicle_assignments") or []),
    }


def get_driver_history(
    session: Session,
    *,
    member_id: int,
    exclude_id: int | None = None,
) -> dict[str, Any]:
    """Read driver history for ``member_id`` from Policy Rewrite Auto quotes."""
    stmt = (
        sa.select(models.PolicyRewriteQuote)
        .join(
            models.LineOfBusiness,
            models.LineOfBusiness.id == models.PolicyRewriteQuote.line_of_business_id,
        )
        .where(models.LineOfBusiness.coverage_type == "auto")
        .order_by(models.PolicyRewriteQuote.updated_at.desc(), models.PolicyRewriteQuote.id.desc())
    )
    if exclude_id is not None:
        stmt = stmt.where(models.PolicyRewriteQuote.id != exclude_id)

    candidates: list[dict[str, Any]] = []
    for quote in session.execute(stmt).scalars().all():
        contract = quote.contract_data if isinstance(quote.contract_data, dict) else {}
        drivers = contract.get("drivers") or []
        if not isinstance(drivers, list):
            continue
        for driver in drivers:
            if not isinstance(driver, dict):
                continue
            if driver.get("member_id") == member_id:
                candidates.append(_serialize_rewrite_driver_candidate(quote, driver, member_id))

    if not candidates:
        return {"success": True, "data": None}
    top = candidates[0]
    disagrees = any(
        (candidate.get(field) or None) != (top.get(field) or None)
        for candidate in candidates[1:]
        for field in _DRIVER_HISTORY_FIELDS
    )
    if disagrees:
        return {
            "success": True,
            "data": None,
            "candidates": candidates,
        }
    return {"success": True, "data": top}


def parse_uploaded_quote_pdf(file_stream: Any, *, prefix: str, parser: Any) -> dict[str, Any]:
    with TemporaryDirectory(prefix=prefix) as directory:
        path = Path(directory) / "quote.pdf"
        file_stream.seek(0)
        with path.open("wb") as out:
            shutil.copyfileobj(file_stream, out)
        return parser(str(path))

