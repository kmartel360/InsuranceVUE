"""Consolidated rewrite-only dashboard summary for the New Desk view."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

from dateutil.relativedelta import relativedelta
from sqlalchemy import and_, or_
from sqlalchemy.orm import aliased

import models
from app.extensions import db
from app.services.policy import rewrite_analytics as analytics
from app.services.policy import rewrite_lines
from app.services.policy.rewrite_renewal_pipeline_service import (
    RENEWAL_STATUSES,
    list_expiring_terms,
)
from app.services.policy.rewrite_work_queue_service import get_work_queue

_MONTH_NAMES = (
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
)


def _contract_type(line, quote):
    if line is None:
        return None
    try:
        return rewrite_lines.contract_type(line, quote.contract_data)
    except Exception:
        return line.coverage_type


def _payment_month_from_statement(statement_month: str) -> str:
    year, month = map(int, statement_month.split("-"))
    if month == 12:
        return f"{year + 1}-01"
    return f"{year}-{month + 1:02d}"


def _month_label(ym: str) -> str:
    year, month = map(int, ym.split("-"))
    return f"{_MONTH_NAMES[month - 1]} {year}"


def _ytd_payload(writing_user_id: int, today: date):
    year = today.year
    current_month = today.month

    # Payment YTD is Jan..current_month -> statement months are Dec(year-1)..(current_month-1)
    curr_months = [f"{year - 1}-12"] + [
        f"{year}-{m:02d}" for m in range(1, current_month)
    ]
    prev_months = [
        f"{int(ym[:4]) - 1}-{ym[5:]}" for ym in curr_months
    ]
    current_statement = f"{year}-{current_month:02d}"

    stats = analytics.dashboard_month_stats(
        writing_user_id,
        [*curr_months, *prev_months, current_statement],
    )

    def _sum(month_keys):
        nbs_comm = 0.0
        rwl_comm = 0.0
        total_comm = 0.0
        adj = 0.0
        nbs_prem = 0.0
        rwl_prem = 0.0
        total_prem = 0.0
        for key in month_keys:
            row = stats[key]
            nbs_comm += row["newbusinesscommission"]
            rwl_comm += row["renewalcommission"]
            total_comm += row["adjustedcommission"]
            adj += row["adjustment"]
            nbs_prem += row["newbusinesspremium"]
            rwl_prem += row["renewalpremium"]
            total_prem += row["totalpremium"]
        return {
            "new_business_commission": round(nbs_comm, 2),
            "renewal_commission": round(rwl_comm, 2),
            "total_commission": round(total_comm, 2),
            "adjustment": round(adj, 2),
            "new_business_premium": round(nbs_prem, 2),
            "renewal_premium": round(rwl_prem, 2),
            "total_premium": round(total_prem, 2),
        }

    curr_ytd = _sum(curr_months)
    prev_ytd = _sum(prev_months)
    curr_stmt = stats[current_statement]

    next_pay_month_idx = current_month % 12
    next_pay_year = year + (1 if current_month == 12 else 0)
    months_label = "Jan" if current_month == 1 else f"Jan–{_MONTH_NAMES[current_month - 1]}"

    return {
        "current_month": {
            "statement_month": current_statement,
            "new_business_premium": round(curr_stmt["newbusinesspremium"], 2),
            "new_business_commission": round(curr_stmt["newbusinesscommission"], 2),
            "renewal_premium": round(curr_stmt["renewalpremium"], 2),
            "renewal_commission": round(curr_stmt["renewalcommission"], 2),
            "total_premium": round(curr_stmt["totalpremium"], 2),
            "total_commission": round(curr_stmt["totalcommission"], 2),
            "adjustment": round(curr_stmt["adjustment"], 2),
            "adjusted_commission": round(curr_stmt["adjustedcommission"], 2),
        },
        "ytd": {
            **curr_ytd,
            "prev_total_commission": prev_ytd["total_commission"],
            "prev_total_premium": prev_ytd["total_premium"],
            "months_label": months_label,
            "next_payment_label": f"{_MONTH_NAMES[next_pay_month_idx]} {next_pay_year}",
            "next_payment_commission": round(curr_stmt["adjustedcommission"], 2),
            "next_payment_adjustment": round(curr_stmt["adjustment"], 2),
        },
    }


def _retention_90d(writing_user_id: int, today: date):
    window_start = today - timedelta(days=90)
    successor = aliased(models.PolicyRewriteQuote)
    cancellation = aliased(models.PolicyRewriteCancellation)

    rows = (
        db.session.query(
            models.PolicyRewriteQuote.id,
            models.PolicyRewriteQuote.renewal_status,
            db.session.query(successor.id)
            .filter(
                successor.renewal_of_id == models.PolicyRewriteQuote.id,
                successor.status == "issued",
            )
            .exists()
            .label("has_successor"),
        )
        .filter(
            models.PolicyRewriteQuote.status == "issued",
            models.PolicyRewriteQuote.writing_user_id == writing_user_id,
            models.PolicyRewriteQuote.is_historical_stub.is_(False),
            models.PolicyRewriteQuote.expiry_date >= window_start,
            models.PolicyRewriteQuote.expiry_date <= today,
            ~db.session.query(cancellation.id)
            .filter(
                cancellation.quote_id == models.PolicyRewriteQuote.id,
                cancellation.restored_at.is_(None),
            )
            .exists(),
        )
        .all()
    )

    renewed = 0
    lost = 0
    non_renewed = 0
    for _qid, status, has_successor in rows:
        if has_successor or status == "renewed":
            renewed += 1
        elif status == "lost":
            lost += 1
        elif status == "non_renewed":
            non_renewed += 1

    decided = renewed + lost + non_renewed
    rate = round((renewed / decided) * 100, 1) if decided > 0 else None
    return {
        "rate": rate,
        "renewed": renewed,
        "lost": lost,
        "non_renewed": non_renewed,
        "total_decided": decided,
    }


def _renewal_pulse(writing_user_id: int, today: date):
    month_key = f"{today.year}-{today.month:02d}"
    pipeline = list_expiring_terms(writing_user_id, month=month_key, today=today)
    terms = pipeline["terms"]

    statuses = []
    for status in RENEWAL_STATUSES:
        matching = [t for t in terms if t["renewal_status"] == status]
        statuses.append({
            "status": status,
            "count": len(matching),
            "total_premium": round(sum(float(t["premium"] or 0) for t in matching), 2),
        })

    next_month_date = today.replace(day=1) + relativedelta(months=1)
    next_month_key = f"{next_month_date.year}-{next_month_date.month:02d}"
    next_pipeline = list_expiring_terms(writing_user_id, month=next_month_key, today=today)
    next_terms = next_pipeline["terms"]

    return {
        "month": month_key,
        "total_count": len(terms),
        "total_premium": round(sum(float(t["premium"] or 0) for t in terms), 2),
        "at_risk_commission": round(sum(float(t["at_risk_commission"] or 0) for t in terms), 2),
        "statuses": statuses,
        "next_month": {
            "month": next_month_key,
            "label": _month_label(next_month_key),
            "count": len(next_terms),
            "total_premium": round(sum(float(t["premium"] or 0) for t in next_terms), 2),
            "at_risk_commission": round(
                sum(float(t["at_risk_commission"] or 0) for t in next_terms), 2
            ),
        },
        "retention_90d": _retention_90d(writing_user_id, today),
    }


def _work_in_progress(writing_user_id: int, today: date):
    quote_rows = (
        db.session.query(
            models.PolicyRewriteQuote,
            models.Account,
            models.LineOfBusiness,
            models.InsuranceCompany,
        )
        .join(
            models.Account,
            models.PolicyRewriteQuote.client_customer_code == models.Account.customer_code,
        )
        .outerjoin(
            models.LineOfBusiness,
            models.PolicyRewriteQuote.line_of_business_id == models.LineOfBusiness.id,
        )
        .outerjoin(
            models.InsuranceCompany,
            models.PolicyRewriteQuote.insurance_company_id == models.InsuranceCompany.id,
        )
        .filter(
            models.PolicyRewriteQuote.status == "quote",
            models.PolicyRewriteQuote.writing_user_id == writing_user_id,
            models.PolicyRewriteQuote.x_date_dismissed_at.is_(None),
            or_(
                models.Account.is_prospect.is_(False),
                models.Account.lifecycle_status.is_(None),
                models.Account.lifecycle_status.notin_(["won", "lost"]),
            ),
        )
        .order_by(models.PolicyRewriteQuote.updated_at.desc(), models.PolicyRewriteQuote.id.desc())
        .all()
    )

    total_quotes = len(quote_rows)
    total_quoted_premium = round(
        sum(float(q.premium or 0) for q, _, _, _ in quote_rows), 2
    )
    quotes = []
    for quote, account, line, company in quote_rows[:8]:
        created_d = quote.created_at.date() if quote.created_at else today
        quotes.append({
            "id": quote.id,
            "customer_code": account.customer_code,
            "client_name": account.name,
            "is_prospect": bool(account.is_prospect),
            "policy_number": quote.policy_number,
            "line_of_business": line.name if line else None,
            "insurance_company": company.name if company else None,
            "coverage_type": line.coverage_type if line else None,
            "contract_type": _contract_type(line, quote),
            "premium": float(quote.premium) if quote.premium is not None else None,
            "start_date": quote.start_date.isoformat() if quote.start_date else None,
            "days_open": max(0, (today - created_d).days),
        })

    change_rows = (
        db.session.query(
            models.PolicyRewriteChange,
            models.PolicyRewriteQuote,
            models.Account,
            models.LineOfBusiness,
        )
        .join(
            models.PolicyRewriteQuote,
            models.PolicyRewriteChange.quote_id == models.PolicyRewriteQuote.id,
        )
        .join(
            models.Account,
            models.PolicyRewriteQuote.client_customer_code == models.Account.customer_code,
        )
        .outerjoin(
            models.LineOfBusiness,
            models.PolicyRewriteQuote.line_of_business_id == models.LineOfBusiness.id,
        )
        .filter(
            models.PolicyRewriteChange.status == "draft",
            models.PolicyRewriteQuote.writing_user_id == writing_user_id,
        )
        .order_by(models.PolicyRewriteChange.created_at.desc(), models.PolicyRewriteChange.id.desc())
        .all()
    )

    total_draft_changes = len(change_rows)
    draft_changes = []
    for change, quote, account, line in change_rows[:8]:
        created_d = change.created_at.date() if change.created_at else today
        draft_changes.append({
            "id": change.id,
            "quote_id": quote.id,
            "customer_code": account.customer_code,
            "client_name": account.name,
            "policy_number": quote.policy_number,
            "line_of_business": line.name if line else None,
            "coverage_type": line.coverage_type if line else None,
            "contract_type": _contract_type(line, quote),
            "effective_date": change.effective_at.date().isoformat() if change.effective_at else None,
            "premium": float(change.premium) if change.premium is not None else None,
            "days_open": max(0, (today - created_d).days),
        })

    return {
        "total_quotes": total_quotes,
        "total_draft_changes": total_draft_changes,
        "total_quoted_premium": total_quoted_premium,
        "quotes": quotes,
        "draft_changes": draft_changes,
    }


def _commission_watch(writing_user_id: int, today: date):
    """Track reconciliation progress across the 3 most recent prior statement months."""
    first_of_month = today.replace(day=1)
    prior_statement_months = [
        (first_of_month - relativedelta(months=offset)).strftime("%Y-%m")
        for offset in (1, 2, 3)
    ]

    buckets = {
        sm: {
            "statement_month": sm,
            "payment_month": _payment_month_from_statement(sm),
            "statement_label": _month_label(sm),
            "payment_label": _month_label(_payment_month_from_statement(sm)),
            "total_count": 0,
            "reconciled_count": 0,
            "unreconciled_count": 0,
            "total_commission": 0.0,
            "unreconciled_commission": 0.0,
        }
        for sm in prior_statement_months
    }

    for model_cls in (models.PolicyRewriteTransaction, models.PolicyRewriteLifecycleTransaction):
        rows = (
            db.session.query(
                model_cls.statement_month,
                model_cls.reconciled,
                model_cls.agent_amount,
            )
            .join(
                models.PolicyRewriteQuote,
                model_cls.quote_id == models.PolicyRewriteQuote.id,
            )
            .filter(
                models.PolicyRewriteQuote.writing_user_id == writing_user_id,
                model_cls.status == "confirmed",
                model_cls.statement_month.in_(prior_statement_months),
            )
            .all()
        )
        for sm, reconciled, agent_amount in rows:
            b = buckets.get(sm)
            if not b:
                continue
            comm = float(agent_amount or 0)
            b["total_count"] += 1
            b["total_commission"] += comm
            if reconciled:
                b["reconciled_count"] += 1
            else:
                b["unreconciled_count"] += 1
                b["unreconciled_commission"] += comm

    months = []
    for sm in prior_statement_months:
        b = buckets[sm]
        b["total_commission"] = round(b["total_commission"], 2)
        b["unreconciled_commission"] = round(b["unreconciled_commission"], 2)
        months.append(b)

    latest = months[0] if months else None
    return {
        "months": months,
        "latest_unreconciled_count": latest["unreconciled_count"] if latest else 0,
        "latest_unreconciled_commission": latest["unreconciled_commission"] if latest else 0.0,
        "latest_payment_month": latest["payment_month"] if latest else None,
        "latest_payment_label": latest["payment_label"] if latest else None,
        "total_unreconciled_count": sum(m["unreconciled_count"] for m in months),
        "total_unreconciled_commission": round(
            sum(m["unreconciled_commission"] for m in months), 2
        ),
    }


def _recent_activity(writing_user_id: int, today: date):
    cutoff_dt = datetime.combine(today - timedelta(days=30), datetime.min.time())
    cutoff_dt_tz = cutoff_dt.replace(tzinfo=timezone.utc)

    entries = []

    primary_rows = (
        db.session.query(
            models.PolicyRewriteTransaction,
            models.PolicyRewriteQuote,
            models.Account,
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
            models.LineOfBusiness,
            models.PolicyRewriteQuote.line_of_business_id == models.LineOfBusiness.id,
        )
        .filter(
            models.PolicyRewriteQuote.writing_user_id == writing_user_id,
            models.PolicyRewriteQuote.is_historical_stub.is_(False),
            ~and_(
                models.PolicyRewriteQuote.opening_premium_unrecorded.is_(True),
                models.PolicyRewriteTransaction.transaction_type.in_(("NBS", "RWL")),
            ),
            models.PolicyRewriteTransaction.created_at >= cutoff_dt,
        )
        .order_by(models.PolicyRewriteTransaction.created_at.desc())
        .limit(12)
        .all()
    )

    for tx, quote, account, line in primary_rows:
        sort_ts = (
            tx.created_at.replace(tzinfo=timezone.utc)
            if tx.created_at and tx.created_at.tzinfo is None
            else (tx.created_at or cutoff_dt_tz)
        )
        entries.append((
            sort_ts,
            {
                "id": f"primary:{tx.id}",
                "ledger": "primary",
                "transaction_type": tx.transaction_type,
                "status": tx.status,
                "effective_date": tx.effective_date.isoformat(),
                "created_at": sort_ts.isoformat(),
                "premium": float(tx.premium) if tx.premium is not None else None,
                "agent_commission": float(tx.agent_amount) if tx.agent_amount is not None else None,
                "customer_code": account.customer_code,
                "client_name": account.name,
                "policy_number": quote.policy_number,
                "quote_id": quote.id,
                "change_id": tx.change_id,
                "coverage_type": line.coverage_type if line else None,
                "contract_type": _contract_type(line, quote),
                "line_of_business": line.name if line else None,
            },
        ))

    lifecycle_rows = (
        db.session.query(
            models.PolicyRewriteLifecycleTransaction,
            models.PolicyRewriteQuote,
            models.Account,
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
            models.LineOfBusiness,
            models.PolicyRewriteQuote.line_of_business_id == models.LineOfBusiness.id,
        )
        .filter(
            models.PolicyRewriteQuote.writing_user_id == writing_user_id,
            models.PolicyRewriteQuote.is_historical_stub.is_(False),
            models.PolicyRewriteLifecycleTransaction.created_at >= cutoff_dt_tz,
        )
        .order_by(models.PolicyRewriteLifecycleTransaction.created_at.desc())
        .limit(12)
        .all()
    )

    for tx, quote, account, line in lifecycle_rows:
        sort_ts = (
            tx.created_at.replace(tzinfo=timezone.utc)
            if tx.created_at and tx.created_at.tzinfo is None
            else (tx.created_at or cutoff_dt_tz)
        )
        entries.append((
            sort_ts,
            {
                "id": f"lifecycle:{tx.id}",
                "ledger": "lifecycle",
                "transaction_type": tx.transaction_type,
                "status": tx.status,
                "effective_date": tx.effective_date.isoformat(),
                "created_at": sort_ts.isoformat(),
                "premium": float(tx.premium) if tx.premium is not None else None,
                "agent_commission": float(tx.agent_amount) if tx.agent_amount is not None else None,
                "customer_code": account.customer_code,
                "client_name": account.name,
                "policy_number": quote.policy_number,
                "quote_id": quote.id,
                "change_id": None,
                "coverage_type": line.coverage_type if line else None,
                "contract_type": _contract_type(line, quote),
                "line_of_business": line.name if line else None,
            },
        ))

    entries.sort(key=lambda pair: pair[0], reverse=True)
    return [row for _, row in entries[:10]]


def _cross_sell_opportunities(writing_user_id: int, today: date):
    successor = aliased(models.PolicyRewriteQuote)
    cancellation = aliased(models.PolicyRewriteCancellation)

    rows = (
        db.session.query(
            models.PolicyRewriteQuote,
            models.Account,
            models.LineOfBusiness,
        )
        .join(
            models.Account,
            models.PolicyRewriteQuote.client_customer_code == models.Account.customer_code,
        )
        .join(
            models.LineOfBusiness,
            models.PolicyRewriteQuote.line_of_business_id == models.LineOfBusiness.id,
        )
        .filter(
            models.PolicyRewriteQuote.status == "issued",
            models.PolicyRewriteQuote.writing_user_id == writing_user_id,
            models.PolicyRewriteQuote.is_historical_stub.is_(False),
            models.PolicyRewriteQuote.start_date <= today,
            models.PolicyRewriteQuote.expiry_date > today,
            models.Account.is_prospect.is_(False),
            models.Account.active.is_(True),
            ~db.session.query(successor.id)
            .filter(
                successor.renewal_of_id == models.PolicyRewriteQuote.id,
                successor.status == "issued",
                successor.start_date <= today,
            )
            .exists(),
            ~db.session.query(cancellation.id)
            .filter(
                cancellation.quote_id == models.PolicyRewriteQuote.id,
                cancellation.restored_at.is_(None),
            )
            .exists(),
        )
        .all()
    )

    by_client: dict[str, dict] = {}
    for quote, account, line in rows:
        entry = by_client.setdefault(
            account.customer_code,
            {
                "customer_code": account.customer_code,
                "client_name": account.name,
                "coverage_types": set(),
                "policy_count": 0,
                "total_premium": 0.0,
                "next_expiry_date": quote.expiry_date,
            },
        )
        cov = (line.coverage_type or "").lower()
        if cov:
            entry["coverage_types"].add(cov)
        entry["policy_count"] += 1
        entry["total_premium"] += float(quote.premium or 0)
        if quote.expiry_date < entry["next_expiry_date"]:
            entry["next_expiry_date"] = quote.expiry_date

    candidates = []
    for entry in by_client.values():
        covs = entry["coverage_types"]
        has_auto = "auto" in covs
        has_home = "home" in covs
        if has_auto == has_home:
            continue  # already bundled or commercial-only
        candidates.append({
            "customer_code": entry["customer_code"],
            "client_name": entry["client_name"],
            "has_line": "Auto" if has_auto else "Home",
            "missing_line": "Home" if has_auto else "Auto",
            "policy_count": entry["policy_count"],
            "total_premium": round(entry["total_premium"], 2),
            "next_expiry_date": entry["next_expiry_date"].isoformat(),
            "days_to_renewal": (entry["next_expiry_date"] - today).days,
        })

    candidates.sort(key=lambda row: (row["days_to_renewal"], -row["total_premium"]))
    return {
        "total_count": len(candidates),
        "items": candidates[:8],
    }


def _book_breakdown(book: dict):
    lob_totals: dict[str, dict[str, float | int]] = {}
    insurer_rows = []
    for company in book.get("companies", []):
        insurer_rows.append({
            "name": company["name"],
            "policy_count": company["policy_count"],
            "total_premium": round(float(company.get("total_premium") or 0), 2),
        })
        classified_count = 0
        classified_prem = 0.0
        for lob in company.get("lines_of_business", []):
            name = lob["name"]
            entry = lob_totals.setdefault(name, {"policy_count": 0, "total_premium": 0.0})
            entry["policy_count"] = int(entry["policy_count"]) + int(lob["policy_count"])
            entry["total_premium"] = float(entry["total_premium"]) + float(lob.get("total_premium") or 0)
            classified_count += int(lob["policy_count"])
            classified_prem += float(lob.get("total_premium") or 0)
        unassigned = int(company["policy_count"]) - classified_count
        if unassigned > 0:
            entry = lob_totals.setdefault("Unassigned", {"policy_count": 0, "total_premium": 0.0})
            entry["policy_count"] = int(entry["policy_count"]) + unassigned
            entry["total_premium"] = float(entry["total_premium"]) + max(
                0.0, float(company.get("total_premium") or 0) - classified_prem
            )

    by_lob = sorted(
        (
            {
                "name": name,
                "policy_count": int(vals["policy_count"]),
                "total_premium": round(float(vals["total_premium"]), 2),
            }
            for name, vals in lob_totals.items()
        ),
        key=lambda row: (row["policy_count"], row["total_premium"]),
        reverse=True,
    )[:8]

    by_insurer = sorted(
        insurer_rows,
        key=lambda row: (row["policy_count"], row["total_premium"]),
        reverse=True,
    )[:8]

    return {"by_lob": by_lob, "by_insurer": by_insurer}


def dashboard_summary(user, *, today: date | None = None) -> dict:
    """Return all rewrite-only operational and financial data for the New Desk dashboard."""
    today = today or date.today()
    work_queue = get_work_queue(user, limit=25, today=today)
    counts = analytics.policy_counts(user.id)
    book = analytics.book_of_business(user.id, active_only=True)
    earnings_block = _ytd_payload(user.id, today)
    trend = analytics.commission_trend(user.id, 6, today=today)
    renewal_pulse = _renewal_pulse(user.id, today)
    work_in_progress = _work_in_progress(user.id, today)
    commission_watch = _commission_watch(user.id, today)
    recent_activity = _recent_activity(user.id, today)
    cross_sell = _cross_sell_opportunities(user.id, today)

    return {
        "as_of": today.isoformat(),
        "work_queue": work_queue,
        "kpis": {
            "needs_attention": work_queue["counts"]["overdue"],
            "pending_financials": work_queue["counts"]["by_kind"]["pending_financial"],
            "open_activities": work_queue["counts"]["by_kind"]["activity"],
            "renewals_20d": work_queue["counts"]["by_kind"]["renewal"],
            "x_dates": work_queue["counts"]["by_kind"]["x_date"],
            "active_policies": counts["active"],
            "total_policies": counts["total"],
            "active_premium": round(float(book["summary"]["total_premium"]), 2),
            "active_commission": round(float(book["summary"]["total_commission"]), 2),
        },
        "earnings": {
            **earnings_block,
            "trend": trend,
        },
        "renewal_pulse": renewal_pulse,
        "work_in_progress": work_in_progress,
        "commission_watch": commission_watch,
        "recent_activity": recent_activity,
        "cross_sell": cross_sell,
        "book_breakdown": _book_breakdown(book),
    }
