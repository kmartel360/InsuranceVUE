"""Unit tests for Style 1 Auto Quote Proposal PDF generation and query schema."""

from __future__ import annotations

import json
import pytest
from pydantic import ValidationError
from pypdf import PdfReader

from app.schemas.policy_rewrite_documents import RewriteQuoteProposalQuery
from app.services.policy.rewrite_documents.auto_quote_proposal import (
    build_auto_quote_email_draft,
    build_review_items,
    compute_term_months,
    monthly_with_fee,
    normalize_proposal_payload,
    render_auto_quote_proposal,
)


def _base_snapshot(*, vehicles, drivers, premium="1798.00", address=None, insurer="Aviva"):
    return {
        "policy_number": "ARIBTEST",
        "start_date": "2026-10-24",
        "expiry_date": "2027-10-24",
        "premium": premium,
        "named_insureds": [
            {"member_id": 108, "first_name": "Fernando", "last_name": "Cipriano", "company_name": None},
        ],
        "resolved_addresses": {
            "mailing": address or {},
            "risk": address or {},
        },
        "commission_basis": {
            "company": {"id": 1, "name": insurer},
        },
        "document_details": {
            "assigned_office": {
                "brokerage_name": "All-Risks Insurance Brokers",
                "branch_address": {
                    "address1": "420 Bronte St South 212",
                    "address2": None,
                    "city": "Milton",
                    "province": "ON",
                    "postal_code": "L9T0H9",
                },
            },
            "broker_information": {
                "branch_name": "All-Risks Insurance Brokers - Milton",
                "broker_name": "Kevin Martel",
                "broker_phone": "905-699-1318",
                "broker_email": "kmartel@all-risks.com",
            },
        },
        "contract_data": {
            "vehicles": vehicles,
            "drivers": drivers,
        },
    }


def _single_vehicle_with_pak():
    return {
        "vehicle_key": "veh-1",
        "year": 2022,
        "make": "Nissan",
        "model": "FRONTIER PRO-4X",
        "vin": "1N6ED1EK8NN671840",
        "use_code": "pleasure",
        "annual_km": 12000,
        "km_one_way": 0,
        "ownership": "owned",
        "quoted_premium": "1798.00",
        "endorsement_packages": [
            {
                "code": "PAK6",
                "label": "20/27",
                "items": ["20", "27"],
                "coverage_codes": ["loss_of_use", "opcf27"],
                "quoted_premium": "140.00",
            }
        ],
        "coverages": [
            {"coverage_code": "tpl", "state": "included", "limit_amount": "2000000.00", "deductible": None},
            {
                "coverage_code": "accident_benefits",
                "state": "included",
                "quoted_premium": "232.00",
                "quoted_premium_breakdown": {
                    "base": "95.00",
                    "med_rehab_upgrade": "80.00",
                    "med_rehab_catastrophic": "25.00",
                    "non_earner": "3.00",
                    "optional_total": "137.00",
                },
                "notes": json.dumps({
                    "med_rehab_upgrade": "1m",
                    "med_rehab_catastrophic": True,
                    "income_replacement": "none",
                    "non_earner": "185",
                    "caregiver": "250_50",
                    "caregiver_condition": "impairment",
                    "housekeeping": "100",
                    "housekeeping_condition": "impairment",
                    "dependant_care": "none",
                    "death_benefit": "25k_10k",
                    "funeral": "6000",
                    "lost_education": "15k",
                    "visitors_expenses": True,
                    "personal_items": True,
                    "indexation": False,
                }),
            },
            {"coverage_code": "dcpd", "state": "included", "deductible": "0.00"},
            {"coverage_code": "uninsured", "state": "included"},
            {"coverage_code": "all_perils", "state": "included", "deductible": "1000.00"},
            {"coverage_code": "loss_of_use", "state": "included", "limit_amount": "5000.00"},
            {"coverage_code": "opcf27", "state": "included", "limit_amount": "75000.00"},
            {"coverage_code": "opcf_44", "state": "included", "limit_amount": "2000000.00"},
            {"coverage_code": "accident_forgiveness", "state": "included"},
            {"coverage_code": "conviction_protection", "state": "included"},
        ],
    }


def _driver(member_id=108, first="Fernando", last="Cipriano", vehicle_key="veh-1", role="principal"):
    return {
        "member_id": member_id,
        "first_name": None,
        "last_name": None,
        "member_snapshot": {"first_name": first, "last_name": last, "date_of_birth": "1965-08-02"},
        "date_of_birth": "1965-08-02",
        "licence_number": "C4577-26206-50802",
        "licence_province": "ON",
        "licence_class": "G",
        "g_date": "1981-12-03",
        "relationship": "Self",
        "continuously_insured_since": "2009-08-08",
        "vehicle_assignments": [{"vehicle_key": vehicle_key, "role": role}],
        "convictions": [],
        "claims": [],
    }


def test_monthly_with_fee_and_term_months():
    assert monthly_with_fee(1798.0, 12) == 151.78
    assert monthly_with_fee(5461.0, 12) == 461.00
    assert monthly_with_fee(1200.0, 6) == 202.60
    assert monthly_with_fee(None, 12) is None
    assert compute_term_months("2026-10-24", "2027-10-24") == 12
    assert compute_term_months("2026-10-24", "2027-04-24") == 6


