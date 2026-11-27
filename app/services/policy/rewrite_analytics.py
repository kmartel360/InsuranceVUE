"""Read-only reporting over rewrite-owned policy and financial ledgers."""

from collections import defaultdict
from datetime import date, datetime, time
from decimal import Decimal
from zoneinfo import ZoneInfo

import sqlalchemy as sa
from dateutil.relativedelta import relativedelta

import models
from app.db import utc_now
from app.extensions import db
from app.services.earnings_reporting import adjustment_totals

from .rewrite_auto_quote_service import opening_transaction_type

LEDGERS = {
    "policy": models.PolicyRewriteTransaction,
    "lifecycle": models.PolicyRewriteLifecycleTransaction,
}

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


def _fiscal_year_for_statement_month(statement_month):
    if not statement_month:
        return None
    try:
        payment_month = _payment_month(statement_month)
        return int(payment_month.split("-")[0])
    except (ValueError, TypeError, AttributeError):
        return None


def _fiscal_year_for_payment_month(payment_month):
    if not payment_month:
        return None
    try:
        return int(str(payment_month).split("-")[0])
    except (ValueError, TypeError, AttributeError):
        return None


def available_fiscal_years(writing_user_id):
    """Return sorted descending fiscal years with confirmed earnings or adjustments.

    December statement months pay out in January of the following year (FY+1),
    so as soon as a confirmed December statement transaction or next-year payment
    adjustment exists, that upcoming fiscal year is included automatically.
    """
    today = datetime.now(_TORONTO).date()
    years = {today.year}
    if today.month == 12:
        years.add(today.year + 1)

    for model in LEDGERS.values():
        stmt_rows = db.session.execute(
            sa.select(model.statement_month)
            .join(
                models.PolicyRewriteQuote,
                model.quote_id == models.PolicyRewriteQuote.id,
            )
            .where(
                models.PolicyRewriteQuote.writing_user_id == writing_user_id,
                models.PolicyRewriteQuote.status == "issued",
                model.status == "confirmed",
                model.statement_month.is_not(None),
            )
            .distinct()
        ).all()
        for (statement_month,) in stmt_rows:
            fy = _fiscal_year_for_statement_month(statement_month)
            if fy is not None:
                years.add(fy)

    adj_rows = db.session.execute(
        sa.select(models.EarningsAdjustment.payment_month)
        .where(
            models.EarningsAdjustment.payment_month.is_not(None),
            models.EarningsAdjustment.user_id == writing_user_id,
        )
        .distinct()
    ).all()
    for (payment_month,) in adj_rows:
        fy = _fiscal_year_for_payment_month(payment_month)
        if fy is not None:
            years.add(fy)

    return sorted(years, reverse=True)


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


def _format_personal_sort_name(people, fallback_name):
    """Format personal account insureds as 'Last, First' (sharing last name when identical)."""
    cleaned = [
        (
            (person.get("first_name") or "").strip(),
            (person.get("last_name") or "").strip(),
        )
        for person in people
        if (person.get("first_name") or "").strip() or (person.get("last_name") or "").strip()
    ]
    if cleaned:
        first0, last0 = cleaned[0]
        if last0:
            if len(cleaned) > 1 and all(last.casefold() == last0.casefold() for _, last in cleaned if last):
                firsts = " & ".join(first for first, _ in cleaned if first)
                return f"{last0}, {firsts}" if firsts else last0
            head = f"{last0}, {first0}" if first0 else last0
            if len(cleaned) > 1:
                others = " & ".join(
                    f"{first} {last}".strip() for first, last in cleaned[1:]
                )
                return f"{head} & {others}" if others else head
            return head
        return first0

    name = (fallback_name or "").strip()
    if not name or "," in name:
        return name
    parts = name.split()
    if len(parts) >= 2:
        return f"{parts[-1]}, {' '.join(parts[:-1])}"
    return name


def _client_sort_name(account, quote, fallback_member=None):
    """Statement-order client label: entity name for commercial, 'Last, First' for personal."""
    account_name = (account.name if account and account.name else "").strip()
    is_commercial = bool(account and (account.customer_type or "").lower() == "commercial")
    named_insureds = [
        row for row in (getattr(quote, "named_insureds", None) or []) if isinstance(row, dict)
    ]

    if is_commercial:
        entity_name = next(
            ((row.get("company_name") or "").strip() for row in named_insureds if (row.get("company_name") or "").strip()),
            "",
        )
        if not entity_name and fallback_member and fallback_member.company_name:
            entity_name = fallback_member.company_name.strip()
        return entity_name or account_name

    # Personal account: prefer structured first/last from named_insureds, else primary member, else parse account.name
    people = [
        row for row in named_insureds
        if (row.get("first_name") or "").strip() or (row.get("last_name") or "").strip()
    ]
    if not people and fallback_member is not None:
        if fallback_member.company_name and not (fallback_member.first_name or fallback_member.last_name):
            return fallback_member.company_name.strip()
        people = [{"first_name": fallback_member.first_name, "last_name": fallback_member.last_name}]

    return _format_personal_sort_name(people, account_name)


