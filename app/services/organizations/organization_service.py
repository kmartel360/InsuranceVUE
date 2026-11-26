"""Typed domain service for Brokerages, Branches, User Assignments & Commission Split Agreements."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

import sqlalchemy as sa
from sqlalchemy.orm import Session

import models
from app.extensions import db
from app.observability import get_logger
from app.utils.core.audit import create_audit_log

logger = get_logger(__name__)

_MIN_DATE = date(1900, 1, 1)
_MAX_DATE = date(9999, 12, 31)
_HUNDRED = Decimal("100.00")


class OrganizationError(Exception):
    """Typed domain error for organization operations."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _naive_utc_now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def _iso(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return str(value)


def _ranges_overlap(
    start_a: date | None,
    end_a: date | None,
    start_b: date | None,
    end_b: date | None,
) -> bool:
    s_a = start_a or _MIN_DATE
    e_a = end_a or _MAX_DATE
    s_b = start_b or _MIN_DATE
    e_b = end_b or _MAX_DATE
    return s_a <= e_b and s_b <= e_a


# ---------------------------------------------------------------------------
# Serializers
# ---------------------------------------------------------------------------


def serialize_brokerage(
    brokerage: models.Brokerage,
    *,
    total_branches: int = 0,
    active_users: int = 0,
) -> dict[str, Any]:
    return {
        "id": brokerage.id,
        "name": brokerage.name,
        "legal_name": brokerage.legal_name,
        "tax_id": brokerage.tax_id,
        "address_line1": brokerage.address_line1,
        "address_line2": brokerage.address_line2,
        "city": brokerage.city,
        "province": brokerage.province,
        "postal_code": brokerage.postal_code,
        "country": brokerage.country or "CA",
        "phone": brokerage.phone,
        "email": brokerage.email,
        "website": brokerage.website,
        "logo_url": brokerage.logo_url,
        "primary_color": brokerage.primary_color,
        "default_commission_structure_id": brokerage.default_commission_structure_id,
        "is_active": bool(brokerage.is_active),
        "created_at": _iso(brokerage.created_at),
        "updated_at": _iso(brokerage.updated_at),
        "total_branches": total_branches,
        "active_users": active_users,
    }


def serialize_branch(
    branch: models.Branch,
    *,
    brokerage_name: str | None = None,
) -> dict[str, Any]:
    return {
        "id": branch.id,
        "brokerage_id": branch.brokerage_id,
        "brokerage_name": brokerage_name,
        "office_code": branch.office_code,
        "name": branch.name,
        "address1": branch.address1,
        "address2": branch.address2,
        "city": branch.city,
        "province": branch.province,
        "postal_code": branch.postal_code,
        "phone": branch.phone,
        "email": branch.email,
        "manager_user_id": branch.manager_user_id,
        "commission_structure_id": branch.commission_structure_id,
        "branch_type": branch.branch_type or "standard",
        "parent_branch_id": branch.parent_branch_id,
        "cost_center_code": branch.cost_center_code,
        "region": branch.region,
        "separate_accounting": bool(branch.separate_accounting),
        "target_monthly_revenue": (
            float(branch.target_monthly_revenue) if branch.target_monthly_revenue is not None else None
        ),
        "target_monthly_policies": branch.target_monthly_policies,
        "is_active": bool(branch.is_active),
        "created_at": _iso(branch.created_at),
        "updated_at": _iso(branch.updated_at),
    }


def serialize_brokerage_agreement(agr: models.BrokerageBranchAgreement) -> dict[str, Any]:
    pct = Decimal(str(agr.brokerage_percentage or 0))
    return {
        "id": agr.id,
        "brokerage_id": agr.brokerage_id,
        "branch_id": agr.branch_id,
        "transaction_type": agr.transaction_type,
        "brokerage_percentage": float(pct),
        "branch_percentage": float(_HUNDRED - pct),
        "effective_date": _iso(agr.effective_date),
        "end_date": _iso(agr.end_date),
        "is_active": bool(agr.is_active),
        "notes": agr.notes,
        "created_at": _iso(agr.created_at),
    }


def serialize_user_agreement(
    agr: models.UserCommissionAgreement,
    *,
    branch_name: str | None = None,
    user_obj: models.User | None = None,
) -> dict[str, Any]:
    user_payload: dict[str, Any] | None = None
    if user_obj is not None:
        pi = user_obj.personal_info
        full_name = (pi.full_name if pi else "") or user_obj.username or user_obj.email
        user_payload = {
            "id": user_obj.id,
            "username": user_obj.username,
            "email": user_obj.email,
            "first_name": pi.first_name if pi else None,
            "last_name": pi.last_name if pi else None,
            "full_name": full_name,
        }
    return {
        "id": agr.id,
        "branch_id": agr.branch_id,
        "branch_name": branch_name,
        "user_id": agr.user_id,
        "transaction_type": agr.transaction_type,
        "user_percentage": float(Decimal(str(agr.user_percentage or 0))),
        "effective_date": _iso(agr.effective_date),
        "end_date": _iso(agr.end_date),
        "is_active": bool(agr.is_active),
        "allow_chargeback": bool(agr.allow_chargeback),
        "notes": agr.notes,
        "created_at": _iso(agr.created_at),
        "user": user_payload,
    }


# ---------------------------------------------------------------------------
# Brokerage CRUD
# ---------------------------------------------------------------------------


def list_brokerages(
    session: Session,
    *,
    is_active: bool | None = None,
    search: str = "",
    allowed_brokerage_id: int | None = None,
) -> list[dict[str, Any]]:
    stmt = sa.select(models.Brokerage)
    if allowed_brokerage_id is not None:
        stmt = stmt.where(models.Brokerage.id == allowed_brokerage_id)
    if is_active is not None:
        stmt = stmt.where(models.Brokerage.is_active.is_(is_active))
    if search:
        pattern = f"%{search}%"
        stmt = stmt.where(
            sa.or_(
                models.Brokerage.name.ilike(pattern),
                models.Brokerage.legal_name.ilike(pattern),
            )
        )

    rows = list(session.execute(stmt.order_by(models.Brokerage.name)).scalars().all())
    if not rows:
        return []

    ids = [b.id for b in rows]
    branch_counts = dict(
        session.execute(
            sa.select(models.Branch.brokerage_id, sa.func.count(models.Branch.id))
            .where(models.Branch.brokerage_id.in_(ids))
            .group_by(models.Branch.brokerage_id)
        ).all()
    )
    user_counts = dict(
        session.execute(
            sa.select(models.User.brokerage_id, sa.func.count(models.User.id))
            .where(models.User.brokerage_id.in_(ids), models.User.active.is_(True))
            .group_by(models.User.brokerage_id)
        ).all()
    )
    return [
        serialize_brokerage(
            b,
            total_branches=int(branch_counts.get(b.id, 0)),
            active_users=int(user_counts.get(b.id, 0)),
        )
        for b in rows
    ]


