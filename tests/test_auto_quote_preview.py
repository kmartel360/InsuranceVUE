import io
import json
from pathlib import Path
from types import SimpleNamespace

from flask import Flask
from marshmallow import ValidationError
import pytest

from app.api.auto_policy import auto_policy_bp
from app.services.auto_policy import quote_preview
from app.services.quote_import_service import map_auto_extracted_to_assets, build_quote_policy_payload
from app.api.schemas import (
    AutoVehicleCreateSchema,
    RewriteAutoClaimInputSchema,
    RewriteAutoVehicleInputSchema,
)
from app.services.applied_systems_auto_extractor import _extract_prospect_info


APPLICANT_HEADER = """Example Brokerage
99 Broker Road
Toronto, ON M1M 1M1
broker@example.test
Phone: (416)555-0100 Fax: (416)555-0199
Home: (416)555-0123
Cell: (647)555-0124
12 Applicant Street
Unit 4
Ottawa, ON K1A 0B1
applicant@example.test
Policy Information
Work: (416)555-0198
service@insurer.example
Applicant Information
Jordan Lee
Salutation First Name Last Name
"""


def test_applicant_contacts_exclude_broker_and_policy_service_details():
    info = _extract_prospect_info([APPLICANT_HEADER])
    assert info["phones"] == [
        {"type": "home", "number": "(416)555-0123"},
        {"type": "cell", "number": "(647)555-0124"},
    ]
    assert info["emails"] == [{"type": "home", "email": "applicant@example.test"}]
    assert info["address"] == "12 Applicant Street"
    assert info["address2"] == "Unit 4"
    assert info["city"] == "Ottawa"
    assert info["postal_code"] == "K1A 0B1"


def test_applicant_without_phone_or_email_still_has_address():
    text = APPLICANT_HEADER.replace("Home: (416)555-0123\n", "").replace(
        "Cell: (647)555-0124\n", ""
    ).replace("applicant@example.test\n", "")
    info = _extract_prospect_info([text])
    assert info["phones"] == info["emails"] == []
    assert info["address"] == "12 Applicant Street"
    assert info["city"] == "Ottawa"


def test_applicant_contact_preview_uses_member_contact_shape(monkeypatch):
    class PDF:
        def __enter__(self):
            self.pages = []
            return self

        def __exit__(self, *_):
            return False

    monkeypatch.setattr(quote_preview.pdfplumber, "open", lambda _: PDF())
    info = _extract_prospect_info([APPLICANT_HEADER])
    result = quote_preview.build_auto_quote_preview({
        "vehicles": [], "drivers": [{
            "first_name": "Jordan", "last_name": "Lee", "claims": [], "convictions": [], "lapses": [],
        }],
        "prospect_info": info, "metadata": {"pages_text": []},
    }, "unused.pdf")
    assert result["applicant_contact"] == {
        "phones": info["phones"], "emails": info["emails"],
        "addresses": [{
            "type": "mailing", "is_primary": True,
            "address1": "12 Applicant Street", "address2": "Unit 4",
            "city": "Ottawa", "province": "ON", "postal_code": "K1A 0B1",
        }],
    }
    assert "phones" not in result["drivers"][0]


ENTERED = """Vehicle 1 of 1 | Private Passenger - 2020 HONDA CIVIC (123)
Private Passenger 1HGCM82633A004352
Coverages
Bodily Injury (2,000,000)
Direct Compensation (0)
Accident Benefits (Standard)
All Perils (1,000)
#20 Loss of Use (3,000)
"""
DETAIL = """Test Carrier
Q1 | New Business | Effective Date: 11/05/2026
Vehicles TOTALS
Private Passenger - 2020 HONDA CIVIC (123) $1,200
Total Premium $1,200.00
Operator PRIN. TOTALS
Class/Liability/Collision 01/4/4
Bodily Injury 2 M 50 50
Property Damage 2 M 10 10
Direct Compensation 0 20 20
Accident Benefits 30 30
All Perils 1,000 20 20
Uninsured Automobile 1 1
#44 Family Protection 2 M 5 5
Optional Accident Benefits
Death 50K / 20K 3 3
Funeral 8,000 1 1
Income Replacement 1,000 4 4
Caregiver (Impairment) 250 / 50 2 2
PLUS PAK PAK6 5 5
#20 Loss of Use 1,500
#27 Liab to Unowned Veh. 75K
Accident Waiver not supported.
Accident Waiver 0 0
Total Premium $1,200.00 $1,200.00
1 of 1 | 2020 HONDA CIVIC (123)
"""


