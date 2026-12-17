from copy import deepcopy
from decimal import Decimal

import pytest

import models
from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError
from app.services.policy.rewrite_lines import commercial
from tests.test_policy_rewrite_auto_quotes import _quote_payload, _rewrite_auto_setup


def test_document_consent_is_gated_without_changing_saved_data():
    contract = {
        "credit_consent": {
            "received": False, "first_name": "Previously entered", "date_of_birth": "1990-04-15",
            "home_address": {"address1": "Example address", "city": "Example"},
        },
    }
    result, definitions = commercial._document_shape(contract)
    assert result["credit_consent"]["first_name"] is None
    assert result["credit_consent"]["home_address_display"] is None
    assert contract["credit_consent"]["first_name"] == "Previously entered"
    assert any(field["path"].endswith("home_address_display") for field in definitions)
    contract["credit_consent"]["received"] = True
    result, _ = commercial._document_shape(contract)
    assert result["credit_consent"]["home_address_display"] == "Example address, Example"


def test_current_insurance_situation_rejects_conflicting_answers():
    from app.validation import DomainValidationError, validate_payload
    with pytest.raises(DomainValidationError, match="one current insurance situation"):
        validate_payload(commercial.CurrentPoliciesModel, {"new_venture": True, "currently_without_insurance": True})
    with pytest.raises(PolicyRewriteQuoteError, match="conflicting saved answers"):
        commercial._document_shape({"customer_information": {"current_policies": {
            "new_venture": True, "other_explanation": True,
        }}})


def _customer_information():
    return {
        "website": {"address": "https://example.test", "reviewed": False},
        "experience": {
            "related_experience": "Ten years in construction",
            "time_under_insured_name": "18 months",
            "operated_under_different_name": True,
            "different_name_details": "Previously Example Services",
        },
        "current_policies": {
            "rows": [
                {"id": "current-1", "policy_type": "Commercial", "broker": "External Broker",
                 "insurer": "External Insurer", "expiry_date": "2027-01-01",
                 "expiring_premium": 1200.25, "target_premium": 1000, "renewal_offered": False},
                {"id": "current-2", "policy_type": None, "broker": None, "insurer": None,
                 "expiry_date": None, "expiring_premium": None, "target_premium": None,
                 "renewal_offered": None},
            ],
            "new_venture": True, "currently_without_insurance": False,
            "other_explanation": False, "other_explanation_details": "Retained hidden explanation",
        },
        "other_policies": {
            "rows": [{"id": "other-1", "policy_type": "Home", "broker": "Another Broker",
                      "insurer": "Another Insurer", "expiry_date": "2027-02-01", "marketing": False}],
        },
        "insurance_history": {
            "cancelled_declined_or_refused": False, "explanation": "Retained explanation",
        },
        "claims": {
            "rows": [{"id": "claim-1", "loss_date": "2024-02-29", "loss_type": "Water",
                      "description": "Water damage", "amount_paid": 0, "status": "open",
                      "reserve": 5000.50}],
            "new_venture": True, "no_losses": True, "additional_notes": "Additional loss context",
        },
        "lease_agreements": {"is_tenant": None, "lease_reviewed": None},
        "mortgagees": {"rows": []},
        "loss_payees": {
            "rows": [
                {"id": "payee-one", "name_address": "Example Finance\n12 Example Road", "interest": "Equipment lender"},
                {"id": "payee-two", "name_address": "Example Leasing\n24 Example Road", "interest": None},
            ],
        },
        "additional_insureds": {"rows": []},
    }


def _other_liability_policies():
    return {
        "auto_insurance": {
            "included": True, "insurer": "Other Auto Insurer", "policy_number": "AUTO-001",
            "effective_date": "2026-03-01", "expiry_date": "2027-03-01",
            "options": {"all_owned_automobiles": True, "leased_automobiles": False},
            "coverages": {
                "combined_liability": {"deductible": 0, "limit": 2000000},
                "bodily_injury_per_person": {"limit": 500000},
                "bodily_injury_per_accident": {"limit": 2000000},
                "property_damage": {"deductible": 500, "limit": 1000000},
            },
        },
        "excess_insurance": {
            "included": True, "insurer": "Other Excess Insurer", "policy_number": "EXCESS-001",
            "effective_date": "2026-05-01", "expiry_date": "2027-05-01",
            "coverages": {
                "each_occurrence": {"deductible": 1000, "limit": 5000000},
                "aggregate": {"deductible": None, "limit": 10000000},
            },
        },
    }


def _coverage_information():
    def profit():
        return {
            "indemnity_months": 18, "ordinary_payroll": True, "payroll_days": 90,
            "off_premises": {"included": True, "limit": 50000},
            "recipient_properties": {"included": False, "limit": 25000},
            "contributing_properties": {"included": True, "limit": 25000},
        }
    return {
        "non_location_coverages": {
            "business_interruption": {
                "basis": "specified_limit",
                "actual_loss_sustained": profit(),
                "specified_limit": {
                    **profit(), "limit": 500000, "payroll_90_limit": 100000,
                    "payroll_180_limit": 200000,
                },
                "gross_rent": {"included": True, "limit": 30000},
                "extra_expense": {"included": False, "limit": 10000},
                "other": {"included": True, "description": "Additional protection", "co_insurance": "80%", "limit": 5000},
            },
            "equipment_breakdown": {
                "included": True, "deductible": 0, "limit": 1000000,
                "production_machinery": True, "consequential_loss": False,
                "spoilage_limit": 25000, "temperature_rise_alarms": False,
                "alarms_monitored": None, "backup_power": True,
                "business_interruption_follows_forms": True,
            },
            "multi_peril": {
                "contractors_equipment": {"included": True, "deductible": 0, "limit": 25000},
                "equipment_replacement_cost": {"included": False},
                "rented_borrowed_equipment": {"included": True, "limit": 5000.25},
                "tools_over_1000": {"included": False, "deductible": 1000, "limit": 10000},
                "installation_floater": {"included": True, "deductible": None, "limit": 100000},
            },
            "crime": {
                "comprehensive_3d": {"included": True},
                "form_a": {"included": True},
                "form_b": {"included": False},
                "social_engineering": {"included": False, "deductible": 500, "limit": 10000},
            },
        },
        "liability": {
            **_other_liability_policies(),
            "description_of_operations": "Contracting operations",
            "commercial_liability_type": ["claims_made", "occurrence"],
            "deductible_basis": None,
            "tenants_legal_liability_sqft": None,
            "hold_harmless_in_favour_of": None,
            "waiver_in_favour_of": None,
            "options": {"crane_hoist": False, "notice_30_days": True, "notice_60_days": False},
            "coverages": {
                "general_aggregate": {"deductible": None, "limit": 5000000},
                "personal_injury": {"included": False, "deductible": 0, "limit": 2000000},
            },
            "crane_jobs_per_year": "Approximately 12",
            "crane_max_limit": "250,000",
            "crane_average_amount": "100,000",
            "crane_required_limit": "500,000",
            "umbrella_cgl_noa_limit": None,
            "umbrella_owned_auto_tpl_limit": None,
            "umbrella_other_policies": None,
        },
    }


