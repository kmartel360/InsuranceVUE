"""Tests for built-in on-request branded Policy Change Request PDFs & commercial location revenue."""

from __future__ import annotations

import io
from copy import deepcopy
from datetime import UTC, datetime

from pypdf import PdfReader

import models
from app.services.policy.rewrite_documents.policy_change_letter import (
    _analyze_auto_change,
    _analyze_commercial_change,
    _analyze_home_change,
    render_policy_change_letter_pdf,
)
from app.services.policy.rewrite_lines.commercial import CommercialLocationInformationModel
from tests.test_policy_rewrite_changes import edit, fixed_clock, start  # noqa: F401
from tests.test_policy_rewrite_documents import backend  # noqa: F401


def _extract_pdf_text(stream: io.BytesIO) -> tuple[int, str]:
    reader = PdfReader(stream)
    text = "\n".join((page.extract_text() or "") for page in reader.pages)
    return len(reader.pages), text


def _base_payload(
    *,
    contract_type: str,
    subtitle: str,
    analysis: dict,
    line_of_business: str = "Commercial Automobile (ON)",
    note: str | None = None,
) -> dict:
    return {
        "contract_type": contract_type,
        "subtitle": subtitle,
        "pill_text": analysis["pill_text"],
        "issue_date": "Nov 30, 2026",
        "change_ref": "PCH-901",
        "insurer": "Intact Insurance Company",
        "policy_number": "CA-9048215",
        "change_effective": "Dec 01, 2026 at 12:01 AM",
        "policy_term": "Apr 01, 2026 – Apr 01, 2027",
        "named_insured": "Northstar Mechanical Ltd.",
        "insured_address": "210 Industrial Pkwy N, Unit 4, Aurora, ON L4G 4C4",
        "line_of_business": line_of_business,
        "premium_display": "Pending insurer rating",
        "note": note,
        "broker": {
            "brokerage": "All-Risks Insurance Brokers Limited",
            "name": "Kevin Martel, RIBO",
            "title": "Licensed Insurance Broker",
            "phone": "905-555-0148",
            "email": "kevin@all-risks.com",
            "address": "330 Bronte St S, Suite 208, Milton, ON L9T 7X1",
        },
        "diff_rows": analysis["diff_rows"],
        "analysis": analysis,
    }


def test_commercial_vehicle_substitution_omits_unit_numbers():
    before = {
        "vehicles": [
            {
                "vehicle_key": "veh-old",
                "is_commercial": True,
                "year": 2020,
                "make": "Ford",
                "model": "F-350 XL",
                "vin": "1FD8W3H69LED40912",
                "ownership": "owned",
                "coverages": [
                    {"coverage_code": "tpl", "state": "included", "limit_amount": 2000000},
                ],
            }
        ],
        "drivers": [
            {
                "member_id": 10,
                "first_name": "Marcus",
                "last_name": "Chen",
                "licence_class": "G",
                "vehicle_assignments": [{"vehicle_key": "veh-old", "role": "principal"}],
            }
        ],
    }
    after = {
        "vehicles": [
            {
                "vehicle_key": "veh-new",
                "is_commercial": True,
                "year": 2025,
                "make": "Ford",
                "model": "F-450 XLT Dump",
                "vin": "1FD0W4HT1SED88241",
                "ownership": "financed",
                "purchase_condition": "new",
                "purchase_date": "2026-11-28",
                "purchase_price": 118500,
                "km_at_purchase": 42,
                "use_class": "Class 35",
                "use_code": "business",
                "business_pct": 100,
                "pleasure_pct": 0,
                "annual_km": 28000,
                "normal_radius": 80,
                "max_radius": 160,
                "gvw": 7484,
                "lienholder_name": "Ford Credit Canada",
                "lienholder_city": "Edmonton",
                "lienholder_province": "AB",
                "coverages": [
                    {"coverage_code": "tpl", "state": "included", "limit_amount": 2000000},
                    {"coverage_code": "all_perils", "state": "included", "deductible": 2500},
                    {"coverage_code": "opcf_19a", "state": "included", "limit_amount": 118500},
                    {"coverage_code": "opcf_23a", "state": "included"},
                    {"coverage_code": "opcf_30", "state": "included"},
                ],
            }
        ],
        "drivers": [
            {
                "member_id": 10,
                "first_name": "Marcus",
                "last_name": "Chen",
                "licence_class": "G",
                "vehicle_assignments": [{"vehicle_key": "veh-new", "role": "principal"}],
            }
        ],
    }

    analysis = _analyze_auto_change(before, after, is_commercial_auto=True)
    assert analysis["pill_text"] == "COMMERCIAL VEHICLE CHANGE"
    payload = _base_payload(
        contract_type="auto",
        subtitle="",
        analysis=analysis,
        note="Bill of sale on file.",
    )
    pages, text = _extract_pdf_text(render_policy_change_letter_pdf(payload))

    assert pages == 1
    assert "COMMERCIAL AUTOMOBILE ENDORSEMENT" not in text
    assert "LINE OF BUSINESS / BILLING" not in text
    assert "Ref #" not in text
    assert "PCH-" not in text
    assert "2025 Ford F-450 XLT Dump" in text
    assert "1FD0W4HT1SED88241" in text
    assert "2020 Ford F-350 XL" in text
    assert "7,484 kg" in text
    assert "Ford Credit Canada" in text
    assert "OPCF 19A" in text
    assert "OPCF 30" in text
    assert "Unit #" not in text
    assert "Unit 1" not in text
    assert "Unit 2" not in text