def get_brokerage_detail(session: Session, brokerage_id: int) -> dict[str, Any]:
    brokerage = session.get(models.Brokerage, brokerage_id)
    if brokerage is None:
        raise OrganizationError("Brokerage not found", 404)

    total_branches = int(
        session.execute(
            sa.select(sa.func.count(models.Branch.id)).where(
                models.Branch.brokerage_id == brokerage_id
            )
        ).scalar_one()
        or 0
    )
    active_branches = int(
        session.execute(
            sa.select(sa.func.count(models.Branch.id)).where(
                models.Branch.brokerage_id == brokerage_id,
                models.Branch.is_active.is_(True),
            )
        ).scalar_one()
        or 0
    )
    total_users = int(
        session.execute(
            sa.select(sa.func.count(models.User.id)).where(
                models.User.brokerage_id == brokerage_id
            )
        ).scalar_one()
        or 0
    )
    active_users = int(
        session.execute(
            sa.select(sa.func.count(models.User.id)).where(
                models.User.brokerage_id == brokerage_id,
                models.User.active.is_(True),
            )
        ).scalar_one()
        or 0
    )
    return {
        "brokerage": serialize_brokerage(
            brokerage,
            total_branches=total_branches,
            active_users=active_users,
        ),
        "stats": {
            "total_branches": total_branches,
            "active_branches": active_branches,
            "total_users": total_users,
            "active_users": active_users,
        },
    }


def create_brokerage(
    session: Session,
    data: dict[str, Any],
    *,
    actor: models.User,
) -> dict[str, Any]:
    payload = dict(data)
    if "address" in payload and not payload.get("address_line1"):
        payload["address_line1"] = payload.pop("address")
    else:
        payload.pop("address", None)

    brokerage = models.Brokerage()
    for field in (
        "name",
        "legal_name",
        "tax_id",
        "address_line1",
        "address_line2",
        "city",
        "province",
        "postal_code",
        "country",
        "phone",
        "email",
        "website",
        "logo_url",
        "primary_color",
        "default_commission_structure_id",
        "is_active",
    ):
        if field in payload:
            setattr(brokerage, field, payload[field])

    session.add(brokerage)
    session.flush()

    create_audit_log(
        db,
        operation="create",
        entity_type="brokerage",
        entity_id=brokerage.id,
        changes={"name": brokerage.name, "is_active": brokerage.is_active},
        note=f"Created by {actor.email}",
    )
    session.commit()
    logger.info("organizations.brokerage.created", brokerage_id=brokerage.id, actor_user_id=actor.id)
    return serialize_brokerage(brokerage)


def update_brokerage(
    session: Session,
    brokerage_id: int,
    data: dict[str, Any],
    *,
    actor: models.User,
) -> dict[str, Any]:
    brokerage = session.get(models.Brokerage, brokerage_id)
    if brokerage is None:
        raise OrganizationError("Brokerage not found", 404)

    payload = dict(data)
    if "address" in payload and "address_line1" not in payload:
        payload["address_line1"] = payload.pop("address")
    else:
        payload.pop("address", None)

    changes: dict[str, Any] = {}
    for field in (
        "name",
        "legal_name",
        "tax_id",
        "address_line1",
        "address_line2",
        "city",
        "province",
        "postal_code",
        "country",
        "phone",
        "email",
        "website",
        "logo_url",
        "primary_color",
        "default_commission_structure_id",
        "is_active",
    ):
        if field in payload:
            old_val = getattr(brokerage, field)
            new_val = payload[field]
            if old_val != new_val:
                changes[field] = {"old": old_val, "new": new_val}
                setattr(brokerage, field, new_val)

    if changes:
        brokerage.updated_at = _naive_utc_now()
        create_audit_log(
            db,
            operation="update",
            entity_type="brokerage",
            entity_id=brokerage.id,
            changes=changes,
            note=f"Updated by {actor.email}",
        )
    session.commit()
    logger.info(
        "organizations.brokerage.updated",
        brokerage_id=brokerage.id,
        actor_user_id=actor.id,
        fields=sorted(changes),
    )
    return get_brokerage_detail(session, brokerage.id)["brokerage"]


def delete_brokerage(session: Session, brokerage_id: int, *, actor: models.User) -> None:
    brokerage = session.get(models.Brokerage, brokerage_id)
    if brokerage is None:
        raise OrganizationError("Brokerage not found", 404)

    branch_count = int(
        session.execute(
            sa.select(sa.func.count(models.Branch.id)).where(
                models.Branch.brokerage_id == brokerage_id
            )
        ).scalar_one()
        or 0
    )
    if branch_count > 0:
        raise OrganizationError(
            f"Cannot delete brokerage with {branch_count} branch(es). Delete branches first.",
            409,
        )

    user_count = int(
        session.execute(
            sa.select(sa.func.count(models.User.id)).where(
                models.User.brokerage_id == brokerage_id
            )
        ).scalar_one()
        or 0
    )
    if user_count > 0:
        raise OrganizationError(
            f"Cannot delete brokerage with {user_count} assigned user(s). Reassign users first.",
            409,
        )

    quote_count = int(
        session.execute(
            sa.select(sa.func.count(models.PolicyRewriteQuote.id)).where(
                models.PolicyRewriteQuote.brokerage_id == brokerage_id
            )
        ).scalar_one()
        or 0
    )
    if quote_count > 0:
        raise OrganizationError(
            f"Cannot delete brokerage referenced by {quote_count} policy quote(s)/term(s). Deactivate it instead.",
            409,
        )

    name = brokerage.name
    session.delete(brokerage)
    create_audit_log(
        db,
        operation="delete",
        entity_type="brokerage",
        entity_id=brokerage_id,
        changes={"name": name},
        note=f"Deleted by {actor.email}",
    )
    session.commit()
    logger.info("organizations.brokerage.deleted", brokerage_id=brokerage_id, actor_user_id=actor.id)


# ---------------------------------------------------------------------------
# Branch CRUD
# ---------------------------------------------------------------------------


