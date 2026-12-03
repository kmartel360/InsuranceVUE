"""Rewrite-only quote summaries and prospect follow-up commands."""

from datetime import UTC, date, datetime, timedelta

import sqlalchemy as sa
from sqlalchemy import func

import models
from app.extensions import db
from app.services.policy import rewrite_lines
from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError
from app.utils.core.audit import create_audit_log
from app.utils.core.optimistic_locking import check_version


def effective_x_date_expr():
    return func.coalesce(
        models.PolicyRewriteQuote.x_date_follow_up_date,
        models.PolicyRewriteQuote.start_date,
    )


def effective_x_date(quote):
    return quote.x_date_follow_up_date or quote.start_date


def _quotes_stmt():
    return (
        sa.select(models.PolicyRewriteQuote, models.LineOfBusiness)
        .join(
            models.LineOfBusiness,
            models.PolicyRewriteQuote.line_of_business_id == models.LineOfBusiness.id,
        )
        .where(models.PolicyRewriteQuote.status == "quote")
    )


def _quote_summary(quote, line):
    return {
        "id": quote.id,
        "version": quote.version,
        "client_customer_code": quote.client_customer_code,
        "status": quote.status,
        "policy_number": quote.policy_number,
        "insurance_company_name": quote.commission_basis["company"]["name"],
        "line_of_business_name": quote.commission_basis["line_of_business"]["name"],
        "coverage_type": line.coverage_type,
        "contract_type": rewrite_lines.contract_type(line, quote.contract_data),
        "start_date": quote.start_date.isoformat(),
        "expiry_date": quote.expiry_date.isoformat(),
        "premium": float(quote.premium) if quote.premium is not None else None,
    }


def quotes_for_accounts(accounts):
    grouped = {account.customer_code: [] for account in accounts}
    if not grouped:
        return grouped
    rows = db.session.execute(
        _quotes_stmt()
        .where(models.PolicyRewriteQuote.client_customer_code.in_(grouped))
        .order_by(models.PolicyRewriteQuote.start_date, models.PolicyRewriteQuote.id)
    ).all()
    for quote, line in rows:
        grouped[quote.client_customer_code].append(_quote_summary(quote, line))
    return grouped


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def upcoming_x_dates(options, user, *, today: date | None = None, writing_user_id: int | None = None):
    from app.services.auth.rbac import apply_account_visibility
    from app.utils.core.settings_service import app_now

    today = today or app_now().date()
    x_date_col = effective_x_date_expr()
    stmt = (
        _quotes_stmt()
        .join(
            models.Account,
            models.PolicyRewriteQuote.client_customer_code == models.Account.customer_code,
        )
        .add_columns(models.Account)
        .where(
            models.Account.is_prospect.is_(True),
            models.Account.active.is_(True),
            models.PolicyRewriteQuote.x_date_dismissed_at.is_(None),
            x_date_col >= today - timedelta(days=14),
            x_date_col <= today + timedelta(days=options["days"]),
        )
    )
    stmt = apply_account_visibility(stmt, user)
    if writing_user_id is not None:
        stmt = stmt.where(models.Account.writing_user_id == writing_user_id)
    if options.get("lob"):
        escaped_lob = _escape_like(str(options["lob"]).strip())
        stmt = stmt.where(models.LineOfBusiness.name.ilike(f"%{escaped_lob}%", escape="\\"))
    if options.get("status"):
        stmt = stmt.where(models.Account.lifecycle_status == options["status"])
    else:
        stmt = stmt.where(
            sa.or_(
                models.Account.lifecycle_status.is_(None),
                models.Account.lifecycle_status.notin_(["won", "lost"]),
            )
        )
    result = []
    for quote, line, account in db.session.execute(
        stmt.order_by(x_date_col, models.PolicyRewriteQuote.id)
    ).all():
        active_date = effective_x_date(quote)
        days_remaining = (active_date - today).days
        result.append({
            **_quote_summary(quote, line),
            "x_date": active_date.isoformat(),
            "x_date_follow_up_date": (
                quote.x_date_follow_up_date.isoformat() if quote.x_date_follow_up_date else None
            ),
            "days_remaining": days_remaining,
            "overdue": days_remaining < 0,
            "prospect": {
                "id": account.customer_code,
                "version": account.version,
                "display_name": account.name,
                "status": account.lifecycle_status,
                "do_not_solicit": bool(account.do_not_solicit),
                "emails": account.emails or [],
                "phones": account.phones or [],
            },
        })
    return result


