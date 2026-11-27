from datetime import date
from types import SimpleNamespace

import pytest

from app.schemas.policy_rewrite_lifecycle import PolicyRewriteChangeUpdateRequest
from app.services.policy import rewrite_lines
from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError
from app.validation import DomainValidationError as ValidationError, validate_payload


def line(coverage_type, segment="personal", active=True):
    return SimpleNamespace(coverage_type=coverage_type, business_segment=segment, is_active=active, name=f"{coverage_type} line")


def test_auto_and_home_are_registered():
    assert {"auto", "home"} <= set(rewrite_lines.registered_keys())
    assert rewrite_lines.adapter_for(line("auto")).list_identities == {
        "vehicles": "vehicle_key",
        "vehicles.coverages": "coverage_code",
        "vehicles.endorsement_packages": "code",
        "drivers": "member_id",
        "application_remarks.vehicle_records": "vehicle_key",
    }
    assert rewrite_lines.adapter_for(line("home")).list_identities == {
        "locations": "location_id",
        "locations.coverages": "code",
    }


@pytest.mark.parametrize("coverage_type", ["commercial", None, "fleet"])
def test_unregistered_lines_fail_closed(coverage_type):
    assert not rewrite_lines.is_supported(line(coverage_type))
    with pytest.raises(PolicyRewriteQuoteError, match="not supported"):
        rewrite_lines.adapter_for(line(coverage_type))


def test_inactive_line_is_rejected_for_new_work_but_term_rules_still_resolve():
    with pytest.raises(PolicyRewriteQuoteError, match="active line"):
        rewrite_lines.adapter_for(line("auto", active=False))
    rewrite_lines.validate_term(line("auto", active=False), {}, date(2026, 1, 1), date(2026, 7, 1))


def test_home_allows_annual_and_custom_terms():
    home = line("home")
    rewrite_lines.validate_term(home, {}, date(2026, 1, 1), date(2027, 1, 1))
    rewrite_lines.validate_term(home, {}, date(2026, 1, 1), date(2026, 4, 15))
    with pytest.raises(PolicyRewriteQuoteError, match="after the effective date"):
        rewrite_lines.validate_term(home, {}, date(2026, 1, 1), date(2026, 1, 1))


def test_adapter_identity_metadata_drives_contract_comparison():
    auto = line("auto")
    before = {
        "vehicles": [{
            "vehicle_key": "one",
            "coverages": [
                {"coverage_code": "collision", "state": "included"},
                {"coverage_code": "tpl", "state": "included"},
            ],
        }],
        "drivers": [{"member_id": 1, "role": "principal"}],
    }
    after = {
        "drivers": [{"member_id": 1, "role": "principal"}],
        "vehicles": [{
            "vehicle_key": "one",
            "coverages": [
                {"coverage_code": "tpl", "state": "included"},
                {"coverage_code": "collision", "state": "included"},
            ],
        }],
    }
    assert rewrite_lines.contracts_equal(auto, before, after)
    after["vehicles"][0]["coverages"][0]["state"] = "excluded"
    assert not rewrite_lines.contracts_equal(auto, before, after)


def test_home_location_identity_metadata_drives_comparison_and_renewal_copy():
    home = line("home")
    locations = [
        {
            "location_id": "home-1",
            "coverages": [{"code": "dwelling", "premium": 100, "source_pages": [1]}],
        },
        {
            "location_id": "condo-1",
            "coverages": [{"code": "contents", "premium": 200, "source_pages": [2]}],
        },
    ]
    before = {"locations": locations}
    after = {"locations": list(reversed(locations))}

    assert rewrite_lines.contracts_equal(home, before, after)

    renewed = rewrite_lines.copy_contract_for_renewal(home, before)
    assert all(
        coverage["premium"] is None and coverage["source_pages"] == []
        for location in renewed["locations"]
        for coverage in location["coverages"]
    )
    assert before["locations"][0]["coverages"][0]["premium"] == 100


def test_home_legacy_renewal_copy_still_clears_term_specific_coverage_data():
    legacy = {
        "schema_version": 1,
        "policy_type": "homeowner",
        "property": {},
        "coverages": [
            {"code": "dwelling", "premium": 900, "source_pages": [4]},
        ],
    }

    renewed = rewrite_lines.copy_contract_for_renewal(line("home"), legacy)

    assert renewed["coverages"][0]["premium"] is None
    assert renewed["coverages"][0]["source_pages"] == []
    assert legacy["coverages"][0]["premium"] == 900


def test_home_renewal_resets_are_applied_to_the_copied_contract():
    home = line("home")
    source = {
        "property": {"year_built": 2000},
        "coverages": [{
            "code": "dwelling", "premium": 1200, "source_pages": [4], "limit_amount": 600000,
        }],
    }
    copied = rewrite_lines.copy_contract_for_renewal(home, source)
    assert copied["coverages"] == [{
        "code": "dwelling", "premium": None, "source_pages": [], "limit_amount": 600000,
    }]
    assert source["coverages"][0]["premium"] == 1200
    assert source["coverages"][0]["source_pages"] == [4]


def test_auto_renewal_reset_clears_vehicle_rating_only_on_the_copy():
    auto = line("auto")
    source = {
        "vehicles": [{
            "vehicle_key": "one",
            "quoted_premium": 500,
            "coverages": [{
                "coverage_code": "tpl",
                "state": "included",
                "quoted_premium": 268,
                "quoted_premium_breakdown": {"bodily_injury": 268, "property_damage": 0},
            }],
            "endorsement_packages": [{
                "code": "PAK6",
                "label": "20/27",
                "items": ["20", "27"],
                "coverage_codes": ["loss_of_use", "opcf27"],
                "quoted_premium": 140,
            }],
        }]
    }
    copied = rewrite_lines.copy_contract_for_renewal(auto, source)
    assert copied["vehicles"][0]["quoted_premium"] is None
    assert copied["vehicles"][0]["coverages"][0]["quoted_premium"] is None
    assert copied["vehicles"][0]["coverages"][0]["quoted_premium_breakdown"] is None
    assert copied["vehicles"][0]["endorsement_packages"] == [{
        "code": "PAK6",
        "label": "20/27",
        "items": ["20", "27"],
        "coverage_codes": ["loss_of_use", "opcf27"],
        "quoted_premium": None,
    }]
    assert source["vehicles"][0]["quoted_premium"] == 500
    assert source["vehicles"][0]["coverages"][0]["quoted_premium"] == 268
    assert source["vehicles"][0]["endorsement_packages"][0]["quoted_premium"] == 140
    assert source["vehicles"][0]["coverages"][0]["quoted_premium_breakdown"] == {
        "bodily_injury": 268,
        "property_damage": 0,
    }


def test_personal_auto_term_handles_month_end_and_year_limit():
    auto = line("auto")
    rewrite_lines.validate_term(auto, {}, date(2026, 8, 31), date(2027, 2, 28))
    with pytest.raises(PolicyRewriteQuoteError, match="6 months or 1 year"):
        rewrite_lines.validate_term(auto, {}, date(9999, 9, 1), date(9999, 12, 31))


def test_contract_of_requires_canonical_snapshot_field():
    assert rewrite_lines.contract_of({"contract_data": {"a": 1}}) == {"a": 1}
    with pytest.raises(KeyError, match="contract_data"):
        rewrite_lines.contract_of({"auto_contract": {"b": 2}})


def test_change_input_rejects_removed_contract_alias():
    with pytest.raises(ValidationError) as error:
        validate_payload(PolicyRewriteChangeUpdateRequest, {"auto_contract": {}})
    assert "auto_contract" in error.value.details
    assert "contract_data" in error.value.details