def _operations():
    return {
        "description": "Building contractor", "other_business_operations": False,
        "other_business_details": "Retained secondary operations",
        "revenue_rows": [
            {"id": "operation-one", "description": "Renovations", "estimated_gross_revenue": "Approx. $250,000"},
            {"id": "operation-two", "description": "Repairs", "estimated_gross_revenue": "25%"},
        ],
        "subcontractors_hired": ["yes"], "subcontractor_annual_gross_revenue": "50,000",
        "subcontractor_insurance_required": ["yes"], "subcontractor_minimum_limit": "$2 million",
        "subcontractor_work": "Electrical",
        "employees": {
            "full_time": None,
            "part_time": None,
            "annual_payroll": None,
            "wsib_covered": None,
            "wsib_not_covered_details": None,
        },
        "high_hazards": {"airport": True, "welding": False},
        "hazards_by_others": ["no"], "hazards_by_others_details": "Retained hazard details",
        "registered_designer": False, "registered_code_agent": None,
        "xcu_exposure": False, "xcu_details": "Retained XCU details",
        "usa_operations": True, "usa_details": "Trade shows", "usa_revenue_percent": "Approx. 10%",
        "foreign_operations": "Occasional work", "foreign_details": "Europe",
        "foreign_revenue_percent": "5%",
        "professional_liability": {"covered_elsewhere": True, "seeking_coverage": True, "without_coverage": False},
        "annual_gross_revenue": "$300,000", "canada_revenue": "85%",
        "usa_revenue": "10%", "foreign_revenue": "5%",
    }


def _locations():
    return [
        {
            "location_id": "building-one",
            "address": {"address1": "12 First Street", "city": "Ottawa", "province": "ON"},
            "information": {
                "broker_visited": True, "visit_areas": ["inside", "outside"],
                "visit_date": "2024-02-29", "broker_assessment": "very_good",
                "operational_on_effective_date": False,
                "not_operational_explanation": "Opening next month",
                "roof_update_year": "2022", "electrical_update_details": "partial",
                "portable_extinguishers": False, "sprinkler_design": "Previous occupancy",
                "occupied_as": "Workshop", "front_occupancy": "Offices",
                "renovations_planned": True, "renovation_start_date": "2026-12-01",
                "renovation_completion_date": "2027-01-15",
                "renovation_performer": "contractor", "contractor_cgl": False,
            },
            "coverages": {
                "coverages": {
                    "building": {"included": True, "deductible": 0, "co_insurance": "90%", "limit": 500000},
                    "sign_floater": {"included": False, "limit": 2500},
                },
                "laptop_count": 3, "laptop_value": 4500.50,
            },
        },
        {
            "location_id": "building-two", "address": {"address1": "44 Second Road"},
            "information": {"occupied_as": "Warehouse", "broker_visited": False},
            "coverages": {"coverages": {"building": {"included": True, "limit": 900000}}},
        },
    ]


def _setup(db, make_user):
    account, member, company, line, agreement = _rewrite_auto_setup(db, make_user)
    line.name = "Commercial core"
    line.coverage_type = None
    line.business_segment = "commercial"
    account.address1 = "10 Original Road"
    db.session.add(models.PersonalInfo(
        user_id=account.writing_user_id, first_name="Assigned", last_name="Broker",
        phone="613-555-0101",
    ))
    db.session.commit()
    payload = _quote_payload(
        member, company, line, agreement,
        contract_type="commercial",
        contract_data={
            "commercial_schema_version": 1,
            **_coverage_information(),
            "locations": _locations(),
            "customer_information": _customer_information(),
            "operations": _operations(),
            "postal_address": {"address1": "Untrusted submitted address"},
            "broker_declaration": {
                "applicant_since": "2021-03",
                "new_business_to_office": False,
                "recommend_risk": None,
            },
            "credit_consent": {
                "received": True, "first_name": "Example", "last_name": "Insured",
                "date_of_birth": "1980-02-29", "phone": "613-555-0102",
                "home_address": {"address1": "20 Home Street"},
            },
        },
    )
    return account, line, agreement, payload


@pytest.mark.parametrize("month", ["2021-00", "2021-13", "03 2021", "2021-03-01"])
def test_commercial_declaration_requires_month_and_year_only(month):
    with pytest.raises(PolicyRewriteQuoteError, match="applicant_since"):
        commercial._load({
            "commercial_schema_version": 1,
            "broker_declaration": {"applicant_since": month},
        })


@pytest.mark.parametrize(("path", "value"), [
    (("current_policies", "rows", 0, "expiry_date"), "2026-02-30"),
    (("current_policies", "rows", 1, "id"), "current-1"),
    (("claims", "rows", 0, "status"), "pending"),
    (("claims", "rows", 0, "reserve"), -1),
    (("loss_payees", "rows", 1, "id"), "payee-one"),
])
def test_commercial_customer_information_rejects_invalid_row_data(path, value):
    details = _customer_information()
    target = details
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    with pytest.raises(PolicyRewriteQuoteError, match="customer_information"):
        commercial._load({"commercial_schema_version": 1, "customer_information": details})


