"""Consolidated IAM service: Users, Roles, Access Controls, Sessions, and Audit Logs."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any, cast

import sqlalchemy as sa
from sqlalchemy.orm import Session, joinedload

import models
from app.extensions import db
from app.observability import get_logger
from app.utils.core.audit import create_audit_log
from app.utils.core.password import hash_password, verify_password

from .oidc import list_enabled_providers
from .permissions import (
    resolve_effective_access,
    role_permissions,
    validate_permission_keys,
)
from .rbac import user_is_admin

logger = get_logger(__name__)

IAM_AUDIT_OPERATIONS: frozenset[str] = frozenset({
    "user_create",
    "user_update",
    "user_self_update",
    "user_delete",
    "user_password_reset",
    "user_password_change",
    "user_branch_access_update",
    "role_create",
    "role_update",
    "role_delete",
    "session_revoke",
})


class IamError(Exception):
    """Typed IAM service error carrying an HTTP status code."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _naive_utc_now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def _iso_date(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC).isoformat().replace("+00:00", "Z")
        return value.astimezone(UTC).isoformat().replace("+00:00", "Z")
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


def _active_session_counts(session: Session, user_ids: list[int]) -> dict[int, int]:
    if not user_ids:
        return {}
    now = _naive_utc_now()
    rows = session.execute(
        sa.select(models.RefreshToken.user_id, sa.func.count(models.RefreshToken.id))
        .where(
            models.RefreshToken.user_id.in_(user_ids),
            models.RefreshToken.revoked.is_(False),
            models.RefreshToken.expires_at > now,
        )
        .group_by(models.RefreshToken.user_id)
    ).all()
    return {int(uid): int(count) for uid, count in rows}


def serialize_role(role: models.Role, *, user_count: int = 0) -> dict[str, Any]:
    return {
        "id": role.id,
        "name": role.name,
        "description": role.description,
        "permissions": role_permissions(role),
        "user_count": user_count,
        "is_system": role.name.lower() == "admin",
    }


def _resolve_org_names(
    session: Session,
    users: list[models.User],
) -> tuple[dict[int, str], dict[int, str]]:
    brokerage_ids: set[int] = set()
    branch_ids: set[int] = set()
    for user in users:
        if user.brokerage_id:
            brokerage_ids.add(int(user.brokerage_id))
        if user.branch_id:
            branch_ids.add(int(user.branch_id))
        for bid in user.accessible_branch_ids or ():
            branch_ids.add(int(bid))

    brokerage_names: dict[int, str] = {}
    if brokerage_ids:
        rows = session.execute(
            sa.select(models.Brokerage.id, models.Brokerage.name).where(
                models.Brokerage.id.in_(brokerage_ids)
            )
        ).all()
        brokerage_names = {int(bid): str(name) for bid, name in rows}

    branch_names: dict[int, str] = {}
    if branch_ids:
        rows = session.execute(
            sa.select(models.Branch.id, models.Branch.name).where(
                models.Branch.id.in_(branch_ids)
            )
        ).all()
        branch_names = {int(bid): str(name) for bid, name in rows}

    return brokerage_names, branch_names


def _clean_opt_str(value: Any) -> str | None:
    if value is None:
        return None
    cleaned = str(value).strip()
    return cleaned or None


def _apply_phone_fields(
    pi: Any,
    data: dict[str, Any],
    *,
    allow_legacy_phone: bool = False,
) -> dict[str, Any]:
    """Update office/mobile phones & primary_phone_type and keep ``pi.phone`` synced."""
    changes: dict[str, Any] = {}
    old_office = _clean_opt_str(pi.office_phone)
    old_mobile = _clean_opt_str(pi.mobile_phone)
    old_primary_type = _clean_opt_str(pi.primary_phone_type)
    old_phone = _clean_opt_str(pi.phone)

    next_office = _clean_opt_str(data["office_phone"]) if "office_phone" in data else old_office
    next_mobile = _clean_opt_str(data["mobile_phone"]) if "mobile_phone" in data else old_mobile
    requested_type = (
        _clean_opt_str(data["primary_phone_type"]) if "primary_phone_type" in data else old_primary_type
    )

    if (
        allow_legacy_phone
        and "phone" in data
        and "office_phone" not in data
        and "mobile_phone" not in data
    ):
        legacy_phone = _clean_opt_str(data["phone"])
        if requested_type == "mobile":
            next_mobile = legacy_phone
        else:
            next_office = legacy_phone
            if legacy_phone and not requested_type:
                requested_type = "office"

    if requested_type == "mobile" and not next_mobile:
        if "primary_phone_type" in data and data["primary_phone_type"] == "mobile":
            raise IamError("Enter a mobile phone number before setting it as primary.", 400)
        requested_type = "office" if next_office else None
    elif requested_type == "office" and not next_office:
        if "primary_phone_type" in data and data["primary_phone_type"] == "office":
            raise IamError("Enter an office phone number before setting it as primary.", 400)
        requested_type = "mobile" if next_mobile else None

    if not requested_type:
        if next_mobile and not next_office:
            requested_type = "mobile"
        elif next_office:
            requested_type = "office"
        elif next_mobile:
            requested_type = "mobile"

    next_phone = next_mobile if requested_type == "mobile" else (next_office or next_mobile)

    if next_office != old_office:
        changes["office_phone"] = {"old": old_office, "new": next_office}
        pi.office_phone = next_office
    if next_mobile != old_mobile:
        changes["mobile_phone"] = {"old": old_mobile, "new": next_mobile}
        pi.mobile_phone = next_mobile
    if requested_type != old_primary_type:
        changes["primary_phone_type"] = {"old": old_primary_type, "new": requested_type}
        pi.primary_phone_type = requested_type
    if next_phone != old_phone:
        changes["phone"] = {"old": old_phone, "new": next_phone}
        pi.phone = next_phone

    return changes


