from __future__ import annotations

from typing import Any, Dict, Optional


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

    premium = quoted_total_premium or quoted_annual_premium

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
