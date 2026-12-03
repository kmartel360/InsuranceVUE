"""Framework-agnostic Per-Insurer Ontario Auto Offerings service."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

import sqlalchemy as sa
from sqlalchemy.orm import Session

import models
from app.extensions import db
from app.observability import get_logger
from app.services.policy.rewrite_auto.pak_catalogue import PAK_CODES
from app.utils.core.audit import create_audit_log

from .auto_offerings_catalogue import (
    AB_SCOPES,
    AVAILABILITY_STATUSES,
    BUNDLE_KINDS,
    CANONICAL_OFFERING_BY_CODE,
    CANONICAL_OFFERING_ORDER,
    JURISDICTION,
    LIMIT_UNITS,
    MARKET_SEGMENTS,
    OFFERING_SCOPES,
    POLICY_TERM_OPTIONS,
    PRODUCT,
    SCHEMA_VERSION,
    get_auto_offerings_catalogue,
)
from .auto_offerings_presets import get_carrier_preset, resolve_preset_key
from .errors import CatalogError

logger = get_logger(__name__)

_PAK_CODE_SET = set(PAK_CODES)


def _iso_dt(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return str(value)


def _clean_opt_str(value: Any, *, max_length: int) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    if len(text) > max_length:
        raise CatalogError(f"Text exceeds maximum length of {max_length} characters.", 422)
    return text


def _normalize_int_list(values: Any, *, field_name: str, allow_zero: bool = False) -> list[int]:
    if values is None:
        return []
    if not isinstance(values, list):
        raise CatalogError(f"{field_name} must be a list of integers.", 422)
    if len(values) > 50:
        raise CatalogError(f"{field_name} cannot exceed 50 entries.", 422)
    cleaned: set[int] = set()
    for val in values:
        if isinstance(val, bool) or not isinstance(val, int):
            raise CatalogError(f"{field_name} entries must be integers.", 422)
        if allow_zero:
            if val < 0:
                raise CatalogError(f"{field_name} entries must be >= 0.", 422)
        else:
            if val <= 0:
                raise CatalogError(f"{field_name} entries must be > 0.", 422)
        cleaned.add(val)
    return sorted(cleaned)


def _normalize_range(value: Any, *, field_name: str, allow_zero: bool = False) -> dict[str, int | None] | None:
    if value is None:
        return None
    if not isinstance(value, dict):
        raise CatalogError(f"{field_name} must be an object.", 422)
    min_val = value.get("min")
    max_val = value.get("max")
    increment = value.get("increment")

    for key, val in (("min", min_val), ("max", max_val), ("increment", increment)):
        if val is None:
            continue
        if isinstance(val, bool) or not isinstance(val, int):
            raise CatalogError(f"{field_name}.{key} must be an integer.", 422)
        if key == "increment":
            if val <= 0:
                raise CatalogError(f"{field_name}.increment must be > 0.", 422)
        elif allow_zero:
            if val < 0:
                raise CatalogError(f"{field_name}.{key} must be >= 0.", 422)
        else:
            if val <= 0:
                raise CatalogError(f"{field_name}.{key} must be > 0.", 422)

    if min_val is None and max_val is None and increment is None:
        return None
    if min_val is not None and max_val is not None and min_val > max_val:
        raise CatalogError(f"{field_name}.min cannot exceed {field_name}.max.", 422)
    result: dict[str, int | None] = {"min": min_val, "max": max_val}
    if increment is not None:
        result["increment"] = increment
    return result


def _default_offering_entry(code: str) -> dict[str, Any]:
    defn = CANONICAL_OFFERING_BY_CODE[code]
    return {
        "code": code,
        "availability": "unverified",
        "scope": defn["default_scope"],
        "carrier_form_code": None,
        "carrier_label": None,
        "limit_unit": defn["limit_unit"],
        "allowed_limits": [],
        "limit_range": None,
        "allowed_deductibles": [],
        "deductible_range": None,
        "allowed_durations_months": [],
        "notes": None,
    }


def _merge_saved_offerings(saved_offerings: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    by_code: dict[str, dict[str, Any]] = {}
    for raw in saved_offerings or []:
        code = raw.get("code")
        if code in CANONICAL_OFFERING_BY_CODE:
            base = _default_offering_entry(code)
            base.update({
                "availability": raw.get("availability", "unverified"),
                "scope": raw.get("scope") or base["scope"],
                "carrier_form_code": raw.get("carrier_form_code"),
                "carrier_label": raw.get("carrier_label"),
                "limit_unit": raw.get("limit_unit") or base["limit_unit"],
                "allowed_limits": list(raw.get("allowed_limits") or []),
                "limit_range": dict(raw["limit_range"]) if raw.get("limit_range") else None,
                "allowed_deductibles": list(raw.get("allowed_deductibles") or []),
                "deductible_range": dict(raw["deductible_range"]) if raw.get("deductible_range") else None,
                "allowed_durations_months": list(raw.get("allowed_durations_months") or []),
                "notes": raw.get("notes"),
            })
            by_code[code] = base
    return [by_code.get(code, _default_offering_entry(code)) for code in CANONICAL_OFFERING_ORDER]


def _validate_and_normalize_offerings(raw_offerings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not isinstance(raw_offerings, list):
        raise CatalogError("offerings must be a list.", 422)
    seen: set[str] = set()
    by_code: dict[str, dict[str, Any]] = {}

    for idx, entry in enumerate(raw_offerings):
        if not isinstance(entry, dict):
            raise CatalogError(f"offerings[{idx}] must be an object.", 422)
        code = entry.get("code")
        if code not in CANONICAL_OFFERING_BY_CODE:
            raise CatalogError(f"Unknown offering code '{code}'.", 422)
        if code in seen:
            raise CatalogError(f"Duplicate offering code '{code}'.", 422)
        seen.add(code)

        defn = CANONICAL_OFFERING_BY_CODE[code]
        availability = entry.get("availability", "unverified")
        if availability not in AVAILABILITY_STATUSES:
            raise CatalogError(f"Invalid availability '{availability}' for '{code}'.", 422)

        scope = entry.get("scope") or defn["default_scope"]
        if scope not in OFFERING_SCOPES:
            raise CatalogError(f"Invalid scope '{scope}' for '{code}'.", 422)

        limit_unit = entry.get("limit_unit") or defn["limit_unit"]
        if limit_unit not in LIMIT_UNITS:
            raise CatalogError(f"Invalid limit_unit '{limit_unit}' for '{code}'.", 422)
        if limit_unit == "days" and not defn["supports_day_limits"]:
            raise CatalogError(f"Day-based limits are not supported for '{code}'.", 422)

        allow_zero_deductible = code == "dcpd"
        by_code[code] = {
            "code": code,
            "availability": availability,
            "scope": scope,
            "carrier_form_code": _clean_opt_str(entry.get("carrier_form_code"), max_length=64),
            "carrier_label": _clean_opt_str(entry.get("carrier_label"), max_length=160),
            "limit_unit": limit_unit,
            "allowed_limits": _normalize_int_list(entry.get("allowed_limits"), field_name=f"{code}.allowed_limits"),
            "limit_range": _normalize_range(entry.get("limit_range"), field_name=f"{code}.limit_range"),
            "allowed_deductibles": _normalize_int_list(
                entry.get("allowed_deductibles"),
                field_name=f"{code}.allowed_deductibles",
                allow_zero=allow_zero_deductible,
            ),
            "deductible_range": _normalize_range(
                entry.get("deductible_range"),
                field_name=f"{code}.deductible_range",
                allow_zero=allow_zero_deductible,
            ),
            "allowed_durations_months": _normalize_int_list(
                entry.get("allowed_durations_months"),
                field_name=f"{code}.allowed_durations_months",
            ),
            "notes": _clean_opt_str(entry.get("notes"), max_length=500),
        }

    return [by_code.get(code, _default_offering_entry(code)) for code in CANONICAL_OFFERING_ORDER]


def _validate_and_normalize_bundles(raw_bundles: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not isinstance(raw_bundles, list):
        raise CatalogError("bundles must be a list.", 422)
    seen_codes: set[str] = set()
    normalized: list[dict[str, Any]] = []

    for idx, bundle in enumerate(raw_bundles):
        if not isinstance(bundle, dict):
            raise CatalogError(f"bundles[{idx}] must be an object.", 422)
        raw_code = str(bundle.get("code") or "").strip().upper()
        if not raw_code:
            raise CatalogError(f"bundles[{idx}].code is required.", 422)
        if len(raw_code) > 64:
            raise CatalogError(f"bundles[{idx}].code must be <= 64 characters.", 422)
        if raw_code in seen_codes:
            raise CatalogError(f"Duplicate bundle code '{raw_code}'.", 422)
        seen_codes.add(raw_code)

        label = _clean_opt_str(bundle.get("label"), max_length=160)
        if not label:
            raise CatalogError(f"bundles[{idx}].label is required.", 422)

        bundle_kind = bundle.get("bundle_kind", "fixed_package")
        if bundle_kind not in BUNDLE_KINDS:
            raise CatalogError(f"Invalid bundle_kind '{bundle_kind}' on bundle '{raw_code}'.", 422)

        raw_paks = bundle.get("applied_pak_codes") or []
        if not isinstance(raw_paks, list):
            raise CatalogError(f"bundles[{idx}].applied_pak_codes must be a list.", 422)
        paks: list[str] = []
        for pak in raw_paks:
            token = str(pak).strip().upper()
            if token not in _PAK_CODE_SET:
                raise CatalogError(f"Unknown Applied PAK code '{token}' on bundle '{raw_code}'.", 422)
            if token not in paks:
                paks.append(token)

        raw_items = bundle.get("included_items")
        if not isinstance(raw_items, list) or len(raw_items) == 0:
            raise CatalogError(f"Bundle '{raw_code}' must include at least one coverage item.", 422)
        if len(raw_items) > 50:
            raise CatalogError(f"Bundle '{raw_code}' cannot include more than 50 coverage items.", 422)

        items: list[dict[str, Any]] = []
        seen_item_codes: set[str] = set()
        for j, item in enumerate(raw_items):
            if not isinstance(item, dict):
                raise CatalogError(f"bundles[{idx}].included_items[{j}] must be an object.", 422)
            cov_code = item.get("coverage_code")
            if cov_code not in CANONICAL_OFFERING_BY_CODE:
                raise CatalogError(
                    f"Unknown coverage_code '{cov_code}' in bundle '{raw_code}'.", 422
                )
            if cov_code in seen_item_codes:
                raise CatalogError(
                    f"Duplicate coverage_code '{cov_code}' in bundle '{raw_code}'.", 422
                )
            seen_item_codes.add(cov_code)
            item_defn = CANONICAL_OFFERING_BY_CODE[cov_code]
            fixed_limit = item.get("fixed_limit")
            if fixed_limit is not None and (isinstance(fixed_limit, bool) or not isinstance(fixed_limit, int) or fixed_limit <= 0):
                raise CatalogError(f"Invalid fixed_limit in bundle '{raw_code}' item '{cov_code}'.", 422)
            fixed_duration = item.get("fixed_duration_months")
            if fixed_duration is not None and (isinstance(fixed_duration, bool) or not isinstance(fixed_duration, int) or fixed_duration <= 0):
                raise CatalogError(f"Invalid fixed_duration_months in bundle '{raw_code}' item '{cov_code}'.", 422)

            limit_unit = item.get("limit_unit")
            if limit_unit is not None and limit_unit not in LIMIT_UNITS:
                raise CatalogError(f"Invalid limit_unit '{limit_unit}' in bundle '{raw_code}'.", 422)
            if limit_unit == "days" and not item_defn["supports_day_limits"]:
                raise CatalogError(
                    f"Day-based limits are not supported for '{cov_code}' in bundle '{raw_code}'.",
                    422,
                )

            norm_item: dict[str, Any] = {
                "coverage_code": cov_code,
                "fixed_limit": fixed_limit,
                "allowed_limits": _normalize_int_list(
                    item.get("allowed_limits"),
                    field_name=f"{raw_code}.{cov_code}.allowed_limits",
                ),
                "limit_unit": limit_unit,
                "fixed_duration_months": fixed_duration,
                "allowed_durations_months": _normalize_int_list(
                    item.get("allowed_durations_months"),
                    field_name=f"{raw_code}.{cov_code}.allowed_durations_months",
                ),
                "notes": _clean_opt_str(item.get("notes"), max_length=300),
            }
            items.append(norm_item)

        normalized.append({
            "code": raw_code,
            "carrier_form_code": _clean_opt_str(bundle.get("carrier_form_code"), max_length=64),
            "label": label,
            "bundle_kind": bundle_kind,
            "applied_pak_codes": paks,
            "included_items": items,
            "notes": _clean_opt_str(bundle.get("notes"), max_length=500),
        })

    return normalized


def serialize_carrier_auto_offering(
    company: models.InsuranceCompany,
    record: models.AutoCarrierOffering | None,
) -> dict[str, Any]:
    preset_key = resolve_preset_key(company.name)
    if record is None:
        return {
            "insurance_company_id": company.id,
            "insurance_company_name": company.name,
            "is_configured": False,
            "has_preset": preset_key is not None,
            "preset_key": preset_key,
            "schema_version": SCHEMA_VERSION,
            "jurisdiction": JURISDICTION,
            "product": PRODUCT,
            "market_segment": "standard",
            "policy_terms_months": [12],
            "ab_scope": "unverified",
            "ab_death_funeral_coupled": False,
            "offerings": [_default_offering_entry(code) for code in CANONICAL_OFFERING_ORDER],
            "bundles": [],
            "notes": None,
            "updated_by": None,
            "created_at": None,
            "updated_at": None,
        }

    return {
        "insurance_company_id": company.id,
        "insurance_company_name": company.name,
        "is_configured": True,
        "has_preset": preset_key is not None,
        "preset_key": preset_key,
        "schema_version": record.schema_version,
        "jurisdiction": record.jurisdiction,
        "product": record.product,
        "market_segment": record.market_segment,
        "policy_terms_months": list(record.policy_terms_months or [12]),
        "ab_scope": record.ab_scope,
        "ab_death_funeral_coupled": bool(record.ab_death_funeral_coupled),
        "offerings": _merge_saved_offerings(record.offerings),
        "bundles": list(record.bundles or []),
        "notes": record.notes,
        "updated_by": record.updated_by,
        "created_at": _iso_dt(record.created_at),
        "updated_at": _iso_dt(record.updated_at),
    }


def get_carrier_auto_offerings(session: Session, company_id: int) -> dict[str, Any]:
    company = session.get(models.InsuranceCompany, company_id)
    if company is None:
        raise CatalogError("Insurance company not found", 404)
    record = session.execute(
        sa.select(models.AutoCarrierOffering).where(
            models.AutoCarrierOffering.insurance_company_id == company_id
        )
    ).scalar_one_or_none()
    return serialize_carrier_auto_offering(company, record)


def upsert_carrier_auto_offerings(
    session: Session,
    company_id: int,
    data: dict[str, Any],
    *,
    actor: models.User,
    audit_note: str | None = None,
) -> dict[str, Any]:
    company = session.execute(
        sa.select(models.InsuranceCompany)
        .where(models.InsuranceCompany.id == company_id)
        .with_for_update()
    ).scalar_one_or_none()
    if company is None:
        raise CatalogError("Insurance company not found", 404)

    market_segment = data.get("market_segment", "standard")
    if market_segment not in MARKET_SEGMENTS:
        raise CatalogError(f"Invalid market_segment '{market_segment}'.", 422)

    raw_terms = data.get("policy_terms_months")
    if not isinstance(raw_terms, list) or not raw_terms:
        raise CatalogError("policy_terms_months must select at least one policy term (6 or 12).", 422)
    policy_terms = sorted({int(t) for t in raw_terms if not isinstance(t, bool) and isinstance(t, int)})
    if not policy_terms or any(t not in POLICY_TERM_OPTIONS for t in policy_terms):
        raise CatalogError("policy_terms_months may only include 6 and/or 12.", 422)

    ab_scope = data.get("ab_scope", "unverified")
    if ab_scope not in AB_SCOPES:
        raise CatalogError(f"Invalid ab_scope '{ab_scope}'.", 422)

    ab_death_funeral_coupled = bool(data.get("ab_death_funeral_coupled", False))
    offerings = _validate_and_normalize_offerings(data.get("offerings", []))
    bundles = _validate_and_normalize_bundles(data.get("bundles", []))
    notes = _clean_opt_str(data.get("notes"), max_length=2000)

    record = session.execute(
        sa.select(models.AutoCarrierOffering).where(
            models.AutoCarrierOffering.insurance_company_id == company_id
        )
    ).scalar_one_or_none()

    created = record is None
    if record is None:
        record = models.AutoCarrierOffering(
            insurance_company_id=company_id,
            schema_version=SCHEMA_VERSION,
            jurisdiction=JURISDICTION,
            product=PRODUCT,
        )
        session.add(record)

    record.market_segment = market_segment
    record.policy_terms_months = policy_terms
    record.ab_scope = ab_scope
    record.ab_death_funeral_coupled = ab_death_funeral_coupled
    record.offerings = offerings
    record.bundles = bundles
    record.notes = notes
    record.updated_by = actor.email

    session.flush()

    available_count = sum(1 for item in offerings if item["availability"] == "available")
    create_audit_log(
        db,
        "auto_carrier_offering_update",
        "AutoCarrierOffering",
        company_id,
        changes={
            "company_name": company.name,
            "market_segment": market_segment,
            "policy_terms_months": policy_terms,
            "available_count": available_count,
            "bundle_count": len(bundles),
            "created": created,
        },
        note=audit_note or f"Updated by {actor.email}",
    )
    session.commit()
    session.refresh(record)
    logger.info(
        "catalog.auto_carrier_offering.saved",
        company_id=company_id,
        company_name=company.name,
        available_count=available_count,
        bundle_count=len(bundles),
        actor_user_id=actor.id,
    )
    return serialize_carrier_auto_offering(company, record)


def apply_carrier_auto_offerings_preset(
    session: Session,
    company_id: int,
    *,
    actor: models.User,
) -> dict[str, Any]:
    company = session.get(models.InsuranceCompany, company_id)
    if company is None:
        raise CatalogError("Insurance company not found", 404)

    preset = get_carrier_preset(company.name)
    if preset is None:
        raise CatalogError(f"No manual preset is available for '{company.name}'.", 404)

    return upsert_carrier_auto_offerings(
        session,
        company_id,
        preset,
        actor=actor,
        audit_note=f"Applied manual preset for {company.name} by {actor.email}",
    )


__all__ = [
    "apply_carrier_auto_offerings_preset",
    "get_auto_offerings_catalogue",
    "get_carrier_auto_offerings",
    "serialize_carrier_auto_offering",
    "upsert_carrier_auto_offerings",
]
