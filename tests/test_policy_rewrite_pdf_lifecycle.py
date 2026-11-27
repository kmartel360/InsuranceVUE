"""Real local PDF extraction followed by anonymized, disposable HTTP lifecycles.

The small adapter below models explicit operator selections; it is not the Vue
import mapper. No applicant/contact/licence/VIN data is saved in test records.
"""

import io
from copy import deepcopy
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from zoneinfo import ZoneInfo

import pdfplumber
import pytest

import models
from app.schemas.policy_rewrite_contracts import RewriteAutoVehicleInputModel
from app.services.policy.rewrite_auto.quote_preview import parse_auto_quote_preview
from tests.factories import make_account, make_member
from tests.test_account_reset import enable, preview, reset
from tests.test_policy_rewrite_auto_quotes import _rewrite_auto_setup


FIXTURES = Path(__file__).resolve().parent / "fixtures"
MONEY = ("gross_commission", "brokerage_amount", "branch_amount", "agent_amount")
CASES = [
    {
        "file": "Arianna.pdf", "carrier": "Echelon", "effective": "2026-07-13",
        "expiry": "2027-01-13", "premium": 6611,
        "vehicles": [(2017, "Lexus", "IS 300 4DR AWD", 6611, 1000000, None, None, None)],
        "history": (4, 0, 2, 0),
    },
    {
        "file": "deborah_parsons_auto_quote.pdf", "carrier": "CAA Insurance Company",
        "effective": "2026-11-16", "expiry": None, "premium": 2975,
        "vehicles": [(2019, "Toyota", "COROLLA XSE 4DR", 2975, 2000000, 1000, None, None)],
        "history": (0, 0, 0, 0),
    },
    {
        "file": "dummy_quote_test.pdf", "carrier": "JEVCO",
        "effective": "2026-11-05", "expiry": None, "premium": 9299,
        "vehicles": [
            (2018, "Jeep", "WRANGLER SPORT 4WD", 2907, 2000000, None, None, None),
            (2019, "Toyota", "COROLLA XSE 4DR", 6392, 2000000, 1000, None, None),
        ],
        "history": (4, 1, 0, 1),
    },
    {
        "file": "updated.pdf", "carrier": "CAA Insurance Company",
        "effective": "2026-06-17", "expiry": None, "premium": 2798,
        "vehicles": [(2016, "Ford", "FIESTA ST 5DR", 2798, 1000000, None, 1000, 1000)],
        "history": (2, 2, 0, 0),
    },
]


@pytest.fixture(scope="module", params=CASES, ids=lambda case: case["file"])
def pdf_quote(request):
    case = request.param
    path = FIXTURES / case["file"]
    assert path.is_file(), f"Required local acceptance PDF is missing: {case['file']}"
    return case, parse_auto_quote_preview(str(path))


@pytest.fixture
def clock(pdf_quote, monkeypatch):
    from app.routers import policy_rewrite_changes
    from app.services.policy import rewrite_change_service

    start = date.fromisoformat(pdf_quote[0]["effective"])
    now = datetime.combine(start + timedelta(days=30), datetime.min.time(), timezone.utc).replace(hour=17)

    class FixedDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return now.astimezone(tz) if tz else now.replace(tzinfo=None)

    monkeypatch.setattr(policy_rewrite_changes, "datetime", FixedDatetime)
    monkeypatch.setattr(rewrite_change_service, "datetime", FixedDatetime)
    return start


def data(response, expected=200):
    assert response.status_code == expected, response.json
    assert response.json["success"] is True
    return response.json["data"]


