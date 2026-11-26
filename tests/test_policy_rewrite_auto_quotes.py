from datetime import date
from decimal import Decimal
from contextlib import nullcontext
import io
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from marshmallow import ValidationError

import models
from app.api.policy_rewrite_schemas import RewriteAutoDriverInputSchema
from tests.factories import make_account, make_auto_policy, make_branch, make_member


def test_rewrite_schemas_do_not_inherit_legacy_driver_validation():
    from app.api.schemas import AutoDriverDetailsSchema, RewriteAutoDriverInputSchema as compatibility_schema
    from app.api.policy_rewrite_schemas import RewriteAutoDriverDetailsSchema

    assert compatibility_schema is RewriteAutoDriverInputSchema
    assert not issubclass(RewriteAutoDriverInputSchema, AutoDriverDetailsSchema)
    assert issubclass(RewriteAutoDriverInputSchema, RewriteAutoDriverDetailsSchema)
    loaded = RewriteAutoDriverInputSchema().load({
        "member_id": 1,
        "suspensions": [{"date": "2025-01-01", "reinstate_date": "2025-02-01"}],
        "vehicle_assignments": [{"vehicle_key": "one", "role": "excluded"}],
    })
    assert loaded["suspensions"][0]["date"] == date(2025, 1, 1)
    with pytest.raises(ValidationError):
        RewriteAutoDriverInputSchema().load({
            "member_id": 1,
            "suspensions": [{"date": "2025-02-01", "reinstate_date": "2025-01-01"}],
        })


def test_auto_remarks_bind_to_vehicle_keys_without_changing_coverages_or_renewal_source():
    from copy import deepcopy
    from app.services.policy.rewrite_lines import auto, copy_contract_for_renewal
    contract = {
        "vehicles": [
            {"vehicle_key": key, "year": 2026, "make": "Example", "model": key,
             "coverages": [{"coverage_code": "collision", "state": "included"}]}
            for key in ("second", "first")
        ],
        "drivers": [],
        "application_remarks": {
            "underwriter_name": "Prior term approval",
            "ownership_reviewed": False,
            "autoplus_operators": [{"name": "Other operator", "licence_number": "0012345"}],
            "vehicle_records": [
                {"vehicle_key": "first", "business_percentage": 0,
                 "coverage_discussions": {"collision": "declined", "telematics": "accepted"}},
                {"vehicle_key": "second", "business_percentage": 100,
                 "coverage_discussions": {"collision": "does_not_qualify"}},
            ],
        },
    }
    original = deepcopy(contract)
    loaded = auto._load(contract)
    context = auto._document_context(loaded)
    assert context["vehicles"][0]["application_remarks"]["coverage_discussions"]["collision"] == "does_not_qualify"
    assert context["vehicles"][1]["application_remarks"]["coverage_discussions"]["collision"] == "declined"
    assert context["application_remarks"]["autoplus_operators"][0]["licence_number"] == "0012345"
    assert loaded["vehicles"][0]["coverages"][0]["state"] == "included"
    fields = {field["path"] for field in auto._document_field_definitions(loaded)}
    assert "contract.vehicles[].application_remarks.coverage_discussions.collision" in fields
    renewal = copy_contract_for_renewal(SimpleNamespace(coverage_type="auto"), loaded)
    assert "application_remarks" not in renewal
    assert loaded["application_remarks"]["underwriter_name"] == "Prior term approval"
    assert contract == original


@pytest.mark.parametrize("remarks,field", [
    ({"vehicle_records": [{"vehicle_key": "missing"}]}, "application_remarks"),
    ({"vehicle_records": [{"vehicle_key": "one"}, {"vehicle_key": "one"}]}, "application_remarks"),
    ({"vehicle_records": [{"vehicle_key": "one", "coverage_discussions": {"collision": "accepted"}}]}, "collision"),
    ({"vehicle_records": [{"vehicle_key": "one", "business_percentage": 100.01}]}, "business_percentage"),
    ({"vehicle_records": [{"vehicle_key": "one", "business_percentage": float("nan")}]}, "business_percentage"),
    ({"vehicle_records": [{"vehicle_key": "one", "business_percentage": float("inf")}]}, "business_percentage"),
    ({"bound_time": "25:00"}, "bound_time"),
])
def test_auto_remarks_reject_invalid_answers_and_unknown_vehicle_references(remarks, field):
    from app.api.policy_rewrite_schemas import RewriteAutoContractInputSchema
    with pytest.raises(ValidationError) as error:
        RewriteAutoContractInputSchema().load({
            "vehicles": [{"vehicle_key": "one", "year": 2026, "make": "Example", "model": "Auto"}],
            "application_remarks": remarks,
        })
    assert field in str(error.value.messages)


@pytest.mark.parametrize("start,end,allowed", [
    ("2026-01-01", "2026-07-01", True),
    ("2026-01-01", "2027-01-01", True),
    ("2026-08-31", "2027-02-28", True),
    ("2024-02-29", "2025-02-28", True),
    ("2026-01-01", "2026-12-01", False),
    ("2026-01-01", "2026-02-01", False),
])
def test_personal_auto_requires_six_or_twelve_calendar_months(app, db, start, end, allowed):
    from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError
    from app.services.policy.rewrite_lines import validate_term
    line = models.LineOfBusiness(name="Personal Auto term test", coverage_type="auto", business_segment="personal")
    db.session.add(line)
    db.session.flush()
    if allowed:
        validate_term(line, {"vehicles": []}, date.fromisoformat(start), date.fromisoformat(end))
    else:
        with pytest.raises(PolicyRewriteQuoteError, match="6 months or 1 year"):
            validate_term(line, {"vehicles": []}, date.fromisoformat(start), date.fromisoformat(end))


@pytest.mark.parametrize("coverage,segment,commercial_vehicle", [("home", "personal", False), ("auto", "commercial", False), ("auto", "personal", True)])
def test_auto_term_restriction_does_not_apply_to_home_or_commercial(app, db, coverage, segment, commercial_vehicle):
    from app.services.policy.rewrite_lines import validate_term
    line = models.LineOfBusiness(name="Auto term exception", coverage_type=coverage, business_segment=segment)
    db.session.add(line)
    db.session.flush()
    validate_term(line, {"vehicles": [{"is_commercial": commercial_vehicle}]}, date(2026, 1, 1), date(2026, 10, 1))


@pytest.mark.parametrize("field,label", [
    ("risk_address", "Risk Address"),
    ("risk_city", "City"),
    ("risk_province", "Province"),
    ("risk_postal_code", "Postal Code"),
])
def test_home_review_requires_catalogue_property_fields_but_allows_incomplete_drafts(field, label):
    from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError
    from app.services.policy.rewrite_lines import prepare_contract

    line = SimpleNamespace(coverage_type="home", is_active=True, name="Homeowners")
    contract = {
        "schema_version": 2,
        "locations": [{
            "location_id": "home-1",
            "policy_type": "homeowner",
            "property": {
                "risk_address": "10 Main Street",
                "risk_city": "Toronto",
                "risk_province": "ON",
                "risk_postal_code": "M1M 1M1",
            },
            "coverages": [],
        }],
    }
    contract["locations"][0]["property"].pop(field)

    draft = prepare_contract(None, line, [{"member_id": 1}], contract)
    assert draft["locations"][0]["property"][field] is None
    with pytest.raises(PolicyRewriteQuoteError, match=rf"required Home property details.*Location 1: {label}"):
        prepare_contract(None, line, [{"member_id": 1}], contract, for_review=True)


@pytest.mark.parametrize(("lease_endorsement", "included"), [
    ("", False),
    ("#5A Rent or Lease Inc. 0", True),
    ("#5 Rent or Lease Inc. 0", True),
    ("#5 Another Endorsement Inc. 0", False),
])
def test_rewrite_owned_preview_preserves_rated_carrier_and_optional_coverage_rules(monkeypatch, lease_endorsement, included):
    from app.services.policy.rewrite_auto import quote_preview

    pages = [
        "Vehicle 1 of 1 | Private Passenger - 2020 HONDA CIVIC (123)\n"
        "Private Passenger 1HGCM82633A004352\nCoverages\nBodily Injury (2,000,000)\n",
        "Test Carrier\nQ1 | New Business | Effective Date: 11/05/2026\n"
        "Vehicles TOTALS\nPrivate Passenger - 2020 HONDA CIVIC (123) $1,200\n"
        "Total Premium $1,200.00\nBodily Injury 2 M 50 50\n"
        "Direct Compensation 0 20 20\nAccident Benefits 30 30\n"
        "Uninsured Automobile 1 1\n#44 Family Protection 2 M 5 5\n"
        f"{lease_endorsement}\n"
        "1 of 1 | 2020 HONDA CIVIC (123)\n",
    ]
    monkeypatch.setattr(quote_preview.pdfplumber, "open", lambda _: nullcontext(
        SimpleNamespace(pages=[SimpleNamespace(extract_words=lambda: []) for _ in pages])
    ))
    result = quote_preview.build_auto_quote_preview({
        "vehicles": [{}], "drivers": [], "prospect_info": {},
        "metadata": {"pages_text": pages},
    }, "unused.pdf")
    assert result["carrier"] == "Test Carrier"
    assert result["premium"] == 1200
    assert result["effective_date"] == "2026-11-05"
    coverages = {row["coverage_code"]: row for row in result["vehicles"][0]["coverages"]}
    assert coverages["collision"]["is_waived"] is True
    assert coverages["opcf_5a"]["is_waived"] is not included
    assert any("unrecognized endorsements" in warning for warning in result["warnings"]) is (
        lease_endorsement == "#5 Another Endorsement Inc. 0"
    )
    assert coverages["opcf_43"]["is_waived"] is True
    assert coverages["opcf_44"]["limit_amount"] == 2000000
    benefits = json.loads(coverages["accident_benefits"]["notes"])
    assert benefits["dependant_care"] == "none"
    assert benefits["housekeeping"] == "none"
    assert benefits["med_rehab_upgrade"] == "none"