def test_commercial_customer_information_supports_old_contracts_without_mutation():
    contract = {"commercial_schema_version": 1}
    loaded = commercial._load(contract)
    assert loaded["customer_information"]["website"]["reviewed"] is None
    assert loaded["customer_information"]["current_policies"]["rows"] == []
    assert loaded["customer_information"]["loss_payees"]["rows"] == []
    assert loaded["non_location_coverages"] == {"multi_peril": {}, "crime": {}}
    assert loaded["liability"]["commercial_liability_type"] == []
    assert loaded["liability"]["coverages"] == {}
    assert loaded["locations"] == []
    assert loaded["operations"]["other_business_operations"] is None
    assert loaded["operations"]["revenue_rows"] == [
        {"id": "initial-operation", "description": None, "estimated_gross_revenue": None},
    ]
    assert contract == {"commercial_schema_version": 1}


def test_commercial_loss_payees_allow_blank_answers_and_older_customer_information():
    details = _customer_information()
    del details["loss_payees"]
    loaded = commercial._load({"commercial_schema_version": 1, "customer_information": details})
    assert loaded["customer_information"]["loss_payees"]["rows"] == []
    assert "loss_payees" not in details
    details["loss_payees"] = {"rows": [{"id": "blank-payee"}]}
    loaded = commercial._load({"commercial_schema_version": 1, "customer_information": details})
    assert loaded["customer_information"]["loss_payees"]["rows"] == [
        {"id": "blank-payee", "name_address": None, "interest": None},
    ]


def test_other_liability_policies_are_optional_retained_and_available_to_documents():
    raw = {"commercial_schema_version": 1, "liability": _other_liability_policies()}
    raw["liability"]["auto_insurance"]["included"] = False
    before = deepcopy(raw)
    loaded = commercial._load(raw)
    assert raw == before
    assert loaded["liability"]["auto_insurance"] == before["liability"]["auto_insurance"]
    context, definitions = commercial._document_shape(loaded)
    assert context["liability"]["excess_insurance"]["policy_number"] == "EXCESS-001"
    fields = {field["path"]: field["type"] for field in definitions}
    assert fields["contract.liability.auto_insurance.effective_date"] == "date"
    assert fields["contract.liability.excess_insurance.coverages.aggregate.limit"] == "currency"
    old = commercial._load({"commercial_schema_version": 1})
    assert old["liability"]["auto_insurance"]["included"] is False
    assert old["liability"]["excess_insurance"]["policy_number"] is None


@pytest.mark.parametrize(("kind", "changes"), [
    ("auto_insurance", {"effective_date": "2026-02-30"}),
    ("auto_insurance", {"options": {"unknown_option": True}}),
    ("auto_insurance", {"coverages": {"aggregate": {"limit": 1}}}),
    ("excess_insurance", {"coverages": {"each_occurrence": {"deductible": -1}}}),
    ("excess_insurance", {"coverages": {"aggregate": {"limit": float("inf")}}}),
])
def test_other_liability_policies_reject_invalid_answers(kind, changes):
    with pytest.raises(PolicyRewriteQuoteError, match=kind):
        commercial._load({"commercial_schema_version": 1, "liability": {kind: changes}})


@pytest.mark.parametrize("changes", [
    {"non_location_coverages": {"crime": {"unknown_coverage": {"included": True}}}},
    {"non_location_coverages": {"multi_peril": {"contractors_equipment": {"limit": -1}}}},
    {"non_location_coverages": {"crime": {"social_engineering": {"deductible": float("inf")}}}},
    {"liability": {"options": {"unknown_option": True}}},
    {"liability": {"commercial_liability_type": ["claims_made", "claims_made"]}},
    {"liability": {"commercial_liability_type": ["invalid"]}},
])
def test_commercial_coverage_information_rejects_invalid_answers(changes):
    with pytest.raises(PolicyRewriteQuoteError, match="Invalid commercial contract"):
        commercial._load({"commercial_schema_version": 1, **changes})


@pytest.mark.parametrize(("section", "changes"), [
    ("business_interruption", {"basis": ["actual_loss_sustained", "specified_limit"]}),
    ("business_interruption", {"basis": "both"}),
    ("business_interruption", {"specified_limit": {"indemnity_months": [12, 18]}}),
    ("business_interruption", {"specified_limit": {"indemnity_months": 36}}),
    ("business_interruption", {"specified_limit": {"payroll_days": 365}}),
    ("business_interruption", {"specified_limit": {"limit": -1}}),
    ("business_interruption", {"other": {"limit": float("inf")}}),
    ("equipment_breakdown", {"spoilage_limit": -1}),
    ("equipment_breakdown", {"limit": float("nan")}),
    ("equipment_breakdown", {"temperature_rise_alarms": "unknown"}),
])
def test_image_coverage_answers_reject_invalid_choices_and_amounts(section, changes):
    with pytest.raises(PolicyRewriteQuoteError, match=section):
        commercial._load({
            "commercial_schema_version": 1,
            "non_location_coverages": {section: changes},
        })


@pytest.mark.parametrize("locations", [
    [{"location_id": "duplicate"}, {"location_id": "duplicate"}],
    [{"location_id": "one", "information": {"unknown_field": "value"}}],
    [{"location_id": "one", "information": {"visit_date": "2026-02-30"}}],
    [{"location_id": "one", "information": {"visit_areas": ["inside", "inside"]}}],
    [{"location_id": "one", "information": {"renovation_performer": "other"}}],
    [{"location_id": "one", "coverages": {"laptop_count": 1.5}}],
    [{"location_id": "one", "coverages": {"coverages": {"building": {"limit": -1}}}}],
])
def test_commercial_locations_reject_invalid_identity_and_answers(locations):
    with pytest.raises(PolicyRewriteQuoteError, match="locations"):
        commercial._load({"commercial_schema_version": 1, "locations": locations})


