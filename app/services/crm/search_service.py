"""Typed global search service across Accounts, Account Members, and Rewrite Policies."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from typing import Any, cast

import sqlalchemy as sa
from sqlalchemy.orm import Session, selectinload

import models
from app.services.auth.rbac import account_in_scope, apply_account_visibility, user_is_admin

_MemberModel: Any = models.AccountMember
_LinkModel: Any = models.AccountMemberLink
_QuoteModel: Any = models.PolicyRewriteQuote
_CancelModel: Any = models.PolicyRewriteCancellation


def _member_primary_value(entries: Any, key: str) -> str | None:
    if not isinstance(entries, list):
        return None
    for item in entries:
        if isinstance(item, dict) and item.get("is_primary") and item.get(key):
            return str(item[key])
    for item in entries:
        if isinstance(item, dict) and item.get(key):
            return str(item[key])
    return None


def _member_display_name(member: Any) -> str:
    if member.primary_member_type == "entity" and member.company_name:
        return str(member.company_name)
    parts = [str(p) for p in (member.first_name, member.last_name) if p]
    if parts:
        return " ".join(parts)
    if member.company_name:
        return str(member.company_name)
    return "(unnamed)"


def _normalized_digits_expr(column: Any) -> Any:
    text_col = sa.cast(column, sa.Text)
    return sa.func.replace(
        sa.func.replace(
            sa.func.replace(
                sa.func.replace(text_col, "-", ""),
                " ",
                "",
            ),
            "(",
            "",
        ),
        ")",
        "",
    )


def run_global_search(session: Session, user: models.User, query: str) -> dict[str, Any]:
    """Search Accounts, AccountMembers, and issued PolicyRewriteQuotes within caller's scope."""
    cleaned = query.strip()
    if len(cleaned) < 2:
        return {"clients": [], "members": [], "policies": []}

    search_term = f"%{cleaned}%"
    digits_only = re.sub(r"\D", "", cleaned)
    today = datetime.now(UTC).date()
    unrestricted = user_is_admin(user) or bool(getattr(user, "can_view_all_clients", False))

    # ── Accounts (Clients) ────────────────────────────────────────────────────
    account_stmt = apply_account_visibility(sa.select(models.Account), user)
    account_predicates: list[Any] = [
        models.Account.name.ilike(search_term),
        models.Account.customer_code.ilike(search_term),
        sa.cast(models.Account.phones, sa.Text).ilike(search_term),
        sa.cast(models.Account.emails, sa.Text).ilike(search_term),
    ]
    if len(digits_only) >= 4:
        account_predicates.append(_normalized_digits_expr(models.Account.phones).ilike(f"%{digits_only}%"))

    client_rows = (
        session.execute(account_stmt.where(sa.or_(*account_predicates)).limit(4)).scalars().all()
    )

    # ── Account Members ───────────────────────────────────────────────────────
    member_predicates: list[Any] = [
        models.AccountMember.first_name.ilike(search_term),
        models.AccountMember.last_name.ilike(search_term),
        models.AccountMember.company_name.ilike(search_term),
        sa.func.concat(
            sa.func.coalesce(models.AccountMember.first_name, ""),
            " ",
            sa.func.coalesce(models.AccountMember.last_name, ""),
        ).ilike(search_term),
        sa.cast(models.AccountMember.phones, sa.Text).ilike(search_term),
        sa.cast(models.AccountMember.emails, sa.Text).ilike(search_term),
    ]
    if len(digits_only) >= 4:
        member_predicates.append(
            _normalized_digits_expr(models.AccountMember.phones).ilike(f"%{digits_only}%")
        )

    member_stmt = (
        sa.select(models.AccountMember)
        .where(sa.or_(*member_predicates))
        .order_by(models.AccountMember.last_name, models.AccountMember.first_name)
        .options(
            selectinload(cast(Any, _MemberModel.account_links)).selectinload(
                cast(Any, _LinkModel.client)
            )
        )
    )

    if not unrestricted:
        visible_codes_subq = apply_account_visibility(
            sa.select(models.Account.customer_code), user
        ).subquery()
        has_visible_link = sa.exists(
            sa.select(1).where(
                models.AccountMemberLink.member_id == models.AccountMember.id,
                models.AccountMemberLink.customer_code.in_(
                    sa.select(visible_codes_subq.c.customer_code)
                ),
            )
        )
        has_any_link = sa.exists(
            sa.select(1).where(models.AccountMemberLink.member_id == models.AccountMember.id)
        )
        # Allow members linked to a visible account, or unlinked directory members
        member_stmt = member_stmt.where(sa.or_(has_visible_link, ~has_any_link))

    member_rows = session.execute(member_stmt.limit(4)).scalars().all()

    # ── Rewrite Policies (PolicyRewriteQuote) ─────────────────────────────────
    visible_accounts_subq = apply_account_visibility(
        sa.select(models.Account.customer_code, models.Account.name), user
    ).subquery()

    active_cancel_exists = sa.exists(
        sa.select(1).where(
            _CancelModel.quote_id == _QuoteModel.id,
            _CancelModel.restored_at.is_(None),
        )
    )

    policy_stmt = (
        sa.select(
            _QuoteModel.id,
            _QuoteModel.policy_number,
            _QuoteModel.client_customer_code,
            _QuoteModel.expiry_date,
            visible_accounts_subq.c.name.label("client_name"),
            models.LineOfBusiness.name.label("lob_name"),
            models.InsuranceCompany.name.label("company_name"),
            active_cancel_exists.label("is_cancelled"),
        )
        .join(
            visible_accounts_subq,
            _QuoteModel.client_customer_code == visible_accounts_subq.c.customer_code,
        )
        .outerjoin(
            models.LineOfBusiness,
            _QuoteModel.line_of_business_id == models.LineOfBusiness.id,
        )
        .outerjoin(
            models.InsuranceCompany,
            _QuoteModel.insurance_company_id == models.InsuranceCompany.id,
        )
        .where(
            _QuoteModel.status == "issued",
            _QuoteModel.policy_number.is_not(None),
            _QuoteModel.policy_number.ilike(search_term),
        )
        .order_by(_QuoteModel.start_date.desc(), _QuoteModel.id.desc())
        .limit(4)
    )
    policy_rows = session.execute(policy_stmt).all()

    return {
        "clients": [
            {
                "type": "client",
                "customer_code": c.customer_code,
                "name": c.name,
                "phone": c.primary_phone,
                "city": c.city,
                "province": c.province,
            }
            for c in client_rows
        ],
        "members": [
            {
                "type": "member",
                "id": m.id,
                "name": _member_display_name(m),
                "member_type": m.primary_member_type,
                "phone": _member_primary_value(m.phones, "number"),
                "email": _member_primary_value(m.emails, "email"),
                "account_names": [
                    link.client.name
                    for link in cast(Any, m).account_links
                    if link.end_date is None
                    and link.client is not None
                    and (unrestricted or account_in_scope(user, link.client))
                ],
            }
            for m in member_rows
        ],
        "policies": [
            {
                "type": "policy",
                "id": row.id,
                "policy_number": row.policy_number,
                "customer_code": row.client_customer_code,
                "client_name": row.client_name,
                "line_of_business": row.lob_name,
                "insurance_company": row.company_name,
                "is_active": (not bool(row.is_cancelled))
                and (row.expiry_date is None or row.expiry_date >= today),
            }
            for row in policy_rows
        ],
    }
