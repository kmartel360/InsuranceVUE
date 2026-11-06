from __future__ import annotations

import json
import re
from copy import deepcopy
from typing import Any, Dict, List, Optional


def append_imported_member_contacts(member, additions):
    """Keep existing contacts/primaries and append only distinct reviewed values."""
    def key(field, entry):
        if field == "phones":
            digits = re.sub(r"\D", "", entry["number"])
            return digits[1:] if len(digits) == 11 and digits.startswith("1") else digits
        if field == "emails":
            return entry["email"].strip().casefold()
        return tuple(
            re.sub(r"\s+", "", entry.get(name) or "").casefold()
            if name == "postal_code"
            else " ".join((entry.get(name) or "").split()).casefold()
            for name in ("address1", "address2", "city", "province", "postal_code")
        )

    merged = {}
    for field in ("phones", "emails", "addresses"):
        if field not in additions:
            continue
        entries = deepcopy(getattr(member, field) or [])
        seen = {key(field, entry) for entry in entries}
        for value in additions[field]:
            identity = key(field, value)
            if identity in seen:
                continue
            entry = deepcopy(value)
            if entries:
                entry["is_primary"] = False
                if field != "addresses" and entry.get("type") == "primary":
                    entry["type"] = "other"
            entries.append(entry)
            seen.add(identity)
        if entries != (getattr(member, field) or []):
            merged[field] = entries
    return merged


def build_quote_policy_payload(
    *,
    extracted: Dict[str, Any],
    quote_type: str,
    customer_code: str,
    policy_number: str,
    start_date: Optional[str] = None,
    expiry_date: Optional[str] = None,
) -> Dict[str, Any]:
    """Build a policy payload for an imported quote from extracted PDF data."""
    quoted_total_premium = None
    quoted_annual_premium = None

    if isinstance(extracted.get("quoted_premiums"), list) and extracted["quoted_premiums"]:
        first_quote = extracted["quoted_premiums"][0] or {}
        if isinstance(first_quote, dict):
            quoted_total_premium = first_quote.get("total_premium")
            quoted_annual_premium = first_quote.get("annual_premium")

    if quoted_total_premium is None:
        quoted_total_premium = extracted.get("quoted_total_premium")
    if quoted_annual_premium is None:
        quoted_annual_premium = extracted.get("quoted_annual_premium")

    premium = quoted_total_premium if quoted_total_premium is not None else quoted_annual_premium
    if quote_type == "auto" and "auto_quote_preview" in extracted:
        premium = extracted["auto_quote_preview"]["premium"]

    payload: Dict[str, Any] = {
        "client_customer_code": customer_code,
        "policy_number": policy_number,
        "premium": premium,
        "latest_premium": premium,
        "policy_status": "pending",
        "issued_at": None,
        "quote_type": quote_type,
        "extracted_payload": {
            "quote_type": quote_type,
            "quoted_total_premium": quoted_total_premium,
            "quoted_annual_premium": quoted_annual_premium,
            "raw": extracted,
            "vehicles": extracted.get("vehicles") or [],
            "drivers": extracted.get("drivers") or [],
            "coverage_data": extracted.get("coverage_data"),
        },
    }

    if start_date:
        payload["start_date"] = start_date
    if expiry_date:
        payload["expiry_date"] = expiry_date

    return payload


_POLICY_TYPE_MAP = {
    "homeowners": "homeowner",
    "homeowner": "homeowner",
    "tenants": "tenant",
    "tenant": "tenant",
    "condo": "condo",
    "condominium": "condo",
}

# (extracted amount key, extracted deductible key) -> HomePolicyDetail endorsement code/label
_WATER_ENDORSEMENTS = [
    ("sewer_backup_amount", "sewer_backup_deductible", "SEWER_BU", "Sewer Backup"),
    ("overland_water_amount", "overland_water_deductible", "OVERLAND", "Overland Water"),
    ("ground_water_amount", "ground_water_deductible", "GROUND_WATER", "Ground Water"),
    ("above_ground_water_amount", "above_ground_water_deductible", "ABOVE_GROUND", "Above Ground Water Damage"),
]


