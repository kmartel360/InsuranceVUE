"""Backend unit & lifecycle tests for Garage Auto (Ontario OAF 4) coverage form."""

from copy import deepcopy
from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace

import pytest

import models
from app.services.policy import rewrite_lines
from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError
from app.services.policy.rewrite_documents.context import build_field_catalogue
from tests.test_policy_rewrite_auto_quotes import _quote_payload, _rewrite_auto_setup


def garage_contract():
    return {
        "schema_version": 1,
        "application": {
            "new_policy": True,
            "replacing_policy_number": "OLD-GAR-100",
            "language_preferred": "english",
            "from_time": "12:01",
            "from_meridiem": "am",
            "to_time": "12:01 am",
        },
        "locations": [
            {
                "location_id": "loc-a",
                "address1": "100 Service Rd",
                "address2": "Unit 1",
                "city": "Ottawa",
                "province": "ON",
                "postal_code": "K1A 0B1",
                "building": True,
                "lot": True,
            },
            {
                "location_id": "loc-b",
                "address1": "200 Lot Ave",
                "address2": None,
                "city": "Ottawa",
                "province": "ON",
                "postal_code": "K1A 0B2",
                "building": False,
                "lot": True,
            },
        ],
        "business": {
            "business_types": ["repair_garage", "automobile_dealer"],
            "description": "Automotive repair garage and used vehicle sales.",
            "estimated_total_payroll": 450000,
            "full_time_employees": 6,
            "part_time_employees": 2,
        },
        "section_1_liability": {
            "included": True,
            "inclusive_limit": 5000000,
            "bodily_injury_limit": None,
            "bodily_injury_premium": None,
            "property_damage_limit": None,
            "property_damage_premium": None,
            "advance_premium": 3200,
        },
        "section_2_accident_benefits": {
            "standard_benefits_included": True,
            "standard_advance_premium": 450,
            "medical_rehab_attendant_care": {
                "option": "130000",
                "limit": 130000,
                "premium": 120,
                "advance_premium": 120,
            },
            "optional_catastrophic_impairment": {
                "included": True,
                "limit": 1000000,
                "premium": 95,
                "advance_premium": 95,
            },
            "income_replacement": {
                "included": True,
                "weekly_limit": 600,
                "premium": 110,
                "advance_premium": 110,
            },
            "caregiver": {
                "included": True,
                "condition": "an_impairment",
                "limit": 250,
                "premium": 40,
                "advance_premium": 40,
            },
            "housekeeping_home_maintenance": {
                "included": True,
                "condition": "catastrophic_only",
                "limit": 100,
                "premium": 25,
                "advance_premium": 25,
            },
        },
        "section_3_uninsured_auto": {"included": True, "advance_premium": 85},
        "section_4_dcpd": {"included": True, "deductible": 500, "advance_premium": 310},
        "section_5_owned_automobiles": {
            "collision_upset": {"included": True, "deductible": 1000, "advance_premium": 640},
            "rating_basis": "monthly_average",
            "rating_basis_other": None,
            "location_coverages": [
                {
                    "location_id": "loc-a",
                    "subsections_insured": ["5.1.2"],
                    "limit_of_liability": 250000,
                    "deductible": 1000,
                    "advance_premium": 900,
                },
                {
                    "location_id": "loc-b",
                    "subsections_insured": ["5.1.3"],
                    "limit_of_liability": 100000,
                    "deductible": 2500,
                    "advance_premium": 420,
                },
            ],
        },
        "section_6_customers_automobiles": {
            "collision_upset": {
                "included": True,
                "limit_per_automobile": 100000,
                "deductible": 1000,
                "advance_premium": 500,
            },
            "specified_perils_locations": [
                {
                    "location_id": "loc-a",
                    "included": True,
                    "max_customers_automobiles": 15,
                    "limit_any_one_occurrence": 500000,
                    "deductible": 1000,
                    "advance_premium": 750,
                },
                {
                    "location_id": "loc-b",
                    "included": False,
                    "max_customers_automobiles": None,
                    "limit_any_one_occurrence": None,
                    "deductible": None,
                    "advance_premium": None,
                },
            ],
        },
        "endorsements": {
            "oef_71_included": True,
            "oef_77_included": True,
            "oef_77_limit": 250000,
            "oef_77_deductible": 1000,
            "oef_77_advance_premium": 325,
            "oef_81_included": True,
            "oef_81_same_as_section_1": True,
            "oef_81_limit": None,
            "oef_81_advance_premium": 150,
        },
        "lienholder": {
            "name": "Garage Floorplan Finance Ltd.",
            "address": "50 King St W",
            "city": "Toronto",
            "province": "ON",
            "postal_code": "M5H 1J9",
        },
        "premium_summary": {
            "minimum_retained_premium": 500,
            "total_advance_premium": 7795,
        },
        "prior_insurance_history": {
            "cancelled_declined_refused": False,
            "insurer_name": None,
            "policy_number": None,
            "details": None,
        },
        "losses": [
            {
                "id": "loss-1",
                "loss_date": "2024-05-10",
                "bi_amount": 0,
                "pd_amount": 2500,
                "ab_amount": 0,
                "dcpd_amount": 0,
                "ua_amount": 0,
                "coll_owned_amount": 0,
                "coll_customer_amount": 4200,
                "comp_sp_owned_amount": 0,
                "comp_sp_customer_amount": 0,
                "details": "Minor bay backing incident.",
            }
        ],
        "recent_auto_insurance": {
            "insurer": "Prior Carrier Inc.",
            "policy_number": "GAR-998877",
            "expiry_date": "2026-11-01",
        },
        "remarks": [
            {"id": "rem-1", "item_no": "5", "text": "OPCF 77"},
        ],
    }