def _primary_members_by_account(customer_codes):
    codes = {code for code in customer_codes if code}
    if not codes:
        return {}
    links = db.session.execute(
        sa.select(models.AccountMemberLink, models.AccountMember)
        .join(models.AccountMember, models.AccountMemberLink.member_id == models.AccountMember.id)
        .where(
            models.AccountMemberLink.customer_code.in_(codes),
            models.AccountMemberLink.end_date.is_(None),
            models.AccountMemberLink.member_type.in_(["entity", "insured"]),
        )
        .order_by(
            models.AccountMemberLink.is_primary.desc(),
            models.AccountMemberLink.id.asc(),
        )
    ).all()
    by_code = {}
    for link, member in links:
        # Prefer entity for commercial, or first primary insured
        existing = by_code.get(link.customer_code)
        if existing is None or (link.member_type == "entity" and not existing.company_name):
            by_code[link.customer_code] = member
    return by_code


def _earning_row(transaction, quote, account, company, lob, ledger, fallback_member=None):
    is_renewal = (
        transaction.transaction_type == "RWL"
        or opening_transaction_type(quote) == "RWL"
    )
    commission = transaction.agent_amount
    sort_name = _client_sort_name(account, quote, fallback_member=fallback_member)
    return {
        "id": transaction.id,
        "ledger": ledger,
        "policy_number": quote.policy_number,
        "client_customer_code": quote.client_customer_code,
        "client_name": account.name if account else None,
        "client_sort_name": sort_name or (account.name if account else None),
        "company_name": company.name if company else "Unassigned",
        "lob_name": lob.name if lob else "Unassigned",
        "transaction_type": transaction.transaction_type,
        "is_renewal": is_renewal,
        "effective_date": transaction.effective_date.isoformat(),
        "statement_month": transaction.statement_month,
        "premium": _money(transaction.premium),
        "commission_rate": _company_rate(transaction.agreement_snapshot),
        "gross_commission": _money(transaction.gross_commission),
        "commission": _money(commission),
        **reconciliation_state(transaction),
    }


def reconciliation_state(transaction):
    reconciler = transaction.reconciled_by_rel
    return {
        "reconciled": bool(transaction.reconciled),
        "reconciled_at": (
            transaction.reconciled_at.isoformat() if transaction.reconciled_at else None
        ),
        "reconciled_by": reconciler.email if reconciler else None,
    }


class RewriteReconciliationError(Exception):
    def __init__(self, message, status_code):
        super().__init__(message)
        self.status_code = status_code


def set_reconciled(writing_user_id, ledger, transaction_id, reconciled, actor_id):
    """Toggle the manual statement checkmark on a confirmed rewrite ledger row."""
    model = LEDGERS[ledger]
    transaction = db.session.execute(
        sa.select(model)
        .join(
            models.PolicyRewriteQuote,
            model.quote_id == models.PolicyRewriteQuote.id,
        )
        .where(
            model.id == transaction_id,
            models.PolicyRewriteQuote.writing_user_id == writing_user_id,
        )
        .with_for_update(of=model)
    ).scalar_one_or_none()
    if transaction is None:
        raise RewriteReconciliationError("Transaction not found.", 404)
    if transaction.status != "confirmed":
        raise RewriteReconciliationError(
            "Only confirmed transactions can be reconciled.", 409,
        )
    before = reconciliation_state(transaction)
    transaction.reconciled = reconciled
    transaction.reconciled_at = utc_now() if reconciled else None
    transaction.reconciled_by = actor_id if reconciled else None
    db.session.flush()
    db.session.refresh(transaction)
    return transaction, before


