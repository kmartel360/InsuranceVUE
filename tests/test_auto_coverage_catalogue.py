from copy import deepcopy
from datetime import date, datetime

from flask import Flask
import pytest

from app.api.auto_policy import auto_policy_bp
from app.api.auto_policy import policies
from app.services.auto_policy.coverage_catalogue import get_coverage_catalogue
from app.api.schemas import RewriteAutoCoverageInputSchema
from app.services.auto_policy.change_doc_service import AutoChangeDocumentService


def _indexed(catalogue, key):
    return {entry["code"]: entry for entry in catalogue[key]}


def test_rewrite_accepts_standalone_opcf48_without_reinterpreting_legacy_notes():
    selection = RewriteAutoCoverageInputSchema().load({
        "coverage_code": "opcf48", "state": "excluded",
    })
    assert selection["coverage_code"] == "opcf48"
    assert selection["state"] == "excluded"
    legacy = '{"opcf48":true,"death_benefit":"20k_10k"}'
    assert RewriteAutoCoverageInputSchema().load({
        "coverage_code": "accident_benefits", "state": "included", "notes": legacy,
    })["notes"] == legacy


@pytest.mark.parametrize(("death", "amounts"), [
    ("25k_10k", "$25,000 / $10,000"), ("50k_20k", "$50,000 / $20,000"),
    ("20k_10k", "$20,000 / $10,000"), ("50k_10k", "$50,000 / $10,000"),
])
def test_catalogue_selections_render_without_losing_new_or_legacy_values(death, amounts):
    import json
    from docx import Document

    doc = Document()
    AutoChangeDocumentService._print_vehicle_coverages(doc, {"coverages": [
        {"coverage_code": "accident_benefits", "notes": json.dumps({
            "death_benefit": death, "opcf48": False,
        })},
        {"coverage_code": "opcf48", "is_waived": False},
        {"coverage_code": "opcf_44", "limit_amount": 3000000},
    ]})
    lines = [paragraph.text.strip() for paragraph in doc.paragraphs]
    assert f"Death Benefit: {amounts}" in lines
    assert [line for line in lines if line.startswith("OPCF 48")] == [
        "OPCF 48 \u2013 Offset Tort Deductibles: Included",
    ]
    assert "OPCF 44 \u2013 Family Protection: $3,000,000" in lines


@pytest.mark.parametrize(("effective_date", "period"), [
    (date(2016, 6, 1), "2016-06"),
    (date(2026, 6, 30), "2016-06"),
    (date(2026, 7, 1), "2026-07"),
    (date(2026, 11, 5), "2026-07"),
])
def test_period_uses_explicit_effective_date(effective_date, period):
    catalogue = get_coverage_catalogue(effective_date)
    assert catalogue["rule_period"]["id"] == period
    assert catalogue["coverage_effective_date"] == effective_date.isoformat()
    assert catalogue["catalogue_version"] == f"on-private-passenger-{period}-v1"
    assert catalogue["schema_version"] == 1


@pytest.mark.parametrize("effective_date", [
    date(2016, 5, 31), datetime(2026, 7, 1), "2026-07-01", None,
])
def test_unsupported_dates_are_explicit_errors(effective_date):
    with pytest.raises(ValueError):
        get_coverage_catalogue(effective_date)


def test_core_defaults_and_exact_presets():
    catalogue = get_coverage_catalogue(date(2026, 7, 1))
    coverages = _indexed(catalogue, "coverages")
    assert len(coverages) == len(catalogue["coverages"]) == 18
    assert coverages["tpl"]["limit_presets"] == [
        200000, 500000, 1000000, 2000000, 3000000, 4000000, 5000000,
    ]
    assert coverages["tpl"]["new_draft_selection"]["limit_amount"] == 2000000
    assert coverages["dcpd"]["new_draft_selection"]["deductible"] == 0
    assert coverages["dcpd"]["required"] is False
    assert coverages["dcpd"]["deductible_presets"] == [0, 500, 1000, 1500, 2000, 2500, 5000]
    for code in ("tpl", "accident_benefits", "uninsured"):
        assert coverages[code]["required"] is True
        assert coverages[code]["new_draft_selection"]["included"] is True
    assert coverages["uninsured"]["limit_presets"] == []


