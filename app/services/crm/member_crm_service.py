"""Typed CRM service layer for Account Members, Merge/Audit & Relationship Types.

Replaces the legacy Flask ``app/api/account_members.py`` handlers while fixing:
- Account RBAC scoping on ``GET /api/members/search`` and ``GET/PUT/DELETE /api/members/{id}``
- Removal of unreachable post-delete account re-sync dead code in ``delete_member_global``
- Audit logging on permanent global member deletion and relationship type mutations
- Clean ``409 Conflict`` handling on duplicate ``MemberRelationshipType.code``
"""

from __future__ import annotations

from typing import Any, cast

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, JSONPATH
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

import models
from app.extensions import db
from app.observability import get_logger
from app.services import member_service
from app.services.auth.rbac import account_in_scope, user_is_admin
from app.services.crm.additional_interest_service import CrmServiceError
from app.utils.core.audit import create_audit_log
from app.utils.core.optimistic_locking import check_version, required_version
from app.validation import DomainValidationError

logger = get_logger(__name__)

_PROFILE_FIELDS = (
    "company_name",
    "first_name",
    "last_name",
    "dob",
    "phones",
    "emails",
    "addresses",
    "notes",
)
_LINK_FIELDS = ("member_type", "relationship", "is_primary")
_MERGE_SCALAR_FIELDS = ("company_name", "first_name", "last_name", "dob", "notes")

_MemberModel: Any = models.AccountMember
_LinkModel: Any = models.AccountMemberLink
_RelationshipTypeModel: Any = models.MemberRelationshipType


def _sync_account_directories(session: Session, changes: dict) -> None:
    try:
        member_service.sync_account_directories(session, changes)
    except member_service.AccountDirectorySyncError as exc:
        raise CrmServiceError(str(exc), status_code=500, error="Folder synchronization failed") from exc


def _dump_member(member: Any) -> dict[str, Any]:
    from app.schemas.crm_internal import dump_member

    return dump_member(member)


def _serialize_member_with_link(member: Any, link: Any) -> dict[str, Any]:
    data = _dump_member(member)
    data["customer_code"] = link.customer_code
    data["member_type"] = link.member_type
    data["relationship"] = link.relationship
    data["is_primary"] = link.is_primary
    data["link_id"] = link.id
    data["account_version"] = link.client.version
    data["account_count"] = sum(1 for row in member.account_links if row.end_date is None)
    return data


def _serialize_relationship_type(row: Any) -> dict[str, Any]:
    return {
        "id": int(row.id),
        "code": str(row.code),
        "label": str(row.label),
        "member_type": str(row.member_type),
        "is_active": bool(row.is_active),
        "sort_order": int(row.sort_order or 0),
    }


def _get_scoped_account(session: Session, *, user: models.User, customer_code: str) -> Any:
    account = session.get(models.Account, customer_code)
    if account is None or not account_in_scope(user, account):
        raise CrmServiceError("Account not found.", status_code=404)
    return account


def _is_exact_member_id(value: Any, member_id: int) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value == member_id


def _snapshot_contains_member_id(node: Any, member_id: int) -> bool:
    if isinstance(node, dict):
        if _is_exact_member_id(node.get("member_id"), member_id):
            return True
        return any(_snapshot_contains_member_id(v, member_id) for v in node.values())
    if isinstance(node, list):
        return any(_snapshot_contains_member_id(item, member_id) for item in node)
    return False


def _rewrite_quotes_for_member(session: Session, member_id: int) -> list[Any]:
    """Return PolicyRewriteQuote rows referencing ``member_id`` as named insured or driver."""
    token = str(member_id)
    candidates = (
        session.execute(
            sa.select(models.PolicyRewriteQuote)
            .where(
                sa.or_(
                    sa.cast(models.PolicyRewriteQuote.named_insureds, sa.Text).contains(token),
                    sa.cast(models.PolicyRewriteQuote.contract_data, sa.Text).contains(token),
                )
            )
            .order_by(
                models.PolicyRewriteQuote.updated_at.desc(),
                models.PolicyRewriteQuote.id.desc(),
            )
        )
        .scalars()
        .all()
    )
    matched: list[Any] = []
    for quote in candidates:
        raw_named = quote.named_insureds if isinstance(quote.named_insureds, list) else []
        is_named = any(
            _is_exact_member_id(entry, member_id)
            or (isinstance(entry, dict) and _is_exact_member_id(entry.get("member_id"), member_id))
            for entry in raw_named
        )
        contract = quote.contract_data if isinstance(quote.contract_data, dict) else {}
        drivers = contract.get("drivers") if isinstance(contract.get("drivers"), list) else []
        is_driver = any(
            isinstance(d, dict) and _is_exact_member_id(d.get("member_id"), member_id)
            for d in drivers
        )
        if is_named or is_driver:
            matched.append(quote)
    return matched


