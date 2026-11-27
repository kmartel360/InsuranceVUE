"""Unit tests for Executive Certificate Auto Binder PDF generation and request schema."""

from __future__ import annotations

import pytest
from pydantic import ValidationError
from pypdf import PdfReader

from app.schemas.policy_rewrite_documents import RewriteAutoBinderGenerateRequest
from app.services.policy.rewrite_documents.auto_binder import (
    build_auto_binder_payload,
    render_auto_binder,
)


def _sample_context() -> dict:
    return {
        "contract_type": "auto",
        "data": {
            "policy": {
                "policy_number": "ARIB014247PA",
                "effective_date": "2026-11-15",
                "expiry_date": "2027-11-15",
                "generation_date": "2026-11-14",
                "named_insureds_display": "Sarah Michelle Thompson",
                "brokerage_name": "All-Risks Insurance Brokers Limited",
                "broker_branch_name": "Milton",
                "broker_name": "Kevin Martel",
                "broker_phone": "905-699-1318",
                "broker_email": "kmartel@all-risks.com",
            },
            "company": {"name": "Aviva Insurance Company of Canada"},
            "addresses": {
                "mailing": {
                    "address1": "418 Maplewood Crescent",
                    "city": "Milton",
                    "province": "ON",
                    "postal_code": "L9T 4P2",
                },
                "branch": {
                    "address1": "420 Bronte St South, Suite 212",
                    "city": "Milton",
                    "province": "ON",
                    "postal_code": "L9T 0H9",
                },
            },
        },
    }


def _financed_vehicle() -> dict:
    return {
        "year": 2025,
        "make": "Toyota",
        "model": "RAV4 Hybrid XLE AWD",
        "vin": "2T3RWRFV5SW184920",
        "ownership": "financed",
        "lienholder_name": "Toyota Credit Canada Inc.",
        "lienholder_address1": "80 Micro Court, Suite 200",
        "lienholder_city": "Markham",
        "lienholder_province": "ON",
        "lienholder_postal_code": "L3R 9Z5",
        "coverages": [
            {"coverage_code": "tpl", "state": "included", "limit_amount": "2000000.00"},
            {"coverage_code": "accident_benefits", "state": "included"},
            {"coverage_code": "dcpd", "state": "included", "deductible": "0.00"},
            {"coverage_code": "uninsured", "state": "included"},
            {"coverage_code": "all_perils", "state": "included", "deductible": "1000.00"},
            {"coverage_code": "opcf_23a", "state": "included"},
            {"coverage_code": "opcf_43", "state": "included", "notes": "36"},
            {"coverage_code": "loss_of_use", "state": "included", "limit_amount": "5000.00"},
            {"coverage_code": "opcf27", "state": "included", "limit_amount": "75000.00"},
            {"coverage_code": "opcf_44", "state": "included", "limit_amount": "2000000.00"},
            {"coverage_code": "accident_forgiveness", "state": "included"},
            {"coverage_code": "minor_conviction_protection", "state": "included"},
        ],
    }


def _owned_vehicle() -> dict:
    return {
        "year": 2021,
        "make": "Honda",
        "model": "CR-V Touring AWD",
        "vin": "2HKRW2H9XMH210485",
        "ownership": "owned",
        "coverages": [
            {"coverage_code": "tpl", "state": "included", "limit_amount": "2000000.00"},
            {"coverage_code": "accident_benefits", "state": "included"},
            {"coverage_code": "dcpd", "state": "included", "deductible": "0.00"},
            {"coverage_code": "uninsured", "state": "included"},
            {"coverage_code": "collision", "state": "included", "deductible": "1000.00"},
            {"coverage_code": "comprehensive", "state": "included", "deductible": "500.00"},
            {"coverage_code": "loss_of_use", "state": "included", "limit_amount": "5000.00"},
            {"coverage_code": "opcf27", "state": "included", "limit_amount": "50000.00"},
            {"coverage_code": "opcf_44", "state": "included", "limit_amount": "2000000.00"},
        ],
    }


