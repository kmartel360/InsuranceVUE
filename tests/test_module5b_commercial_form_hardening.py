"""Regression tests for Module 5B Commercial & Coverage-Form hardening."""

from __future__ import annotations

from copy import deepcopy
from datetime import date
import pytest

import models
from app.services.policy.rewrite_lines import commercial, form as form_line, form_documents
from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError


def test_commercial_bounds_cross_field_validation_uri_and_warnings():
    # 1. Monetary overflow (> 9,999,999,999.99) rejected
    with pytest.raises(PolicyRewriteQuoteError):
        commercial._load({
            "commercial_schema_version": 1,
            "liability": {"umbrella_cgl_noa_limit": 1e30},
        })

    # 2. Dangerous URI scheme rejected in WebsiteModel.address
    with pytest.raises(PolicyRewriteQuoteError):
        commercial._load({
            "commercial_schema_version": 1,
            "customer_information": {"website": {"address": "javascript:alert(1)"}},
        })

    # 3. Deductible > limit rejected
    with pytest.raises(PolicyRewriteQuoteError):
        commercial._load({
            "commercial_schema_version": 1,
            "liability": {
                "coverages": {
                    "each_occurrence": {"included": True, "deductible": 50000, "limit": 10000}
                }
            },
        })

    # 4. Invalid date ranges rejected
    with pytest.raises(PolicyRewriteQuoteError):
        commercial._load({
            "commercial_schema_version": 1,
            "liability": {
                "auto_insurance": {
                    "included": True,
                    "effective_date": "2026-06-01",
                    "expiry_date": "2026-06-01",
                }
            },
        })
    with pytest.raises(PolicyRewriteQuoteError):
        commercial._load({
            "commercial_schema_version": 1,
            "locations": [{
                "location_id": "loc-1",
                "information": {
                    "renovation_start_date": "2026-08-01",
                    "renovation_completion_date": "2026-07-01",
                },
            }],
        })

    # 5. Comparative / contradictory options allowed with non-blocking contract_warnings
    loaded = commercial._load({
        "commercial_schema_version": 1,
        "customer_information": {
            "claims": {
                "no_losses": True,
                "rows": [{"id": "c1", "status": "closed", "reserve": 5000}],
            }
        },
        "non_location_coverages": {
            "crime": {"form_a": {"included": True}, "form_b": {"included": True}},
        },
        "liability": {
            "commercial_liability_type": ["claims_made", "occurrence"],
            "options": {"notice_30_days": True, "notice_60_days": True},
        },
        "operations": {
            "professional_liability": {"covered_elsewhere": True, "without_coverage": True},
        },
        "locations": [{
            "location_id": "loc-1",
            "information": {"exposures_clear_all_directions": True, "exposures_unknown": True},
            "coverages": {
                "coverages": {
                    "broad_form": {"included": True},
                    "named_perils": {"included": True},
                    "actual_cash_value": {"included": True},
                    "replacement_cost": {"included": True},
                },
                "laptop_value": 4500,
            },
        }],
    })
    warnings = " ".join(commercial.COMMERCIAL.contract_warnings(loaded))
    assert "No losses" in warnings
    assert "Form A and Form B" in warnings
    assert "Claims-Made and Occurrence" in warnings
    assert "30 Days and 60 Days" in warnings
    assert "Covered elsewhere" in warnings
    assert "Broad Form and Named Perils" in warnings
    assert "Actual Cash Value and Replacement Cost" in warnings

    # 6. laptop_value is classified as currency in document definitions
    _, defs = commercial._document_shape(loaded)
    laptop_def = next(d for d in defs if d["path"] == "contract.locations[].coverages.laptop_value")
    assert laptop_def["type"] == "currency"


