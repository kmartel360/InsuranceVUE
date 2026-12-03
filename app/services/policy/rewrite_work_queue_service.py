"""Read-through rewrite work queue aggregating user-scoped actionable items."""

from datetime import date, timedelta

import sqlalchemy as sa
from sqlalchemy import and_, or_

import models
from app.extensions import db
from app.services.auth.permissions import user_has_permission
from app.services.auth.rbac import apply_account_visibility, apply_activity_visibility
from app.services.policy import rewrite_lines
from app.services.policy.rewrite_prospect_service import effective_x_date, effective_x_date_expr
from app.services.policy.rewrite_renewal_pipeline_service import list_expiring_terms
from app.utils.core.settings_service import app_now

WORK_QUEUE_KINDS = ("pending_financial", "activity", "renewal", "x_date")

_URGENCY_RANK = {"overdue": 0, "due_soon": 1, "open": 2}
_KIND_RANK = {
    "pending_financial": 0,
    "renewal": 1,
    "activity": 2,
    "x_date": 3,
}

_TX_LABELS = {
    "NBS": "New Business",
    "RWL": "Renewal",
    "PCH": "Policy Change",
    "PCH_REV": "Change Reversal",
    "XLC": "Cancellation",
    "XLC_REV": "Cancellation Withdrawal",
    "PCH_VOID": "Change Void",
    "PCH_RESTORE": "Change Restoration",
    "ADJ": "Adjustment",
}

_OPEN_RENEWAL_STATUSES = ("pending", "contacted", "quoted")


def _subtitle(parts):
    return " · ".join(part for part in parts if part)


def _contract_type(line, quote):
    if line is None:
        return None
    try:
        return rewrite_lines.contract_type(line, quote.contract_data)
    except Exception:
        return line.coverage_type


