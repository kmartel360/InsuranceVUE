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
    assert {
        "opcf_19",
        "opcf_19a",
        "opcf_21a",
        "opcf_21b",
        "opcf_23b",
        "opcf_25a",
        "opcf_27b",
        "opcf_30",
        "opcf_40",
    } <= codes


def test_fleet_schedule_validation_and_document_summary_rollups():
    vehicles = [
        {
            "vehicle_key": f"fleet-unit-{i}",
            "year": 2024,
            "make": "Ford",
            "model": f"F-{450 + i}",
            "is_commercial": True,
            "gvw": 6500 if i <= 3 else 3500,
            "purchase_price": 80000,
            "coverages": [
                {"coverage_code": "tpl", "state": "included", "limit_amount": 5000000},
                {"coverage_code": "opcf_21b", "state": "included"},
            ],
        }
        for i in range(1, 7)
    ]
    contract = _base_commercial_contract(
        vehicles=vehicles,
        fleet_schedule={
            "endorsement_basis": "opcf_21b_blanket",
            "fleet_rating_applied": True,
            "annual_adjustment_basis": "unit_count",
            "automatic_acquisition_limit": 150000,
            "automatic_acquisition_days": 30,
            "blanket_tpl_limit": 5000000,
            "blanket_all_perils_deductible": 2500,
            "has_written_safety_program": True,
            "driver_abstract_review_frequency": "annual",
            "telematics_or_dashcams": True,
            "telematics_provider": "Geotab",
            "loss_experience": [
                {
                    "policy_year": "2024-2025",
                    "insurer": "Aviva",
                    "power_units": 6,
                    "earned_premium": 48000,
                    "claims_count": 1,
                    "incurred_losses": 12000,
                },
                {
                    "policy_year": "2023-2024",
                    "insurer": "Aviva",
                    "power_units": 5,
                    "earned_premium": 42000,
                    "claims_count": 1,
                    "incurred_losses": 6000,
                },
            ],
        },
    )
    validated = validate_auto_contract_input(contract)
    ctx = AUTO.document_context(validated)

    assert ctx["fleet_schedule"]["endorsement_basis"] == "opcf_21b_blanket"
    assert ctx["fleet_summary"]["total_units"] == 6
    assert ctx["fleet_summary"]["heavy_units_over_4500kg"] == 3
    assert Decimal(ctx["fleet_summary"]["total_scheduled_value"]) == Decimal("480000")
    assert ctx["fleet_summary"]["aggregate_loss_ratio_pct"] == 20.0
    assert "OPCF 21B - Blanket Basis Fleet" in ctx["vehicles"][0]["endorsements_display"]

    field_paths = {row["path"] for row in AUTO.document_field_definitions(validated)}
    assert "contract.fleet_schedule.endorsement_basis" in field_paths
    assert "contract.fleet_summary.aggregate_loss_ratio_pct" in field_paths