def _member_rewrite_history_counts(session: Session, member_id: int) -> tuple[int, int]:
    """Count rewrite policy insured & driver references (including immutable snapshots)."""
    quotes = _rewrite_quotes_for_member(session, member_id)
    insured_count = 0
    driver_count = 0
    for quote in quotes:
        raw_named = quote.named_insureds if isinstance(quote.named_insureds, list) else []
        if any(
            _is_exact_member_id(entry, member_id)
            or (isinstance(entry, dict) and _is_exact_member_id(entry.get("member_id"), member_id))
            for entry in raw_named
        ):
            insured_count += 1
        contract = quote.contract_data if isinstance(quote.contract_data, dict) else {}
        drivers = contract.get("drivers") if isinstance(contract.get("drivers"), list) else []
        if any(
            isinstance(d, dict) and _is_exact_member_id(d.get("member_id"), member_id)
            for d in drivers
        ):
            driver_count += 1

    if insured_count or driver_count:
        return insured_count, driver_count

    token = str(member_id)
    for snap_model in (
        models.PolicyRewriteRevision,
        models.PolicyRewriteChange,
        models.PolicyRewriteCancellation,
    ):
        rows = (
            session.execute(
                sa.select(snap_model.contract_snapshot).where(
                    sa.cast(snap_model.contract_snapshot, sa.Text).contains(token)
                )
            )
            .scalars()
            .all()
        )
        for snap in rows:
            if _snapshot_contains_member_id(snap, member_id):
                return 1, 0
    return 0, 0


def _member_accessible(
    user: models.User,
    member: Any,
    *,
    session: Session | None = None,
    require_all_links: bool = False,
) -> bool:
    """Admins and unrestricted users see every member.

    Scoped users may read/link a member if at least one active link (or, when
    there are no active links, at least one historical link or rewrite policy
    account) is in scope. Truly orphaned members are fail-closed for non-admins.
    Global mutations/merges require ``require_all_links=True`` so a scoped user
    cannot mutate accounts outside their scope via shared-member sync.
    """
    if user_is_admin(user) or bool(getattr(user, "can_view_all_clients", False)):
        return True

    active_accounts = [
        link.client
        for link in member.account_links
        if link.end_date is None and link.client is not None
    ]
    all_linked_accounts = [link.client for link in member.account_links if link.client is not None]
    active_session = session if session is not None else db.session

    policy_accounts: list[Any] = []
    if require_all_links or not active_accounts:
        quotes = _rewrite_quotes_for_member(active_session, member.id)
        codes = {q.client_customer_code for q in quotes if q.client_customer_code}
        if codes:
            policy_accounts = list(
                active_session.execute(
                    sa.select(models.Account).where(models.Account.customer_code.in_(codes))
                )
                .scalars()
                .all()
            )

    if require_all_links:
        all_refs = {acct.customer_code: acct for acct in (*all_linked_accounts, *policy_accounts)}
        if not all_refs:
            return False
        return all(account_in_scope(user, acct) for acct in all_refs.values())

    if active_accounts:
        return any(account_in_scope(user, acct) for acct in active_accounts)

    fallback_refs = {acct.customer_code: acct for acct in (*all_linked_accounts, *policy_accounts)}
    if not fallback_refs:
        return False
    return any(account_in_scope(user, acct) for acct in fallback_refs.values())


def _active_accounts_for(member: Any, *, user: models.User | None = None) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for link in member.account_links:
        if link.end_date is not None:
            continue
        acct = link.client
        if acct is None:
            continue
        if user is not None and not account_in_scope(user, acct):
            continue
        out.append(
            {
                "customer_code": acct.customer_code,
                "name": acct.name,
                "member_type": link.member_type,
            }
        )
    return out


def _json_text_path_exists(column: Any, path: str) -> Any:
    return sa.func.coalesce(
        sa.func.jsonb_path_exists(
            sa.cast(column, JSONB),
            sa.cast(sa.literal(path), JSONPATH),
        ),
        sa.false(),
    )


def _google_json_text_exists(field: str, path: str) -> Any:
    return sa.exists(
        sa.select(1).where(
            models.GoogleContact.id == models.AccountMember.google_contact_id,
            _json_text_path_exists(getattr(models.GoogleContact, field), path),
        )
    )


# ---------------------------------------------------------------------------
# Global Member Search & Admin Audit
# ---------------------------------------------------------------------------


