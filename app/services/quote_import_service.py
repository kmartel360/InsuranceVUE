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
