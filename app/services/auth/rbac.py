"""Framework-agnostic RBAC and hierarchical data-visibility scoping helpers.

Single source of truth shared by both FastAPI routers and legacy Flask routes.
See ``design_docs/auth/AUTH_MODULE_AUDIT.md`` for the signed-off RBAC hierarchy:

- ``user_level`` (``agent | branch_manager | corporate | admin``) controls
  branch vs. brokerage vs. unrestricted data visibility (fail-closed by default).
- ``Role`` (many-to-many ``roles`` table) provides orthogonal feature-level grants.
"""

from __future__ import annotations

from typing import Any

import sqlalchemy as sa
from sqlalchemy.orm import Session

import models


def user_is_admin(user: Any) -> bool:
    """True if the user has the super-admin flag or the bootstrap 'admin' role."""
    if not user:
        return False
    roles: list[Any] = list(getattr(user, "roles", ()) or ())
    return bool(user.is_admin or any(r.name.lower() == "admin" for r in roles))


def user_has_role(user: Any, role_name: str) -> bool:
    """True if user has a named Role (case-insensitive), independent of is_admin."""
    if not user:
        return False
    target = role_name.lower()
    roles: list[Any] = list(getattr(user, "roles", ()) or ())
    return any(r.name.lower() == target for r in roles)


def get_account_branch_scope(user: Any) -> set[int]:
    """Branch IDs a non-admin, non-corporate user may access."""
    if not user:
        return set()
    ids: set[int] = set(user.accessible_branch_ids) if user.accessible_branch_ids else set()
    if user.branch_id:
        ids.add(user.branch_id)
    return ids


def apply_account_visibility(query: Any, user: Any) -> Any:
    """Restrict an Account query to what ``user`` is permitted to see."""
    if not user:
        return query.filter(sa.false())
    if user_is_admin(user) or user.can_view_all_clients:
        return query
    if user.user_level == "corporate" and user.brokerage_id:
        return query.filter(models.Account.brokerage_id == user.brokerage_id)
    branch_ids = get_account_branch_scope(user)
    if not branch_ids:
        return query.filter(sa.false())
    return query.filter(models.Account.branch_id.in_(branch_ids))


def account_in_scope(user: Any, account: Any) -> bool:
    """Single-record equivalent of ``apply_account_visibility``."""
    if not user or account is None:
        return False
    if user_is_admin(user) or user.can_view_all_clients:
        return True
    if user.user_level == "corporate":
        return bool(user.brokerage_id) and account.brokerage_id == user.brokerage_id
    branch_ids = get_account_branch_scope(user)
    return bool(branch_ids) and account.branch_id in branch_ids


def _apply_branch_visibility(query: Any, branch_column: Any, user: Any) -> Any:
    if not user:
        return query.filter(sa.false())
    if user_is_admin(user) or user.can_view_all_clients:
        return query
    if user.user_level == "corporate" and user.brokerage_id:
        return query.join(models.Branch, models.Branch.id == branch_column).filter(
            models.Branch.brokerage_id == user.brokerage_id
        )
    branch_ids = get_account_branch_scope(user)
    if not branch_ids:
        return query.filter(sa.false())
    return query.filter(branch_column.in_(branch_ids))


def _branch_in_scope(user: Any, branch_id: Any, branch_rel: Any) -> bool:
    if not user:
        return False
    if user_is_admin(user) or user.can_view_all_clients:
        return True
    if user.user_level == "corporate":
        return (
            bool(user.brokerage_id)
            and branch_rel is not None
            and branch_rel.brokerage_id == user.brokerage_id
        )
    branch_ids = get_account_branch_scope(user)
    return bool(branch_ids) and branch_id in branch_ids


def apply_policy_visibility(query: Any, user: Any) -> Any:
    return _apply_branch_visibility(query, models.PolicyTerm.branch_id, user)


def policy_in_scope(user: Any, policy: Any) -> bool:
    if policy is None:
        return False
    return _branch_in_scope(user, policy.branch_id, policy.branch)


def apply_policy_event_visibility(query: Any, user: Any) -> Any:
    return _apply_branch_visibility(query, models.PolicyTransaction.branch_id, user)


def policy_event_in_scope(user: Any, event: Any) -> bool:
    if event is None:
        return False
    return _branch_in_scope(user, event.branch_id, event.branch_rel)


def apply_auto_policy_visibility(query: Any, user: Any) -> Any:
    return _apply_branch_visibility(query, models.AutoPolicy.branch_id, user)


def auto_policy_in_scope(user: Any, auto_policy: Any) -> bool:
    if auto_policy is None:
        return False
    return _branch_in_scope(user, auto_policy.branch_id, auto_policy.branch_rel)


def apply_home_policy_visibility(query: Any, user: Any) -> Any:
    return _apply_branch_visibility(query, models.HomePolicy.branch_id, user)


def home_policy_in_scope(user: Any, home_policy: Any) -> bool:
    if home_policy is None:
        return False
    return _branch_in_scope(user, home_policy.branch_id, home_policy.branch_rel)


def member_in_scope(user: Any, member: Any, *, session: Session | None = None) -> bool:
    """True if at least one linked Account for ``member`` is visible to ``user``."""
    if not user or member is None:
        return False
    if user_is_admin(user) or user.can_view_all_clients:
        return True
    codes = {link.customer_code for link in member.account_links}
    if not codes:
        return False
    if session is not None:
        accounts = session.execute(
            sa.select(models.Account).where(models.Account.customer_code.in_(codes))
        ).scalars().all()
    else:
        accounts = models.Account.query.filter(models.Account.customer_code.in_(codes)).all()
    return any(account_in_scope(user, a) for a in accounts)


def apply_activity_visibility(query: Any, user: Any) -> Any:
    """Scope ClientActivity rows (client-linked via Account, standalone private to creator/assignee)."""
    if not user:
        return query.filter(sa.false())

    query = query.outerjoin(
        models.Account,
        models.Account.customer_code == models.ClientActivity.client_customer_code,
    )
    standalone_own = sa.and_(
        models.ClientActivity.client_customer_code.is_(None),
        sa.or_(
            models.ClientActivity.created_by_user_id == user.id,
            models.ClientActivity.assigned_to_user_id == user.id,
        ),
    )

    if user_is_admin(user) or user.can_view_all_clients:
        return query.filter(
            sa.or_(models.ClientActivity.client_customer_code.isnot(None), standalone_own)
        )
    if user.user_level == "corporate" and user.brokerage_id:
        return query.filter(
            sa.or_(
                sa.and_(
                    models.ClientActivity.client_customer_code.isnot(None),
                    models.Account.brokerage_id == user.brokerage_id,
                ),
                standalone_own,
            )
        )
    branch_ids = get_account_branch_scope(user)
    if not branch_ids:
        return query.filter(standalone_own)
    return query.filter(
        sa.or_(
            sa.and_(
                models.ClientActivity.client_customer_code.isnot(None),
                models.Account.branch_id.in_(branch_ids),
            ),
            standalone_own,
        )
    )


def activity_in_scope(user: Any, activity: Any) -> bool:
    if not user or activity is None:
        return False
    if activity.client_customer_code is None:
        return bool(
            activity.created_by_user_id == user.id or activity.assigned_to_user_id == user.id
        )
    return account_in_scope(user, activity.client)