def anonymized_contract(parsed, members):
    vehicles = []
    for index, source in enumerate(parsed["vehicles"]):
        vehicle = {
            key: deepcopy(value) for key, value in source.items()
            if key in RewriteAutoVehicleInputModel.model_fields and key != "coverages"
        }
        vehicle.update(
            vehicle_key=f"test-vehicle-{index + 1}", vin=f"TESTVIN{index + 1:010d}",
            purchase_date=None,
            quoted_premium=source["vehicle_premium"],
            coverages=[{
                "coverage_code": row["coverage_code"],
                "state": "unknown" if row.get("is_unrecorded") else "excluded" if row["is_waived"] else "included",
                **{key: deepcopy(row.get(key)) for key in ("limit_amount", "deductible", "notes")},
                "endorsements": deepcopy(row["endorsements"]),
            } for row in source["coverages"]],
        )
        vehicles.append(vehicle)
    drivers = []
    for index, source in enumerate(parsed["drivers"]):
        driver = {
            "member_id": members[index].id,
            "first_name": "Synthetic", "last_name": f"Driver {index + 1}",
            "date_of_birth": "1990-01-01", "licence_number": "TEST123",
            "licence_class": "G", "licence_province": "ON", "role": "principal",
            "claims": [{
                "date": "2020-01-01", "description": "Synthetic claim", "at_fault": False,
                "source_charge": "No", "vehicle_involved": "Synthetic vehicle",
                "payments": {key: 100 for key in entry.get("payments", {})},
            } for entry in source["claims"]],
            "convictions": [{
                "date": "2020-01-01", "conviction_type": "Synthetic conviction", "severity": "minor",
            } for _ in source["convictions"]],
            "lapses": [{
                "date": "2020-01-01", "reinstate_date": "2020-02-01",
                "duration_months": 1, "description": "Synthetic lapse",
            } for _ in source["lapses"]],
            "suspensions": [{
                "date": "2020-01-01", "reinstate_date": "2020-02-01",
                "duration_months": 1, "description": "Synthetic suspension",
            } for _ in source["suspensions"]],
        }
        source_name = f'{source["first_name"]} {source["last_name"]}'.casefold()
        driver["vehicle_assignments"] = [
            {"vehicle_key": vehicle["vehicle_key"], "role": role["role"]}
            for raw, vehicle in zip(parsed["vehicles"], vehicles)
            for role in raw["driver_roles"] if role["name"].casefold() == source_name
        ]
        drivers.append(driver)
    return {"vehicles": vehicles, "drivers": drivers}


@pytest.fixture
def issued_policy(compat_asgi_client, db, make_user, admin_headers, pdf_quote, clock):
    case, _ = pdf_quote
    client = compat_asgi_client
    with (FIXTURES / case["file"]).open("rb") as source:
        parsed = data(client.post("/api/policy-rewrite/auto/parse-quote", headers=admin_headers,
                                  data={"file": (source, "quote.pdf")}))
    assert models.PolicyRewriteQuote.query.count() == 0
    account, _, company, lob, agreement = _rewrite_auto_setup(db, make_user)
    company.name = case["carrier"]
    agreement.commission_rate = Decimal(".1250")
    models.UserCommissionAgreement.query.one().user_percentage = Decimal("65")
    db.session.commit()
    members = [
        make_member(db, account, first_name="Synthetic", last_name=f"Driver {index + 1}")
        for index in range(len(parsed["drivers"]))
    ]
    base = f"/api/accounts/{account.customer_code}/policy-rewrite/quotes"
    # Expiry absent from the source is an explicit test operator choice, not extraction.
    expiry = parsed["expiry_date"] or clock.replace(year=clock.year + 1).isoformat()
    payload = {
        "insurance_company_id": company.id, "line_of_business_id": lob.id,
        "commission_agreement_id": agreement.id, "start_date": case["effective"],
        "expiry_date": expiry, "named_insured_ids": [members[0].id],
        "contract_data": anonymized_contract(parsed, members),
        "policy_number": "PDF-ACCEPTANCE", "premium": parsed["premium"],
    }
    created = data(client.post(base, headers=admin_headers, json=payload), 201)
    path = f"{base}/{created['id']}"
    data(client.post(path + "/review", headers=admin_headers, json={"version": created["version"]}))
    issued = data(client.post(path + "/issue", headers=admin_headers, json={
        "version": created["version"], "financials": None,
    }))
    assert issued["status"] == "issued"
    assert issued["transaction"]["status"] == "pending"
    assert all(issued["transaction"][field] is None for field in MONEY)
    original = evidence()
    finalized = data(client.post(path + "/finalize-financials", headers=admin_headers, json={
        "version": issued["version"], "statement_month": clock.strftime("%Y-%m"),
    }))
    assert_amounts(finalized["transaction"], case["premium"])
    assert evidence() == original
    issued = data(client.get(path, headers=admin_headers))
    assert issued["contract_data"]["vehicles"][0]["vin"].startswith("TESTVIN")
    return client, path, issued, account, agreement


def version(client, path, headers):
    return data(client.get(path, headers=headers))["version"]


def listing(client, path, headers):
    return data(client.get(path + "/changes", headers=headers))