def test_csio_cvs_pdf_renderer_and_api_endpoint_generate_flattened_multisheet_pdf(
    asgi_client, db, admin_headers, test_user, tmp_path, monkeypatch
):
    from pypdf import PdfReader
    import models
    from app.services.policy.rewrite_documents.commercial_vehicle_supplement import (
        render_commercial_vehicle_supplement,
    )
    from app.utils.documents.file_storage import FileStorageService
    from tests.factories import make_account, make_branch, make_brokerage

    # 1. Pure-PDF multi-sheet rendering check (6 vehicles -> 2 sheets = 4 pages)
    vehicles = [
        {
            "vehicle_key": f"fleet-{i}",
            "year": 2024,
            "make": "Freightliner",
            "model": f"M2-{i}",
            "is_commercial": True,
            "gvw": 11000,
            "normal_radius": 80,
            "max_radius": 250,
            "coverages": [{"coverage_code": "tpl", "state": "included", "limit_amount": 5000000}],
        }
        for i in range(1, 7)
    ]
    sample_ctx = {
        "data": {
            "policy": {
                "policy_number": "FLT-2026-001",
                "named_insureds_display": "Northwind Fleet Logistics Inc.",
                "account_customer_code": "654321",
                "broker_name": "Jane Broker",
                "brokerage_name": "All-Risks Insurance Brokers Limited",
                "generation_date": "2026-07-01",
            },
            "company": {"name": "Intact Insurance"},
            "addresses": {
                "mailing": {
                    "address1": "100 Industrial Pkwy",
                    "city": "Milton",
                    "province": "ON",
                    "postal_code": "L9T 1A1",
                }
            },
            "contract": {
                "vehicles": vehicles,
                "commercial_vehicle_supplement": {
                    "nature_of_business": "Regional commercial freight delivery",
                    "years_in_business": 14,
                    "year_business_started": 2012,
                    "ibc_industry_code": "4212",
                    "cvor_number": "987654321",
                    "nsc_number": "ON-NSC-4455",
                    "rin_number": "RIN-998877",
                    "operation_types": ["contract_carrier", "wholesale_delivery"],
                    "commodities_hauled": "Palletized building supplies",
                    "pulls_trailers": True,
                    "us_travel": True,
                    "us_destinations": "Buffalo NY, Detroit MI",
                    "us_trips_per_year": 24,
                    "us_max_distance_from_border_km": 120,
                    "filings": [
                        {
                            "auto_no": "ALL",
                            "jurisdiction": "Ontario / NY",
                            "us_dot_number": "USDOT-778899",
                            "docket_number": "MC-112233",
                            "filing_type": "BMC-91X",
                            "filing_name": "Northwind Fleet Logistics Inc.",
                        }
                    ],
                    "liability_assumed_under_contract": True,
                    "needs_opcf_27b": True,
                    "non_owned_vehicles": [
                        {
                            "vehicle_type": "53ft Dry Van Trailers",
                            "avg_count": 3,
                            "avg_value": 45000,
                            "max_count": 5,
                            "most_expensive_value": 65000,
                        }
                    ],
                    "public_transportation": False,
                    "additional_notes": "All drivers hold AZ licences with clean abstracts.",
                },
                "fleet_schedule": {"endorsement_basis": "opcf_21b_blanket"},
                "fleet_summary": {"aggregate_loss_ratio_pct": 18.5},
            },
        }
    }
    pdf_stream = render_commercial_vehicle_supplement(sample_ctx)
    reader = PdfReader(pdf_stream)
    assert len(reader.pages) == 4
    assert not reader.get_fields()
    all_text = "\n".join(page.extract_text() or "" for page in reader.pages)
    assert "FLT-2026-001" in all_text
    assert "Northwind Fleet Logistics Inc." in all_text
    assert "987654321" in all_text
    assert "ON-NSC-4455" in all_text
    assert "RIN-998877" in all_text
    assert "4212" in all_text
    assert "USDOT-778899" in all_text
    assert "Freightliner M2-6" in all_text

    # 2. Live API endpoint persists the generated CVS PDF on a Fleet quote
    monkeypatch.setattr(FileStorageService, "BASE_UPLOAD_DIR", tmp_path)
    brok = make_brokerage(db)
    branch = make_branch(db, brokerage=brok)
    acct = make_account(db, brokerage_id=brok.id, branch_id=branch.id)
    lob = models.LineOfBusiness(
        name="Fleet",
        business_segment="commercial",
        coverage_type="auto",
        is_active=True,
    )
    co = models.InsuranceCompany(name="Fleet Insurer")
    cat = models.DocumentCategory(name="APPLICATION", category_type="client_document", is_active=True)
    db.session.add_all([lob, co, cat])
    db.session.flush()
    ag = models.CommissionCompanyAgreement(
        insurance_company_id=co.id,
        line_of_business_id=lob.id,
        effective_date=date(2026, 1, 1),
        commission_rate=Decimal("0.125"),
    )
    db.session.add(ag)
    db.session.flush()
    quote = models.PolicyRewriteQuote(
        client_customer_code=acct.customer_code,
        line_of_business_id=lob.id,
        insurance_company_id=co.id,
        commission_agreement_id=ag.id,
        brokerage_id=brok.id,
        branch_id=branch.id,
        writing_user_id=test_user.id,
        policy_number="FLT-API-99",
        start_date=date(2026, 6, 1),
        expiry_date=date(2027, 6, 1),
        premium=Decimal("25000.00"),
        commission_basis={
            "company": {"id": co.id, "name": co.name, "rate": "0.125"},
            "line_of_business": {"id": lob.id, "name": lob.name},
        },
        contract_data={
            "vehicles": vehicles[:2],
            "drivers": [],
            "commercial_vehicle_supplement": {"cvor_number": "111222333"},
        },
        status="quote",
    )
    db.session.add(quote)
    db.session.commit()

    resp = asgi_client.post(
        f"/api/accounts/{acct.customer_code}/policy-rewrite/quotes/{quote.id}/commercial-vehicle-supplement",
        headers=admin_headers,
        json={"saved_quote": True, "version": quote.version},
    )
    assert resp.status_code == 201, resp.json()
    doc_data = resp.json()["data"]["document"]
    assert "CSIO_Commercial_Vehicle_Supplement" in doc_data["filename"]
    assert doc_data["policy_rewrite_quote_id"] == quote.id


def test_boat_basic_stub_form_is_seeded_and_supports_boat_lob(db):
    import importlib.util
    from pathlib import Path
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    import models
    from app.services.policy import rewrite_lines

    boat_lob = models.LineOfBusiness(
        name="Boat",
        business_segment="personal",
        coverage_type=None,
        coverage_builder_rewrite_form_id=None,
        is_active=True,
    )
    db.session.add(boat_lob)
    db.session.flush()

    path = Path(__file__).resolve().parents[1] / "migrations/versions/seed_boat_basic_stub_form_001.py"
    spec = importlib.util.spec_from_file_location("seed_boat_basic_stub_form_migration", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    connection = db.session.connection()
    with Operations.context(MigrationContext.configure(connection)):
        module.upgrade()

    db.session.expire_all()
    form = (
        db.session.query(models.CoverageBuilderRewriteForm)
        .filter_by(name="Boat / Watercraft (Basic)")
        .first()
    )
    assert form is not None
    assert form.published_version == 1

    reloaded_lob = db.session.get(models.LineOfBusiness, boat_lob.id)
    assert reloaded_lob.coverage_builder_rewrite_form_id == form.id
    assert rewrite_lines.is_supported(reloaded_lob) is True
    assert rewrite_lines.adapter_for(reloaded_lob).key == "form"
