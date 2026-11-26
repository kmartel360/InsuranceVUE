"""Typed service layer for insurer commission agreements (CommissionCompanyAgreement).

Replaces the legacy Flask ``app/api/commission_agreements.py`` handler logic with:
- Proper combined filtering (``is_active`` + ``insurance_company_id`` + ``line_of_business_id``)
- Clearing nullable fields (``end_date``, ``label``, ``transaction_types``, ``notes``) on update
- Referential integrity checks blocking hard-delete when referenced by policies/quotes/transactions
- Optional ``auto_close_previous`` for overlapping open-ended agreements
- Structured ``structlog`` events and ``AuditLog`` entries on all mutations
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any, cast

import sqlalchemy as sa
from sqlalchemy.orm import Session, joinedload

import models
from app.extensions import db
from app.observability import get_logger
from app.utils.core.audit import create_audit_log

logger = get_logger(__name__)

_AgreementModel: Any = models.CommissionCompanyAgreement


def _agreement_load_options() -> tuple[Any, Any]:
    return (
        joinedload(cast(Any, _AgreementModel.insurance_company)),
        joinedload(cast(Any, _AgreementModel.line_of_business)),
    )


class CommissionAgreementServiceError(Exception):
    """Domain error with HTTP status code and optional conflict details."""

    def __init__(
        self,
        message: str,
        status_code: int = 400,
        conflicts: list[dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.conflicts = conflicts


def _now_utc_naive() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def _today_utc() -> date:
    return datetime.now(UTC).date()


def _normalize_transaction_types(raw: str | None) -> str | None:
    if raw is None:
        return None
    parts = [part.strip().upper() for part in raw.split(",") if part.strip()]
    if not parts:
        return None
    # Preserve order while deduplicating
    return ",".join(dict.fromkeys(parts))


def _tx_types_overlap(left: str | None, right: str | None) -> bool:
    """Return True if two comma-separated transaction type masks overlap (None = all)."""
    norm_left = _normalize_transaction_types(left)
    norm_right = _normalize_transaction_types(right)
    if norm_left is None or norm_right is None:
        return True
    set_left = set(norm_left.split(","))
    set_right = set(norm_right.split(","))
    return bool(set_left & set_right)


def _date_ranges_overlap(
    start_a: date,
    end_a: date | None,
    start_b: date,
    end_b: date | None,
) -> bool:
    if end_a is not None and end_a < start_b:
        return False
    return not (end_b is not None and end_b < start_a)


def _is_active_on(agreement: Any, ref_date: date) -> bool:
    if agreement.effective_date and agreement.effective_date > ref_date:
        return False
    return not (agreement.end_date and agreement.end_date < ref_date)


def serialize_agreement(agreement: Any, *, ref_date: date | None = None) -> dict[str, Any]:
    check_date = ref_date or _today_utc()
    rate_float = float(agreement.commission_rate) if agreement.commission_rate is not None else 0.0
    company = agreement.insurance_company
    lob = agreement.line_of_business
    return {
        "id": agreement.id,
        "insurance_company_id": agreement.insurance_company_id,
        "insurance_company_name": company.name if company else None,
        "line_of_business_id": agreement.line_of_business_id,
        "line_of_business_name": lob.name if lob else None,
        "label": agreement.label,
        "commission_rate": rate_float,
        "commission_rate_percent": round(rate_float * 100.0, 2),
        "effective_date": agreement.effective_date.isoformat() if agreement.effective_date else "",
        "end_date": agreement.end_date.isoformat() if agreement.end_date else None,
        "transaction_types": agreement.transaction_types,
        "is_active": _is_active_on(agreement, check_date),
        "priority": int(agreement.priority or 0),
        "notes": agreement.notes,
        "created_at": agreement.created_at.isoformat() if agreement.created_at else None,
        "updated_at": agreement.updated_at.isoformat() if agreement.updated_at else None,
        "created_by": agreement.created_by,
    }


def _find_overlapping_agreements(
    session: Session,
    *,
    insurance_company_id: int,
    line_of_business_id: int,
    effective_date: date,
    end_date: date | None = None,
    transaction_types: str | None = None,
    exclude_agreement_id: int | None = None,
) -> list[Any]:
    stmt = (
        sa.select(models.CommissionCompanyAgreement)
        .options(*_agreement_load_options())
        .where(
            models.CommissionCompanyAgreement.insurance_company_id == insurance_company_id,
            models.CommissionCompanyAgreement.line_of_business_id == line_of_business_id,
        )
        .order_by(models.CommissionCompanyAgreement.effective_date.desc())
    )
    if exclude_agreement_id is not None:
        stmt = stmt.where(models.CommissionCompanyAgreement.id != exclude_agreement_id)

    candidates = session.execute(stmt).scalars().all()
    conflicts: list[Any] = []
    for candidate in candidates:
        if not _date_ranges_overlap(
            effective_date,
            end_date,
            candidate.effective_date,
            candidate.end_date,
        ):
            continue
        if not _tx_types_overlap(transaction_types, candidate.transaction_types):
            continue
        conflicts.append(candidate)
    return conflicts


def list_agreements(
    session: Session,
    *,
    insurance_company_id: int | None = None,
    line_of_business_id: int | None = None,
    is_active: bool | None = None,
    as_of_date: date | None = None,
    page: int = 1,
    per_page: int = 50,
) -> dict[str, Any]:
    ref_date = as_of_date or _today_utc()
    safe_page = max(1, page)
    safe_per_page = max(1, min(per_page, 500))

    stmt = sa.select(models.CommissionCompanyAgreement).options(*_agreement_load_options())

    if insurance_company_id is not None:
        stmt = stmt.where(
            models.CommissionCompanyAgreement.insurance_company_id == insurance_company_id
        )
    if line_of_business_id is not None:
        stmt = stmt.where(
            models.CommissionCompanyAgreement.line_of_business_id == line_of_business_id
        )
    if is_active is True:
        stmt = stmt.where(
            models.CommissionCompanyAgreement.effective_date <= ref_date,
            sa.or_(
                models.CommissionCompanyAgreement.end_date.is_(None),
                models.CommissionCompanyAgreement.end_date >= ref_date,
            ),
        )
    elif is_active is False:
        stmt = stmt.where(
            sa.or_(
                models.CommissionCompanyAgreement.effective_date > ref_date,
                sa.and_(
                    models.CommissionCompanyAgreement.end_date.is_not(None),
                    models.CommissionCompanyAgreement.end_date < ref_date,
                ),
            )
        )

    count_stmt = sa.select(sa.func.count()).select_from(stmt.subquery())
    total = int(session.execute(count_stmt).scalar_one())

    ordered = stmt.order_by(
        models.CommissionCompanyAgreement.effective_date.desc(),
        models.CommissionCompanyAgreement.priority.desc(),
        models.CommissionCompanyAgreement.id.desc(),
    )
    rows = (
        session.execute(ordered.offset((safe_page - 1) * safe_per_page).limit(safe_per_page))
        .scalars()
        .all()
    )

    pages = (total + safe_per_page - 1) // safe_per_page if total > 0 else 0
    return {
        "agreements": [serialize_agreement(row, ref_date=ref_date) for row in rows],
        "count": len(rows),
        "total": total,
        "page": safe_page,
        "per_page": safe_per_page,
        "pages": pages,
    }


def get_agreement(session: Session, agreement_id: int) -> dict[str, Any]:
    stmt = (
        sa.select(models.CommissionCompanyAgreement)
        .options(*_agreement_load_options())
        .where(models.CommissionCompanyAgreement.id == agreement_id)
    )
    agreement = session.execute(stmt).scalar_one_or_none()
    if agreement is None:
        raise CommissionAgreementServiceError("Commission agreement not found.", status_code=404)
    return serialize_agreement(agreement)


def check_agreement_conflicts(
    session: Session,
    *,
    insurance_company_id: int,
    line_of_business_id: int,
    effective_date: date,
    end_date: date | None = None,
    transaction_types: str | None = None,
    exclude_agreement_id: int | None = None,
) -> list[dict[str, Any]]:
    if end_date is not None and end_date < effective_date:
        raise CommissionAgreementServiceError(
            "End date must be on or after effective date.",
            status_code=422,
        )
    overlaps = _find_overlapping_agreements(
        session,
        insurance_company_id=insurance_company_id,
        line_of_business_id=line_of_business_id,
        effective_date=effective_date,
        end_date=end_date,
        transaction_types=transaction_types,
        exclude_agreement_id=exclude_agreement_id,
    )
    return [serialize_agreement(row) for row in overlaps]


def create_agreement(
    session: Session,
    *,
    actor: models.User,
    insurance_company_id: int,
    line_of_business_id: int,
    commission_rate: Decimal,
    effective_date: date,
    end_date: date | None = None,
    label: str | None = None,
    transaction_types: str | None = None,
    priority: int = 0,
    notes: str | None = None,
    check_conflicts: bool = True,
    auto_close_previous: bool = False,
) -> dict[str, Any]:
    company = session.get(models.InsuranceCompany, insurance_company_id)
    if company is None:
        raise CommissionAgreementServiceError(
            f"Insurance company {insurance_company_id} not found.",
            status_code=404,
        )

    lob = session.get(models.LineOfBusiness, line_of_business_id)
    if lob is None:
        raise CommissionAgreementServiceError(
            f"Line of business {line_of_business_id} not found.",
            status_code=404,
        )

    if commission_rate < Decimal("0") or commission_rate > Decimal("1"):
        raise CommissionAgreementServiceError(
            "Commission rate must be between 0.0 and 1.0 (0% to 100%).",
            status_code=422,
        )

    if end_date is not None and end_date < effective_date:
        raise CommissionAgreementServiceError(
            "End date must be on or after effective date.",
            status_code=422,
        )

    norm_tx = _normalize_transaction_types(transaction_types)
    clean_label = label.strip() if isinstance(label, str) and label.strip() else None
    clean_notes = notes.strip() if isinstance(notes, str) and notes.strip() else None

    if auto_close_previous:
        overlaps = _find_overlapping_agreements(
            session,
            insurance_company_id=insurance_company_id,
            line_of_business_id=line_of_business_id,
            effective_date=effective_date,
            end_date=end_date,
            transaction_types=norm_tx,
        )
        close_date = effective_date - timedelta(days=1)
        for existing in overlaps:
            if existing.end_date is None and existing.effective_date <= close_date:
                existing.end_date = close_date
                existing.updated_at = _now_utc_naive()

    if check_conflicts:
        overlaps = _find_overlapping_agreements(
            session,
            insurance_company_id=insurance_company_id,
            line_of_business_id=line_of_business_id,
            effective_date=effective_date,
            end_date=end_date,
            transaction_types=norm_tx,
        )
        if overlaps:
            serialized = [serialize_agreement(row) for row in overlaps]
            raise CommissionAgreementServiceError(
                f"Agreement conflicts with {len(overlaps)} existing agreement(s) for "
                f"{company.name} / {lob.name}.",
                status_code=409,
                conflicts=serialized,
            )

    agreement = _AgreementModel(
        insurance_company_id=insurance_company_id,
        line_of_business_id=line_of_business_id,
        label=clean_label,
        commission_rate=commission_rate,
        effective_date=effective_date,
        end_date=end_date,
        transaction_types=norm_tx,
        priority=priority,
        notes=clean_notes,
        created_by=actor.id,
    )
    session.add(agreement)
    session.flush()

    data = serialize_agreement(agreement)
    create_audit_log(
        db,
        operation="create",
        entity_type="commission_company_agreement",
        entity_id=agreement.id,
        changes={
            "insurance_company_id": insurance_company_id,
            "line_of_business_id": line_of_business_id,
            "commission_rate": float(commission_rate),
            "effective_date": effective_date.isoformat(),
            "end_date": end_date.isoformat() if end_date else None,
            "transaction_types": norm_tx,
            "label": clean_label,
        },
        note=f"Created insurer commission agreement for {company.name} ({lob.name}).",
    )
    session.commit()

    logger.info(
        "commissions.agreement.created",
        agreement_id=agreement.id,
        insurance_company_id=insurance_company_id,
        line_of_business_id=line_of_business_id,
        actor_id=actor.id,
    )
    return data


def update_agreement(
    session: Session,
    *,
    actor: models.User,
    agreement_id: int,
    updates: dict[str, Any],
    check_conflicts: bool = True,
) -> dict[str, Any]:
    stmt = (
        sa.select(models.CommissionCompanyAgreement)
        .options(*_agreement_load_options())
        .where(models.CommissionCompanyAgreement.id == agreement_id)
    )
    agreement = session.execute(stmt).scalar_one_or_none()
    if agreement is None:
        raise CommissionAgreementServiceError("Commission agreement not found.", status_code=404)

    before = serialize_agreement(agreement)

    new_company_id = agreement.insurance_company_id
    if "insurance_company_id" in updates and updates["insurance_company_id"] is not None:
        candidate_company_id = int(updates["insurance_company_id"])
        if candidate_company_id != agreement.insurance_company_id:
            if session.get(models.InsuranceCompany, candidate_company_id) is None:
                raise CommissionAgreementServiceError(
                    f"Insurance company {candidate_company_id} not found.",
                    status_code=404,
                )
            new_company_id = candidate_company_id

    new_lob_id = agreement.line_of_business_id
    if "line_of_business_id" in updates and updates["line_of_business_id"] is not None:
        candidate_lob_id = int(updates["line_of_business_id"])
        if candidate_lob_id != agreement.line_of_business_id:
            if session.get(models.LineOfBusiness, candidate_lob_id) is None:
                raise CommissionAgreementServiceError(
                    f"Line of business {candidate_lob_id} not found.",
                    status_code=404,
                )
            new_lob_id = candidate_lob_id

    new_rate = agreement.commission_rate
    if "commission_rate" in updates and updates["commission_rate"] is not None:
        candidate_rate = Decimal(str(updates["commission_rate"]))
        if candidate_rate < Decimal("0") or candidate_rate > Decimal("1"):
            raise CommissionAgreementServiceError(
                "Commission rate must be between 0.0 and 1.0 (0% to 100%).",
                status_code=422,
            )
        new_rate = candidate_rate

    new_effective = agreement.effective_date
    if "effective_date" in updates and updates["effective_date"] is not None:
        new_effective = updates["effective_date"]

    new_end = agreement.end_date
    if "end_date" in updates:
        new_end = updates["end_date"]

    if new_end is not None and new_effective is not None and new_end < new_effective:
        raise CommissionAgreementServiceError(
            "End date must be on or after effective date.",
            status_code=422,
        )

    new_tx = agreement.transaction_types
    if "transaction_types" in updates:
        new_tx = _normalize_transaction_types(updates["transaction_types"])

    if check_conflicts and new_effective is not None:
        overlaps = _find_overlapping_agreements(
            session,
            insurance_company_id=new_company_id,
            line_of_business_id=new_lob_id,
            effective_date=new_effective,
            end_date=new_end,
            transaction_types=new_tx,
            exclude_agreement_id=agreement.id,
        )
        if overlaps:
            serialized = [serialize_agreement(row) for row in overlaps]
            raise CommissionAgreementServiceError(
                f"Updated agreement conflicts with {len(overlaps)} existing agreement(s).",
                status_code=409,
                conflicts=serialized,
            )

    agreement.insurance_company_id = new_company_id
    agreement.line_of_business_id = new_lob_id
    agreement.commission_rate = new_rate
    agreement.effective_date = new_effective
    agreement.end_date = new_end
    agreement.transaction_types = new_tx

    if "label" in updates:
        raw_label = updates["label"]
        agreement.label = raw_label.strip() if isinstance(raw_label, str) and raw_label.strip() else None
    if "priority" in updates and updates["priority"] is not None:
        agreement.priority = int(updates["priority"])
    if "notes" in updates:
        raw_notes = updates["notes"]
        agreement.notes = raw_notes.strip() if isinstance(raw_notes, str) and raw_notes.strip() else None

    agreement.updated_at = _now_utc_naive()
    session.flush()
    session.refresh(agreement)

    after = serialize_agreement(agreement)
    create_audit_log(
        db,
        operation="update",
        entity_type="commission_company_agreement",
        entity_id=agreement.id,
        changes={"before": before, "after": after},
        note=f"Updated insurer commission agreement #{agreement.id}.",
    )
    session.commit()

    logger.info(
        "commissions.agreement.updated",
        agreement_id=agreement.id,
        actor_id=actor.id,
    )
    return after


def end_agreement(
    session: Session,
    *,
    actor: models.User,
    agreement_id: int,
    end_date: date,
    notes: str | None = None,
) -> dict[str, Any]:
    stmt = (
        sa.select(models.CommissionCompanyAgreement)
        .options(*_agreement_load_options())
        .where(models.CommissionCompanyAgreement.id == agreement_id)
    )
    agreement = session.execute(stmt).scalar_one_or_none()
    if agreement is None:
        raise CommissionAgreementServiceError("Commission agreement not found.", status_code=404)

    if agreement.effective_date is not None and end_date < agreement.effective_date:
        raise CommissionAgreementServiceError(
            f"End date ({end_date.isoformat()}) cannot be before effective date "
            f"({agreement.effective_date.isoformat()}).",
            status_code=422,
        )

    previous_end = agreement.end_date.isoformat() if agreement.end_date else None
    agreement.end_date = end_date
    clean_notes = notes.strip() if isinstance(notes, str) and notes.strip() else None
    if clean_notes:
        existing_notes = (agreement.notes or "").strip()
        agreement.notes = f"{existing_notes}\nEnded {end_date.isoformat()}: {clean_notes}".strip()
    agreement.updated_at = _now_utc_naive()
    session.flush()

    after = serialize_agreement(agreement)
    create_audit_log(
        db,
        operation="update",
        entity_type="commission_company_agreement",
        entity_id=agreement.id,
        changes={"action": "end_agreement", "previous_end_date": previous_end, "end_date": end_date.isoformat()},
        note=f"Ended insurer commission agreement #{agreement.id} effective {end_date.isoformat()}.",
    )
    session.commit()

    logger.info(
        "commissions.agreement.ended",
        agreement_id=agreement.id,
        end_date=end_date.isoformat(),
        actor_id=actor.id,
    )
    return after


def delete_agreement(
    session: Session,
    *,
    actor: models.User,
    agreement_id: int,
) -> None:
    agreement = session.get(models.CommissionCompanyAgreement, agreement_id)
    if agreement is None:
        raise CommissionAgreementServiceError("Commission agreement not found.", status_code=404)

    rewrite_quote_count = int(
        session.execute(
            sa.select(sa.func.count(models.PolicyRewriteQuote.id)).where(
                models.PolicyRewriteQuote.commission_agreement_id == agreement_id
            )
        ).scalar_one()
    )
    term_count = int(
        session.execute(
            sa.select(sa.func.count(models.PolicyTerm.id)).where(
                models.PolicyTerm.commission_agreement_id == agreement_id
            )
        ).scalar_one()
    )
    tx_count = int(
        session.execute(
            sa.select(sa.func.count(models.PolicyTransaction.id)).where(
                models.PolicyTransaction.commission_agreement_id == agreement_id
            )
        ).scalar_one()
    )

    total_refs = rewrite_quote_count + term_count + tx_count
    if total_refs > 0:
        parts: list[str] = []
        if rewrite_quote_count:
            parts.append(f"{rewrite_quote_count} rewrite policy/quote(s)")
        if term_count:
            parts.append(f"{term_count} legacy policy term(s)")
        if tx_count:
            parts.append(f"{tx_count} legacy transaction(s)")
        raise CommissionAgreementServiceError(
            f"Cannot delete commission agreement #{agreement_id} because it is referenced by "
            f"{', '.join(parts)}. End-date the agreement instead to preserve commission history.",
            status_code=409,
        )

    snapshot = serialize_agreement(agreement)
    session.delete(agreement)
    create_audit_log(
        db,
        operation="delete",
        entity_type="commission_company_agreement",
        entity_id=agreement_id,
        changes={"deleted": snapshot},
        note=f"Deleted unreferenced insurer commission agreement #{agreement_id}.",
    )
    session.commit()

    logger.info(
        "commissions.agreement.deleted",
        agreement_id=agreement_id,
        actor_id=actor.id,
    )