def test_add_driver_and_remove_driver_pdfs_render_cleanly_without_unit_numbers():
    base_vehicle = {
        "vehicle_key": "veh-1",
        "is_commercial": True,
        "year": 2024,
        "make": "Ford",
        "model": "Transit 250",
        "vin": "1FTBR1Y89RKA11904",
        "coverages": [],
    }
    driver_existing = {
        "member_id": 10,
        "first_name": "Marcus",
        "last_name": "Chen",
        "date_of_birth": "1986-02-10",
        "licence_number": "C1122-33445-66778",
        "licence_province": "ON",
        "licence_class": "G",
        "vehicle_assignments": [{"vehicle_key": "veh-1", "role": "principal"}],
    }
    driver_new = {
        "member_id": 22,
        "first_name": "Devon",
        "last_name": "Kowalski",
        "date_of_birth": "1994-04-18",
        "gender": "male",
        "marital_status": "married",
        "relationship": "employee",
        "occupation": "HVAC Technician",
        "retired": False,
        "licence_number": "K6412-55890-90418",
        "licence_province": "ON",
        "licence_class": "G",
        "g1_date": "2010-05-12",
        "g2_date": "2011-06-20",
        "g_date": "2013-08-14",
        "years_licensed": 16,
        "drivers_training": True,
        "continuously_insured_since": "2014-03-01",
        "current_carrier": "Economical Insurance",
        "vehicle_assignments": [{"vehicle_key": "veh-1", "role": "occasional"}],
        "convictions": [{"conviction_type": "Speeding", "date": "2024-07-11", "severity": "minor", "speed_kmh": 15}],
        "claims": [],
        "suspensions": [],
    }

    # Add Driver
    add_analysis = _analyze_auto_change(
        {"vehicles": [base_vehicle], "drivers": [driver_existing]},
        {"vehicles": [base_vehicle], "drivers": [driver_existing, driver_new]},
        is_commercial_auto=True,
    )
    add_pages, add_text = _extract_pdf_text(
        render_policy_change_letter_pdf(
            _base_payload(
                contract_type="auto",
                subtitle="COMMERCIAL AUTOMOBILE ENDORSEMENT (OAP 1)",
                analysis=add_analysis,
            )
        )
    )
    assert add_pages == 1
    assert add_analysis["pill_text"] == "ADD DRIVER"
    assert "Devon Kowalski" in add_text
    assert "K6412-55890-90418" in add_text
    assert "HVAC Technician" in add_text
    assert "Speeding (15 km/h)" in add_text
    assert "2024 Ford Transit 250" in add_text
    assert "Unit #" not in add_text
    assert "Driver #" not in add_text

    # Remove Driver
    rem_analysis = _analyze_auto_change(
        {"vehicles": [base_vehicle], "drivers": [driver_existing, driver_new]},
        {"vehicles": [base_vehicle], "drivers": [driver_existing]},
        is_commercial_auto=True,
        driver_removal_reason="Employment ended",
        opcf_28a_required=False,
    )
    rem_pages, rem_text = _extract_pdf_text(
        render_policy_change_letter_pdf(
            _base_payload(
                contract_type="auto",
                subtitle="COMMERCIAL AUTOMOBILE ENDORSEMENT (OAP 1)",
                analysis=rem_analysis,
            )
        )
    )
    assert rem_pages == 1
    assert rem_analysis["pill_text"] == "REMOVE DRIVER"
    assert "Devon Kowalski" in rem_text
    assert "K6412-55890-90418" in rem_text
    assert "1994-04-18" in rem_text
    assert "Employment ended" in rem_text
    assert "Not required" in rem_text
    assert "UPDATED POLICY DRIVER ASSIGNMENTS" not in rem_text
    assert "FORMER ASSIGNMENT" not in rem_text
    assert "Unit #" not in rem_text