def map_home_extracted_to_detail(extracted: Dict[str, Any]) -> Dict[str, Any]:
    """Map AppliedSystemsHomeExtractor output onto HomePolicyDetail fields.

    Only fields with a direct structured-model equivalent are carried over;
    fields with no HomePolicyDetail column (security details, bath counts,
    single-limit flag, etc.) are intentionally dropped.
    """
    raw_policy_type = (extracted.get("policy_type") or "").strip().lower()
    policy_type = _POLICY_TYPE_MAP.get(raw_policy_type, "homeowner")

    endorsements = []
    for amt_key, ded_key, code, label in _WATER_ENDORSEMENTS:
        amount = extracted.get(amt_key)
        deductible = extracted.get(ded_key)
        if amount is not None or deductible is not None:
            endorsements.append({"code": code, "label": label, "limit": amount, "deductible": deductible})

    return {
        "policy_type": policy_type,
        "risk_address": extracted.get("location"),
        "year_built": extracted.get("year_built"),
        "construction_type": extracted.get("construction"),
        "square_footage": extracted.get("total_living_area_sqft"),
        "num_stories": extracted.get("num_storeys"),
        "dwelling_limit": extracted.get("dwelling_amount"),
        "contents_limit": extracted.get("contents_amount"),
        "all_peril_deductible": extracted.get("deductible"),
        "liability_limit": extracted.get("liability_amount"),
        "all_risk_contents": (extracted.get("coverage_type") or "").strip().lower().startswith("all risk"),
        "endorsements": endorsements,
    }


def _map_accident_benefits(ab: Dict[str, Any]) -> Dict[str, Any]:
    """Map AppliedSystemsExtractor's per-benefit accident_benefits dict onto the
    simplified AccidentBenefitsOptions vocabulary used by the frontend's
    coverage row `notes` field (see autoApi.ts `AccidentBenefitsOptions`)."""
    tier = ab.get("medical_rehab_optional_tier")
    income_amt = ab.get("income_replacement_weekly_amount")
    income_map = {400: "400", 600: "600", 800: "800", 1000: "1000"}
    death_amt = ab.get("death_benefit_amount") or 0
    funeral_amt = ab.get("funeral_benefit_amount") or 0
    return {
        "med_rehab_upgrade": "1m" if tier == "1m_2m" else ("130k" if tier else "none"),
        "med_rehab_catastrophic": bool(ab.get("catastrophic_impairment_benefit")),
        "income_replacement": (income_map.get(income_amt, "400") if ab.get("income_replacement_benefit") else "none"),
        "non_earner": "185" if ab.get("non_earner_benefit") else "none",
        "caregiver": "250_50" if ab.get("caregiver_benefit") else "none",
        "caregiver_condition": None,
        "lost_education": "15k" if ab.get("lost_educational_expenses_benefit") else "none",
        "visitors_expenses": bool(ab.get("visitor_expenses_benefit")),
        "housekeeping": "100" if ab.get("housekeeping_home_maintenance_benefit") else "none",
        "housekeeping_condition": None,
        "personal_items": bool(ab.get("damage_to_clothing_benefit")),
        "death_benefit": "50k_10k" if death_amt >= 50_000 else ("20k_10k" if ab.get("death_benefit") else "none"),
        "funeral": "8000" if funeral_amt >= 8000 else ("6000" if ab.get("funeral_benefit") else "none"),
        "dependant_care": "150" if ab.get("dependant_care_benefit") else "none",
        "indexation": bool(ab.get("indexation_benefit")),
        "opcf48": False,
    }