@pytest.mark.parametrize("changes", [
    {"revenue_rows": []},
    {"revenue_rows": [{"id": "same"}, {"id": "same"}]},
    {"revenue_rows": [{"id": str(index)} for index in range(11)]},
    {"subcontractors_hired": ["yes", "yes"]},
    {"subcontractors_hired": ["yes", "no"]},
    {"hazards_by_others": ["maybe"]},
    {"high_hazards": {"unknown_hazard": True}},
    {"foreign_operations": True},
])
def test_commercial_operations_reject_invalid_rows_and_answers(changes):
    with pytest.raises(PolicyRewriteQuoteError, match="operations"):
        commercial._load({"commercial_schema_version": 1, "operations": changes})


def test_commercial_core_uses_assigned_broker_and_preserves_information_through_lifecycle(
    compat_asgi_client, db, make_user, admin_headers, auth_headers,
):
    account, line, agreement, payload = _setup(db, make_user)
    client = compat_asgi_client
    base = f"/api/accounts/{account.customer_code}/policy-rewrite/quotes"
    options = client.get(
        base.rsplit("/", 1)[0] + "/quote-options",
        query_string={"coverage_type": "commercial", "start_date": payload["start_date"]},
        headers=admin_headers,
    )
    assert options.status_code == 200, options.json
    assert options.json["data"]["lines_of_business"] == [{"id": line.id, "name": line.name}]
    broker = options.json["data"]["broker_information"]
    assert broker["broker_name"] == "Assigned Broker"
    assert broker["broker_phone"] == "613-555-0101"
    assert broker["branch_name"] == db.session.get(models.Branch, account.branch_id).name

    created = client.post(base, json=payload, headers=admin_headers)
    assert created.status_code == 201, created.json
    quote = created.json["data"]
    assert quote["contract_type"] == "commercial"
    assert quote["broker_information"] == broker
    assert quote["contract_data"]["postal_address"]["address1"] == "10 Original Road"
    assert quote["contract_data"]["broker_declaration"]["new_business_to_office"] is False
    assert quote["contract_data"]["credit_consent"]["date_of_birth"] == "1980-02-29"
    assert quote["contract_data"]["customer_information"] == _customer_information()
    assert quote["contract_data"]["operations"] == _operations()
    for key, value in _coverage_information().items():
        assert quote["contract_data"][key] == value
    locations = quote["contract_data"]["locations"]
    assert [location["location_id"] for location in locations] == ["building-one", "building-two"]
    assert locations[0]["information"]["visit_date"] == "2024-02-29"
    assert locations[0]["information"]["contractor_cgl"] is False
    assert locations[0]["coverages"] == _locations()[0]["coverages"]
    assert locations[1]["coverages"]["coverages"]["building"]["limit"] == 900000
    path = f"{base}/{quote['id']}"

    # Optional commercial answers do not become universal issue requirements.
    for contract in (
        {"commercial_schema_version": 1},
        quote["contract_data"],
    ):
        updated = client.put(
            path, json={**payload, "contract_data": contract, "version": quote["version"]},
            headers=admin_headers,
        )
        assert updated.status_code == 200, updated.json
        quote = updated.json["data"]
    assert quote["contract_data"]["broker_declaration"] == payload["contract_data"]["broker_declaration"]
    assert client.post(path + "/review", json={"version": quote["version"]}, headers=admin_headers).status_code == 200
    issued = client.post(
        path + "/issue", json={"version": quote["version"], "financials": None},
        headers=admin_headers,
    )
    assert issued.status_code == 200, issued.json
    quote = issued.json["data"]
    current = client.get(path + "/changes", headers=admin_headers).json["data"]
    issued_contract = deepcopy(current["latest_contract"]["contract_data"])

    account.address1 = "99 Changed Account Road"
    db.session.commit()
    current = client.get(path + "/changes", headers=admin_headers).json["data"]
    assert current["latest_contract"]["contract_data"] == issued_contract

    corrected = deepcopy(issued_contract)
    corrected["credit_consent"]["phone"] = "613-555-0103"
    corrected["customer_information"]["website"]["address"] = "https://corrected.example.test"
    corrected["customer_information"]["loss_payees"]["rows"][0]["interest"] = "Corrected lender interest"
    corrected["non_location_coverages"]["crime"]["social_engineering"]["limit"] = 15000
    corrected["non_location_coverages"]["equipment_breakdown"]["backup_power"] = False
    corrected["locations"][0]["information"]["roof_update_year"] = "2023"
    corrected["operations"]["description"] = "Corrected contractor description"
    denied = client.put(path + "/assets", json={
        "version": quote["version"], "contract_data": corrected,
    }, headers=auth_headers)
    assert denied.status_code == 403
    saved = client.put(path + "/assets", json={
        "version": quote["version"], "contract_data": corrected,
    }, headers=admin_headers)
    assert saved.status_code == 200, saved.json
    stale = client.put(path + "/assets", json={
        "version": quote["version"], "contract_data": corrected,
    }, headers=admin_headers)
    assert stale.status_code == 409, stale.json
    assert models.PolicyRewriteTransaction.query.filter_by(quote_id=quote["id"]).count() == 1
    current = client.get(path + "/changes", headers=admin_headers).json["data"]
    assert current["latest_contract"]["contract_data"]["credit_consent"]["phone"] == "613-555-0103"
    assert current["latest_contract"]["contract_data"]["customer_information"]["loss_payees"] == corrected["customer_information"]["loss_payees"]

    started = client.post(path + "/changes", json={
        "version": current["version"], "effective_at": "2027-01-01T00:01",
    }, headers=admin_headers)
    assert started.status_code == 201, started.json
    change = started.json["data"]
    snapshot = change["change"]["contract_snapshot"]
    change_contract = deepcopy(snapshot["contract_data"])
    change_contract["broker_declaration"]["applicant_since"] = "2020-05"
    change_contract["customer_information"]["claims"]["rows"][0]["status"] = "closed"
    change_contract["liability"]["coverages"]["general_aggregate"]["limit"] = 6000000
    change_contract["non_location_coverages"]["business_interruption"]["basis"] = "actual_loss_sustained"
    change_contract["operations"]["revenue_rows"].pop(0)
    change_contract["operations"]["revenue_rows"].append({
        "id": "operation-three", "description": "Maintenance", "estimated_gross_revenue": "50,000",
    })
    change_contract["locations"][0]["coverages"]["coverages"]["building"]["included"] = False
    removed_location = change_contract["locations"].pop()
    assert removed_location["location_id"] == "building-two"
    change_contract["locations"].append({"location_id": "building-three", "address": {"address1": "78 Third Avenue"}})
    change_path = f"{path}/changes/{change['change']['id']}"
    edited = client.put(change_path, json={
        "version": change["version"], "effective_at": change["change"]["effective_at"],
        "named_insured_ids": payload["named_insured_ids"],
        "contract_data": change_contract, "policy_information": snapshot["policy_information"],
        "premium": None,
    }, headers=admin_headers)
    assert edited.status_code == 200, edited.json
    change_contract = edited.json["data"]["change"]["contract_snapshot"]["contract_data"]
    version = edited.json["data"]["version"]
    assert client.post(change_path + "/review", json={"version": version}, headers=admin_headers).status_code == 200
    changed = client.post(change_path + "/issue", json={
        "version": version, "financials": None,
    }, headers=admin_headers)
    assert changed.status_code == 200, changed.json

    agreement.transaction_types = "NBS,RWL"
    db.session.add_all([
        models.BrokerageBranchAgreement(
            brokerage_id=account.brokerage_id, branch_id=account.branch_id,
            transaction_type="RWL", brokerage_percentage=Decimal("10"),
        ),
        models.UserCommissionAgreement(
            branch_id=account.branch_id, user_id=account.writing_user_id,
            transaction_type="RWL", user_percentage=Decimal("60"),
        ),
    ])
    db.session.commit()
    version = client.get(path, headers=admin_headers).json["data"]["version"]
    renewed = client.post(path + "/renewals", json={
        "version": version, "commission_agreement_id": agreement.id,
        "expiry_date": "2028-12-01", "premium": 1000,
    }, headers=admin_headers)
    assert renewed.status_code == 201, renewed.json
    renewal = renewed.json["data"]["renewal"]
    assert renewal["contract_type"] == "commercial"
    assert renewal["contract_data"]["broker_declaration"]["applicant_since"] == "2020-05"
    assert renewal["contract_data"]["credit_consent"]["phone"] == "613-555-0103"
    expected_customer = deepcopy(change_contract["customer_information"])
    expected_customer["current_policies"]["new_venture"] = False
    expected_customer["claims"]["new_venture"] = False
    assert renewal["contract_data"]["broker_declaration"]["new_business_to_office"] is False
    assert renewal["contract_data"]["customer_information"] == expected_customer
    assert renewal["contract_data"]["customer_information"]["website"]["address"] == "https://corrected.example.test"
    assert renewal["contract_data"]["customer_information"]["claims"]["rows"][0]["reserve"] == 5000.50
    for key in ("non_location_coverages", "liability"):
        assert renewal["contract_data"][key] == change_contract[key]
    assert renewal["contract_data"]["non_location_coverages"]["crime"]["social_engineering"] == {
        "included": False, "deductible": 500, "limit": 15000,
    }
    assert renewal["contract_data"]["liability"]["coverages"]["general_aggregate"]["limit"] == 6000000
    interruption = renewal["contract_data"]["non_location_coverages"]["business_interruption"]
    assert interruption["basis"] == "actual_loss_sustained"
    assert interruption["specified_limit"]["limit"] == 500000
    assert interruption["specified_limit"]["payroll_180_limit"] == 200000
    assert renewal["contract_data"]["non_location_coverages"]["equipment_breakdown"]["backup_power"] is False
    assert renewal["contract_data"]["locations"] == change_contract["locations"]
    assert renewal["contract_data"]["operations"] == change_contract["operations"]
    assert renewal["contract_data"]["operations"]["description"] == "Corrected contractor description"
    assert [row["id"] for row in renewal["contract_data"]["operations"]["revenue_rows"]] == [
        "operation-two", "operation-three",
    ]
    renewed_locations = renewal["contract_data"]["locations"]
    assert [location["location_id"] for location in renewed_locations] == ["building-one", "building-three"]
    assert renewed_locations[0]["information"]["roof_update_year"] == "2023"
    assert renewed_locations[0]["coverages"]["coverages"]["building"] == {
        "included": False, "deductible": 0, "co_insurance": "90%", "limit": 500000,
    }
    assert renewed_locations[1]["coverages"]["coverages"] == {}
    assert account.address1 == "99 Changed Account Road"