def search_members(
    session: Session,
    *,
    user: models.User,
    query_text: str,
    member_type_filter: str | None = None,
    limit: int = 20,
) -> list[dict[str, Any]]:
    q = (query_text or "").strip()
    if len(q) < 2:
        return []

    effective_limit = min(max(1, limit), 50)
    escaped_q = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    term = f"%{escaped_q}%"

    stmt = sa.select(models.AccountMember).where(
        sa.or_(
            models.AccountMember.first_name.ilike(term, escape="\\"),
            models.AccountMember.last_name.ilike(term, escape="\\"),
            models.AccountMember.company_name.ilike(term, escape="\\"),
            sa.cast(models.AccountMember.phones, sa.Text).ilike(term, escape="\\"),
            sa.cast(models.AccountMember.emails, sa.Text).ilike(term, escape="\\"),
            sa.func.concat(
                sa.func.coalesce(models.AccountMember.first_name, ""),
                " ",
                sa.func.coalesce(models.AccountMember.last_name, ""),
            ).ilike(term, escape="\\"),
        )
    )

    if member_type_filter in ("insured", "contact", "entity"):
        stmt = stmt.where(
            _MemberModel.account_links.any(
                sa.and_(
                    models.AccountMemberLink.member_type == member_type_filter,
                    models.AccountMemberLink.end_date.is_(None),
                )
            )
        )

    base_ordered = (
        stmt.order_by(
            models.AccountMember.last_name,
            models.AccountMember.first_name,
            models.AccountMember.id,
        )
        .options(
            selectinload(cast(Any, _MemberModel.account_links)).selectinload(
                cast(Any, _LinkModel.client)
            )
        )
    )

    results: list[dict[str, Any]] = []
    batch_size = max(effective_limit * 2, 50)
    offset = 0
    while len(results) < effective_limit:
        batch = session.execute(base_ordered.offset(offset).limit(batch_size)).scalars().all()
        if not batch:
            break
        offset += len(batch)
        for raw_member in batch:
            member: Any = raw_member
            if not _member_accessible(user, member, session=session):
                continue
            d = _dump_member(member)
            accounts: list[dict[str, Any]] = []
            for link in member.account_links:
                if link.end_date is not None:
                    continue
                acct = link.client
                if acct is None or not account_in_scope(user, acct):
                    continue
                accounts.append(
                    {
                        "customer_code": acct.customer_code,
                        "name": acct.name,
                        "customer_type": acct.customer_type,
                        "active": acct.active,
                        "member_type": link.member_type,
                        "relationship": link.relationship,
                        "is_primary": link.is_primary,
                    }
                )
            d["accounts"] = accounts
            results.append(d)
            if len(results) >= effective_limit:
                break
        if len(batch) < batch_size:
            break
    return results