def map_auto_extracted_to_assets(extracted: Dict[str, Any]) -> Dict[str, List[Dict[str, Any]]]:
    """Map AppliedSystemsExtractor (auto) output onto AutoVehicle/AutoDriver-shaped
    dicts ready to be merged into an AutoPolicy's vehicles/drivers lists.

    Canonical preview imports omit unrecorded rows without applying defaults.
    The legacy branch remains for previously extracted quote payloads.
    """
    if "auto_quote_preview" in extracted:
        preview = extracted["auto_quote_preview"]
        vehicles = []
        for source in preview["vehicles"]:
            vehicle = {
                key: source.get(key) for key in (
                    "year", "make", "model", "trim", "vin", "ownership", "purchase_date",
                    "purchase_condition", "km_at_purchase", "use_code", "annual_km",
                    "km_one_way", "business_km", "class_rating", "liability_star", "collision_star",
                )
            }
            if vehicle["business_km"] is None:
                vehicle["business_km"] = 0
            vehicle["quoted_premium"] = source.get("vehicle_premium")
            vehicle["coverages"] = [
                {key: value for key, value in row.items() if key != "is_unrecorded"}
                for row in source["coverages"] if not row.get("is_unrecorded")
            ]
            vehicles.append(vehicle)
        from app.services.auto_policy.driver_contract import validate_driver_assignments
        from uuid import uuid4

        for vehicle in vehicles:
            vehicle["vehicle_uuid"] = str(uuid4())
        drivers = []
        for source in preview["drivers"]:
            driver = {key: value for key, value in source.items() if key != "drivers_training_date"}
            name = " ".join(f'{source["first_name"]} {source["last_name"]}'.casefold().split())
            driver["vehicle_assignments"] = [
                {"vehicle_key": vehicles[index]["vehicle_uuid"], "role": entry["role"]}
                for index, vehicle in enumerate(preview["vehicles"])
                for entry in vehicle["driver_roles"] if " ".join(entry["name"].casefold().split()) == name
            ]
            drivers.append(driver)
        validate_driver_assignments(vehicles, drivers)
        return {"vehicles": vehicles, "drivers": drivers}
    vehicles: List[Dict[str, Any]] = []
    for v in extracted.get("vehicles") or []:
        address_parts = [p for p in (v.get("lienholder_address1"), v.get("lienholder_address2")) if p]
        coverages: List[Dict[str, Any]] = []

        if v.get("liability_limit") is not None:
            coverages.append({"coverage_code": "tpl", "limit_amount": v["liability_limit"], "deductible": None, "is_waived": False})
        if v.get("dcpd_deductible") is not None:
            coverages.append({"coverage_code": "dcpd", "limit_amount": None, "deductible": v["dcpd_deductible"], "is_waived": False})
        if v.get("collision_all_perils_type"):
            code = "all_perils" if v["collision_all_perils_type"] == "all_perils" else "collision"
            coverages.append({"coverage_code": code, "limit_amount": None, "deductible": v.get("collision_all_perils_deductible"), "is_waived": False})
        if v.get("comp_specified_type"):
            code = "specified_perils" if v["comp_specified_type"] == "specified_perils" else "comprehensive"
            coverages.append({"coverage_code": code, "limit_amount": None, "deductible": v.get("comp_specified_deductible"), "is_waived": False})
        if v.get("opcf_20"):
            coverages.append({"coverage_code": "loss_of_use", "limit_amount": v.get("opcf_20_limit"), "deductible": None, "is_waived": False})
        if v.get("opcf_5a"):
            coverages.append({"coverage_code": "opcf_5a", "limit_amount": None, "deductible": None, "is_waived": False})
        if v.get("opcf_23a"):
            coverages.append({"coverage_code": "opcf_23a", "limit_amount": None, "deductible": None, "is_waived": False})
        if v.get("opcf_43"):
            coverages.append({
                "coverage_code": "opcf_43", "limit_amount": None, "deductible": None, "is_waived": False,
                "notes": str(v["opcf_43_months"]) if v.get("opcf_43_months") else None,
            })
        if v.get("opcf_44"):
            coverages.append({"coverage_code": "opcf_44", "limit_amount": None, "deductible": None, "is_waived": False})
        if v.get("accident_waiver"):
            coverages.append({"coverage_code": "accident_forgiveness", "limit_amount": None, "deductible": None, "is_waived": False})
        if v.get("minor_conviction_protection"):
            coverages.append({"coverage_code": "conviction_protection", "limit_amount": None, "deductible": None, "is_waived": False})

        ab = v.get("accident_benefits") or {}
        if any(ab.values()):
            coverages.append({
                "coverage_code": "accident_benefits", "limit_amount": None, "deductible": None, "is_waived": False,
                "notes": json.dumps(_map_accident_benefits(ab)),
            })

        vehicles.append({
            "year": v.get("year"),
            "make": v.get("make"),
            "model": v.get("model"),
            "vin": v.get("vin") or None,
            "ownership": v.get("ownership"),
            "purchase_date": v.get("purchase_date"),
            "purchase_condition": v.get("purchase_condition"),
            "km_at_purchase": v.get("km_at_purchase"),
            "business_km": v.get("business_km"),
            "lienholder_name": v.get("lienholder_name"),
            "lienholder_address": ", ".join(address_parts) or None,
            "lienholder_city": v.get("lienholder_city"),
            "lienholder_province": v.get("lienholder_province"),
            "lienholder_postal": v.get("lienholder_postal_code"),
            "coverages": coverages,
        })

    drivers: List[Dict[str, Any]] = []
    for d in extracted.get("drivers") or []:
        drivers.append({
            "first_name": d.get("first_name") or "",
            "last_name": d.get("last_name") or "",
            "date_of_birth": d.get("date_of_birth"),
            "gender": d.get("gender"),
            "marital_status": d.get("marital_status"),
            "licence_number": d.get("license_number"),
            "licence_province": "ON",
            "g1_date": d.get("g1_date"),
            "g2_date": d.get("g2_date"),
            "g_date": d.get("g_date"),
            "drivers_training": bool(d.get("drivers_training")),
            "relationship": d.get("relationship"),
            "occupation": d.get("occupation"),
            "retired": bool(d.get("retired")),
            "current_carrier": d.get("current_carrier"),
            "continuously_insured_since": d.get("continuously_insured_since"),
            "current_company_since": d.get("current_company_since"),
            "claims": d.get("claims") or [],
            "convictions": d.get("convictions") or [],
            "lapses": d.get("lapses") or [],
        })

    return {"vehicles": vehicles, "drivers": drivers}