def _validate_branch_relations(
    session: Session,
    *,
    brokerage_id: int,
    office_code: str,
    manager_user_id: int | None,
    parent_branch_id: int | None,
    exclude_branch_id: int | None = None,
) -> None:
    if session.get(models.Brokerage, brokerage_id) is None:
        raise OrganizationError("Brokerage not found", 404)

    dup_stmt = sa.select(models.Branch.id).where(
        sa.func.upper(models.Branch.office_code) == office_code.upper()
    )
    if exclude_branch_id is not None:
        dup_stmt = dup_stmt.where(models.Branch.id != exclude_branch_id)
    if session.execute(dup_stmt.limit(1)).scalar_one_or_none() is not None:
        raise OrganizationError(f"Branch with office code '{office_code}' already exists.", 409)

    if manager_user_id is not None and session.get(models.User, manager_user_id) is None:
        raise OrganizationError(f"Manager user ID {manager_user_id} not found.", 400)

    if parent_branch_id is not None:
        if exclude_branch_id is not None and parent_branch_id == exclude_branch_id:
            raise OrganizationError("A branch cannot be its own parent.", 400)
        parent = session.get(models.Branch, parent_branch_id)
        if parent is None:
            raise OrganizationError(f"Parent branch ID {parent_branch_id} not found.", 400)
        if parent.brokerage_id != brokerage_id:
            raise OrganizationError("Parent branch must belong to the same brokerage.", 400)
        if exclude_branch_id is not None:
            visited = {exclude_branch_id}
            cursor: models.Branch | None = parent
            while cursor is not None:
                if cursor.id in visited:
                    raise OrganizationError("Parent branch assignment would create a hierarchy cycle.", 400)
                visited.add(cursor.id)
                cursor = (
                    session.get(models.Branch, cursor.parent_branch_id)
                    if cursor.parent_branch_id
                    else None
                )


def list_branches(
    session: Session,
    *,
    brokerage_id: int | None = None,
    is_active: bool | None = None,
    search: str = "",
    allowed_branch_ids: set[int] | None = None,
    allowed_brokerage_id: int | None = None,
) -> list[dict[str, Any]]:
    stmt = sa.select(models.Branch)
    if allowed_brokerage_id is not None:
        stmt = stmt.where(models.Branch.brokerage_id == allowed_brokerage_id)
    if allowed_branch_ids is not None:
        if not allowed_branch_ids:
            return []
        stmt = stmt.where(models.Branch.id.in_(allowed_branch_ids))
    if brokerage_id is not None:
        stmt = stmt.where(models.Branch.brokerage_id == brokerage_id)
    if is_active is not None:
        stmt = stmt.where(models.Branch.is_active.is_(is_active))
    if search:
        pattern = f"%{search}%"
        stmt = stmt.where(
            sa.or_(
                models.Branch.name.ilike(pattern),
                models.Branch.office_code.ilike(pattern),
            )
        )

    branches = list(session.execute(stmt.order_by(models.Branch.name)).scalars().all())
    if not branches:
        return []

    brok_ids = {b.brokerage_id for b in branches}
    brok_names = dict(
        session.execute(
            sa.select(models.Brokerage.id, models.Brokerage.name).where(
                models.Brokerage.id.in_(brok_ids)
            )
        ).all()
    )
    return [serialize_branch(b, brokerage_name=brok_names.get(b.brokerage_id)) for b in branches]


def get_branch_detail(session: Session, branch_id: int) -> dict[str, Any]:
    branch = session.get(models.Branch, branch_id)
    if branch is None:
        raise OrganizationError("Branch not found", 404)

    brokerage = session.get(models.Brokerage, branch.brokerage_id)
    if brokerage is None:
        raise OrganizationError("Parent brokerage not found", 404)

    branch_users = list(
        session.execute(
            sa.select(models.User)
            .where(models.User.branch_id == branch_id)
            .order_by(models.User.email)
        )
        .scalars()
        .all()
    )
    total_users = len(branch_users)
    active_users = sum(1 for u in branch_users if u.active)

    legacy_policy_count = int(
        session.execute(
            sa.select(sa.func.count(models.PolicyTerm.id)).where(
                models.PolicyTerm.branch_id == branch_id
            )
        ).scalar_one()
        or 0
    )
    rewrite_policy_count = int(
        session.execute(
            sa.select(sa.func.count(models.PolicyRewriteQuote.id)).where(
                models.PolicyRewriteQuote.branch_id == branch_id,
                models.PolicyRewriteQuote.status.in_(("issued", "active", "bound")),
            )
        ).scalar_one()
        or 0
    )

    current_month = _naive_utc_now().strftime("%Y-%m")
    legacy_monthly = session.execute(
        sa.select(sa.func.coalesce(sa.func.sum(models.PolicyTransaction.premium), 0))
        .select_from(models.PolicyTransaction)
        .join(models.PolicyTerm, models.PolicyTerm.id == models.PolicyTransaction.policy_id)
        .where(
            models.PolicyTerm.branch_id == branch_id,
            models.PolicyTransaction.statement_month == current_month,
        )
    ).scalar_one()
    rewrite_monthly = session.execute(
        sa.select(sa.func.coalesce(sa.func.sum(models.PolicyRewriteQuote.premium), 0)).where(
            models.PolicyRewriteQuote.branch_id == branch_id,
            models.PolicyRewriteQuote.statement_month == current_month,
            models.PolicyRewriteQuote.status.in_(("issued", "active", "bound")),
        )
    ).scalar_one()

    users_payload: list[dict[str, Any]] = []
    for u in branch_users:
        roles = list(getattr(u, "roles", ()) or ())
        role_name = roles[0].name if roles else ("Admin" if u.is_admin else "Agent")
        pi = u.personal_info
        full_name = (pi.full_name if pi else "") or u.username or u.email
        users_payload.append({
            "id": u.id,
            "username": u.username,
            "email": u.email,
            "first_name": pi.first_name if pi else None,
            "last_name": pi.last_name if pi else None,
            "full_name": full_name,
            "role": role_name,
            "is_active": bool(u.active),
            "employee_number": u.employee_number,
            "license_number": u.license_number,
            "license_expiry": _iso(u.license_expiry),
        })

    brok_agreements = list(
        session.execute(
            sa.select(models.BrokerageBranchAgreement)
            .where(models.BrokerageBranchAgreement.branch_id == branch_id)
            .order_by(
                models.BrokerageBranchAgreement.transaction_type,
                models.BrokerageBranchAgreement.effective_date.desc(),
            )
        )
        .scalars()
        .all()
    )
    user_agreements = list(
        session.execute(
            sa.select(models.UserCommissionAgreement)
            .where(models.UserCommissionAgreement.branch_id == branch_id)
            .order_by(
                models.UserCommissionAgreement.user_id,
                models.UserCommissionAgreement.transaction_type,
                models.UserCommissionAgreement.effective_date.desc(),
            )
        )
        .scalars()
        .all()
    )
    agr_user_ids = {a.user_id for a in user_agreements}
    users_by_id = (
        {
            u.id: u
            for u in session.execute(
                sa.select(models.User).where(models.User.id.in_(agr_user_ids))
            )
            .scalars()
            .all()
        }
        if agr_user_ids
        else {}
    )

    return {
        "branch": serialize_branch(branch, brokerage_name=brokerage.name),
        "brokerage": serialize_brokerage(brokerage),
        "users": users_payload,
        "stats": {
            "total_users": total_users,
            "active_users": active_users,
            "total_policies": legacy_policy_count + rewrite_policy_count,
            "monthly_premium": float(Decimal(str(legacy_monthly or 0)) + Decimal(str(rewrite_monthly or 0))),
        },
        "brokerage_agreements": [serialize_brokerage_agreement(a) for a in brok_agreements],
        "user_agreements": [
            serialize_user_agreement(a, branch_name=branch.name, user_obj=users_by_id.get(a.user_id))
            for a in user_agreements
        ],
    }