def _garage_line():
    return SimpleNamespace(
        coverage_type="garage_auto",
        business_segment="commercial",
        is_active=True,
        name="Garage Auto",
    )


def test_garage_auto_adapter_registration_and_commercial_separation():
    assert "garage_auto" in rewrite_lines.registered_keys()
    line = _garage_line()
    adapter = rewrite_lines.adapter_for(line)
    assert adapter.key == "garage_auto"
    assert rewrite_lines.contract_type(line) == "garage_auto"

    # Commercial line with coverage_type=None still resolves to commercial
    commercial_line = SimpleNamespace(
        coverage_type=None,
        business_segment="commercial",
        is_active=True,
        name="Commercial",
    )
    assert rewrite_lines.adapter_for(commercial_line).key == "commercial"


def test_garage_auto_rejects_unknown_location_reference():
    adapter = rewrite_lines.adapter_by_key("garage_auto")
    bad = garage_contract()
    bad["section_5_owned_automobiles"]["location_coverages"][0]["location_id"] = "does-not-exist"
    with pytest.raises(PolicyRewriteQuoteError, match="unknown location"):
        adapter.load_contract(bad)


def test_garage_auto_owns_contract_and_converts_from_commercial():
    from app.services.policy.rewrite_lines import commercial, garage_auto

    # Owns contract resolves garage_auto even if line has another coverage_type
    saved = garage_auto.GARAGE_AUTO.load_contract(garage_contract())
    other_line = SimpleNamespace(
        coverage_type=None, business_segment="commercial", is_active=True, name="Commercial"
    )
    assert rewrite_lines.contract_type(other_line, saved) == "garage_auto"

    # Blank commercial stub is detected accurately
    blank = commercial.CommercialContractModel(commercial_schema_version=1).to_dict()
    assert garage_auto.is_blank_commercial_contract(blank) is True
    non_blank = deepcopy(blank)
    non_blank["operations"]["description"] = "Auto body & mechanical repairs"
    assert garage_auto.is_blank_commercial_contract(non_blank) is False

    # Conversion carries over operations description and locations
    non_blank["locations"] = [
        {
            "location_id": "loc-1",
            "address": {
                "address1": "55 Garage Way",
                "address2": None,
                "city": "London",
                "province": "ON",
                "postal_code": "N6A 1A1",
            },
            "information": {},
            "coverages": {"coverages": {}, "laptop_count": None, "laptop_value": None},
        }
    ]
    converted = garage_auto.default_contract_from_commercial(non_blank)
    assert converted["business"]["description"] == "Auto body & mechanical repairs"
    assert len(converted["locations"]) == 1
    assert converted["locations"][0]["address1"] == "55 Garage Way"
    assert converted["section_5_owned_automobiles"]["location_coverages"][0]["location_id"] == "loc-1"
    assert (
        converted["section_6_customers_automobiles"]["specified_perils_locations"][0]["location_id"]
        == "loc-1"
    )


