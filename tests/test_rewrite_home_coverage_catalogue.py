import pytest

from app.services.policy.rewrite_home.coverage_catalogue import get_home_coverage_catalogue


@pytest.mark.parametrize(
    ("policy_type", "required_coverages", "excluded_coverages"),
    [
        ("homeowner", {"dwelling_limit", "detached_structures", "contents_limit", "additional_living", "liability_limit"}, {"improvements_limit", "loss_assessment", "unit_owners_protection"}),
        ("condo", {"improvements_limit", "loss_assessment", "unit_owners_protection", "contents_limit", "additional_living", "liability_limit"}, {"dwelling_limit", "detached_structures"}),
        ("tenant", {"contents_limit", "additional_living", "liability_limit"}, {"dwelling_limit", "detached_structures", "improvements_limit", "loss_assessment", "unit_owners_protection"}),
    ],
)
def test_catalogue_exposes_only_policy_type_coverages(policy_type, required_coverages, excluded_coverages):
    catalogue = get_home_coverage_catalogue(policy_type)
    coverage_keys = {item["key"] for item in catalogue["coverages"]}

    assert required_coverages <= coverage_keys
    assert not excluded_coverages & coverage_keys
    assert catalogue["selected_policy_type"] == policy_type


def test_catalogue_restricts_service_line_to_homeowner_and_condo():
    homeowner = get_home_coverage_catalogue("homeowner")
    condo = get_home_coverage_catalogue("condo")
    tenant = get_home_coverage_catalogue("tenant")

    assert "SERVICE_LINE" in {item["code"] for item in homeowner["endorsements"]}
    assert "SERVICE_LINE" in {item["code"] for item in condo["endorsements"]}
    assert "SERVICE_LINE" not in {item["code"] for item in tenant["endorsements"]}


def test_catalogue_has_no_implicit_coverage_selections_and_rejects_unknown_type():
    catalogue = get_home_coverage_catalogue("tenant")

    assert all("selected" not in item and "default" not in item for item in catalogue["coverages"])
    with pytest.raises(ValueError, match="homeowner, condo, or tenant"):
        get_home_coverage_catalogue("builders-risk")


def test_catalogue_defines_fixed_required_coverages_and_deductible_choices():
    homeowner = get_home_coverage_catalogue("homeowner")
    condo = get_home_coverage_catalogue("condo")
    tenant = get_home_coverage_catalogue("tenant")
    deductible_values = [500, 1000, 1500, 2000, 2500, 5000]
    def required_codes(catalogue):
        return {
            item["source_code"] for item in catalogue["coverages"] if item.get("required")
        }

    assert required_codes(homeowner) == {
        "dwelling", "detached_structures", "contents", "additional_living", "liability",
    }
    assert required_codes(condo) == {
        "contents", "additional_living", "liability", "improvements",
        "loss_assessment",
    }
    assert required_codes(tenant) == {"contents", "additional_living", "liability"}
    assert "limit_presets" in next(
        item for item in condo["coverages"] if item["source_code"] == "liability"
    )
    assert [field["values"] for field in homeowner["policy_fields"]] == [
        deductible_values, deductible_values,
    ]
    assert "all_risk_contents" not in {item["key"] for item in homeowner["coverages"]}


def test_homeowner_catalogue_exposes_all_property_fields_extracted_from_sample_quotes():
    catalogue = get_home_coverage_catalogue("homeowner")
    field_keys = {item["key"] for item in catalogue["property_fields"]}

    assert {
        "risk_address",
        "risk_city",
        "risk_province",
        "risk_postal_code",
        "year_built",
        "construction_type",
        "roof_type",
        "roof_year",
        "square_footage",
        "num_stories",
        "num_full_baths",
        "num_half_baths",
        "occupancy_type",
        "structure_type",
        "dwelling_occupied_since",
        "mortgage_count",
        "family_count",
        "number_of_units",
        "in_law_suite",
        "basement_present",
        "garage_type",
        "garage_spaces",
        "basement_area_sqft",
        "finished_basement_percent",
        "metres_to_hydrant",
        "kilometres_to_firehall",
        "coverage_type",
        "single_limit",
        "replacement_cost_guaranteed",
    } <= field_keys

    occupancy = next(
        item for item in catalogue["property_fields"] if item["key"] == "occupancy_type"
    )
    assert "rental_property" in occupancy["options"]