def test_commercial_override_cannot_convert_existing_quotes_or_target_auto(
    compat_asgi_client, db, make_user, admin_headers,
):
    account, line, agreement, payload = _setup(db, make_user)
    client = compat_asgi_client
    base = f"/api/accounts/{account.customer_code}/policy-rewrite/quotes"
    line.coverage_type = "auto"
    line.business_segment = "personal"
    db.session.commit()
    rejected = client.post(base, json=payload, headers=admin_headers)
    assert rejected.status_code == 422, rejected.json
    assert models.PolicyRewriteQuote.query.count() == 0

    auto_payload = _quote_payload(
        models.AccountMember.query.one(), models.InsuranceCompany.query.one(), line, agreement,
    )
    created = client.post(base, json=auto_payload, headers=admin_headers)
    assert created.status_code == 201, created.json
    quote = created.json["data"]
    rejected = client.put(f"{base}/{quote['id']}", json={
        **payload, "version": quote["version"],
    }, headers=admin_headers)
    assert rejected.status_code == 409, rejected.json
    assert client.get(f"{base}/{quote['id']}", headers=admin_headers).json["data"]["contract_type"] == "auto"


def test_commercial_and_existing_builder_form_quotes_remain_separate_on_the_same_line(
    compat_asgi_client, db, make_user, admin_headers,
):
    from tests.test_coverage_builder_rewrite_forms import (
        _create_form, _placement, _publish_component, _publish_form, _publish_page,
    )

    account, line, _, payload = _setup(db, make_user)
    client = compat_asgi_client
    component = _publish_component(client, admin_headers, "Existing commercial details")
    page = _publish_page(client, admin_headers, [component], name="Existing commercial page")
    form = _create_form(client, admin_headers, [_placement(page, "details")])
    published = _publish_form(client, admin_headers, form)
    assert published.status_code == 200, published.json
    line.coverage_builder_rewrite_form_id = form["id"]
    db.session.commit()
    base = f"/api/accounts/{account.customer_code}/policy-rewrite/quotes"

    form_payload = {key: value for key, value in payload.items() if key != "contract_type"}
    form_payload["contract_data"] = {"policy_answers": {}, "locations": []}
    old = client.post(base, json=form_payload, headers=admin_headers)
    assert old.status_code == 201, old.json
    old_quote = old.json["data"]
    before = deepcopy(old_quote["contract_data"])
    coded = client.post(base, json=payload, headers=admin_headers)
    assert coded.status_code == 201, coded.json
    assert coded.json["data"]["contract_type"] == "commercial"
    assert old_quote["contract_type"] == "form"
    assert client.get(f"{base}/{old_quote['id']}", headers=admin_headers).json["data"]["contract_data"] == before
    rejected = client.put(f"{base}/{old_quote['id']}", json={
        **payload, "version": old_quote["version"],
    }, headers=admin_headers)
    assert rejected.status_code == 409, rejected.json
    updated = client.put(f"{base}/{old_quote['id']}", json={
        **form_payload, "version": old_quote["version"], "notes": "Still a builder-form quote",
    }, headers=admin_headers)
    assert updated.status_code == 200, updated.json
    assert updated.json["data"]["contract_type"] == "form"
    assert updated.json["data"]["contract_data"] == before