def audit_members(
    session: Session,
    *,
    link_status: str = "any",
    missing_phone: bool = False,
    missing_email: bool = False,
    missing_address: bool = False,
    missing_dob: bool = False,
    missing_account: bool = False,
    include_driver_only: bool = False,
    page: int = 1,
    per_page: int = 50,
) -> dict[str, Any]:
    if link_status not in ("any", "linked", "unlinked"):
        raise DomainValidationError(
            {"link_status": ["link_status must be 'any', 'linked', or 'unlinked'."]}
        )

    effective_page = max(1, page)
    effective_per_page = min(200, max(1, per_page))

    active_link_exists = sa.exists(
        sa.select(models.AccountMemberLink.id).where(
            models.AccountMemberLink.member_id == models.AccountMember.id,
            models.AccountMemberLink.end_date.is_(None),
        )
    )
    driver_role_exists = sa.exists(
        sa.select(models.PolicyRewriteQuote.id)
        .join(
            models.LineOfBusiness,
            models.LineOfBusiness.id == models.PolicyRewriteQuote.line_of_business_id,
        )
        .where(
            models.LineOfBusiness.coverage_type == "auto",
            sa.func.jsonb_path_exists(
                sa.cast(models.PolicyRewriteQuote.contract_data, JSONB),
                "$.drivers[*] ? (@.member_id == $mid)",
                sa.func.jsonb_build_object("mid", models.AccountMember.id),
            ),
        )
    )

    conditions: list[Any] = []
    if link_status == "linked":
        conditions.append(models.AccountMember.google_contact_id.is_not(None))
    elif link_status == "unlinked":
        conditions.append(models.AccountMember.google_contact_id.is_(None))

    nonblank_text = ' like_regex ".*[^[:space:]].*"'
    if missing_phone:
        has_member_phone = _json_text_path_exists(
            models.AccountMember.phones, f"$[*] ? (@.number{nonblank_text})"
        )
        has_google_phone = _google_json_text_exists(
            "phone_numbers", f"$[*] ? (@.value{nonblank_text})"
        )
        conditions.append(~sa.or_(has_member_phone, has_google_phone))

    if missing_email:
        has_member_email = _json_text_path_exists(
            models.AccountMember.emails, f"$[*] ? (@.email{nonblank_text})"
        )
        has_google_email = _google_json_text_exists(
            "emails", f"$[*] ? (@.value{nonblank_text})"
        )
        conditions.append(~sa.or_(has_member_email, has_google_email))

    if missing_address:
        address_fields = ("address1", "address2", "city", "province", "postal_code")
        has_member_address = sa.or_(
            *(
                _json_text_path_exists(
                    models.AccountMember.addresses,
                    f"$[*].{field} ? (@{nonblank_text})",
                )
                for field in address_fields
            )
        )
        google_address_fields = (
            models.GoogleContact.google_address1,
            models.GoogleContact.google_city,
            models.GoogleContact.google_province,
            models.GoogleContact.google_postal_code,
        )
        has_google_address = sa.exists(
            sa.select(1).where(
                models.GoogleContact.id == models.AccountMember.google_contact_id,
                sa.or_(
                    *(
                        sa.func.btrim(sa.func.coalesce(field, "")) != ""
                        for field in google_address_fields
                    )
                ),
            )
        )
        conditions.append(~sa.or_(has_member_address, has_google_address))

    if missing_dob:
        conditions.append(models.AccountMember.dob.is_(None))
    if missing_account:
        conditions.append(~active_link_exists)
        if not include_driver_only:
            conditions.append(~driver_role_exists)

    count_stmt = sa.select(sa.func.count(models.AccountMember.id))
    data_stmt = sa.select(models.AccountMember)
    if conditions:
        count_stmt = count_stmt.where(*conditions)
        data_stmt = data_stmt.where(*conditions)

    total = int(session.execute(count_stmt).scalar_one() or 0)
    members = (
        session.execute(
            data_stmt.order_by(
                models.AccountMember.last_name,
                models.AccountMember.first_name,
                models.AccountMember.company_name,
            )
            .offset((effective_page - 1) * effective_per_page)
            .limit(effective_per_page)
        )
        .scalars()
        .all()
    )

    member_ids = [member.id for member in members]
    gc_ids = {member.google_contact_id for member in members if member.google_contact_id}
    gc_map: dict[int, Any] = (
        {
            gc.id: gc
            for gc in session.execute(
                sa.select(models.GoogleContact).where(models.GoogleContact.id.in_(gc_ids))
            )
            .scalars()
            .all()
        }
        if gc_ids
        else {}
    )
    account_counts: dict[int, int] = (
        {
            int(row[0]): int(row[1])
            for row in session.execute(
                sa.select(
                    models.AccountMemberLink.member_id,
                    sa.func.count(models.AccountMemberLink.id),
                )
                .where(
                    models.AccountMemberLink.member_id.in_(member_ids),
                    models.AccountMemberLink.end_date.is_(None),
                )
                .group_by(models.AccountMemberLink.member_id)
            ).all()
        }
        if member_ids
        else {}
    )
    driver_member_ids: set[int] = set()
    if member_ids:
        member_id_set = set(member_ids)
        auto_contracts = (
            session.execute(
                sa.select(models.PolicyRewriteQuote.contract_data)
                .join(
                    models.LineOfBusiness,
                    models.LineOfBusiness.id == models.PolicyRewriteQuote.line_of_business_id,
                )
                .where(models.LineOfBusiness.coverage_type == "auto")
            )
            .scalars()
            .all()
        )
        for contract in auto_contracts:
            if not isinstance(contract, dict):
                continue
            for driver in contract.get("drivers") or []:
                if isinstance(driver, dict):
                    mid = driver.get("member_id")
                    if isinstance(mid, int) and mid in member_id_set:
                        driver_member_ids.add(mid)

    def _gc(member: Any) -> Any:
        return gc_map.get(member.google_contact_id) if member.google_contact_id else None

    def _has_phone(member: Any) -> bool:
        if any((p.get("number") or "").strip() for p in (member.phones or [])):
            return True
        gc = _gc(member)
        return bool(gc and any((p.get("value") or "").strip() for p in (gc.phone_numbers or [])))

    def _has_email(member: Any) -> bool:
        if any((e.get("email") or "").strip() for e in (member.emails or [])):
            return True
        gc = _gc(member)
        return bool(gc and any((e.get("value") or "").strip() for e in (gc.emails or [])))

    def _has_address(member: Any) -> bool:
        if any(
            any((v or "").strip() for k, v in (a or {}).items() if k not in ("type", "is_primary"))
            for a in (member.addresses or [])
        ):
            return True
        gc = _gc(member)
        return bool(
            gc
            and any(
                (getattr(gc, f) or "").strip()
                for f in ("google_address1", "google_city", "google_province", "google_postal_code")
            )
        )

    results: list[dict[str, Any]] = []
    for member in members:
        label = (
            member.company_name
            or f"{member.first_name or ''} {member.last_name or ''}".strip()
            or "(unnamed)"
        )
        acct_count = account_counts.get(member.id, 0)
        results.append(
            {
                "id": member.id,
                "name": label,
                "is_entity": bool(member.company_name),
                "phones": member.phones or [],
                "emails": member.emails or [],
                "addresses": member.addresses or [],
                "created_at": member.created_at.isoformat() if member.created_at else None,
                "account_count": acct_count,
                "has_google_contact": member.google_contact_id is not None,
                "has_phone": _has_phone(member),
                "has_email": _has_email(member),
                "has_address": _has_address(member),
                "has_dob": member.dob is not None,
                "is_driver_only": member.id in driver_member_ids and acct_count == 0,
            }
        )

    return {
        "members": results,
        "total": total,
        "page": effective_page,
        "per_page": effective_per_page,
    }


# ---------------------------------------------------------------------------
# Global Member Detail, Update, Merge & Permanent Delete
# ---------------------------------------------------------------------------