def change(client, path, headers, effective, premium, limit):
    started = data(client.post(path + "/changes", headers=headers, json={
        "version": version(client, path, headers), "effective_at": effective,
    }), 201)
    draft = started["change"]
    snapshot = deepcopy(draft["contract_snapshot"])
    for driver in snapshot["contract_data"]["drivers"]:
        driver.pop("member_snapshot", None)
    tpl = next(row for row in snapshot["contract_data"]["vehicles"][0]["coverages"] if row["coverage_code"] == "tpl")
    tpl["limit_amount"] = limit
    return data(client.put(f"{path}/changes/{draft['id']}", headers=headers, json={
        "version": started["version"], "effective_at": effective, "premium": premium,
        "named_insured_ids": [row["member_id"] for row in snapshot["named_insureds"]],
        "contract_data": snapshot["contract_data"], "policy_information": snapshot["policy_information"],
    }))


def bind(client, path, headers, result, financials=None):
    endpoint = f"{path}/changes/{result['change']['id']}"
    data(client.post(endpoint + "/review", headers=headers, json={"version": result["version"]}))
    issued = data(client.post(endpoint + "/issue", headers=headers, json={
        "version": result["version"], "financials": financials,
    }))
    review = models.PolicyRewriteRevision.query.filter_by(change_id=result["change"]["id"], revision_type="change_review").one()
    revision = models.PolicyRewriteRevision.query.filter_by(change_id=result["change"]["id"], revision_type="change_issue").one()
    assert revision.contract_snapshot == review.contract_snapshot
    assert revision.quote_version == review.quote_version
    return issued


def reverse(client, path, headers, change_id, financials=None):
    return data(client.post(f"{path}/changes/{change_id}/reverse", headers=headers, json={
        "version": version(client, path, headers), "financials": financials,
    }))


def finalize(client, path, headers, transaction_id, premium, month):
    return data(client.post(f"{path}/changes/transactions/{transaction_id}/finalize", headers=headers, json={
        "version": version(client, path, headers), "premium": premium, "statement_month": month,
    }))


def expected_amounts(premium):
    gross = (Decimal(str(premium)) * Decimal(".125")).quantize(Decimal(".01"), rounding=ROUND_HALF_UP)
    brokerage = (gross * Decimal(".10")).quantize(Decimal(".01"), rounding=ROUND_HALF_UP)
    agent = (gross * Decimal(".65")).quantize(Decimal(".01"), rounding=ROUND_HALF_UP)
    return gross, brokerage, gross - brokerage - agent, agent


def assert_amounts(transaction, premium):
    assert tuple(Decimal(str(transaction[field])) for field in MONEY) == expected_amounts(premium)
    assert Decimal(str(transaction["premium"])) == Decimal(str(premium))


def evidence():
    return {
        row.id: deepcopy(row.contract_snapshot)
        for row in models.PolicyRewriteRevision.query.all()
    }


def test_real_pdf_source_facts_and_parse_endpoint(pdf_quote, compat_asgi_client, admin_headers):
    case, parsed = pdf_quote
    with pdfplumber.open(FIXTURES / case["file"]) as pdf:
        pages = [page.extract_text() or "" for page in pdf.pages]
    text = "\n".join(pages)
    assert f'Total Premium ${case["premium"]:,.2f}' in text
    assert date.fromisoformat(case["effective"]).strftime("%m/%d/%Y") in text
    assert parsed["premium"] == case["premium"]
    assert parsed["carrier"] == case["carrier"]
    assert parsed["effective_date"] == case["effective"]
    assert parsed["expiry_date"] == case["expiry"]
    assert parsed["warnings"] == []
    assert len(parsed["vehicles"]) == len(case["vehicles"])
    assert len(parsed["drivers"]) == 1
    for actual, expected in zip(parsed["vehicles"], case["vehicles"]):
        year, make, model, premium, tpl, all_perils, collision, comprehensive = expected
        assert f"{year} {make.upper()} {model}" in text
        assert actual["source"] == "carrier_detail"
        assert (actual["year"], actual["make"], actual["model"], actual["vehicle_premium"]) == (year, make, model, premium)
        rows = {row["coverage_code"]: row for row in actual["coverages"]}
        assert rows["tpl"]["limit_amount"] == tpl
        assert rows["dcpd"]["deductible"] == 0
        for code, deductible in (("all_perils", all_perils), ("collision", collision), ("comprehensive", comprehensive)):
            assert rows[code]["is_waived"] is (deductible is None)
            assert rows[code]["deductible"] == deductible
        if actual["ownership"] == "leased":
            assert "#5a Rent or Lease" in text
            assert rows["opcf_5a"]["is_waived"] is False
            assert rows["opcf_23a"]["is_waived"] is False
    assert sum(row["vehicle_premium"] for row in parsed["vehicles"]) == parsed["premium"]
    assert tuple(len(parsed["drivers"][0][key]) for key in ("claims", "convictions", "lapses", "suspensions")) == case["history"]
    with (FIXTURES / case["file"]).open("rb") as source:
        uploaded = data(compat_asgi_client.post("/api/policy-rewrite/auto/parse-quote", headers=admin_headers,
                                    data={"file": (source, "quote.pdf")}))
    assert uploaded["premium"] == case["premium"]
    assert len(uploaded["vehicles"]) == len(case["vehicles"])
    assert models.PolicyRewriteQuote.query.count() == models.Account.query.count() == 0