def test_physical_damage_and_opcf49_contract():
    catalogue = get_coverage_catalogue(date(2026, 7, 1))
    coverages = _indexed(catalogue, "coverages")
    for code in ("all_perils", "collision", "comprehensive", "specified_perils"):
        assert coverages[code]["new_draft_selection"]["included"] is False
        assert coverages[code]["new_draft_selection"]["deductible"] == 1000
        assert coverages[code]["deductible_presets"] == [0, 500, 1000, 1500, 2000, 2500, 5000]
    assert catalogue["rules"]["opcf49"] == {
        "trigger": "dcpd_declined",
        "excludes": ["collision", "all_perils", "loss_of_use"],
        "retain_deductibles": True,
        "restore_physical_damage_automatically": False,
    }
    assert catalogue["rules"]["all_perils_excludes"] == [
        "collision", "comprehensive", "specified_perils",
    ]
    assert catalogue["rules"]["mutually_exclusive"] == [["comprehensive", "specified_perils"]]


def test_endorsement_defaults_and_dependencies():
    catalogue = get_coverage_catalogue(date(2026, 7, 1))
    coverages = _indexed(catalogue, "coverages")
    assert coverages["loss_of_use"]["new_draft_selection"]["included"] is False
    assert coverages["loss_of_use"]["new_draft_selection"]["limit_amount"] == 1500
    assert coverages["loss_of_use"]["limit_presets"] == [1000, 1500, 2000, 2500, 3000, 5000]
    assert catalogue["rules"]["loss_of_use"] == {
        "requires_any": ["all_perils", "collision", "comprehensive", "specified_perils"],
        "requires_included": ["dcpd"],
        "default_when_eligible": True,
        "restore_previous_selection": True,
    }
    assert coverages["opcf27"]["new_draft_selection"]["included"] is False
    assert coverages["opcf27"]["new_draft_selection"]["limit_amount"] == 50000
    assert coverages["opcf27"]["limit_presets"] == [50000, 60000, 75000, 100000]
    assert coverages["opcf27"]["deductible_presets"] == []
    assert coverages["opcf_44"]["new_draft_selection"]["included"] is True
    assert coverages["opcf_44"]["new_draft_selection"]["limit_basis"] == "liability"
    assert coverages["opcf_44"]["new_draft_selection"]["limit_amount"] is None
    assert coverages["opcf_43"]["duration_month_presets"] == [24, 36, 48, 60]
    assert catalogue["rules"]["duration_required_when_included"] == ["opcf_43"]
    assert catalogue["rules"]["derived_from_driver_assignments"] == ["opcf_28a"]
    assert catalogue["rules"]["multiple_principal_vehicles_per_driver"] is True
    for code in ("accident_forgiveness", "conviction_protection"):
        assert coverages[code]["new_draft_selection"]["included"] is True
    assert coverages["opcf48"]["new_draft_selection"]["included"] is False


@pytest.mark.parametrize(("ownership", "included"), [
    ("owned", set()), ("leased", {"opcf_5a"}), ("financed", {"opcf_23a"}),
])
def test_ownership_defaults(ownership, included):
    catalogue = get_coverage_catalogue(date(2026, 7, 1), ownership)
    coverages = _indexed(catalogue, "coverages")
    assert {
        code for code in ("opcf_5a", "opcf_23a")
        if coverages[code]["new_draft_selection"]["included"]
    } == included
    assert catalogue["rules"]["ownership_required"] == {
        "leased": ["opcf_5a"], "financed": ["opcf_23a"],
    }


def test_invalid_ownership_does_not_silently_use_owned():
    with pytest.raises(ValueError, match="Ownership"):
        get_coverage_catalogue(date(2026, 7, 1), "unknown")


def test_post_reform_benefit_bundle_and_exact_amounts():
    catalogue = get_coverage_catalogue(date(2026, 7, 1))
    benefits = _indexed(catalogue, "benefits")
    assert len(benefits) == len(catalogue["benefits"]) == 13
    assert {
        code for code, benefit in benefits.items()
        if benefit["new_draft_selection"]["included"]
    } == {
        "medical_rehab", "income_replacement", "non_earner", "death", "funeral",
        "lost_education", "visitors_expenses", "personal_items",
    }
    assert {code for code, benefit in benefits.items() if benefit["required"]} == {"medical_rehab"}
    assert benefits["income_replacement"]["new_draft_selection"]["option_code"] == "400"
    assert [option["amounts"]["weekly_limit"]
            for option in benefits["income_replacement"]["options"]] == [400, 600, 800, 1000]
    assert benefits["death"]["new_draft_selection"]["option_code"] == "25k_10k"
    assert [option["amounts"] for option in benefits["death"]["options"]] == [
        {"spouse_limit": 25000, "each_dependant_limit": 10000},
        {"spouse_limit": 50000, "each_dependant_limit": 20000},
    ]
    assert benefits["funeral"]["new_draft_selection"]["option_code"] == "6000"
    assert benefits["dependant_care"]["options"][0]["amounts"] == {
        "first_dependant_weekly_limit": 75,
        "additional_dependant_weekly_limit": 25, "total_weekly_limit": 150,
    }
    for code in ("caregiver", "housekeeping"):
        assert benefits[code]["new_draft_selection"] == {
            "included": False, "option_code": "catastrophic_only",
        }
        assert [option["condition"] for option in benefits[code]["options"]] == [
            "catastrophic_only", "impairment",
        ]


