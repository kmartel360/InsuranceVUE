"""Tests for Style 1 Personal Property (Homeowner / Condo / Tenant) Quote Proposal PDFs & email drafts."""

from __future__ import annotations

import pdfplumber

from app.services.policy.rewrite_documents.home_quote_proposal import (
    HOME_PAYMENT_PLAN_FEE_RATE,
    ONTARIO_RST_RATE,
    build_home_quote_email_draft,
    build_home_review_items,
    compute_home_pricing,
    normalize_home_proposal_payload,
    render_home_quote_proposal,
)


def _sample_homeowner_snapshot() -> dict:
    return {
        "start_date": "2026-10-24",
        "expiry_date": "2027-10-24",
        "premium": 955.0,
        "named_insureds": [{"first_name": "Fernando", "last_name": "Cipriano"}],
        "resolved_addresses": {
            "mailing": {
                "address1": "258 Grey St",
                "city": "Brantford",
                "province": "ON",
                "postal_code": "N3S4W8",
            }
        },
        "commission_basis": {"company": {"name": "Aviva"}},
        "document_details": {
            "assigned_office": {
                "brokerage_name": "All-Risks Insurance Brokers",
                "branch_address": {
                    "address1": "123 Main St W",
                    "city": "Hamilton",
                    "province": "ON",
                    "postal_code": "L8P1H9",
                },
            },
            "broker_information": {
                "broker_name": "Kevin Pereira",
                "broker_phone": "(905) 555-0194",
                "broker_email": "kpereira@all-risks.com",
            },
        },
        "contract_data": {
            "schema_version": 2,
            "locations": [
                {
                    "location_id": "loc-1",
                    "policy_type": "homeowner",
                    "property": {
                        "risk_address": "258 GREY ST",
                        "risk_city": "BRANTFORD",
                        "risk_province": "ON",
                        "risk_postal_code": "N3S 4W8",
                        "year_built": 1946,
                        "construction_type": "Frame (Wood)",
                        "roof_type": "Asphalt Shingles",
                        "roof_year": 2024,
                        "square_footage": 1109,
                        "num_stories": 1,
                        "num_full_baths": 1,
                        "num_half_baths": 1,
                        "occupancy_type": "owner_occupied",
                        "structure_type": "Detached",
                        "dwelling_occupied_since": "2024-08-08",
                        "mortgage_count": 0,
                        "family_count": 1,
                        "number_of_units": 1,
                        "in_law_suite": False,
                        "basement_present": True,
                        "basement_area_sqft": 700,
                        "finished_basement_percent": 90,
                        "garage_type": "Built-in",
                        "garage_spaces": 1,
                        "metres_to_hydrant": 150,
                        "kilometres_to_firehall": 5,
                        "coverage_type": "All Risk / All Risk",
                        "single_limit": True,
                        "replacement_cost_guaranteed": True,
                        "dwelling_limit": 477750.0,
                        "detached_structures": 71663.0,
                        "contents_limit": 382200.0,
                        "additional_living": 119438.0,
                        "liability_limit": 1000000.0,
                        "base_deductible": 1000.0,
                        "water_damage_deductible": None,
                    },
                    "coverages": [
                        {"code": "dwelling", "label": "Residence", "status": "included", "limit_amount": 477750.0, "deductible": None, "premium": 700.0},
                        {"code": "detached_structures", "label": "Outbuildings", "status": "included", "limit_amount": 71663.0, "deductible": None, "premium": None},
                        {"code": "contents", "label": "Contents", "status": "included", "limit_amount": 382200.0, "deductible": None, "premium": None},
                        {"code": "additional_living", "label": "Additional Living Expenses", "status": "included", "limit_amount": 119438.0, "deductible": None, "premium": None},
                        {"code": "liability", "label": "Personal Insurance", "status": "included", "limit_amount": 1000000.0, "deductible": None, "premium": None},
                        {"code": "sewer_backup", "label": "Sewer Backup", "status": "included", "limit_amount": None, "deductible": 2500.0, "premium": 59.0},
                        {"code": "overland_water", "label": "Overland Water", "status": "included", "limit_amount": None, "deductible": 2500.0, "premium": 69.0},
                        {"code": "ground_water", "label": "Ground Water", "status": "unavailable", "limit_amount": None, "deductible": None, "premium": None},
                        {"code": "above_ground_water", "label": "Above Ground Water Damage", "status": "unavailable", "limit_amount": None, "deductible": None, "premium": None},
                        {"code": "bylaws", "label": "By-Laws", "status": "included", "limit_amount": 30000.0, "deductible": None, "premium": None},
                        {"code": "service_line", "label": "Service Line Coverage", "status": "included", "limit_amount": 25000.0, "deductible": None, "premium": 60.0},
                        {"code": "claim_free_protection", "label": "Claim Free Protection", "status": "included", "limit_amount": None, "deductible": None, "premium": 67.0},
                        {"code": "other:voluntary_medical", "label": "Voluntary Medical", "status": "included", "limit_amount": 5000.0, "deductible": None, "premium": None},
                        {"code": "other:deductible", "label": "Deductible", "status": "included", "limit_amount": None, "deductible": 1000.0, "premium": None},
                    ],
                    "mortgages": [],
                }
            ],
        },
    }