def test_garage_auto_comparison_and_renewal_copy_resets_premiums():
    line = _garage_line()
    before = rewrite_lines.adapter_for(line).load_contract(garage_contract())
    after = deepcopy(before)
    after["locations"] = list(reversed(after["locations"]))
    assert rewrite_lines.contracts_equal(line, before, after)

    renewed = rewrite_lines.copy_contract_for_renewal(line, before)
    assert renewed["application"]["new_policy"] is False
    assert renewed["section_1_liability"]["advance_premium"] is None
    assert renewed["section_2_accident_benefits"]["standard_advance_premium"] is None
    assert renewed["section_2_accident_benefits"]["income_replacement"]["premium"] is None
    assert renewed["section_5_owned_automobiles"]["location_coverages"][0]["advance_premium"] is None
    assert renewed["section_6_customers_automobiles"]["specified_perils_locations"][0]["advance_premium"] is None
    assert renewed["endorsements"]["oef_77_advance_premium"] is None
    assert renewed["endorsements"]["oef_81_advance_premium"] is None
    assert renewed["endorsements"]["oef_71_included"] is True
    assert renewed["endorsements"]["oef_77_included"] is True
    assert renewed["premium_summary"]["total_advance_premium"] is None
    # Limits and premises carry forward intact
    assert renewed["section_1_liability"]["inclusive_limit"] == 5000000
    assert len(renewed["locations"]) == 2
    assert before["section_1_liability"]["advance_premium"] == 3200


def test_garage_auto_document_context_and_field_catalogue():
    adapter = rewrite_lines.adapter_by_key("garage_auto")
    loaded = adapter.load_contract(garage_contract())
    context = adapter.document_context(loaded)
    assert context["locations"][0]["letter"] == "A"
    assert context["locations"][1]["letter"] == "B"
    assert "100 Service Rd" in context["locations"][0]["address_display"]
    assert context["business"]["business_types_display"] == "Repair Garage, Automobile Dealer"
    assert context["section_5_owned_automobiles"]["location_coverages"][0]["location_letter"] == "A"
    assert context["section_5_owned_automobiles"]["location_coverages"][0]["subsections_display"] == "5.1.2"
    assert "Garage Floorplan Finance Ltd." in context["lienholder"]["display"]
    assert "O.E.F. 71 - Excluding Owned Automobiles" in context["endorsements"]["selected_display"]
    assert "O.E.F. 77 - Liability for Comprehensive Damage to a Customer's Automobile" in context["endorsements"]["selected_display"]
    assert "O.E.F. 81 - Garage Family Protection Endorsement" in context["endorsements"]["selected_display"]

    catalogue = build_field_catalogue(contract_type="garage_auto")
    paths = {field["path"] for field in catalogue["fields"]}
    assert "contract.locations[].letter" in paths
    assert "contract.section_1_liability.inclusive_limit" in paths
    assert "contract.endorsements.oef_71_included" in paths
    assert "contract.endorsements.oef_77_included" in paths
    assert "contract.endorsements.selected_display" in paths
    assert "contract.section_6_customers_automobiles.specified_perils_locations[].location_letter" in paths

    loc_catalogue = build_field_catalogue(contract_type="garage_auto", selection_type="location")
    loc_paths = {field["path"] for field in loc_catalogue["fields"]}
    assert "selected_location.address1" in loc_paths
    assert "selected_location.letter" in loc_paths


