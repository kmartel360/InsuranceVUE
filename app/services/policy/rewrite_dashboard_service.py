"""Consolidated rewrite-only dashboard summary for the New Desk view."""

from __future__ import annotations

from datetime import date

from app.services.policy import rewrite_analytics as analytics
from app.services.policy.rewrite_renewal_pipeline_service import (
    RENEWAL_STATUSES,
    list_expiring_terms,
)
from app.services.policy.rewrite_work_queue_service import get_work_queue

_MONTH_NAMES = (
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
)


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

    return {
        "month": month_key,
        "total_count": len(terms),
        "total_premium": round(sum(float(t["premium"] or 0) for t in terms), 2),
        "at_risk_commission": round(sum(float(t["at_risk_commission"] or 0) for t in terms), 2),
        "statuses": statuses,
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
        "book_breakdown": _book_breakdown(book),
    }