def _sample_condo_snapshot() -> dict:
    snap = _sample_homeowner_snapshot()
    snap["premium"] = 254.0
    snap["named_insureds"] = [{"first_name": "Deborah", "last_name": "Parsons"}]
    snap["contract_data"]["locations"] = [
        {
            "location_id": "loc-condo",
            "policy_type": "condo",
            "property": {
                "risk_address": "1405-231 FORT YORK BLVD",
                "risk_city": "TORONTO",
                "risk_province": "ON",
                "risk_postal_code": "M5V 1B2",
                "year_built": 2007,
                "construction_type": "Fire Resistive",
                "square_footage": 600,
                "num_stories": 14,
                "occupancy_type": "owner_occupied",
                "structure_type": "High Rise Apartment",
                "coverage_type": "All Risks",
                "contents_limit": 30000.0,
                "improvements_limit": 60000.0,
                "loss_assessment": 75000.0,
                "additional_living": 6000.0,
                "liability_limit": 1000000.0,
                "base_deductible": 1000.0,
                "unit_owners_protection": True,
            },
            "coverages": [
                {"code": "contents", "label": "Contents", "status": "included", "limit_amount": 30000.0, "deductible": None, "premium": 254.0},
                {"code": "improvements", "label": "Betterments and Improvements", "status": "included", "limit_amount": 60000.0, "deductible": None, "premium": None},
                {"code": "loss_assessment", "label": "Loss Assessment Property", "status": "included", "limit_amount": 75000.0, "deductible": None, "premium": None},
                {"code": "additional_living", "label": "Additional Living Expenses", "status": "included", "limit_amount": 6000.0, "deductible": None, "premium": None},
                {"code": "liability", "label": "Personal Insurance", "status": "included", "limit_amount": 1000000.0, "deductible": None, "premium": None},
                {"code": "contingent_liability", "label": "Contingent Liability", "status": "included", "limit_amount": 60000.0, "deductible": None, "premium": None},
                {"code": "sewer_backup", "label": "Sewer Backup", "status": "included", "limit_amount": 30000.0, "deductible": 1000.0, "premium": None},
                {"code": "overland_water", "label": "Overland Water", "status": "included", "limit_amount": None, "deductible": None, "premium": None},
            ],
            "mortgages": [
                {
                    "name": "TD Canada Trust",
                    "address": "PO Box 1000",
                    "city": "Toronto",
                    "province": "ON",
                    "postal_code": "M5W 1G5",
                }
            ],
        }
    ]
    return snap


def test_home_pricing_uses_8_percent_ontario_rst_and_3_percent_monthly_fee():
    assert ONTARIO_RST_RATE == 0.08
    assert HOME_PAYMENT_PLAN_FEE_RATE == 0.03

    pricing = compute_home_pricing(955.0)
    assert pricing["base"] == 955.0
    assert pricing["tax"] == 76.4
    assert pricing["total"] == 1031.4
    assert pricing["monthly"] == round((1031.4 * 1.03) / 12, 2)  # $88.53


