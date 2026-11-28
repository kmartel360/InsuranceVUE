"""Tests for Ontario IRCA commercial auto endorsements and CSIO Commercial Vehicle Supplement (CVS)."""

from datetime import date
from decimal import Decimal

import pytest

from app.schemas.policy_rewrite_contracts import validate_auto_contract_input
from app.services.policy.rewrite_auto.coverage_catalogue import get_coverage_catalogue
from app.services.policy.rewrite_lines.auto import AUTO
from app.validation import DomainValidationError


def _base_commercial_contract(**overrides):
    contract = {
        "vehicles": [
            {
                "vehicle_key": "vehicle-irca-1",
                "year": 2025,
                "make": "Ford",
                "model": "F-450",
                "is_commercial": True,
                "use_class": 35,
                "pleasure_pct": 0,
                "business_pct": 100,
                "normal_radius": 50,
                "max_radius": 150,
                "gvw": 6350,
                "coverages": [
                    {"coverage_code": "tpl", "state": "included", "limit_amount": 2000000},
                    {"coverage_code": "opcf_19", "state": "included", "limit_amount": 72500},
                    {"coverage_code": "opcf_19a", "state": "included", "limit_amount": 75000},
                    {"coverage_code": "opcf_23b", "state": "included"},
                    {"coverage_code": "opcf_25a", "state": "included"},
                    {"coverage_code": "opcf_27b", "state": "included", "limit_amount": 100000},
                    {"coverage_code": "opcf_30", "state": "included"},
                    {"coverage_code": "opcf_40", "state": "included", "deductible": 1000},
                ],
            }
        ],
        "drivers": [],
        "commercial_vehicle_supplement": {
            "nature_of_business": "Electrical contracting",
            "years_in_business": 12,
            "operation_types": ["artisan", "general_contractor", "artisan"],
            "cvor_number": "123456789",
            "cvor_safety_rating": "satisfactory",
            "cvor_violation_rate_pct": 8.5,
            "commodities_hauled": "Electrical supplies and tools",
            "max_cargo_value": 15000,
            "hauling_for_others": False,
            "dangerous_goods": False,
            "artisan_sites_per_day": 4,
            "artisan_pleasure_use": False,
            "snow_removal": False,
            "garaging_locations": "Milton, ON",
            "normal_radius_km": 50,
            "max_radius_km": 150,
            "pct_trips_within_40km": 60,
            "pct_trips_41_to_80km": 30,
            "pct_trips_81_to_160km": 10,
            "pct_trips_over_160km": 0,
            "us_travel": False,
            "pulls_trailers": True,
            "trailer_ownership": "owned",
            "trailer_max_tonnage": 3.5,
            "trailer_beyond_80km": False,
            "trailer_train": False,
            "mounted_equipment": [
                {
                    "description": "Aluminum ladder rack & tool cabinets",
                    "ownership": "owned",
                    "value": 6500,
                    "opcf_30_excluded": True,
                }
            ],
            "permitted_drivers": "employees_only",
            "mvr_checks_performed": True,
            "non_owned_auto_exposure": True,
            "non_owned_auto_details": "Foreman occasionally rents cargo vans.",
            "prior_insurer": "Economical",
            "years_continuously_insured": 10,
            "five_year_loss_summary": "Loss-free",
        },
    }
    contract.update(overrides)
    return contract