def test_rewrite_preview_attaches_next_page_vehicle1_breakdown_and_pembridge_variants(monkeypatch):
    from app.services.policy.rewrite_auto import quote_preview

    pages = [
        "Vehicle 1 of 2 | Private Passenger - 2001 VOLVO S60 2.4 4DR (067900)\n"
        "Private Passenger YV1RS61R212013074\nDrivers\nAlex Test (Prn)\nCoverages\n"
        "Bodily Injury (1,000,000)\n- Dependant Care (75)\n- Lost Education Expenses (0)\n",
        "Vehicle 2 of 2 | Private Passenger - 1998 FORD MUSTANG GT 2DR (327200)\n"
        "Private Passenger 1FAFP42XXWF218367\nDrivers\nSam Test (Prn)\nCoverages\n"
        "Bodily Injury (1,000,000)\n",
        "Driver 1 of 2 | Alex Test\n07/05/1961 Single Female Spouse\n"
        "Birth Date Marital Status Gender Relationship to Applicant\n"
        "No No G 08/08/1985\nLicence Class Date G\nA00010000000001 ON\n"
        "Licence Number Licence Province Occupation\n"
        "Driver 2 of 2 | Sam Test\n05/14/1991 Married Male Child\n"
        "Birth Date Marital Status Gender Relationship to Applicant\n"
        "No No G2 08/08/2014\nLicence Class Date G\nB00020000000002 QC\n"
        "Licence Number Licence Province Occupation\n",
        # Carrier page 1: policy totals + Vehicle 1 header/MSG only (breakdown pushed to next page)
        "Pembridge\n287039 | New Business | Effective Date: 11/19/2026\n"
        "Vehicles TOTALS\n"
        "Private Passenger - 2001 VOLVO S60 2.4 4DR (067900) $1,351\n"
        "Private Passenger - 1998 FORD MUSTANG GT 2DR (327200) $1,462\n"
        "Annual Premium $2,813.00\nTotal Premium $2,813.00\n"
        "RB RB MISSISSAUGA / Territory 56 RB 14 34 15 9\n"
        "Effective Date Book Territory VRG eff. date DCPD AB Coll Comp\n"
        "Coverage Minor Conviction Protection is not offered by Pembridge\n"
        "Vehicle 1, Claims Forgiveness applied.\n"
        "OPCF 20 - Coverage for Transportation Replacement is not offered on vehicle 1\n"
        "1 of 2 | 2001 VOLVO S60 2.4 4DR (067900)\n",
        # Carrier page 2: Vehicle 1 full breakdown table (no vehicle footer)
        "Operator PRIN. TOTALS\n"
        "Class/Liability/Collision 02/P/P\n"
        "Bodily Injury 1 M 268 268\n"
        "Direct Compensation 0 297 297\n"
        "Accident Benefits 651 651\n"
        "Uninsured Automobile 8 8\n"
        "#20 Loss of Use 1,500 0\n"
        "#44 Family Protection 1 M 7 7\n"
        "Accident Waiver 0 0\n"
        "Minor Conviction Protection 0\n"
        "OPCF 47R - Optional Accident Benefits Endorsement 0 0\n"
        "Optional Accident Benefits (Total $120)\n"
        "Death 50K / 20K 4 4\n"
        "Funeral 6,000 1 1\n"
        "Damage to Personal Items (clothing, glasses, hearing aids, 2 2\netc.)\n"
        "Additional Catastrophic Impairment - Medical, 0 0\nRehabilitation, and Attendant Care (Increased)\n"
        "Dependant Care (75)* 1 1\n"
        "Lost Education Expenses 1 1\n"
        "Income Replacement 800 85 85\n"
        "Total Premium $1,351.00 $1,351.00\n",
        # Carrier page 3: Vehicle 2 header, MSG, and breakdown
        "RB RB MISSISSAUGA / Territory 56 RB 9 31 14 11\n"
        "Effective Date Book Territory VRG eff. date DCPD AB Coll Comp\n"
        "Vehicle 2, is ineligible for Claims Forgiveness\n"
        "OPCF 20 - Coverage for Transportation Replacement is not offered on vehicle 2\n"
        "Coverage Minor Conviction Protection is not offered by Pembridge\n"
        "Operator PRIN. TOTALS\n"
        "Class/Liability/Collision 01/0/0\n"
        "Bodily Injury 1 M 466 466\n"
        "Direct Compensation 0 417 417\n"
        "Accident Benefits 456 456\n"
        "Uninsured Automobile 8 8\n"
        "#20 Loss of Use 1,500 0\n"
        "#44 Family Protection 1 M 7 7\n"
        "Accident Waiver 0\n"
        "Minor Conviction Protection 0\n"
        "OPCF 47R - Optional Accident Benefits Endorsement 0 0\n"
        "Optional Accident Benefits (Total $108)\n"
        "Dependant Care (75)* 1 1\n"
        "Lost Education Expenses 1 1\n"
        "Total Premium $1,462.00 $1,462.00\n"
        "2 of 2 | 1998 FORD MUSTANG GT 2DR (327200)\n",
    ]
    driver_page_words = [
        {"text": "Driver", "top": 100, "x0": 40},
        {"text": "1", "top": 100, "x0": 70},
        {"text": "of", "top": 100, "x0": 80},
        {"text": "A00010000000001", "top": 180, "x0": 40},
        {"text": "ON", "top": 180, "x0": 160},
        {"text": "Number", "top": 192, "x0": 70},
        {"text": "Driver", "top": 320, "x0": 40},
        {"text": "2", "top": 320, "x0": 70},
        {"text": "of", "top": 320, "x0": 80},
        {"text": "B00020000000002", "top": 400, "x0": 40},
        {"text": "QC", "top": 400, "x0": 160},
        {"text": "Number", "top": 412, "x0": 70},
    ]
    fake_pages = [
        SimpleNamespace(extract_words=(lambda w=driver_page_words: w) if i == 2 else (lambda: []))
        for i in range(len(pages))
    ]
    monkeypatch.setattr(quote_preview.pdfplumber, "open", lambda _: nullcontext(SimpleNamespace(pages=fake_pages)))
    result = quote_preview.build_auto_quote_preview({
        "vehicles": [{}, {}],
        "drivers": [
            {"first_name": "Alex", "last_name": "Test", "license_number": "A0001-00000-00001",
             "claims": [], "convictions": [], "lapses": []},
            {"first_name": "Sam", "last_name": "Test", "license_number": "B0002-00000-00002",
             "claims": [], "convictions": [], "lapses": []},
        ],
        "prospect_info": {},
        "metadata": {"pages_text": pages},
    }, "unused.pdf")

    assert result["carrier"] == "Pembridge"
    assert result["premium"] == 2813
    assert result["warnings"] == []

    v1, v2 = result["vehicles"]
    assert (v1["vehicle_premium"], v1["class_rating"], v1["liability_star"], v1["collision_star"]) == (1351, "02", "P", "P")
    assert (v2["vehicle_premium"], v2["class_rating"], v2["liability_star"], v2["collision_star"]) == (1462, "01", "0", "0")

    v1_cov = {row["coverage_code"]: row for row in v1["coverages"]}
    v2_cov = {row["coverage_code"]: row for row in v2["coverages"]}
    assert v1_cov["tpl"]["limit_amount"] == 1000000 and not v1_cov["tpl"].get("is_unrecorded")
    assert v1_cov["tpl"]["quoted_premium"] == 268.0
    assert v1_cov["tpl"]["quoted_premium_breakdown"] == {"bodily_injury": 268.0}
    assert v1_cov["dcpd"]["quoted_premium"] == 297.0
    assert v1_cov["opcf_44"]["quoted_premium"] == 7.0
    assert v1_cov["uninsured"]["quoted_premium"] == 8.0
    assert v1_cov["accident_benefits"]["quoted_premium"] == 771.0
    assert v1_cov["accident_benefits"]["quoted_premium_breakdown"] == {
        "base": 651.0,
        "optional_total": 120.0,
        "income_replacement": 85.0,
        "funeral": 1.0,
        "dependant_care": 1.0,
        "lost_education": 1.0,
        "death_benefit": 4.0,
        "personal_items": 2.0,
        "med_rehab_catastrophic": 0.0,
    }
    assert v1_cov["loss_of_use"]["is_waived"] is True and v1_cov["loss_of_use"]["quoted_premium"] is None
    assert v1_cov["conviction_protection"]["is_waived"] is True and v1_cov["conviction_protection"]["quoted_premium"] is None
    assert v1_cov["accident_forgiveness"]["is_waived"] is False and v1_cov["accident_forgiveness"]["quoted_premium"] == 0.0
    assert v2_cov["loss_of_use"]["is_waived"] is True and v2_cov["loss_of_use"]["quoted_premium"] is None
    assert v2_cov["conviction_protection"]["is_waived"] is True and v2_cov["conviction_protection"]["quoted_premium"] is None
    assert v2_cov["accident_forgiveness"]["is_waived"] is True and v2_cov["accident_forgiveness"]["quoted_premium"] is None
    assert v2_cov["tpl"]["quoted_premium"] == 466.0
    assert v2_cov["dcpd"]["quoted_premium"] == 417.0
    assert v2_cov["accident_benefits"]["quoted_premium"] == 564.0

    from app.api.policy_rewrite_schemas import RewriteAutoCoverageInputSchema
    loaded_ab = RewriteAutoCoverageInputSchema().load({
        "coverage_code": "accident_benefits",
        "state": "included",
        "quoted_premium": v1_cov["accident_benefits"]["quoted_premium"],
        "quoted_premium_breakdown": v1_cov["accident_benefits"]["quoted_premium_breakdown"],
        "notes": v1_cov["accident_benefits"]["notes"],
    })
    assert loaded_ab["quoted_premium"] == Decimal("771.00")
    assert loaded_ab["quoted_premium_breakdown"]["income_replacement"] == Decimal("85.00")

    for cov in (v1_cov, v2_cov):
        ab = json.loads(cov["accident_benefits"]["notes"])
        assert ab["dependant_care"] == "150"
        assert ab["lost_education"] == "15k"

    assert [(d["first_name"], d["licence_class"], d["licence_province"]) for d in result["drivers"]] == [
        ("Alex", "G", "ON"),
        ("Sam", "G2", "QC"),
    ]


def test_rewrite_preview_still_flags_unfamiliar_lost_education_limit(monkeypatch):
    from app.services.policy.rewrite_auto import quote_preview

    pages = [
        "Vehicle 1 of 1 | Private Passenger - 2020 HONDA CIVIC (123)\nCoverages\nBodily Injury (1,000,000)\n",
        "Test Carrier\nQ1 | New Business | Effective Date: 11/05/2026\n"
        "Total Premium $1,200.00\nClass/Liability/Collision 01/4/4\n"
        "Bodily Injury 1 M 50 50\nDirect Compensation 0 20 20\nAccident Benefits 30 30\n"
        "Uninsured Automobile 1 1\nLost Education Expenses 25,000 5 5\n"
        "Total Premium $1,200.00 $1,200.00\n1 of 1 | 2020 HONDA CIVIC (123)\n",
    ]
    monkeypatch.setattr(quote_preview.pdfplumber, "open", lambda _: nullcontext(
        SimpleNamespace(pages=[SimpleNamespace(extract_words=lambda: []) for _ in pages])
    ))
    result = quote_preview.build_auto_quote_preview({
        "vehicles": [{}], "drivers": [], "prospect_info": {},
        "metadata": {"pages_text": pages},
    }, "unused.pdf")
    cov = {row["coverage_code"]: row for row in result["vehicles"][0]["coverages"]}
    assert json.loads(cov["accident_benefits"]["notes"])["lost_education"] == "25000"
    assert any("unfamiliar lost education amount: 25000" in w for w in result["warnings"])


def test_rewrite_preview_parses_endorsement_packages_combos_and_bundled_coverages(monkeypatch):
    from app.services.policy.rewrite_auto import quote_preview
    from app.services.policy.rewrite_auto.pak_catalogue import PAK_DEFINITIONS
    from app.api.policy_rewrite_schemas import RewriteAutoContractInputSchema

    assert set(PAK_DEFINITIONS) == {
        *(f"PAK{n}" for n in range(1, 15)),
        "PAKC1",
        "PAKC2",
        "EVP",
    }

    def run_detail(pak_block):
        pages = [
            "Vehicle 1 of 1 | Private Passenger - 2022 NISSAN FRONTIER (123)\n"
            "Private Passenger 1N6ED1EK8NN671840\nCoverages\nBodily Injury (2,000,000)\n",
            "Aviva\n10030802 | New Business | Effective Date: 10/24/2026\n"
            "Vehicles TOTALS\nPrivate Passenger - 2022 NISSAN FRONTIER (123) $1,798\n"
            "Total Premium $1,798.00\nOperator PRIN. TOTALS\nClass/Liability/Collision 01/9/9\n"
            "Bodily Injury 2 M 155 155\nDirect Compensation 0 354 354\nAccident Benefits 95 95\n"
            "All Perils 1,000 756 756\nUninsured Automobile 6 6\n#44 Family Protection 2 M 21 21\n"
            f"{pak_block}\n"
            "Total Premium $1,798.00 $1,798.00\n1 of 1 | 2022 NISSAN FRONTIER (123)\n",
        ]
        monkeypatch.setattr(quote_preview.pdfplumber, "open", lambda _: nullcontext(
            SimpleNamespace(pages=[SimpleNamespace(extract_words=lambda: []) for _ in pages])
        ))
        return quote_preview.build_auto_quote_preview({
            "vehicles": [{}], "drivers": [], "prospect_info": {},
            "metadata": {"pages_text": pages},
        }, "unused.pdf")

    # 1. Aviva-style PAK6 with sub-lines
    aviva = run_detail("20/27 PAK6 140 140\n#20 Loss of Use 5,000\n#27 Liab to Unowned Veh. 75K")
    assert aviva["warnings"] == []
    assert aviva["vehicles"][0]["packages"] == ["20/27 PAK6 140 140"]
    assert aviva["vehicles"][0]["endorsement_packages"] == [{
        "code": "PAK6",
        "label": "20/27",
        "items": ["20", "27"],
        "coverage_codes": ["loss_of_use", "opcf27"],
        "quoted_premium": 140.0,
    }]
    aviva_cov = {row["coverage_code"]: row for row in aviva["vehicles"][0]["coverages"]}
    assert aviva_cov["loss_of_use"]["limit_amount"] == 5000.0
    assert aviva_cov["loss_of_use"]["quoted_premium"] is None
    assert aviva_cov["opcf27"]["limit_amount"] == 75000.0
    assert aviva_cov["opcf27"]["quoted_premium"] is None

    # 2. Multi-combo PAK8 with #35 and #43R (no spurious unrecognized warning)
    pak8 = run_detail(
        "Grand Touring PAK8 215 215\n"
        "#20 Loss of Use 5,000\n#27 Liab to Unowned Veh. 75K\n"
        "#35 Emergency Service 50\n#43R Limited Waiver of Depreciation 24 months"
    )
    assert pak8["warnings"] == []
    assert pak8["vehicles"][0]["endorsement_packages"] == [{
        "code": "PAK8",
        "label": "Grand Touring",
        "items": ["20", "27", "35", "43R"],
        "coverage_codes": ["loss_of_use", "opcf27", "opcf_43"],
        "quoted_premium": 215.0,
    }]
    pak8_cov = {row["coverage_code"]: row for row in pak8["vehicles"][0]["coverages"]}
    assert pak8_cov["opcf_43"]["is_waived"] is False
    assert pak8_cov["opcf_43"]["notes"] == "24"

    # 3. PAKC1, PAKC2, and EVP without sub-lines still activate bundled catalogued coverages
    pakc1 = run_detail("Opt Bundle PAKC1 95 95")
    assert pakc1["vehicles"][0]["endorsement_packages"] == [{
        "code": "PAKC1",
        "label": "Opt Bundle",
        "items": ["ACCW", "20", "26"],
        "coverage_codes": ["accident_forgiveness", "loss_of_use"],
        "quoted_premium": 95.0,
    }]
    pakc1_cov = {row["coverage_code"]: row for row in pakc1["vehicles"][0]["coverages"]}
    assert pakc1_cov["accident_forgiveness"]["is_waived"] is False
    assert pakc1_cov["loss_of_use"]["is_waived"] is False

    evp = run_detail("Enhanced Value EVP 110 110\n#2 Drive Other Auto\n#27 Liab to Unowned Veh. 50K\n#35 Emergency Service")
    assert evp["warnings"] == []
    assert evp["vehicles"][0]["endorsement_packages"] == [{
        "code": "EVP",
        "label": "Enhanced Value",
        "items": ["2", "27", "35"],
        "coverage_codes": ["opcf27"],
        "quoted_premium": 110.0,
    }]

    # 4. Schema validation normalizes code/items and rejects unknown or duplicate PAKs
    loaded = RewriteAutoContractInputSchema().load({
        "vehicles": [{
            "vehicle_key": "veh-1",
            "year": 2022,
            "make": "Nissan",
            "model": "Frontier",
            "endorsement_packages": [{
                "code": "pak14",
                "label": " 2/20/27/43r ",
                "items": ["2", "20", "27", "43r"],
                "coverage_codes": ["loss_of_use", "opcf27", "opcf_43"],
                "quoted_premium": 190,
            }],
        }],
        "drivers": [],
    })
    assert loaded["vehicles"][0]["endorsement_packages"] == [{
        "code": "PAK14",
        "label": "2/20/27/43r",
        "items": ["2", "20", "27", "43R"],
        "coverage_codes": ["loss_of_use", "opcf27", "opcf_43"],
        "quoted_premium": Decimal("190.00"),
    }]
    with pytest.raises(ValidationError):
        RewriteAutoContractInputSchema().load({
            "vehicles": [{
                "vehicle_key": "veh-1",
                "year": 2022,
                "make": "Nissan",
                "model": "Frontier",
                "endorsement_packages": [{"code": "PAK99"}],
            }],
        })
    with pytest.raises(ValidationError):
        RewriteAutoContractInputSchema().load({
            "vehicles": [{
                "vehicle_key": "veh-1",
                "year": 2022,
                "make": "Nissan",
                "model": "Frontier",
                "endorsement_packages": [{"code": "PAK6"}, {"code": "PAK6"}],
            }],
        })