def build(monkeypatch, pages):
    class PDF:
        def __enter__(self):
            self.pages = [SimpleNamespace(extract_words=lambda: []) for _ in pages]
            return self

        def __exit__(self, *_):
            return False

    monkeypatch.setattr(quote_preview.pdfplumber, "open", lambda _: PDF())
    return quote_preview.build_auto_quote_preview({
        "vehicles": [{}], "drivers": [], "prospect_info": {},
        "metadata": {"pages_text": pages},
    }, "unused.pdf")


def row(preview, code, index=0):
    return next(row for row in preview["vehicles"][index]["coverages"] if row["coverage_code"] == code)


def test_rated_carrier_overrides_entered_values_and_never_uses_broker_defaults(monkeypatch):
    preview = build(monkeypatch, [ENTERED, DETAIL])
    assert preview["schema_version"] == 2
    assert preview["carrier"] == "Test Carrier"
    assert preview["premium"] == 1200
    assert row(preview, "tpl")["limit_amount"] == 2000000
    assert row(preview, "loss_of_use")["limit_amount"] == 1500
    assert row(preview, "opcf27")["limit_amount"] == 75000
    assert row(preview, "collision")["is_waived"] is True
    for code in ("opcf_5a", "opcf_23a", "opcf_43", "opcf48"):
        assert row(preview, code)["is_waived"] is True
        assert "is_unrecorded" not in row(preview, code)
    assert row(preview, "accident_forgiveness")["is_waived"] is True
    benefits = json.loads(row(preview, "accident_benefits")["notes"])
    assert benefits["death_benefit"] == "50k_20k"
    assert benefits["caregiver_condition"] == "impairment"
    assert benefits["income_replacement"] == "1000"
    assert benefits["dependant_care"] == "none"
    assert benefits["housekeeping"] == "none"
    assert benefits["med_rehab_upgrade"] == "none"
    assert benefits["non_earner"] == "none"


def test_only_first_detailed_carrier_is_selected_not_comparison_summary(monkeypatch):
    preview = build(monkeypatch, [
        ENTERED, "Company 12 Months\nCheapest Carrier 1\nTest Carrier 1,200",
        DETAIL, DETAIL.replace("Test Carrier", "Other Carrier").replace("1,200", "8,000"),
    ])
    assert preview["carrier"] == "Test Carrier"
    assert preview["premium"] == 1200
    assert any("Multiple detailed carrier" in warning for warning in preview["warnings"])


def test_carrier_header_without_quote_reference_supports_six_month_terms(monkeypatch):
    detail = DETAIL.replace("Test Carrier\nQ1 | ", "Echelon\n")
    detail = detail.replace("1,200", "6,611").replace(
        "Vehicles TOTALS\n", "Vehicles TOTALS\n6 Month Premium $6,611.00\n",
    )
    preview = build(monkeypatch, [detail, ENTERED])
    assert preview["carrier"] == "Echelon"
    assert preview["premium"] == 6611
    assert preview["effective_date"] == "2026-11-05"
    assert preview["expiry_date"] == "2027-05-05"
    assert preview["vehicles"][0]["vehicle_premium"] == 6611
    assert preview["vehicles"][0]["source"] == "carrier_detail"
    assert not any("No detailed carrier" in warning for warning in preview["warnings"])


@pytest.mark.parametrize("effective,expiry", [
    ("08/31/2026", "2027-02-28"), ("08/31/2027", "2028-02-29"),
])
def test_six_month_expiry_clamps_to_last_day_of_month(monkeypatch, effective, expiry):
    detail = DETAIL.replace("11/05/2026", effective).replace(
        "Vehicles TOTALS\n", "Vehicles TOTALS\n6 Month Premium $1,200.00\n",
    )
    assert build(monkeypatch, [ENTERED, detail])["expiry_date"] == expiry