def get_member_detail(
    session: Session,
    *,
    user: models.User,
    member_id: int,
) -> dict[str, Any]:
    member: Any = session.get(models.AccountMember, member_id)
    if member is None or not _member_accessible(user, member, session=session):
        raise CrmServiceError("Member not found.", status_code=404)

    data = _dump_member(member)

    accounts: list[dict[str, Any]] = []
    for link in sorted(member.account_links, key=lambda row: row.created_at, reverse=True):
        acct = link.client
        if acct is None or not account_in_scope(user, acct):
            continue
        accounts.append(
            {
                "link_id": link.id,
                "customer_code": acct.customer_code,
                "name": acct.name,
                "customer_type": acct.customer_type,
                "active": acct.active,
                "member_type": link.member_type,
                "relationship": link.relationship,
                "is_primary": link.is_primary,
                "end_date": link.end_date.isoformat() if link.end_date else None,
            }
        )
    data["accounts"] = accounts

    policy_roles: list[dict[str, Any]] = []
    rewrite_quotes = _rewrite_quotes_for_member(session, member_id)
    lob_ids = {q.line_of_business_id for q in rewrite_quotes if q.line_of_business_id}
    lobs_by_id = (
        {
            lob.id: lob
            for lob in session.execute(
                sa.select(models.LineOfBusiness).where(models.LineOfBusiness.id.in_(lob_ids))
            )
            .scalars()
            .all()
        }
        if lob_ids
        else {}
    )
    acct_codes = {q.client_customer_code for q in rewrite_quotes if q.client_customer_code}
    accts_by_code = (
        {
            a.customer_code: a
            for a in session.execute(
                sa.select(models.Account).where(models.Account.customer_code.in_(acct_codes))
            )
            .scalars()
            .all()
        }
        if acct_codes
        else {}
    )
    for quote in rewrite_quotes:
        raw_named = quote.named_insureds if isinstance(quote.named_insureds, list) else []
        named_ids: list[int] = []
        for entry in raw_named:
            if isinstance(entry, int) and not isinstance(entry, bool):
                named_ids.append(entry)
            elif (
                isinstance(entry, dict)
                and isinstance(entry.get("member_id"), int)
                and not isinstance(entry.get("member_id"), bool)
            ):
                named_ids.append(int(entry["member_id"]))
        is_named = member_id in named_ids
        lob = lobs_by_id.get(quote.line_of_business_id) if quote.line_of_business_id else None
        coverage_type = (lob.coverage_type or "").lower() if lob else ""
        contract = quote.contract_data if isinstance(quote.contract_data, dict) else {}
        matched_drivers = (
            [
                d
                for d in (contract.get("drivers") or [])
                if isinstance(d, dict) and _is_exact_member_id(d.get("member_id"), member_id)
            ]
            if coverage_type == "auto"
            else []
        )
        if not is_named and not matched_drivers:
            continue
        acct = accts_by_code.get(quote.client_customer_code)
        if acct is not None and not account_in_scope(user, acct):
            continue
        lob_name = lob.name if lob else (coverage_type.title() if coverage_type else None)
        is_active = quote.status == "issued"
        if is_named:
            policy_roles.append(
                {
                    "policy_id": quote.id,
                    "policy_kind": "policy_rewrite",
                    "auto_policy_id": None,
                    "removed_date": None,
                    "policy_number": quote.policy_number,
                    "customer_code": quote.client_customer_code,
                    "client_name": acct.name if acct else None,
                    "line_of_business": lob_name,
                    "role_type": "insured",
                    "role": "primary" if named_ids and named_ids[0] == member_id else "named_insured",
                    "is_active": is_active,
                }
            )
        for drv in matched_drivers:
            removed_date = drv.get("removed_date")
            policy_roles.append(
                {
                    "policy_id": quote.id,
                    "policy_kind": "policy_rewrite",
                    "auto_policy_id": None,
                    "policy_number": quote.policy_number,
                    "customer_code": quote.client_customer_code,
                    "client_name": acct.name if acct else None,
                    "line_of_business": lob_name or "Auto",
                    "role_type": "driver",
                    "role": drv.get("role") or "driver",
                    "is_active": bool(not removed_date and is_active),
                    "removed_date": removed_date,
                }
            )
    data["policy_roles"] = policy_roles
    return data


def update_member_global(
    session: Session,
    *,
    actor: models.User,
    member_id: int,
    body: dict[str, Any],
) -> dict[str, Any]:
    existing = session.get(models.AccountMember, member_id)
    if existing is None or not _member_accessible(actor, existing, session=session, require_all_links=True):
        raise CrmServiceError("Member not found.", status_code=404)

    profile_payload = {k: body[k] for k in _PROFILE_FIELDS if k in body}
    folder_changes: dict = {}
    try:
        expected_version = required_version(body)
        member = member_service.update_profile(
            member_id,
            profile_payload,
            member_version=expected_version,
            folder_changes=folder_changes,
        )
        session.commit()
    except DomainValidationError:
        session.rollback()
        raise
    except member_service.MemberLinkNotFoundError as exc:
        session.rollback()
        raise CrmServiceError("Member not found.", status_code=404) from exc

    _sync_account_directories(session, folder_changes)
    logger.info("crm.member.updated_global", member_id=member_id, actor_id=actor.id)
    return _dump_member(member)