def test_commercial_document_shape_gates_hidden_and_disabled_answers():
    loaded = commercial._load({
        "commercial_schema_version": 1,
        "customer_information": {
            "experience": {
                "operated_under_different_name": False,
                "different_name_details": "Old Corp",
            },
            "claims": {
                "rows": [{"id": "c1", "status": "closed", "reserve": 2500}],
            },
        },
        "operations": {
            "usa_operations": False,
            "usa_details": "Trade shows",
            "usa_revenue_percent": "10",
            "employees": {
                "wsib_covered": True,
                "wsib_not_covered_details": "Should be gated",
            },
        },
        "non_location_coverages": {
            "equipment_breakdown": {
                "included": False,
                "deductible": 1000,
                "limit": 100000,
                "consequential_loss": True,
                "spoilage_limit": 30000,
            },
            "business_interruption": {
                "basis": "actual_loss_sustained",
                "specified_limit": {"limit": 500000, "indemnity_months": 12},
            },
        },
        "liability": {
            "coverages": {
                "umbrella_liability": {"included": False, "limit": 5000000},
            },
            "umbrella_cgl_noa_limit": 2000000,
            "umbrella_other_policies": "Employers Liability",
        },
        "locations": [{
            "location_id": "loc-1",
            "information": {
                "burglar_alarm_type": "Central Station",
                "burglar_alarm_other": "Old custom note",
            },
        }],
    })
    ctx, _ = commercial._document_shape(loaded)
    assert ctx["customer_information"]["experience"]["different_name_details"] is None
    assert ctx["customer_information"]["claims"]["rows"][0]["reserve"] is None
    assert ctx["operations"]["usa_details"] is None
    assert ctx["operations"]["usa_details_display"] is None
    assert ctx["operations"]["employees"]["wsib_not_covered_details"] is None
    assert ctx["non_location_coverages"]["equipment_breakdown"]["spoilage_limit"] is None
    assert ctx["non_location_coverages"]["business_interruption"]["specified_limit"]["limit"] is None
    assert ctx["liability"]["umbrella_cgl_noa_limit"] is None
    assert ctx["liability"]["umbrella_cgl_noa_included"] is False
    assert ctx["liability"]["umbrella_other_policies_included"] is False
    assert ctx["locations"][0]["information"]["burglar_alarm_display"] == "Central Station"
    # Saved contract remains untouched
    assert loaded["operations"]["usa_details"] == "Trade shows"


def test_commercial_asset_correction_preserves_historical_postal_address_and_renewal_resets():
    fake_account = type("Account", (), {
        "address1": "999 New Live Address",
        "address2": None,
        "city": "Toronto",
        "province": "ON",
        "postal_code": "M5V 1A1",
    })()
    fake_line = type("Line", (), {
        "business_segment": "commercial",
        "coverage_type": None,
        "is_active": True,
    })()
    source = commercial._load({
        "commercial_schema_version": 1,
        "postal_address": {"address1": "10 Original Road", "city": "Ottawa", "province": "ON"},
        "broker_declaration": {"new_business_to_office": True},
        "customer_information": {
            "current_policies": {"new_venture": True},
            "claims": {"new_venture": True},
        },
    })
    from app.services.policy import rewrite_lines

    # Mid-term change preserves historical postal_address
    changed = rewrite_lines.prepare_change_contract(
        fake_account, fake_line, [], source, source, deepcopy(source),
    )
    assert changed["postal_address"]["address1"] == "10 Original Road"

    # Renewal resets new_business_to_office and new_venture flags to False
    renewed = rewrite_lines.copy_contract_for_renewal(fake_line, source)
    assert renewed["broker_declaration"]["new_business_to_office"] is False
    assert renewed["customer_information"]["current_policies"]["new_venture"] is False
    assert renewed["customer_information"]["claims"]["new_venture"] is False


def test_coverage_form_bounds_dedupe_and_malformed_answers_guard():
    # Deeply nested answer bomb rejected cleanly with 422
    deep: dict = {"a": 1}
    for _ in range(8):
        deep = {"nested": deep}
    with pytest.raises(PolicyRewriteQuoteError):
        form_line._load({
            "schema_version": 1,
            "policy_answers": {"p1": {"b1": {"f1": deep}}},
        })

    # Repeat group :items exceeding MAX_REPEAT_ITEMS rejected
    with pytest.raises(PolicyRewriteQuoteError):
        form_line._load({
            "schema_version": 1,
            "policy_answers": {"p1": {"b1": {"g1:items": [f"item-{i}" for i in range(30)]}}},
        })

    # Specialty pages deduplicated in model validator (including asset correction path)
    uid = "11111111-1111-4111-8111-111111111111"
    loaded = form_line._load({
        "schema_version": 1,
        "policy_specialty_pages": [uid, uid],
        "locations": [{
            "location_id": "22222222-2222-4222-8222-222222222222",
            "specialty_pages": [uid, uid],
        }],
    })
    assert loaded["policy_specialty_pages"] == [uid]
    assert loaded["locations"][0]["specialty_pages"] == [uid]