def serialize_iam_user(
    user: models.User,
    *,
    active_sessions: int = 0,
    brokerage_names: dict[int, str] | None = None,
    branch_names: dict[int, str] | None = None,
) -> dict[str, Any]:
    pi = user.personal_info
    roles: list[Any] = list(getattr(user, "roles", ()) or ())
    b_names = brokerage_names or {}
    br_names = branch_names or {}
    accessible_ids = [int(bid) for bid in (user.accessible_branch_ids or [])]
    accessible_branch_refs = [
        {"id": bid, "name": br_names.get(bid, f"Branch #{bid}")} for bid in accessible_ids
    ]
    resolved_office = _clean_opt_str(pi.office_phone) if pi else None
    resolved_mobile = _clean_opt_str(pi.mobile_phone) if pi else None
    resolved_phone = _clean_opt_str(pi.phone) if pi else None
    if pi and not resolved_office and not resolved_mobile and resolved_phone:
        resolved_office = resolved_phone
    resolved_primary_type = _clean_opt_str(pi.primary_phone_type) if pi else None
    if not resolved_primary_type:
        if resolved_mobile and not resolved_office:
            resolved_primary_type = "mobile"
        elif resolved_office:
            resolved_primary_type = "office"
    return {
        "id": user.id,
        "email": user.email,
        "username": user.username,
        "active": bool(user.active),
        "is_admin": bool(user.is_admin),
        "confirmed_at": _iso_date(user.confirmed_at),
        "created_at": _iso_date(user.created_at),
        "brokerage_id": user.brokerage_id,
        "brokerage_name": b_names.get(int(user.brokerage_id)) if user.brokerage_id else None,
        "branch_id": user.branch_id,
        "branch_name": br_names.get(int(user.branch_id)) if user.branch_id else None,
        "user_level": user.user_level,
        "department": user.department,
        "employment_type": user.employment_type,
        "hire_date": _iso_date(user.hire_date),
        "termination_date": _iso_date(user.termination_date),
        "employee_number": user.employee_number,
        "reports_to_user_id": user.reports_to_user_id,
        "license_number": user.license_number,
        "license_expiry": _iso_date(user.license_expiry),
        "license_province": user.license_province,
        "base_salary": float(user.base_salary) if user.base_salary is not None else None,
        "can_manage_branches": bool(user.can_manage_branches),
        "can_view_all_clients": bool(user.can_view_all_clients),
        "accessible_branch_ids": accessible_ids,
        "accessible_branches": accessible_branch_refs,
        "monthly_target_policies": user.monthly_target_policies,
        "monthly_target_revenue": (
            float(user.monthly_target_revenue) if user.monthly_target_revenue is not None else None
        ),
        "first_name": pi.first_name if pi else None,
        "middle_name": pi.middle_name if pi else None,
        "last_name": pi.last_name if pi else None,
        "personal_info": (
            {
                "id": pi.id,
                "first_name": pi.first_name,
                "middle_name": pi.middle_name,
                "last_name": pi.last_name,
                "full_name": pi.full_name or None,
                "business_name": pi.business_name,
                "email": pi.email,
                "phone": resolved_phone,
                "office_phone": resolved_office,
                "mobile_phone": resolved_mobile,
                "primary_phone_type": resolved_primary_type,
                "address": pi.address,
                "city": pi.city,
                "province": pi.province,
                "postal_code": pi.postal_code,
                "country": pi.country,
                "timezone": pi.timezone,
                "has_spouse": bool(pi.has_spouse),
                "num_dependent_children": pi.num_dependent_children,
            }
            if pi
            else None
        ),
        "roles": [
            {
                "id": r.id,
                "name": r.name,
                "description": r.description,
                "permissions": role_permissions(r),
            }
            for r in roles
        ],
        "google_linked": bool(user.google_sub),
        "google_login_email": user.google_login_email,
        "active_sessions": active_sessions,
        "effective_access": resolve_effective_access(user),
    }


def serialize_iam_user_directory(
    user: models.User,
    *,
    brokerage_names: dict[int, str] | None = None,
    branch_names: dict[int, str] | None = None,
) -> dict[str, Any]:
    """Minimal directory projection for non-admin colleagues (redacts HR, salary & PII)."""
    pi = getattr(user, "personal_info", None)
    b_names = brokerage_names or {}
    br_names = branch_names or {}
    return {
        "id": user.id,
        "email": user.email,
        "username": user.username,
        "active": bool(user.active),
        "is_admin": bool(user.is_admin),
        "brokerage_id": user.brokerage_id,
        "brokerage_name": b_names.get(int(user.brokerage_id)) if user.brokerage_id else None,
        "branch_id": user.branch_id,
        "branch_name": br_names.get(int(user.branch_id)) if user.branch_id else None,
        "user_level": user.user_level,
        "department": user.department,
        "first_name": pi.first_name if pi else None,
        "middle_name": pi.middle_name if pi else None,
        "last_name": pi.last_name if pi else None,
        "effective_access": {
            "scope": "none",
            "scope_label": "Directory entry",
            "accessible_branch_ids": [],
            "permissions": [],
            "warnings": [],
        },
    }


def _count_other_active_admins(session: Session, *, exclude_user_id: int) -> int:
    others = session.execute(
        sa.select(models.User).where(
            models.User.active.is_(True),
            models.User.id != exclude_user_id,
        )
    ).scalars().all()
    return sum(1 for u in others if user_is_admin(u))


def _revoke_all_user_refresh_tokens(
    session: Session,
    user_id: int,
    *,
    exclude_jti: str | None = None,
) -> int:
    from app.services.auth.token_blacklist_cache import mark_session_revoked_in_cache

    select_stmt = sa.select(models.RefreshToken.jti, models.RefreshToken.expires_at).where(
        models.RefreshToken.user_id == user_id,
        models.RefreshToken.revoked.is_(False),
    )
    stmt = (
        sa.update(models.RefreshToken)
        .where(
            models.RefreshToken.user_id == user_id,
            models.RefreshToken.revoked.is_(False),
        )
        .values(revoked=True)
    )
    if exclude_jti:
        select_stmt = select_stmt.where(models.RefreshToken.jti != exclude_jti)
        stmt = stmt.where(models.RefreshToken.jti != exclude_jti)
    active_rows = session.execute(select_stmt).all()
    result: Any = session.execute(stmt)
    for row_jti, row_exp in active_rows:
        mark_session_revoked_in_cache(str(row_jti), row_exp)
    return int(getattr(result, "rowcount", 0) or 0)