def test_rewrite_reference_services_are_independent():
    import ast
    import app.api.policy_rewrite_schemas as schemas
    from app.services.policy import rewrite_auto

    files = [
        Path(schemas.__file__),
        Path(schemas.__file__).with_name("policy_rewrite.py"),
        *Path(rewrite_auto.__file__).parent.glob("*.py"),
    ]
    for path in files:
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.ImportFrom):
                assert not (node.module or "").startswith((
                    "app.services.auto_policy", "app.services.applied_systems_auto_extractor",
                    "app.api.auto_policy", "app.api.schemas",
                )), path


def test_rewrite_reference_endpoints_use_owned_services_and_do_not_create_records(
    compat_asgi_client, db, admin_headers, monkeypatch
):
    from app.services.auto_policy import quote_preview as legacy_preview
    from app.services.policy.rewrite_auto import quote_preview, coverage_catalogue
    from app.services.auto_policy.coverage_catalogue import get_coverage_catalogue as legacy_catalogue

    assert quote_preview.parse_auto_quote_preview is not legacy_preview.parse_auto_quote_preview
    assert coverage_catalogue.get_coverage_catalogue is not legacy_catalogue
    client = compat_asgi_client
    parsed = {"schema_version": 2, "vehicles": [], "drivers": [], "carrier": "Test"}
    captured_paths = []

    def parse(path):
        captured_paths.append(path)
        assert Path(path).read_bytes() == b"test pdf"
        return parsed

    monkeypatch.setattr(quote_preview, "parse_auto_quote_preview", parse)
    counts = tuple(model.query.count() for model in (
        models.PolicyRewriteQuote, models.PolicyTerm, models.AutoPolicy,
    ))
    response = client.post(
        "/api/policy-rewrite/auto/parse-quote",
        data={"file": (io.BytesIO(b"test pdf"), "quote.pdf")},
        headers=admin_headers,
    )
    assert response.status_code == 200
    assert response.json["data"] == parsed
    assert captured_paths and not Path(captured_paths[0]).exists()
    assert counts == tuple(model.query.count() for model in (
        models.PolicyRewriteQuote, models.PolicyTerm, models.AutoPolicy,
    ))
    response = client.get(
        "/api/policy-rewrite/auto/coverage-catalogue?effective_date=2026-07-01&ownership=leased",
        headers=admin_headers,
    )
    assert response.status_code == 200
    assert response.json["data"] == coverage_catalogue.get_coverage_catalogue(date(2026, 7, 1), "leased")
    invalid = client.get(
        "/api/policy-rewrite/auto/coverage-catalogue?effective_date=2010-01-01",
        headers=admin_headers,
    )
    assert invalid.status_code == 422
    assert invalid.json["success"] is False


def test_rewrite_pdf_error_is_explicit_and_cleans_temporary_file(compat_asgi_client, admin_headers, monkeypatch):
    from app.services.policy.rewrite_auto import quote_preview

    captured_paths = []

    def fail(path):
        captured_paths.append(path)
        raise ValueError("No readable Auto quote.")

    monkeypatch.setattr(quote_preview, "parse_auto_quote_preview", fail)
    response = compat_asgi_client.post(
        "/api/policy-rewrite/auto/parse-quote",
        data={"file": (io.BytesIO(b"bad pdf"), "quote.pdf")},
        headers=admin_headers,
    )
    assert response.status_code == 400
    assert response.json["message"] == "No readable Auto quote."
    assert captured_paths and not Path(captured_paths[0]).exists()


@pytest.mark.parametrize("path", [
    "/api/policy-rewrite/auto/coverage-catalogue?effective_date=2026-07-01",
    "/api/policy-rewrite/auto/members/1/driver-history",
])
def test_rewrite_reference_reads_require_authentication(compat_asgi_client, path):
    assert compat_asgi_client.get(path).status_code == 401


def test_rewrite_member_history_bridge_is_read_only_and_preserves_ambiguity(
    compat_asgi_client, db, admin_headers
):
    account = make_account(db)
    member = make_member(db, account)
    policy = make_auto_policy(db, client_customer_code=account.customer_code)
    source = models.AutoDriver(
        auto_policy_id=policy.id, member_id=member.id,
        first_name="Jane", last_name="Doe",
        licence_number="A123", added_date=date(2026, 1, 1),
        suspensions=[{"date": "2025-01-01", "duration_months": 0}],
        vehicle_assignments=[],
    )
    db.session.add(source)
    db.session.commit()
    client = compat_asgi_client
    path = f"/api/policy-rewrite/auto/members/{member.id}/driver-history"
    response = client.get(path, headers=admin_headers)
    assert response.status_code == 200
    assert response.json["data"]["licence_number"] == "A123"
    assert response.json["data"]["suspensions"] == source.suspensions
    assert response.json["data"]["vehicle_assignments"] == []
    assert client.get(path + "?exclude_id=invalid", headers=admin_headers).status_code == 422
    assert client.get(path + f"?exclude_id={source.id}", headers=admin_headers).json["data"] is None

    other = models.AutoDriver(
        auto_policy_id=policy.id, member_id=member.id,
        first_name="Jane", last_name="Doe",
        licence_number="B456", added_date=date(2026, 1, 1),
    )
    db.session.add(other)
    db.session.commit()
    response = client.get(path, headers=admin_headers)
    assert response.json["data"] is None
    assert {row["licence_number"] for row in response.json["candidates"]} == {"A123", "B456"}
    db.session.refresh(source)
    assert source.licence_number == "A123"
    assert models.AutoDriver.query.count() == 2
    assert models.PolicyRewriteQuote.query.count() == 0


def _rewrite_auto_setup(db, make_user, *, enrolled=True):
    brokerage = models.Brokerage(name="Rewrite test brokerage")
    db.session.add(brokerage)
    db.session.flush()
    branch = make_branch(db, brokerage=brokerage)
    writer = make_user(
        email="rewrite-writer@example.test",
        brokerage_id=brokerage.id,
        branch_id=branch.id,
    )
    account = make_account(
        db,
        brokerage_id=brokerage.id,
        branch_id=branch.id,
        writing_user_id=writer.id,
        policy_rewrite_enabled=enrolled,
    )
    member = make_member(db, account)
    company = models.InsuranceCompany(name="Rewrite test insurer")
    lob = models.LineOfBusiness(
        name="Rewrite Auto",
        coverage_type="auto",
        business_segment="personal",
    )
    db.session.add_all([company, lob])
    db.session.flush()
    company_agreement = models.CommissionCompanyAgreement(
        insurance_company_id=company.id,
        line_of_business_id=lob.id,
        transaction_types="NBS",
        commission_rate=Decimal("0.12"),
        effective_date=date(2020, 1, 1),
    )
    brokerage_agreement = models.BrokerageBranchAgreement(
        brokerage_id=brokerage.id,
        branch_id=branch.id,
        transaction_type="NBS",
        brokerage_percentage=Decimal("10"),
    )
    user_agreement = models.UserCommissionAgreement(
        branch_id=branch.id,
        user_id=writer.id,
        transaction_type="NBS",
        user_percentage=Decimal("60"),
    )
    setting = models.SystemSettings(
        key="policy_rewrite.enabled",
        value="true",
        value_type="bool",
        category="system",
        description="Global policy rewrite pilot switch.",
        is_editable=True,
    )
    db.session.add_all([
        company_agreement,
        brokerage_agreement,
        user_agreement,
        setting,
    ])
    db.session.commit()
    return account, member, company, lob, company_agreement


def test_quote_options_are_filtered_by_registered_coverage_type(
    compat_asgi_client, db, make_user, admin_headers
):
    account, _member, company, auto_lob, _auto_agreement = _rewrite_auto_setup(db, make_user)
    home_lob = models.LineOfBusiness(
        name="Rewrite Home",
        coverage_type="home",
        business_segment="personal",
    )
    db.session.add(home_lob)
    db.session.flush()
    home_agreement = models.CommissionCompanyAgreement(
        insurance_company_id=company.id,
        line_of_business_id=home_lob.id,
        transaction_types="NBS",
        commission_rate=Decimal("0.12"),
        effective_date=date(2020, 1, 1),
    )
    db.session.add(home_agreement)
    db.session.commit()
    path = f"/api/accounts/{account.customer_code}/policy-rewrite/quote-options"

    home = compat_asgi_client.get(
        path,
        query_string={"coverage_type": "home", "start_date": "2026-12-01"},
        headers=admin_headers,
    )
    assert home.status_code == 200
    assert home.json["data"]["lines_of_business"] == [
        {"id": home_lob.id, "name": home_lob.name}
    ]
    assert [row["id"] for row in home.json["data"]["agreements"]] == [home_agreement.id]
    assert home.json["data"]["agreements"][0]["eligible"] is True

    auto = compat_asgi_client.get(
        path,
        query_string={"coverage_type": "auto", "start_date": "2026-12-01"},
        headers=admin_headers,
    )
    assert auto.status_code == 200
    assert auto.json["data"]["lines_of_business"] == [
        {"id": auto_lob.id, "name": auto_lob.name}
    ]
    assert [row["id"] for row in auto.json["data"]["agreements"]] != [home_agreement.id]

    unsupported = compat_asgi_client.get(
        path,
        query_string={"coverage_type": "fleet", "start_date": "2026-12-01"},
        headers=admin_headers,
    )
    assert unsupported.status_code == 422


def _quote_payload(member, company, lob, agreement, **overrides):
    payload = {
        "insurance_company_id": company.id,
        "line_of_business_id": lob.id,
        "commission_agreement_id": agreement.id,
        "start_date": "2026-12-01",
        "expiry_date": "2027-12-01",
        "named_insured_ids": [member.id],
        "contract_data": {
            "vehicles": [{
                "vehicle_key": "vehicle-1",
                "year": 2022,
                "make": "Honda",
                "model": "Civic",
                "coverages": [{
                    "coverage_code": "collision",
                    "state": "unknown",
                }],
            }],
            "drivers": [{
                "member_id": member.id,
                "role": "principal",
                "principal_vehicle_key": "vehicle-1",
            }],
        },
        "policy_number": "RW-AUTO-001",
        "premium": "0.00",
    }
    payload.update(overrides)
    return payload