def apply_x_date_action(quote_id, data, user):
    """Dismiss an X-date or push its follow-up date forward by 1 year without altering quote dates."""
    from app.services.auth.rbac import account_in_scope
    from app.utils.core.settings_service import app_now

    # Lock Account BEFORE PolicyRewriteQuote (same order as log_email) to prevent deadlocks.
    customer_code = db.session.execute(
        sa.select(models.PolicyRewriteQuote.client_customer_code).where(
            models.PolicyRewriteQuote.id == quote_id
        )
    ).scalar_one_or_none()
    if customer_code is None:
        raise PolicyRewriteQuoteError("X-date quote not found.", 404)
    account = db.session.execute(
        sa.select(models.Account)
        .where(models.Account.customer_code == customer_code)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).scalar_one_or_none()
    if account is None or not account.is_prospect or not account_in_scope(user, account):
        raise PolicyRewriteQuoteError("X-date quote not found.", 404)
    quote = db.session.execute(
        sa.select(models.PolicyRewriteQuote)
        .where(
            models.PolicyRewriteQuote.id == quote_id,
            models.PolicyRewriteQuote.client_customer_code == customer_code,
        )
        .with_for_update()
        .execution_options(populate_existing=True)
    ).scalar_one_or_none()
    if quote is None:
        raise PolicyRewriteQuoteError("X-date quote not found.", 404)
    check_version(quote, data["version"])
    if quote.status != "quote":
        raise PolicyRewriteQuoteError("This quote is no longer an open draft.", 409)

    action = data["action"]
    before = {
        "x_date_follow_up_date": (
            quote.x_date_follow_up_date.isoformat() if quote.x_date_follow_up_date else None
        ),
        "x_date_dismissed_at": (
            quote.x_date_dismissed_at.isoformat() if quote.x_date_dismissed_at else None
        ),
    }

    if action == "next_year":
        next_date = rewrite_lines.add_months(effective_x_date(quote), 12)
        if next_date is None:
            raise PolicyRewriteQuoteError("The next-year X-date is outside the supported range.", 422)
        quote.x_date_follow_up_date = next_date
        quote.x_date_dismissed_at = None
        account.follow_up_date = next_date
        account.updated_at = app_now().date()
        note = "Deferred prospect X-date by 1 year; quote dates and saved reviews unchanged."
    else:
        quote.x_date_dismissed_at = datetime.now(UTC)
        note = "Ignored prospect X-date; draft quote retained on prospect record."

    db.session.flush()
    after = {
        "x_date_follow_up_date": (
            quote.x_date_follow_up_date.isoformat() if quote.x_date_follow_up_date else None
        ),
        "x_date_dismissed_at": (
            quote.x_date_dismissed_at.isoformat() if quote.x_date_dismissed_at else None
        ),
    }
    create_audit_log(
        db,
        operation="update",
        entity_type="policy_rewrite_quote",
        entity_id=quote.id,
        changes={"action": f"x_date_{action}", "before": before, "after": after},
        note=note,
    )
    return {
        "id": quote.id,
        "version": quote.version,
        "action": action,
        "x_date": effective_x_date(quote).isoformat(),
        "x_date_follow_up_date": after["x_date_follow_up_date"],
        "x_date_dismissed_at": after["x_date_dismissed_at"],
    }


def log_email(account, data):
    check_version(account, data["version"])
    quote = db.session.execute(
        sa.select(models.PolicyRewriteQuote)
        .where(
            models.PolicyRewriteQuote.id == data["quote_id"],
            models.PolicyRewriteQuote.client_customer_code == account.customer_code,
        )
        .with_for_update()
        .execution_options(populate_existing=True)
    ).scalar_one_or_none()
    if quote is None:
        raise PolicyRewriteQuoteError("Rewrite quote not found for this prospect.", 404)
    check_version(quote, data["quote_version"])
    if quote.status != "quote":
        raise PolicyRewriteQuoteError("This quote is no longer an open draft. Reload X-Dates.", 409)

    before = {
        "notes": account.notes,
        "follow_up_date": account.follow_up_date.isoformat() if account.follow_up_date else None,
    }
    if data["schedule_follow_up"]:
        follow_up = rewrite_lines.add_months(effective_x_date(quote), 12)
        if follow_up is None:
            raise PolicyRewriteQuoteError("The next-year follow-up date is outside the supported range.", 422)
        account.follow_up_date = follow_up
    from app.utils.core.settings_service import app_now

    today_local = app_now().date()
    subject = data["subject"].strip()
    note = f"[{today_local.isoformat()}] Mail app opened" + (f": {subject}" if subject else "")
    existing = (account.notes or "").rstrip()
    account.notes = f"{existing}\n{note}" if existing else note
    account.updated_at = today_local
    create_audit_log(
        db, operation="update", entity_type="account", entity_id=account.customer_code,
        changes={
            "action": "prospect_email_follow_up",
            "rewrite_quote_id": quote.id,
            "before": before,
            "after": {
                "notes": account.notes,
                "follow_up_date": account.follow_up_date.isoformat() if account.follow_up_date else None,
            },
        },
        note="Opened prospect email; rewrite quote dates and reviews were not changed.",
    )