def test_commercial_auto_catalogue_adds_irca_endorsements_and_disables_personal_protections():
    personal = get_coverage_catalogue(date(2026, 7, 1), "owned")
    commercial = get_coverage_catalogue(date(2026, 7, 1), "owned", commercial=True)

    assert personal["product"] == "private_passenger_auto"
    assert commercial["product"] == "commercial_auto_irca"

    personal_codes = {row["code"]: row for row in personal["coverages"]}
    commercial_codes = {row["code"]: row for row in commercial["coverages"]}

    assert personal_codes["accident_forgiveness"]["new_draft_selection"]["included"] is True
    assert personal_codes["conviction_protection"]["new_draft_selection"]["included"] is True
    assert commercial_codes["accident_forgiveness"]["new_draft_selection"]["included"] is False
    assert commercial_codes["conviction_protection"]["new_draft_selection"]["included"] is False

    for code in ("opcf_19", "opcf_19a", "opcf_23b", "opcf_25a", "opcf_27b", "opcf_30", "opcf_40"):
        assert code not in personal_codes
        assert code in commercial_codes
        assert commercial_codes[code]["new_draft_selection"]["included"] is False

    assert commercial_codes["opcf_27b"]["limit_presets"] == [50000, 75000, 100000, 250000]
    assert commercial_codes["opcf_40"]["deductible_presets"] == [0, 500, 1000, 1500, 2000, 2500, 5000]


def test_irca_contract_validates_cvs_and_commercial_endorsements():
    validated = validate_auto_contract_input(_base_commercial_contract())
    cvs = validated["commercial_vehicle_supplement"]

    assert cvs["cvor_number"] == "123456789"
    assert cvs["operation_types"] == ["artisan", "general_contractor"]
    assert cvs["max_cargo_value"] == Decimal("15000")
    assert cvs["mounted_equipment"][0]["description"] == "Aluminum ladder rack & tool cabinets"
    assert cvs["mounted_equipment"][0]["opcf_30_excluded"] is True

    with pytest.raises(DomainValidationError):
        validate_auto_contract_input(_base_commercial_contract(commercial_vehicle_supplement=None))

    with pytest.raises(DomainValidationError):
        bad = _base_commercial_contract()
        bad["commercial_vehicle_supplement"]["operation_types"] = ["not_a_valid_type"]
        validate_auto_contract_input(bad)


def test_auto_document_context_and_fields_expose_cvs_and_irca_endorsements():
    validated = validate_auto_contract_input(_base_commercial_contract())
    ctx = AUTO.document_context(validated)

    assert ctx["commercial_vehicle_supplement"]["cvor_number"] == "123456789"
    endorsements = ctx["vehicles"][0]["endorsements_display"]
    assert "OPCF 19 - Limiting the Amount Paid for Loss or Damage - $72,500.00" in endorsements
    assert "OPCF 19A - Valued Automobile(s) - $75,000.00" in endorsements
    assert "OPCF 23B - Standard Mortgage Endorsement (Commercial)" in endorsements
    assert "OPCF 25A - Alteration" in endorsements
    assert "OPCF 27B - Business Operations (Non-Owned Auto) - $100,000.00" in endorsements
    assert "OPCF 30 - Removing Coverage for Attached Machinery" in endorsements
    assert "OPCF 40 - Fire & Theft Deductible - $1,000.00 deductible" in endorsements

    field_paths = {row["path"] for row in AUTO.document_field_definitions(validated)}
    assert "contract.commercial_vehicle_supplement.cvor_number" in field_paths
    assert "contract.commercial_vehicle_supplement.nature_of_business" in field_paths
    assert "contract.commercial_vehicle_supplement.mounted_equipment[].description" in field_paths


def test_renewal_preserves_cvs_while_clearing_application_remarks():
    validated = validate_auto_contract_input(
        _base_commercial_contract(application_remarks={"underwriter_name": "Jane Doe"})
    )
    renewed = AUTO.prepare_renewal(None, validated)

    assert "application_remarks" not in renewed
    assert renewed["commercial_vehicle_supplement"]["cvor_number"] == "123456789"


def test_commercial_coverage_catalogue_endpoint(asgi_client, admin_headers):
    resp = asgi_client.get(
        "/api/policy-rewrite/auto/coverage-catalogue",
        params={"effective_date": "2026-07-01", "ownership": "owned", "commercial": "true"},
        headers=admin_headers,
    )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["product"] == "commercial_auto_irca"
    codes = {row["code"] for row in data["coverages"]}
    assert {"opcf_19", "opcf_19a", "opcf_23b", "opcf_25a", "opcf_27b", "opcf_30", "opcf_40"} <= codes