def test_commercial_location_information_accepts_step1_options_and_fields():
    from app.services.policy.rewrite_lines import commercial

    loaded = commercial._load(
        {
            "commercial_schema_version": 1,
            "locations": [
                {
                    "location_id": "loc-1",
                    "information": {
                        "broker_assessment": "poor",
                        "stories": "2",
                        "year_built": "1998",
                        "total_building_square_feet": "12000",
                        "exterior_walls": "Poured Concrete",
                        "floors": 'Heavy Beam or "Mill"',
                        "basement": "HCB – Hollow concrete block",
                        "roof_construction": "Steel Deck",
                        "roof_covering": "Tar and gravel",
                        "updates_none_known": True,
                        "roof_update_details": "complete",
                        "electrical_system": "Breakers & Fuses",
                        "plumbing": "Plastic (PVC or CPVC)",
                        "primary_heating": "Roof mounted HVAC",
                        "heating_fuel": "Natural Gas",
                        "hydrant_distance": "Within 150m",
                        "fire_hall_distance": "Within 5k",
                        "extinguishing_agent": "Dry Chemical",
                        "sprinkler_system": True,
                        "sprinkler_coverage_percent": "100",
                        "fire_alarm_type": "Central Station",
                        "burglar_alarm_type": "Other (Describe)",
                        "burglar_alarm_other": "Monitored motion beams",
                        "safe_type": "Burglary",
                        "safe_class_rating": "Class 2",
                        "other_protection": "Doors – deadbolt; Surveillance cameras",
                        "exposures_clear_all_directions": True,
                        "exposures_unknown": False,
                    },
                }
            ],
        }
    )
    info = loaded["locations"][0]["information"]
    assert info["broker_assessment"] == "poor"
    assert info["stories"] == "2"
    assert info["year_built"] == "1998"
    assert info["total_building_square_feet"] == "12000"
    assert info["updates_none_known"] is True
    assert info["sprinkler_coverage_percent"] == "100"
    assert info["burglar_alarm_other"] == "Monitored motion beams"
    assert info["exposures_clear_all_directions"] is True

    _ctx, defs = commercial._document_shape(loaded)
    paths = {item["path"] for item in defs}
    for expected in (
        "contract.locations[].information.stories",
        "contract.locations[].information.year_built",
        "contract.locations[].information.total_building_square_feet",
        "contract.locations[].information.updates_none_known",
        "contract.locations[].information.sprinkler_coverage_percent",
        "contract.locations[].information.burglar_alarm_other",
        "contract.locations[].information.exposures_clear_all_directions",
        "contract.locations[].information.exposures_unknown",
    ):
        assert expected in paths