def _financial_policy(
    app, db, make_user, headers, *, premium="6611.00", issue=True, statement_month=None,
):
    from tests.conftest import compat_client_for

    account, member, company, lob, agreement = _rewrite_auto_setup(db, make_user)
    agreement.commission_rate = Decimal("0.1250")
    models.UserCommissionAgreement.query.one().user_percentage = Decimal("65")
    db.session.commit()
    client = compat_client_for(app)
    base = f"/api/accounts/{account.customer_code}/policy-rewrite/quotes"
    response = client.post(
        base,
        json=_quote_payload(
            member, company, lob, agreement, premium=premium, statement_month=statement_month,
        ),
        headers=headers,
    )
    assert response.status_code == 201, response.json
    quote = response.json["data"]
    assert quote["coverage_type"] == "auto"
    path = f"{base}/{quote['id']}"
    if issue:
        assert client.post(
            f"{path}/review", json={"version": quote["version"]}, headers=headers,
        ).status_code == 200
        response = client.post(
            f"{path}/issue", json={"version": quote["version"]}, headers=headers,
        )
        assert response.status_code == 200, response.json
        quote = response.json["data"]
    return client, path, quote, account, agreement


@pytest.mark.parametrize("coverage_type", ["auto", "home"])
def test_prospect_pdf_intake_creates_only_rewrite_records(
    compat_asgi_client, db, make_user, coverage_type,
):
    from tests.auth_support import established_session_headers

    account, member, company, lob, agreement = _rewrite_auto_setup(db, make_user)
    writer = db.session.get(models.User, account.writing_user_id)
    writer_headers = established_session_headers(writer)
    lob.coverage_type = coverage_type
    db.session.commit()
    quote_payload = _quote_payload(member, company, lob, agreement)
    quote_payload.pop("named_insured_ids")
    if coverage_type == "home":
        quote_payload["contract_data"] = {
            "schema_version": 2, "locations": [{
                "location_id": "home-1", "policy_type": "homeowner",
                "property": {"risk_address": "10 Example Street", "risk_city": "Toronto"},
                "coverages": [],
            }],
        }
    else:
        quote_payload["contract_data"]["drivers"][0].pop("member_id")
    before = {
        model: model.query.count()
        for model in (models.Policy, models.PolicyTerm, models.AutoPolicy, models.HomePolicy)
    }
    response = compat_asgi_client.post(
        "/api/policy-rewrite/prospects/import-quote",
        json={
            "coverage_type": coverage_type, "account_name": "Example Prospect",
            "members": [{"key": "insured", "first_name": "Example", "last_name": "Prospect",
                         "phones": [{"type": "home", "number": "4165550123"}]}],
            "named_insured_key": "insured",
            "driver_member_keys": ["insured"] if coverage_type == "auto" else [],
            "quote": quote_payload,
        }, headers=writer_headers,
    )
    assert response.status_code == 201, response.json
    result = response.json["data"]
    created_account = db.session.get(models.Account, result["customer_code"])
    assert created_account.is_prospect
    assert created_account.writing_user_id == writer.id
    quote = result["quote"]
    assert quote["status"] == "quote" and quote["coverage_type"] == coverage_type
    insured_id = quote["named_insureds"][0]["member_id"]
    assert db.session.get(models.AccountMember, insured_id).phones[0]["number"] == "4165550123"
    if coverage_type == "auto":
        assert quote["contract_data"]["drivers"][0]["member_id"] == insured_id
    else:
        assert quote["contract_data"]["locations"][0]["property"]["risk_address"] == "10 Example Street"
    assert {model: model.query.count() for model in before} == before
    assert models.PolicyRewriteTransaction.query.count() == 0


def test_prospect_rewrite_import_rolls_back_identities_when_quote_validation_fails(
    compat_asgi_client, db, make_user,
):
    from tests.auth_support import established_session_headers

    account, member, company, lob, agreement = _rewrite_auto_setup(db, make_user)
    writer = db.session.get(models.User, account.writing_user_id)
    writer_headers = established_session_headers(writer)
    quote = _quote_payload(member, company, lob, agreement)
    quote.pop("named_insured_ids")
    quote["commission_agreement_id"] = agreement.id + 10000
    before = (models.Account.query.count(), models.AccountMember.query.count(), models.AccountMemberLink.query.count())
    response = compat_asgi_client.post(
        "/api/policy-rewrite/prospects/import-quote",
        json={
            "coverage_type": "auto", "account_name": "Rolled Back Prospect",
            "members": [{"key": "new", "first_name": "New", "last_name": "Person"}],
            "named_insured_key": "new", "driver_member_keys": ["new"], "quote": quote,
        }, headers=writer_headers,
    )
    assert response.status_code == 422, response.json
    assert (models.Account.query.count(), models.AccountMember.query.count(), models.AccountMemberLink.query.count()) == before
    assert models.PolicyRewriteQuote.query.count() == 0


@pytest.mark.parametrize("enrolled,stale", [(False, False), (True, True)])
def test_prospect_rewrite_import_ignores_enrollment_but_checks_contact_versions(
    compat_asgi_client, db, make_user, admin_headers, enrolled, stale,
):
    account, member, company, lob, agreement = _rewrite_auto_setup(db, make_user, enrolled=enrolled)
    quote = _quote_payload(member, company, lob, agreement)
    quote.pop("named_insured_ids")
    command = {"key": "existing", "member_id": member.id}
    if stale:
        command.update({"merge_contacts": True, "member_version": member.version + 1,
                        "emails": [{"type": "personal", "email": "new@example.test"}]})
    original = (member.emails, member.version, account.version)
    response = compat_asgi_client.post(
        "/api/policy-rewrite/prospects/import-quote",
        json={
            "coverage_type": "auto", "existing_customer_code": account.customer_code,
            "members": [command], "named_insured_key": "existing",
            "driver_member_keys": ["existing"], "quote": quote,
        }, headers=admin_headers,
    )
    assert response.status_code == (409 if stale else 201), response.json
    db.session.expire_all()
    assert (member.emails, member.version) == original[:2]
    if stale:
        assert account.version == original[2]
    assert models.PolicyRewriteQuote.query.count() == (0 if stale else 1)


def test_prospect_rewrite_options_use_creator_ownership_without_creating_an_account(
    compat_asgi_client, db, make_user,
):
    from tests.auth_support import established_session_headers

    account, _, _, _, agreement = _rewrite_auto_setup(db, make_user)
    writer = db.session.get(models.User, account.writing_user_id)
    writer_headers = established_session_headers(writer)
    before = models.Account.query.count()
    response = compat_asgi_client.get(
        "/api/policy-rewrite/prospects/quote-options",
        query_string={"coverage_type": "auto", "start_date": "2026-12-01"},
        headers=writer_headers,
    )
    assert response.status_code == 200, response.json
    assert response.json["data"]["agreements"][0]["id"] == agreement.id
    assert response.json["data"]["agreements"][0]["eligible"] is True
    assert models.Account.query.count() == before


def test_auto_quote_and_snapshots_expose_only_contract_data(app, db, make_user, admin_headers):
    client, path, quote, _, _ = _financial_policy(app, db, make_user, admin_headers, issue=False)
    assert "auto_contract" not in quote
    assert quote["contract_data"]["vehicles"][0]["make"] == "Honda"
    stored = models.PolicyRewriteQuote.query.one()
    assert stored.contract_data == quote["contract_data"]
    assert not hasattr(models.PolicyRewriteQuote, "auto_contract")

    response = client.post(path + "/review", json={"version": quote["version"]}, headers=admin_headers)
    assert response.status_code == 200
    snapshot = models.PolicyRewriteRevision.query.one().contract_snapshot
    assert snapshot["contract_data"] == quote["contract_data"]
    assert "auto_contract" not in snapshot


@pytest.mark.parametrize("include_canonical", [False, True])
def test_quote_create_and_update_reject_auto_contract_alias(
    app, db, make_user, admin_headers, include_canonical,
):
    client, path, quote, account, agreement = _financial_policy(
        app, db, make_user, admin_headers, issue=False,
    )
    payload = _quote_payload(
        models.AccountMember.query.one(), models.InsuranceCompany.query.one(),
        models.LineOfBusiness.query.one(), agreement,
    )
    payload["auto_contract"] = payload["contract_data"]
    if not include_canonical:
        payload.pop("contract_data")
    base = f"/api/accounts/{account.customer_code}/policy-rewrite/quotes"
    response = client.post(base, json=payload, headers=admin_headers)
    assert response.status_code == 422
    assert "auto_contract" in response.json["details"]
    payload["version"] = quote["version"]
    response = client.put(path, json=payload, headers=admin_headers)
    assert response.status_code == 422
    assert "auto_contract" in response.json["details"]
    assert models.PolicyRewriteQuote.query.count() == 1
    assert models.PolicyRewriteQuote.query.one().version == quote["version"]


def test_auto_quote_api_routes_are_not_registered(app, asgi_app):
    flask_rules = [rule.rule for rule in app.url_map.iter_rules()]
    openapi_paths = set(asgi_app.openapi()["paths"].keys())
    assert not any("/policy-rewrite/auto-quotes" in rule for rule in flask_rules)
    assert not any("/policy-rewrite/auto-quotes" in path for path in openapi_paths)
    assert "/api/accounts/{customer_code}/policy-rewrite/quotes" in openapi_paths


@pytest.mark.parametrize("vehicles", [[None], ["not a vehicle"]])
def test_generic_quote_validates_contract_shape_before_term_rules(
    app, db, make_user, admin_headers, vehicles,
):
    client, path, quote, account, agreement = _financial_policy(
        app, db, make_user, admin_headers, issue=False,
    )
    payload = _quote_payload(
        models.AccountMember.query.one(), models.InsuranceCompany.query.one(),
        models.LineOfBusiness.query.one(), agreement,
    )
    payload["contract_data"]["vehicles"] = vehicles
    base = f"/api/accounts/{account.customer_code}/policy-rewrite/quotes"
    response = client.post(base, json=payload, headers=admin_headers)
    assert response.status_code == 422, response.json
    assert "Invalid Auto contract data" in response.json["message"]
    payload["version"] = quote["version"]
    response = client.put(path, json=payload, headers=admin_headers)
    assert response.status_code == 422, response.json
    assert models.PolicyRewriteQuote.query.count() == 1
    assert models.PolicyRewriteQuote.query.one().version == quote["version"]


def test_withdraw_quote_retains_revisions_and_rejects_repeated_or_issued_withdrawal(app, db, make_user, admin_headers):
    client, path, quote, _, _ = _financial_policy(app, db, make_user, admin_headers, issue=False)
    reviewed = client.post(path + "/review", json={"version": quote["version"]}, headers=admin_headers)
    assert reviewed.status_code == 200
    snapshot = models.PolicyRewriteRevision.query.one().contract_snapshot
    response = client.post(path + "/withdraw", json={"version": quote["version"]}, headers=admin_headers)
    assert response.status_code == 200, response.json
    assert response.json["data"]["quote"]["status"] == "withdrawn"
    assert models.PolicyRewriteRevision.query.one().contract_snapshot == snapshot
    assert models.PolicyRewriteTransaction.query.count() == 0
    assert client.post(path + "/withdraw", json={"version": response.json["data"]["quote"]["version"]}, headers=admin_headers).status_code == 409
    assert models.PolicyRewriteQuote.query.one().status == "withdrawn"

def test_withdraw_issued_quote_is_rejected(app, db, make_user, admin_headers):
    client, path, issued, _, _ = _financial_policy(app, db, make_user, admin_headers)
    response = client.post(path + "/withdraw", json={"version": issued["version"]}, headers=admin_headers)
    assert response.status_code == 409
    assert models.PolicyRewriteQuote.query.filter_by(id=issued["id"]).one().status == "issued"


def test_withdraw_quote_is_account_scoped_and_rolls_back_on_audit_failure(app, db, make_user, admin_headers, monkeypatch):
    from app.routers import policy_rewrite as api
    from tests.auth_support import established_session_headers
    client, path, quote, _, _ = _financial_policy(app, db, make_user, admin_headers, issue=False)
    outside = established_session_headers(make_user(email="quote-withdraw-outside@example.com"))
    endpoint = path + "/withdraw"
    assert client.post(endpoint, json={"version": quote["version"]}, headers=outside).status_code == 404
    assert client.post(endpoint, json={"version": quote["version"]}).status_code == 401
    def fail(*args, **kwargs):
        raise RuntimeError("audit failed")
    monkeypatch.setattr(api, "create_audit_log", fail)
    response = client.post(endpoint, json={"version": quote["version"]}, headers=admin_headers)
    assert response.status_code == 500
    assert models.PolicyRewriteQuote.query.one().status == "quote"
    assert models.PolicyRewriteQuote.query.one().version == quote["version"]