def create_branch(
    session: Session,
    data: dict[str, Any],
    *,
    actor: models.User,
) -> dict[str, Any]:
    brokerage_id = int(data["brokerage_id"])
    office_code = str(data["office_code"]).strip().upper()
    _validate_branch_relations(
        session,
        brokerage_id=brokerage_id,
        office_code=office_code,
        manager_user_id=data.get("manager_user_id"),
        parent_branch_id=data.get("parent_branch_id"),
    )

    branch = models.Branch()
    branch.brokerage_id = brokerage_id
    branch.office_code = office_code
    for field in (
        "name",
        "address1",
        "address2",
        "city",
        "province",
        "postal_code",
        "phone",
        "email",
        "manager_user_id",
        "commission_structure_id",
        "branch_type",
        "parent_branch_id",
        "cost_center_code",
        "region",
        "separate_accounting",
        "target_monthly_revenue",
        "target_monthly_policies",
        "is_active",
    ):
        if field in data:
            setattr(branch, field, data[field])

    session.add(branch)
    session.flush()

    create_audit_log(
        db,
        operation="create",
        entity_type="branch",
        entity_id=branch.id,
        changes={
            "brokerage_id": branch.brokerage_id,
            "office_code": branch.office_code,
            "name": branch.name,
        },
        note=f"Created by {actor.email}",
    )
    session.commit()
    brokerage = session.get(models.Brokerage, branch.brokerage_id)
    logger.info("organizations.branch.created", branch_id=branch.id, actor_user_id=actor.id)
    return serialize_branch(branch, brokerage_name=brokerage.name if brokerage else None)


def update_branch(
    session: Session,
    branch_id: int,
    data: dict[str, Any],
    *,
    actor: models.User,
) -> dict[str, Any]:
    branch = session.get(models.Branch, branch_id)
    if branch is None:
        raise OrganizationError("Branch not found", 404)

    next_brokerage_id = int(data.get("brokerage_id") or branch.brokerage_id)
    next_office_code = str(data.get("office_code") or branch.office_code).strip().upper()
    next_manager = data.get("manager_user_id", branch.manager_user_id)
    next_parent = data.get("parent_branch_id", branch.parent_branch_id)

    _validate_branch_relations(
        session,
        brokerage_id=next_brokerage_id,
        office_code=next_office_code,
        manager_user_id=next_manager,
        parent_branch_id=next_parent,
        exclude_branch_id=branch.id,
    )

    changes: dict[str, Any] = {}
    if "brokerage_id" in data and next_brokerage_id != branch.brokerage_id:
        changes["brokerage_id"] = {"old": branch.brokerage_id, "new": next_brokerage_id}
        branch.brokerage_id = next_brokerage_id
    if "office_code" in data and next_office_code != branch.office_code:
        changes["office_code"] = {"old": branch.office_code, "new": next_office_code}
        branch.office_code = next_office_code

    for field in (
        "name",
        "address1",
        "address2",
        "city",
        "province",
        "postal_code",
        "phone",
        "email",
        "manager_user_id",
        "commission_structure_id",
        "branch_type",
        "parent_branch_id",
        "cost_center_code",
        "region",
        "separate_accounting",
        "target_monthly_policies",
        "is_active",
    ):
        if field in data:
            old_val = getattr(branch, field)
            new_val = data[field]
            if old_val != new_val:
                changes[field] = {"old": old_val, "new": new_val}
                setattr(branch, field, new_val)

    if "target_monthly_revenue" in data:
        old_rev = branch.target_monthly_revenue
        new_rev = Decimal(str(data["target_monthly_revenue"])) if data["target_monthly_revenue"] is not None else None
        if old_rev != new_rev:
            changes["target_monthly_revenue"] = {
                "old": str(old_rev) if old_rev is not None else None,
                "new": str(new_rev) if new_rev is not None else None,
            }
            branch.target_monthly_revenue = new_rev

    if changes:
        branch.updated_at = date.today()
        create_audit_log(
            db,
            operation="update",
            entity_type="branch",
            entity_id=branch.id,
            changes=changes,
            note=f"Updated by {actor.email}",
        )
    session.commit()
    brokerage = session.get(models.Brokerage, branch.brokerage_id)
    logger.info(
        "organizations.branch.updated",
        branch_id=branch.id,
        actor_user_id=actor.id,
        fields=sorted(changes),
    )
    return serialize_branch(branch, brokerage_name=brokerage.name if brokerage else None)


def delete_branch(session: Session, branch_id: int, *, actor: models.User) -> None:
    branch = session.get(models.Branch, branch_id)
    if branch is None:
        raise OrganizationError("Branch not found", 404)

    checks = [
        (
            session.execute(
                sa.select(sa.func.count(models.User.id)).where(models.User.branch_id == branch_id)
            ).scalar_one(),
            "user(s)",
        ),
        (
            session.execute(
                sa.select(sa.func.count(models.Branch.id)).where(
                    models.Branch.parent_branch_id == branch_id
                )
            ).scalar_one(),
            "child branch(es)",
        ),
        (
            session.execute(
                sa.select(sa.func.count(models.Account.customer_code)).where(
                    models.Account.branch_id == branch_id
                )
            ).scalar_one(),
            "client account(s)",
        ),
        (
            session.execute(
                sa.select(sa.func.count(models.PolicyTerm.id)).where(
                    models.PolicyTerm.branch_id == branch_id
                )
            ).scalar_one(),
            "legacy policy term(s)",
        ),
        (
            session.execute(
                sa.select(sa.func.count(models.PolicyRewriteQuote.id)).where(
                    models.PolicyRewriteQuote.branch_id == branch_id
                )
            ).scalar_one(),
            "policy quote(s)/term(s)",
        ),
    ]
    blockers = [f"{int(cnt)} {label}" for cnt, label in checks if int(cnt or 0) > 0]
    if blockers:
        raise OrganizationError(
            f"Cannot delete branch while linked to {', '.join(blockers)}. Reassign records or deactivate the branch instead.",
            409,
        )

    office_code = branch.office_code
    name = branch.name
    session.delete(branch)
    create_audit_log(
        db,
        operation="delete",
        entity_type="branch",
        entity_id=branch_id,
        changes={"office_code": office_code, "name": name},
        note=f"Deleted by {actor.email}",
    )
    session.commit()
    logger.info("organizations.branch.deleted", branch_id=branch_id, actor_user_id=actor.id)


