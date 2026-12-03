"""Consolidated rewrite-only dashboard summary for the New Desk view."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

import sqlalchemy as sa
from dateutil.relativedelta import relativedelta
from sqlalchemy import and_, func, or_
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


def _renewal_pulse(writing_user_id: int, today: date, *, terms_by_month: dict[str, list[dict]] | None = None, user=None):
    from app.services.policy.rewrite_renewal_pipeline_service import OPEN_RENEWAL_STATUSES

    month_key = f"{today.year}-{today.month:02d}"
    if terms_by_month is not None:
        terms = terms_by_month.get(month_key, [])
    else:
        terms = list_expiring_terms(writing_user_id, month=month_key, today=today, user=user)["terms"]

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
    if terms_by_month is not None:
        next_terms = terms_by_month.get(next_month_key, [])
    else:
        next_terms = list_expiring_terms(writing_user_id, month=next_month_key, today=today, user=user)["terms"]

    open_terms = [t for t in terms if t["renewal_status"] in OPEN_RENEWAL_STATUSES]
    open_next_terms = [t for t in next_terms if t["renewal_status"] in OPEN_RENEWAL_STATUSES]

    return {
        "month": month_key,
        "total_count": len(terms),
        "total_premium": round(sum(float(t["premium"] or 0) for t in terms), 2),
        "at_risk_commission": round(sum(float(t["at_risk_commission"] or 0) for t in open_terms), 2),
        "statuses": statuses,
        "next_month": {
            "month": next_month_key,
            "label": _month_label(next_month_key),
            "count": len(next_terms),
            "total_premium": round(sum(float(t["premium"] or 0) for t in next_terms), 2),
            "at_risk_commission": round(
                sum(float(t["at_risk_commission"] or 0) for t in open_next_terms), 2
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


def _active_client_policy_rows(writing_user_id: int, today: date):
    """Fetch all active, non-prospect, non-stub issued policies for a broker."""
    successor = aliased(models.PolicyRewriteQuote)
    cancellation = aliased(models.PolicyRewriteCancellation)

    return (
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


def _is_personal_account(account) -> bool:
    return account.customer_type is None or (account.customer_type or "").lower() == "personal"


def _is_personal_line(line) -> bool:
    if line.business_segment is not None:
        return (line.business_segment or "").lower() == "personal"
    return "commercial" not in (line.name or "").lower()


def _cross_sell_and_personal_bundling(active_rows, today: date):
    """Compute Personal Lines Cross-Sell Opportunities + Personal Bundling Health from active rows."""
    personal_clients: dict[str, dict] = {}
    auto_premiums: list[float] = []
    home_premiums: list[float] = []

    for quote, account, line in active_rows:
        if not _is_personal_account(account) or not _is_personal_line(line):
            continue
        entry = personal_clients.setdefault(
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
        prem = float(quote.premium or 0)
        if cov:
            entry["coverage_types"].add(cov)
        if cov == "auto" and prem > 0:
            auto_premiums.append(prem)
        elif cov == "home" and prem > 0:
            home_premiums.append(prem)
        entry["policy_count"] += 1
        entry["total_premium"] += prem
        if quote.expiry_date < entry["next_expiry_date"]:
            entry["next_expiry_date"] = quote.expiry_date

    bundled_count = 0
    auto_only_count = 0
    home_only_count = 0
    other_count = 0
    total_personal_policies = 0
    candidates = []

    for entry in personal_clients.values():
        total_personal_policies += entry["policy_count"]
        covs = entry["coverage_types"]
        has_auto = "auto" in covs
        has_home = "home" in covs
        if has_auto and has_home:
            bundled_count += 1
            continue
        if not has_auto and not has_home:
            other_count += 1
            continue
        if has_auto:
            auto_only_count += 1
        else:
            home_only_count += 1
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
    total_personal = len(personal_clients)
    avg_auto = (sum(auto_premiums) / len(auto_premiums)) if auto_premiums else 0.0
    avg_home = (sum(home_premiums) / len(home_premiums)) if home_premiums else 0.0
    est_opportunity = round(auto_only_count * avg_home + home_only_count * avg_auto, 2)

    cross_sell = {
        "total_count": len(candidates),
        "items": candidates[:8],
    }
    bundling_health = {
        "total_personal_clients": total_personal,
        "bundled_count": bundled_count,
        "auto_only_count": auto_only_count,
        "home_only_count": home_only_count,
        "other_count": other_count,
        "bundled_pct": round((bundled_count / total_personal) * 100, 1) if total_personal else 0.0,
        "policies_per_household": round(total_personal_policies / total_personal, 2) if total_personal else 0.0,
        "mono_line_count": auto_only_count + home_only_count,
        "est_cross_sell_premium": est_opportunity,
    }
    return cross_sell, bundling_health


def _top_accounts(active_rows, today: date):
    """Top active accounts ranked by in-force premium (all, personal, commercial)."""
    by_client: dict[str, dict] = {}
    for quote, account, _line in active_rows:
        seg = "commercial" if (account.customer_type or "").lower() == "commercial" else "personal"
        entry = by_client.setdefault(
            account.customer_code,
            {
                "customer_code": account.customer_code,
                "client_name": account.name,
                "segment": seg,
                "policy_count": 0,
                "total_premium": 0.0,
                "next_expiry_date": quote.expiry_date,
            },
        )
        entry["policy_count"] += 1
        entry["total_premium"] += float(quote.premium or 0)
        if quote.expiry_date < entry["next_expiry_date"]:
            entry["next_expiry_date"] = quote.expiry_date

    def _serialize(rows_list):
        ordered = sorted(
            rows_list,
            key=lambda r: (-r["total_premium"], -r["policy_count"], r["client_name"].lower()),
        )[:6]
        return [
            {
                "customer_code": r["customer_code"],
                "client_name": r["client_name"],
                "segment": r["segment"],
                "policy_count": r["policy_count"],
                "total_premium": round(r["total_premium"], 2),
                "next_expiry_date": r["next_expiry_date"].isoformat(),
                "days_to_renewal": (r["next_expiry_date"] - today).days,
            }
            for r in ordered
        ]

    all_entries = list(by_client.values())
    return {
        "all": _serialize(all_entries),
        "personal": _serialize([r for r in all_entries if r["segment"] == "personal"]),
        "commercial": _serialize([r for r in all_entries if r["segment"] == "commercial"]),
    }


def _book_snapshot(book: dict):
    """Compact Book of Business snapshot with Personal vs Commercial split."""
    s = book["summary"]
    total_policies = int(s.get("total_policies") or 0)
    total_premium = round(float(s.get("total_premium") or 0), 2)
    total_commission = round(float(s.get("total_commission") or 0), 2)
    unique_accounts = int(s.get("unique_accounts") or 0)

    pers = s.get("personal") or {}
    comm = s.get("commercial") or {}
    pers_prem = round(float(pers.get("premium") or 0), 2)
    comm_prem = round(float(comm.get("premium") or 0), 2)
    split_total = pers_prem + comm_prem

    return {
        "total_premium": total_premium,
        "total_commission": total_commission,
        "active_policies": total_policies,
        "active_clients": unique_accounts,
        "company_count": int(s.get("company_count") or 0),
        "avg_premium_per_policy": round(total_premium / total_policies, 2) if total_policies else 0.0,
        "policies_per_client": round(total_policies / unique_accounts, 2) if unique_accounts else 0.0,
        "personal": {
            "count": int(pers.get("count") or 0),
            "premium": pers_prem,
            "commission": round(float(pers.get("commission") or 0), 2),
            "unique_accounts": int(pers.get("unique_accounts") or 0),
            "premium_pct": round((pers_prem / split_total) * 100, 1) if split_total > 0 else 0.0,
        },
        "commercial": {
            "count": int(comm.get("count") or 0),
            "premium": comm_prem,
            "commission": round(float(comm.get("commission") or 0), 2),
            "unique_accounts": int(comm.get("unique_accounts") or 0),
            "premium_pct": round((comm_prem / split_total) * 100, 1) if split_total > 0 else 0.0,
        },
    }


def _renewal_wave(writing_user_id: int, today: date, *, terms_by_month: dict[str, list[dict]] | None = None, user=None):
    """4-month upcoming renewal forecast (current month + next 3 months)."""
    from app.services.policy.rewrite_renewal_pipeline_service import OPEN_RENEWAL_STATUSES

    first_of_month = today.replace(day=1)
    months = []
    for offset in range(4):
        m_date = first_of_month + relativedelta(months=offset)
        m_key = f"{m_date.year}-{m_date.month:02d}"
        if terms_by_month is not None:
            terms = terms_by_month.get(m_key, [])
        else:
            terms = list_expiring_terms(writing_user_id, month=m_key, today=today, user=user)["terms"]
        open_terms = [t for t in terms if t["renewal_status"] in OPEN_RENEWAL_STATUSES]
        months.append({
            "month": m_key,
            "label": _month_label(m_key),
            "count": len(terms),
            "total_premium": round(sum(float(t["premium"] or 0) for t in terms), 2),
            "at_risk_commission": round(
                sum(float(t["at_risk_commission"] or 0) for t in open_terms), 2
            ),
        })

    max_count = max((m["count"] for m in months), default=0)
    for m in months:
        m["is_peak"] = max_count > 0 and m["count"] == max_count

    return {
        "months": months,
        "total_count": sum(m["count"] for m in months),
        "total_premium": round(sum(m["total_premium"] for m in months), 2),
        "total_commission": round(sum(m["at_risk_commission"] for m in months), 2),
    }


def _book_growth(writing_user_id: int, today: date):
    """Policy & premium flow (NBS, RWL, PCH, XLC) over 30d, 90d, and YTD."""
    ytd_start = date(today.year, 1, 1)
    d90_start = today - timedelta(days=90)
    d30_start = today - timedelta(days=30)
    earliest = min(ytd_start, d90_start)

    events: list[tuple[date, str, float]] = []

    primary_rows = (
        db.session.query(
            models.PolicyRewriteTransaction.effective_date,
            models.PolicyRewriteTransaction.transaction_type,
            models.PolicyRewriteTransaction.premium,
        )
        .join(
            models.PolicyRewriteQuote,
            models.PolicyRewriteTransaction.quote_id == models.PolicyRewriteQuote.id,
        )
        .filter(
            models.PolicyRewriteQuote.writing_user_id == writing_user_id,
            models.PolicyRewriteQuote.is_historical_stub.is_(False),
            models.PolicyRewriteTransaction.status == "confirmed",
            models.PolicyRewriteTransaction.effective_date >= earliest,
            models.PolicyRewriteTransaction.effective_date <= today,
            ~and_(
                models.PolicyRewriteQuote.opening_premium_unrecorded.is_(True),
                models.PolicyRewriteTransaction.transaction_type.in_(("NBS", "RWL")),
            ),
        )
        .all()
    )
    for eff, tx_type, prem in primary_rows:
        if eff:
            events.append((eff, (tx_type or "").upper(), float(prem or 0)))

    lifecycle_rows = (
        db.session.query(
            models.PolicyRewriteLifecycleTransaction.effective_date,
            models.PolicyRewriteLifecycleTransaction.transaction_type,
            models.PolicyRewriteLifecycleTransaction.premium,
        )
        .join(
            models.PolicyRewriteQuote,
            models.PolicyRewriteLifecycleTransaction.quote_id == models.PolicyRewriteQuote.id,
        )
        .filter(
            models.PolicyRewriteQuote.writing_user_id == writing_user_id,
            models.PolicyRewriteQuote.is_historical_stub.is_(False),
            models.PolicyRewriteLifecycleTransaction.status == "confirmed",
            models.PolicyRewriteLifecycleTransaction.effective_date >= earliest,
            models.PolicyRewriteLifecycleTransaction.effective_date <= today,
        )
        .all()
    )
    for eff, tx_type, prem in lifecycle_rows:
        if eff:
            events.append((eff, (tx_type or "").upper(), float(prem or 0)))

    def _window(start_d: date):
        nbs_count = rwl_count = pch_count = xlc_count = 0
        nbs_prem = rwl_prem = pch_prem = xlc_prem = 0.0
        for eff, tx_type, prem in events:
            if eff < start_d:
                continue
            if tx_type == "NBS":
                nbs_count += 1
                nbs_prem += prem
            elif tx_type == "RWL":
                rwl_count += 1
                rwl_prem += prem
            elif tx_type == "PCH":
                pch_count += 1
                pch_prem += prem
            elif tx_type == "PCH_REV":
                pch_prem += prem
            elif tx_type == "PCH_VOID":
                pch_count = max(0, pch_count - 1)
                pch_prem += prem
            elif tx_type == "PCH_RESTORE":
                pch_count += 1
                pch_prem += prem
            elif tx_type == "ADJ":
                pch_prem += prem
            elif tx_type == "XLC":
                xlc_count += 1
                xlc_prem += -abs(prem) if prem > 0 else prem
            elif tx_type == "XLC_REV":
                xlc_count = max(0, xlc_count - 1)
                xlc_prem += abs(prem) if prem < 0 else prem
        return {
            "nbs_count": nbs_count,
            "nbs_premium": round(nbs_prem, 2),
            "rwl_count": rwl_count,
            "rwl_premium": round(rwl_prem, 2),
            "pch_count": pch_count,
            "pch_premium": round(pch_prem, 2),
            "xlc_count": xlc_count,
            "xlc_premium": round(xlc_prem, 2),
            "net_policy_change": nbs_count - xlc_count,
            "net_premium_change": round(nbs_prem + pch_prem + xlc_prem, 2),
        }

    return {
        "d30": _window(d30_start),
        "d90": _window(d90_start),
        "ytd": _window(ytd_start),
    }


def _prospect_pipeline(user, today: date):
    """Active prospect counts by stage plus upcoming X-Dates."""
    from app.services.policy.rewrite_prospect_service import upcoming_x_dates

    prospects = (
        db.session.query(models.Account)
        .filter(
            models.Account.is_prospect.is_(True),
            models.Account.active.is_(True),
            models.Account.writing_user_id == user.id,
            or_(
                models.Account.lifecycle_status.is_(None),
                models.Account.lifecycle_status.notin_(["won", "lost"]),
            ),
        )
        .all()
    )

    quoted_codes = {
        row[0]
        for row in db.session.query(models.PolicyRewriteQuote.client_customer_code)
        .filter(
            models.PolicyRewriteQuote.status == "quote",
            models.PolicyRewriteQuote.writing_user_id == user.id,
            models.PolicyRewriteQuote.x_date_dismissed_at.is_(None),
        )
        .distinct()
        .all()
    }

    new_contacted_count = 0
    new_contacted_est = 0.0
    quoted_count = 0
    quoted_est = 0.0
    for acct in prospects:
        est = float(acct.estimated_annual_premium or 0)
        stage = (acct.lifecycle_status or "").lower()
        if stage == "quoted" or acct.customer_code in quoted_codes:
            quoted_count += 1
            quoted_est += est
        else:
            new_contacted_count += 1
            new_contacted_est += est

    xdates_raw = upcoming_x_dates({"days": 45}, user, today=today, writing_user_id=user.id)
    overdue_xdates = sum(1 for row in xdates_raw if row["overdue"])
    upcoming = [
        {
            "quote_id": row["id"],
            "customer_code": row["prospect"]["id"],
            "client_name": row["prospect"]["display_name"],
            "line_of_business": row["line_of_business_name"],
            "insurance_company": row["insurance_company_name"],
            "premium": row["premium"],
            "x_date": row["x_date"],
            "days_remaining": row["days_remaining"],
            "overdue": row["overdue"],
        }
        for row in xdates_raw[:4]
    ]

    return {
        "total_active": len(prospects),
        "new_contacted_count": new_contacted_count,
        "new_contacted_premium": round(new_contacted_est, 2),
        "quoted_count": quoted_count,
        "quoted_premium": round(quoted_est, 2),
        "x_dates_45d_count": len(xdates_raw),
        "x_dates_overdue_count": overdue_xdates,
        "upcoming_x_dates": upcoming,
    }


def _book_hygiene(active_rows, work_queue: dict, commission_watch: dict, today: date, *, writing_user_id: int | None = None, user=None):
    """Actionable broker-desk servicing and data-hygiene counts."""
    if writing_user_id is not None:
        cutoff_14d = today - timedelta(days=14)
        primary_stmt = (
            sa.select(func.count(models.PolicyRewriteTransaction.id))
            .join(
                models.PolicyRewriteQuote,
                models.PolicyRewriteTransaction.quote_id == models.PolicyRewriteQuote.id,
            )
            .join(
                models.Account,
                models.PolicyRewriteQuote.client_customer_code == models.Account.customer_code,
            )
            .where(
                models.Account.writing_user_id == writing_user_id,
                models.PolicyRewriteQuote.status == "issued",
                models.PolicyRewriteQuote.is_historical_stub.is_(False),
                models.PolicyRewriteTransaction.status == "pending",
                models.PolicyRewriteTransaction.effective_date <= cutoff_14d,
                ~sa.and_(
                    models.PolicyRewriteQuote.opening_premium_unrecorded.is_(True),
                    models.PolicyRewriteTransaction.transaction_type.in_(("NBS", "RWL")),
                ),
            )
        )
        lifecycle_stmt = (
            sa.select(func.count(models.PolicyRewriteLifecycleTransaction.id))
            .join(
                models.PolicyRewriteQuote,
                models.PolicyRewriteLifecycleTransaction.quote_id == models.PolicyRewriteQuote.id,
            )
            .join(
                models.Account,
                models.PolicyRewriteQuote.client_customer_code == models.Account.customer_code,
            )
            .where(
                models.Account.writing_user_id == writing_user_id,
                models.PolicyRewriteQuote.status == "issued",
                models.PolicyRewriteQuote.is_historical_stub.is_(False),
                models.PolicyRewriteLifecycleTransaction.status == "pending",
                models.PolicyRewriteLifecycleTransaction.effective_date <= cutoff_14d,
            )
        )
        if user is not None:
            from app.services.auth.rbac import apply_account_visibility

            primary_stmt = apply_account_visibility(primary_stmt, user)
            lifecycle_stmt = apply_account_visibility(lifecycle_stmt, user)
        pending_primary_14d = db.session.execute(primary_stmt).scalar() or 0
        pending_lifecycle_14d = db.session.execute(lifecycle_stmt).scalar() or 0
        pending_14d = int(pending_primary_14d) + int(pending_lifecycle_14d)
    else:
        pending_14d = sum(
            1
            for item in work_queue.get("items", [])
            if item.get("kind") == "pending_financial"
            and int((item.get("meta") or {}).get("days_pending") or 0) >= 14
        )

    cutoff_30d = today + timedelta(days=30)
    uncontacted_renewals_30d = 0
    opening_unrecorded = 0
    for quote, _account, _line in active_rows:
        if quote.is_historical_stub:
            continue
        if quote.opening_premium_unrecorded:
            opening_unrecorded += 1
        if (
            quote.expiry_date is not None
            and quote.expiry_date <= cutoff_30d
            and (quote.renewal_status or "pending") == "pending"
        ):
            uncontacted_renewals_30d += 1

    unreconciled_count = int(commission_watch.get("latest_unreconciled_count") or 0)
    categories_needing_review = sum(
        1
        for count in (
            pending_14d,
            unreconciled_count,
            uncontacted_renewals_30d,
            opening_unrecorded,
        )
        if count > 0
    )

    return {
        "categories_needing_review": categories_needing_review,
        "pending_financials_14d": pending_14d,
        "unreconciled_prior_count": unreconciled_count,
        "unreconciled_prior_commission": float(
            commission_watch.get("latest_unreconciled_commission") or 0.0
        ),
        "latest_payment_month": commission_watch.get("latest_payment_month"),
        "latest_payment_label": commission_watch.get("latest_payment_label"),
        "uncontacted_renewals_30d": uncontacted_renewals_30d,
        "opening_premium_unrecorded": opening_unrecorded,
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
    from app.utils.core.settings_service import app_now

    today = today or app_now().date()
    work_queue = get_work_queue(user, limit=25, today=today)
    counts = analytics.policy_counts(user.id)
    book = analytics.book_of_business(user.id, active_only=True)
    earnings_block = _ytd_payload(user.id, today)
    trend = analytics.commission_trend(user.id, 6, today=today)
    first_of_month = today.replace(day=1)
    four_month_end = first_of_month + relativedelta(months=4)
    four_month_terms = list_expiring_terms(
        user.id,
        today=today,
        user=user,
        range_start_override=first_of_month,
        range_end_override=four_month_end,
    )["terms"]
    terms_by_month: dict[str, list[dict]] = defaultdict(list)
    for term in four_month_terms:
        terms_by_month[term["expiry_date"][:7]].append(term)

    renewal_pulse = _renewal_pulse(user.id, today, terms_by_month=terms_by_month, user=user)
    work_in_progress = _work_in_progress(user.id, today)
    commission_watch = _commission_watch(user.id, today)
    recent_activity = _recent_activity(user.id, today)
    active_rows = _active_client_policy_rows(user.id, today)
    cross_sell, bundling_health = _cross_sell_and_personal_bundling(active_rows, today)
    top_accounts = _top_accounts(active_rows, today)
    book_snapshot = _book_snapshot(book)
    renewal_wave = _renewal_wave(user.id, today, terms_by_month=terms_by_month, user=user)
    book_growth = _book_growth(user.id, today)
    prospect_pipeline = _prospect_pipeline(user, today)
    book_hygiene = _book_hygiene(
        active_rows, work_queue, commission_watch, today, writing_user_id=user.id, user=user
    )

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
        "book_snapshot": book_snapshot,
        "top_accounts": top_accounts,
        "bundling_health": bundling_health,
        "renewal_wave": renewal_wave,
        "book_growth": book_growth,
        "prospect_pipeline": prospect_pipeline,
        "book_hygiene": book_hygiene,
    }
