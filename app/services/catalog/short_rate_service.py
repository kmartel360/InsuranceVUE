"""Framework-agnostic Short-Rate Cancellation Table service & calculator."""

from __future__ import annotations

from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
import math
from typing import Any

import sqlalchemy as sa
from sqlalchemy.orm import Session, joinedload

import models
from app.extensions import db
from app.observability import get_logger
from app.utils.core.audit import create_audit_log

from .errors import CatalogError

logger = get_logger(__name__)


def _iso_date(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return str(value)


def serialize_short_rate_table(table: models.ShortRateCancellationTable) -> dict[str, Any]:
    company = getattr(table, "insurance_company", None)
    lob = getattr(table, "line_of_business", None)
    return {
        "id": table.id,
        "insurance_company_id": table.insurance_company_id,
        "insurance_company_name": company.name if company else None,
        "line_of_business_id": table.line_of_business_id,
        "line_of_business_name": lob.name if lob else None,
        "name": table.name,
        "table_type": table.table_type,
        "tiers": list(table.tiers or []),
        "is_active": bool(table.is_active),
        "notes": table.notes,
        "created_at": _iso_date(table.created_at),
    }


def validate_and_normalize_tiers(table_type: str, tiers: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Validate short-rate tiers (bounds, types, no overlapping day ranges) and return sorted list."""
    if not isinstance(tiers, list) or len(tiers) == 0:
        raise CatalogError("tiers must be a non-empty list", 422)

    normalized: list[dict[str, Any]] = []
    for i, tier in enumerate(tiers):
        if not isinstance(tier, dict):
            raise CatalogError(f"tier[{i}] must be an object", 422)
        day_from = tier.get("day_from")
        day_to = tier.get("day_to")
        if (
            isinstance(day_from, bool)
            or isinstance(day_to, bool)
            or not isinstance(day_from, int)
            or not isinstance(day_to, int)
        ):
            raise CatalogError(f"tier[{i}] must have integer day_from and day_to", 422)
        if day_from < 1:
            raise CatalogError(f"tier[{i}] day_from must be >= 1 (0 days in force cannot use short-rate)", 422)
        if day_from > day_to:
            raise CatalogError(f"tier[{i}] day_from must be <= day_to", 422)
        if day_to > 3660:
            raise CatalogError(f"tier[{i}] day_to must be <= 3660", 422)

        if table_type == "lookup":
            retained = tier.get("retained_pct")
            if (
                isinstance(retained, bool)
                or not isinstance(retained, (int, float))
                or not math.isfinite(retained)
            ):
                raise CatalogError(f"tier[{i}] lookup tier must have finite numeric retained_pct", 422)
            if retained < 0 or retained > 100:
                raise CatalogError(f"tier[{i}] retained_pct must be between 0 and 100", 422)
            normalized.append({
                "day_from": day_from,
                "day_to": day_to,
                "retained_pct": retained,
            })
        elif table_type == "formula":
            formula = tier.get("formula")
            if formula not in ("pro_rata", "pro_rata_plus_penalty"):
                raise CatalogError(f"tier[{i}] formula must be 'pro_rata' or 'pro_rata_plus_penalty'", 422)
            entry: dict[str, Any] = {
                "day_from": day_from,
                "day_to": day_to,
                "formula": formula,
            }
            if formula == "pro_rata_plus_penalty":
                penalty = tier.get("penalty_pct")
                if (
                    isinstance(penalty, bool)
                    or not isinstance(penalty, (int, float))
                    or not math.isfinite(penalty)
                ):
                    raise CatalogError(
                        f"tier[{i}] pro_rata_plus_penalty tier must have finite numeric penalty_pct",
                        422,
                    )
                if penalty < 0 or penalty > 100:
                    raise CatalogError(f"tier[{i}] penalty_pct must be between 0 and 100", 422)
                entry["penalty_pct"] = penalty
            normalized.append(entry)
        else:
            raise CatalogError("table_type must be 'lookup' or 'formula'", 422)

    normalized.sort(key=lambda t: (int(t["day_from"]), int(t["day_to"])))
    for idx in range(1, len(normalized)):
        prev = normalized[idx - 1]
        curr = normalized[idx]
        if int(curr["day_from"]) <= int(prev["day_to"]):
            raise CatalogError(
                f"Overlapping tiers: days {prev['day_from']}–{prev['day_to']} overlaps with {curr['day_from']}–{curr['day_to']}.",
                422,
            )

    return normalized


def _ensure_fks_exist(
    session: Session,
    *,
    insurance_company_id: int,
    line_of_business_id: int | None,
) -> None:
    if session.get(models.InsuranceCompany, insurance_company_id) is None:
        raise CatalogError(f"Insurance company {insurance_company_id} not found", 404)
    if line_of_business_id is not None and session.get(models.LineOfBusiness, line_of_business_id) is None:
        raise CatalogError(f"Line of business {line_of_business_id} not found", 404)


def list_short_rate_tables(
    session: Session,
    *,
    insurance_company_id: int | None = None,
    line_of_business_id: int | None = None,
    include_inactive: bool = False,
) -> list[dict[str, Any]]:
    stmt = sa.select(models.ShortRateCancellationTable).options(
        joinedload(models.ShortRateCancellationTable.insurance_company),
        joinedload(models.ShortRateCancellationTable.line_of_business),
    )
    if insurance_company_id is not None:
        stmt = stmt.where(models.ShortRateCancellationTable.insurance_company_id == insurance_company_id)
    if line_of_business_id is not None:
        stmt = stmt.where(
            sa.or_(
                models.ShortRateCancellationTable.line_of_business_id == line_of_business_id,
                models.ShortRateCancellationTable.line_of_business_id.is_(None),
            )
        )
    if not include_inactive:
        stmt = stmt.where(models.ShortRateCancellationTable.is_active.is_(True))
    rows = session.execute(stmt.order_by(models.ShortRateCancellationTable.name)).scalars().all()
    return [serialize_short_rate_table(t) for t in rows]


def get_short_rate_table(session: Session, table_id: int) -> dict[str, Any]:
    table = session.execute(
        sa.select(models.ShortRateCancellationTable)
        .options(
            joinedload(models.ShortRateCancellationTable.insurance_company),
            joinedload(models.ShortRateCancellationTable.line_of_business),
        )
        .where(models.ShortRateCancellationTable.id == table_id)
    ).scalar_one_or_none()
    if table is None:
        raise CatalogError("Short rate table not found", 404)
    return serialize_short_rate_table(table)


def create_short_rate_table(
    session: Session,
    data: dict[str, Any],
    *,
    actor: models.User,
) -> dict[str, Any]:
    company_id = int(data["insurance_company_id"])
    lob_id = data.get("line_of_business_id")
    _ensure_fks_exist(session, insurance_company_id=company_id, line_of_business_id=lob_id)

    table_type = str(data.get("table_type") or "lookup")
    tiers = validate_and_normalize_tiers(table_type, data.get("tiers") or [])

    table = models.ShortRateCancellationTable()
    table.insurance_company_id = company_id
    table.line_of_business_id = lob_id
    table.name = str(data["name"]).strip()
    table.table_type = table_type
    table.tiers = tiers
    table.is_active = bool(data.get("is_active", True))
    table.notes = data.get("notes")

    session.add(table)
    session.flush()

    create_audit_log(
        db,
        "short_rate_table_create",
        "ShortRateCancellationTable",
        table.id,
        changes={
            "name": table.name,
            "insurance_company_id": table.insurance_company_id,
            "line_of_business_id": table.line_of_business_id,
            "table_type": table.table_type,
            "tier_count": len(tiers),
        },
        note=f"Created by {actor.email}",
    )
    session.commit()
    logger.info("catalog.short_rate.created", table_id=table.id, name=table.name, actor_user_id=actor.id)
    return serialize_short_rate_table(table)


def update_short_rate_table(
    session: Session,
    table_id: int,
    data: dict[str, Any],
    *,
    actor: models.User,
) -> dict[str, Any]:
    table = session.get(models.ShortRateCancellationTable, table_id)
    if table is None:
        raise CatalogError("Short rate table not found", 404)

    next_company_id = int(data["insurance_company_id"]) if "insurance_company_id" in data and data["insurance_company_id"] is not None else table.insurance_company_id
    next_lob_id = data.get("line_of_business_id", table.line_of_business_id)
    if "insurance_company_id" in data or "line_of_business_id" in data:
        _ensure_fks_exist(session, insurance_company_id=next_company_id, line_of_business_id=next_lob_id)

    next_table_type = str(data["table_type"]) if "table_type" in data and data["table_type"] is not None else table.table_type
    next_tiers = data["tiers"] if "tiers" in data and data["tiers"] is not None else list(table.tiers or [])
    if "tiers" in data or "table_type" in data:
        next_tiers = validate_and_normalize_tiers(next_table_type, next_tiers)

    changes: dict[str, Any] = {}
    updates: dict[str, Any] = {
        "insurance_company_id": next_company_id,
        "line_of_business_id": next_lob_id,
        "table_type": next_table_type,
        "tiers": next_tiers,
    }
    for optional_field in ("name", "is_active", "notes"):
        if optional_field in data:
            val = data[optional_field]
            if optional_field == "name" and val is not None:
                val = str(val).strip()
            updates[optional_field] = val

    for field, new_val in updates.items():
        old_val = getattr(table, field)
        if old_val != new_val:
            changes[field] = (
                {"old": len(old_val or []), "new": len(new_val or [])}
                if field == "tiers"
                else {"old": old_val, "new": new_val}
            )
            setattr(table, field, new_val)

    if changes:
        create_audit_log(
            db,
            "short_rate_table_update",
            "ShortRateCancellationTable",
            table.id,
            changes=changes,
            note=f"Updated by {actor.email}",
        )
    session.commit()
    logger.info("catalog.short_rate.updated", table_id=table.id, fields=sorted(changes), actor_user_id=actor.id)
    return serialize_short_rate_table(table)


def deactivate_short_rate_table(
    session: Session,
    table_id: int,
    *,
    actor: models.User,
) -> None:
    table = session.get(models.ShortRateCancellationTable, table_id)
    if table is None:
        raise CatalogError("Short rate table not found", 404)
    table.is_active = False
    create_audit_log(
        db,
        "short_rate_table_deactivate",
        "ShortRateCancellationTable",
        table.id,
        changes={"is_active": False, "name": table.name},
        note=f"Deactivated by {actor.email}",
    )
    session.commit()
    logger.info("catalog.short_rate.deactivated", table_id=table.id, actor_user_id=actor.id)


def calculate_short_rate(
    session: Session,
    *,
    table_id: int,
    annual_premium: Decimal,
    start_date: date,
    cancellation_date: date,
    expiry_date: date | None = None,
    amount_paid: Decimal | None = None,
) -> dict[str, Any]:
    """Compute short-rate retention, refund, and optional paid-amount settlement."""
    table = session.get(models.ShortRateCancellationTable, table_id)
    if table is None or not table.is_active:
        raise CatalogError("Short rate table not found or inactive", 404)

    if not annual_premium.is_finite():
        raise CatalogError("annual_premium must be a finite number", 400)
    if annual_premium <= Decimal("0"):
        raise CatalogError("annual_premium must be greater than zero", 400)

    if amount_paid is not None:
        if not amount_paid.is_finite():
            raise CatalogError("amount_paid must be a finite number", 400)
        if amount_paid < Decimal("0"):
            raise CatalogError("amount_paid cannot be negative", 400)

    term_days = 365
    if expiry_date is not None:
        term_days = (expiry_date - start_date).days
        if term_days <= 0:
            raise CatalogError("expiry_date must be after start_date", 400)
        if cancellation_date > expiry_date:
            raise CatalogError("cancellation_date cannot be after expiry_date", 400)

    days_in_force = (cancellation_date - start_date).days
    if days_in_force <= 0:
        raise CatalogError(
            "cancellation_date must be after start_date; a policy with 0 days in force cannot use a short-rate calculation.",
            400,
        )
    if expiry_date is None and days_in_force > term_days:
        raise CatalogError(
            "cancellation_date exceeds 365 days from start_date; provide expiry_date for leap-year or multi-year terms.",
            400,
        )

    tiers: list[dict[str, Any]] = list(table.tiers or [])
    matching_tier: dict[str, Any] | None = None
    for tier in tiers:
        if int(tier["day_from"]) <= days_in_force <= int(tier["day_to"]):
            matching_tier = tier
            break

    # Only fall back to the Day-365 tier on Day 366 of a 366-day leap-year term.
    if matching_tier is None and tiers:
        last = tiers[-1]
        if days_in_force == 366 and term_days == 366 and int(last["day_to"]) == 365:
            matching_tier = last

    if matching_tier is None:
        raise CatalogError(f"No tier found for {days_in_force} days in force", 400)

    two = Decimal("0.01")
    if table.table_type == "lookup":
        retained_pct = Decimal(str(matching_tier["retained_pct"]))
        retained_amount = (annual_premium * retained_pct / Decimal("100")).quantize(two, ROUND_HALF_UP)
        pro_rata_earned: Decimal | None = None
        penalty_pct: Decimal | None = None
        penalty_amount: Decimal | None = None
    else:
        pro_rata_earned = (annual_premium * Decimal(days_in_force) / Decimal(term_days)).quantize(two, ROUND_HALF_UP)
        if matching_tier["formula"] == "pro_rata":
            retained_amount = pro_rata_earned
            retained_pct = (pro_rata_earned / annual_premium * Decimal("100")).quantize(two, ROUND_HALF_UP)
            penalty_pct = Decimal("0")
            penalty_amount = Decimal("0")
        else:
            penalty_pct = Decimal(str(matching_tier["penalty_pct"]))
            penalty_amount = (annual_premium * penalty_pct / Decimal("100")).quantize(two, ROUND_HALF_UP)
            retained_amount = (pro_rata_earned + penalty_amount).quantize(two, ROUND_HALF_UP)
            retained_pct = (retained_amount / annual_premium * Decimal("100")).quantize(two, ROUND_HALF_UP)

    refund_amount = (annual_premium - retained_amount).quantize(two, ROUND_HALF_UP)
    if refund_amount < Decimal("0"):
        refund_amount = Decimal("0.00")
        retained_amount = annual_premium.quantize(two, ROUND_HALF_UP)
        retained_pct = Decimal("100.00")

    amount_paid_str: str | None = None
    balance_due_str: str | None = None
    net_refund_str: str | None = None
    if amount_paid is not None:
        paid = amount_paid.quantize(two, ROUND_HALF_UP)
        amount_paid_str = str(paid)
        net_diff = (paid - retained_amount).quantize(two, ROUND_HALF_UP)
        if net_diff >= Decimal("0"):
            balance_due_str = "0.00"
            net_refund_str = str(net_diff)
        else:
            balance_due_str = str((-net_diff).quantize(two, ROUND_HALF_UP))
            net_refund_str = "0.00"

    return {
        "table_id": table.id,
        "table_name": table.name,
        "table_type": table.table_type,
        "days_in_force": days_in_force,
        "term_days": term_days,
        "annual_premium": str(annual_premium),
        "tier": matching_tier,
        "retained_pct": str(retained_pct),
        "retained_amount": str(retained_amount),
        "refund_amount": str(refund_amount),
        "pro_rata_earned": str(pro_rata_earned) if pro_rata_earned is not None else None,
        "penalty_pct": str(penalty_pct) if penalty_pct is not None else None,
        "penalty_amount": str(penalty_amount) if penalty_amount is not None else None,
        "amount_paid": amount_paid_str,
        "balance_due": balance_due_str,
        "net_refund_amount": net_refund_str,
    }