def test_currency_formatted_carrier_table_preserves_limits_and_wrapped_death_pair(monkeypatch):
    detail = """Echelon
New Business | Effective Date: 07/13/2026
Vehicles TOTALS
6 Month Premium $6,611.00
Total Premium $6,611.00
Operator Principal TOTALS
Coverages Limit/Ded.
Bodily Injury $1,000,000 $774 $774
Direct Compensation $0 Ded. $1,106 $1,106
Accident Benefits $3,283 $3,283
#44 Family Protection $1,000,000 $14 $14
Accident Waiver N/A
Minor Conviction Protection N/A
Optional Accident Benefits
Death $25,000 / $13 $13
$10,000
Funeral $6,000 $3 $3
Income Replacement $400 $611 $611
Medical, Rehabilitation and Attendant Care $1,000,000 $374 $374
Total Premium $6,611.00 $6,611.00
1 of 1 | 2020 HONDA CIVIC (123)
"""
    preview = build(monkeypatch, [detail, ENTERED])
    assert row(preview, "tpl")["limit_amount"] == 1000000
    assert row(preview, "opcf_44")["limit_amount"] == 1000000
    assert row(preview, "dcpd")["deductible"] == 0
    assert row(preview, "accident_forgiveness")["is_waived"] is True
    assert row(preview, "conviction_protection")["is_waived"] is True
    benefits = json.loads(row(preview, "accident_benefits")["notes"])
    assert benefits["death_benefit"] == "25k_10k"
    assert benefits["funeral"] == "6000"
    assert benefits["income_replacement"] == "400"
    assert benefits["med_rehab_upgrade"] == "1m"
    assert not any("incomplete carrier" in warning or "Death benefit" in warning for warning in preview["warnings"])


def test_entered_pages_after_carrier_detail_do_not_select_entered_benefits(monkeypatch):
    preview = build(monkeypatch, [DETAIL, ENTERED + "\nDependant Care (150)\n"])
    benefits = json.loads(row(preview, "accident_benefits")["notes"])
    assert benefits["dependant_care"] == "none"


def test_missing_detail_keeps_premium_unknown_but_declines_absent_optional_coverages(monkeypatch):
    preview = build(monkeypatch, [ENTERED + "\nEffective Date: 11/05/2026"])
    assert preview["premium"] is None
    assert preview["vehicles"][0]["vehicle_premium"] is None
    assert row(preview, "collision")["is_waived"] is True
    assert "is_unrecorded" not in row(preview, "collision")
    assert preview["warnings"]


def test_explicit_zero_premium_is_not_treated_as_missing(monkeypatch):
    preview = build(monkeypatch, [ENTERED, DETAIL.replace("1,200", "0")])
    assert preview["premium"] == 0
    assert preview["vehicles"][0]["vehicle_premium"] == 0
    assert build_quote_policy_payload(
        extracted={"auto_quote_preview": preview}, quote_type="auto",
        customer_code="100001", policy_number="Q1",
    )["premium"] == 0


def test_canonical_quote_import_treats_missing_business_km_as_zero():
    for business_km, expected in ((6000, 6000), (0, 0), (None, 0)):
        preview = {
            "vehicles": [{
                "year": 2024, "make": "Honda", "model": "Civic",
                "business_km": business_km, "coverages": [], "driver_roles": [],
            }],
            "drivers": [],
        }
        assets = map_auto_extracted_to_assets({"auto_quote_preview": preview})
        assert assets["vehicles"][0]["business_km"] == expected


def test_vehicle_input_schemas_treat_missing_or_null_business_km_as_zero():
    base = {"year": 2024, "make": "Honda", "model": "Civic"}
    assert AutoVehicleCreateSchema().load(base)["business_km"] == 0
    assert AutoVehicleCreateSchema().load({**base, "business_km": None})["business_km"] == 0

    rewrite_base = {
        "vehicle_key": "vehicle-1",
        **base,
    }
    assert RewriteAutoVehicleInputSchema().load(rewrite_base)["business_km"] == 0
    assert RewriteAutoVehicleInputSchema().load(
        {**rewrite_base, "business_km": None}
    )["business_km"] == 0


def test_continuation_benefits_belong_to_previous_vehicle(monkeypatch):
    preview = build(monkeypatch, [
        ENTERED,
        DETAIL + "\n",
        "Operator PRIN. TOTALS\nExpenses of Visitors 2 2\nHousekeeping & Home Maintenance Expense 100 8 8\n(Impairment)",
    ])
    benefits = json.loads(row(preview, "accident_benefits")["notes"])
    assert benefits["visitors_expenses"] is True
    assert benefits["housekeeping_condition"] == "impairment"


def test_production_adapter_preserves_declined_optional_rows_without_defaults(monkeypatch):
    preview = build(monkeypatch, [ENTERED, DETAIL])
    preview["vehicles"][0]["business_km"] = None
    assets = map_auto_extracted_to_assets({"auto_quote_preview": preview})
    assert [v["business_km"] for v in assets["vehicles"]] == [0]
    assert assets["vehicles"][0]["quoted_premium"] == 1200
    assert assets["vehicles"][0]["business_km"] == 0
    opcf43 = next(row for row in assets["vehicles"][0]["coverages"] if row["coverage_code"] == "opcf_43")
    assert opcf43["is_waived"] is True
    assert not any("is_unrecorded" in row for row in assets["vehicles"][0]["coverages"])