# ---------------------------------------------------------------------------
# Branch Performance
# ---------------------------------------------------------------------------


def get_branch_performance(
    session: Session,
    branch_id: int,
    *,
    year: int,
    month: int,
) -> dict[str, Any]:
    if session.get(models.Branch, branch_id) is None:
        raise OrganizationError("Branch not found", 404)

    period = f"{year}-{month:02d}"
    events = list(
        session.execute(
            sa.select(models.PolicyTransaction)
            .join(models.PolicyTerm, models.PolicyTerm.id == models.PolicyTransaction.policy_id)
            .where(
                models.PolicyTerm.branch_id == branch_id,
                models.PolicyTransaction.statement_month == period,
            )
        )
        .scalars()
        .all()
    )
    tx_ids = [e.id for e in events]
    txs_by_id = {e.id: e for e in events}

    brokerage_share = Decimal("0")
    branch_share = Decimal("0")
    agents_share = Decimal("0")
    agent_perf: dict[int, dict[str, Any]] = {}

    if tx_ids:
        allocs = list(
            session.execute(
                sa.select(models.CommissionAllocation).where(
                    models.CommissionAllocation.transaction_id.in_(tx_ids)
                )
            )
            .scalars()
            .all()
        )
        for alloc in allocs:
            amt = Decimal(str(alloc.amount or 0))
            if alloc.recipient_type == "brokerage":
                brokerage_share += amt
            elif alloc.recipient_type == "branch":
                branch_share += amt
            elif alloc.recipient_type == "agent":
                agents_share += amt
                if alloc.recipient_id:
                    uid = int(alloc.recipient_id)
                    tx = txs_by_id.get(alloc.transaction_id)
                    bucket = agent_perf.setdefault(
                        uid,
                        {"policies": 0, "premium": Decimal("0"), "commission": Decimal("0")},
                    )
                    bucket["policies"] += 1
                    bucket["premium"] += Decimal(str(tx.premium or 0)) if tx else Decimal("0")
                    bucket["commission"] += amt

    top_agent_ids = [
        uid for uid, _ in sorted(agent_perf.items(), key=lambda item: item[1]["commission"], reverse=True)[:10]
    ]
    users_by_id = (
        {
            u.id: u
            for u in session.execute(
                sa.select(models.User).where(models.User.id.in_(top_agent_ids))
            )
            .scalars()
            .all()
        }
        if top_agent_ids
        else {}
    )
    top_agents = []
    for uid in top_agent_ids:
        u = users_by_id.get(uid)
        if u is None:
            continue
        pi = u.personal_info
        full_name = (pi.full_name if pi else "") or u.username or u.email
        perf = agent_perf[uid]
        top_agents.append({
            "user_id": u.id,
            "username": u.username,
            "full_name": full_name,
            "policies": perf["policies"],
            "premium": float(perf["premium"]),
            "commission": float(perf["commission"]),
        })

    return {
        "branch_id": branch_id,
        "period": period,
        "metrics": {
            "total_policies": len(events),
            "new_business": sum(1 for e in events if e.transaction_type == "NBS"),
            "renewals": sum(1 for e in events if e.transaction_type == "RWL"),
            "cancellations": sum(1 for e in events if e.transaction_type == "CNC"),
            "total_premium": float(sum((Decimal(str(e.premium or 0)) for e in events), Decimal("0"))),
            "total_commission": float(brokerage_share + branch_share + agents_share),
            "brokerage_share": float(brokerage_share),
            "branch_share": float(branch_share),
            "agents_share": float(agents_share),
        },
        "top_agents": top_agents,
    }


# ---------------------------------------------------------------------------
# Split Agreements Invariants & CRUD
# ---------------------------------------------------------------------------


def _assert_brokerage_split_fits_users(
    session: Session,
    *,
    branch_id: int,
    transaction_type: str,
    brokerage_percentage: Decimal,
    effective_date: date | None,
    end_date: date | None,
) -> None:
    user_agreements = list(
        session.execute(
            sa.select(models.UserCommissionAgreement).where(
                models.UserCommissionAgreement.branch_id == branch_id,
                models.UserCommissionAgreement.transaction_type == transaction_type,
                models.UserCommissionAgreement.is_active.is_(True),
            )
        )
        .scalars()
        .all()
    )
    for ua in user_agreements:
        if not _ranges_overlap(effective_date, end_date, ua.effective_date, ua.end_date):
            continue
        user_pct = Decimal(str(ua.user_percentage or 0))
        if brokerage_percentage + user_pct > _HUNDRED:
            raise OrganizationError(
                f"Brokerage split ({brokerage_percentage}%) + user #{ua.user_id} split ({user_pct}%) "
                f"exceeds 100% for {transaction_type}. Reduce one of the percentages first.",
                422,
            )


def _assert_user_split_fits_brokerage(
    session: Session,
    *,
    branch_id: int,
    transaction_type: str,
    user_percentage: Decimal,
    effective_date: date | None,
    end_date: date | None,
) -> None:
    brok_agreements = list(
        session.execute(
            sa.select(models.BrokerageBranchAgreement).where(
                models.BrokerageBranchAgreement.branch_id == branch_id,
                models.BrokerageBranchAgreement.transaction_type == transaction_type,
                models.BrokerageBranchAgreement.is_active.is_(True),
            )
        )
        .scalars()
        .all()
    )
    for ba in brok_agreements:
        if not _ranges_overlap(effective_date, end_date, ba.effective_date, ba.end_date):
            continue
        brok_pct = Decimal(str(ba.brokerage_percentage or 0))
        if brok_pct + user_percentage > _HUNDRED:
            max_allowed = _HUNDRED - brok_pct
            raise OrganizationError(
                f"User split ({user_percentage}%) + brokerage split ({brok_pct}%) exceeds 100% "
                f"for {transaction_type} (maximum allowed user split is {max_allowed}%).",
                422,
            )


def list_brokerage_agreements(
    session: Session,
    branch_id: int,
    *,
    include_inactive: bool = False,
) -> list[dict[str, Any]]:
    if session.get(models.Branch, branch_id) is None:
        raise OrganizationError("Branch not found", 404)

    stmt = sa.select(models.BrokerageBranchAgreement).where(
        models.BrokerageBranchAgreement.branch_id == branch_id
    )
    if not include_inactive:
        stmt = stmt.where(models.BrokerageBranchAgreement.is_active.is_(True))
    rows = list(
        session.execute(
            stmt.order_by(
                models.BrokerageBranchAgreement.transaction_type,
                models.BrokerageBranchAgreement.effective_date.desc(),
            )
        )
        .scalars()
        .all()
    )
    return [serialize_brokerage_agreement(a) for a in rows]