def test_historical_benefit_bundle_is_not_post_reform_default_bundle():
    benefits = _indexed(get_coverage_catalogue(date(2026, 6, 30)), "benefits")
    for code in (
        "medical_rehab", "income_replacement", "non_earner", "caregiver",
        "housekeeping", "death", "funeral", "lost_education",
        "visitors_expenses", "personal_items",
    ):
        assert benefits[code]["required"] is True
        assert benefits[code]["new_draft_selection"]["included"] is True
    for code in ("caregiver", "housekeeping"):
        assert benefits[code]["new_draft_selection"]["option_code"] == "catastrophic_only"
    for code in ("additional_catastrophic", "dependant_care", "indexation"):
        assert benefits[code]["new_draft_selection"]["included"] is False


@pytest.mark.parametrize("effective_date", [date(2026, 6, 30), date(2026, 7, 1)])
def test_every_default_option_and_rule_reference_exists(effective_date):
    catalogue = get_coverage_catalogue(effective_date)
    coverages = _indexed(catalogue, "coverages")
    for benefit in catalogue["benefits"]:
        codes = [option["code"] for option in benefit["options"]]
        assert len(codes) == len(set(codes))
        assert benefit["new_draft_selection"]["option_code"] in codes
    rules = catalogue["rules"]
    references = (
        rules["all_perils_excludes"] + rules["opcf49"]["excludes"]
        + rules["loss_of_use"]["requires_any"] + rules["loss_of_use"]["requires_included"]
        + rules["duration_required_when_included"] + rules["derived_from_driver_assignments"]
        + [code for pair in rules["mutually_exclusive"] for code in pair]
        + [code for codes in rules["ownership_required"].values() for code in codes]
    )
    assert set(references) <= coverages.keys()


def test_no_shared_mutable_responses_or_implicit_existing_record_migration():
    first = get_coverage_catalogue(date(2026, 7, 1))
    original = deepcopy(first)
    first["coverages"][0]["limit_presets"].clear()
    first["benefits"][0]["options"][0]["amounts"]["catastrophic_limit"] = 0
    first["rules"]["opcf49"]["excludes"].clear()
    first["sources"].clear()
    assert get_coverage_catalogue(date(2026, 7, 1)) == original
    assert original["preservation"] == {
        "apply_defaults_to_existing": False,
        "renewal_copies_recorded_selections": True,
        "unknown_imported_values": "preserve_for_review",
        "missing_extraction_means_declined": False,
        "legacy_death_options": ["20k_10k", "50k_10k"],
        "carrier_availability": "not_determined_by_catalogue",
    }
    assert original["verification"]["computed_medical_upgrade_limits"] is False
    assert "medical_upgrade_combination_limits" in original["verification"]["pending"]


@pytest.fixture
def catalogue_client(monkeypatch):
    # Exercise the real child-blueprint route without creating an app database.
    application = Flask(__name__)
    application.register_blueprint(auto_policy_bp, url_prefix="/api/auto-policy")
    monkeypatch.setattr(policies, "get_current_user", lambda: object())
    return application.test_client()


def test_route_returns_exact_service_contract_without_writes(catalogue_client):
    response = catalogue_client.get(
        "/api/auto-policy/coverage-catalogue?effective_date=2026-07-01&ownership=leased",
    )
    assert response.status_code == 200
    assert response.json == {
        "success": True, "data": get_coverage_catalogue(date(2026, 7, 1), "leased"),
    }


@pytest.mark.parametrize("query", [
    "", "?effective_date=2026-02-30", "?effective_date=20260701",
    "?effective_date=2026-7-01", "?effective_date=2026-07-01T00:00:00",
    "?effective_date=2016-05-31", "?effective_date=2026-07-01&ownership=other",
    "?effective_date=2026-07-01&unexpected=true",
])
def test_route_reports_invalid_input(catalogue_client, query):
    response = catalogue_client.get("/api/auto-policy/coverage-catalogue" + query)
    assert response.status_code == 422
    assert response.json["success"] is False
    assert response.json["error"] == "Validation failed"
    assert response.json["details"]


def test_route_requires_authentication(catalogue_client, monkeypatch):
    monkeypatch.setattr(policies, "get_current_user", lambda: None)
    response = catalogue_client.get("/api/auto-policy/coverage-catalogue?effective_date=2026-07-01")
    assert response.status_code == 401
    assert response.json["success"] is False
