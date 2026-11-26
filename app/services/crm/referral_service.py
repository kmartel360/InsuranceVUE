"""Typed service layer for client Referrals with branch/account visibility scoping."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, cast

import sqlalchemy as sa
from sqlalchemy.orm import Session, joinedload

import models
from app.extensions import db
from app.observability import get_logger
from app.services.auth.rbac import account_in_scope, apply_account_visibility, user_is_admin
from app.services.crm.additional_interest_service import CrmServiceError
from app.utils.core.audit import create_audit_log

logger = get_logger(__name__)

_ReferralModel: Any = models.Referral
VALID_REFERRAL_STATUSES = frozenset({"new", "contacted", "scheduled", "quoted", "converted", "lost"})


def _today_utc():
    return datetime.now(UTC).date()


def _clean_opt_str(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


def serialize_referral(row: Any) -> dict[str, Any]:
    return {
        "id": row.id,
        "referrer_customer_code": row.referrer_customer_code,
        "referrer_name": row.referrer.name if row.referrer else None,
        "prospect_name": row.prospect_name,
        "prospect_phone": row.prospect_phone,
        "prospect_email": row.prospect_email,
        "status": row.status,
        "notes": row.notes,
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
        "converted_customer_code": row.converted_customer_code,
    }


def _referral_in_scope(session: Session, user: models.User, referral: Any) -> bool:
    if user_is_admin(user) or bool(getattr(user, "can_view_all_clients", False)):
        return True
    if referral.referrer_customer_code:
        acct = session.get(models.Account, referral.referrer_customer_code)
        if acct is not None and account_in_scope(user, acct):
            return True
    if referral.converted_customer_code:
        acct = session.get(models.Account, referral.converted_customer_code)
        if acct is not None and account_in_scope(user, acct):
            return True
    return False


def _validate_account_code(
    session: Session,
    user: models.User,
    customer_code: str | None,
    label: str,
) -> str | None:
    cleaned = _clean_opt_str(customer_code)
    if cleaned is None:
        return None
    acct = session.get(models.Account, cleaned)
    if acct is None or not account_in_scope(user, acct):
        raise CrmServiceError(f"{label} account not found.", status_code=404)
    return cleaned


def list_referrals(
    session: Session,
    *,
    user: models.User,
    status_filter: str | None = None,
    referrer_customer_code: str | None = None,
    page: int = 1,
    per_page: int = 25,
) -> dict[str, Any]:
    safe_page = max(1, page)
    safe_per_page = max(1, min(per_page, 500))

    stmt = sa.select(models.Referral).options(joinedload(cast(Any, _ReferralModel.referrer)))

    unrestricted = user_is_admin(user) or bool(getattr(user, "can_view_all_clients", False))
    if not unrestricted:
        visible_codes = apply_account_visibility(
            sa.select(models.Account.customer_code), user
        ).subquery()
        stmt = stmt.where(
            sa.or_(
                models.Referral.referrer_customer_code.in_(
                    sa.select(visible_codes.c.customer_code)
                ),
                models.Referral.converted_customer_code.in_(
                    sa.select(visible_codes.c.customer_code)
                ),
            )
        )

    if status_filter and status_filter.strip():
        stmt = stmt.where(models.Referral.status == status_filter.strip())
    if referrer_customer_code and referrer_customer_code.strip():
        stmt = stmt.where(
            models.Referral.referrer_customer_code == referrer_customer_code.strip()
        )

    total = int(
        session.execute(sa.select(sa.func.count()).select_from(stmt.subquery())).scalar_one()
    )
    rows = (
        session.execute(
            stmt.order_by(models.Referral.created_at.desc(), models.Referral.id.desc())
            .offset((safe_page - 1) * safe_per_page)
            .limit(safe_per_page)
        )
        .scalars()
        .all()
    )
    return {
        "data": [serialize_referral(row) for row in rows],
        "total": total,
        "page": safe_page,
        "per_page": safe_per_page,
    }


def get_referral(session: Session, *, user: models.User, referral_id: int) -> dict[str, Any]:
    stmt = (
        sa.select(models.Referral)
        .options(joinedload(cast(Any, _ReferralModel.referrer)))
        .where(models.Referral.id == referral_id)
    )
    row = session.execute(stmt).scalar_one_or_none()
    if row is None or not _referral_in_scope(session, user, row):
        raise CrmServiceError("Referral not found.", status_code=404)
    return serialize_referral(row)


def create_referral(
    session: Session,
    *,
    actor: models.User,
    prospect_name: str,
    referrer_customer_code: str | None = None,
    prospect_phone: str | None = None,
    prospect_email: str | None = None,
    status: str = "new",
    notes: str | None = None,
    converted_customer_code: str | None = None,
) -> dict[str, Any]:
    clean_name = prospect_name.strip()
    if not clean_name:
        raise CrmServiceError("prospect_name is required.", status_code=422)
    if status not in VALID_REFERRAL_STATUSES:
        raise CrmServiceError("Invalid referral status.", status_code=422)

    valid_referrer = _validate_account_code(session, actor, referrer_customer_code, "Referrer")
    valid_converted = _validate_account_code(session, actor, converted_customer_code, "Converted")

    row = _ReferralModel(
        referrer_customer_code=valid_referrer,
        prospect_name=clean_name,
        prospect_phone=_clean_opt_str(prospect_phone),
        prospect_email=_clean_opt_str(prospect_email),
        status=status,
        notes=_clean_opt_str(notes),
        converted_customer_code=valid_converted,
        created_at=_today_utc(),
        updated_at=_today_utc(),
    )
    session.add(row)
    session.flush()

    data = serialize_referral(row)
    create_audit_log(
        db,
        operation="create",
        entity_type="referral",
        entity_id=row.id,
        changes=data,
        note=f"Created referral for '{clean_name}'.",
    )
    session.commit()

    logger.info("crm.referral.created", referral_id=row.id, actor_id=actor.id)
    return data


def update_referral(
    session: Session,
    *,
    actor: models.User,
    referral_id: int,
    updates: dict[str, Any],
) -> dict[str, Any]:
    stmt = (
        sa.select(models.Referral)
        .options(joinedload(cast(Any, _ReferralModel.referrer)))
        .where(models.Referral.id == referral_id)
    )
    row = session.execute(stmt).scalar_one_or_none()
    if row is None or not _referral_in_scope(session, actor, row):
        raise CrmServiceError("Referral not found.", status_code=404)

    before = serialize_referral(row)

    if "referrer_customer_code" in updates:
        row.referrer_customer_code = _validate_account_code(
            session, actor, updates["referrer_customer_code"], "Referrer"
        )
    if "converted_customer_code" in updates:
        row.converted_customer_code = _validate_account_code(
            session, actor, updates["converted_customer_code"], "Converted"
        )
    if "prospect_name" in updates and updates["prospect_name"] is not None:
        clean_name = str(updates["prospect_name"]).strip()
        if not clean_name:
            raise CrmServiceError("prospect_name cannot be empty.", status_code=422)
        row.prospect_name = clean_name
    if "status" in updates and updates["status"] is not None:
        if updates["status"] not in VALID_REFERRAL_STATUSES:
            raise CrmServiceError("Invalid referral status.", status_code=422)
        row.status = updates["status"]
    for field in ("prospect_phone", "prospect_email", "notes"):
        if field in updates:
            setattr(row, field, _clean_opt_str(updates[field]))

    row.updated_at = _today_utc()
    session.flush()
    session.refresh(row)

    after = serialize_referral(row)
    create_audit_log(
        db,
        operation="update",
        entity_type="referral",
        entity_id=row.id,
        changes={"before": before, "after": after},
        note=f"Updated referral #{row.id}.",
    )
    session.commit()

    logger.info("crm.referral.updated", referral_id=row.id, actor_id=actor.id)
    return after


def delete_referral(
    session: Session,
    *,
    actor: models.User,
    referral_id: int,
) -> None:
    row = session.get(models.Referral, referral_id)
    if row is None or not _referral_in_scope(session, actor, row):
        raise CrmServiceError("Referral not found.", status_code=404)

    snapshot = serialize_referral(row)
    session.delete(row)
    create_audit_log(
        db,
        operation="delete",
        entity_type="referral",
        entity_id=referral_id,
        changes={"deleted": snapshot},
        note=f"Deleted referral #{referral_id}.",
    )
    session.commit()

    logger.info("crm.referral.deleted", referral_id=referral_id, actor_id=actor.id)