def test_claim_schema_preserves_unknown_fault_and_structured_payments():
    schema = RewriteAutoClaimInputSchema()
    claim = schema.load({
        "description": "Glass", "at_fault": None, "source_charge": None,
        "vehicle_involved": "2020 Honda Civic",
        "payments": {"collision": 0, "tp_bi": None},
    })
    assert claim["at_fault"] is None
    assert claim["payments"]["collision"] == 0
    assert claim["payments"]["tp_bi"] is None
    assert schema.load({"description": "Unknown fault"})["at_fault"] is None
    assert isinstance(claim["payments"]["collision"], float)


@pytest.mark.parametrize("value", [-1, float("nan"), float("inf")])
def test_invalid_claim_payment_amounts_are_rejected(value):
    with pytest.raises(ValidationError):
        RewriteAutoClaimInputSchema().load({
            "description": "Glass", "payments": {"collision": value},
        })


def test_vehicle_number_alone_cannot_attach_the_wrong_carrier_vehicle(monkeypatch):
    preview = build(monkeypatch, [ENTERED, DETAIL.replace("1 of 1 | 2020 HONDA CIVIC", "1 of 1 | 2022 TOYOTA CAMRY")])
    assert preview["vehicles"][0]["vehicle_premium"] is None
    assert row(preview, "loss_of_use")["limit_amount"] == 3000
    assert any("identity does not match" in warning for warning in preview["warnings"])


def test_partial_table_declines_absent_optional_coverages(monkeypatch):
    preview = build(monkeypatch, [ENTERED, DETAIL.replace("Class/Liability/Collision 01/4/4", "")])
    assert row(preview, "collision")["is_waived"] is True
    assert "is_unrecorded" not in row(preview, "collision")
    assert any("verify coverage selections" in warning for warning in preview["warnings"])


def test_amounts_do_not_consume_the_next_line_or_a_word_starting_with_m():
    assert quote_preview._first_amount("Funeral\n8000", "^Funeral") is None
    assert quote_preview._first_amount("Funeral 8000\nMedical", "^Funeral") == 8000
    assert quote_preview._first_amount("Family Protection 2 M", "^Family Protection") == 2000000


def test_malformed_pdf_has_a_readable_validation_error(tmp_path):
    path = tmp_path / "bad.pdf"
    path.write_bytes(b"not a PDF")
    with pytest.raises(ValueError, match="unreadable"):
        quote_preview.parse_auto_quote_preview(str(path))


@pytest.mark.parametrize("filename", ["deborah_parsons_auto_quote.pdf", "dummy_quote_test.pdf"])
def test_local_user_sample_regression_without_committing_private_documents(filename):
    path = Path(__file__).resolve().parent / "fixtures" / filename
    if not path.exists():
        pytest.skip("Optional user-provided local PDF is not distributed with the tests.")
    preview = quote_preview.parse_auto_quote_preview(str(path))
    assert preview["schema_version"] == 2
    contacts = preview["applicant_contact"]
    assert len(contacts["addresses"]) == 1
    assert all(contacts["addresses"][0][field] for field in (
        "address1", "city", "province", "postal_code",
    ))
    expected_contact_count = 1 if filename.startswith("dummy") else 0
    assert len(contacts["phones"]) == len(contacts["emails"]) == expected_contact_count
    assert all(driver["licence_class"] == "G" and driver["licence_province"] == "ON" for driver in preview["drivers"])
    assert preview["insured_name"].split()[0] not in ("Mr", "Mrs", "Ms")
    if filename.startswith("dummy"):
        assert preview["carrier"] == "JEVCO"
        assert preview["premium"] == 9299
        assert [v["vehicle_premium"] for v in preview["vehicles"]] == [2907, 6392]
        assert [v["class_rating"] for v in preview["vehicles"]] == ["01", "07"]
        assert [v["annual_km"] for v in preview["vehicles"]] == [5000, 15000]
        assert [v["km_one_way"] for v in preview["vehicles"]] == [0, 15]
        assert [v["business_km"] for v in preview["vehicles"]] == [0, 6000]
        assert row(preview, "loss_of_use", 1)["limit_amount"] == 1500
        assert row(preview, "accident_forgiveness", 1)["is_waived"] is True
        assert json.loads(row(preview, "accident_benefits", 0)["notes"])["caregiver_condition"] == "impairment"
        driver = preview["drivers"][0]
        assert [claim["at_fault"] for claim in driver["claims"]] == [True, True, True, False]
        assert [claim["payments"]["collision"] for claim in driver["claims"]] == [1316, 15000, 6437, 1]
        assert len(driver["convictions"]) == len(driver["suspensions"]) == 1
        assert driver["suspensions"][0]["reinstate_date"] == "2025-06-10"
        assets = map_auto_extracted_to_assets({"auto_quote_preview": preview})
        assert assets["drivers"][0]["vehicle_assignments"] == [
            {"vehicle_key": vehicle["vehicle_uuid"], "role": "principal"}
            for vehicle in assets["vehicles"]
        ]
        assert assets["drivers"][0]["suspensions"][0]["duration_months"] == 0
        assert not any("suspension" in warning.lower() or "principal vehicle" in warning.lower()
                       for warning in preview["warnings"])
    else:
        assert preview["carrier"] == "CAA Insurance Company"
        assert [v["business_km"] for v in preview["vehicles"]] == [0]
        assets = map_auto_extracted_to_assets({"auto_quote_preview": preview})
        assert [v["business_km"] for v in assets["vehicles"]] == [0]
        assert preview["premium"] == 2975
        assert preview["vehicles"][0]["vehicle_premium"] == 2975
        assert row(preview, "opcf27")["limit_amount"] == 75000
        assert row(preview, "opcf_44")["limit_amount"] == 2000000
        benefits = json.loads(row(preview, "accident_benefits")["notes"])
        assert benefits["death_benefit"] == "25k_10k"
        assert benefits["income_replacement"] == "400"
        assert benefits["visitors_expenses"] is True


