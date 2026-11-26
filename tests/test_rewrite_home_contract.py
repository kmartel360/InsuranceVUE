from types import SimpleNamespace

import pytest
from marshmallow import ValidationError

from app.api.policy_rewrite_home_schemas import PolicyRewriteHomeContractInputSchema
from app.services.policy.rewrite_lines import prepare_contract as prepare_contract_data


def homeowner_contract():
    return {
        "schema_version": 1,
        "policy_type": "homeowner",
        "property": {
            "risk_address": "10 Main Street",
            "risk_city": "Toronto",
            "risk_province": "ON",
            "risk_postal_code": "M1M 1M1",
            "year_built": 2000,
        },
        "mortgages": [
            {
                "name": "North Mortgage",
                "address": "10 King Street",
                "city": "Toronto",
                "province": "ON",
                "postal_code": "M1M 1M1",
            },
            {
                "name": "West Mortgage",
                "address": None,
                "city": "Ottawa",
                "province": "ON",
                "postal_code": None,
            },
        ],
        "coverages": [
            {
                "code": "dwelling",
                "label": "Residence",
                "status": "included",
                "limit_amount": 600000,
                "deductible": None,
                "premium": 900,
                "source_pages": [4],
            },
            {
                "code": "other:voluntary_medical",
                "label": "Voluntary Medical",
                "status": "included",
                "limit_amount": 5000,
                "source_pages": [5],
            },
        ],
    }


def test_home_contract_schema_preserves_catalogued_and_unclassified_source_rows():
    data = homeowner_contract()

    loaded = PolicyRewriteHomeContractInputSchema().load(data)

    assert loaded["schema_version"] == 2
    assert len(loaded["locations"]) == 1
    location = loaded["locations"][0]
    assert location["location_id"] == "location-1"
    assert location["policy_type"] == "homeowner"
    assert location["property"]["risk_address"] == "10 Main Street"
    assert location["mortgages"] == data["mortgages"]
    coverages = {row["code"]: row for row in location["coverages"]}
    assert {"dwelling", "detached_structures", "contents", "additional_living", "liability"} <= set(coverages)
    assert coverages["other:voluntary_medical"]["status"] == "included"
    assert all(coverages[code]["status"] == "included" for code in (
        "dwelling", "detached_structures", "contents", "additional_living", "liability",
    ))


def test_home_contract_schema_rejects_mortgage_entries_without_a_company_name():
    data = homeowner_contract()
    data["mortgages"] = [{"name": "  "}]

    with pytest.raises(ValidationError):
        PolicyRewriteHomeContractInputSchema().load(data)


@pytest.mark.parametrize(
    ("policy_type", "required"),
    [
        ("homeowner", {"dwelling", "detached_structures", "contents", "additional_living", "liability"}),
        ("condo", {"contents", "improvements", "loss_assessment", "contingent_liability", "unit_owners_protection", "additional_living", "liability"}),
        ("tenant", {"contents", "additional_living", "liability"}),
    ],
)
def test_home_contract_schema_always_adds_policy_type_required_coverages(policy_type, required):
    data = homeowner_contract()
    data["policy_type"] = policy_type
    data["coverages"] = []

    loaded = PolicyRewriteHomeContractInputSchema().load(data)

    coverages = {row["code"]: row for row in loaded["locations"][0]["coverages"]}
    assert required <= set(coverages)
    assert all(coverages[code]["status"] == "included" for code in required)


@pytest.mark.parametrize(
    ("policy_type", "code"),
    [("tenant", "dwelling"), ("tenant", "service_line"), ("homeowner", "improvements")],
)
def test_home_contract_schema_rejects_coverages_not_applicable_to_policy_type(policy_type, code):
    data = homeowner_contract()
    data["policy_type"] = policy_type
    data["coverages"] = [{"code": code, "label": code, "status": "included"}]

    with pytest.raises(ValidationError, match="do not apply"):
        PolicyRewriteHomeContractInputSchema().load(data)


def test_home_contract_schema_forces_required_coverage_status_to_included():
    data = homeowner_contract()
    data["coverages"][0]["status"] = "unavailable"

    loaded = PolicyRewriteHomeContractInputSchema().load(data)

    assert next(
        row for row in loaded["locations"][0]["coverages"] if row["code"] == "dwelling"
    )["status"] == "included"


def test_home_contract_schema_supports_different_types_and_coverages_per_location():
    homeowner = homeowner_contract()
    condo = {
        "location_id": "condo-1",
        "policy_type": "condo",
        "property": {"risk_address": "22 Lake Road"},
        "coverages": [],
    }
    data = {
        "schema_version": 2,
        "locations": [
            {
                "location_id": "home-1",
                "policy_type": homeowner["policy_type"],
                "property": homeowner["property"],
                "coverages": homeowner["coverages"],
            },
            condo,
        ],
    }

    loaded = PolicyRewriteHomeContractInputSchema().load(data)

    assert [location["policy_type"] for location in loaded["locations"]] == [
        "homeowner",
        "condo",
    ]
    assert {"dwelling", "detached_structures"} <= {
        row["code"] for row in loaded["locations"][0]["coverages"]
    }
    assert {"improvements", "loss_assessment", "contingent_liability"} <= {
        row["code"] for row in loaded["locations"][1]["coverages"]
    }


def test_home_contract_schema_rejects_duplicate_location_ids():
    contract = homeowner_contract()
    location = {
        "location_id": "duplicate",
        "policy_type": contract["policy_type"],
        "property": contract["property"],
        "coverages": contract["coverages"],
    }
    data = {"schema_version": 2, "locations": [location, dict(location)]}

    with pytest.raises(ValidationError, match="Location IDs must be unique"):
        PolicyRewriteHomeContractInputSchema().load(data)


def test_home_contract_dispatch_requires_named_insured_for_review():
    line = SimpleNamespace(coverage_type="home", is_active=True, name="Homeowners")
    contract = homeowner_contract()

    with pytest.raises(Exception, match="At least one named insured"):
        prepare_contract_data(None, line, [], contract, for_review=True)

    loaded = prepare_contract_data(None, line, [{"member_id": 1}], contract)
    assert loaded["locations"][0]["policy_type"] == "homeowner"


def test_home_contract_review_requires_required_property_fields_at_every_location():
    line = SimpleNamespace(coverage_type="home", is_active=True, name="Homeowners")
    contract = {
        "schema_version": 2,
        "locations": [
            {
                "location_id": "home-1",
                "policy_type": "homeowner",
                "property": {
                    "risk_address": "10 Main Street",
                    "risk_city": "Toronto",
                    "risk_province": "ON",
                    "risk_postal_code": "M1M 1M1",
                },
                "coverages": [],
            },
            {
                "location_id": "home-2",
                "policy_type": "tenant",
                "property": {},
                "coverages": [],
            },
        ],
    }

    with pytest.raises(Exception, match="Location 2: Risk Address"):
        prepare_contract_data(None, line, [{"member_id": 1}], contract, for_review=True)


def test_contract_dispatch_fails_closed_for_unregistered_lines():
    line = SimpleNamespace(coverage_type="commercial", is_active=True, name="Commercial Property")

    with pytest.raises(Exception, match="not supported by the policy rewrite"):
        prepare_contract_data(None, line, [], {}, for_review=False)