@pytest.mark.parametrize(("financials", "month", "amounts"), [
    (None, None, (None, None, None, None)),
    ({"statement_month": "2027-01"}, "2027-01", (826.38, 82.64, 206.59, 537.15)),
])
def test_issue_explicit_financial_choice_preserves_review_and_overrides_only_transaction_month(
    app, db, make_user, admin_headers, financials, month, amounts,
):
    client, path, quote, _, agreement = _financial_policy(
        app, db, make_user, admin_headers, issue=False, statement_month="2026-12",
    )
    assert client.post(
        f"{path}/review", json={"version": quote["version"]}, headers=admin_headers,
    ).status_code == 200
    review = models.PolicyRewriteRevision.query.one()
    before = json.loads(json.dumps(review.contract_snapshot))
    agreement.commission_rate = Decimal("0.50")
    models.UserCommissionAgreement.query.one().user_percentage = Decimal("20")
    db.session.commit()
    counts = tuple(model.query.count() for model in (
        models.PolicyTerm, models.PolicyTransaction, models.AutoPolicy,
    ))
    payload = {"version": quote["version"], "financials": financials}
    response = client.post(f"{path}/issue", json=payload, headers=admin_headers)
    assert response.status_code == 200, response.json
    issued = response.json["data"]
    assert issued["status"] == "issued"
    assert issued["version"] == quote["version"] + 1
    assert issued["statement_month"] == "2026-12"
    assert issued["premium"] == quote["premium"]
    transaction = issued["transaction"]
    assert transaction["statement_month"] == month
    assert transaction["status"] == ("confirmed" if month else "pending")
    assert tuple(transaction[field] for field in (
        "gross_commission", "brokerage_amount", "branch_amount", "agent_amount",
    )) == amounts
    assert models.PolicyRewriteTransaction.query.count() == 1
    issue = models.PolicyRewriteRevision.query.filter_by(revision_type="issue").one()
    assert issue.contract_snapshot == review.contract_snapshot == before
    assert tuple(model.query.count() for model in (
        models.PolicyTerm, models.PolicyTransaction, models.AutoPolicy,
    )) == counts
    audit = models.AuditLog.query.filter_by(entity_type="policy_rewrite_transaction").one()
    changes = json.loads(audit.changes)
    assert changes["financial_choice"] == ("finalize" if month else "pending")
    assert changes["statement_month"] == month
    assert changes["previous_version"] == quote["version"]
    assert changes["version"] == issued["version"]
    assert changes["agreement_snapshot"] == quote["commission_basis"]
    assert audit.operator != "anonymous"
    assert client.post(f"{path}/issue", json=payload, headers=admin_headers).status_code == 409
    assert models.PolicyRewriteTransaction.query.count() == 1


@pytest.mark.parametrize("premium", ["0.00", "0.04"])
def test_issue_and_finalize_accepts_zero_and_preserves_cent_rounding(
    app, db, make_user, admin_headers, premium,
):
    client, path, quote, _, _ = _financial_policy(
        app, db, make_user, admin_headers, premium=premium, issue=False,
    )
    client.post(f"{path}/review", json={"version": quote["version"]}, headers=admin_headers)
    response = client.post(
        f"{path}/issue",
        json={"version": quote["version"], "financials": {"statement_month": "2026-11"}},
        headers=admin_headers,
    )
    assert response.status_code == 200, response.json
    transaction = response.json["data"]["transaction"]
    assert transaction["premium"] == float(premium)
    assert transaction["gross_commission"] == (0 if premium == "0.00" else 0.01)
    assert Decimal(str(transaction["gross_commission"])) == sum(
        Decimal(str(transaction[field])) for field in ("brokerage_amount", "branch_amount", "agent_amount")
    )


def test_explicit_pending_issue_can_finalize_later_without_rewriting_review_month(
    app, db, make_user, admin_headers,
):
    client, path, quote, _, _ = _financial_policy(
        app, db, make_user, admin_headers, issue=False, statement_month="2026-12",
    )
    client.post(f"{path}/review", json={"version": quote["version"]}, headers=admin_headers)
    issued = client.post(
        f"{path}/issue", json={"version": quote["version"], "financials": None},
        headers=admin_headers,
    ).json["data"]
    response = client.post(
        f"{path}/finalize-financials",
        json={"version": issued["version"], "statement_month": "2027-01"},
        headers=admin_headers,
    )
    assert response.status_code == 200, response.json
    assert response.json["data"]["transaction"]["id"] == issued["transaction"]["id"]
    assert response.json["data"]["transaction"]["status"] == "confirmed"
    assert response.json["data"]["transaction"]["statement_month"] == "2027-01"
    assert response.json["data"]["transaction"]["gross_commission"] == 826.38
    assert models.PolicyRewriteQuote.query.one().statement_month == "2026-12"
    assert all(
        row.contract_snapshot["statement_month"] == "2026-12"
        for row in models.PolicyRewriteRevision.query.all()
    )


@pytest.mark.parametrize("financials", [None, {"statement_month": "2026-11"}])
def test_issue_choice_still_requires_authorization_current_version_and_review(
    app, db, make_user, admin_headers, auth_headers, test_user, financials,
):
    client, path, quote, _, _ = _financial_policy(app, db, make_user, admin_headers, issue=False)
    payload = {"version": quote["version"], "financials": financials}
    test_user.can_view_all_clients = False
    db.session.commit()
    assert client.post(f"{path}/issue", json=payload).status_code == 401
    assert client.post(f"{path}/issue", json=payload, headers=auth_headers).status_code == 404
    other = make_account(db)
    db.session.commit()
    foreign = f"/api/accounts/{other.customer_code}/policy-rewrite/quotes/{quote['id']}"
    assert client.post(f"{foreign}/issue", json=payload, headers=admin_headers).status_code == 404
    unreviewed = client.post(f"{path}/issue", json=payload, headers=admin_headers)
    assert unreviewed.status_code == 409
    assert "Review the current quote" in unreviewed.json["message"]
    client.post(f"{path}/review", json={"version": quote["version"]}, headers=admin_headers)
    stale = client.post(
        f"{path}/issue", json={**payload, "version": quote["version"] + 1}, headers=admin_headers,
    )
    assert stale.status_code == 409
    assert models.PolicyRewriteQuote.query.one().status == "quote"
    assert models.PolicyRewriteTransaction.query.count() == 0
    assert models.PolicyRewriteRevision.query.count() == 1


@pytest.mark.parametrize("payload", [
    None, [], {}, {"version": True}, {"version": "1"}, {"version": 0},
    {"version": 1, "financials": {}},
    {"version": 1, "financials": True},
    {"version": 1, "financials": {"statement_month": None}},
    {"version": 1, "financials": {"statement_month": "2026-13"}},
    {"version": 1, "financials": {"statement_month": "2026-1"}},
    {"version": 1, "financials": {"statement_month": "2026-11\n"}},
    {"version": 1, "financials": {"statement_month": "2026-11", "premium": 1}},
    {"version": 1, "statement_month": "2026-11"},
])
def test_issue_financial_input_is_strict_and_does_not_issue(
    app, db, make_user, admin_headers, payload,
):
    client, path, quote, _, _ = _financial_policy(app, db, make_user, admin_headers, issue=False)
    audits = models.AuditLog.query.filter(models.AuditLog.entity_type.in_([
        "policy_rewrite_transaction", "policy_rewrite_quote",
    ]))
    audit_count = audits.count()
    response = client.post(f"{path}/issue", json=payload, headers=admin_headers)
    assert response.status_code == 422, response.json
    assert response.json["success"] is False
    current = db.session.get(models.PolicyRewriteQuote, quote["id"])
    assert current.status == "quote"
    assert current.version == quote["version"]
    assert current.issued_at is None
    assert models.PolicyRewriteTransaction.query.count() == models.PolicyRewriteRevision.query.count() == 0
    assert audits.count() == audit_count


@pytest.mark.parametrize("fault", ["invalid_basis", "snapshot_mismatch", "audit_failure"])
def test_issue_and_finalize_rolls_back_issuance_on_financial_or_audit_failure(
    app, db, make_user, admin_headers, monkeypatch, fault,
):
    from sqlalchemy.exc import IntegrityError
    from app.routers import policy_rewrite as routes

    client, path, quote, _, _ = _financial_policy(app, db, make_user, admin_headers, issue=False)
    client.post(f"{path}/review", json={"version": quote["version"]}, headers=admin_headers)
    if fault == "invalid_basis":
        current = db.session.get(models.PolicyRewriteQuote, quote["id"])
        current.commission_basis = {**current.commission_basis, "company": {
            **current.commission_basis["company"], "rate": "NaN",
        }}
        review = models.PolicyRewriteRevision.query.one()
        review.contract_snapshot = {**review.contract_snapshot, "commission_basis": current.commission_basis}
        db.session.commit()
        quote["version"] = current.version
        review.quote_version = current.version
        db.session.commit()
    elif fault == "snapshot_mismatch":
        review = models.PolicyRewriteRevision.query.one()
        review.contract_snapshot = {**review.contract_snapshot, "premium": "999.00"}
        db.session.commit()
    else:
        def fail_audit(*args, **kwargs):
            raise IntegrityError("audit failure", {}, Exception("test audit failure"))
        monkeypatch.setattr(routes, "create_audit_log", fail_audit)
    before = json.loads(json.dumps(models.PolicyRewriteRevision.query.one().contract_snapshot))
    audits = models.AuditLog.query.filter(models.AuditLog.entity_type.in_([
        "policy_rewrite_transaction", "policy_rewrite_quote",
    ]))
    audit_count = audits.count()
    response = client.post(
        f"{path}/issue",
        json={"version": quote["version"], "financials": {"statement_month": "2026-11"}},
        headers=admin_headers,
    )
    assert response.status_code == 409, response.json
    current = db.session.get(models.PolicyRewriteQuote, quote["id"])
    assert current.status == "quote"
    assert current.version == quote["version"]
    assert current.issued_at is None
    assert current.issued_by_user_id is None
    assert models.PolicyRewriteTransaction.query.count() == 0
    assert models.PolicyRewriteRevision.query.count() == 1
    assert models.PolicyRewriteRevision.query.one().contract_snapshot == before
    assert audits.count() == audit_count


@pytest.mark.parametrize(("premium", "amounts"), [
    ("6611.00", (826.38, 82.64, 206.59, 537.15)),
    ("0.00", (0, 0, 0, 0)),
    ("0.04", (0.01, 0, 0, 0.01)),
])
def test_finalize_rewrite_financials_uses_issued_inputs_and_preserves_contract(
    app, db, make_user, admin_headers, premium, amounts,
):
    client, path, quote, account, agreement = _financial_policy(
        app, db, make_user, admin_headers, premium=premium,
    )
    revisions = client.get(f"{path}/revisions", headers=admin_headers).json["data"]["revisions"]
    account.policy_rewrite_enabled = False
    models.SystemSettings.query.filter_by(key="policy_rewrite.enabled").one().set_typed_value(False)
    agreement.commission_rate = Decimal("0.50")
    models.UserCommissionAgreement.query.one().user_percentage = Decimal("20")
    db.session.commit()
    response = client.post(
        f"{path}/finalize-financials",
        json={"version": quote["version"], "statement_month": "2026-11"},
        headers=admin_headers,
    )
    assert response.status_code == 200, response.json
    result = response.json["data"]
    assert result["version"] > quote["version"]
    transaction = result["transaction"]
    assert transaction["id"] == quote["transaction"]["id"]
    assert transaction["status"] == "confirmed"
    assert transaction["premium"] == float(premium)
    assert transaction["statement_month"] == "2026-11"
    assert tuple(transaction[key] for key in (
        "gross_commission", "brokerage_amount", "branch_amount", "agent_amount",
    )) == amounts
    after = client.get(f"{path}/revisions", headers=admin_headers).json["data"]
    assert after["revisions"] == revisions
    assert after["version"] == result["version"]
    assert after["transaction"] == transaction
    current = client.get(path, headers=admin_headers).json["data"]
    assert current["statement_month"] is None
    assert current["premium"] == float(premium)
    assert current["issued_at"] == quote["issued_at"]
    assert current["contract_data"] == quote["contract_data"]
    assert current["commission_basis"] == quote["commission_basis"]
    assert models.PolicyRewriteTransaction.query.count() == 1
    assert models.PolicyTerm.query.count() == models.PolicyTransaction.query.count() == models.AutoPolicy.query.count() == 0
    audit = models.AuditLog.query.filter_by(
        entity_type="policy_rewrite_transaction", operation="update",
    ).one()
    changes = json.loads(audit.changes)
    assert changes["previous_version"] == quote["version"]
    assert changes["version"] == result["version"]
    assert changes["agreement_snapshot"] == quote["commission_basis"]
    assert audit.operator != "anonymous"


