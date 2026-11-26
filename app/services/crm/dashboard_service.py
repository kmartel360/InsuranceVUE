"""Typed dashboard card-stats service scoped to caller visibility and rewrite policies."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import sqlalchemy as sa
from sqlalchemy.orm import Session

import models
from app.services.auth.rbac import apply_account_visibility, apply_activity_visibility

_QuoteModel: Any = models.PolicyRewriteQuote
_CancelModel: Any = models.PolicyRewriteCancellation


def get_dashboard_card_stats(session: Session, user: models.User) -> dict[str, int]:
    """Return scoped client, rewrite policy, and activity counts for dashboard cards."""
    today = datetime.now(UTC).date()

    # Clients scoped to caller
    visible_accounts_stmt = apply_account_visibility(
        sa.select(models.Account.customer_code, models.Account.active), user
    ).subquery()

    total_clients = int(
        session.execute(sa.select(sa.func.count()).select_from(visible_accounts_stmt)).scalar_one()
    )
    active_clients = int(
        session.execute(
            sa.select(sa.func.count())
            .select_from(visible_accounts_stmt)
            .where(visible_accounts_stmt.c.active.is_(True))
        ).scalar_one()
    )

    # Issued rewrite policies scoped to caller's visible accounts
    policy_base = (
        sa.select(_QuoteModel.id, _QuoteModel.expiry_date)
        .join(
            visible_accounts_stmt,
            _QuoteModel.client_customer_code == visible_accounts_stmt.c.customer_code,
        )
        .where(_QuoteModel.status == "issued")
    )
    total_policies = int(
        session.execute(sa.select(sa.func.count()).select_from(policy_base.subquery())).scalar_one()
    )

    active_cancel_exists = sa.exists(
        sa.select(1).where(
            _CancelModel.quote_id == _QuoteModel.id,
            _CancelModel.restored_at.is_(None),
        )
    )
    active_policy_stmt = policy_base.where(
        ~active_cancel_exists,
        sa.or_(_QuoteModel.expiry_date.is_(None), _QuoteModel.expiry_date >= today),
    )
    active_policies = int(
        session.execute(
            sa.select(sa.func.count()).select_from(active_policy_stmt.subquery())
        ).scalar_one()
    )

    # Activities scoped via apply_activity_visibility (closes cross-branch leak)
    open_activities_stmt = apply_activity_visibility(
        sa.select(models.ClientActivity.id, models.ClientActivity.follow_up_date).where(
            models.ClientActivity.status == "open"
        ),
        user,
    )
    open_activities_subq = open_activities_stmt.subquery()
    open_activities = int(
        session.execute(sa.select(sa.func.count()).select_from(open_activities_subq)).scalar_one()
    )
    overdue_followups = int(
        session.execute(
            sa.select(sa.func.count())
            .select_from(open_activities_subq)
            .where(
                open_activities_subq.c.follow_up_date.is_not(None),
                open_activities_subq.c.follow_up_date < today,
            )
        ).scalar_one()
    )

    return {
        "totalClients": total_clients,
        "activeClients": active_clients,
        "totalPolicies": total_policies,
        "activePolicies": active_policies,
        "openActivities": open_activities,
        "overdueFollowups": overdue_followups,
    }