def test_commercial_contract_accepts_step2_contractors_application_fields():
    from app.services.policy.rewrite_lines import commercial

    loaded = commercial._load(
        {
            "commercial_schema_version": 1,
            "broker_declaration": {
                "applicant_since": "2022-03",
                "new_business_to_office": True,
                "recommend_risk": True,
            },
            "credit_consent": {
                "received": True,
                "first_name": "Alex",
                "last_name": "Builder",
                "prior_address": "10 Old Rd, Ottawa, ON K1A 0A1",
            },
            "customer_information": {
                "lease_agreements": {"is_tenant": True, "lease_reviewed": True},
                "mortgagees": {
                    "rows": [
                        {
                            "id": "m-1",
                            "name_address": "First Bank, 100 King St",
                            "interest": "First Mortgagee",
                        }
                    ]
                },
                "additional_insureds": {
                    "rows": [
                        {
                            "id": "ai-1",
                            "name_address": "City of Ottawa",
                            "with_respect_to": "Municipal contract #42",
                        }
                    ]
                },
            },
            "operations": {
                "employees": {
                    "full_time": "8",
                    "part_time": "2",
                    "annual_payroll": "$480,000",
                    "wsib_covered": False,
                    "wsib_not_covered_details": "2 clerical office staff",
                }
            },
            "non_location_coverages": {
                "multi_peril": {"contractors_equipment": {"included": True, "limit": 120000}},
                "crime": {},
                "equipment_schedule": [
                    {
                        "id": "eq-1",
                        "year": "2022",
                        "description": "Kubota Skid Steer",
                        "serial_number": "KUB-991",
                        "limit": 65000,
                    }
                ],
                "tool_schedule": [
                    {
                        "id": "tl-1",
                        "year": "2024",
                        "description": "Hilti Rotary Hammer",
                        "serial_number": "HLT-442",
                        "limit": 2500,
                    }
                ],
            },
            "liability": {
                "deductible_basis": "combined_pd_bi",
                "tenants_legal_liability_sqft": "3,500",
                "hold_harmless_in_favour_of": "General Contractor Ltd.",
                "waiver_in_favour_of": "Property Owner Corp.",
                "options": {
                    "removal_of_xcu": True,
                    "limited_pollution_liability": True,
                    "cyber_privacy_breach": True,
                    "legal_advice": True,
                    "legal_expense": False,
                },
                "coverages": {
                    "hired_automobiles": {"deductible": 1000, "limit": 75000},
                    "contractors_pollution_liability": {
                        "included": True,
                        "deductible": 5000,
                        "limit": 1000000,
                    },
                    "umbrella_liability": {"included": True, "deductible": 10000, "limit": 5000000},
                },
                "umbrella_cgl_noa_limit": 2000000,
                "umbrella_owned_auto_tpl_limit": 2000000,
                "umbrella_other_policies": "Employers Liability",
            },
        }
    )

    assert loaded["broker_declaration"]["recommend_risk"] is True
    assert loaded["credit_consent"]["prior_address"] == "10 Old Rd, Ottawa, ON K1A 0A1"
    assert loaded["customer_information"]["lease_agreements"]["lease_reviewed"] is True
    assert loaded["customer_information"]["mortgagees"]["rows"][0]["interest"] == "First Mortgagee"
    assert (
        loaded["customer_information"]["additional_insureds"]["rows"][0]["with_respect_to"]
        == "Municipal contract #42"
    )
    assert loaded["operations"]["employees"]["wsib_not_covered_details"] == "2 clerical office staff"
    assert loaded["non_location_coverages"]["equipment_schedule"][0]["serial_number"] == "KUB-991"
    assert loaded["non_location_coverages"]["tool_schedule"][0]["limit"] == 2500
    assert loaded["liability"]["deductible_basis"] == "combined_pd_bi"
    assert loaded["liability"]["options"]["cyber_privacy_breach"] is True
    assert loaded["liability"]["coverages"]["umbrella_liability"]["limit"] == 5000000

    ctx, defs = commercial._document_shape(loaded)
    paths = {item["path"] for item in defs}
    for expected in (
        "contract.broker_declaration.recommend_risk",
        "contract.credit_consent.prior_address",
        "contract.customer_information.lease_agreements.is_tenant",
        "contract.customer_information.mortgagees.rows[].interest",
        "contract.customer_information.additional_insureds.rows[].with_respect_to",
        "contract.operations.employees.annual_payroll",
        "contract.operations.employees.wsib_covered",
        "contract.non_location_coverages.equipment_schedule[].serial_number",
        "contract.non_location_coverages.tool_schedule[].limit",
        "contract.liability.deductible_basis",
        "contract.liability.options.cyber_privacy_breach",
        "contract.liability.coverages.hired_automobiles.limit",
        "contract.liability.umbrella_cgl_noa_limit",
    ):
        assert expected in paths

    # Ensure unconsented credit_consent clears prior_address in document context too
    loaded["credit_consent"]["received"] = False
    ctx_no_consent, _ = commercial._document_shape(loaded)
    assert ctx_no_consent["credit_consent"]["prior_address"] is None


def test_commercial_document_shape_derived_helpers():
    loaded = commercial._load({
        "commercial_schema_version": 1,
        "postal_address": {"address1": "200 Main St", "address2": "Suite 300"},
        "operations": {
            "usa_details": "Trade shows in NY",
            "usa_revenue_percent": "10",
            "foreign_details": "Consulting in UK",
            "foreign_revenue_percent": "5%",
        },
        "liability": {
            "umbrella_cgl_noa_limit": 2000000,
            "umbrella_owned_auto_tpl_limit": None,
            "umbrella_other_policies": "Employers Liability",
        },
        "locations": [
            {
                "location_id": "loc-1",
                "address": {"address1": "50 Shop Rd", "address2": "Bay B"},
                "information": {
                    "burglar_alarm_type": "Other",
                    "burglar_alarm_other": "Monitored cellular panel",
                },
            }
        ],
    })
    ctx, defs = commercial._document_shape(loaded)
    assert ctx["postal_address"]["street_display"] == "200 Main St, Suite 300"
    assert ctx["locations"][0]["address"]["street_display"] == "50 Shop Rd, Bay B"
    assert ctx["locations"][0]["information"]["burglar_alarm_display"] == "Other — Monitored cellular panel"
    assert ctx["operations"]["usa_details_display"] == "Trade shows in NY (10% of revenue)"
    assert ctx["operations"]["foreign_details_display"] == "Consulting in UK (5% of revenue)"
    assert ctx["liability"]["umbrella_cgl_noa_included"] is True
    assert ctx["liability"]["umbrella_owned_auto_included"] is False
    assert ctx["liability"]["umbrella_other_policies_included"] is True
    paths = {item["path"] for item in defs}
    for helper in (
        "contract.postal_address.street_display",
        "contract.locations[].address.street_display",
        "contract.locations[].information.burglar_alarm_display",
        "contract.operations.usa_details_display",
        "contract.operations.foreign_details_display",
        "contract.liability.umbrella_cgl_noa_included",
        "contract.liability.umbrella_owned_auto_included",
        "contract.liability.umbrella_other_policies_included",
    ):
        assert helper in paths