@pytest.mark.parametrize("payload", [
    {},
    {"statement_month": "2026-11"},
    {"version": True, "statement_month": "2026-11"},
    {"version": "2", "statement_month": "2026-11"},
    {"version": 0, "statement_month": "2026-11"},
    {"version": 2},
    {"version": 2, "statement_month": None},
    {"version": 2, "statement_month": "2026-13"},
    {"version": 2, "statement_month": "2026-1"},
    {"version": 2, "statement_month": "2026-11\n"},
    {"version": 2, "statement_month": "2026-11", "premium": 100},
    {"version": 2, "statement_month": "2026-11", "commission_rate": 0.5},
    [],
])
def test_finalize_rewrite_financials_requires_strict_month_and_version_only(
    app, db, make_user, admin_headers, payload,
):
    client, path, quote, _, _ = _financial_policy(app, db, make_user, admin_headers)
    response = client.post(f"{path}/finalize-financials", json=payload, headers=admin_headers)
    assert response.status_code == 422, response.json
    current = client.get(path, headers=admin_headers).json["data"]
    assert current["version"] == quote["version"]
    assert current["transaction"]["status"] == "pending"


def test_finalize_rewrite_financials_rejects_stale_retry_and_confirmed_corrections(
    app, db, make_user, admin_headers,
):
    client, path, quote, _, _ = _financial_policy(app, db, make_user, admin_headers)
    payload = {"version": quote["version"], "statement_month": "2026-11"}
    response = client.post(f"{path}/finalize-financials", json=payload, headers=admin_headers)
    assert response.status_code == 200
    current = response.json["data"]
    stale = client.post(f"{path}/finalize-financials", json=payload, headers=admin_headers)
    assert stale.status_code == 409
    assert stale.json["error"] == "Version conflict"
    payload.update(version=current["version"], statement_month="2026-12")
    locked = client.post(f"{path}/finalize-financials", json=payload, headers=admin_headers)
    assert locked.status_code == 409
    assert "Edit transactions" in locked.json["message"]
    assert models.PolicyRewriteTransaction.query.one().statement_month == "2026-11"
    assert models.AuditLog.query.filter_by(
        entity_type="policy_rewrite_transaction", operation="update",
    ).count() == 1


def test_finalize_rewrite_financials_requires_issued_policy(
    app, db, make_user, admin_headers,
):
    client, path, quote, _, _ = _financial_policy(app, db, make_user, admin_headers, issue=False)
    response = client.post(
        f"{path}/finalize-financials",
        json={"version": quote["version"], "statement_month": "2026-11"},
        headers=admin_headers,
    )
    assert response.status_code == 409
    assert "Issue this policy" in response.json["message"]
    assert models.PolicyRewriteTransaction.query.count() == 0


@pytest.mark.parametrize("fault", [
    "missing_transaction", "missing_issue", "mismatched_basis",
    "mismatched_premium", "mismatched_date", "invalid_saved_rate",
])
def test_finalize_rewrite_financials_rejects_incomplete_issued_records(
    app, db, make_user, admin_headers, fault,
):
    client, path, quote, _, _ = _financial_policy(app, db, make_user, admin_headers)
    if fault == "missing_transaction":
        db.session.delete(models.PolicyRewriteTransaction.query.one())
    elif fault == "missing_issue":
        db.session.delete(models.PolicyRewriteRevision.query.filter_by(revision_type="issue").one())
    elif fault == "mismatched_basis":
        transaction = models.PolicyRewriteTransaction.query.one()
        transaction.agreement_snapshot = {**transaction.agreement_snapshot, "effective_date": "2020-01-01"}
    elif fault == "mismatched_premium":
        models.PolicyRewriteTransaction.query.one().premium = Decimal("1.00")
    elif fault == "mismatched_date":
        models.PolicyRewriteTransaction.query.one().effective_date = date(2026, 12, 2)
    else:
        transaction = models.PolicyRewriteTransaction.query.one()
        basis = {
            **transaction.agreement_snapshot,
            "company": {**transaction.agreement_snapshot["company"], "rate": "NaN"},
        }
        transaction.agreement_snapshot = basis
        issue = models.PolicyRewriteRevision.query.filter_by(revision_type="issue").one()
        issue.contract_snapshot = {**issue.contract_snapshot, "commission_basis": basis}
    db.session.commit()
    response = client.post(
        f"{path}/finalize-financials",
        json={"version": quote["version"], "statement_month": "2026-11"},
        headers=admin_headers,
    )
    assert response.status_code == 409
    assert models.PolicyRewriteQuote.query.one().version == quote["version"]
    assert models.AuditLog.query.filter_by(
        entity_type="policy_rewrite_transaction", operation="update",
    ).count() == 0


def test_finalize_rewrite_financials_audit_failure_rolls_back_every_change(
    app, db, make_user, admin_headers, monkeypatch,
):
    from sqlalchemy.exc import IntegrityError
    from app.routers import policy_rewrite as routes

    client, path, quote, _, _ = _financial_policy(app, db, make_user, admin_headers)

    def fail_audit(*args, **kwargs):
        db.session.flush()
        raise IntegrityError("audit failure", {}, Exception("test audit failure"))

    monkeypatch.setattr(routes, "create_audit_log", fail_audit)
    response = client.post(
        f"{path}/finalize-financials",
        json={"version": quote["version"], "statement_month": "2026-11"},
        headers=admin_headers,
    )
    assert response.status_code == 409
    db.session.expire_all()
    transaction = models.PolicyRewriteTransaction.query.one()
    assert transaction.status == "pending"
    assert transaction.statement_month is None
    assert transaction.gross_commission is None
    assert transaction.brokerage_amount is None
    assert transaction.branch_amount is None
    assert transaction.agent_amount is None
    assert models.PolicyRewriteQuote.query.one().version == quote["version"]


def test_finalize_rewrite_financials_is_authenticated_and_account_scoped(
    app, db, make_user, admin_headers, auth_headers, test_user,
):
    client, path, quote, _, _ = _financial_policy(app, db, make_user, admin_headers)
    payload = {"version": quote["version"], "statement_month": "2026-11"}
    test_user.can_view_all_clients = False
    db.session.commit()
    assert client.post(f"{path}/finalize-financials", json=payload).status_code == 401
    assert client.post(
        f"{path}/finalize-financials", json=payload, headers=auth_headers,
    ).status_code == 404
    other = make_account(db)
    db.session.commit()
    foreign = f"/api/accounts/{other.customer_code}/policy-rewrite/quotes/{quote['id']}"
    assert client.post(
        f"{foreign}/finalize-financials", json=payload, headers=admin_headers,
    ).status_code == 404
    assert models.PolicyRewriteTransaction.query.one().status == "pending"


@pytest.mark.parametrize("licence_class", ["G", "G1", "G2", "M1", "M2", "M"])
def test_rewrite_driver_accepts_the_six_editor_licence_classes(licence_class):
    loaded = RewriteAutoDriverInputSchema().load({
        "member_id": 1, "licence_class": licence_class,
    })
    assert loaded["licence_class"] == licence_class


@pytest.mark.parametrize("licence_class", ["A", "B", "C", "D", "E", "F", "Other"])
def test_rewrite_driver_rejects_unsupported_licence_classes(licence_class):
    with pytest.raises(ValidationError):
        RewriteAutoDriverInputSchema().load({
            "member_id": 1, "licence_class": licence_class,
        })


def test_transplanted_auto_editor_fields_roundtrip_and_issue_the_reviewed_addresses(
    compat_asgi_client, db, make_user, admin_headers
):
    account, member, company, lob, agreement = _rewrite_auto_setup(db, make_user)
    account.address1 = "10 Account Street"
    account.city = "Ottawa"
    account.province = "ON"
    db.session.commit()
    client = compat_asgi_client
    path = f"/api/accounts/{account.customer_code}/policy-rewrite/quotes"
    payload = _quote_payload(member, company, lob, agreement)
    payload["policy_information"] = {
        "mailing_same_as_account": True,
        "mailing_address1": "Retain hidden custom address",
        "risk_same_as_mailing": False,
        "risk_address1": "20 Risk Street",
        "risk_address2": "Unit 3",
        "risk_city": "Toronto",
        "risk_province": "ON",
        "risk_postal_code": "M1M 1M1",
    }
    payload["contract_data"]["drivers"][0].update({
        "licence_class": "M2", "first_name": "Quote name", "last_name": "Snapshot",
        "licence_number": "M222", "licence_province": "ON",
        "suspensions": [{"date": "2025-01-01", "duration_months": 0}],
        "vehicle_assignments": [{"vehicle_key": "vehicle-1", "role": "secondary"}],
    })
    payload["contract_data"]["vehicles"][0]["coverages"] = [
        {"coverage_code": "tpl", "state": "included", "limit_amount": "3000000"},
        {"coverage_code": "dcpd", "state": "included", "deductible": 0},
        *[
            {
                "coverage_code": code, "state": "included",
                "notes": "48" if code == "opcf_43" else None,
            }
            for code in (
                "opcf_44", "opcf_5a", "opcf_23a", "opcf_43", "opcf_28a",
                "conviction_protection", "accident_forgiveness",
            )
        ],
    ]
    legacy_counts = (models.PolicyTerm.query.count(), models.AutoPolicy.query.count())
    created = client.post(path, json=payload, headers=admin_headers)
    assert created.status_code == 201, created.get_json()
    quote = created.json["data"]
    information = quote["policy_information"]
    assert information["mailing_same_as_account"] is True
    assert information["risk_address2"] == "Unit 3"
    assert quote["contract_data"]["drivers"][0]["first_name"] == "Quote name"
    assert quote["contract_data"]["drivers"][0]["licence_class"] == "M2"
    assert quote["contract_data"]["drivers"][0]["suspensions"][0]["duration_months"] == 0
    assert quote["contract_data"]["drivers"][0]["vehicle_assignments"] == [{"vehicle_key": "vehicle-1", "role": "secondary"}]
    assert next(row for row in quote["contract_data"]["vehicles"][0]["coverages"]
                if row["coverage_code"] == "opcf_28a")["state"] == "excluded"
    assert member.first_name != "Quote name"
    assert quote["contract_data"]["vehicles"][0]["coverages"][1]["deductible"] == "0.00"

    # Older clients omit the optional address object; their updates must preserve it.
    del payload["policy_information"]
    updated = client.put(
        f"{path}/{quote['id']}", json={**payload, "version": quote["version"]},
        headers=admin_headers,
    )
    assert updated.status_code == 200, updated.get_json()
    quote = updated.json["data"]
    assert quote["policy_information"] == information
    reviewed = client.post(
        f"{path}/{quote['id']}/review", json={"version": quote["version"]},
        headers=admin_headers,
    )
    assert reviewed.status_code == 200, reviewed.get_json()
    review = models.PolicyRewriteRevision.query.filter_by(
        quote_id=quote["id"], revision_type="review",
    ).one()
    assert review.contract_snapshot["resolved_addresses"]["mailing"]["address1"] == "10 Account Street"
    assert review.contract_snapshot["resolved_addresses"]["risk"]["address1"] == "20 Risk Street"
    account.address1 = "Changed after review"
    db.session.commit()
    issued = client.post(
        f"{path}/{quote['id']}/issue", json={"version": quote["version"]},
        headers=admin_headers,
    )
    assert issued.status_code == 200, issued.get_json()
    issue = models.PolicyRewriteRevision.query.filter_by(
        quote_id=quote["id"], revision_type="issue",
    ).one()
    assert issue.contract_snapshot == review.contract_snapshot
    assert (models.PolicyTerm.query.count(), models.AutoPolicy.query.count()) == legacy_counts


def test_new_rewrite_quotes_ignore_enrollment_but_respect_global_pause(
    compat_asgi_client, db, make_user, admin_headers
):
    account, member, company, lob, agreement = _rewrite_auto_setup(
        db, make_user, enrolled=False
    )
    response = compat_asgi_client.post(
        f"/api/accounts/{account.customer_code}/policy-rewrite/quotes",
        json=_quote_payload(member, company, lob, agreement),
        headers=admin_headers,
    )
    assert response.status_code == 201
    assert models.PolicyRewriteQuote.query.count() == 1
    setting = models.SystemSettings.query.filter_by(key="policy_rewrite.enabled").one()
    setting.set_typed_value(False)
    db.session.commit()

    response = compat_asgi_client.post(
        f"/api/accounts/{account.customer_code}/policy-rewrite/quotes",
        json=_quote_payload(member, company, lob, agreement),
        headers=admin_headers,
    )
    assert response.status_code == 409
    assert models.PolicyRewriteQuote.query.count() == 1