def preview_member_merge(
    session: Session,
    *,
    user: models.User,
    survivor_id: int,
    duplicate_id: int,
) -> dict[str, Any]:
    from app.services.merge_service import member_merge_plan

    if survivor_id == duplicate_id:
        raise CrmServiceError(
            "Cannot merge a member with itself.",
            status_code=400,
            error="Invalid merge",
        )

    survivor: Any = session.get(models.AccountMember, survivor_id)
    duplicate: Any = session.get(models.AccountMember, duplicate_id)
    if (
        survivor is None
        or duplicate is None
        or not _member_accessible(user, survivor, session=session, require_all_links=True)
        or not _member_accessible(user, duplicate, session=session, require_all_links=True)
    ):
        raise CrmServiceError("Member not found.", status_code=404)

    contact_preview = member_merge_plan(survivor, duplicate)[0]

    field_diffs: list[dict[str, Any]] = []
    for field in _MERGE_SCALAR_FIELDS:
        sv, dv = getattr(survivor, field), getattr(duplicate, field)
        sv_s = sv.isoformat() if hasattr(sv, "isoformat") else sv
        dv_s = dv.isoformat() if hasattr(dv, "isoformat") else dv
        if sv_s != dv_s and (sv_s or dv_s):
            field_diffs.append({"field": field, "survivor_value": sv_s, "duplicate_value": dv_s})

    survivor_accounts = _active_accounts_for(survivor, user=user)
    duplicate_accounts = _active_accounts_for(duplicate, user=user)
    overlapping = sorted(
        {a["customer_code"] for a in survivor_accounts}
        & {a["customer_code"] for a in duplicate_accounts}
    )

    return {
        **contact_preview,
        "survivor": _dump_member(survivor),
        "duplicate": _dump_member(duplicate),
        "field_diffs": field_diffs,
        "duplicate_accounts": duplicate_accounts,
        "overlapping_account_codes": overlapping,
        "duplicate_policy_insured_count": contact_preview["duplicate_policy_insured_count"],
        "duplicate_policy_driver_count": contact_preview["duplicate_policy_driver_count"],
        "role_collisions": contact_preview["role_collisions"],
        "duplicate_has_google_contact": duplicate.google_contact_id is not None,
        "survivor_has_google_contact": survivor.google_contact_id is not None,
    }


def execute_member_merge(
    session: Session,
    *,
    actor: models.User,
    survivor_id: int,
    duplicate_id: int,
    survivor_version: int,
    duplicate_version: int,
    overrides: dict[str, Any],
    primary_choices: dict[str, int],
    preview_token: str | None,
) -> dict[str, Any]:
    from app.services.merge_service import (
        MergePreviewChanged,
        lock_member_merge_accounts,
        member_merge_plan,
        merge_members,
    )

    if duplicate_id == survivor_id:
        raise CrmServiceError(
            "Cannot merge a member with itself.",
            status_code=400,
            error="Invalid merge",
        )

    locked_codes = lock_member_merge_accounts([survivor_id, duplicate_id])
    members = (
        session.execute(
            sa.select(models.AccountMember)
            .where(models.AccountMember.id.in_([survivor_id, duplicate_id]))
            .order_by(models.AccountMember.id)
            .execution_options(populate_existing=True)
            .with_for_update()
        )
        .scalars()
        .all()
    )
    by_id = {row.id: row for row in members}
    if len(by_id) != 2:
        session.rollback()
        raise CrmServiceError("Member not found.", status_code=404)

    survivor, duplicate = by_id[survivor_id], by_id[duplicate_id]
    if (
        not _member_accessible(actor, survivor, session=session, require_all_links=True)
        or not _member_accessible(actor, duplicate, session=session, require_all_links=True)
    ):
        session.rollback()
        raise CrmServiceError("Member not found.", status_code=404)

    check_version(survivor, survivor_version)
    check_version(duplicate, duplicate_version)

    folder_changes: dict = {}
    try:
        plan = member_merge_plan(survivor, duplicate, lock=True)
        if any(link.customer_code not in locked_codes for link in plan[2]["account_links"]):
            raise MergePreviewChanged(
                "Member Account links changed. Reload the preview and review it again."
            )
        merge_members(
            survivor,
            duplicate,
            plan,
            overrides,
            primary_choices,
            preview_token,
            folder_changes=folder_changes,
        )
        session.commit()
    except MergePreviewChanged as exc:
        session.rollback()
        raise CrmServiceError(
            str(exc),
            status_code=400,
            error="Merge preview changed",
        ) from exc
    except DomainValidationError as exc:
        session.rollback()
        raise CrmServiceError(
            "Review the merge contact selections.",
            status_code=422,
            error="Validation failed",
            details=exc.details,
        ) from exc

    _sync_account_directories(session, folder_changes)
    logger.info(
        "crm.member.merged",
        survivor_id=survivor_id,
        duplicate_id=duplicate_id,
        actor_id=actor.id,
    )
    return _dump_member(survivor)


