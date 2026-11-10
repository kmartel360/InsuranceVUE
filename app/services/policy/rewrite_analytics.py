"""Read-only reporting over rewrite-owned policy and financial ledgers."""

from collections import defaultdict
from datetime import date, datetime, time
from decimal import Decimal
from zoneinfo import ZoneInfo

from dateutil.relativedelta import relativedelta

import models
from app.extensions import db
from .rewrite_auto_quote_service import opening_transaction_type

_TORONTO = ZoneInfo("America/Toronto")


def _amount(value):
    return Decimal(str(value)) if value is not None else Decimal("0")


def _money(value):
    return float(_amount(value))


def _payment_month(statement_month):
    year, month = map(int, statement_month.split("-"))
    if month == 12:
        return f"{year + 1}-01"
    return f"{year}-{month + 1:02d}"


def _statement_months(fiscal_year):
    return {
        f"{fiscal_year - 1}-12",
        *(f"{fiscal_year}-{month:02d}" for month in range(1, 12)),
    }


def _company_rate(snapshot):
    try:
        return float(snapshot["company"]["rate"])
    except (KeyError, TypeError, ValueError):
        return None


def _agent_name(user):
    if not user:
        return None
    first_name = getattr(user, "first_name", None)
    last_name = getattr(user, "last_name", None)
    return (
        f"{first_name} {last_name}".strip()
        if first_name or last_name
        else user.email
    )


def _earning_row(transaction, quote, account, company, lob, ledger):
    is_renewal = (
        transaction.transaction_type == "RWL"
        or opening_transaction_type(quote) == "RWL"
    )
    commission = transaction.agent_amount
    return {
        "id": transaction.id,
        "ledger": ledger,
        "policy_number": quote.policy_number,
        "client_customer_code": quote.client_customer_code,
        "client_name": account.name if account else None,
        "company_name": company.name if company else "Unassigned",
        "lob_name": lob.name if lob else "Unassigned",
        "transaction_type": transaction.transaction_type,
        "is_renewal": is_renewal,
        "effective_date": transaction.effective_date.isoformat(),
        "statement_month": transaction.statement_month,
        "premium": _money(transaction.premium),
        "commission_rate": _company_rate(transaction.agreement_snapshot),
        "commission": _money(commission),
        "reconciled": False,
        "reconciled_at": None,
        "reconciled_by": None,
    }


def _fiscal_transactions(writing_user_id, statement_months):
    policy_rows = db.session.query(
        models.PolicyRewriteTransaction,
        models.PolicyRewriteQuote,
        models.Account,
        models.InsuranceCompany,
        models.LineOfBusiness,
    ).join(
        models.PolicyRewriteQuote,
        models.PolicyRewriteTransaction.quote_id == models.PolicyRewriteQuote.id,
    ).join(
        models.Account,
        models.PolicyRewriteQuote.client_customer_code == models.Account.customer_code,
    ).outerjoin(
        models.InsuranceCompany,
        models.PolicyRewriteQuote.insurance_company_id == models.InsuranceCompany.id,
    ).outerjoin(
        models.LineOfBusiness,
        models.PolicyRewriteQuote.line_of_business_id == models.LineOfBusiness.id,
    ).filter(
        models.PolicyRewriteQuote.writing_user_id == writing_user_id,
        models.PolicyRewriteQuote.status == "issued",
        models.PolicyRewriteTransaction.status == "confirmed",
        models.PolicyRewriteTransaction.statement_month.in_(statement_months),
    ).all()

    lifecycle_rows = db.session.query(
        models.PolicyRewriteLifecycleTransaction,
        models.PolicyRewriteQuote,
        models.Account,
        models.InsuranceCompany,
        models.LineOfBusiness,
    ).join(
        models.PolicyRewriteQuote,
        models.PolicyRewriteLifecycleTransaction.quote_id == models.PolicyRewriteQuote.id,
    ).join(
        models.Account,
        models.PolicyRewriteQuote.client_customer_code == models.Account.customer_code,
    ).outerjoin(
        models.InsuranceCompany,
        models.PolicyRewriteQuote.insurance_company_id == models.InsuranceCompany.id,
    ).outerjoin(
        models.LineOfBusiness,
        models.PolicyRewriteQuote.line_of_business_id == models.LineOfBusiness.id,
    ).filter(
        models.PolicyRewriteQuote.writing_user_id == writing_user_id,
        models.PolicyRewriteQuote.status == "issued",
        models.PolicyRewriteLifecycleTransaction.status == "confirmed",
        models.PolicyRewriteLifecycleTransaction.statement_month.in_(statement_months),
    ).all()

    rows = [
        _earning_row(transaction, quote, account, company, lob, "policy")
        for transaction, quote, account, company, lob in policy_rows
    ]
    rows.extend(
        _earning_row(transaction, quote, account, company, lob, "lifecycle")
        for transaction, quote, account, company, lob in lifecycle_rows
    )
    return rows