def create_brokerage_agreement(
    session: Session,
    branch_id: int,
    data: dict[str, Any],
    *,
    actor: models.User,
) -> tuple[dict[str, Any], int | None]:
    branch = session.get(models.Branch, branch_id)
    if branch is None:
        raise OrganizationError("Branch not found", 404)

    tx_type = str(data["transaction_type"])
    pct = Decimal(str(data["brokerage_percentage"]))
    eff_date: date | None = data.get("effective_date")
    end_date: date | None = data.get("end_date")
    is_active = bool(data.get("is_active", True))
    auto_close_previous = bool(data.get("auto_close_previous", False))
    auto_closed_id: int | None = None

    if is_active:
        existing_active = list(
            session.execute(
                sa.select(models.BrokerageBranchAgreement).where(
                    models.BrokerageBranchAgreement.branch_id == branch_id,
                    models.BrokerageBranchAgreement.transaction_type == tx_type,
                    models.BrokerageBranchAgreement.is_active.is_(True),
                )
            )
            .scalars()
            .all()
        )
        if auto_close_previous and eff_date is not None:
            for prev in existing_active:
                if prev.end_date is None and (prev.effective_date is None or prev.effective_date < eff_date):
                    prev.end_date = eff_date - timedelta(days=1)
                    auto_closed_id = prev.id

        for existing in existing_active:
            if _ranges_overlap(eff_date, end_date, existing.effective_date, existing.end_date):
                raise OrganizationError(
                    f"An active {tx_type} brokerage agreement (#{existing.id}) overlaps this date range. "
                    "Close or deactivate the existing agreement, or enable auto-close previous.",
                    409,
                )

        _assert_brokerage_split_fits_users(
            session,
            branch_id=branch_id,
            transaction_type=tx_type,
            brokerage_percentage=pct,
            effective_date=eff_date,
            end_date=end_date,
        )

    agreement = models.BrokerageBranchAgreement()
    agreement.brokerage_id = branch.brokerage_id
    agreement.branch_id = branch_id
    agreement.transaction_type = tx_type
    agreement.brokerage_percentage = pct
    agreement.effective_date = eff_date
    agreement.end_date = end_date
    agreement.is_active = is_active
    agreement.notes = data.get("notes")
    agreement.created_by = actor.id

    session.add(agreement)
    session.flush()
    create_audit_log(
        db,
        operation="create",
        entity_type="brokerage_branch_agreement",
        entity_id=agreement.id,
        changes={
            "branch_id": branch_id,
            "transaction_type": tx_type,
            "brokerage_percentage": float(pct),
            "effective_date": _iso(eff_date),
            "end_date": _iso(end_date),
            "auto_closed_agreement_id": auto_closed_id,
        },
        note=f"Created by {actor.email}",
    )
    session.commit()
    logger.info(
        "organizations.brokerage_agreement.created",
        agreement_id=agreement.id,
        branch_id=branch_id,
        auto_closed_id=auto_closed_id,
        actor_user_id=actor.id,
    )
    return serialize_brokerage_agreement(agreement), auto_closed_id


def update_brokerage_agreement(
    session: Session,
    branch_id: int,
    agr_id: int,
    data: dict[str, Any],
    *,
    actor: models.User,
) -> dict[str, Any]:
    agreement = session.execute(
        sa.select(models.BrokerageBranchAgreement).where(
            models.BrokerageBranchAgreement.id == agr_id,
            models.BrokerageBranchAgreement.branch_id == branch_id,
        )
    ).scalar_one_or_none()
    if agreement is None:
        raise OrganizationError("Brokerage agreement not found", 404)

    next_tx = str(data.get("transaction_type") or agreement.transaction_type)
    next_pct = (
        Decimal(str(data["brokerage_percentage"]))
        if "brokerage_percentage" in data and data["brokerage_percentage"] is not None
        else Decimal(str(agreement.brokerage_percentage))
    )
    next_eff = data.get("effective_date", agreement.effective_date)
    next_end = data.get("end_date", agreement.end_date)
    next_active = bool(data["is_active"]) if "is_active" in data and data["is_active"] is not None else bool(agreement.is_active)

    if next_eff and next_end and next_end < next_eff:
        raise OrganizationError("End date must be on or after effective date.", 422)

    if next_active:
        others = list(
            session.execute(
                sa.select(models.BrokerageBranchAgreement).where(
                    models.BrokerageBranchAgreement.branch_id == branch_id,
                    models.BrokerageBranchAgreement.transaction_type == next_tx,
                    models.BrokerageBranchAgreement.is_active.is_(True),
                    models.BrokerageBranchAgreement.id != agreement.id,
                )
            )
            .scalars()
            .all()
        )
        for existing in others:
            if _ranges_overlap(next_eff, next_end, existing.effective_date, existing.end_date):
                raise OrganizationError(
                    f"Updated dates overlap active {next_tx} brokerage agreement #{existing.id}.",
                    409,
                )

        _assert_brokerage_split_fits_users(
            session,
            branch_id=branch_id,
            transaction_type=next_tx,
            brokerage_percentage=next_pct,
            effective_date=next_eff,
            end_date=next_end,
        )

    changes: dict[str, Any] = {}
    updates: dict[str, Any] = {
        "transaction_type": next_tx,
        "brokerage_percentage": next_pct,
        "effective_date": next_eff,
        "end_date": next_end,
        "is_active": next_active,
    }
    if "notes" in data:
        updates["notes"] = data["notes"]

    for field, new_val in updates.items():
        old_val = getattr(agreement, field)
        if old_val != new_val:
            changes[field] = {
                "old": _iso(old_val) if isinstance(old_val, (date, datetime)) else (float(old_val) if isinstance(old_val, Decimal) else old_val),
                "new": _iso(new_val) if isinstance(new_val, (date, datetime)) else (float(new_val) if isinstance(new_val, Decimal) else new_val),
            }
            setattr(agreement, field, new_val)

    if changes:
        create_audit_log(
            db,
            operation="update",
            entity_type="brokerage_branch_agreement",
            entity_id=agreement.id,
            changes=changes,
            note=f"Updated by {actor.email}",
        )
    session.commit()
    logger.info(
        "organizations.brokerage_agreement.updated",
        agreement_id=agreement.id,
        branch_id=branch_id,
        actor_user_id=actor.id,
    )
    return serialize_brokerage_agreement(agreement)


def deactivate_brokerage_agreement(
    session: Session,
    branch_id: int,
    agr_id: int,
    *,
    actor: models.User,
) -> None:
    agreement = session.execute(
        sa.select(models.BrokerageBranchAgreement).where(
            models.BrokerageBranchAgreement.id == agr_id,
            models.BrokerageBranchAgreement.branch_id == branch_id,
        )
    ).scalar_one_or_none()
    if agreement is None:
        raise OrganizationError("Brokerage agreement not found", 404)

    agreement.is_active = False
    create_audit_log(
        db,
        operation="deactivate",
        entity_type="brokerage_branch_agreement",
        entity_id=agreement.id,
        changes={"is_active": {"old": True, "new": False}},
        note=f"Deactivated by {actor.email}",
    )
    session.commit()
    logger.info(
        "organizations.brokerage_agreement.deactivated",
        agreement_id=agreement.id,
        branch_id=branch_id,
        actor_user_id=actor.id,
    )


