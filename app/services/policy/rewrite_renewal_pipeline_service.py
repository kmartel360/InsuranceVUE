"""Rewrite-only expiring-term pipeline and status updates."""

from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal

import sqlalchemy as sa
from sqlalchemy.orm import aliased

import models
from app.extensions import db
from app.services.policy import rewrite_lines
from app.services.policy.rewrite_auto_quote_service import commission_amounts
from app.utils.core.optimistic_locking import increment_version

RENEWAL_STATUSES = ("pending", "contacted", "quoted", "renewed", "lost", "non_renewed")


def _date_range(*, month=None, window=None, today=None):
    today = today or date.today()
    if window is not None:
        days = int(window)
        return today, today + timedelta(days=days), f"next_{days}_days"

    start = datetime.strptime(month, "%Y-%m").date()
    end_year = start.year + 1 if start.month == 12 else start.year
    end_month = 1 if start.month == 12 else start.month + 1
    end = date(end_year, end_month, 1)
    return start, end, month


def _confirmed_change_premiums(quote_ids, today):
    totals = defaultdict(lambda: Decimal("0"))
    changes = db.session.execute(
        sa.select(models.PolicyRewriteTransaction).where(
            models.PolicyRewriteTransaction.quote_id.in_(quote_ids),
            models.PolicyRewriteTransaction.status == "confirmed",
            models.PolicyRewriteTransaction.transaction_type.in_(("PCH", "PCH_REV")),
            models.PolicyRewriteTransaction.effective_date <= today,
        )
    ).scalars().all()
    for row in changes:
        totals[row.quote_id] += Decimal(row.premium or 0)
    return totals


def list_expiring_terms(writing_user_id, *, month=None, window=None, today=None):
    today = today or date.today()
    range_start, range_end, label = _date_range(
        month=month,
        window=window,
        today=today,
    )
    successor = aliased(models.PolicyRewriteQuote)
    cancellation = aliased(models.PolicyRewriteCancellation)

    rows = db.session.execute(
        sa.select(
            models.PolicyRewriteQuote,
            models.Account,
            models.InsuranceCompany,
            models.LineOfBusiness,
        )
        .join(
            models.Account,
            models.PolicyRewriteQuote.client_customer_code == models.Account.customer_code,
        )
        .outerjoin(
            models.InsuranceCompany,
            models.PolicyRewriteQuote.insurance_company_id == models.InsuranceCompany.id,
        )
        .outerjoin(
            models.LineOfBusiness,
            models.PolicyRewriteQuote.line_of_business_id == models.LineOfBusiness.id,
        )
        .where(
            models.PolicyRewriteQuote.status == "issued",
            models.PolicyRewriteQuote.is_historical_stub.is_(False),
            models.PolicyRewriteQuote.writing_user_id == writing_user_id,
            models.PolicyRewriteQuote.expiry_date >= range_start,
            models.PolicyRewriteQuote.expiry_date < range_end,
            ~sa.exists(
                sa.select(successor.id).where(
                    successor.renewal_of_id == models.PolicyRewriteQuote.id,
                    successor.status == "issued",
                )
            ),
            ~sa.exists(
                sa.select(cancellation.id).where(
                    cancellation.quote_id == models.PolicyRewriteQuote.id,
                    cancellation.restored_at.is_(None),
                )
            ),
        )
    ).all()

    change_premiums = _confirmed_change_premiums(
        [quote.id for quote, _, _, _ in rows],
        today,
    ) if rows else {}
    terms = []
    for quote, account, company, line in rows:
        premium = (
            Decimal(quote.premium) + change_premiums[quote.id]
            if quote.premium is not None
            else None
        )
        estimated_agent_commission = (
            commission_amounts(premium, quote.commission_basis)[3]
            if premium is not None
            else None
        )
        try:
            commission_rate = float(quote.commission_basis["company"]["rate"])
        except (KeyError, TypeError, ValueError):
            commission_rate = None

        try:
            resolved_contract_type = (
                rewrite_lines.contract_type(line, quote.contract_data) if line else None
            )
        except Exception:
            resolved_contract_type = line.coverage_type if line else None

        terms.append({
            "id": quote.id,
            "version": quote.version,
            "policy_number": quote.policy_number,
            "customer_code": quote.client_customer_code,
            "client_name": account.name if account else None,
            "start_date": quote.start_date.isoformat(),
            "expiry_date": quote.expiry_date.isoformat(),
            "line_of_business": line.name if line else None,
            "coverage_type": line.coverage_type if line else None,
            "contract_type": resolved_contract_type,
            "insurance_company": company.name if company else None,
            "premium": float(premium) if premium is not None else None,
            "commission_rate": commission_rate,
            "at_risk_commission": (
                float(estimated_agent_commission)
                if estimated_agent_commission is not None
                else None
            ),
            "renewal_status": quote.renewal_status,
        })

    terms.sort(key=lambda row: (
        (row["client_name"] or row["customer_code"] or "").casefold(),
        row["expiry_date"],
        row["policy_number"] or "",
    ))
    return {
        "terms": terms,
        "label": label,
        "count": len(terms),
        "total": len(terms),
        "range_start": range_start.isoformat(),
        "range_end": range_end.isoformat(),
    }


def set_pipeline_status(quote, status):
    if quote.renewal_status == status:
        return False
    quote.renewal_status = status
    increment_version(quote)
    return True