def test_query_schema_accepts_default_saved_quote_or_revision():
    default = RewriteQuoteProposalQuery.model_validate({})
    assert default.saved_quote is None
    assert default.revision_id is None
    assert default.version is None
    assert default.inline is False

    saved = RewriteQuoteProposalQuery.model_validate({"saved_quote": "true", "version": "3"})
    assert saved.saved_quote is True
    assert saved.version == 3
    assert saved.inline is False

    revision = RewriteQuoteProposalQuery.model_validate({"revision_id": "12", "inline": "true"})
    assert revision.saved_quote is None
    assert revision.revision_id == 12
    assert revision.inline is True

    with pytest.raises(ValidationError):
        RewriteQuoteProposalQuery.model_validate({"saved_quote": "true", "revision_id": "12"})
    with pytest.raises(ValidationError):
        RewriteQuoteProposalQuery.model_validate({"revision_id": "12", "version": "2"})
    with pytest.raises(ValidationError):
        RewriteQuoteProposalQuery.model_validate({"saved_quote": "false"})


def test_single_vehicle_pdf_layout_rules():
    drv = _driver()
    drv["convictions"] = [
        {"date": "2019-07-17", "conviction_type": "Speeding", "severity": "Minor", "speed_kmh": 10},
    ]
    drv["claims"] = [
        {"date": "2017-01-23", "at_fault": True, "description": "Liability & Collision"},
        {"date": "2013-10-31", "at_fault": False, "description": "Non-resp Direct Compensation"},
    ]
    snapshot = _base_snapshot(vehicles=[_single_vehicle_with_pak()], drivers=[drv])
    payload = normalize_proposal_payload(
        quote_id=1929,
        customer_code="014247",
        policy_number="ARIBTEST",
        prepared_date="2026-11-19",
        snapshot=snapshot,
        account_name="Fernando Cipriano",
    )
    pdf_bytes = render_auto_quote_proposal(payload)
    reader = PdfReader(pdf_bytes)
    assert len(reader.pages) == 4

    pages_text = [page.extract_text() or "" for page in reader.pages]
    full_text = "\n".join(pages_text)

    # Style 1 locked rules
    assert "Household:" not in full_text
    assert "PAK6" not in full_text
    assert "Endorsement Package" not in full_text
    assert "$1,798.00" in pages_text[0]
    assert "$151.78" in pages_text[0]
    assert "1.3% monthly payment plan fee" in pages_text[0]

    # Broker contact ribbon appears on every page
    for text in pages_text:
        assert "Kevin Martel" in text
        assert "905-699-1318" in text

    # Action-first page order: Page 2 has Underwriting + Drivers + Review + Next Steps + Disclosures
    assert "Vehicle Underwriting Details" in pages_text[1]
    assert "Rated Drivers & Vehicle Assignments" in pages_text[1]
    assert "Jul 17, 2019 - Speeding (10 km/h)" in pages_text[1]
    assert "Jan 23, 2017 - At-Fault" in pages_text[1]
    assert "Oct 31, 2013 - Not At-Fault" in pages_text[1]
    assert "Liability & Collision" not in pages_text[1]
    assert "Non-resp Direct Compensation" not in pages_text[1]
    assert "Items to Review & Confirm Before Binding" in pages_text[1]
    assert "Ready to Proceed? Next Steps" in pages_text[1]
    assert "IMPORTANT PROPOSAL DISCLOSURES" in pages_text[1]

    # Page 3 has Accident Benefits pricing with bundled remainder footnote and no redundant subtitles/calculations
    assert "Statutory & Optional Accident Benefits" in pages_text[2]
    assert "$232.00" in pages_text[2]
    assert "Bundled in opt. AB*" in pages_text[2]
    assert "$29.00/yr" in pages_text[2]
    assert "Mandatory statutory minimum" not in pages_text[2]
    assert "Selected optional enhancements" not in pages_text[2]
    assert "Base $95 + Opt." not in pages_text[2]
    assert "incl. 1.3%" not in pages_text[2]

    # Final page (Page 4) is purely Coverage & Endorsements Guide with separate Accident Forgiveness & Conviction Protection
    assert "What Your Coverages & Endorsements Protect" in pages_text[3]
    assert "Accident Forgiveness" in pages_text[3]
    assert "Minor Conviction Protection" in pages_text[3]
    assert "Ready to Proceed?" not in pages_text[3]