@pytest.mark.parametrize("premium", ["100.01", "-100.01", "0.00"])
def test_pdf_issue_finalize_and_exact_reversal(issued_policy, admin_headers, clock, premium, db):
    client, path, opening, _, agreement = issued_policy
    opening_evidence = evidence()
    assert_amounts(opening["transaction"], opening["premium"])
    effective = f"{clock + timedelta(days=30)}T00:01"
    saved = change(client, path, admin_headers, effective, None, "3000000")
    issued = bind(client, path, admin_headers, saved)
    transaction = issued["change"]["transactions"][0]
    assert transaction["status"] == "pending"
    assert transaction["premium"] is None
    assert all(transaction[field] is None for field in MONEY)
    assert listing(client, path, admin_headers)["premium_complete"] is False
    immutable = evidence()
    agreement.commission_rate = Decimal(".99")
    models.UserCommissionAgreement.query.one().user_percentage = Decimal("5")
    db.session.commit()
    confirmed = finalize(client, path, admin_headers, transaction["id"], premium, "2027-01")
    assert_amounts(confirmed["transaction"], premium)
    reversed_change = reverse(client, path, admin_headers, issued["change"]["id"], {"statement_month": "2027-02"})
    original, reversal = reversed_change["change"]["transactions"]
    assert original["status"] == reversal["status"] == "confirmed"
    assert reversal["reversal_of_id"] == original["id"]
    assert reversal["statement_month"] == "2027-02"
    for field in ("premium", *MONEY):
        assert Decimal(str(reversal[field])) == -Decimal(str(original[field]))
    current = listing(client, path, admin_headers)
    assert current["latest_change_id"] is None
    assert current["latest_contract"] == current["applicable_contract"] == current["opening_contract"]
    assert current["net_term_premium"] == opening["premium"]
    assert current["pending_transactions"] == 0
    assert evidence() == immutable
    assert all(evidence()[key] == value for key, value in opening_evidence.items())
    assert models.PolicyRewriteTransaction.query.count() == 3
    assert models.PolicyTerm.query.count() == models.AutoPolicy.query.count() == models.BillingLedger.query.count() == 0
    assert models.AuditLog.query.filter_by(entity_type="policy_rewrite_change").count() == 5
    assert models.AuditLog.query.filter_by(entity_type="policy_rewrite_transaction").count() == 3
    duplicate = client.post(f"{path}/changes/{issued['change']['id']}/reverse", headers=admin_headers, json={
        "version": current["version"], "financials": None,
    })
    assert duplicate.status_code == 409
    assert models.PolicyRewriteTransaction.query.count() == 3


@pytest.mark.parametrize("premium", ["100.01", "-100.01", "0.00"])
def test_pdf_change_confirms_known_signed_premium_at_issue(issued_policy, admin_headers, clock, premium):
    client, path, opening, _, _ = issued_policy
    result = bind(client, path, admin_headers, change(
        client, path, admin_headers, f"{clock + timedelta(days=30)}T00:01", premium, "3000000",
    ), {"statement_month": "2027-01"})
    assert_amounts(result["change"]["transactions"][0], premium)
    assert result["change"]["transactions"][0]["status"] == "confirmed"
    current = listing(client, path, admin_headers)
    assert Decimal(str(current["net_term_premium"])) == Decimal(str(opening["premium"])) + Decimal(premium)
    assert current["premium_complete"] is True
    assert current["pending_transactions"] == 0