def test_garage_auto_quote_create_review_issue_and_lob_catalog(
    compat_asgi_client, db, make_user, admin_headers
):
    account, member, company, line, agreement = _rewrite_auto_setup(db, make_user)

    # Admin can assign coverage_type="garage_auto" on a Line of Business
    lob_update = compat_asgi_client.put(
        f"/api/line-of-business/{line.id}",
        json={
            "name": "Garage Auto",
            "business_segment": "commercial",
            "coverage_type": "garage_auto",
        },
        headers=admin_headers,
    )
    assert lob_update.status_code == 200, lob_update.json
    assert lob_update.json["coverage_type"] == "garage_auto"

    agreement.commission_rate = Decimal("0.15")
    models.UserCommissionAgreement.query.one().user_percentage = Decimal("65")
    db.session.commit()

    start_date = date.today() - timedelta(days=10)
    expiry_date = start_date + timedelta(days=365)

    # Quote options for garage_auto return the Garage Auto LOB, while commercial options exclude it
    garage_opts = compat_asgi_client.get(
        f"/api/accounts/{account.customer_code}/policy-rewrite/quote-options",
        params={"coverage_type": "garage_auto", "start_date": start_date.isoformat()},
        headers=admin_headers,
    )
    assert garage_opts.status_code == 200, garage_opts.json
    assert [row["id"] for row in garage_opts.json["data"]["lines_of_business"]] == [line.id]

    comm_opts = compat_asgi_client.get(
        f"/api/accounts/{account.customer_code}/policy-rewrite/quote-options",
        params={"coverage_type": "commercial", "start_date": start_date.isoformat()},
        headers=admin_headers,
    )
    assert comm_opts.status_code == 200, comm_opts.json
    assert line.id not in [row["id"] for row in comm_opts.json["data"]["lines_of_business"]]

    payload = _quote_payload(member, company, line, agreement)
    payload["start_date"] = start_date.isoformat()
    payload["expiry_date"] = expiry_date.isoformat()
    payload["contract_data"] = garage_contract()

    base = f"/api/accounts/{account.customer_code}/policy-rewrite/quotes"
    created = compat_asgi_client.post(base, json=payload, headers=admin_headers)
    assert created.status_code == 201, created.json
    quote = created.json["data"]
    assert quote["contract_type"] == "garage_auto"
    assert quote["coverage_type"] == "garage_auto"
    assert quote["contract_data"]["section_1_liability"]["inclusive_limit"] == 5000000

    # Review fails when a premises location is missing required address/city
    incomplete = garage_contract()
    incomplete["locations"][0]["city"] = " "
    payload["version"] = quote["version"]
    payload["contract_data"] = incomplete
    updated = compat_asgi_client.put(f"{base}/{quote['id']}", json=payload, headers=admin_headers)
    assert updated.status_code == 200, updated.json
    quote = updated.json["data"]

    blocked = compat_asgi_client.post(
        f"{base}/{quote['id']}/review",
        json={"version": quote["version"]},
        headers=admin_headers,
    )
    assert blocked.status_code == 422, blocked.json
    assert "City" in blocked.json["message"]

    # Complete details -> review -> issue succeeds
    payload["version"] = quote["version"]
    payload["contract_data"] = garage_contract()
    fixed = compat_asgi_client.put(f"{base}/{quote['id']}", json=payload, headers=admin_headers)
    assert fixed.status_code == 200, fixed.json
    quote = fixed.json["data"]

    reviewed = compat_asgi_client.post(
        f"{base}/{quote['id']}/review",
        json={"version": quote["version"]},
        headers=admin_headers,
    )
    assert reviewed.status_code == 200, reviewed.json

    issued = compat_asgi_client.post(
        f"{base}/{quote['id']}/issue",
        json={"version": quote["version"], "financials": None},
        headers=admin_headers,
    )
    assert issued.status_code == 200, issued.json
    assert issued.json["data"]["status"] == "issued"
    assert issued.json["data"]["contract_type"] == "garage_auto"