def test_excluded_boxes_and_dynamic_review_items():
    veh1 = _single_vehicle_with_pak()
    veh1["ownership"] = "leased"
    veh1["use_code"] = "business"
    veh1["business_km"] = 5000
    veh1["endorsement_packages"] = [{"code": "PAK8", "items": ["20", "27", "35", "43"], "coverage_codes": ["loss_of_use", "opcf27", "opcf_43"]}]
    veh1["coverages"].extend([
        {"coverage_code": "opcf_43", "state": "included", "notes": "48"},
        {"coverage_code": "opcf_5a", "state": "included"},
        {"coverage_code": "opcf_23a", "state": "included"},
        {"coverage_code": "opcf_28a", "state": "included"},
        {"coverage_code": "opcf48", "state": "included"},
    ])
    for c in veh1["coverages"]:
        if c["coverage_code"] == "tpl":
            c["limit_amount"] = "1000000.00"
        if c["coverage_code"] == "dcpd":
            c["state"] = "excluded"
        if c["coverage_code"] == "all_perils":
            c["deductible"] = "2500.00"

    veh2 = {
        "vehicle_key": "veh-2",
        "year": 2012,
        "make": "Hyundai",
        "model": "ELANTRA",
        "vin": "",
        "use_code": "pleasure",
        "annual_km": 15000,
        "km_one_way": 15,
        "ownership": "owned",
        "quoted_premium": "1500.00",
        "coverages": [
            {"coverage_code": "tpl", "state": "included", "limit_amount": "1000000.00"},
            {
                "coverage_code": "accident_benefits",
                "state": "included",
                "quoted_premium": "600.00",
                "quoted_premium_breakdown": {"base": "450.00", "optional_total": "150.00", "income_replacement": "150.00"},
                "notes": json.dumps({"med_rehab_upgrade": "none", "income_replacement": "600"}),
            },
            {"coverage_code": "dcpd", "state": "included", "deductible": "0.00"},
            {"coverage_code": "uninsured", "state": "included"},
            {"coverage_code": "specified_perils", "state": "included", "deductible": "1000.00"},
        ],
    }

    drv1 = _driver(member_id=108, first="Fernando", last="Cipriano", vehicle_key="veh-1")
    drv2 = _driver(member_id=109, first="Alex", last="Cipriano", vehicle_key="veh-2")
    drv2["licence_class"] = "G2"
    drv2["licence_number"] = None

    snapshot = _base_snapshot(
        vehicles=[veh1, veh2],
        drivers=[drv1, drv2],
        premium="3298.00",
        address={"address1": "100 Main St", "city": "Milton", "province": "ON", "postal_code": "L9T0H9"},
    )
    payload = normalize_proposal_payload(
        quote_id=2001,
        customer_code="014247",
        policy_number="TEST-2001",
        prepared_date="2026-11-25",
        snapshot=snapshot,
    )

    # Dynamic review checklist checks
    items = build_review_items(payload)
    joined_items = "\n".join(items)
    assert "17-character VIN for Vehicle 2" in joined_items
    assert "lessor/lienholder" in joined_items
    assert "OPCF 28A" in joined_items
    assert "OPCF 49" in joined_items
    assert "Specified Perils" in joined_items
    assert "$2,500" in joined_items
    assert "$2,000,000 liability" in joined_items
    assert "business use" in joined_items
    assert "Alex Cipriano (G2)" in joined_items

    # Final Coverage Guide page: includes OPCF 43, 48, 49, Specified Perils; excludes 35, 5A, 23A, 28A boxes
    reader = PdfReader(render_auto_quote_proposal(payload))
    final_page_text = reader.pages[-1].extract_text() or ""
    assert "OPCF 43" in final_page_text
    assert "OPCF 48" in final_page_text
    assert "OPCF 49" in final_page_text
    assert "Specified Perils" in final_page_text
    assert "OPCF 35" not in final_page_text
    assert "OPCF 5A" not in final_page_text
    assert "OPCF 23A" not in final_page_text
    assert "OPCF 28A" not in final_page_text

    # AB page shows no per-vehicle cost breakdowns (limits may still show V1:/V2: if limits differ)
    ab_page_text = reader.pages[-2].extract_text() or ""
    assert "V1:$" not in ab_page_text
    assert "V1: $95" not in ab_page_text
    assert "/ veh" not in ab_page_text


def test_build_auto_quote_email_draft():
    snapshot = _base_snapshot(vehicles=[_single_vehicle_with_pak()], drivers=[_driver()])
    payload = normalize_proposal_payload(
        quote_id=1929,
        customer_code="014247",
        policy_number="ARIBTEST",
        prepared_date="2026-11-19",
        snapshot=snapshot,
        account_name="Fernando Cipriano",
    )
    draft = build_auto_quote_email_draft(
        payload,
        recipient_email="fernando@example.com",
        first_name="Fernando",
    )
    assert draft["to"] == "fernando@example.com"
    assert draft["subject"] == "Your Personal Auto Insurance Quote — Aviva (Effective Oct 24, 2026)"
    assert draft["filename"] == "Auto Quote Proposal - ARIBTEST.pdf"
    assert "Hi Fernando," in draft["body"]
    assert "$1,798.00" in draft["body"]
    assert "$151.78/month (includes the 1.3% monthly payment plan fee)" in draft["body"]
    assert "2022 Nissan FRONTIER PRO-4X" in draft["body"]
    assert "Kevin Martel" in draft["body"]
    assert "905-699-1318" in draft["body"]
    assert "<b>" not in draft["body"]
    assert "&amp;" not in draft["body"]
    assert "No coverage is bound or in force" in draft["body"]