def _validate_org_assignment(
    session: Session,
    *,
    brokerage_id: int | None,
    branch_id: int | None,
) -> tuple[int | None, int | None]:
    if brokerage_id is not None and session.get(models.Brokerage, brokerage_id) is None:
        raise IamError(f"Brokerage ID {brokerage_id} not found.", 400)
    if branch_id is not None:
        branch = session.get(models.Branch, branch_id)
        if branch is None:
            raise IamError(f"Branch ID {branch_id} not found.", 400)
        if brokerage_id is not None and branch.brokerage_id != brokerage_id:
            raise IamError("Selected branch does not belong to the selected brokerage.", 400)
        if brokerage_id is None:
            brokerage_id = int(branch.brokerage_id)
    return brokerage_id, branch_id


def _validate_branch_ids(session: Session, branch_ids: list[int]) -> list[int]:
    unique = sorted({int(bid) for bid in branch_ids})
    if not unique:
        return []
    found = set(
        session.execute(
            sa.select(models.Branch.id).where(models.Branch.id.in_(unique))
        ).scalars().all()
    )
    missing = sorted(set(unique) - found)
    if missing:
        raise IamError(f"Branch ID(s) not found: {', '.join(map(str, missing))}", 400)
    return unique


def _load_roles_by_ids(session: Session, role_ids: list[int]) -> list[models.Role]:
    unique = sorted({int(rid) for rid in role_ids})
    if not unique:
        return []
    roles = list(
        session.execute(
            sa.select(models.Role).where(models.Role.id.in_(unique))
        ).scalars().all()
    )
    if len(roles) != len(unique):
        found = {r.id for r in roles}
        missing = sorted(set(unique) - found)
        raise IamError(f"Role ID(s) not found: {', '.join(map(str, missing))}", 400)
    return roles


# ---------------------------------------------------------------------------
# Users CRUD & Access Management
# ---------------------------------------------------------------------------