def test_pdf_unknown_premium_reversal_finalizes_original_before_inverse(issued_policy, admin_headers, clock):
    client, path, opening, _, _ = issued_policy
    result = bind(client, path, admin_headers, change(
        client, path, admin_headers, f"{clock + timedelta(days=30)}T00:01", None, "3000000",
    ))
    result = reverse(client, path, admin_headers, result["change"]["id"])
    original, reversal = result["change"]["transactions"]
    assert original["premium"] is reversal["premium"] is None
    assert listing(client, path, admin_headers)["net_term_premium"] is None
    immutable = evidence()
    premature = client.post(f"{path}/changes/transactions/{reversal['id']}/finalize", headers=admin_headers, json={
        "version": result["version"], "premium": "-100.01", "statement_month": "2027-02",
    })
    assert premature.status_code == 409
    confirmed = finalize(client, path, admin_headers, original["id"], "-100.01", "2027-01")
    assert_amounts(confirmed["transaction"], "-100.01")
    current = listing(client, path, admin_headers)
    saved_reversal = next(row for row in current["changes"][0]["transactions"] if row["id"] == reversal["id"])
    assert saved_reversal["premium"] == 100.01
    assert saved_reversal["status"] == "pending"
    assert all(saved_reversal[field] is None for field in MONEY)
    assert current["net_term_premium"] == opening["premium"]
    assert current["pending_transactions"] == 1
    inverse = finalize(client, path, admin_headers, reversal["id"], "100.01", "2027-02")["transaction"]
    for field in ("premium", *MONEY):
        assert Decimal(str(inverse[field])) == -Decimal(str(confirmed["transaction"][field]))
    assert listing(client, path, admin_headers)["pending_transactions"] == 0
    assert evidence() == immutable


def test_pdf_sequential_current_future_stale_and_latest_first(issued_policy, admin_headers, clock):
    client, path, _, _, _ = issued_policy
    today = clock + timedelta(days=30)
    future = clock + timedelta(days=60)
    first = bind(client, path, admin_headers, change(client, path, admin_headers, f"{today}T00:01", "0", "3000000"),
                 {"statement_month": "2027-01"})
    stale = change(client, path, admin_headers, f"{future}T00:01", "20", "4000000")
    second = bind(client, path, admin_headers, change(client, path, admin_headers, f"{future}T00:01", "100.01", "5000000"),
                  {"statement_month": "2027-02"})
    current = listing(client, path, admin_headers)
    def limit(snapshot):
        return next(row["limit_amount"] for row in snapshot["contract_data"]["vehicles"][0]["coverages"] if row["coverage_code"] == "tpl")
    assert Decimal(limit(current["applicable_contract"])) == Decimal("3000000")
    assert Decimal(limit(current["latest_contract"])) == Decimal("5000000")
    assert second["change"]["source_change_id"] == first["change"]["id"]
    immutable = evidence()
    for endpoint, payload in [
        (path + "/changes", {"effective_at": f"{today + timedelta(days=1)}T00:01"}),
        (f"{path}/changes/{first['change']['id']}/reverse", {"financials": None}),
        (f"{path}/changes/{stale['change']['id']}/review", {}),
    ]:
        response = client.post(endpoint, headers=admin_headers, json={"version": current["version"], **payload})
        assert response.status_code == 409
        assert version(client, path, admin_headers) == current["version"]
    assert evidence() == immutable
    reverse(client, path, admin_headers, second["change"]["id"], {"statement_month": "2027-03"})
    current = listing(client, path, admin_headers)
    assert current["latest_change_id"] == first["change"]["id"]
    assert current["latest_contract"] == current["applicable_contract"]
    earlier = change(client, path, admin_headers, f"{today + timedelta(days=1)}T00:01", "0", "4000000")
    assert earlier["change"]["source_change_id"] == first["change"]["id"]
    reverse(client, path, admin_headers, first["change"]["id"], {"statement_month": "2027-03"})
    current = listing(client, path, admin_headers)
    assert current["latest_contract"] == current["opening_contract"]
    assert Decimal(str(current["net_term_premium"])) == Decimal(current["opening_contract"]["premium"])


def test_pdf_future_change_applies_at_toronto_effective_minute(issued_policy, admin_headers, clock, monkeypatch):
    from app.routers import policy_rewrite_changes

    client, path, _, _, _ = issued_policy
    effective = f"{clock + timedelta(days=60)}T00:01"
    issued = bind(client, path, admin_headers, change(client, path, admin_headers, effective, "0", "3000000"))
    instant = datetime.fromisoformat(effective).replace(tzinfo=ZoneInfo("America/Toronto")).astimezone(timezone.utc)
    as_of = instant - timedelta(seconds=1)

    class BoundaryDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return as_of.astimezone(tz) if tz else as_of.replace(tzinfo=None)

    monkeypatch.setattr(policy_rewrite_changes, "datetime", BoundaryDatetime)
    before = listing(client, path, admin_headers)
    assert before["applicable_contract"] == before["opening_contract"]
    assert before["latest_change_id"] == issued["change"]["id"]
    for as_of in (instant, instant + timedelta(minutes=1)):
        current = listing(client, path, admin_headers)
        assert current["applicable_contract"] == current["latest_contract"]
        assert current["applicable_contract"] != current["opening_contract"]


