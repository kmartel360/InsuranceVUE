"""Unit tests for Executive Certificate Home Binder PDF generation and request schema."""

from __future__ import annotations

import pytest
from pydantic import ValidationError
from pypdf import PdfReader

from app.schemas.policy_rewrite_documents import RewriteHomeBinderGenerateRequest
from app.services.policy.rewrite_documents.home_binder import (
    build_home_binder_payload,
    render_home_binder,
)


def _sample_context() -> dict:
    return {
        "contract_type": "home",
        "data": {
            "policy": {
                "policy_number": "ARIB014247HO",
                "effective_date": "2026-11-15",
                "expiry_date": "2027-11-15",
                "generation_date": "2026-11-14",
                "named_insureds_display": "Sarah Michelle Thompson & David Thompson",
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


def _homeowner_location() -> dict:
    return {
        "location_id": "loc-1",
        "policy_type": "homeowner",
        "property": {
            "risk_address": "418 Maplewood Crescent",
            "risk_city": "Milton",
            "risk_province": "ON",
            "risk_postal_code": "L9T 4P2",
            "coverage_type": "Comprehensive",
            "occupancy_type": "owner_occupied",
            "replacement_cost_guaranteed": True,
            "base_deductible": "1000.00",
            "water_damage_deductible": "2500.00",
        },
        "coverages": [
            {"code": "dwelling", "status": "included", "limit_amount": "850000.00"},
            {"code": "detached_structures", "status": "included", "limit_amount": "85000.00"},
            {"code": "contents", "status": "included", "limit_amount": "680000.00"},
            {"code": "additional_living", "status": "included", "limit_amount": "170000.00"},
            {"code": "liability", "status": "included", "limit_amount": "2000000.00"},
            {"code": "sewer_backup", "status": "included", "limit_amount": "50000.00", "deductible": "2500.00"},
            {"code": "overland_water", "status": "included", "limit_amount": "50000.00"},
            {"code": "service_line", "status": "included", "limit_amount": "20000.00"},
            {"code": "bylaws", "status": "included"},
            {"code": "claim_free_protection", "status": "included"},
        ],
        "mortgages": [
            {
                "name": "Royal Bank of Canada (RBC)",
                "address": "P.O. Box 4047, Station A",
                "city": "Toronto",
                "province": "ON",
                "postal_code": "M5W 1L5",
            }
        ],
    }


def _condo_location_two_mortgages() -> dict:
    return {
        "location_id": "loc-2",
        "policy_type": "condo",
        "property": {
            "risk_address": "250 Webb Drive, Unit 1408",
            "risk_city": "Mississauga",
            "risk_province": "ON",
            "risk_postal_code": "L5B 3Z4",
            "occupancy_type": "owner_occupied",
            "base_deductible": "1000.00",
        },
        "coverages": [
            {"code": "contents", "status": "included", "limit_amount": "75000.00"},
            {"code": "improvements", "status": "included", "limit_amount": "50000.00"},
            {"code": "loss_assessment", "status": "included", "limit_amount": "50000.00"},
            {"code": "additional_living", "status": "included", "limit_amount": "30000.00"},
            {"code": "liability", "status": "included", "limit_amount": "2000000.00"},
            {"code": "unit_owners_protection", "status": "included"},
            {"code": "sewer_backup", "status": "included", "limit_amount": "50000.00"},
        ],
        "mortgages": [
            {
                "name": "TD Canada Trust",
                "address": "P.O. Box 1, TD Centre",
                "city": "Toronto",
                "province": "ON",
                "postal_code": "M5K 1A2",
            },
            {
                "name": "First National Financial LP",
                "address": "16 York Street, Suite 1900",
                "city": "Toronto",
                "province": "ON",
                "postal_code": "M5J 0E6",
            },
        ],
    }


def _tenant_location() -> dict:
    return {
        "location_id": "loc-3",
        "policy_type": "tenant",
        "property": {
            "risk_address": "120 King Street West, Apt 604",
            "risk_city": "Hamilton",
            "risk_province": "ON",
            "risk_postal_code": "L8P 4V2",
            "occupancy_type": "tenant_occupied",
            "base_deductible": "500.00",
        },
        "coverages": [
            {"code": "contents", "status": "included", "limit_amount": "40000.00"},
            {"code": "additional_living", "status": "included", "limit_amount": "15000.00"},
            {"code": "liability", "status": "included", "limit_amount": "2000000.00"},
        ],
        "mortgages": [],
    }


def test_homeowner_binder_renders_single_page_with_expected_content_and_fonts():
    payload = build_home_binder_payload(_sample_context(), [_homeowner_location()])
    stream = render_home_binder(payload)
    pdf_bytes = stream.getvalue()

    reader = PdfReader(stream)
    assert len(reader.pages) == 1
    text = " ".join((reader.pages[0].extract_text() or "").split())

    assert "CONFIRMATION OF INSURANCE" in text
    assert "TEMPORARY HOMEOWNERS INSURANCE BINDER" in text
    assert "ARIB014247HO" in text
    assert "Aviva Insurance Company of Canada" in text
    assert "Nov 15, 2026" in text
    assert "Nov 15, 2027" in text
    assert "418 Maplewood Crescent, Milton, ON L9T 4P2" in text
    assert "Homeowner (Comprehensive)" in text
    assert "Dwelling (Building)" in text
    assert "$850,000" in text
    assert "Guaranteed Building Replacement Cost" in text
    assert "Sewer Backup" in text
    assert "$2,500" in text
    assert "Overland Water" in text
    assert "Service Line Coverage" in text
    assert "By-Laws Coverage" in text
    assert "Royal Bank of Canada (RBC)" in text
    assert "DATE OF ISSUE:" in text
    assert "YOUR INSURANCE BROKER" in text
    assert "Kevin Martel" in text
    assert "905-699-1318" in text
    assert "kmartel@all-risks.com" in text

    # Claims Forgiveness excluded from lender-facing property binder
    assert "Claims Forgiveness" not in text
    # Font consistency: no Courier
    assert b"/Courier" not in pdf_bytes


def test_condo_binder_with_two_mortgages_and_tenant_without_mortgage():
    condo_stream = render_home_binder(
        build_home_binder_payload(_sample_context(), [_condo_location_two_mortgages()])
    )
    condo_reader = PdfReader(condo_stream)
    assert len(condo_reader.pages) == 1
    condo_text = " ".join((condo_reader.pages[0].extract_text() or "").split())
    assert "TEMPORARY CONDOMINIUM UNIT OWNER INSURANCE BINDER" in condo_text
    assert "Improvements & Betterments" in condo_text
    assert "Loss Assessment (Condo Corp. Deductible)" in condo_text
    assert "Unit Owner's Protection" in condo_text
    assert "1ST MORTGAGEE" in condo_text
    assert "TD Canada Trust" in condo_text
    assert "2ND MORTGAGEE" in condo_text
    assert "First National Financial LP" in condo_text

    tenant_stream = render_home_binder(
        build_home_binder_payload(_sample_context(), [_tenant_location()])
    )
    tenant_reader = PdfReader(tenant_stream)
    assert len(tenant_reader.pages) == 1
    tenant_text = " ".join((tenant_reader.pages[0].extract_text() or "").split())
    assert "TEMPORARY TENANTS INSURANCE BINDER" in tenant_text
    assert "Personal Property (Contents)" in tenant_text
    assert "MORTGAGEE / LOSS PAYEE: None recorded" in tenant_text


def test_multi_location_home_binder_renders_one_page_per_location():
    payload = build_home_binder_payload(
        _sample_context(), [_homeowner_location(), _condo_location_two_mortgages()]
    )
    stream = render_home_binder(payload)
    reader = PdfReader(stream)
    assert len(reader.pages) == 2

    p1 = " ".join((reader.pages[0].extract_text() or "").split())
    p2 = " ".join((reader.pages[1].extract_text() or "").split())
    assert "TEMPORARY HOMEOWNERS INSURANCE BINDER" in p1
    assert "418 Maplewood Crescent" in p1
    assert "Page 1 of 2" in p1
    assert "TEMPORARY CONDOMINIUM UNIT OWNER INSURANCE BINDER" in p2
    assert "250 Webb Drive, Unit 1408" in p2
    assert "Page 2 of 2" in p2


def test_home_binder_request_schema_validation():
    req = RewriteHomeBinderGenerateRequest(
        location_keys=["loc-1"], saved_quote=True, version=2
    )
    assert req.location_keys == ["loc-1"]
    assert req.saved_quote is True
    assert req.version == 2

    req_rev = RewriteHomeBinderGenerateRequest(
        location_keys=["loc-1", "loc-2"], revision_id=9
    )
    assert req_rev.revision_id == 9

    with pytest.raises(ValidationError):
        RewriteHomeBinderGenerateRequest(location_keys=["loc-1"], saved_quote=True)

    with pytest.raises(ValidationError):
        RewriteHomeBinderGenerateRequest(
            location_keys=["loc-1"], saved_quote=True, version=1, revision_id=9
        )

    with pytest.raises(ValidationError):
        RewriteHomeBinderGenerateRequest(
            location_keys=["loc-1", "loc-1"], saved_quote=True, version=1
        )


def test_rental_property_binder_shows_rental_occupancy_and_rental_income():
    loc = _homeowner_location()
    loc["property"]["occupancy_type"] = "rental_property"
    payload = build_home_binder_payload(_sample_context(), [loc])

    assert payload["locations"][0]["occupancy"] == "Rental Property"
    cov_names = [c["name"] for c in payload["locations"][0]["coverages"]]
    assert "Rental Income" in cov_names
    assert "Additional Living Expenses" not in cov_names

    stream = render_home_binder(payload)
    reader = PdfReader(stream)
    text = " ".join((reader.pages[0].extract_text() or "").split())
    assert "Rental Property" in text
    assert "Rental Income" in text
    assert "Additional Living Expenses" not in text