def test_removals_stay_minimal_for_vehicle_commercial_location_and_home_location():
    # 1. Remove Vehicle: only Year/Make/Model + VIN (no vehicle details or coverages block)
    v_keep = {
        "vehicle_key": "v-1",
        "is_commercial": True,
        "year": 2024,
        "make": "Ford",
        "model": "Transit 250",
        "vin": "1FTBR1Y89RKA11904",
        "coverages": [{"coverage_code": "tpl", "state": "included", "limit_amount": 2000000}],
    }
    v_drop = {
        "vehicle_key": "v-2",
        "is_commercial": True,
        "year": 2019,
        "make": "GMC",
        "model": "Savana 2500",
        "vin": "1GTW7AFF9K1204911",
        "gvw": 4500,
        "coverages": [{"coverage_code": "all_perils", "state": "included", "deductible": 1000}],
    }
    veh_rem = _analyze_auto_change(
        {"vehicles": [v_keep, v_drop], "drivers": []},
        {"vehicles": [v_keep], "drivers": []},
        is_commercial_auto=True,
    )
    v_pages, v_text = _extract_pdf_text(
        render_policy_change_letter_pdf(
            _base_payload(
                contract_type="auto",
                subtitle="",
                analysis=veh_rem,
            )
        )
    )
    assert v_pages == 1
    assert "2019 GMC Savana 2500" in v_text
    assert "1GTW7AFF9K1204911" in v_text
    assert "COVERAGES & ENDORSEMENTS" not in v_text
    assert "4,500 kg" not in v_text

    # 2. Remove Commercial Location: only Address being removed
    c_keep = {
        "location_id": "loc-1",
        "address": {"address1": "10 Main St", "city": "Milton", "province": "ON", "postal_code": "L9T 1N1"},
        "information": {"occupied_as": "Barber Shop", "annual_revenue": "240000"},
        "coverages": {"coverages": {}},
    }
    c_drop = {
        "location_id": "loc-2",
        "address": {"address1": "99 Old Mill Rd", "city": "Oakville", "province": "ON", "postal_code": "L6K 1A2"},
        "information": {"occupied_as": "Storage Warehouse", "exterior_walls": "Brick"},
        "coverages": {"coverages": {"contents": {"included": True, "limit": 50000}}},
    }
    com_rem = _analyze_commercial_change(
        {"locations": [c_keep, c_drop]},
        {"locations": [c_keep]},
    )
    c_pages, c_text = _extract_pdf_text(
        render_policy_change_letter_pdf(
            _base_payload(
                contract_type="commercial",
                subtitle="",
                analysis=com_rem,
                line_of_business="Commercial Package (ON)",
            )
        )
    )
    assert c_pages == 1
    assert "99 Old Mill Rd" in c_text
    assert "LOCATION DETAILS" not in c_text
    assert "LOCATION COVERAGES" not in c_text
    assert "Storage Warehouse" not in c_text

    # 3. Remove Home Location: only Address being removed
    h_keep = {
        "location_id": "home-1",
        "policy_type": "homeowner",
        "property": {"risk_address": "142 Derry Rd W", "risk_city": "Milton", "risk_province": "ON", "risk_postal_code": "L9T 2X5"},
        "coverages": [{"coverage_code": "dwelling", "limit_amount": 800000}],
    }
    h_drop = {
        "location_id": "home-2",
        "policy_type": "homeowner",
        "property": {"risk_address": "55 Cottage Ln", "risk_city": "Bracebridge", "risk_province": "ON", "risk_postal_code": "P1L 1A1"},
        "coverages": [{"coverage_code": "dwelling", "limit_amount": 450000}],
    }
    home_rem = _analyze_home_change(
        {"schema_version": 2, "locations": [h_keep, h_drop]},
        {"schema_version": 2, "locations": [h_keep]},
    )
    h_pages, h_text = _extract_pdf_text(
        render_policy_change_letter_pdf(
            _base_payload(
                contract_type="home",
                subtitle="ONTARIO PROPERTY / HABITATIONAL ENDORSEMENT",
                analysis=home_rem,
                line_of_business="Homeowners (ON)",
            )
        )
    )
    assert h_pages == 1
    assert "55 Cottage Ln" in h_text
    assert "450000" not in h_text
    assert "$450,000" not in h_text