def test_pdf_reset_and_repeat_same_policy_identity(issued_policy, admin_headers, pdf_quote, clock, db, tmp_path, monkeypatch):
    from app.utils.documents.file_storage import FileStorageService

    monkeypatch.setattr(FileStorageService, "BASE_UPLOAD_DIR", tmp_path)
    client, path, opening, account, agreement = issued_policy
    issued = bind(client, path, admin_headers, change(
        client, path, admin_headers, f"{clock + timedelta(days=30)}T00:01", None, "3000000",
    ))
    reverse(client, path, admin_headers, issued["change"]["id"])
    enable(db)
    account.is_test_data = True
    code = account.customer_code
    context = {key: getattr(account, key) for key in ("brokerage_id", "branch_id", "writing_user_id")}
    member_ids = [row["member_id"] for row in opening["named_insureds"]]
    db.session.commit()
    loaded = preview(client, code, admin_headers)
    audit_count = models.AuditLog.query.count()
    data(reset(client, code, admin_headers, loaded))
    assert db.session.get(models.Account, code) is None
    assert models.PolicyRewriteQuote.query.count() == models.PolicyRewriteTransaction.query.count() == models.PolicyRewriteRevision.query.count() == 0
    assert models.PolicyRewriteChange.query.count() == 0
    assert models.AuditLog.query.count() > audit_count
    assert all(db.session.get(models.AccountMember, key) is None for key in member_ids)
    account = make_account(db, customer_code=code, policy_rewrite_enabled=True, **context)
    members = [make_member(db, account, first_name="Synthetic", last_name=f"Driver {index + 1}")
               for index in range(len(pdf_quote[1]["drivers"]))]
    with (FIXTURES / pdf_quote[0]["file"]).open("rb") as source:
        reparsed = data(client.post("/api/policy-rewrite/auto/parse-quote", headers=admin_headers,
                                    data={"file": (source, "quote.pdf")}))
    payload = {
        "insurance_company_id": agreement.insurance_company_id, "line_of_business_id": agreement.line_of_business_id,
        "commission_agreement_id": agreement.id, "policy_number": opening["policy_number"],
        "start_date": opening["start_date"], "expiry_date": opening["expiry_date"], "premium": opening["premium"],
        "named_insured_ids": [members[0].id], "contract_data": anonymized_contract(reparsed, members),
    }
    base = path.rsplit("/", 1)[0]
    created = data(client.post(base, headers=admin_headers, json=payload), 201)
    new_path = f"{base}/{created['id']}"
    data(client.post(new_path + "/review", headers=admin_headers, json={"version": created["version"]}))
    issued = data(client.post(new_path + "/issue", headers=admin_headers, json={"version": created["version"], "financials": None}))
    assert issued["status"] == "issued"
    assert issued["transaction"]["status"] == "pending"
    assert models.PolicyRewriteQuote.query.count() == 1


@pytest.mark.parametrize("filename", ["tenants.pdf", "Blake Petel - test.pdf"])
def test_non_auto_or_image_only_pdf_is_rejected_without_business_writes(compat_asgi_client, admin_headers, filename):
    with (FIXTURES / filename).open("rb") as source:
        response = compat_asgi_client.post("/api/policy-rewrite/auto/parse-quote", headers=admin_headers,
                               data={"file": (source, "quote.pdf")})
    assert response.status_code == 400
    assert response.json["success"] is False
    assert models.PolicyRewriteQuote.query.count() == models.PolicyRewriteTransaction.query.count() == 0


def test_unreadable_pdf_is_rejected_without_business_writes(compat_asgi_client, admin_headers):
    response = compat_asgi_client.post("/api/policy-rewrite/auto/parse-quote", headers=admin_headers,
                           data={"file": (io.BytesIO(b"not a PDF"), "quote.pdf")})
    assert response.status_code == 400
    assert models.PolicyRewriteQuote.query.count() == 0