def test_contractors_application_document_template_packages_are_valid():
    import json
    from pathlib import Path
    from scripts.prepare_commercial_apps import _validate_package

    ready_dir = Path(__file__).resolve().parents[1] / "docs" / "commercial_apps" / "ready"
    for stem, expected_selection in (
        ("contractors_no_location", "policy"),
        ("contractors_with_location", "location"),
    ):
        pdf_path = ready_dir / f"{stem}_ready.pdf"
        json_path = ready_dir / f"{stem}_template.json"
        assert pdf_path.is_file(), f"Missing {pdf_path}"
        assert json_path.is_file(), f"Missing {json_path}"
        pkg = json.loads(json_path.read_text(encoding="utf-8"))
        assert pkg["contract_type"] == "commercial"
        assert pkg["purpose"] == "insurer_form"
        assert pkg["selection_type"] == expected_selection
        _validate_package(pdf_path, pkg)


def test_commercial_asset_correction_and_policy_change_update_mailing_risk_and_postal_addresses(
    compat_asgi_client, db, make_user, admin_headers,
):
    account, _, _, payload = _setup(db, make_user)
    client = compat_asgi_client
    account.address1 = "10 Original Street"
    account.city = "Toronto"
    account.province = "ON"
    account.postal_code = "M5V 1A1"
    db.session.commit()

    base = f"/api/accounts/{account.customer_code}/policy-rewrite/quotes"
    created = client.post(base, json=payload, headers=admin_headers)
    assert created.status_code == 201, created.json
    quote = created.json["data"]
    path = f"{base}/{quote['id']}"
    reviewed = client.post(path + "/review", json={"version": quote["version"]}, headers=admin_headers)
    assert reviewed.status_code == 200, reviewed.json
    issued = client.post(
        path + "/issue",
        json={"version": quote["version"], "financials": None},
        headers=admin_headers,
    )
    assert issued.status_code == 200, issued.json
    version = issued.json["data"]["version"]

    # 1. Edit Assets: update custom mailing + separate risk address
    current = client.get(path + "/changes", headers=admin_headers).json["data"]
    contract_data = current["latest_contract"]["contract_data"]
    custom_info = {
        "mailing_same_as_account": False,
        "mailing_address1": "200 Custom Mailing Rd",
        "mailing_address2": "Suite 400",
        "mailing_city": "Ottawa",
        "mailing_province": "ON",
        "mailing_postal_code": "K1A 0B1",
        "risk_same_as_mailing": False,
        "risk_address1": "300 Custom Risk Blvd",
        "risk_address2": None,
        "risk_city": "Mississauga",
        "risk_province": "ON",
        "risk_postal_code": "L5B 1M2",
    }
    saved = client.put(
        path + "/assets",
        json={
            "version": version,
            "contract_data": contract_data,
            "policy_information": custom_info,
        },
        headers=admin_headers,
    )
    assert saved.status_code == 200, saved.json
    assert saved.json["data"]["revision_type"] == "asset_baseline"
    version = saved.json["data"]["quote"]["version"]

    current = client.get(path + "/changes", headers=admin_headers).json["data"]
    latest = current["latest_contract"]
    assert latest["resolved_addresses"]["mailing"]["address1"] == "200 Custom Mailing Rd"
    assert latest["resolved_addresses"]["risk"]["address1"] == "300 Custom Risk Blvd"
    assert latest["contract_data"]["postal_address"]["address1"] == "200 Custom Mailing Rd"

    # 2. Edit Assets: switch back to account address after updating account
    account.address1 = "500 Updated Insured Way"
    account.city = "London"
    account.postal_code = "N6A 1A1"
    db.session.commit()

    synced_info = {
        "mailing_same_as_account": True,
        "mailing_address1": None,
        "mailing_address2": None,
        "mailing_city": None,
        "mailing_province": None,
        "mailing_postal_code": None,
        "risk_same_as_mailing": True,
        "risk_address1": None,
        "risk_address2": None,
        "risk_city": None,
        "risk_province": None,
        "risk_postal_code": None,
    }
    synced = client.put(
        path + "/assets",
        json={
            "version": version,
            "contract_data": latest["contract_data"],
            "policy_information": synced_info,
            "refresh_account_address": True,
        },
        headers=admin_headers,
    )
    assert synced.status_code == 200, synced.json
    assert synced.json["data"]["revision_type"] == "asset_edit"
    version = synced.json["data"]["quote"]["version"]

    current = client.get(path + "/changes", headers=admin_headers).json["data"]
    latest = current["latest_contract"]
    assert latest["resolved_addresses"]["mailing"]["address1"] == "500 Updated Insured Way"
    assert latest["resolved_addresses"]["risk"]["address1"] == "500 Updated Insured Way"
    assert latest["contract_data"]["postal_address"]["address1"] == "500 Updated Insured Way"

    # 3. Policy Change: update account again and refresh via policy change
    account.address1 = "777 Endorsed Account Rd"
    db.session.commit()

    started = client.post(
        path + "/changes",
        json={"version": version, "effective_at": "2027-01-01T00:01"},
        headers=admin_headers,
    )
    assert started.status_code == 201, started.json
    change = started.json["data"]["change"]
    change_path = f"{path}/changes/{change['id']}"
    edited = client.put(
        change_path,
        json={
            "version": started.json["data"]["version"],
            "effective_at": change["effective_at"],
            "named_insured_ids": payload["named_insured_ids"],
            "contract_data": change["contract_snapshot"]["contract_data"],
            "policy_information": change["contract_snapshot"]["policy_information"],
            "refresh_account_address": True,
            "premium": None,
            "notes": None,
        },
        headers=admin_headers,
    )
    assert edited.status_code == 200, edited.json
    edited_snapshot = edited.json["data"]["change"]["contract_snapshot"]
    assert edited_snapshot["resolved_addresses"]["mailing"]["address1"] == "777 Endorsed Account Rd"
    assert edited_snapshot["resolved_addresses"]["risk"]["address1"] == "777 Endorsed Account Rd"
    assert edited_snapshot["contract_data"]["postal_address"]["address1"] == "777 Endorsed Account Rd"