def test_parse_route_uses_shared_preview_without_database_access(monkeypatch):
    app = Flask(__name__)
    app.register_blueprint(auto_policy_bp, url_prefix="/auto-policy")
    seen = []

    def parse(path):
        assert Path(path).read_bytes() == b"local fixture"
        seen.append(path)
        return {"schema_version": 2, "vehicles": [], "drivers": [], "premium": 0}

    monkeypatch.setattr(quote_preview, "parse_auto_quote_preview", parse)
    response = app.test_client().post("/auto-policy/parse-quote", data={
        "file": (io.BytesIO(b"local fixture"), "quote.pdf"),
    })
    assert response.status_code == 200
    assert response.json["data"]["schema_version"] == 2
    assert not Path(seen[0]).exists()


def test_account_and_auto_routes_expose_the_same_canonical_preview(monkeypatch):
    from app.api import policy as policy_routes

    canonical = build(monkeypatch, [ENTERED, DETAIL])
    extracted = {"auto_quote_preview": canonical, "vehicles": [{}], "drivers": []}
    monkeypatch.setattr(quote_preview, "extract_auto_quote_with_preview", lambda _: extracted)
    query = SimpleNamespace(first=lambda: SimpleNamespace(customer_code="100001"))
    query.filter_by = lambda **_: query
    monkeypatch.setattr(policy_routes, "models", SimpleNamespace(Account=SimpleNamespace(query=query)))
    monkeypatch.setattr(policy_routes, "get_current_user", lambda: None)
    monkeypatch.setattr(policy_routes, "account_in_scope", lambda *_: True)
    monkeypatch.setattr(policy_routes, "_resolve_quote_line_of_business", lambda _: None)
    monkeypatch.setattr(policy_routes, "_resolve_quote_insurance_company", lambda _: None)
    monkeypatch.setattr(policy_routes, "_build_policy_number", lambda *_: "Q1")
    app = Flask(__name__)
    app.register_blueprint(auto_policy_bp, url_prefix="/auto-policy")
    app.add_url_rule("/accounts/<customer_code>/preview", view_func=policy_routes.import_quote_preview, methods=["POST"])
    client = app.test_client()
    account_response = client.post("/accounts/100001/preview", data={
        "file": (io.BytesIO(b"local fixture"), "quote.pdf"), "quote_type": "auto",
    })
    auto_response = client.post("/auto-policy/parse-quote", data={
        "file": (io.BytesIO(b"local fixture"), "quote.pdf"),
    })
    assert account_response.status_code == auto_response.status_code == 200
    assert account_response.json["data"]["auto_preview"] == auto_response.json["data"]
    assert account_response.json["data"]["suggested_start_date"] == canonical["effective_date"]
    assert account_response.json["data"]["suggested_insurance_company_name"] == canonical["carrier"]