def _pending_financial_items(user, today, pending_overdue_days):
    items = []

    primary_stmt = (
        sa.select(
            models.PolicyRewriteTransaction,
            models.PolicyRewriteQuote,
            models.Account,
            models.LineOfBusiness,
            models.InsuranceCompany,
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
        .outerjoin(
            models.InsuranceCompany,
            models.PolicyRewriteQuote.insurance_company_id == models.InsuranceCompany.id,
        )
        .where(
            models.PolicyRewriteTransaction.status == "pending",
            models.PolicyRewriteQuote.status == "issued",
            models.Account.writing_user_id == user.id,
            models.PolicyRewriteQuote.is_historical_stub.is_(False),
            ~and_(
                models.PolicyRewriteQuote.opening_premium_unrecorded.is_(True),
                models.PolicyRewriteTransaction.transaction_type.in_(("NBS", "RWL")),
            ),
        )
    )
    primary_rows = db.session.execute(apply_account_visibility(primary_stmt, user)).all()

    for tx, quote, account, line, company in primary_rows:
        days_pending = (today - tx.effective_date).days
        if days_pending >= pending_overdue_days:
            urgency = "overdue"
        elif days_pending >= 0:
            urgency = "due_soon"
        else:
            urgency = "open"
        tx_label = _TX_LABELS.get(tx.transaction_type, tx.transaction_type)
        items.append({
            "id": f"pending_financial:primary:{tx.id}",
            "kind": "pending_financial",
            "urgency": urgency,
            "due_date": tx.effective_date.isoformat(),
            "days_delta": (tx.effective_date - today).days,
            "title": f"{tx_label} ({tx.transaction_type}) — Financials Pending",
            "subtitle": _subtitle([
                quote.policy_number or f"Policy #{quote.id}",
                line.name if line else None,
                company.name if company else None,
            ]),
            "customer_code": account.customer_code,
            "client_name": account.name,
            "policy_number": quote.policy_number,
            "quote_id": quote.id,
            "coverage_type": line.coverage_type if line else None,
            "contract_type": _contract_type(line, quote),
            "meta": {
                "ledger": "primary",
                "transaction_id": tx.id,
                "transaction_type": tx.transaction_type,
                "effective_date": tx.effective_date.isoformat(),
                "premium": float(tx.premium) if tx.premium is not None else None,
                "change_id": tx.change_id,
                "cancellation_id": None,
                "days_pending": days_pending,
            },
        })

    lifecycle_stmt = (
        sa.select(
            models.PolicyRewriteLifecycleTransaction,
            models.PolicyRewriteQuote,
            models.Account,
            models.LineOfBusiness,
            models.InsuranceCompany,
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
        .outerjoin(
            models.InsuranceCompany,
            models.PolicyRewriteQuote.insurance_company_id == models.InsuranceCompany.id,
        )
        .where(
            models.PolicyRewriteLifecycleTransaction.status == "pending",
            models.PolicyRewriteQuote.status == "issued",
            models.Account.writing_user_id == user.id,
            models.PolicyRewriteQuote.is_historical_stub.is_(False),
        )
    )
    lifecycle_rows = db.session.execute(apply_account_visibility(lifecycle_stmt, user)).all()

    for tx, quote, account, line, company in lifecycle_rows:
        days_pending = (today - tx.effective_date).days
        if days_pending >= pending_overdue_days:
            urgency = "overdue"
        elif days_pending >= 0:
            urgency = "due_soon"
        else:
            urgency = "open"
        tx_label = _TX_LABELS.get(tx.transaction_type, tx.transaction_type)
        items.append({
            "id": f"pending_financial:lifecycle:{tx.id}",
            "kind": "pending_financial",
            "urgency": urgency,
            "due_date": tx.effective_date.isoformat(),
            "days_delta": (tx.effective_date - today).days,
            "title": f"{tx_label} ({tx.transaction_type}) — Financials Pending",
            "subtitle": _subtitle([
                quote.policy_number or f"Policy #{quote.id}",
                line.name if line else None,
                company.name if company else None,
            ]),
            "customer_code": account.customer_code,
            "client_name": account.name,
            "policy_number": quote.policy_number,
            "quote_id": quote.id,
            "coverage_type": line.coverage_type if line else None,
            "contract_type": _contract_type(line, quote),
            "meta": {
                "ledger": "lifecycle",
                "transaction_id": tx.id,
                "transaction_type": tx.transaction_type,
                "effective_date": tx.effective_date.isoformat(),
                "premium": float(tx.premium) if tx.premium is not None else None,
                "change_id": None,
                "cancellation_id": tx.cancellation_id,
                "days_pending": days_pending,
            },
        })

    return items


def _activity_items(user, today):
    stmt = sa.select(models.ClientActivity)
    stmt = apply_activity_visibility(stmt, user)
    stmt = stmt.add_columns(models.Account).where(
        models.ClientActivity.status == "open",
        or_(
            models.ClientActivity.assigned_to_user_id == user.id,
            and_(
                models.ClientActivity.assigned_to_user_id.is_(None),
                or_(
                    models.ClientActivity.created_by_user_id == user.id,
                    and_(
                        models.ClientActivity.created_by_user_id.is_(None),
                        models.Account.writing_user_id == user.id,
                    ),
                ),
            ),
        ),
    )

    items = []
    for activity, account in db.session.execute(stmt).all():
        follow_up = activity.follow_up_date
        if follow_up is None:
            days_delta = None
            urgency = "open"
        else:
            days_delta = (follow_up - today).days
            if days_delta < 0:
                urgency = "overdue"
            elif days_delta <= 7:
                urgency = "due_soon"
            else:
                urgency = "open"

        items.append({
            "id": f"activity:{activity.id}",
            "kind": "activity",
            "urgency": urgency,
            "due_date": follow_up.isoformat() if follow_up else None,
            "days_delta": days_delta,
            "title": activity.title,
            "subtitle": _subtitle([
                activity.activity_type.replace("_", " ").title() if activity.activity_type else None,
                f"Priority: {activity.priority.title()}" if activity.priority else None,
            ]),
            "customer_code": account.customer_code if account else None,
            "client_name": account.name if account else None,
            "policy_number": None,
            "quote_id": None,
            "coverage_type": None,
            "contract_type": None,
            "meta": {
                "activity_id": activity.id,
                "activity_type": activity.activity_type,
                "priority": activity.priority,
                "status": activity.status,
                "follow_up_date": follow_up.isoformat() if follow_up else None,
                "description": activity.description,
                "unscheduled": follow_up is None,
                "google_event_id": activity.google_event_id,
            },
        })

    return items


def _renewal_items(user, today, renewal_days, *, overdue_lookback_days=30):
    # Inclusive window: [today - overdue_lookback_days, today + renewal_days]
    # Surface unrenewed past-expiry policies as overdue for 30 days (E&O safety net).
    pipeline_data = list_expiring_terms(
        user.id,
        window=renewal_days + 1,
        today=today,
        user=user,
        lookback_days=overdue_lookback_days,
    )
    open_terms = [
        row for row in pipeline_data["terms"]
        if row.get("renewal_status") in _OPEN_RENEWAL_STATUSES
    ]
    if not open_terms:
        return []

    items = []
    for row in open_terms:
        expiry = date.fromisoformat(row["expiry_date"])
        days_delta = (expiry - today).days
        if days_delta < 0 or (days_delta <= 7 and row["renewal_status"] == "pending"):
            urgency = "overdue"
        else:
            urgency = "due_soon"

        policy_label = row["policy_number"] or f"Policy #{row['id']}"
        items.append({
            "id": f"renewal:{row['id']}",
            "kind": "renewal",
            "urgency": urgency,
            "due_date": row["expiry_date"],
            "days_delta": days_delta,
            "title": f"Renewal — {policy_label}",
            "subtitle": _subtitle([
                row.get("line_of_business"),
                row.get("insurance_company"),
            ]),
            "customer_code": row["customer_code"],
            "client_name": row.get("client_name") or row["customer_code"],
            "policy_number": row.get("policy_number"),
            "quote_id": row["id"],
            "coverage_type": row.get("coverage_type"),
            "contract_type": row.get("contract_type") or row.get("coverage_type"),
            "meta": {
                "quote_id": row["id"],
                "version": row["version"],
                "renewal_status": row["renewal_status"],
                "expiry_date": row["expiry_date"],
                "line_of_business": row.get("line_of_business"),
                "insurance_company": row.get("insurance_company"),
                "premium": row.get("premium"),
                "at_risk_commission": row.get("at_risk_commission"),
            },
        })

    return items


def _x_date_items(user, today, x_date_days):
    x_date_col = effective_x_date_expr()
    stmt = (
        sa.select(
            models.PolicyRewriteQuote,
            models.LineOfBusiness,
            models.Account,
        )
        .join(
            models.LineOfBusiness,
            models.PolicyRewriteQuote.line_of_business_id == models.LineOfBusiness.id,
        )
        .join(
            models.Account,
            models.PolicyRewriteQuote.client_customer_code == models.Account.customer_code,
        )
        .where(
            models.PolicyRewriteQuote.status == "quote",
            models.Account.active.is_(True),
            models.Account.writing_user_id == user.id,
            models.PolicyRewriteQuote.x_date_dismissed_at.is_(None),
            models.Account.is_prospect.is_(True),
            x_date_col >= today - timedelta(days=14),
            x_date_col <= today + timedelta(days=x_date_days),
            or_(
                models.Account.lifecycle_status.is_(None),
                models.Account.lifecycle_status.notin_(["won", "lost"]),
            ),
        )
    )
    stmt = apply_account_visibility(stmt, user)

    items = []
    for quote, line, account in db.session.execute(stmt).all():
        active_date = effective_x_date(quote)
        days_remaining = (active_date - today).days
        if days_remaining < 0:
            urgency = "overdue"
        elif days_remaining <= 14:
            urgency = "due_soon"
        else:
            urgency = "open"

        company_name = (quote.commission_basis or {}).get("company", {}).get("name")
        lob_name = (quote.commission_basis or {}).get("line_of_business", {}).get("name") or line.name
        items.append({
            "id": f"x_date:{quote.id}",
            "kind": "x_date",
            "urgency": urgency,
            "due_date": active_date.isoformat(),
            "days_delta": days_remaining,
            "title": f"X-Date — {lob_name}",
            "subtitle": _subtitle([
                company_name,
                f"Prospect ({account.lifecycle_status})" if account.lifecycle_status else "Prospect",
            ]),
            "customer_code": account.customer_code,
            "client_name": account.name,
            "policy_number": quote.policy_number,
            "quote_id": quote.id,
            "coverage_type": line.coverage_type,
            "contract_type": _contract_type(line, quote),
            "meta": {
                "quote_id": quote.id,
                "version": quote.version,
                "start_date": quote.start_date.isoformat(),
                "x_date": active_date.isoformat(),
                "days_remaining": days_remaining,
                "line_of_business": lob_name,
                "insurance_company": company_name,
                "premium": float(quote.premium) if quote.premium is not None else None,
                "prospect_status": account.lifecycle_status,
                "do_not_solicit": bool(account.do_not_solicit),
            },
        })

    return items


def _sort_key(item):
    urgency_rank = _URGENCY_RANK.get(item["urgency"], 9)
    due = item["due_date"]
    # Null due dates (unscheduled activities) always sort after dated items in their bucket.
    has_due = 0 if due is not None else 1
    due_str = due or "9999-12-31"
    kind_rank = _KIND_RANK.get(item["kind"], 9)
    return (urgency_rank, has_due, due_str, kind_rank, item["id"])


def get_work_queue(
    user,
    *,
    kinds=None,
    limit=None,
    renewal_days=20,
    pending_overdue_days=30,
    x_date_days=45,
    today=None,
):
    """Build the unified, user-scoped rewrite work queue.

    `counts` always reflects all four streams before `kinds` or `limit` filtering
    so UI filter badges stay accurate regardless of active filter.
    """
    today = today or app_now().date()
    can_read_clients = user_has_permission(user, "clients.read")
    all_items = [
        *_pending_financial_items(user, today, pending_overdue_days),
        *(_activity_items(user, today) if can_read_clients else []),
        *_renewal_items(user, today, renewal_days),
        *(_x_date_items(user, today, x_date_days) if can_read_clients else []),
    ]
    all_items.sort(key=_sort_key)

    by_kind = {kind: 0 for kind in WORK_QUEUE_KINDS}
    overdue = 0
    due_soon = 0
    open_count = 0
    for item in all_items:
        by_kind[item["kind"]] += 1
        if item["urgency"] == "overdue":
            overdue += 1
        elif item["urgency"] == "due_soon":
            due_soon += 1
        else:
            open_count += 1

    filtered = all_items
    if kinds:
        kind_set = set(kinds)
        filtered = [item for item in filtered if item["kind"] in kind_set]
    if limit is not None:
        filtered = filtered[:limit]

    return {
        "as_of": today.isoformat(),
        "rules": {
            "renewal_window_days": renewal_days,
            "pending_financial_overdue_days": pending_overdue_days,
            "x_date_window_days": x_date_days,
        },
        "counts": {
            "total": len(all_items),
            "overdue": overdue,
            "due_soon": due_soon,
            "open": open_count,
            "by_kind": by_kind,
        },
        "items": filtered,
    }