def _fiscal_transactions(writing_user_id, statement_months):
    policy_rows = db.session.execute(
        sa.select(
            models.PolicyRewriteTransaction,
            models.PolicyRewriteQuote,
            models.Account,
            models.InsuranceCompany,
            models.LineOfBusiness,
        )
        .join(
            models.PolicyRewriteQuote,
            models.PolicyRewriteTransaction.quote_id == models.PolicyRewriteQuote.id,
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
            models.PolicyRewriteQuote.writing_user_id == writing_user_id,
            models.PolicyRewriteQuote.status == "issued",
            models.PolicyRewriteTransaction.status == "confirmed",
            models.PolicyRewriteTransaction.statement_month.in_(statement_months),
        )
    ).all()

    lifecycle_rows = db.session.execute(
        sa.select(
            models.PolicyRewriteLifecycleTransaction,
            models.PolicyRewriteQuote,
            models.Account,
            models.InsuranceCompany,
            models.LineOfBusiness,
        )
        .join(
            models.PolicyRewriteQuote,
            models.PolicyRewriteLifecycleTransaction.quote_id == models.PolicyRewriteQuote.id,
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
            models.PolicyRewriteQuote.writing_user_id == writing_user_id,
            models.PolicyRewriteQuote.status == "issued",
            models.PolicyRewriteLifecycleTransaction.status == "confirmed",
            models.PolicyRewriteLifecycleTransaction.statement_month.in_(statement_months),
        )
    ).all()

    missing_member_codes = {
        quote.client_customer_code
        for _, quote, _, _, _ in (*policy_rows, *lifecycle_rows)
        if not (getattr(quote, "named_insureds", None) or [])
    }
    fallback_members = _primary_members_by_account(missing_member_codes)

    rows = [
        _earning_row(
            transaction,
            quote,
            account,
            company,
            lob,
            "policy",
            fallback_member=fallback_members.get(quote.client_customer_code),
        )
        for transaction, quote, account, company, lob in policy_rows
    ]
    rows.extend(
        _earning_row(
            transaction,
            quote,
            account,
            company,
            lob,
            "lifecycle",
            fallback_member=fallback_members.get(quote.client_customer_code),
        )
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

    adjustments = adjustment_totals(
        [f"{fiscal_year}-{month:02d}" for month in range(1, 13)]
    )
    adjustment_total = sum(adjustments.values(), Decimal("0"))
    for payment_month, amount in adjustments.items():
        month = monthly.setdefault(payment_month, {
            "month": payment_month,
            "new_business": Decimal("0"),
            "renewal": Decimal("0"),
            "total": Decimal("0"),
            "policy_count": 0,
        })
        month["total"] += amount
        month["adjustment"] = round(float(amount), 2)

    for month in monthly.values():
        month.setdefault("adjustment", 0.0)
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
        "available_fiscal_years": available_fiscal_years(writing_user_id),
        "period": (
            f"December {fiscal_year - 1} - November {fiscal_year} "
            f"(Paid in {fiscal_year})"
        ),
        "summary": {
            "new_business": round(float(new_business_total), 2),
            "renewal": round(float(renewal_total), 2),
            "transaction_commission": round(float(new_business_total + renewal_total), 2),
            "adjustment": round(float(adjustment_total), 2),
            "total": round(float(new_business_total + renewal_total + adjustment_total), 2),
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
    rows.sort(
        key=lambda row: (
            (row.get("client_sort_name") or row.get("client_name") or "").casefold(),
            (row["policy_number"] or "").casefold(),
        )
    )
    transaction_commission = sum((_amount(row["commission"]) for row in rows), Decimal("0"))
    adjustments = db.session.execute(
        sa.select(models.EarningsAdjustment)
        .where(models.EarningsAdjustment.payment_month == payment_month)
        .order_by(models.EarningsAdjustment.id)
    ).scalars().all()
    adjustment = sum((_amount(row.amount) for row in adjustments), Decimal("0"))
    return {
        "month": payment_month,
        "statement_month": statement_month,
        "transactions": rows,
        "adjustments": [
            {"id": row.id, "amount": _money(row.amount), "description": row.description}
            for row in adjustments
        ],
        "transaction_commission": round(float(transaction_commission), 2),
        "adjustment": round(float(adjustment), 2),
        "total_commission": round(float(transaction_commission + adjustment), 2),
    }


def dashboard_month_stats(writing_user_id, statement_months):
    """Per-statement-month totals for the dashboard, from the Earnings ledgers.

    Premium counts only opening (NBS/RWL) transactions; adjustments are the
    manual Earnings adjustments of the matching payment month.
    """
    rows = _fiscal_transactions(writing_user_id, set(statement_months))
    adjustments = adjustment_totals([_payment_month(month) for month in statement_months])
    totals = {
        month: {
            "new_business_premium": Decimal("0"),
            "new_business_commission": Decimal("0"),
            "renewal_premium": Decimal("0"),
            "renewal_commission": Decimal("0"),
        }
        for month in statement_months
    }
    for row in rows:
        bucket = totals[row["statement_month"]]
        prefix = "renewal" if row["is_renewal"] else "new_business"
        bucket[f"{prefix}_commission"] += _amount(row["commission"])
        if row["transaction_type"] in ("NBS", "RWL"):
            bucket[f"{prefix}_premium"] += _amount(row["premium"])

    result = {}
    for month, bucket in totals.items():
        commission = bucket["new_business_commission"] + bucket["renewal_commission"]
        adjustment = adjustments.get(_payment_month(month), Decimal("0"))
        result[month] = {
            "period": month,
            "newbusinesspremium": _money(bucket["new_business_premium"]),
            "newbusinesscommission": _money(bucket["new_business_commission"]),
            "renewalpremium": _money(bucket["renewal_premium"]),
            "renewalcommission": _money(bucket["renewal_commission"]),
            "totalpremium": _money(bucket["new_business_premium"] + bucket["renewal_premium"]),
            "totalcommission": _money(commission),
            "adjustment": _money(adjustment),
            "adjustedcommission": _money(commission + adjustment),
        }
    return result


def commission_trend(writing_user_id, months, *, today=None):
    """Agent commission by statement month for the trailing ``months`` months."""
    month_start = (today or date.today()).replace(day=1)
    statement_months = [
        (month_start - relativedelta(months=months - 1 - offset)).strftime("%Y-%m")
        for offset in range(months)
    ]
    totals = defaultdict(lambda: Decimal("0"))
    for row in _fiscal_transactions(writing_user_id, set(statement_months)):
        totals[row["statement_month"]] += _amount(row["commission"])
    return [
        {
            "month": month,
            "label": datetime.strptime(month, "%Y-%m").strftime("%b"),
            "commission": _money(totals[month]),
        }
        for month in statement_months
    ]


def policy_counts(writing_user_id):
    """Issued rewrite terms and those in force today (Book of Business rules)."""
    total = int(
        db.session.execute(
            sa.select(sa.func.count())
            .select_from(models.PolicyRewriteQuote)
            .where(
                models.PolicyRewriteQuote.writing_user_id == writing_user_id,
                models.PolicyRewriteQuote.status == "issued",
            )
        ).scalar_one()
    )
    active = len(_in_force_quotes(writing_user_id, date.today(), active_only=True))
    return {"total": total, "active": active}


def _in_force_quotes(writing_user_id, today, *, active_only):
    window_start = today - relativedelta(years=1)
    quotes = db.session.execute(
        sa.select(models.PolicyRewriteQuote)
        .where(
            models.PolicyRewriteQuote.writing_user_id == writing_user_id,
            models.PolicyRewriteQuote.status == "issued",
            models.PolicyRewriteQuote.start_date <= today,
            models.PolicyRewriteQuote.expiry_date >= (today if active_only else window_start),
        )
        .order_by(
            models.PolicyRewriteQuote.insurance_company_id,
            models.PolicyRewriteQuote.line_of_business_id,
            models.PolicyRewriteQuote.policy_number,
        )
    ).scalars().all()
    if not quotes:
        return []

    quote_ids = [quote.id for quote in quotes]
    successor_rows = db.session.execute(
        sa.select(models.PolicyRewriteQuote.renewal_of_id).where(
            models.PolicyRewriteQuote.renewal_of_id.in_(quote_ids),
            models.PolicyRewriteQuote.status == "issued",
            models.PolicyRewriteQuote.start_date <= today,
        )
    ).all()
    replaced_quote_ids = {row.renewal_of_id for row in successor_rows}
    cancellations = db.session.execute(
        sa.select(models.PolicyRewriteCancellation).where(
            models.PolicyRewriteCancellation.quote_id.in_(quote_ids),
            models.PolicyRewriteCancellation.restored_at.is_(None),
            models.PolicyRewriteCancellation.effective_at
            <= datetime.combine(today, time.max, tzinfo=_TORONTO),
        )
    ).scalars().all()
    cancelled_quote_ids = {row.quote_id for row in cancellations}
    return [
        quote for quote in quotes
        if quote.id not in replaced_quote_ids
        and (not active_only or quote.id not in cancelled_quote_ids)
    ]


def book_of_business(writing_user_id, *, active_only=True):
    today = date.today()
    window_start = today - relativedelta(years=1)
    quotes = _in_force_quotes(writing_user_id, today, active_only=active_only)
    if not quotes:
        return _empty_book(today, writing_user_id)

    quote_ids = [quote.id for quote in quotes]
    policy_transactions = db.session.execute(
        sa.select(models.PolicyRewriteTransaction).where(
            models.PolicyRewriteTransaction.quote_id.in_(quote_ids),
            models.PolicyRewriteTransaction.status == "confirmed",
            models.PolicyRewriteTransaction.effective_date <= today,
        )
    ).scalars().all()
    lifecycle_transactions = db.session.execute(
        sa.select(models.PolicyRewriteLifecycleTransaction).where(
            models.PolicyRewriteLifecycleTransaction.quote_id.in_(quote_ids),
            models.PolicyRewriteLifecycleTransaction.status == "confirmed",
            models.PolicyRewriteLifecycleTransaction.effective_date <= today,
        )
    ).scalars().all()
    transaction_rows = defaultdict(list)
    for transaction in policy_transactions:
        transaction_rows[transaction.quote_id].append(transaction)
    for transaction in lifecycle_transactions:
        transaction_rows[transaction.quote_id].append(transaction)

    companies = {}
    company_ids = {quote.insurance_company_id for quote in quotes}
    line_ids = {quote.line_of_business_id for quote in quotes}
    company_by_id = {
        row.id: row
        for row in db.session.execute(
            sa.select(models.InsuranceCompany).where(models.InsuranceCompany.id.in_(company_ids))
        )
        .scalars()
        .all()
    }
    line_by_id = {
        row.id: row
        for row in db.session.execute(
            sa.select(models.LineOfBusiness).where(models.LineOfBusiness.id.in_(line_ids))
        )
        .scalars()
        .all()
    }
    personal = {"count": 0, "premium": Decimal("0"), "commission": Decimal("0")}
    commercial = {"count": 0, "premium": Decimal("0"), "commission": Decimal("0")}
    all_accounts: set[str] = set()
    personal_accounts: set[str] = set()
    commercial_accounts: set[str] = set()
    renewal_exposure = {
        "days_0_30": {"policy_count": 0, "premium": Decimal("0")},
        "days_31_60": {"policy_count": 0, "premium": Decimal("0")},
        "days_61_90": {"policy_count": 0, "premium": Decimal("0")},
    }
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
        segment = lob.business_segment if lob else None
        lob_bucket = bucket["lines_of_business"].setdefault(lob_name, {
            "name": lob_name,
            "business_segment": segment,
            "policy_count": 0,
            "total_premium": Decimal("0"),
            "total_commission": Decimal("0"),
        })
        lob_bucket["policy_count"] += 1
        lob_bucket["total_premium"] += premium
        lob_bucket["total_commission"] += commission
        if quote.client_customer_code:
            all_accounts.add(quote.client_customer_code)
        segment_totals = personal if segment == "personal" else commercial if segment == "commercial" else None
        if segment_totals is not None:
            segment_totals["count"] += 1
            segment_totals["premium"] += premium
            segment_totals["commission"] += commission
            if quote.client_customer_code:
                if segment == "personal":
                    personal_accounts.add(quote.client_customer_code)
                else:
                    commercial_accounts.add(quote.client_customer_code)
        if quote.expiry_date is not None:
            days_until_expiry = (quote.expiry_date - today).days
            if 0 <= days_until_expiry <= 30:
                renewal_exposure["days_0_30"]["policy_count"] += 1
                renewal_exposure["days_0_30"]["premium"] += premium
            elif 31 <= days_until_expiry <= 60:
                renewal_exposure["days_31_60"]["policy_count"] += 1
                renewal_exposure["days_31_60"]["premium"] += premium
            elif 61 <= days_until_expiry <= 90:
                renewal_exposure["days_61_90"]["policy_count"] += 1
                renewal_exposure["days_61_90"]["premium"] += premium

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
            "unique_accounts": len(all_accounts),
            "personal": {
                **{
                    key: round(float(value), 2) if key != "count" else value
                    for key, value in personal.items()
                },
                "unique_accounts": len(personal_accounts),
            },
            "commercial": {
                **{
                    key: round(float(value), 2) if key != "count" else value
                    for key, value in commercial.items()
                },
                "unique_accounts": len(commercial_accounts),
            },
        },
        "renewal_exposure": {
            window: {
                "policy_count": stats["policy_count"],
                "premium": round(float(stats["premium"]), 2),
            }
            for window, stats in renewal_exposure.items()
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
            "unique_accounts": 0,
            "personal": {"count": 0, "premium": 0.0, "commission": 0.0, "unique_accounts": 0},
            "commercial": {"count": 0, "premium": 0.0, "commission": 0.0, "unique_accounts": 0},
        },
        "renewal_exposure": {
            "days_0_30": {"policy_count": 0, "premium": 0.0},
            "days_31_60": {"policy_count": 0, "premium": 0.0},
            "days_61_90": {"policy_count": 0, "premium": 0.0},
        },
        "companies": [],
    }