def delete_member_global(
    session: Session,
    *,
    actor: models.User,
    member_id: int,
    body: dict[str, Any],
) -> None:
    expected_version = required_version(body)
    member: Any = session.execute(
        sa.select(models.AccountMember)
        .where(models.AccountMember.id == member_id)
        .execution_options(populate_existing=True)
        .with_for_update()
    ).scalar_one_or_none()
    if member is None or not _member_accessible(actor, member, session=session, require_all_links=True):
        raise CrmServiceError("Member not found.", status_code=404)

    check_version(member, expected_version)

    account_link_count = len(member.account_links)
    policy_insured_count, driver_count = _member_rewrite_history_counts(session, member.id)
    if account_link_count or policy_insured_count or driver_count:
        raise CrmServiceError(
            "This member has account, policy, or driver history and cannot be permanently deleted.",
            status_code=400,
            error="Cannot delete",
            details={
                "account_link_count": account_link_count,
                "policy_insured_count": policy_insured_count,
                "driver_count": driver_count,
            },
        )

    snapshot = _dump_member(member)
    create_audit_log(
        db,
        operation="delete",
        entity_type="member",
        entity_id=str(member.id),
        changes={"deleted_member": snapshot},
        note="Permanently deleted unreferenced global Member.",
    )
    session.delete(member)
    session.commit()
    logger.info("crm.member.deleted_global", member_id=member_id, actor_id=actor.id)


# ---------------------------------------------------------------------------
# Account-Scoped Member Link CRUD (/api/accounts/{code}/members/*)
# ---------------------------------------------------------------------------


def list_account_members(
    session: Session,
    *,
    user: models.User,
    customer_code: str,
) -> list[dict[str, Any]]:
    _get_scoped_account(session, user=user, customer_code=customer_code)
    rows = session.execute(
        sa.select(models.AccountMemberLink, models.AccountMember)
        .join(models.AccountMember, models.AccountMemberLink.member_id == models.AccountMember.id)
        .where(
            models.AccountMemberLink.customer_code == customer_code,
            models.AccountMemberLink.end_date.is_(None),
        )
        .order_by(models.AccountMemberLink.is_primary.desc(), models.AccountMemberLink.created_at)
    ).all()
    return [_serialize_member_with_link(member, link) for link, member in rows]


def create_or_link_account_member(
    session: Session,
    *,
    actor: models.User,
    customer_code: str,
    body: dict[str, Any],
) -> dict[str, Any]:
    _get_scoped_account(session, user=actor, customer_code=customer_code)

    raw_member_id = body.get("member_id")
    if isinstance(raw_member_id, int) and not isinstance(raw_member_id, bool):
        existing_member = session.get(models.AccountMember, raw_member_id)
        if existing_member is None or not _member_accessible(actor, existing_member, session=session):
            raise CrmServiceError("Member not found.", status_code=404)

    folder_changes: dict = {}
    try:
        account_version = required_version(body, "account_version")
        member, link = member_service.create_link(
            customer_code, body, account_version, folder_changes=folder_changes,
        )
        if link is None:
            session.rollback()
            raise CrmServiceError(
                "This member is already linked to this account.",
                status_code=409,
                error="Already linked",
            )
        session.commit()
    except DomainValidationError:
        session.rollback()
        raise
    except member_service.MemberLinkNotFoundError as exc:
        session.rollback()
        raise CrmServiceError("Not found.", status_code=404) from exc

    _sync_account_directories(session, folder_changes)
    logger.info(
        "crm.member.linked_to_account",
        customer_code=customer_code,
        member_id=member.id,
        actor_id=actor.id,
    )
    return _serialize_member_with_link(member, link)


def update_account_member(
    session: Session,
    *,
    actor: models.User,
    customer_code: str,
    member_id: int,
    body: dict[str, Any],
) -> dict[str, Any]:
    _get_scoped_account(session, user=actor, customer_code=customer_code)
    link = session.execute(
        sa.select(models.AccountMemberLink).where(
            models.AccountMemberLink.customer_code == customer_code,
            models.AccountMemberLink.member_id == member_id,
            models.AccountMemberLink.end_date.is_(None),
        )
    ).scalar_one_or_none()
    existing_member = session.get(models.AccountMember, member_id)
    if link is None or existing_member is None:
        raise CrmServiceError("Member link not found.", status_code=404)

    profile_payload = {k: body[k] for k in _PROFILE_FIELDS if k in body}
    link_payload = {k: body[k] for k in _LINK_FIELDS if k in body}
    if profile_payload and not _member_accessible(
        actor, existing_member, session=session, require_all_links=True
    ):
        raise CrmServiceError(
            "Cannot modify profile of a member shared with accounts outside your scope.",
            status_code=403,
            error="Forbidden",
        )

    folder_changes: dict = {}
    try:
        member_version = required_version(body, "member_version") if profile_payload else None
        account_version = required_version(body, "account_version") if link_payload else None
        if not profile_payload and not link_payload:
            raise DomainValidationError(
                {"_schema": ["No Member or relationship changes were provided."]}
            )
        member = member_service.update_profile(
            member_id,
            profile_payload,
            customer_code,
            link_payload,
            member_version=member_version,
            account_version=account_version,
            folder_changes=folder_changes,
        )
        session.commit()
    except DomainValidationError:
        session.rollback()
        raise
    except member_service.MemberLinkNotFoundError as exc:
        session.rollback()
        raise CrmServiceError("Member link not found.", status_code=404) from exc

    _sync_account_directories(session, folder_changes)
    refreshed_link = session.execute(
        sa.select(models.AccountMemberLink).where(
            models.AccountMemberLink.customer_code == customer_code,
            models.AccountMemberLink.member_id == member_id,
            models.AccountMemberLink.end_date.is_(None),
        )
    ).scalar_one()

    logger.info(
        "crm.member.updated_on_account",
        customer_code=customer_code,
        member_id=member_id,
        actor_id=actor.id,
    )
    return _serialize_member_with_link(member, refreshed_link)