@pytest.mark.parametrize("statement_month", [None, "2026-12"])
def test_rewrite_quote_review_issue_view_uses_immutable_snapshots(
    compat_asgi_client, db, make_user, admin_headers, statement_month,
):
    account, member, company, lob, agreement = _rewrite_auto_setup(db, make_user)
    account.address1 = "10 Reviewed Street"
    db.session.commit()
    client = compat_asgi_client
    base = f"/api/accounts/{account.customer_code}/policy-rewrite/quotes"
    created = client.post(base, json=_quote_payload(
        member, company, lob, agreement, statement_month=statement_month,
    ), headers=admin_headers)
    assert created.status_code == 201
    quote = created.json["data"]
    path = f"{base}/{quote['id']}"
    empty = client.get(f"{path}/revisions", headers=admin_headers)
    assert empty.status_code == 200
    assert empty.json["data"]["revisions"] == []

    version = quote["version"]
    assert client.post(f"{path}/review", json={"version": version}, headers=admin_headers).status_code == 200
    reviewed = client.get(f"{path}/revisions", headers=admin_headers).json["data"]
    assert len(reviewed["revisions"]) == 1
    frozen = reviewed["revisions"][0]["contract_snapshot"]
    assert frozen["resolved_addresses"]["mailing"]["address1"] == "10 Reviewed Street"

    account.address1 = "99 Current Street"
    member.first_name = "Current profile"
    company.name = "Current insurer name"
    db.session.commit()
    issued = client.post(f"{path}/issue", json={"version": version}, headers=admin_headers)
    assert issued.status_code == 200, issued.json
    account.policy_rewrite_enabled = False
    setting = models.SystemSettings.query.filter_by(key="policy_rewrite.enabled").one()
    setting.set_typed_value(False)
    db.session.commit()

    audits_before = models.AuditLog.query.filter_by(entity_type="policy_rewrite_quote").count()
    result = client.get(f"{path}/revisions", headers=admin_headers)
    assert result.status_code == 200
    detail = result.json["data"]
    assert detail["status"] == "issued"
    assert detail["issued_at"]
    assert detail["version"] == issued.json["data"]["version"]
    assert [row["revision_type"] for row in detail["revisions"]] == ["issue", "review"]
    assert all(row["quote_version"] == version for row in detail["revisions"])
    assert all(row["contract_snapshot"] == frozen for row in detail["revisions"])
    assert all(row["created_by_user_id"] is not None for row in detail["revisions"])
    transaction = detail["transaction"]
    assert transaction["premium"] == 0
    assert transaction["status"] == ("confirmed" if statement_month else "pending")
    assert transaction["gross_commission"] == (0 if statement_month else None)
    assert models.PolicyTerm.query.count() == models.AutoPolicy.query.count() == 0
    assert models.AuditLog.query.filter_by(entity_type="policy_rewrite_quote").count() == audits_before


def test_rewrite_revision_reads_are_scoped_and_do_not_create_a_review(
    compat_asgi_client, db, make_user, admin_headers, auth_headers, test_user,
):
    account, member, company, lob, agreement = _rewrite_auto_setup(db, make_user)
    client = compat_asgi_client
    base = f"/api/accounts/{account.customer_code}/policy-rewrite/quotes"
    quote = client.post(
        base, json=_quote_payload(member, company, lob, agreement), headers=admin_headers,
    ).json["data"]
    path = f"{base}/{quote['id']}/revisions"
    assert client.get(path).status_code == 401
    # The ordinary fixture user has global visibility; remove it for a scope check.
    test_user.can_view_all_clients = False
    db.session.commit()
    assert client.get(path, headers=auth_headers).status_code == 404
    other = make_account(db)
    assert client.get(
        f"/api/accounts/{other.customer_code}/policy-rewrite/quotes/{quote['id']}/revisions",
        headers=admin_headers,
    ).status_code == 404
    assert client.get(f"{base}/999999/revisions", headers=admin_headers).status_code == 404
    assert models.PolicyRewriteRevision.query.count() == 0


def test_rewrite_revision_history_keeps_old_reviews_and_unknown_premium(
    compat_asgi_client, db, make_user, admin_headers,
):
    account, member, company, lob, agreement = _rewrite_auto_setup(db, make_user)
    client = compat_asgi_client
    base = f"/api/accounts/{account.customer_code}/policy-rewrite/quotes"
    payload = _quote_payload(member, company, lob, agreement, premium=None)
    created = client.post(base, json=payload, headers=admin_headers).json["data"]
    path = f"{base}/{created['id']}"
    assert client.post(
        f"{path}/review", json={"version": created["version"]}, headers=admin_headers,
    ).status_code == 200
    updated = client.put(
        path, json={**payload, "version": created["version"], "premium": "1500.00"},
        headers=admin_headers,
    ).json["data"]
    stale = client.get(f"{path}/revisions", headers=admin_headers).json["data"]
    assert stale["version"] == updated["version"]
    assert stale["revisions"][0]["quote_version"] == created["version"]
    assert stale["revisions"][0]["contract_snapshot"]["premium"] is None
    assert client.post(
        f"{path}/review", json={"version": updated["version"]}, headers=admin_headers,
    ).status_code == 200
    history = client.get(f"{path}/revisions", headers=admin_headers).json["data"]
    assert [row["quote_version"] for row in history["revisions"]] == [
        updated["version"], created["version"],
    ]
    assert [row["contract_snapshot"]["premium"] for row in history["revisions"]] == [
        "1500.00", None,
    ]
    assert history["transaction"] is None


def test_rewrite_auto_quote_review_and_issue_are_isolated_and_pending_without_statement_month(
    compat_asgi_client, db, make_user, admin_headers
):
    account, member, company, lob, agreement = _rewrite_auto_setup(db, make_user)
    client = compat_asgi_client
    legacy_counts = (models.PolicyTerm.query.count(), models.AutoPolicy.query.count())

    created = client.post(
        f"/api/accounts/{account.customer_code}/policy-rewrite/quotes",
        json=_quote_payload(member, company, lob, agreement),
        headers=admin_headers,
    )
    assert created.status_code == 201, created.get_json()
    quote = created.json["data"]
    assert quote["premium"] == 0
    assert "billing_type" not in quote
    assert quote["writing_user_id"] == account.writing_user_id
    assert quote["commission_basis"]["transaction_type"] == "NBS"
    assert (models.PolicyTerm.query.count(), models.AutoPolicy.query.count()) == legacy_counts

    reviewed = client.post(
        f"/api/accounts/{account.customer_code}/policy-rewrite/quotes/{quote['id']}/review",
        json={"version": quote["version"]},
        headers=admin_headers,
    )
    assert reviewed.status_code == 200, reviewed.get_json()

    issued = client.post(
        f"/api/accounts/{account.customer_code}/policy-rewrite/quotes/{quote['id']}/issue",
        json={"version": quote["version"]},
        headers=admin_headers,
    )
    assert issued.status_code == 200, issued.get_json()
    assert issued.json["data"]["status"] == "issued"
    assert issued.json["data"]["transaction"]["status"] == "pending"
    assert issued.json["data"]["transaction"]["premium"] == 0
    assert "billing_type" not in issued.json["data"]
    assert all(
        "billing_type" not in revision.contract_snapshot
        for revision in models.PolicyRewriteRevision.query.filter_by(quote_id=quote["id"])
    )
    assert models.PolicyRewriteRevision.query.filter_by(
        quote_id=quote["id"], revision_type="issue"
    ).count() == 1
    assert (models.PolicyTerm.query.count(), models.AutoPolicy.query.count()) == legacy_counts


def test_rewrite_auto_quote_requires_exact_nbs_agreement_chain(
    compat_asgi_client, db, make_user, admin_headers
):
    account, member, company, lob, agreement = _rewrite_auto_setup(db, make_user)
    duplicate = models.BrokerageBranchAgreement(
        brokerage_id=account.brokerage_id,
        branch_id=account.branch_id,
        transaction_type="NBS",
        brokerage_percentage=Decimal("15"),
    )
    db.session.add(duplicate)
    db.session.commit()

    response = compat_asgi_client.post(
        f"/api/accounts/{account.customer_code}/policy-rewrite/quotes",
        json=_quote_payload(member, company, lob, agreement),
        headers=admin_headers,
    )
    assert response.status_code == 422
    assert "Exactly one active NBS brokerage/branch agreement" in response.json["message"]
    assert models.PolicyRewriteQuote.query.count() == 0


def test_rewrite_quote_versioning_and_commission_snapshot_survive_global_shutdown(
    compat_asgi_client, db, make_user, admin_headers
):
    account, member, company, lob, agreement = _rewrite_auto_setup(db, make_user)
    client = compat_asgi_client
    path = f"/api/accounts/{account.customer_code}/policy-rewrite/quotes"
    created = client.post(
        path,
        json=_quote_payload(
            member,
            company,
            lob,
            agreement,
            premium="1000.00",
            statement_month="2026-12",
        ),
        headers=admin_headers,
    )
    assert created.status_code == 201, created.get_json()
    quote = created.json["data"]

    updated = client.put(
        f"{path}/{quote['id']}",
        json=_quote_payload(
            member,
            company,
            lob,
            agreement,
            premium="1000.00",
            statement_month="2026-12",
            notes="Updated quote note",
            version=quote["version"],
        ),
        headers=admin_headers,
    )
    assert updated.status_code == 200, updated.get_json()
    current_version = updated.json["data"]["version"]
    assert current_version > quote["version"]

    stale = client.put(
        f"{path}/{quote['id']}",
        json=_quote_payload(
            member,
            company,
            lob,
            agreement,
            premium="1000.00",
            statement_month="2026-12",
            version=quote["version"],
        ),
        headers=admin_headers,
    )
    assert stale.status_code == 409

    reviewed = client.post(
        f"{path}/{quote['id']}/review",
        json={"version": current_version},
        headers=admin_headers,
    )
    assert reviewed.status_code == 200, reviewed.get_json()
    setting = models.SystemSettings.query.filter_by(key="policy_rewrite.enabled").one()
    setting.set_typed_value(False)
    db.session.commit()
    options = client.get(
        f"/api/accounts/{account.customer_code}/policy-rewrite/quote-options",
        query_string={"start_date": "2026-12-01", "coverage_type": "auto"},
        headers=admin_headers,
    )
    assert options.status_code == 200
    assert options.json["data"]["agreements"][0]["eligible"] is True

    issued = client.post(
        f"{path}/{quote['id']}/issue",
        json={"version": current_version},
        headers=admin_headers,
    )
    assert issued.status_code == 200, issued.get_json()
    transaction = issued.json["data"]["transaction"]
    assert transaction["status"] == "confirmed"
    assert transaction["gross_commission"] == 120
    assert transaction["brokerage_amount"] == 12
    assert transaction["branch_amount"] == 36
    assert transaction["agent_amount"] == 72

    listed = client.get(path, headers=admin_headers)
    assert listed.status_code == 200
    assert listed.json["data"][0]["id"] == quote["id"]


def _rewrite_document_revision(snapshot, *, revision_type="issue", quote_id=12):
    return SimpleNamespace(
        id=34,
        quote_id=quote_id,
        revision_type=revision_type,
        contract_snapshot=snapshot,
    )


def _rewrite_document_snapshot(contract, **overrides):
    snapshot = {
        "policy_number": "R-123",
        "start_date": "2026-01-01",
        "expiry_date": "2027-01-01",
        "premium": "1200.00",
        "statement_month": "2026-01",
        "named_insureds": [{
            "member_id": 8,
            "first_name": "Avery",
            "last_name": "Example",
            "date_of_birth": "1980-02-03",
        }],
        "resolved_addresses": {
            "mailing": {"address1": "1 Main St", "city": "Toronto"},
            "risk": {"address1": "2 Main St", "city": "Toronto"},
        },
        "commission_basis": {
            "company": {"name": "Example Mutual", "rate": "0.12"},
            "line_of_business": {"name": "Rewrite Auto"},
            "agent": {"percentage": "60"},
        },
        "contract_data": contract,
    }
    snapshot.update(overrides)
    return snapshot


def test_rewrite_document_context_uses_issued_revision_and_auto_adapter_fields(db):
    from app.services.policy.rewrite_documents import build_document_context

    line = models.LineOfBusiness(
        name="Rewrite Auto", coverage_type="auto", business_segment="personal",
    )
    db.session.add(line)
    db.session.flush()
    quote = SimpleNamespace(id=12, line_of_business_id=line.id, policy_number="R-123-CORRECTED", client_customer_code="123456")
    revision = _rewrite_document_revision(_rewrite_document_snapshot({
        "vehicles": [{
            "vehicle_key": "vehicle-private-id",
            "year": 2020,
            "make": "Honda",
            "model": "Civic",
            "coverages": [{"coverage_code": "collision", "state": "included", "deductible": 500}],
        }],
        "drivers": [{
            "member_id": 8,
            "role": "principal",
            "member_snapshot": {
                "first_name": "Avery",
                "last_name": "Example",
                "date_of_birth": "1980-02-03",
            },
        }],
    }))

    result = build_document_context(quote, revision)

    assert result["contract_type"] == "auto"
    assert result["data"]["policy"]["premium"] == "1200.00"
    assert result["data"]["policy"]["policy_number"] == "R-123-CORRECTED"
    assert revision.contract_snapshot["policy_number"] == "R-123"
    assert result["data"]["addresses"] == {
        "mailing": {"address1": "1 Main St", "city": "Toronto"},
        "risk": {"address1": "2 Main St", "city": "Toronto"},
        "branch": {
            "address1": None, "address2": None, "city": None, "province": None,
            "postal_code": None, "street_display": None, "city_province": None,
        },
    }
    assert result["data"]["contract"]["vehicles"][0]["make"] == "Honda"
    paths = {field["path"] for field in result["fields"]}
    assert "contract.vehicles[].make" in paths
    assert "contract.drivers[].member_snapshot.first_name" in paths
    assert "contract.drivers[].member_snapshot.date_of_birth" in paths
    assert "contract.drivers[].role" in paths
    assert "contract.vehicles[].coverages[].coverage_code" in paths
    assert "contract.vehicles[].vehicle_key" not in paths
    assert "insureds[].member_id" not in paths


