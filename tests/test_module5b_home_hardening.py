"""Regression tests for Module 5B Home Line hardening (security, domain, parser, v1/v2)."""

from __future__ import annotations

from types import SimpleNamespace
import pytest

from app.schemas.policy_rewrite_contracts import (
    validate_home_asset_correction_input,
    validate_home_contract_input,
)
from app.services.policy.rewrite_documents.home_binder import (
    _build_location_endorsements,
)
from app.services.policy.rewrite_documents.home_quote_proposal import (
    normalize_home_proposal_payload,
    render_home_quote_proposal,
)
from app.services.policy.rewrite_home import quote_preview
from app.services.policy.rewrite_lines import home as home_line
from app.validation import DomainValidationError


def _base_home_location(policy_type: str = "homeowner", **overrides):
    loc = {
        "location_id": "loc-1",
        "policy_type": policy_type,
        "property": {
            "risk_address": "100 Main St",
            "risk_city": "Ottawa",
            "risk_province": "on",
            "risk_postal_code": "K1A 0B1",
            "base_deductible": 1000,
        },
        "coverages": [
            {"code": "contents", "label": "Contents", "status": "included", "limit_amount": 100000},
            {"code": "additional_living", "label": "ALE", "status": "included", "limit_amount": 30000},
            {"code": "liability", "label": "Liability", "status": "included", "limit_amount": 2000000},
        ],
        "mortgages": [],
    }
    if policy_type == "homeowner":
        loc["coverages"].extend([
            {"code": "dwelling", "label": "Dwelling", "status": "included", "limit_amount": 500000},
            {"code": "detached_structures", "label": "Detached", "status": "included", "limit_amount": 50000},
        ])
    elif policy_type == "condo":
        loc["coverages"].extend([
            {"code": "improvements", "label": "Improvements", "status": "included", "limit_amount": 50000},
            {"code": "loss_assessment", "label": "Loss Assessment", "status": "included", "limit_amount": 50000},
        ])
    loc.update(overrides)
    return loc


def test_home_coverage_limit_sync_clearing_uppercase_aliases_and_condo_optional():
    # 1. Editing or clearing core coverage limits updates property.* without resurrection
    loc = _base_home_location("homeowner")
    loc["property"]["dwelling_limit"] = 477750
    loc["property"]["contents_limit"] = 300000
    loc["coverages"][3]["limit_amount"] = 600000  # dwelling updated
    loc["coverages"][0]["limit_amount"] = None  # contents cleared
    # Catalogue uppercase endorsement code accepted and normalized
    loc["coverages"].append(
        {"code": "SEWER_BU", "label": "Sewer Backup", "status": "included", "limit_amount": 50000}
    )
    loaded = validate_home_contract_input({"schema_version": 2, "locations": [loc]})
    prop = loaded["locations"][0]["property"]
    covs = {row["code"]: row for row in loaded["locations"][0]["coverages"]}
    assert prop["risk_province"] == "ON"
    assert prop["dwelling_limit"] == 600000
    assert covs["dwelling"]["limit_amount"] == 600000
    assert prop["contents_limit"] is None
    assert covs["contents"]["limit_amount"] is None
    assert "sewer_backup" in covs

    # 2. Switching to tenant clears inapplicable homeowner/condo property fields
    tenant_loc = _base_home_location("tenant")
    tenant_loc["property"]["dwelling_limit"] = 500000
    tenant_loc["property"]["improvements_limit"] = 50000
    tenant_loc["property"]["unit_owners_protection"] = True
    tenant_loaded = validate_home_contract_input({"schema_version": 2, "locations": [tenant_loc]})
    t_prop = tenant_loaded["locations"][0]["property"]
    assert t_prop["dwelling_limit"] is None
    assert t_prop["improvements_limit"] is None
    assert t_prop["unit_owners_protection"] is None

    # 3. Condo allows contingent_liability and unit_owners_protection to be marked unavailable
    condo_loc = _base_home_location("condo")
    condo_loc["coverages"].extend([
        {"code": "contingent_liability", "label": "Contingent Liability", "status": "unavailable"},
        {"code": "unit_owners_protection", "label": "Unit Owner's Protection", "status": "unavailable"},
    ])
    condo_loaded = validate_home_contract_input({"schema_version": 2, "locations": [condo_loc]})
    c_covs = {row["code"]: row for row in condo_loaded["locations"][0]["coverages"]}
    assert c_covs["contingent_liability"]["status"] == "unavailable"
    assert c_covs["unit_owners_protection"]["status"] == "unavailable"
    assert condo_loaded["locations"][0]["property"]["unit_owners_protection"] is False

    # 4. Asset correction enforces max_length=50 on locations
    too_many = [_base_home_location("tenant", location_id=f"loc-{i}") for i in range(51)]
    with pytest.raises(DomainValidationError):
        validate_home_asset_correction_input({"schema_version": 2, "locations": too_many})