def test_financed_auto_binder_renders_single_page_with_expected_content_and_fonts():
    payload = build_auto_binder_payload(_sample_context(), [_financed_vehicle()])
    stream = render_auto_binder(payload)
    pdf_bytes = stream.getvalue()

    reader = PdfReader(stream)
    assert len(reader.pages) == 1
    raw_text = reader.pages[0].extract_text() or ""
    text = " ".join(raw_text.split())

    # Policy identity & vehicle
    assert "CONFIRMATION OF INSURANCE" in text
    assert "ARIB014247PA" in text
    assert "Aviva Insurance Company of Canada" in text
    assert "Nov 15, 2026" in text
    assert "Nov 15, 2027" in text
    assert "2025 Toyota RAV4 Hybrid XLE AWD" in text
    assert "2T3RWRFV5SW184920" in text

    # Coverages & lender endorsements included
    assert "Third-Party Liability (BI & PD)" in text
    assert "$2,000,000 Limit" in text
    assert "All Perils" in text
    assert "$1,000 Deductible" in text
    assert "OPCF 23A" in text
    assert "OPCF 43" in text
    assert "36 Months" in text
    assert "Toyota Credit Canada Inc." in text

    # Broker card & Date of Issue
    assert "DATE OF ISSUE:" in text
    assert "YOUR INSURANCE BROKER" in text
    assert "Kevin Martel" in text
    assert "905-699-1318" in text
    assert "kmartel@all-risks.com" in text

    # Explicitly excluded items per user requirements
    assert "Ontario OAP 1 Policy" not in text
    assert "Accident Benefits" not in text
    assert "Accident Forgiveness" not in text
    assert "Minor Conviction Protection" not in text
    assert "Loss, if any, under Section 7" not in text
    assert "Standard Time" not in text

    # Font consistency: no Courier font used anywhere (VIN must be Helvetica)
    assert b"/Courier" not in pdf_bytes


def test_owned_auto_binder_collapses_lienholder_and_shows_collision_and_comprehensive():
    payload = build_auto_binder_payload(_sample_context(), [_owned_vehicle()])
    stream = render_auto_binder(payload)

    reader = PdfReader(stream)
    assert len(reader.pages) == 1
    raw_text = reader.pages[0].extract_text() or ""
    text = " ".join(raw_text.split())

    assert "2021 Honda CR-V Touring AWD" in text
    assert "Collision or Upset" in text
    assert "$1,000 Deductible" in text
    assert "Comprehensive" in text
    assert "$500 Deductible" in text
    assert "None recorded (Vehicle Owned Outright)" in text
    assert "OPCF 23A" not in text


def test_multi_vehicle_auto_binder_renders_one_page_per_vehicle():
    payload = build_auto_binder_payload(
        _sample_context(), [_financed_vehicle(), _owned_vehicle()]
    )
    stream = render_auto_binder(payload)

    reader = PdfReader(stream)
    assert len(reader.pages) == 2
    page1_text = reader.pages[0].extract_text() or ""
    page2_text = reader.pages[1].extract_text() or ""

    assert "2025 Toyota RAV4 Hybrid XLE AWD" in page1_text
    assert "Page 1 of 2" in page1_text
    assert "2021 Honda CR-V Touring AWD" in page2_text
    assert "Page 2 of 2" in page2_text


def test_auto_binder_request_schema_validation():
    # Valid saved_quote request
    req = RewriteAutoBinderGenerateRequest(
        vehicle_keys=["veh-1"], saved_quote=True, version=3
    )
    assert req.vehicle_keys == ["veh-1"]
    assert req.saved_quote is True
    assert req.version == 3

    # Valid revision_id request
    req_rev = RewriteAutoBinderGenerateRequest(
        vehicle_keys=["veh-1", "veh-2"], revision_id=14
    )
    assert req_rev.revision_id == 14

    # Missing version for saved_quote
    with pytest.raises(ValidationError):
        RewriteAutoBinderGenerateRequest(vehicle_keys=["veh-1"], saved_quote=True)

    # Both saved_quote and revision_id
    with pytest.raises(ValidationError):
        RewriteAutoBinderGenerateRequest(
            vehicle_keys=["veh-1"], saved_quote=True, version=1, revision_id=5
        )

    # Duplicate vehicle keys
    with pytest.raises(ValidationError):
        RewriteAutoBinderGenerateRequest(
            vehicle_keys=["veh-1", "veh-1"], saved_quote=True, version=1
        )