def test_homeowner_pdf_shows_only_optional_coverage_premiums_and_3_percent_fee():
    payload = normalize_home_proposal_payload(
        quote_id=2001,
        customer_code="014247",
        policy_number="ARIB014247HO",
        prepared_date="2026-11-25",
        snapshot=_sample_homeowner_snapshot(),
    )
    pdf_stream = render_home_quote_proposal(payload)

    with pdfplumber.open(pdf_stream) as pdf:
        assert len(pdf.pages) == 3
        p1 = pdf.pages[0].extract_text() or ""
        p2 = pdf.pages[1].extract_text() or ""
        p3 = pdf.pages[2].extract_text() or ""

    # Hero totals: $955 + 8% ON RST ($76.40) = $1,031.40; monthly with 3% fee = $88.53
    assert "$1,031.40" in p1
    assert "$88.53" in p1
    assert "3% monthly fee" in p1
    assert "1.3%" not in p1

    # Only optional endorsement premiums appear — NOT the $700 base dwelling premium
    assert "OPT. PREMIUM" in p1
    assert "$59" in p1
    assert "$69" in p1
    assert "$60" in p1
    assert "$67" in p1
    assert "$700" not in p1

    # Page 2 has property details, review checklist, broker card, 3% disclosure
    assert "Property Underwriting Details" in p2
    assert "Items to Review & Confirm Before Binding" in p2
    assert "3% carrier payment plan fee" in p2

    # Final page has boxed coverage guide
    assert "What Your Property Coverages & Endorsements Protect" in p3
    assert "Dwelling (Building)" in p3
    assert "Service Line Coverage" in p3


def test_condo_pdf_omits_premium_column_when_only_core_contents_has_premium():
    payload = normalize_home_proposal_payload(
        quote_id=2002,
        customer_code="608821",
        policy_number="ARIB608821CD",
        prepared_date="2026-11-25",
        snapshot=_sample_condo_snapshot(),
    )
    pdf_stream = render_home_quote_proposal(payload)

    with pdfplumber.open(pdf_stream) as pdf:
        assert len(pdf.pages) == 3
        p1 = pdf.pages[0].extract_text() or ""
        p2 = pdf.pages[1].extract_text() or ""
        p3 = pdf.pages[2].extract_text() or ""

    # No optional endorsement premiums exist, so OPT. PREMIUM column is hidden and base $254 is not shown in table
    assert "OPT. PREMIUM" not in p1
    assert "Base $254.00 + $20.32 (8% ON PST)" in p1
    assert "$274.32" in p1
    assert "TD Canada Trust" in p2
    assert "Condo Corp. Deductible Check" in p2
    assert "Improvements & Betterments" in p3
    assert "Loss Assessment" in p3


def test_home_email_draft_populates_tax_3_percent_fee_and_plain_text_checklist():
    payload = normalize_home_proposal_payload(
        quote_id=2001,
        customer_code="014247",
        policy_number="ARIB014247HO",
        prepared_date="2026-11-25",
        snapshot=_sample_homeowner_snapshot(),
    )
    draft = build_home_quote_email_draft(
        payload,
        recipient_email="fernando@example.com",
        first_name="Fernando",
    )

    assert draft["to"] == "fernando@example.com"
    assert draft["subject"] == "Your Homeowner Insurance Quote — Aviva (Effective Oct 24, 2026)"
    assert draft["filename"] == "Home Quote Proposal - ARIB014247HO.pdf"
    assert "Hi Fernando," in draft["body"]
    assert "$1,031.40" in draft["body"]
    assert "$88.53/month" in draft["body"]
    assert "3% monthly payment plan fee" in draft["body"]
    assert "1.3%" not in draft["body"]
    assert "<b>" not in draft["body"]
    assert "&amp;" not in draft["body"]
    assert len(build_home_review_items(payload)) >= 4