def list_users(
    session: Session,
    *,
    search: str = "",
    active: bool | None = None,
    role: str = "",
    brokerage_id: int | None = None,
    scope: str = "",
    page: int = 1,
    per_page: int = 50,
) -> dict[str, Any]:
    stmt = sa.select(models.User)
    if search:
        pattern = f"%{search}%"
        stmt = stmt.where(
            sa.or_(
                models.User.email.ilike(pattern),
                models.User.username.ilike(pattern),
            )
        )
    if active is not None:
        stmt = stmt.where(models.User.active.is_(active))
    if brokerage_id is not None:
        stmt = stmt.where(models.User.brokerage_id == brokerage_id)
    if role:
        stmt = (
            stmt.join(models.roles_users, models.User.id == models.roles_users.c.user_id)
            .join(models.Role, models.Role.id == models.roles_users.c.role_id)
            .where(models.Role.name == role)
        )

    stmt = stmt.order_by(models.User.created_at.desc(), models.User.id.desc())
    all_rows = list(session.execute(stmt).scalars().unique().all())

    if scope:
        all_rows = [u for u in all_rows if resolve_effective_access(u)["scope"] == scope]

    total = len(all_rows)
    total_pages = max(1, (total + per_page - 1) // per_page) if total else 0
    offset = (page - 1) * per_page
    page_rows = all_rows[offset : offset + per_page]
    counts = _active_session_counts(session, [u.id for u in page_rows])
    brokerage_names, branch_names = _resolve_org_names(session, page_rows)

    return {
        "data": [
            serialize_iam_user(
                u,
                active_sessions=counts.get(u.id, 0),
                brokerage_names=brokerage_names,
                branch_names=branch_names,
            )
            for u in page_rows
        ],
        "total": total,
        "page": page,
        "per_page": per_page,
        "total_pages": total_pages,
    }


def get_user_detail(session: Session, user_id: int) -> dict[str, Any]:
    user = session.get(models.User, user_id)
    if user is None:
        raise IamError("User not found", 404)
    counts = _active_session_counts(session, [user.id])
    brokerage_names, branch_names = _resolve_org_names(session, [user])
    return serialize_iam_user(
        user,
        active_sessions=counts.get(user.id, 0),
        brokerage_names=brokerage_names,
        branch_names=branch_names,
    )


def create_user(
    session: Session,
    data: dict[str, Any],
    *,
    actor: models.User,
) -> dict[str, Any]:
    email = str(data["email"]).strip()
    username = (str(data["username"]).strip() or None) if data.get("username") else None

    if session.execute(
        sa.select(models.User.id).where(sa.func.lower(models.User.email) == email.lower())
    ).scalar_one_or_none():
        raise IamError("Email already exists", 409)
    if username and session.execute(
        sa.select(models.User.id).where(sa.func.lower(models.User.username) == username.lower())
    ).scalar_one_or_none():
        raise IamError("Username already exists", 409)

    brokerage_id, branch_id = _validate_org_assignment(
        session,
        brokerage_id=data.get("brokerage_id"),
        branch_id=data.get("branch_id"),
    )
    accessible_branches = _validate_branch_ids(session, data.get("accessible_branch_ids") or [])
    roles = _load_roles_by_ids(session, data.get("role_ids") or [])

    user = models.User()
    user.email = email
    user.username = username
    user.password = hash_password(data["password"])
    user.active = bool(data.get("active", True))
    user.is_admin = bool(data.get("is_admin", False))
    user.confirmed_at = _naive_utc_now() if data.get("confirmed", True) else None
    user.brokerage_id = brokerage_id
    user.branch_id = branch_id
    user.user_level = data.get("user_level")
    user.department = data.get("department")
    user.employment_type = data.get("employment_type")
    user.employee_number = data.get("employee_number")
    user.hire_date = data.get("hire_date")
    user.license_number = data.get("license_number")
    user.license_expiry = data.get("license_expiry")
    user.license_province = data.get("license_province")
    user.can_manage_branches = bool(data.get("can_manage_branches", False))
    user.can_view_all_clients = bool(data.get("can_view_all_clients", False))
    user.accessible_branch_ids = accessible_branches or None
    cast(Any, user).roles = roles

    session.add(user)
    session.flush()

    personal_create_fields = (
        "first_name",
        "middle_name",
        "last_name",
        "business_name",
        "phone",
        "office_phone",
        "mobile_phone",
        "primary_phone_type",
        "address",
        "city",
        "province",
        "postal_code",
        "country",
    )
    if any(data.get(f) for f in personal_create_fields):
        pi = models.PersonalInfo()
        pi.user_id = user.id
        pi.first_name = data.get("first_name") or ""
        pi.middle_name = data.get("middle_name") or ""
        pi.last_name = data.get("last_name") or ""
        for f in ("business_name", "address", "city", "province", "postal_code", "country"):
            if data.get(f) is not None:
                setattr(pi, f, _clean_opt_str(data.get(f)))
        _apply_phone_fields(pi, data, allow_legacy_phone=True)
        session.add(pi)

    create_audit_log(
        db,
        "user_create",
        "User",
        user.id,
        changes={
            "email": user.email,
            "username": user.username,
            "is_admin": user.is_admin,
            "active": user.active,
            "user_level": user.user_level,
            "brokerage_id": user.brokerage_id,
            "branch_id": user.branch_id,
            "roles": [r.name for r in roles],
        },
        note=f"Created by {actor.email}",
    )
    session.commit()
    logger.info("iam.user.created", target_user_id=user.id, actor_user_id=actor.id)
    brokerage_names, branch_names = _resolve_org_names(session, [user])
    return serialize_iam_user(
        user,
        active_sessions=0,
        brokerage_names=brokerage_names,
        branch_names=branch_names,
    )


def update_user(
    session: Session,
    user_id: int,
    data: dict[str, Any],
    *,
    actor: models.User,
) -> dict[str, Any]:
    user = session.get(models.User, user_id)
    if user is None:
        raise IamError("User not found", 404)

    changes: dict[str, Any] = {}
    was_active = bool(user.active)
    was_admin = user_is_admin(user)

    # Guardrails: prevent self-lockout and last-admin lockout.
    next_active = bool(data["active"]) if "active" in data else was_active
    next_is_admin_flag = bool(data["is_admin"]) if "is_admin" in data else bool(user.is_admin)
    next_roles = (
        _load_roles_by_ids(session, data["role_ids"] or [])
        if "role_ids" in data
        else list(getattr(user, "roles", ()) or ())
    )
    next_is_admin = next_is_admin_flag or any(r.name.lower() == "admin" for r in next_roles)

    if user.id == actor.id and not next_active:
        raise IamError("Cannot deactivate your own account.", 400)
    if user.id == actor.id and was_admin and not next_is_admin:
        raise IamError("Cannot remove your own administrator privileges.", 400)
    if (
        was_admin
        and (not next_active or not next_is_admin)
        and _count_other_active_admins(session, exclude_user_id=user.id) == 0
    ):
        raise IamError("Cannot deactivate or demote the last active administrator.", 400)

    if "email" in data and data["email"] is not None:
        new_email = str(data["email"]).strip()
        if new_email != user.email:
            exists = session.execute(
                sa.select(models.User.id).where(
                    sa.func.lower(models.User.email) == new_email.lower(),
                    models.User.id != user.id,
                )
            ).scalar_one_or_none()
            if exists is not None:
                raise IamError("Email already exists", 409)
            changes["email"] = {"old": user.email, "new": new_email}
            user.email = new_email

    if "username" in data:
        new_username = (str(data["username"]).strip() or None) if data["username"] else None
        if new_username != user.username:
            if new_username:
                exists = session.execute(
                    sa.select(models.User.id).where(
                        sa.func.lower(models.User.username) == new_username.lower(),
                        models.User.id != user.id,
                    )
                ).scalar_one_or_none()
                if exists is not None:
                    raise IamError("Username already exists", 409)
            changes["username"] = {"old": user.username, "new": new_username}
            user.username = new_username

    if "active" in data and next_active != was_active:
        changes["active"] = {"old": was_active, "new": next_active}
        user.active = next_active

    if "is_admin" in data and next_is_admin_flag != bool(user.is_admin):
        changes["is_admin"] = {"old": bool(user.is_admin), "new": next_is_admin_flag}
        user.is_admin = next_is_admin_flag

    if "role_ids" in data:
        old_role_names = sorted(r.name for r in (getattr(user, "roles", ()) or ()))
        new_role_names = sorted(r.name for r in next_roles)
        if old_role_names != new_role_names:
            changes["roles"] = {"old": old_role_names, "new": new_role_names}
        cast(Any, user).roles = next_roles

    if "accessible_branch_ids" in data:
        validated_branches = _validate_branch_ids(session, data["accessible_branch_ids"] or [])
        old_branches = sorted(user.accessible_branch_ids or [])
        if old_branches != validated_branches:
            changes["accessible_branch_ids"] = {"old": old_branches, "new": validated_branches}
        user.accessible_branch_ids = validated_branches or None

    if "reports_to_user_id" in data and data["reports_to_user_id"] is not None:
        manager_id = int(data["reports_to_user_id"])
        if manager_id == user.id:
            raise IamError("A user cannot report to themselves.", 400)
        if session.get(models.User, manager_id) is None:
            raise IamError(f"Manager user ID {manager_id} not found.", 400)

    if "brokerage_id" in data or "branch_id" in data:
        next_brokerage_id = data.get("brokerage_id", user.brokerage_id)
        next_branch_id = data.get("branch_id", user.branch_id)
        validated_brokerage_id, validated_branch_id = _validate_org_assignment(
            session,
            brokerage_id=next_brokerage_id,
            branch_id=next_branch_id,
        )
        data = {**data, "brokerage_id": validated_brokerage_id, "branch_id": validated_branch_id}

    direct_fields = (
        "brokerage_id",
        "branch_id",
        "user_level",
        "department",
        "employment_type",
        "employee_number",
        "hire_date",
        "termination_date",
        "reports_to_user_id",
        "license_number",
        "license_expiry",
        "license_province",
        "can_manage_branches",
        "can_view_all_clients",
        "monthly_target_policies",
    )
    for field in direct_fields:
        if field in data:
            old_val = getattr(user, field)
            new_val = data[field]
            if old_val != new_val:
                changes[field] = {
                    "old": _iso_date(old_val) if isinstance(old_val, (date, datetime)) else old_val,
                    "new": _iso_date(new_val) if isinstance(new_val, (date, datetime)) else new_val,
                }
                setattr(user, field, new_val)

    for decimal_field in ("base_salary", "monthly_target_revenue"):
        if decimal_field in data:
            old_val = getattr(user, decimal_field)
            new_val = Decimal(str(data[decimal_field])) if data[decimal_field] is not None else None
            if old_val != new_val:
                changes[decimal_field] = {
                    "old": str(old_val) if old_val is not None else None,
                    "new": str(new_val) if new_val is not None else None,
                }
                setattr(user, decimal_field, new_val)

    pi_text_fields = (
        "first_name",
        "middle_name",
        "last_name",
        "business_name",
        "address",
        "city",
        "province",
        "postal_code",
        "country",
    )
    pi_phone_fields = ("phone", "office_phone", "mobile_phone", "primary_phone_type")
    if any(f in data for f in (*pi_text_fields, *pi_phone_fields)):
        pi = user.personal_info
        if pi is None:
            pi = models.PersonalInfo()
            pi.user_id = user.id
            session.add(pi)
        for f in pi_text_fields:
            if f in data:
                old_pi_val = _clean_opt_str(getattr(pi, f))
                new_pi_val = _clean_opt_str(data[f])
                if old_pi_val != new_pi_val:
                    changes[f] = {"old": old_pi_val, "new": new_pi_val}
                    setattr(pi, f, new_pi_val)
        if any(f in data for f in pi_phone_fields):
            phone_changes = _apply_phone_fields(pi, data, allow_legacy_phone=True)
            changes.update(phone_changes)

    if was_active and not next_active:
        revoked = _revoke_all_user_refresh_tokens(session, user.id)
        changes["sessions_revoked"] = revoked

    if changes:
        create_audit_log(
            db,
            "user_update",
            "User",
            user.id,
            changes=changes,
            note=f"Updated by {actor.email}",
        )
    session.commit()
    logger.info("iam.user.updated", target_user_id=user.id, actor_user_id=actor.id, fields=sorted(changes))
    counts = _active_session_counts(session, [user.id])
    brokerage_names, branch_names = _resolve_org_names(session, [user])
    return serialize_iam_user(
        user,
        active_sessions=counts.get(user.id, 0),
        brokerage_names=brokerage_names,
        branch_names=branch_names,
    )


def deactivate_user(session: Session, user_id: int, *, actor: models.User) -> int:
    user = session.get(models.User, user_id)
    if user is None:
        raise IamError("User not found", 404)
    if actor.id == user.id:
        raise IamError("Cannot deactivate your own account", 400)
    if user_is_admin(user) and _count_other_active_admins(session, exclude_user_id=user.id) == 0:
        raise IamError("Cannot deactivate the last active administrator.", 400)

    user.active = False
    revoked = _revoke_all_user_refresh_tokens(session, user.id)
    create_audit_log(
        db,
        "user_delete",
        "User",
        user.id,
        changes={"active": False, "email": user.email, "sessions_revoked": revoked},
        note=f"Deactivated by {actor.email}",
    )
    session.commit()
    logger.info(
        "iam.user.deactivated",
        target_user_id=user.id,
        actor_user_id=actor.id,
        sessions_revoked=revoked,
    )
    return revoked


def admin_reset_password(
    session: Session,
    user_id: int,
    *,
    new_password: str,
    actor: models.User,
) -> int:
    user = session.get(models.User, user_id)
    if user is None:
        raise IamError("User not found", 404)

    user.password = hash_password(new_password)
    revoked = _revoke_all_user_refresh_tokens(session, user.id)
    create_audit_log(
        db,
        "user_password_reset",
        "User",
        user.id,
        changes={"user_email": user.email, "sessions_revoked": revoked},
        note=f"Password reset by {actor.email}",
    )
    session.commit()
    logger.info(
        "iam.user.password_reset",
        target_user_id=user.id,
        actor_user_id=actor.id,
        sessions_revoked=revoked,
    )
    return revoked


def update_branch_access(
    session: Session,
    user_id: int,
    *,
    accessible_branch_ids: list[int] | None,
    can_view_all_clients: bool | None,
    can_manage_branches: bool | None,
    actor: models.User,
) -> dict[str, Any]:
    user = session.get(models.User, user_id)
    if user is None:
        raise IamError("User not found", 404)

    changes: dict[str, Any] = {}
    if accessible_branch_ids is not None:
        validated = _validate_branch_ids(session, accessible_branch_ids)
        old_branches = sorted(user.accessible_branch_ids or [])
        if old_branches != validated:
            changes["accessible_branch_ids"] = {"old": old_branches, "new": validated}
        user.accessible_branch_ids = validated or None

    if can_view_all_clients is not None and bool(user.can_view_all_clients) != can_view_all_clients:
        changes["can_view_all_clients"] = {
            "old": bool(user.can_view_all_clients),
            "new": can_view_all_clients,
        }
        user.can_view_all_clients = can_view_all_clients

    if can_manage_branches is not None and bool(user.can_manage_branches) != can_manage_branches:
        changes["can_manage_branches"] = {
            "old": bool(user.can_manage_branches),
            "new": can_manage_branches,
        }
        user.can_manage_branches = can_manage_branches

    if changes:
        create_audit_log(
            db,
            "user_branch_access_update",
            "User",
            user.id,
            changes=changes,
            note=f"Branch access updated by {actor.email}",
        )
    session.commit()
    return {
        "user_id": user.id,
        "primary_branch_id": user.branch_id,
        "can_manage_branches": bool(user.can_manage_branches),
        "can_view_all_clients": bool(user.can_view_all_clients),
        "accessible_branches": list(user.accessible_branch_ids)
        if user.accessible_branch_ids
        else ([user.branch_id] if user.branch_id else []),
        "effective_access": resolve_effective_access(user),
    }


def update_self_profile(
    session: Session,
    user: models.User,
    data: dict[str, Any],
) -> dict[str, Any]:
    """Self-service profile updates are restricted strictly to broker phone numbers."""
    allowed_fields = ("office_phone", "mobile_phone", "primary_phone_type")
    filtered = {k: v for k, v in data.items() if k in allowed_fields}
    if not filtered:
        raise IamError("Only phone number fields can be updated from your profile.", 400)

    pi = user.personal_info
    if pi is None:
        pi = models.PersonalInfo()
        pi.user_id = user.id
        session.add(pi)

    changes = _apply_phone_fields(pi, filtered, allow_legacy_phone=False)
    if changes:
        create_audit_log(
            db,
            "user_self_update",
            "User",
            user.id,
            changes=changes,
            note="Self-service phone number update",
        )
    session.commit()
    logger.info("iam.user.self_updated", user_id=user.id, fields=sorted(changes))
    counts = _active_session_counts(session, [user.id])
    brokerage_names, branch_names = _resolve_org_names(session, [user])
    return serialize_iam_user(
        user,
        active_sessions=counts.get(user.id, 0),
        brokerage_names=brokerage_names,
        branch_names=branch_names,
    )


def change_self_password(
    session: Session,
    user: models.User,
    *,
    current_password: str,
    new_password: str,
    keep_refresh_jti: str | None = None,
) -> int:
    if not verify_password(current_password, user.password):
        logger.warning("auth.password_change.invalid_current", user_id=user.id)
        raise IamError("Current password is incorrect", 400)
    user.password = hash_password(new_password)
    revoked = _revoke_all_user_refresh_tokens(session, user.id, exclude_jti=keep_refresh_jti)
    create_audit_log(
        db,
        "user_password_change",
        "User",
        user.id,
        changes={"sessions_revoked": revoked},
        note="Self-service password change",
    )
    session.commit()
    logger.info("auth.password.changed", user_id=user.id, sessions_revoked=revoked)
    return revoked


# ---------------------------------------------------------------------------
# Roles CRUD
# ---------------------------------------------------------------------------


def list_roles(session: Session) -> list[dict[str, Any]]:
    roles = list(session.execute(sa.select(models.Role).order_by(models.Role.name)).scalars().all())
    count_rows = session.execute(
        sa.select(models.roles_users.c.role_id, sa.func.count(models.roles_users.c.user_id))
        .group_by(models.roles_users.c.role_id)
    ).all()
    counts = {int(rid): int(c) for rid, c in count_rows}
    return [serialize_role(r, user_count=counts.get(r.id, 0)) for r in roles]


def create_role(
    session: Session,
    *,
    name: str,
    description: str | None,
    permissions: list[str],
    actor: models.User,
) -> dict[str, Any]:
    cleaned = name.strip()
    existing = session.execute(
        sa.select(models.Role.id).where(sa.func.lower(models.Role.name) == cleaned.lower())
    ).scalar_one_or_none()
    if existing is not None:
        raise IamError("Role name already exists", 409)

    try:
        valid_perms = validate_permission_keys(permissions)
    except ValueError as exc:
        raise IamError(str(exc), 422) from exc

    role = models.Role()
    role.name = cleaned
    role.description = (description or "").strip() or None
    role.permissions = valid_perms
    session.add(role)
    session.flush()

    create_audit_log(
        db,
        "role_create",
        "Role",
        role.id,
        changes={"name": role.name, "permissions": valid_perms},
        note=f"Created by {actor.email}",
    )
    session.commit()
    logger.info("iam.role.created", role_id=role.id, role_name=role.name, actor_user_id=actor.id)
    return serialize_role(role, user_count=0)


def update_role(
    session: Session,
    role_id: int,
    *,
    name: str | None,
    description: str | None,
    permissions: list[str] | None,
    actor: models.User,
) -> dict[str, Any]:
    role = session.get(models.Role, role_id)
    if role is None:
        raise IamError("Role not found", 404)

    changes: dict[str, Any] = {}
    is_admin_role = role.name.lower() == "admin"

    if name is not None:
        cleaned = name.strip()
        if cleaned.lower() != role.name.lower():
            if is_admin_role:
                raise IamError("The built-in admin role cannot be renamed.", 400)
            dup = session.execute(
                sa.select(models.Role.id).where(
                    sa.func.lower(models.Role.name) == cleaned.lower(),
                    models.Role.id != role.id,
                )
            ).scalar_one_or_none()
            if dup is not None:
                raise IamError("Role name already exists", 409)
            changes["name"] = {"old": role.name, "new": cleaned}
            role.name = cleaned

    if description is not None:
        cleaned_desc = description.strip() or None
        if cleaned_desc != role.description:
            changes["description"] = {"old": role.description, "new": cleaned_desc}
            role.description = cleaned_desc

    if permissions is not None:
        if is_admin_role:
            raise IamError("The built-in admin role always holds all permissions.", 400)
        try:
            valid_perms = validate_permission_keys(permissions)
        except ValueError as exc:
            raise IamError(str(exc), 422) from exc
        old_perms = role_permissions(role)
        if old_perms != valid_perms:
            changes["permissions"] = {"old": old_perms, "new": valid_perms}
        role.permissions = valid_perms

    if changes:
        create_audit_log(
            db,
            "role_update",
            "Role",
            role.id,
            changes=changes,
            note=f"Updated by {actor.email}",
        )
    session.commit()
    user_count = int(
        session.execute(
            sa.select(sa.func.count(models.roles_users.c.user_id)).where(
                models.roles_users.c.role_id == role.id
            )
        ).scalar_one()
        or 0
    )
    return serialize_role(role, user_count=user_count)


def delete_role(session: Session, role_id: int, *, actor: models.User) -> None:
    role = session.get(models.Role, role_id)
    if role is None:
        raise IamError("Role not found", 404)
    if role.name.lower() == "admin":
        raise IamError("The built-in admin role cannot be deleted.", 400)

    assigned = int(
        session.execute(
            sa.select(sa.func.count(models.roles_users.c.user_id)).where(
                models.roles_users.c.role_id == role.id
            )
        ).scalar_one()
        or 0
    )
    if assigned > 0:
        raise IamError(
            f"Cannot delete role '{role.name}' while assigned to {assigned} user(s). Unassign it first.",
            409,
        )

    role_name = role.name
    session.delete(role)
    create_audit_log(
        db,
        "role_delete",
        "Role",
        role_id,
        changes={"name": role_name},
        note=f"Deleted by {actor.email}",
    )
    session.commit()
    logger.info("iam.role.deleted", role_id=role_id, role_name=role_name, actor_user_id=actor.id)


# ---------------------------------------------------------------------------
# Sessions, Overview KPIs & Audit Trail
# ---------------------------------------------------------------------------


def _serialize_session_row(
    r: models.RefreshToken,
    *,
    current_refresh_jti: str | None = None,
) -> dict[str, Any]:
    return {
        "id": r.id,
        "jti_prefix": r.jti[:8],
        "issued_at": _iso_date(r.issued_at),
        "expires_at": _iso_date(r.expires_at),
        "last_seen_at": _iso_date(r.last_seen_at or r.issued_at),
        "ip_address": r.ip_address,
        "device_label": r.device_label,
        "user_agent": r.user_agent,
        "location": r.location,
        "is_current": bool(current_refresh_jti and r.jti == current_refresh_jti),
    }


def list_user_sessions(
    session: Session,
    user_id: int,
    *,
    current_refresh_jti: str | None = None,
) -> list[dict[str, Any]]:
    user = session.get(models.User, user_id)
    if user is None:
        raise IamError("User not found", 404)
    now = _naive_utc_now()
    rows = session.execute(
        sa.select(models.RefreshToken)
        .where(
            models.RefreshToken.user_id == user_id,
            models.RefreshToken.revoked.is_(False),
            models.RefreshToken.expires_at > now,
        )
        .order_by(
            sa.func.coalesce(models.RefreshToken.last_seen_at, models.RefreshToken.issued_at).desc()
        )
    ).scalars().all()
    return [_serialize_session_row(r, current_refresh_jti=current_refresh_jti) for r in rows]


def list_all_active_sessions(
    session: Session,
    *,
    search: str = "",
    user_id: int | None = None,
    current_refresh_jti: str | None = None,
    page: int = 1,
    per_page: int = 50,
) -> dict[str, Any]:
    """List active refresh sessions across all users for the IAM admin dashboard."""
    now = _naive_utc_now()
    filters: list[Any] = [
        models.RefreshToken.revoked.is_(False),
        models.RefreshToken.expires_at > now,
    ]
    if user_id is not None:
        filters.append(models.RefreshToken.user_id == user_id)

    clean_search = (search or "").strip()
    if clean_search:
        pattern = f"%{clean_search}%"
        filters.append(
            sa.or_(
                models.User.email.ilike(pattern),
                models.User.username.ilike(pattern),
                models.RefreshToken.ip_address.ilike(pattern),
                models.RefreshToken.device_label.ilike(pattern),
                models.RefreshToken.location.ilike(pattern),
            )
        )

    base_join = sa.select(models.RefreshToken).join(
        models.User, models.User.id == models.RefreshToken.user_id
    )
    total = int(
        session.execute(
            sa.select(sa.func.count(models.RefreshToken.id))
            .select_from(models.RefreshToken)
            .join(models.User, models.User.id == models.RefreshToken.user_id)
            .where(*filters)
        ).scalar_one()
        or 0
    )
    unique_users = int(
        session.execute(
            sa.select(sa.func.count(sa.distinct(models.RefreshToken.user_id)))
            .select_from(models.RefreshToken)
            .join(models.User, models.User.id == models.RefreshToken.user_id)
            .where(*filters)
        ).scalar_one()
        or 0
    )

    page = max(1, page)
    per_page = max(1, min(per_page, 200))
    pages = max(1, (total + per_page - 1) // per_page)
    offset = (page - 1) * per_page

    rows = (
        session.execute(
            base_join.options(
                joinedload(models.RefreshToken.user).joinedload(models.User.brokerage),
                joinedload(models.RefreshToken.user).joinedload(models.User.branch),
                joinedload(models.RefreshToken.user).joinedload(models.User.personal_info),
            )
            .where(*filters)
            .order_by(
                sa.func.coalesce(
                    models.RefreshToken.last_seen_at,
                    models.RefreshToken.issued_at,
                ).desc()
            )
            .offset(offset)
            .limit(per_page)
        )
        .unique()
        .scalars()
        .all()
    )

    items: list[dict[str, Any]] = []
    for r in rows:
        user = r.user
        pinfo = user.personal_info
        full_name = (
            " ".join(
                p for p in [getattr(pinfo, "first_name", None), getattr(pinfo, "last_name", None)] if p
            ).strip()
            or user.username
        )
        item = _serialize_session_row(r, current_refresh_jti=current_refresh_jti)
        item.update(
            {
                "user_id": user.id,
                "user_email": user.email,
                "user_name": full_name,
                "user_level": user.user_level,
                "is_admin": user_is_admin(user),
                "brokerage_name": user.brokerage.name if user.brokerage else None,
                "branch_name": user.branch.name if user.branch else None,
            }
        )
        items.append(item)

    return {
        "data": items,
        "total": total,
        "unique_users": unique_users,
        "page": page,
        "per_page": per_page,
        "pages": pages,
    }


def revoke_session_by_id(
    session: Session,
    session_id: int,
    *,
    actor: models.User,
) -> None:
    """Admin-revoke any single active refresh session by its ID."""
    token = session.execute(
        sa.select(models.RefreshToken).where(
            models.RefreshToken.id == session_id,
            models.RefreshToken.revoked.is_(False),
        )
    ).scalar_one_or_none()
    if token is None:
        raise IamError("Active session not found", 404)
    revoke_single_user_session(session, token.user_id, session_id, actor=actor)


def revoke_user_sessions(
    session: Session,
    user_id: int,
    *,
    actor: models.User,
    exclude_jti: str | None = None,
) -> int:
    user = session.get(models.User, user_id)
    if user is None:
        raise IamError("User not found", 404)
    revoked = _revoke_all_user_refresh_tokens(session, user_id, exclude_jti=exclude_jti)
    note = (
        "Signed out other devices (self-service)"
        if actor.id == user_id and exclude_jti
        else f"Sessions revoked by {actor.email}"
    )
    create_audit_log(
        db,
        "session_revoke",
        "User",
        user_id,
        changes={"user_email": user.email, "revoked_count": revoked},
        note=note,
    )
    session.commit()
    logger.info("iam.sessions.revoked", target_user_id=user_id, actor_user_id=actor.id, count=revoked)
    return revoked


def revoke_single_user_session(
    session: Session,
    user_id: int,
    session_id: int,
    *,
    actor: models.User,
) -> None:
    token = session.execute(
        sa.select(models.RefreshToken).where(
            models.RefreshToken.id == session_id,
            models.RefreshToken.user_id == user_id,
            models.RefreshToken.revoked.is_(False),
        )
    ).scalar_one_or_none()
    if token is None:
        raise IamError("Active session not found", 404)
    token.revoked = True
    from app.services.auth.token_blacklist_cache import mark_session_revoked_in_cache

    mark_session_revoked_in_cache(str(token.jti), token.expires_at)
    create_audit_log(
        db,
        "session_revoke",
        "User",
        user_id,
        changes={"session_id": session_id, "jti_prefix": token.jti[:8]},
        note="Session revoked (self-service)" if actor.id == user_id else f"Session revoked by {actor.email}",
    )
    session.commit()
    logger.info(
        "iam.session.revoked_single",
        target_user_id=user_id,
        session_id=session_id,
        actor_user_id=actor.id,
    )


def get_iam_overview(session: Session) -> dict[str, Any]:
    users = list(session.execute(sa.select(models.User)).scalars().all())
    now = _naive_utc_now()
    active_sessions = int(
        session.execute(
            sa.select(sa.func.count(models.RefreshToken.id)).where(
                models.RefreshToken.revoked.is_(False),
                models.RefreshToken.expires_at > now,
            )
        ).scalar_one()
        or 0
    )
    total_roles = int(session.execute(sa.select(sa.func.count(models.Role.id))).scalar_one() or 0)

    active_users = [u for u in users if u.active]
    admin_users = [u for u in active_users if user_is_admin(u)]
    unscoped_users = [
        {
            "id": u.id,
            "email": u.email,
            "username": u.username,
            "user_level": u.user_level,
        }
        for u in active_users
        if resolve_effective_access(u)["scope"] == "none"
    ]

    return {
        "total_users": len(users),
        "active_users": len(active_users),
        "inactive_users": len(users) - len(active_users),
        "admin_users": len(admin_users),
        "unscoped_active_users": len(unscoped_users),
        "unscoped_user_list": unscoped_users,
        "total_roles": total_roles,
        "active_sessions": active_sessions,
        "google_linked_users": sum(1 for u in active_users if u.google_sub),
        "auth_providers": list_enabled_providers(),
    }


def list_iam_audit_logs(
    session: Session,
    *,
    operation: str = "",
    operator: str = "",
    page: int = 1,
    per_page: int = 25,
) -> dict[str, Any]:
    stmt = sa.select(models.AuditLog).where(
        sa.or_(
            models.AuditLog.operation.in_(IAM_AUDIT_OPERATIONS),
            models.AuditLog.entity_type.in_(("User", "Role")),
        )
    )
    if operation:
        stmt = stmt.where(models.AuditLog.operation == operation)
    if operator:
        stmt = stmt.where(models.AuditLog.operator.ilike(f"%{operator}%"))

    total = int(
        session.execute(sa.select(sa.func.count()).select_from(stmt.subquery())).scalar_one() or 0
    )
    rows = session.execute(
        stmt.order_by(models.AuditLog.timestamp.desc(), models.AuditLog.id.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
    ).scalars().all()

    items: list[dict[str, Any]] = []
    for row in rows:
        parsed_changes: Any = None
        if row.changes:
            try:
                parsed_changes = json.loads(row.changes)
            except (TypeError, ValueError):
                parsed_changes = row.changes
        items.append({
            "id": row.id,
            "operator": row.operator,
            "operation": row.operation,
            "entity_type": row.entity_type,
            "entity_id": row.entity_id,
            "changes": parsed_changes,
            "note": row.note,
            "timestamp": _iso_date(row.timestamp),
        })

    return {
        "data": items,
        "total": total,
        "page": page,
        "per_page": per_page,
        "total_pages": max(1, (total + per_page - 1) // per_page) if total else 0,
    }