def earnings(writing_user_id, fiscal_year):
    statement_months = _statement_months(fiscal_year)
    rows = _fiscal_transactions(writing_user_id, statement_months)
    monthly = {}
    lob_breakdown = defaultdict(lambda: {"new_business": Decimal("0"), "renewal": Decimal("0"), "count": 0})
    company_breakdown = defaultdict(lambda: {"new_business": Decimal("0"), "renewal": Decimal("0"), "count": 0})
    new_business_total = Decimal("0")
    renewal_total = Decimal("0")

    for row in rows:
        payment_month = _payment_month(row["statement_month"])
        month = monthly.setdefault(payment_month, {
            "month": payment_month,
            "new_business": Decimal("0"),
            "renewal": Decimal("0"),
            "total": Decimal("0"),
            "policy_count": 0,
            "adjustment": 0.0,
        })
        category = "renewal" if row["is_renewal"] else "new_business"
        commission = _amount(row["commission"])
        month[category] += commission
        month["total"] += commission
        month["policy_count"] += 1
        breakdowns = (
            lob_breakdown[row["lob_name"]],
            company_breakdown[row["company_name"]],
        )
        for breakdown in breakdowns:
            breakdown[category] += commission
            breakdown["count"] += 1
        if category == "renewal":
            renewal_total += commission
        else:
            new_business_total += commission

    for month in monthly.values():
        for key in ("new_business", "renewal", "total"):
            month[key] = round(float(month[key]), 2)

    def breakdown_rows(breakdown):
        return [
            {
                "name": name,
                "new_business": round(float(values["new_business"]), 2),
                "renewal": round(float(values["renewal"]), 2),
                "total": round(float(values["new_business"] + values["renewal"]), 2),
                "count": values["count"],
            }
            for name, values in sorted(
                breakdown.items(),
                key=lambda item: item[1]["new_business"] + item[1]["renewal"],
                reverse=True,
            )
        ]

    return {
        "fiscal_year": fiscal_year,
        "period": (
            f"December {fiscal_year - 1} - November {fiscal_year} "
            f"(Paid in {fiscal_year})"
        ),
        "summary": {
            "new_business": round(float(new_business_total), 2),
            "renewal": round(float(renewal_total), 2),
            "transaction_commission": round(float(new_business_total + renewal_total), 2),
            "adjustment": 0.0,
            "total": round(float(new_business_total + renewal_total), 2),
            "policy_count": len(rows),
        },
        "monthly": sorted(monthly.values(), key=lambda row: row["month"]),
        "by_line_of_business": breakdown_rows(lob_breakdown),
        "by_company": breakdown_rows(company_breakdown),
    }


