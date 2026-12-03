"""Framework-agnostic Line of Business CRUD service with dependency checks & audit logs."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import sqlalchemy as sa
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

import models
from app.extensions import db
from app.observability import get_logger
from app.utils.core.audit import create_audit_log

from .errors import CatalogError

logger = get_logger(__name__)

_DEDICATED_COVERAGE_TYPES = frozenset({"auto", "home", "garage_auto"})


def _validate_coverage_form_combo(
    coverage_type: str | None,
    form_id: int | None,
) -> None:
    if form_id is not None and coverage_type in _DEDICATED_COVERAGE_TYPES:
        raise CatalogError(
            f"A line of business with built-in coverage type '{coverage_type}' cannot also use a custom coverage-builder form.",
            422,
            error="Conflicting coverage configuration",
        )


def serialize_line_of_business(lob: models.LineOfBusiness) -> dict[str, Any]:
    rewrite_form = getattr(lob, "coverage_builder_rewrite_form", None)
    return {
        "id": lob.id,
        "name": lob.name,
        "commission_rate": float(lob.commission_rate) if lob.commission_rate is not None else None,
        "raw_lobs": lob.raw_lobs,
        "is_active": bool(lob.is_active),
        "business_segment": lob.business_segment,
        "coverage_type": lob.coverage_type,
        "coverage_builder_rewrite_form_id": lob.coverage_builder_rewrite_form_id,
        "coverage_builder_rewrite_form_name": rewrite_form.name if rewrite_form else None,
    }


def _validate_rewrite_form(session: Session, form_id: int | None) -> None:
    if form_id is None:
        return
    form = session.get(models.CoverageBuilderRewriteForm, form_id)
    if form is None or (form.published_version or 0) < 1:
        raise CatalogError(
            "Choose a form with a published version.",
            422,
            error="Invalid rewrite form",
        )


def _check_duplicate_name(session: Session, name: str, *, exclude_id: int | None = None) -> None:
    stmt = sa.select(models.LineOfBusiness.id).where(
        sa.func.lower(models.LineOfBusiness.name) == name.lower()
    )
    if exclude_id is not None:
        stmt = stmt.where(models.LineOfBusiness.id != exclude_id)
    if session.execute(stmt.limit(1)).scalar_one_or_none() is not None:
        raise CatalogError(
            f'A line of business named "{name}" already exists.',
            409,
            error="Duplicate name",
        )


def list_lines_of_business(
    session: Session,
    *,
    include_inactive: bool = False,
) -> list[dict[str, Any]]:
    stmt = sa.select(models.LineOfBusiness).options(
        joinedload(models.LineOfBusiness.coverage_builder_rewrite_form)
    )
    if not include_inactive:
        stmt = stmt.where(models.LineOfBusiness.is_active.is_(True))
    rows = session.execute(stmt.order_by(models.LineOfBusiness.name)).scalars().all()
    return [serialize_line_of_business(lob) for lob in rows]


def get_line_of_business(session: Session, lob_id: int) -> dict[str, Any]:
    lob = session.execute(
        sa.select(models.LineOfBusiness)
        .options(joinedload(models.LineOfBusiness.coverage_builder_rewrite_form))
        .where(models.LineOfBusiness.id == lob_id)
    ).scalar_one_or_none()
    if lob is None:
        raise CatalogError("Line of business not found", 404)
    return serialize_line_of_business(lob)


def create_line_of_business(
    session: Session,
    data: dict[str, Any],
    *,
    actor: models.User,
) -> dict[str, Any]:
    name = str(data["name"]).strip()
    _check_duplicate_name(session, name)
    _validate_rewrite_form(session, data.get("coverage_builder_rewrite_form_id"))
    _validate_coverage_form_combo(
        data.get("coverage_type"), data.get("coverage_builder_rewrite_form_id")
    )

    lob = models.LineOfBusiness()
    lob.name = name
    lob.commission_rate = (
        Decimal(str(data["commission_rate"])) if data.get("commission_rate") is not None else None
    )
    lob.raw_lobs = data.get("raw_lobs")
    lob.is_active = bool(data.get("is_active", True))
    lob.business_segment = data.get("business_segment")
    lob.coverage_type = data.get("coverage_type")
    lob.coverage_builder_rewrite_form_id = data.get("coverage_builder_rewrite_form_id")

    session.add(lob)
    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        raise CatalogError(
            f'A line of business named "{name}" already exists.',
            409,
            error="Duplicate name",
        ) from exc

    create_audit_log(
        db,
        "line_of_business_create",
        "LineOfBusiness",
        lob.id,
        changes={
            "name": lob.name,
            "business_segment": lob.business_segment,
            "coverage_type": lob.coverage_type,
            "is_active": lob.is_active,
        },
        note=f"Created by {actor.email}",
    )
    session.commit()
    logger.info("catalog.line_of_business.created", lob_id=lob.id, name=lob.name, actor_user_id=actor.id)
    return serialize_line_of_business(lob)


def _check_contract_type_mutation_allowed(
    session: Session,
    lob: models.LineOfBusiness,
    *,
    next_coverage_type: str | None,
    next_form_id: int | None,
) -> None:
    coverage_changed = next_coverage_type != lob.coverage_type
    form_changed = next_form_id != lob.coverage_builder_rewrite_form_id
    if not coverage_changed and not form_changed:
        return

    existing_quotes = list(
        session.execute(
            sa.select(models.PolicyRewriteQuote).where(
                models.PolicyRewriteQuote.line_of_business_id == lob.id
            )
        )
        .scalars()
        .all()
    )
    if not existing_quotes:
        return

    # Preserve the supported safe upgrade from commercial -> garage_auto when all existing
    # quotes are unrecorded blank commercial stubs (converted atomically below).
    if (
        not form_changed
        and lob.coverage_builder_rewrite_form_id is None
        and lob.coverage_type in (None, "commercial")
        and next_coverage_type == "garage_auto"
    ):
        from app.services.policy.rewrite_lines import garage_auto as garage_auto_line

        if all(
            q.assets_unrecorded and garage_auto_line.is_blank_commercial_contract(q.contract_data)
            for q in existing_quotes
            if q.status in ("quote", "issued")
        ):
            return

    raise CatalogError(
        f"Cannot change coverage type or custom form on '{lob.name}' because {len(existing_quotes)} "
        "existing quote(s)/policy(ies) depend on its current contract format.",
        409,
        error="Line of business in use",
    )


def update_line_of_business(
    session: Session,
    lob_id: int,
    data: dict[str, Any],
    *,
    actor: models.User,
) -> dict[str, Any]:
    lob = session.execute(
        sa.select(models.LineOfBusiness)
        .where(models.LineOfBusiness.id == lob_id)
        .with_for_update()
    ).scalar_one_or_none()
    if lob is None:
        raise CatalogError("Line of business not found", 404)

    next_coverage_type = data["coverage_type"] if "coverage_type" in data else lob.coverage_type
    next_form_id = (
        data["coverage_builder_rewrite_form_id"]
        if "coverage_builder_rewrite_form_id" in data
        else lob.coverage_builder_rewrite_form_id
    )
    if "coverage_builder_rewrite_form_id" in data:
        _validate_rewrite_form(session, next_form_id)
    _validate_coverage_form_combo(next_coverage_type, next_form_id)
    _check_contract_type_mutation_allowed(
        session,
        lob,
        next_coverage_type=next_coverage_type,
        next_form_id=next_form_id,
    )

    changes: dict[str, Any] = {}
    if "name" in data and data["name"] is not None:
        cleaned = str(data["name"]).strip()
        if cleaned.lower() != lob.name.lower():
            _check_duplicate_name(session, cleaned, exclude_id=lob.id)
        if cleaned != lob.name:
            changes["name"] = {"old": lob.name, "new": cleaned}
            lob.name = cleaned

    if "commission_rate" in data:
        old_rate = lob.commission_rate
        new_rate = Decimal(str(data["commission_rate"])) if data["commission_rate"] is not None else None
        if old_rate != new_rate:
            changes["commission_rate"] = {
                "old": str(old_rate) if old_rate is not None else None,
                "new": str(new_rate) if new_rate is not None else None,
            }
            lob.commission_rate = new_rate

    for field in (
        "raw_lobs",
        "is_active",
        "business_segment",
        "coverage_type",
        "coverage_builder_rewrite_form_id",
    ):
        if field in data:
            old_val = getattr(lob, field)
            new_val = data[field]
            if old_val != new_val:
                changes[field] = {"old": old_val, "new": new_val}
                setattr(lob, field, new_val)

    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        raise CatalogError(
            f'A line of business named "{lob.name}" already exists.',
            409,
            error="Duplicate name",
        ) from exc

    if changes:
        create_audit_log(
            db,
            "line_of_business_update",
            "LineOfBusiness",
            lob.id,
            changes=changes,
            note=f"Updated by {actor.email}",
        )
    if lob.coverage_type == "garage_auto" and (
        "coverage_type" in changes or data.get("coverage_type") == "garage_auto"
    ):
        _convert_unrecorded_commercial_quotes_to_garage_auto(session, lob, actor=actor)
    session.commit()
    logger.info("catalog.line_of_business.updated", lob_id=lob.id, fields=sorted(changes), actor_user_id=actor.id)
    return serialize_line_of_business(lob)


def _convert_unrecorded_commercial_quotes_to_garage_auto(
    session: Session,
    lob: models.LineOfBusiness,
    *,
    actor: models.User,
) -> int:
    """Upgrade empty unrecorded commercial stubs on a Garage Auto LOB to garage_auto."""
    from copy import deepcopy

    from app.services.policy import rewrite_change_service as changes
    from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError, json_safe
    from app.services.policy.rewrite_lines import garage_auto as garage_auto_line
    from app.utils.core.optimistic_locking import increment_version

    quotes = list(
        session.execute(
            sa.select(models.PolicyRewriteQuote)
            .where(
                models.PolicyRewriteQuote.line_of_business_id == lob.id,
                models.PolicyRewriteQuote.assets_unrecorded.is_(True),
                models.PolicyRewriteQuote.status.in_(("quote", "issued")),
            )
            .with_for_update()
        )
        .scalars()
        .all()
    )
    converted_count = 0
    for quote in quotes:
        if not garage_auto_line.is_blank_commercial_contract(quote.contract_data):
            continue
        converted = json_safe(garage_auto_line.default_contract_from_commercial(quote.contract_data))
        quote.contract_data = converted
        increment_version(quote)
        session.flush()
        if quote.status == "issued":
            try:
                tip = changes.active_tip(quote)
                snapshot = changes.issued_snapshot(quote, tip)
            except PolicyRewriteQuoteError:
                snapshot = None
            if snapshot is not None:
                snapshot["contract_data"] = deepcopy(converted)
                change_id = tip.id if tip else None
                has_prior = (
                    session.execute(
                        sa.select(models.PolicyRewriteRevision.id)
                        .where(
                            models.PolicyRewriteRevision.quote_id == quote.id,
                            models.PolicyRewriteRevision.change_id == change_id,
                            models.PolicyRewriteRevision.revision_type.in_(
                                ("asset_baseline", "asset_edit")
                            ),
                        )
                        .limit(1)
                    ).scalar_one_or_none()
                    is not None
                )
                session.add(
                    models.PolicyRewriteRevision(
                        quote_id=quote.id,
                        quote_version=quote.version,
                        change_id=change_id,
                        revision_type="asset_edit" if has_prior else "asset_baseline",
                        contract_snapshot=snapshot,
                        created_by_user_id=actor.id,
                    )
                )
        converted_count += 1
    if converted_count:
        create_audit_log(
            db,
            "line_of_business_convert_unrecorded_garage",
            "LineOfBusiness",
            lob.id,
            changes={"converted_quotes": converted_count},
            note=f"Auto-converted {converted_count} unrecorded commercial stub(s) to garage_auto by {actor.email}",
        )
    return converted_count


def delete_line_of_business(
    session: Session,
    lob_id: int,
    *,
    actor: models.User,
) -> None:
    lob = session.execute(
        sa.select(models.LineOfBusiness)
        .where(models.LineOfBusiness.id == lob_id)
        .with_for_update()
    ).scalar_one_or_none()
    if lob is None:
        raise CatalogError("Line of business not found", 404)

    dependency_checks: list[tuple[str, int]] = [
        (
            "policy rewrite quotes/policies",
            int(
                session.execute(
                    sa.select(sa.func.count(models.PolicyRewriteQuote.id)).where(
                        models.PolicyRewriteQuote.line_of_business_id == lob_id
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
                        models.CommissionCompanyAgreement.line_of_business_id == lob_id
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
                        models.ShortRateCancellationTable.line_of_business_id == lob_id
                    )
                ).scalar_one()
                or 0
            ),
        ),
        (
            "policy document templates",
            int(
                session.execute(
                    sa.select(sa.func.count(models.PolicyRewriteDocumentTemplate.id)).where(
                        models.PolicyRewriteDocumentTemplate.line_of_business_id == lob_id
                    )
                ).scalar_one()
                or 0
            ),
        ),
    ]
    blocking = [f"{count} {label}" for label, count in dependency_checks if count > 0]
    if blocking:
        raise CatalogError(
            f"Cannot delete line of business '{lob.name}' because it is referenced by: {', '.join(blocking)}. "
            "Deactivate it instead (is_active=false).",
            409,
        )

    lob_name = lob.name
    session.delete(lob)
    create_audit_log(
        db,
        "line_of_business_delete",
        "LineOfBusiness",
        lob_id,
        changes={"name": lob_name},
        note=f"Deleted by {actor.email}",
    )
    session.commit()
    logger.info("catalog.line_of_business.deleted", lob_id=lob_id, name=lob_name, actor_user_id=actor.id)
