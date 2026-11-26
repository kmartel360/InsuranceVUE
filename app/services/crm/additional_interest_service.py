"""Typed service layer for Additional Interests (mortgagees, lienholders, certificate holders)."""

from __future__ import annotations

from typing import Any

import sqlalchemy as sa
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import models
from app.extensions import db
from app.observability import get_logger
from app.utils.core.audit import create_audit_log

logger = get_logger(__name__)

_InterestModel: Any = models.AdditionalInterest


class CrmServiceError(Exception):
    """Domain error with HTTP status code for Track A CRM services."""

    def __init__(
        self,
        message: str,
        status_code: int = 400,
        *,
        error: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.error = error
        self.details = details


def _clean_opt_str(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


def serialize_additional_interest(row: Any) -> dict[str, Any]:
    return {
        "id": row.id,
        "name": row.name,
        "address1": row.address1,
        "address2": row.address2,
        "city": row.city,
        "province": row.province,
        "postal_code": row.postal_code,
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


def list_additional_interests(
    session: Session,
    *,
    search: str | None = None,
    page: int = 1,
    per_page: int = 50,
) -> dict[str, Any]:
    safe_page = max(1, page)
    safe_per_page = max(1, min(per_page, 100))

    stmt = sa.select(models.AdditionalInterest)
    if search and search.strip():
        stmt = stmt.where(models.AdditionalInterest.name.ilike(f"%{search.strip()}%"))

    total = int(
        session.execute(sa.select(sa.func.count()).select_from(stmt.subquery())).scalar_one()
    )
    pages = (total + safe_per_page - 1) // safe_per_page if total > 0 else 0

    rows = (
        session.execute(
            stmt.order_by(models.AdditionalInterest.name.asc())
            .offset((safe_page - 1) * safe_per_page)
            .limit(safe_per_page)
        )
        .scalars()
        .all()
    )
    return {
        "data": [serialize_additional_interest(row) for row in rows],
        "pagination": {
            "page": safe_page,
            "per_page": safe_per_page,
            "total": total,
            "pages": pages,
        },
    }


def get_additional_interest(session: Session, interest_id: int) -> dict[str, Any]:
    row = session.get(models.AdditionalInterest, interest_id)
    if row is None:
        raise CrmServiceError("Additional interest not found.", status_code=404)
    return serialize_additional_interest(row)


def create_additional_interest(
    session: Session,
    *,
    actor: models.User,
    name: str,
    address1: str | None = None,
    address2: str | None = None,
    city: str | None = None,
    province: str | None = None,
    postal_code: str | None = None,
) -> dict[str, Any]:
    clean_name = name.strip()
    if not clean_name:
        raise CrmServiceError("Name is required.", status_code=422)

    clean_prov = _clean_opt_str(province)
    row = _InterestModel(
        name=clean_name,
        address1=_clean_opt_str(address1),
        address2=_clean_opt_str(address2),
        city=_clean_opt_str(city),
        province=clean_prov.upper() if clean_prov else None,
        postal_code=_clean_opt_str(postal_code),
    )
    session.add(row)
    session.flush()

    data = serialize_additional_interest(row)
    create_audit_log(
        db,
        operation="create",
        entity_type="additional_interest",
        entity_id=row.id,
        changes=data,
        note=f"Created additional interest '{clean_name}'.",
    )
    session.commit()

    logger.info("crm.additional_interest.created", interest_id=row.id, actor_id=actor.id)
    return data


def update_additional_interest(
    session: Session,
    *,
    actor: models.User,
    interest_id: int,
    updates: dict[str, Any],
) -> dict[str, Any]:
    row = session.get(models.AdditionalInterest, interest_id)
    if row is None:
        raise CrmServiceError("Additional interest not found.", status_code=404)

    before = serialize_additional_interest(row)

    if "name" in updates and updates["name"] is not None:
        clean_name = str(updates["name"]).strip()
        if not clean_name:
            raise CrmServiceError("Name cannot be empty.", status_code=422)
        row.name = clean_name
    for field in ("address1", "address2", "city", "postal_code"):
        if field in updates:
            setattr(row, field, _clean_opt_str(updates[field]))
    if "province" in updates:
        clean_prov = _clean_opt_str(updates["province"])
        row.province = clean_prov.upper() if clean_prov else None

    session.flush()
    after = serialize_additional_interest(row)
    create_audit_log(
        db,
        operation="update",
        entity_type="additional_interest",
        entity_id=row.id,
        changes={"before": before, "after": after},
        note=f"Updated additional interest #{row.id}.",
    )
    session.commit()

    logger.info("crm.additional_interest.updated", interest_id=row.id, actor_id=actor.id)
    return after


def delete_additional_interest(
    session: Session,
    *,
    actor: models.User,
    interest_id: int,
) -> None:
    row = session.get(models.AdditionalInterest, interest_id)
    if row is None:
        raise CrmServiceError("Additional interest not found.", status_code=404)

    snapshot = serialize_additional_interest(row)
    try:
        session.delete(row)
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        raise CrmServiceError(
            "Cannot delete additional interest because it is referenced by existing policy records.",
            status_code=409,
        ) from exc

    create_audit_log(
        db,
        operation="delete",
        entity_type="additional_interest",
        entity_id=interest_id,
        changes={"deleted": snapshot},
        note=f"Deleted additional interest #{interest_id}.",
    )
    session.commit()

    logger.info("crm.additional_interest.deleted", interest_id=interest_id, actor_id=actor.id)