def test_rewrite_document_context_keeps_home_risk_addresses_line_specific(db):
    from app.services.policy.rewrite_documents import build_document_context

    line = models.LineOfBusiness(name="Rewrite Home", coverage_type="home", business_segment="personal")
    db.session.add(line)
    db.session.flush()
    quote = SimpleNamespace(id=12, line_of_business_id=line.id, policy_number="R-123", client_customer_code="123456")
    revision = _rewrite_document_revision(_rewrite_document_snapshot({
        "locations": [{
            "location_id": "loc-1",
            "property": {"risk_address": "9 Oak St", "risk_city": "Ottawa"},
            "coverages": [{"code": "dwelling", "label": "Dwelling", "status": "included"}],
            "mortgages": [],
        }],
    }))

    result = build_document_context(quote, revision)

    assert result["contract_type"] == "home"
    assert "risk" not in result["data"]["addresses"]
    assert result["data"]["contract"]["locations"][0]["property"]["risk_address"] == "9 Oak St"
    assert "contract.locations[].property.risk_address" in {
        field["path"] for field in result["fields"]
    }


def test_rewrite_document_context_uses_frozen_template_structure_labels(db):
    from app.services.policy.rewrite_documents import build_document_context

    line = models.LineOfBusiness(name="Rewrite Garage", coverage_type=None, business_segment="commercial")
    db.session.add(line)
    db.session.flush()
    version = models.PolicyRewriteTemplateVersion(
        structure_hash="a" * 64,
        structure={
            "template": {"id": 9, "code": "garage", "name": "Garage"},
            "steps": [{
                "step_id": 1,
                "components": [{
                    "code": "business_info",
                    "name": "Business information",
                    "section_type": "form",
                    "field_schema": {"fields": [
                        {"key": "legal_name", "label": "Legal name", "type": "text"},
                    ]},
                }],
            }],
        },
    )
    db.session.add(version)
    db.session.flush()
    quote = SimpleNamespace(id=12, line_of_business_id=line.id, policy_number="R-123", client_customer_code="123456")
    revision = _rewrite_document_revision(_rewrite_document_snapshot({
        "template_version_id": version.id,
        "coverage_template_id": 9,
        "specialty_step_ids": [],
        "values": {},
    }))

    result = build_document_context(quote, revision)

    assert result["contract_type"] == "template"
    field = next(field for field in result["fields"] if field["path"] == "contract.values.business_info.legal_name")
    assert field["label"] == "Legal name"


@pytest.mark.parametrize(
    ("revision", "message"),
    [
        (_rewrite_document_revision({}, revision_type="review"), "issued revision"),
        (_rewrite_document_revision({}, quote_id=99), "does not belong"),
    ],
)
def test_rewrite_document_context_rejects_non_issued_or_foreign_revision(db, revision, message):
    from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError
    from app.services.policy.rewrite_documents import build_document_context

    line = models.LineOfBusiness(name="Rewrite Auto", coverage_type="auto", business_segment="personal")
    db.session.add(line)
    db.session.flush()
    quote = SimpleNamespace(id=12, line_of_business_id=line.id, policy_number="R-123", client_customer_code="123456")

    with pytest.raises(PolicyRewriteQuoteError, match=message):
        build_document_context(quote, revision)


def test_rewrite_document_field_catalogue_does_not_expose_sensitive_or_internal_keys(db):
    from app.services.policy.rewrite_documents import build_document_context

    line = models.LineOfBusiness(name="Rewrite Auto", coverage_type="auto", business_segment="personal")
    db.session.add(line)
    db.session.flush()
    quote = SimpleNamespace(id=12, line_of_business_id=line.id, policy_number="R-123", client_customer_code="123456")
    revision = _rewrite_document_revision(_rewrite_document_snapshot({
        "vehicles": [{
            "bank_account_number": "must-not-be-listed",
            "account_holder": "must-not-be-listed",
            "year": 2021,
        }],
        "drivers": [],
    }))

    result = build_document_context(quote, revision)

    paths = {field["path"] for field in result["fields"]}
    assert "contract.vehicles[].bank_account_number" not in paths
    assert "contract.vehicles[].account_holder" not in paths
    assert "contract.vehicles[].year" in paths


def test_rewrite_document_template_upload_resolves_branded_replacement(
    app, db, tmp_path, monkeypatch,
):
    from docx import Document as WordDocument
    from werkzeug.datastructures import FileStorage

    from app.services.policy.rewrite_documents import service
    from app.utils.documents.document_service import DocumentService

    monkeypatch.setattr(DocumentService, "PROJECT_ROOT", tmp_path)
    category = models.DocumentCategory(
        name="Rewrite Template Upload Test",
        category_type="client_document",
        is_active=True,
    )
    db.session.add(category)
    db.session.flush()
    builtin = models.PolicyRewriteDocumentTemplate(
        name="Built-in insurer form",
        purpose="insurer_form",
        contract_type="auto",
        document_category_id=category.id,
        original_filename="builtin.docx",
        stored_filename="builtin.docx",
        file_path="instance/builtin.docx",
        file_size=1,
        file_type="docx",
        field_mappings={},
        input_fields=[],
        is_builtin=True,
    )
    db.session.add(builtin)
    db.session.commit()

    document = WordDocument()
    document.add_paragraph("{{ policy.policy_number }}")
    stream = io.BytesIO()
    document.save(stream)
    stream.seek(0)
    upload = FileStorage(stream=stream, filename="branded.docx")

    replacement = service.create_template(
        {
            "name": "Branded insurer form",
            "purpose": "insurer_form",
            "contract_type": "auto",
            "document_category_id": category.id,
            "replaces_template_id": builtin.id,
            "field_mappings": {},
            "input_fields": [],
        },
        upload,
        "admin@example.com",
    )

    assert replacement.file_type == "docx"
    assert replacement.replaces_template_id == builtin.id
    assert service.effective_template(builtin.id).id == replacement.id
    assert (tmp_path / replacement.file_path).is_file()


def test_rewrite_document_generation_keeps_runtime_inputs_transient(
    app, db, make_user, admin_headers, tmp_path, monkeypatch, request,
):
    from app.services.policy.rewrite_documents import service
    from app.utils.documents.document_service import DocumentService
    from tests.auth_support import established_session_headers

    client, path, quote, account, _agreement = _financial_policy(
        app, db, make_user, admin_headers,
    )
    revision = models.PolicyRewriteRevision.query.filter_by(
        quote_id=quote["id"],
        revision_type="issue",
    ).one()
    category = models.DocumentCategory(
        name="Rewrite Generation Test",
        category_type="client_document",
        is_active=True,
    )
    contact = models.AdditionalInterest(
        name="Certificate Holder Inc.",
        address1="1 Main Street",
        city="Toronto",
        province="ON",
    )
    db.session.add_all([category, contact])
    db.session.flush()
    template = models.PolicyRewriteDocumentTemplate(
        name="Transient-input form",
        purpose="insurer_form",
        contract_type="auto",
        document_category_id=category.id,
        original_filename="form.docx",
        stored_filename="form.docx",
        file_path="instance/form.docx",
        file_size=1,
        file_type="docx",
        field_mappings={},
        input_fields=[
            {
                "key": "bank_account_number",
                "label": "Bank account number",
                "type": "text",
                "required": True,
                "sensitive": True,
            },
            {
                "key": "certificate_holder",
                "label": "Certificate holder",
                "type": "entity",
                "required": True,
                "entity_type": "additional_interest",
                "multiple": False,
            },
        ],
    )
    db.session.add(template)
    db.session.commit()

    project_root = Path(__file__).resolve().parents[1]
    storage_root = (
        project_root / "docs" / "clientdocuments"
        / f"rewrite-document-test-{tmp_path.name}"
    )
    output_paths = []
    monkeypatch.setattr(DocumentService, "PROJECT_ROOT", project_root)

    def build_directory(cls, client_customer_code, client_name=None, policy_number=None):
        return storage_root / client_customer_code / (policy_number or "general")

    monkeypatch.setattr(
        DocumentService,
        "build_client_directory_path",
        classmethod(build_directory),
    )

    def cleanup_generated_files():
        for output_path in output_paths:
            output_path.unlink(missing_ok=True)
        for directory in (
            *(output_path.parent for output_path in output_paths),
            storage_root / account.customer_code,
            storage_root,
        ):
            if directory.exists():
                directory.rmdir()

    request.addfinalizer(cleanup_generated_files)
    rendered = {}

    def render(_template, context, output_path):
        rendered.update(context["data"]["input"])
        output_paths.append(output_path)
        output_path.write_bytes(b"%PDF-1.7\nrewrite test")

    monkeypatch.setattr(service, "_render_pdf", render)
    runtime_inputs = {
        "bank_account_number": "transient-account-value",
        "certificate_holder": contact.id,
    }

    response = client.post(
        f"{path}/revisions/{revision.id}/documents",
        json={"template_id": template.id, "inputs": {"unknown": "rejected"}},
        headers=admin_headers,
    )
    assert response.status_code == 422
    assert not list(storage_root.rglob("*.pdf"))

    def fail_after_writing(_template, _context, output_path):
        output_paths.append(output_path)
        output_path.write_bytes(b"%PDF-1.7\npartial")
        raise RuntimeError("render failure")

    monkeypatch.setattr(service, "_render_pdf", fail_after_writing)
    with pytest.raises(RuntimeError, match="render failure"):
        service.generate_document(
            db.session.get(models.PolicyRewriteQuote, quote["id"]),
            template.id,
            revision=revision,
            inputs=runtime_inputs,
        )
    assert not list(storage_root.rglob("*.pdf"))

    monkeypatch.setattr(service, "_render_pdf", render)
    response = client.post(
        f"{path}/revisions/{revision.id}/documents",
        json={"template_id": template.id, "inputs": runtime_inputs},
        headers=admin_headers,
    )
    assert response.status_code == 201, response.json
    document_id = response.json["data"]["document"]["id"]
    stored = db.session.get(models.Document, document_id)
    assert stored.policy_rewrite_quote_id == quote["id"]
    assert stored.policy_rewrite_revision_id == revision.id
    assert stored.policy_rewrite_document_template_id == template.id
    assert stored.metadata_json is None
    assert rendered == {
        "bank_account_number": "transient-account-value",
        "certificate_holder": {
            "name": contact.name,
            "address1": contact.address1,
            "address2": contact.address2,
            "city": contact.city,
            "province": contact.province,
            "postal_code": contact.postal_code,
            "city_province": "Toronto, ON",
        },
    }

    audit = models.AuditLog.query.filter_by(
        entity_type="policy_rewrite_document",
        entity_id=str(document_id),
    ).one()
    assert "transient-account-value" not in audit.changes
    assert "Certificate Holder Inc." not in audit.changes

    download = client.get(
        response.json["data"]["download_url"],
        headers=admin_headers,
    )
    assert download.status_code == 200
    assert download.data == b"%PDF-1.7\nrewrite test"
    outsider_brokerage = models.Brokerage(name="Out-of-scope document brokerage")
    db.session.add(outsider_brokerage)
    db.session.flush()
    outsider_branch = make_branch(db, brokerage=outsider_brokerage)
    outsider = make_user(
        email="out-of-scope-document-user@example.test",
        brokerage_id=outsider_brokerage.id,
        branch_id=outsider_branch.id,
    )
    outsider_headers = established_session_headers(outsider)
    assert client.get(
        f"/api/documents/{document_id}/download",
        headers=outsider_headers,
    ).status_code == 404
    assert client.get(
        f"/api/documents/{document_id}",
        headers=outsider_headers,
    ).status_code == 404

    response = client.get(f"{path}/documents", headers=admin_headers)
    assert response.status_code == 200
    assert response.json["data"][0]["policy_rewrite_revision_id"] == revision.id
    legacy_documents = client.get(
        f"/api/accounts/{account.customer_code}/documents",
        headers=admin_headers,
    )
    assert all(
        row["id"] != document_id for row in legacy_documents.json["data"]
    )


def test_rewrite_document_inputs_reject_non_object_payload():
    from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError
    from app.services.policy.rewrite_documents.service import _validate_inputs

    template = SimpleNamespace(input_fields=[])
    with pytest.raises(PolicyRewriteQuoteError, match="must be an object"):
        _validate_inputs(template, [])