def unlink_account_member(
    session: Session,
    *,
    actor: models.User,
    customer_code: str,
    member_id: int,
    body: dict[str, Any],
) -> None:
    _get_scoped_account(session, user=actor, customer_code=customer_code)
    link = session.execute(
        sa.select(models.AccountMemberLink).where(
            models.AccountMemberLink.customer_code == customer_code,
            models.AccountMemberLink.member_id == member_id,
            models.AccountMemberLink.end_date.is_(None),
        )
    ).scalar_one_or_none()
    if link is None:
        raise CrmServiceError("Member link not found.", status_code=404)

    folder_changes: dict = {}
    try:
        account_version = required_version(body, "account_version")
        member_service.end_link(
            customer_code, member_id, account_version, folder_changes=folder_changes,
        )
        session.commit()
    except DomainValidationError:
        session.rollback()
        raise
    except member_service.MemberLinkNotFoundError as exc:
        session.rollback()
        raise CrmServiceError("Member link not found.", status_code=404) from exc

    _sync_account_directories(session, folder_changes)
    logger.info(
        "crm.member.unlinked_from_account",
        customer_code=customer_code,
        member_id=member_id,
        actor_id=actor.id,
    )


# ---------------------------------------------------------------------------
# Member Relationship Types (/api/member-relationship-types/*)
# ---------------------------------------------------------------------------


def list_relationship_types(
    session: Session,
    *,
    active_only: bool = True,
) -> list[dict[str, Any]]:
    stmt = sa.select(models.MemberRelationshipType)
    if active_only:
        stmt = stmt.where(models.MemberRelationshipType.is_active.is_(True))
    rows = (
        session.execute(
            stmt.order_by(
                models.MemberRelationshipType.sort_order,
                models.MemberRelationshipType.label,
            )
        )
        .scalars()
        .all()
    )
    return [_serialize_relationship_type(row) for row in rows]


def create_relationship_type(
    session: Session,
    *,
    actor: models.User,
    payload: dict[str, Any],
) -> dict[str, Any]:
    row = _RelationshipTypeModel(**payload)
    session.add(row)
    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        raise CrmServiceError(
            f"Relationship type code '{payload.get('code')}' already exists.",
            status_code=409,
            error="Conflict",
        ) from exc

    create_audit_log(
        db,
        operation="create",
        entity_type="member_relationship_type",
        entity_id=str(row.id),
        changes={"created": _serialize_relationship_type(row)},
    )
    session.commit()
    logger.info(
        "crm.member_relationship_type.created",
        relationship_type_id=row.id,
        code=row.code,
        actor_id=actor.id,
    )
    return _serialize_relationship_type(row)


def update_relationship_type(
    session: Session,
    *,
    actor: models.User,
    type_id: int,
    updates: dict[str, Any],
) -> dict[str, Any]:
    row = session.get(models.MemberRelationshipType, type_id)
    if row is None:
        raise CrmServiceError("Relationship type not found.", status_code=404)

    before = _serialize_relationship_type(row)
    for key, value in updates.items():
        setattr(row, key, value)
    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        raise CrmServiceError(
            f"Relationship type code '{updates.get('code')}' already exists.",
            status_code=409,
            error="Conflict",
        ) from exc

    after = _serialize_relationship_type(row)
    if before != after:
        create_audit_log(
            db,
            operation="update",
            entity_type="member_relationship_type",
            entity_id=str(row.id),
            changes={"before": before, "after": after},
        )
    session.commit()
    logger.info(
        "crm.member_relationship_type.updated",
        relationship_type_id=row.id,
        actor_id=actor.id,
    )
    return after


def delete_relationship_type(
    session: Session,
    *,
    actor: models.User,
    type_id: int,
) -> None:
    row = session.get(models.MemberRelationshipType, type_id)
    if row is None:
        raise CrmServiceError("Relationship type not found.", status_code=404)

    snapshot = _serialize_relationship_type(row)
    create_audit_log(
        db,
        operation="delete",
        entity_type="member_relationship_type",
        entity_id=str(row.id),
        changes={"deleted": snapshot},
    )
    session.delete(row)
    session.commit()
    logger.info(
        "crm.member_relationship_type.deleted",
        relationship_type_id=type_id,
        actor_id=actor.id,
    )