def test_commercial_add_location_includes_location_revenue_details_and_coverages():
    # Validate Pydantic schema accepts per-location annual_revenue
    info_model = CommercialLocationInformationModel(
        occupied_as="Barber Shop",
        annual_revenue="160000",
        insured_square_feet="1,200 sq ft",
        exterior_walls="Brick / Masonry",
        roof_covering="Flat EPDM",
        hydrant_distance="< 150 m",
        portable_extinguishers=True,
        renovations_planned=False,
    )
    assert info_model.annual_revenue == "160000"

    loc_existing = {
        "location_id": "loc-1",
        "address": {
            "address1": "10 Main St",
            "city": "Milton",
            "province": "ON",
            "postal_code": "L9T 1N1",
        },
        "information": {"occupied_as": "Barber Shop", "annual_revenue": "240000"},
        "coverages": {"coverages": {}},
    }
    loc_added = {
        "location_id": "loc-2",
        "address": {
            "address1": "445 James Snow Pkwy",
            "address2": "Unit 3",
            "city": "Milton",
            "province": "ON",
            "postal_code": "L9T 0L5",
        },
        "information": info_model.model_dump(mode="json"),
        "coverages": {
            "coverages": {
                "broad_form": {"included": True},
                "replacement_cost": {"included": True},
                "contents": {"included": True, "deductible": 1000, "co_insurance": "90%", "limit": 65000},
                "tenants_improvements": {"deductible": 1000, "co_insurance": "90%", "limit": 45000},
                "sewer_backup": {"included": True, "deductible": 2500},
                "sign_floater": {"included": True, "deductible": 500, "limit": 6000},
            },
            "laptop_count": None,
            "laptop_value": None,
        },
    }

    analysis = _analyze_commercial_change(
        {"locations": [loc_existing]},
        {"locations": [loc_existing, loc_added]},
    )
    payload = _base_payload(
        contract_type="commercial",
        subtitle="COMMERCIAL PROPERTY / PACKAGE ENDORSEMENT",
        analysis=analysis,
        line_of_business="Commercial Package (ON)",
    )
    pages, text = _extract_pdf_text(render_policy_change_letter_pdf(payload))

    assert pages == 1
    assert analysis["pill_text"] == "ADD LOCATION"
    assert "445 James Snow Pkwy" in text
    assert "Barber Shop" in text
    assert "$160,000" in text
    assert "ANNUAL REVENUE (LOCATION)" in text
    assert "LOCATION DETAILS" in text
    assert "LOCATION COVERAGES" in text
    assert "Contents" in text
    assert "$65,000" in text
    assert "Tenants Improvements" in text
    assert "$45,000" in text
    assert "Sign Floater" in text
    assert "Location #2" not in text


def test_on_request_change_letter_endpoint_for_draft_issued_and_withdrawn(
    backend, db, admin_headers,
):
    # 1. Start and edit a draft policy change
    draft_result = edit(
        backend.client,
        backend.path,
        admin_headers,
        start(backend.client, backend.path, admin_headers),
    )
    change_id = draft_result["change"]["id"]
    endpoint = f"{backend.path}/changes/{change_id}/change-letter"

    # 2. Generate on-request while still a draft
    draft_resp = backend.client.post(
        endpoint,
        headers=admin_headers,
        json={"note": "Underwriter pre-approval copy"},
    )
    assert draft_resp.status_code == 201, draft_resp.json
    draft_doc = draft_resp.json["data"]["document"]
    assert draft_doc["filename"].endswith(".pdf")
    assert draft_resp.json["data"]["download_url"] == f"/api/documents/{draft_doc['id']}/download"

    # Download PDF bytes and confirm valid PDF containing our note
    dl_resp = backend.client.get(draft_resp.json["data"]["download_url"], headers=admin_headers)
    assert dl_resp.status_code == 200
    assert dl_resp.data.startswith(b"%PDF")
    _, pdf_text = _extract_pdf_text(io.BytesIO(dl_resp.data))
    assert "POLICY CHANGE REQUEST" in pdf_text
    assert "Underwriter pre-approval copy" in pdf_text

    # 3. Review & issue the change, then generate on-request from the issued change
    rev_resp = backend.client.post(
        f"{backend.path}/changes/{change_id}/review",
        headers=admin_headers,
        json={"version": draft_result["version"]},
    )
    assert rev_resp.status_code == 200, rev_resp.json
    issue_resp = backend.client.post(
        f"{backend.path}/changes/{change_id}/issue",
        headers=admin_headers,
        json={"version": draft_result["version"], "financials": None, "generate_change_letter": False},
    )
    assert issue_resp.status_code == 200, issue_resp.json

    issued_resp = backend.client.post(
        endpoint,
        headers=admin_headers,
        json={"note": ""},
    )
    assert issued_resp.status_code == 201, issued_resp.json
    issued_doc = issued_resp.json["data"]["document"]
    assert issued_doc["policy_rewrite_revision_id"] is not None

    # 4. Withdrawn draft cannot generate a change letter
    second_draft = start(backend.client, backend.path, admin_headers)
    second_id = second_draft["change"]["id"]
    wd_resp = backend.client.post(
        f"{backend.path}/changes/{second_id}/withdraw",
        headers=admin_headers,
        json={"version": second_draft["version"]},
    )
    assert wd_resp.status_code == 200, wd_resp.json
    wd_letter = backend.client.post(
        f"{backend.path}/changes/{second_id}/change-letter",
        headers=admin_headers,
        json={},
    )
    assert wd_letter.status_code == 409
