"""Framework-agnostic Insurance Company CRUD service with dependency safety & audit logs."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

import sqlalchemy as sa
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import models
from app.extensions import db
from app.observability import get_logger
from app.utils.core.audit import create_audit_log
from app.utils.core.settings_service import app_now

from .errors import CatalogError

logger = get_logger(__name__)


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _iso_date(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return str(value)


def serialize_insurance_company(
    company: models.InsuranceCompany,
    *,
    active_agreements_count: int = 0,
    short_rate_tables_count: int = 0,
    auto_offerings_configured: bool = False,
) -> dict[str, Any]:
    return {
        "id": company.id,
        "name": company.name,
        "address1": company.address1,
        "address2": company.address2,
        "city": company.city,
        "province": company.province,
        "postal_code": company.postal_code,
        "phones": list(company.phones or []),
        "emails": list(company.emails or []),
        "created_at": _iso_date(company.created_at),
        "google_contact_id": company.google_contact_id,
        "active_agreements_count": active_agreements_count,
        "short_rate_tables_count": short_rate_tables_count,
        "auto_offerings_configured": auto_offerings_configured,
    }


def _company_setup_counts(
    session: Session, company_ids: list[int]
) -> tuple[dict[int, int], dict[int, int], set[int]]:
    if not company_ids:
        return {}, {}, set()
    today = app_now().date()
    agreement_rows = session.execute(
        sa.select(
            models.CommissionCompanyAgreement.insurance_company_id,
            sa.func.count(models.CommissionCompanyAgreement.id),
        )
        .where(
            models.CommissionCompanyAgreement.insurance_company_id.in_(company_ids),
            models.CommissionCompanyAgreement.effective_date <= today,
            sa.or_(
                models.CommissionCompanyAgreement.end_date.is_(None),
                models.CommissionCompanyAgreement.end_date >= today,
            ),
        )
        .group_by(models.CommissionCompanyAgreement.insurance_company_id)
    ).all()
    short_rate_rows = session.execute(
        sa.select(
            models.ShortRateCancellationTable.insurance_company_id,
            sa.func.count(models.ShortRateCancellationTable.id),
        )
        .where(
            models.ShortRateCancellationTable.insurance_company_id.in_(company_ids),
            models.ShortRateCancellationTable.is_active.is_(True),
        )
        .group_by(models.ShortRateCancellationTable.insurance_company_id)
    ).all()
    auto_offering_rows = session.execute(
        sa.select(models.AutoCarrierOffering.insurance_company_id).where(
            models.AutoCarrierOffering.insurance_company_id.in_(company_ids)
        )
    ).scalars().all()
    return (
        {int(cid): int(cnt) for cid, cnt in agreement_rows if cid is not None},
        {int(cid): int(cnt) for cid, cnt in short_rate_rows if cid is not None},
        {int(cid) for cid in auto_offering_rows if cid is not None},
    )


def list_insurance_companies(
    session: Session,
    *,
    page: int = 1,
    per_page: int = 500,
    search: str = "",
) -> dict[str, Any]:
    stmt = sa.select(models.InsuranceCompany)
    if search:
        pattern = f"%{_escape_like(search)}%"
        stmt = stmt.where(
            sa.or_(
                models.InsuranceCompany.name.ilike(pattern, escape="\\"),
                models.InsuranceCompany.city.ilike(pattern, escape="\\"),
                models.InsuranceCompany.province.ilike(pattern, escape="\\"),
            )
        )
    total = int(
        session.execute(sa.select(sa.func.count()).select_from(stmt.subquery())).scalar_one() or 0
    )
    rows = (
        session.execute(
            stmt.order_by(models.InsuranceCompany.name)
            .offset((page - 1) * per_page)
            .limit(per_page)
        )
        .scalars()
        .all()
    )
    agreement_counts, short_rate_counts, configured_auto_ids = _company_setup_counts(
        session, [c.id for c in rows]
    )
    return {
        "data": [
            serialize_insurance_company(
                c,
                active_agreements_count=agreement_counts.get(c.id, 0),
                short_rate_tables_count=short_rate_counts.get(c.id, 0),
                auto_offerings_configured=c.id in configured_auto_ids,
            )
            for c in rows
        ],
        "total": total,
        "page": page,
        "per_page": per_page,
    }


def get_insurance_company(session: Session, company_id: int) -> dict[str, Any]:
    company = session.get(models.InsuranceCompany, company_id)
    if company is None:
        raise CatalogError("Insurance company not found", 404)
    agreement_counts, short_rate_counts, configured_auto_ids = _company_setup_counts(
        session, [company.id]
    )
    return serialize_insurance_company(
        company,
        active_agreements_count=agreement_counts.get(company.id, 0),
        short_rate_tables_count=short_rate_counts.get(company.id, 0),
        auto_offerings_configured=company.id in configured_auto_ids,
    )


def _check_duplicate_name(session: Session, name: str, *, exclude_id: int | None = None) -> None:
    stmt = sa.select(models.InsuranceCompany.id).where(
        sa.func.lower(models.InsuranceCompany.name) == name.lower()
    )
    if exclude_id is not None:
        stmt = stmt.where(models.InsuranceCompany.id != exclude_id)
    if session.execute(stmt.limit(1)).scalar_one_or_none() is not None:
        raise CatalogError("A company with this name already exists", 409)


def create_insurance_company(
    session: Session,
    data: dict[str, Any],
    *,
    actor: models.User,
) -> dict[str, Any]:
    name = str(data["name"]).strip()
    _check_duplicate_name(session, name)

    company = models.InsuranceCompany()
    company.name = name
    company.address1 = data.get("address1")
    company.address2 = data.get("address2")
    company.city = data.get("city")
    company.province = data.get("province")
    company.postal_code = data.get("postal_code")
    company.phones = data.get("phones") if data.get("phones") is not None else []
    company.emails = data.get("emails") if data.get("emails") is not None else []

    session.add(company)
    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        raise CatalogError("A company with this name already exists", 409) from exc

    create_audit_log(
        db,
        "insurance_company_create",
        "InsuranceCompany",
        company.id,
        changes={"name": company.name, "province": company.province},
        note=f"Created by {actor.email}",
    )
    session.commit()
    logger.info("catalog.insurance_company.created", company_id=company.id, name=company.name, actor_user_id=actor.id)
    return serialize_insurance_company(company)


def update_insurance_company(
    session: Session,
    company_id: int,
    data: dict[str, Any],
    *,
    actor: models.User,
) -> dict[str, Any]:
    company = session.execute(
        sa.select(models.InsuranceCompany)
        .where(models.InsuranceCompany.id == company_id)
        .with_for_update()
    ).scalar_one_or_none()
    if company is None:
        raise CatalogError("Insurance company not found", 404)

    changes: dict[str, Any] = {}
    if "name" in data and data["name"] is not None:
        cleaned_name = str(data["name"]).strip()
        if cleaned_name.lower() != company.name.lower():
            _check_duplicate_name(session, cleaned_name, exclude_id=company.id)
        if cleaned_name != company.name:
            changes["name"] = {"old": company.name, "new": cleaned_name}
            company.name = cleaned_name

    for field in ("address1", "address2", "city", "province", "postal_code", "phones", "emails"):
        if field in data:
            new_val = data[field]
            if field in ("phones", "emails") and new_val is None:
                new_val = []
            old_val = getattr(company, field)
            if old_val != new_val:
                changes[field] = {"old": old_val, "new": new_val}
                setattr(company, field, new_val)

    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        raise CatalogError("A company with this name already exists", 409) from exc

    if changes:
        create_audit_log(
            db,
            "insurance_company_update",
            "InsuranceCompany",
            company.id,
            changes=changes,
            note=f"Updated by {actor.email}",
        )
    session.commit()
    logger.info(
        "catalog.insurance_company.updated",
        company_id=company.id,
        fields=sorted(changes),
        actor_user_id=actor.id,
    )
    agreement_counts, short_rate_counts, configured_auto_ids = _company_setup_counts(
        session, [company.id]
    )
    return serialize_insurance_company(
        company,
        active_agreements_count=agreement_counts.get(company.id, 0),
        short_rate_tables_count=short_rate_counts.get(company.id, 0),
        auto_offerings_configured=company.id in configured_auto_ids,
    )


def delete_insurance_company(
    session: Session,
    company_id: int,
    *,
    actor: models.User,
) -> None:
    company = session.execute(
        sa.select(models.InsuranceCompany)
        .where(models.InsuranceCompany.id == company_id)
        .with_for_update()
    ).scalar_one_or_none()
    if company is None:
        raise CatalogError("Insurance company not found", 404)

    dependency_checks: list[tuple[str, int]] = [
        (
            "policy rewrite quotes/policies",
            int(
                session.execute(
                    sa.select(sa.func.count(models.PolicyRewriteQuote.id)).where(
                        models.PolicyRewriteQuote.insurance_company_id == company_id
                    )
                ).scalar_one()
                or 0
            ),
        ),
        (
            "commission agreements",
            int(
                session.execute(
                    sa.select(sa.func.count(models.CommissionCompanyAgreement.id)).where(
                        models.CommissionCompanyAgreement.insurance_company_id == company_id
                    )
                ).scalar_one()
                or 0
            ),
        ),
        (
            "short-rate tables",
            int(
                session.execute(
                    sa.select(sa.func.count(models.ShortRateCancellationTable.id)).where(
                        models.ShortRateCancellationTable.insurance_company_id == company_id
                    )
                ).scalar_one()
                or 0
            ),
        ),
        (
            "underwriting manuals",
            int(
                session.execute(
                    sa.select(sa.func.count(models.UnderwritingManual.id)).where(
                        models.UnderwritingManual.insurance_company_id == company_id
                    )
                ).scalar_one()
                or 0
            ),
        ),
    ]
    blocking = [f"{count} {label}" for label, count in dependency_checks if count > 0]
    if blocking:
        raise CatalogError(
            f"Cannot delete insurance company '{company.name}' because it is referenced by: {', '.join(blocking)}.",
            409,
        )

    company_name = company.name
    session.delete(company)
    create_audit_log(
        db,
        "insurance_company_delete",
        "InsuranceCompany",
        company_id,
        changes={"name": company_name},
        note=f"Deleted by {actor.email}",
    )
    session.commit()
    logger.info("catalog.insurance_company.deleted", company_id=company_id, name=company_name, actor_user_id=actor.id)