def earnings_month_detail(writing_user_id, payment_month):
    year, month = map(int, payment_month.split("-"))
    statement_month = (
        f"{year - 1}-12" if month == 1 else f"{year}-{month - 1:02d}"
    )
    rows = _fiscal_transactions(writing_user_id, {statement_month})
    rows.sort(key=lambda row: (row["client_name"] or "", row["policy_number"] or ""))
    transaction_commission = round(
        float(sum((_amount(row["commission"]) for row in rows), Decimal("0"))),
        2,
    )
    return {
        "month": payment_month,
        "statement_month": statement_month,
        "transactions": rows,
        "adjustments": [],
        "transaction_commission": transaction_commission,
        "adjustment": 0.0,
        "total_commission": transaction_commission,
    }


def book_of_business(writing_user_id, *, active_only=True):
    today = date.today()
    window_start = today - relativedelta(years=1)
    quote_query = models.PolicyRewriteQuote.query.filter(
        models.PolicyRewriteQuote.writing_user_id == writing_user_id,
        models.PolicyRewriteQuote.status == "issued",
        models.PolicyRewriteQuote.start_date <= today,
        models.PolicyRewriteQuote.expiry_date >= (today if active_only else window_start),
    )
    quotes = quote_query.order_by(
        models.PolicyRewriteQuote.insurance_company_id,
        models.PolicyRewriteQuote.line_of_business_id,
        models.PolicyRewriteQuote.policy_number,
    ).all()
    if not quotes:
        return _empty_book(today, writing_user_id)

    quote_ids = [quote.id for quote in quotes]
    successor_rows = db.session.query(
        models.PolicyRewriteQuote.renewal_of_id,
        models.PolicyRewriteQuote.start_date,
    ).filter(
        models.PolicyRewriteQuote.renewal_of_id.in_(quote_ids),
        models.PolicyRewriteQuote.status == "issued",
        models.PolicyRewriteQuote.start_date <= today,
    ).all()
    replaced_quote_ids = {row.renewal_of_id for row in successor_rows}
    cancellations = models.PolicyRewriteCancellation.query.filter(
        models.PolicyRewriteCancellation.quote_id.in_(quote_ids),
        models.PolicyRewriteCancellation.restored_at.is_(None),
        models.PolicyRewriteCancellation.effective_at
        <= datetime.combine(today, time.max, tzinfo=_TORONTO),
    ).all()
    cancelled_quote_ids = {row.quote_id for row in cancellations}
    quotes = [
        quote for quote in quotes
        if quote.id not in replaced_quote_ids
        and (not active_only or quote.id not in cancelled_quote_ids)
    ]
    if not quotes:
        return _empty_book(today, writing_user_id)

    quote_ids = [quote.id for quote in quotes]
    policy_transactions = models.PolicyRewriteTransaction.query.filter(
        models.PolicyRewriteTransaction.quote_id.in_(quote_ids),
        models.PolicyRewriteTransaction.status == "confirmed",
        models.PolicyRewriteTransaction.effective_date <= today,
    ).all()
    lifecycle_transactions = models.PolicyRewriteLifecycleTransaction.query.filter(
        models.PolicyRewriteLifecycleTransaction.quote_id.in_(quote_ids),
        models.PolicyRewriteLifecycleTransaction.status == "confirmed",
        models.PolicyRewriteLifecycleTransaction.effective_date <= today,
    ).all()
    transaction_rows = defaultdict(list)
    for transaction in policy_transactions:
        transaction_rows[transaction.quote_id].append(transaction)
    for transaction in lifecycle_transactions:
        transaction_rows[transaction.quote_id].append(transaction)

    companies = {}
    company_ids = {quote.insurance_company_id for quote in quotes}
    line_ids = {quote.line_of_business_id for quote in quotes}
    company_by_id = {
        row.id: row for row in models.InsuranceCompany.query.filter(
            models.InsuranceCompany.id.in_(company_ids),
        ).all()
    }
    line_by_id = {
        row.id: row for row in models.LineOfBusiness.query.filter(
            models.LineOfBusiness.id.in_(line_ids),
        ).all()
    }
    personal = {"count": 0, "premium": Decimal("0"), "commission": Decimal("0")}
    commercial = {"count": 0, "premium": Decimal("0"), "commission": Decimal("0")}
    for quote in quotes:
        company = company_by_id.get(quote.insurance_company_id)
        lob = line_by_id.get(quote.line_of_business_id)
        company_id = company.id if company else None
        company_name = company.name if company else "Unassigned"
        bucket = companies.setdefault(company_id, {
            "id": company_id,
            "name": company_name,
            "policy_count": 0,
            "total_premium": Decimal("0"),
            "total_commission": Decimal("0"),
            "lines_of_business": {},
        })
        transactions = transaction_rows[quote.id]
        premium = _amount(quote.premium) + sum(
            (
                _amount(row.premium)
                for row in transactions
                if row.transaction_type in ("PCH", "PCH_REV")
            ),
            Decimal("0"),
        )
        commission = sum(
            (_amount(row.agent_amount) for row in transactions),
            Decimal("0"),
        )
        bucket["policy_count"] += 1
        bucket["total_premium"] += premium
        bucket["total_commission"] += commission
        lob_name = lob.name if lob else "Unassigned"
        lob_bucket = bucket["lines_of_business"].setdefault(lob_name, {
            "name": lob_name,
            "policy_count": 0,
            "total_premium": Decimal("0"),
            "total_commission": Decimal("0"),
        })
        lob_bucket["policy_count"] += 1
        lob_bucket["total_premium"] += premium
        lob_bucket["total_commission"] += commission
        segment = lob.business_segment if lob else None
        segment_totals = personal if segment == "personal" else commercial if segment == "commercial" else None
        if segment_totals is not None:
            segment_totals["count"] += 1
            segment_totals["premium"] += premium
            segment_totals["commission"] += commission

    company_rows = []
    for bucket in companies.values():
        bucket["total_premium"] = round(float(bucket["total_premium"]), 2)
        bucket["total_commission"] = round(float(bucket["total_commission"]), 2)
        bucket["lines_of_business"] = sorted(
            (
                {
                    **lob,
                    "total_premium": round(float(lob["total_premium"]), 2),
                    "total_commission": round(float(lob["total_commission"]), 2),
                }
                for lob in bucket["lines_of_business"].values()
            ),
            key=lambda row: row["name"],
        )
        company_rows.append(bucket)
    company_rows.sort(key=lambda row: row["total_premium"], reverse=True)

    agent = db.session.get(models.User, writing_user_id)
    agent_name = _agent_name(agent)
    return {
        "date_range": {"from": window_start.isoformat(), "to": today.isoformat()},
        "agent": {"id": writing_user_id, "name": agent_name},
        "summary": {
            "total_policies": sum(row["policy_count"] for row in company_rows),
            "total_premium": round(
                float(sum((_amount(row["total_premium"]) for row in company_rows), Decimal("0"))),
                2,
            ),
            "total_commission": round(
                float(sum((_amount(row["total_commission"]) for row in company_rows), Decimal("0"))),
                2,
            ),
            "company_count": len(company_rows),
            "personal": {
                key: round(float(value), 2) if key != "count" else value
                for key, value in personal.items()
            },
            "commercial": {
                key: round(float(value), 2) if key != "count" else value
                for key, value in commercial.items()
            },
        },
        "companies": company_rows,
    }


def _empty_book(today, writing_user_id):
    agent = db.session.get(models.User, writing_user_id)
    agent_name = _agent_name(agent)
    return {
        "date_range": {
            "from": (today - relativedelta(years=1)).isoformat(),
            "to": today.isoformat(),
        },
        "agent": {"id": writing_user_id, "name": agent_name},
        "summary": {
            "total_policies": 0,
            "total_premium": 0.0,
            "total_commission": 0.0,
            "company_count": 0,
            "personal": {"count": 0, "premium": 0.0, "commission": 0.0},
            "commercial": {"count": 0, "premium": 0.0, "commission": 0.0},
        },
        "companies": [],
    }