def test_home_v1_support_document_endorsements_binder_deductible_and_warnings():
    v1_contract = {
        "schema_version": 1,
        "policy_type": "homeowner",
        "property": {
            "risk_address": "10 Heritage Lane",
            "risk_city": "Kingston",
            "risk_province": "ON",
            "risk_postal_code": "K7L 1A1",
            "year_built": 1995,
            "roof_year": 1990,
            "basement_present": False,
            "finished_basement_percent": 50,
            "mortgage_count": 2,
            "occupancy_type": "tenant_occupied",
            "base_deductible": 1000,
            "water_damage_deductible": 500,
        },
        "coverages": [
            {"code": "overland_water", "label": "Overland Water", "status": "included", "limit_amount": 50000},
            {"code": "service_line", "label": "Service Line", "status": "included", "limit_amount": 20000},
            {"code": "bylaws", "label": "By-Laws", "status": "included"},
            {"code": "claim_free_protection", "label": "Claims Forgiveness", "status": "included"},
        ],
        "mortgages": [{"name": "RBC", "address": "1 Bay St", "city": "Toronto", "province": "ON", "postal_code": "M5J 2J5"}],
    }
    # Review validation works on stored v1 contract without raising missing-locations
    home_line.HOME.validate_contract(None, [{"member_id": 1}], v1_contract, True)

    # Document context works on v1 and includes service_line, bylaws, claim_free_protection
    ctx = home_line.HOME.document_context(v1_contract)
    assert len(ctx["locations"]) == 1
    endorsements_display = ctx["locations"][0]["endorsements_display"]
    assert "Overland Water" in endorsements_display
    assert "Service Line Coverage" in endorsements_display
    assert "By-Laws" in endorsements_display
    assert "Claims Forgiveness" in endorsements_display
    # Base deductible fallback (1000) used when endorsement deductible is not set
    assert "Deductible: $1,000.00" in endorsements_display

    # Home Binder uses explicit endorsement deductible if set, otherwise base_deductible (not water_damage_deductible)
    binder_rows = _build_location_endorsements(ctx["locations"][0])
    overland_row = next(r for r in binder_rows if r["name"] == "Overland Water")
    assert overland_row["deductible"] == "$1,000"

    # Non-blocking Ontario habitational contract warnings catch anomalies
    warnings = home_line.HOME.contract_warnings(v1_contract)
    joined = " ".join(warnings)
    assert "Dwelling limit is not recorded" in joined
    assert "Water Damage Deductible is lower than Base Deductible" in joined
    assert "Overland Water is included without Sewer Backup" in joined
    assert "Roof updated year" in joined
    assert "Finished basement percentage" in joined
    assert "2 mortgage(s) indicated" in joined
    assert "Tenant Occupied" in joined


def test_home_pdf_parser_hardening_occupancy_heritage_caps_and_proposal_escaping(monkeypatch):
    # 1. Occupancy regex classifies "No Yes 1885 ..." as tenant_occupied + heritage year 1885
    page = quote_preview.PageContent(
        number=1,
        text="\n".join([
            "No Yes 1885 01/15/2020 1 1 Detached",
            "Owner Occupied Structure",
            "Within 50 metres Within 3 kilometres",
        ]),
        words=[],
        method="text",
    )
    details = quote_preview._property_details([page])
    assert details["occupancy_type"] == "tenant_occupied"
    assert details["year_built"] == 1885
    assert details["dwelling_occupied_since"] == "2020-01-15"
    assert details["metres_to_hydrant"] == 50.0
    assert details["kilometres_to_firehall"] == 3.0

    # 2. _money rejects inf/oversized numbers and negative amounts when disallowed
    assert quote_preview._money("9" * 400) is None
    assert quote_preview._money("-125.00", allow_negative=False) is None
    assert quote_preview._money("125.00", allow_negative=False) == 125.0

    # 3. Long unclassified coverage labels truncate cleanly to <= 100 chars
    long_code = quote_preview._coverage_code("Extremely Long Custom Carrier Endorsement " * 10)
    assert long_code.startswith("other:")
    assert len(long_code) <= 100

    # 4. Page cap & OCR cap reject oversized PDFs cleanly with ValueError
    class _FakePdf:
        def __init__(self, count):
            self.pages = [SimpleNamespace(extract_text=lambda **_: "") for _ in range(count)]

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    monkeypatch.setattr(quote_preview.pdfplumber, "open", lambda _path: _FakePdf(quote_preview.MAX_PDF_PAGES + 1))
    with pytest.raises(ValueError, match="maximum supported"):
        quote_preview._read_pages("fake.pdf")

    # 5. Home Quote Proposal escapes XML characters (&, <) in coverage_type and structure_type
    payload = normalize_home_proposal_payload(
        quote_id=101,
        customer_code="ACC-1",
        policy_number="HQ-1",
        prepared_date="2026-06-01",
        snapshot={
            "start_date": "2026-06-01",
            "expiry_date": "2027-06-01",
            "premium": 1500.0,
            "named_insureds": [{"first_name": "Alex", "last_name": "Smith"}],
            "commission_basis": {"company": {"name": "Aviva"}},
            "contract_data": {
                "schema_version": 2,
                "locations": [
                    {
                        "location_id": "loc-1",
                        "policy_type": "homeowner",
                        "property": {
                            "risk_address": "10 Main St",
                            "risk_city": "Ottawa",
                            "risk_province": "ON",
                            "risk_postal_code": "K1A 0B1",
                            "coverage_type": "Broad & <Special>",
                            "structure_type": "Row & <Townhouse>",
                            "base_deductible": 1000,
                        },
                        "coverages": [
                            {"code": "dwelling", "label": "Dwelling", "status": "included", "limit_amount": 500000},
                        ],
                        "mortgages": [],
                    }
                ],
            },
        },
    )
    pdf_bytes = render_home_quote_proposal(payload).getvalue()
    assert pdf_bytes.startswith(b"%PDF-")