def list_user_agreements(
    session: Session,
    branch_id: int,
    *,
    include_inactive: bool = False,
) -> list[dict[str, Any]]:
    branch = session.get(models.Branch, branch_id)
    if branch is None:
        raise OrganizationError("Branch not found", 404)

    stmt = sa.select(models.UserCommissionAgreement).where(
        models.UserCommissionAgreement.branch_id == branch_id
    )
    if not include_inactive:
        stmt = stmt.where(models.UserCommissionAgreement.is_active.is_(True))
    rows = list(
        session.execute(
            stmt.order_by(
                models.UserCommissionAgreement.user_id,
                models.UserCommissionAgreement.transaction_type,
                models.UserCommissionAgreement.effective_date.desc(),
            )
        )
        .scalars()
        .all()
    )
    user_ids = {r.user_id for r in rows}
    users_by_id = (
        {
            u.id: u
            for u in session.execute(sa.select(models.User).where(models.User.id.in_(user_ids)))
            .scalars()
            .all()
        }
        if user_ids
        else {}
    )
    return [
        serialize_user_agreement(a, branch_name=branch.name, user_obj=users_by_id.get(a.user_id))
        for a in rows
    ]


def create_user_agreement(
    session: Session,
    branch_id: int,
    data: dict[str, Any],
    *,
    actor: models.User,
) -> tuple[dict[str, Any], int | None]:
    branch = session.get(models.Branch, branch_id)
    if branch is None:
        raise OrganizationError("Branch not found", 404)

    user_id = int(data["user_id"])
    target_user = session.get(models.User, user_id)
    if target_user is None:
        raise OrganizationError("User not found", 404)

    tx_type = str(data["transaction_type"])
    pct = Decimal(str(data["user_percentage"]))
    eff_date: date | None = data.get("effective_date")
    end_date: date | None = data.get("end_date")
    is_active = bool(data.get("is_active", True))
    auto_close_previous = bool(data.get("auto_close_previous", False))
    auto_closed_id: int | None = None

    if is_active:
        existing_active = list(
            session.execute(
                sa.select(models.UserCommissionAgreement).where(
                    models.UserCommissionAgreement.branch_id == branch_id,
                    models.UserCommissionAgreement.user_id == user_id,
                    models.UserCommissionAgreement.transaction_type == tx_type,
                    models.UserCommissionAgreement.is_active.is_(True),
                )
            )
            .scalars()
            .all()
        )
        if auto_close_previous and eff_date is not None:
            for prev in existing_active:
                if prev.end_date is None and (prev.effective_date is None or prev.effective_date < eff_date):
                    prev.end_date = eff_date - timedelta(days=1)
                    auto_closed_id = prev.id

        for existing in existing_active:
            if _ranges_overlap(eff_date, end_date, existing.effective_date, existing.end_date):
                raise OrganizationError(
                    f"An active {tx_type} commission agreement (#{existing.id}) for this user overlaps this date range. "
                    "Close or deactivate the existing agreement, or enable auto-close previous.",
                    409,
                )

        _assert_user_split_fits_brokerage(
            session,
            branch_id=branch_id,
            transaction_type=tx_type,
            user_percentage=pct,
            effective_date=eff_date,
            end_date=end_date,
        )

    agreement = models.UserCommissionAgreement()
    agreement.branch_id = branch_id
    agreement.user_id = user_id
    agreement.transaction_type = tx_type
    agreement.user_percentage = pct
    agreement.effective_date = eff_date
    agreement.end_date = end_date
    agreement.is_active = is_active
    agreement.allow_chargeback = bool(data.get("allow_chargeback", True))
    agreement.notes = data.get("notes")
    agreement.created_by = actor.id

    session.add(agreement)
    session.flush()
    create_audit_log(
        db,
        operation="create",
        entity_type="user_commission_agreement",
        entity_id=agreement.id,
        changes={
            "branch_id": branch_id,
            "user_id": user_id,
            "transaction_type": tx_type,
            "user_percentage": float(pct),
            "effective_date": _iso(eff_date),
            "end_date": _iso(end_date),
            "allow_chargeback": agreement.allow_chargeback,
            "auto_closed_agreement_id": auto_closed_id,
        },
        note=f"Created by {actor.email}",
    )
    session.commit()
    logger.info(
        "organizations.user_agreement.created",
        agreement_id=agreement.id,
        branch_id=branch_id,
        user_id=user_id,
        auto_closed_id=auto_closed_id,
        actor_user_id=actor.id,
    )
    return serialize_user_agreement(agreement, branch_name=branch.name, user_obj=target_user), auto_closed_id


def update_user_agreement(
    session: Session,
    branch_id: int,
    agr_id: int,
    data: dict[str, Any],
    *,
    actor: models.User,
) -> dict[str, Any]:
    agreement = session.execute(
        sa.select(models.UserCommissionAgreement).where(
            models.UserCommissionAgreement.id == agr_id,
            models.UserCommissionAgreement.branch_id == branch_id,
        )
    ).scalar_one_or_none()
    if agreement is None:
        raise OrganizationError("User commission agreement not found", 404)

    next_tx = str(data.get("transaction_type") or agreement.transaction_type)
    next_pct = (
        Decimal(str(data["user_percentage"]))
        if "user_percentage" in data and data["user_percentage"] is not None
        else Decimal(str(agreement.user_percentage))
    )
    next_eff = data.get("effective_date", agreement.effective_date)
    next_end = data.get("end_date", agreement.end_date)
    next_active = bool(data["is_active"]) if "is_active" in data and data["is_active"] is not None else bool(agreement.is_active)

    if next_eff and next_end and next_end < next_eff:
        raise OrganizationError("End date must be on or after effective date.", 422)

    if next_active:
        others = list(
            session.execute(
                sa.select(models.UserCommissionAgreement).where(
                    models.UserCommissionAgreement.branch_id == branch_id,
                    models.UserCommissionAgreement.user_id == agreement.user_id,
                    models.UserCommissionAgreement.transaction_type == next_tx,
                    models.UserCommissionAgreement.is_active.is_(True),
                    models.UserCommissionAgreement.id != agreement.id,
                )
            )
            .scalars()
            .all()
        )
        for existing in others:
            if _ranges_overlap(next_eff, next_end, existing.effective_date, existing.end_date):
                raise OrganizationError(
                    f"Updated dates overlap active {next_tx} user agreement #{existing.id}.",
                    409,
                )

        _assert_user_split_fits_brokerage(
            session,
            branch_id=branch_id,
            transaction_type=next_tx,
            user_percentage=next_pct,
            effective_date=next_eff,
            end_date=next_end,
        )

    changes: dict[str, Any] = {}
    updates: dict[str, Any] = {
        "transaction_type": next_tx,
        "user_percentage": next_pct,
        "effective_date": next_eff,
        "end_date": next_end,
        "is_active": next_active,
    }
    if "allow_chargeback" in data and data["allow_chargeback"] is not None:
        updates["allow_chargeback"] = bool(data["allow_chargeback"])
    if "notes" in data:
        updates["notes"] = data["notes"]

    for field, new_val in updates.items():
        old_val = getattr(agreement, field)
        if old_val != new_val:
            changes[field] = {
                "old": _iso(old_val) if isinstance(old_val, (date, datetime)) else (float(old_val) if isinstance(old_val, Decimal) else old_val),
                "new": _iso(new_val) if isinstance(new_val, (date, datetime)) else (float(new_val) if isinstance(new_val, Decimal) else new_val),
            }
            setattr(agreement, field, new_val)

    if changes:
        create_audit_log(
            db,
            operation="update",
            entity_type="user_commission_agreement",
            entity_id=agreement.id,
            changes=changes,
            note=f"Updated by {actor.email}",
        )
    session.commit()
    branch = session.get(models.Branch, branch_id)
    target_user = session.get(models.User, agreement.user_id)
    logger.info(
        "organizations.user_agreement.updated",
        agreement_id=agreement.id,
        branch_id=branch_id,
        actor_user_id=actor.id,
    )
    return serialize_user_agreement(
        agreement,
        branch_name=branch.name if branch else None,
        user_obj=target_user,
    )


def deactivate_user_agreement(
    session: Session,
    branch_id: int,
    agr_id: int,
    *,
    actor: models.User,
) -> None:
    agreement = session.execute(
        sa.select(models.UserCommissionAgreement).where(
            models.UserCommissionAgreement.id == agr_id,
            models.UserCommissionAgreement.branch_id == branch_id,
        )
    ).scalar_one_or_none()
    if agreement is None:
        raise OrganizationError("User commission agreement not found", 404)

    agreement.is_active = False
    create_audit_log(
        db,
        operation="deactivate",
        entity_type="user_commission_agreement",
        entity_id=agreement.id,
        changes={"is_active": {"old": True, "new": False}},
        note=f"Deactivated by {actor.email}",
    )
    session.commit()
    logger.info(
        "organizations.user_agreement.deactivated",
        agreement_id=agreement.id,
        branch_id=branch_id,
        actor_user_id=actor.id,
    )


def get_user_commission_agreements(
    session: Session,
    user_id: int,
    *,
    include_inactive: bool = False,
    all_branches: bool = True,
) -> list[dict[str, Any]]:
    user = session.get(models.User, user_id)
    if user is None:
        raise OrganizationError("User not found", 404)

    stmt = sa.select(models.UserCommissionAgreement).where(
        models.UserCommissionAgreement.user_id == user_id
    )
    if not all_branches and user.branch_id:
        stmt = stmt.where(models.UserCommissionAgreement.branch_id == user.branch_id)
    if not include_inactive:
        stmt = stmt.where(models.UserCommissionAgreement.is_active.is_(True))

    rows = list(
        session.execute(
            stmt.order_by(models.UserCommissionAgreement.effective_date.desc())
        )
        .scalars()
        .all()
    )
    branch_ids = {r.branch_id for r in rows}
    branch_names = (
        dict(
            session.execute(
                sa.select(models.Branch.id, models.Branch.name).where(
                    models.Branch.id.in_(branch_ids)
                )
            ).all()
        )
        if branch_ids
        else {}
    )
    return [
        serialize_user_agreement(a, branch_name=branch_names.get(a.branch_id))
        for a in rows
    ]


# ---------------------------------------------------------------------------
# User-Branch Assignments
# ---------------------------------------------------------------------------


def list_unassigned_users(session: Session) -> list[dict[str, Any]]:
    rows = list(
        session.execute(
            sa.select(models.User)
            .where(
                sa.or_(models.User.branch_id.is_(None), models.User.branch_id == 0),
                models.User.active.is_(True),
            )
            .order_by(models.User.id)
        )
        .scalars()
        .all()
    )
    return [
        {
            "id": u.id,
            "username": u.username,
            "email": u.email,
            "full_name": (u.personal_info.full_name if u.personal_info else "") or u.username or u.email,
        }
        for u in rows
    ]


def assign_user_to_branch(
    session: Session,
    branch_id: int,
    user_id: int,
    *,
    actor: models.User,
) -> dict[str, Any]:
    branch = session.get(models.Branch, branch_id)
    if branch is None:
        raise OrganizationError("Branch not found", 404)
    user = session.get(models.User, user_id)
    if user is None:
        raise OrganizationError("User not found", 404)

    old_branch = user.branch_id
    old_brok = user.brokerage_id
    user.branch_id = branch_id
    user.brokerage_id = branch.brokerage_id
    create_audit_log(
        db,
        operation="user_branch_assign",
        entity_type="User",
        entity_id=user.id,
        changes={
            "branch_id": {"old": old_branch, "new": branch_id},
            "brokerage_id": {"old": old_brok, "new": branch.brokerage_id},
        },
        note=f"Assigned to branch {branch.office_code} by {actor.email}",
    )
    session.commit()
    logger.info(
        "organizations.user.assigned_branch",
        user_id=user_id,
        branch_id=branch_id,
        actor_user_id=actor.id,
    )
    return {
        "user_id": user_id,
        "branch_id": branch_id,
        "brokerage_id": branch.brokerage_id,
    }


def remove_user_from_branch(
    session: Session,
    branch_id: int,
    user_id: int,
    *,
    actor: models.User,
) -> None:
    user = session.execute(
        sa.select(models.User).where(
            models.User.id == user_id,
            models.User.branch_id == branch_id,
        )
    ).scalar_one_or_none()
    if user is None:
        raise OrganizationError("User is not assigned to this branch", 404)

    old_brok = user.brokerage_id
    user.branch_id = None
    # Preserve brokerage_id for corporate-level users so they are not accidentally fail-closed.
    if getattr(user, "user_level", None) != "corporate":
        user.brokerage_id = None

    create_audit_log(
        db,
        operation="user_branch_remove",
        entity_type="User",
        entity_id=user.id,
        changes={
            "branch_id": {"old": branch_id, "new": None},
            "brokerage_id": {"old": old_brok, "new": user.brokerage_id},
        },
        note=f"Removed from branch #{branch_id} by {actor.email}",
    )
    session.commit()
    logger.info(
        "organizations.user.removed_branch",
        user_id=user_id,
        branch_id=branch_id,
        preserved_brokerage=user.brokerage_id is not None,
        actor_user_id=actor.id,
    )
