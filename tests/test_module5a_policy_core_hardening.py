"""Module 5A regression tests: Policy Core, Auto, Garage Auto & Rollout Retirement."""

from contextlib import nullcontext
from datetime import date
from decimal import Decimal
import io
from types import SimpleNamespace

import pytest

import models
from app.services.policy import rewrite_lines
from app.services.policy.rewrite_auto import coverage_catalogue, quote_preview
from app.services.policy.rewrite_auto.applied_systems_auto_extractor import _parse_date
from app.services.policy.rewrite_auto_quote_service import (
    commission_amounts,
    financial_basis_identity,
)
from tests.auth_support import established_session_headers
from tests.factories import make_account, make_branch, make_member
from tests.test_policy_rewrite_auto_quotes import _quote_payload, _rewrite_auto_setup


def _make_scoped_broker_headers(db, make_user, *, brokerage, branch, email):
    role = models.Role(
        name=f"M5A Broker {email}",
        description="Scoped branch broker",
        permissions=["policies.read", "policies.write", "policies.issue", "accounts.read"],
    )
    db.session.add(role)
    db.session.flush()
    user = make_user(
        email=email,
        is_admin=False,
        brokerage_id=brokerage.id,
        branch_id=branch.id,
    )
    user.roles.append(role)
    db.session.commit()
    return user, established_session_headers(user)


def test_driver_history_is_scoped_to_caller_branch_and_excludes_withdrawn(
    compat_asgi_client, db, make_user
):
    brokerage = models.Brokerage(name="M5A Driver Scope Brokerage")
    db.session.add(brokerage)
    db.session.flush()
    branch_a = make_branch(db, brokerage=brokerage, name="Branch A")
    branch_b = make_branch(db, brokerage=brokerage, name="Branch B")

    user_a, headers_a = _make_scoped_broker_headers(
        db, make_user, brokerage=brokerage, branch=branch_a, email="m5a-branch-a@example.test"
    )
    user_b, headers_b = _make_scoped_broker_headers(
        db, make_user, brokerage=brokerage, branch=branch_b, email="m5a-branch-b@example.test"
    )

    account_a = make_account(
        db, brokerage_id=brokerage.id, branch_id=branch_a.id, writing_user_id=user_a.id
    )
    account_b = make_account(
        db, brokerage_id=brokerage.id, branch_id=branch_b.id, writing_user_id=user_b.id
    )
    shared_member = make_member(db, account_a, first_name="Shared", last_name="Driver")
    db.session.add(
        models.AccountMemberLink(
            customer_code=account_b.customer_code,
            member_id=shared_member.id,
            member_type="insured",
            is_primary=True,
        )
    )
    company = models.InsuranceCompany(name="M5A Scope Insurer")
    lob = models.LineOfBusiness(name="M5A Scope Auto", coverage_type="auto", business_segment="personal")
    db.session.add_all([company, lob])
    db.session.flush()
    agreement = models.CommissionCompanyAgreement(
        insurance_company_id=company.id,
        line_of_business_id=lob.id,
        transaction_types="NBS",
        commission_rate=Decimal("0.12"),
        effective_date=date(2020, 1, 1),
    )
    db.session.add_all(
        [
            agreement,
            models.BrokerageBranchAgreement(
                brokerage_id=brokerage.id,
                branch_id=branch_a.id,
                transaction_type="NBS",
                brokerage_percentage=Decimal("10"),
            ),
            models.BrokerageBranchAgreement(
                brokerage_id=brokerage.id,
                branch_id=branch_b.id,
                transaction_type="NBS",
                brokerage_percentage=Decimal("10"),
            ),
            models.UserCommissionAgreement(
                branch_id=branch_a.id,
                user_id=user_a.id,
                transaction_type="NBS",
                user_percentage=Decimal("60"),
            ),
            models.UserCommissionAgreement(
                branch_id=branch_b.id,
                user_id=user_b.id,
                transaction_type="NBS",
                user_percentage=Decimal("60"),
            ),
        ]
    )
    db.session.commit()

    # Active quote on Branch A
    payload_a = _quote_payload(shared_member, company, lob, agreement)
    payload_a["contract_data"]["drivers"][0]["licence_number"] = "A1111-11111-11111"
    res_a = compat_asgi_client.post(
        f"/api/accounts/{account_a.customer_code}/policy-rewrite/quotes",
        json=payload_a,
        headers=headers_a,
    )
    assert res_a.status_code == 201, res_a.json

    # Withdrawn quote on Branch A (must NOT leak into history)
    payload_withdrawn = _quote_payload(shared_member, company, lob, agreement)
    payload_withdrawn["contract_data"]["drivers"][0]["licence_number"] = "W9999-99999-99999"
    res_w = compat_asgi_client.post(
        f"/api/accounts/{account_a.customer_code}/policy-rewrite/quotes",
        json=payload_withdrawn,
        headers=headers_a,
    )
    assert res_w.status_code == 201
    withdraw = compat_asgi_client.post(
        f"/api/accounts/{account_a.customer_code}/policy-rewrite/quotes/{res_w.json['data']['id']}/withdraw",
        json={"version": res_w.json["data"]["version"]},
        headers=headers_a,
    )
    assert withdraw.status_code == 200

    # Active quote on Branch B with different licence number
    payload_b = _quote_payload(shared_member, company, lob, agreement)
    payload_b["contract_data"]["drivers"][0]["licence_number"] = "B2222-22222-22222"
    res_b = compat_asgi_client.post(
        f"/api/accounts/{account_b.customer_code}/policy-rewrite/quotes",
        json=payload_b,
        headers=headers_b,
    )
    assert res_b.status_code == 201, res_b.json

    # Branch A caller sees ONLY Branch A's non-withdrawn driver record (not Branch B, not withdrawn)
    history_a = compat_asgi_client.get(
        f"/api/policy-rewrite/auto/members/{shared_member.id}/driver-history",
        headers=headers_a,
    )
    assert history_a.status_code == 200, history_a.json
    assert not history_a.json["candidates"]
    assert history_a.json["data"]["licence_number"] == "A1111-11111-11111"

    # Branch B caller sees ONLY Branch B's driver record
    history_b = compat_asgi_client.get(
        f"/api/policy-rewrite/auto/members/{shared_member.id}/driver-history",
        headers=headers_b,
    )
    assert history_b.status_code == 200, history_b.json
    assert not history_b.json["candidates"]
    assert history_b.json["data"]["licence_number"] == "B2222-22222-22222"


def test_parse_quote_rejects_non_pdf_empty_and_oversized_files(
    compat_asgi_client, admin_headers, monkeypatch
):
    from app.services.policy import rewrite_quote_api_service

    # Non-PDF magic bytes
    bad_magic = compat_asgi_client.post(
        "/api/policy-rewrite/auto/parse-quote",
        data={"file": (io.BytesIO(b"<html>not a pdf</html>"), "quote.pdf")},
        headers=admin_headers,
    )
    assert bad_magic.status_code == 400
    assert "valid PDF" in bad_magic.json["message"]

    # Empty file
    empty = compat_asgi_client.post(
        "/api/policy-rewrite/auto/parse-quote",
        data={"file": (io.BytesIO(b""), "quote.pdf")},
        headers=admin_headers,
    )
    assert empty.status_code == 400

    # Oversized file (monkeypatch max to 64 bytes to keep test fast)
    monkeypatch.setattr(rewrite_quote_api_service, "_MAX_QUOTE_PDF_BYTES", 64)
    oversized = compat_asgi_client.post(
        "/api/policy-rewrite/auto/parse-quote",
        data={"file": (io.BytesIO(b"%PDF-1.4\n" + b"A" * 100), "quote.pdf")},
        headers=admin_headers,
    )
    assert oversized.status_code == 400
    assert "maximum allowed size" in oversized.json["message"].lower()


def test_quote_preview_parser_hardening_edge_cases(monkeypatch):
    # Invalid / extreme amounts return None instead of raising InvalidOperation
    assert quote_preview._amount("N/A") is None
    assert quote_preview._amount("$.") is None
    assert quote_preview._amount("1e999") is None
    assert quote_preview._amount("$2,000,000") == 2_000_000.0

    # Invalid calendar dates return None
    assert _parse_date("02/31/2026") is None
    assert _parse_date("2026-02-31") is None
    assert _parse_date("02/28/2026") == "2026-02-28"

    # Disclaimer text mentioning OPCF 49 must NOT mark DCPD declined
    pages = [
        "Vehicle 1 of 1 | Private Passenger - 2022 HONDA CIVIC (123)\n"
        "Private Passenger 1HGCM82633A004352\nCoverages\nBodily Injury (2,000,000)\n",
        "Test Carrier\nQ1 | New Business | Effective Date: 11/05/2026\n"
        "Total Premium $1,200.00\nOperator PRIN. TOTALS\nClass/Liability/Collision 01/9/9\n"
        "Bodily Injury 2 M 50 50\nDirect Compensation 0 20 20\nAccident Benefits 30 30\n"
        "Uninsured Automobile 1 1\n"
        "Note: Contact your broker if you wish to discuss OPCF 49 DCPD opt-out.\n"
        "Total Premium $1,200.00 $1,200.00\n1 of 1 | 2022 HONDA CIVIC (123)\n",
    ]
    monkeypatch.setattr(
        quote_preview.pdfplumber,
        "open",
        lambda _: nullcontext(
            SimpleNamespace(pages=[SimpleNamespace(extract_words=lambda: []) for _ in pages])
        ),
    )
    result = quote_preview.build_auto_quote_preview(
        {"vehicles": [{}], "drivers": [], "prospect_info": {}, "metadata": {"pages_text": pages}},
        "unused.pdf",
    )
    covs = {row["coverage_code"]: row for row in result["vehicles"][0]["coverages"]}
    assert covs["dcpd"]["is_waived"] is False

    # Actual OPCF 49 coverage row DOES mark DCPD declined and prevents PAK6 from expanding loss_of_use
    pages_opcf49 = [
        pages[0],
        "Test Carrier\nQ1 | New Business | Effective Date: 11/05/2026\n"
        "Total Premium $1,200.00\nOperator PRIN. TOTALS\nClass/Liability/Collision 01/9/9\n"
        "Bodily Injury 2 M 50 50\nOPCF 49 Agreement Not to Recover 0 0\nAccident Benefits 30 30\n"
        "Uninsured Automobile 1 1\n20/27 PAK6 140 140\n"
        "Total Premium $1,200.00 $1,200.00\n1 of 1 | 2022 HONDA CIVIC (123)\n",
    ]
    result_49 = quote_preview.build_auto_quote_preview(
        {
            "vehicles": [{}],
            "drivers": [],
            "prospect_info": {},
            "metadata": {"pages_text": pages_opcf49},
        },
        "unused.pdf",
    )
    covs_49 = {row["coverage_code"]: row for row in result_49["vehicles"][0]["coverages"]}
    assert covs_49["dcpd"]["is_waived"] is True
    assert covs_49["loss_of_use"]["is_waived"] is True
    assert covs_49["opcf27"]["is_waived"] is False


def test_commission_amounts_allow_chargeback_false_and_zero_branch_rounding():
    # Negative premium with allow_chargeback=False: agent=0, brokerage keeps its %, branch absorbs rest
    basis_no_cb = {
        "company": {"rate": "0.10"},
        "brokerage": {"percentage": "10"},
        "branch": {"percentage": "30"},
        "agent": {"percentage": "60", "allow_chargeback": False},
    }
    gross, brokerage, branch, agent = commission_amounts(Decimal("-1000.00"), basis_no_cb)
    assert (gross, brokerage, branch, agent) == (
        Decimal("-100.00"),
        Decimal("-10.00"),
        Decimal("-90.00"),
        Decimal("0.00"),
    )
    assert brokerage + branch + agent == gross

    # Same negative premium with allow_chargeback=True: normal pro-rata split
    basis_cb = {
        "company": {"rate": "0.10"},
        "brokerage": {"percentage": "10"},
        "branch": {"percentage": "30"},
        "agent": {"percentage": "60", "allow_chargeback": True},
    }
    assert commission_amounts(Decimal("-1000.00"), basis_cb) == (
        Decimal("-100.00"),
        Decimal("-10.00"),
        Decimal("-30.00"),
        Decimal("-60.00"),
    )

    # Zero-branch $0.01 rounding edge case (50% brokerage / 0% branch / 50% agent) must never produce negative branch
    basis_zero_branch = {
        "company": {"rate": "1.00"},
        "brokerage": {"percentage": "50"},
        "branch": {"percentage": "0"},
        "agent": {"percentage": "50"},
    }
    g, brk, brn, agt = commission_amounts(Decimal("0.01"), basis_zero_branch)
    assert (g, brk, brn, agt) == (
        Decimal("0.01"),
        Decimal("0.01"),
        Decimal("0.00"),
        Decimal("0.00"),
    )
    assert brk + brn + agt == g

    # financial_basis_identity ignores mutable company.name
    b1 = {
        "company": {"id": 1, "name": "Old Insurer Name", "rate": "0.12"},
        "brokerage": {"id": 1, "percentage": "10"},
        "branch": {"id": 1, "percentage": "30"},
        "agent": {"id": 1, "percentage": "60"},
    }
    b2 = {
        "company": {"id": 9, "name": "Renamed Insurer Name", "rate": "0.15"},
        "brokerage": {"id": 1, "percentage": "20"},
        "branch": {"id": 1, "percentage": "20"},
        "agent": {"id": 1, "percentage": "60"},
    }
    assert financial_basis_identity(b1) == financial_basis_identity(b2)


def test_auto_snapshot_drivers_tolerates_ended_link_and_renew_blocks_unrecorded_assets(
    compat_asgi_client, db, make_user, admin_headers
):
    account, member, company, lob, agreement = _rewrite_auto_setup(db, make_user)
    # Add an RWL agreement so renewal is eligible
    rwl_agreement = models.CommissionCompanyAgreement(
        insurance_company_id=company.id,
        line_of_business_id=lob.id,
        transaction_types="RWL",
        commission_rate=Decimal("0.12"),
        effective_date=date(2020, 1, 1),
    )
    brokerage = db.session.get(models.Brokerage, account.brokerage_id)
    branch = db.session.get(models.Branch, account.branch_id)
    db.session.add_all(
        [
            rwl_agreement,
            models.BrokerageBranchAgreement(
                brokerage_id=brokerage.id,
                branch_id=branch.id,
                transaction_type="RWL",
                brokerage_percentage=Decimal("10"),
            ),
            models.UserCommissionAgreement(
                branch_id=branch.id,
                user_id=account.writing_user_id,
                transaction_type="RWL",
                user_percentage=Decimal("60"),
            ),
        ]
    )
    db.session.commit()

    base = f"/api/accounts/{account.customer_code}/policy-rewrite/quotes"
    created = compat_asgi_client.post(
        base,
        json=_quote_payload(member, company, lob, agreement, policy_number="  M5A-ENDED-1  "),
        headers=admin_headers,
    )
    assert created.status_code == 201, created.json
    quote_data = created.json["data"]
    assert quote_data["policy_number"] == "M5A-ENDED-1"

    path = f"{base}/{quote_data['id']}"
    assert compat_asgi_client.post(
        f"{path}/review", json={"version": quote_data["version"]}, headers=admin_headers
    ).status_code == 200
    issued = compat_asgi_client.post(
        f"{path}/issue",
        json={"version": quote_data["version"], "financials": None},
        headers=admin_headers,
    )
    assert issued.status_code == 200, issued.json

    # Mark assets_unrecorded=True and opening_premium_unrecorded=True -> renew_and_issue blocked, finalize clears premium flag
    quote = db.session.get(models.PolicyRewriteQuote, quote_data["id"])
    quote.assets_unrecorded = True
    quote.opening_premium_unrecorded = True
    # End the driver's member link to simulate historical driver removal
    link = models.AccountMemberLink.query.filter_by(
        customer_code=account.customer_code, member_id=member.id
    ).one()
    link.end_date = date(2026, 6, 1)
    db.session.commit()

    renew_blocked = compat_asgi_client.post(
        f"{path}/renewals/issue",
        json={
            "version": quote.version,
            "expiry_date": "2028-12-01",
            "premium": 1200,
            "financials": None,
        },
        headers=admin_headers,
    )
    assert renew_blocked.status_code == 422
    assert "assets" in renew_blocked.json["message"].lower()

    # Admin asset correction succeeds even though the driver's link has end_date set
    clean_contract = {
        **quote_data["contract_data"],
        "drivers": [
            {k: v for k, v in d.items() if k != "member_snapshot"}
            for d in quote_data["contract_data"]["drivers"]
        ],
    }
    corrected = compat_asgi_client.put(
        f"{path}/assets",
        json={
            "version": quote.version,
            "contract_data": clean_contract,
        },
        headers=admin_headers,
    )
    assert corrected.status_code == 200, corrected.json
    new_version = corrected.json["data"]["quote"]["version"]

    # Finalize financials clears opening_premium_unrecorded
    finalized = compat_asgi_client.post(
        f"{path}/finalize-financials",
        json={"version": new_version, "statement_month": "2026-12"},
        headers=admin_headers,
    )
    assert finalized.status_code == 200, finalized.json
    db.session.expire_all()
    assert db.session.get(models.PolicyRewriteQuote, quote_data["id"]).opening_premium_unrecorded is False


def test_review_rejects_empty_vehicles_and_non_blocking_contract_warnings():
    # Auto non-blocking statutory & endorsement advisories
    auto_adapter = rewrite_lines.adapter_for(
        SimpleNamespace(coverage_type="auto", business_segment="personal", is_active=True)
    )
    warnings = auto_adapter.contract_warnings(
        {
            "vehicles": [
                {
                    "year": 2022,
                    "make": "Ford",
                    "model": "F-150",
                    "ownership": "leased",
                    "purchase_condition": "used",
                    "coverages": [
                        {"coverage_code": "tpl", "state": "included", "limit_amount": 100000},
                        {"coverage_code": "opcf_43", "state": "included"},
                        {"coverage_code": "opcf_21a", "state": "included"},
                        {"coverage_code": "opcf_21b", "state": "included"},
                    ],
                }
            ]
        }
    )
    joined = " ".join(warnings)
    assert "200,000" in joined
    assert "OPCF 5A" in joined
    assert "OPCF 43" in joined
    assert "OPCF 21A" in joined and "OPCF 21B" in joined

    # Garage Auto non-blocking statutory & endorsement advisories
    garage_adapter = rewrite_lines.adapter_for(
        SimpleNamespace(coverage_type="garage_auto", business_segment="commercial", is_active=True)
    )
    garage_warnings = garage_adapter.contract_warnings(
        {
            "schema_version": 1,
            "section_1_liability": {"included": True, "inclusive_limit": 100000},
            "section_5_owned_automobiles": {
                "collision_upset": {"included": True},
                "rating_basis": "other",
                "rating_basis_other": None,
                "location_coverages": [],
            },
            "endorsements": {
                "oef_71_included": True,
                "oef_81_included": True,
                "oef_81_same_as_section_1": False,
                "oef_81_limit": None,
            },
        }
    )
    garage_joined = " ".join(garage_warnings)
    assert "200,000" in garage_joined
    assert "O.E.F. 71" in garage_joined
    assert "O.E.F. 81" in garage_joined
    assert "rating basis" in garage_joined.lower()

    # Coverage catalogue: $0 deductible allowed on DCPD, excluded on physical damage & OPCF 40;
    # commercial financed defaults to opcf_23b (not opcf_23a)
    comm_cat = coverage_catalogue.get_coverage_catalogue(
        date(2026, 7, 1), ownership="financed", commercial=True
    )
    by_code = {row["code"]: row for row in comm_cat["coverages"]}
    assert 0 in by_code["dcpd"]["deductible_presets"]
    assert 0 not in by_code["collision"]["deductible_presets"]
    assert 0 not in by_code["all_perils"]["deductible_presets"]
    assert 0 not in by_code["comprehensive"]["deductible_presets"]
    assert 0 not in by_code["specified_perils"]["deductible_presets"]
    assert 0 not in by_code["opcf_40"]["deductible_presets"]
    assert by_code["opcf_23b"]["new_draft_selection"]["included"] is True
    assert by_code["opcf_23a"]["new_draft_selection"]["included"] is False
    assert comm_cat["rules"]["ownership_required"]["financed"] == ["opcf_23b"]


def test_deactivated_account_duplicate_policy_number_scope_and_schema_bounds(
    compat_asgi_client, db, make_user, admin_headers
):
    account, member, company, lob, agreement = _rewrite_auto_setup(db, make_user)
    base = f"/api/accounts/{account.customer_code}/policy-rewrite/quotes"

    # Reject zero vehicles on review (e.g. a draft whose vehicles were cleared/unrecorded)
    seed_payload = _quote_payload(member, company, lob, agreement, policy_number="M5A-EMPTY")
    created_empty = compat_asgi_client.post(base, json=seed_payload, headers=admin_headers)
    assert created_empty.status_code == 201
    empty_quote = db.session.get(models.PolicyRewriteQuote, created_empty.json["data"]["id"])
    empty_quote.contract_data = {"vehicles": [], "drivers": []}
    db.session.commit()
    rev_empty = compat_asgi_client.post(
        f"{base}/{empty_quote.id}/review",
        json={"version": empty_quote.version},
        headers=admin_headers,
    )
    assert rev_empty.status_code == 422
    assert "vehicle" in rev_empty.json["message"].lower()

    # Path ge=1 rejects 0
    assert compat_asgi_client.get(f"{base}/0", headers=admin_headers).status_code == 422
    assert (
        compat_asgi_client.get(
            "/api/policy-rewrite/auto/members/0/driver-history", headers=admin_headers
        ).status_code
        == 422
    )

    # Premium overflow rejected at schema boundary (422, not 500)
    overflow = _quote_payload(member, company, lob, agreement, premium=10_000_000_000)
    assert compat_asgi_client.post(base, json=overflow, headers=admin_headers).status_code == 422

    # Vehicle business_km > annual_km rejected (422)
    bad_km = _quote_payload(member, company, lob, agreement)
    bad_km["contract_data"]["vehicles"][0]["annual_km"] = 10000
    bad_km["contract_data"]["vehicles"][0]["business_km"] = 15000
    assert compat_asgi_client.post(base, json=bad_km, headers=admin_headers).status_code == 422

    # Issue policy with number SHARED-NUM on company 1, then allow same policy_number on company 2
    p1 = _quote_payload(member, company, lob, agreement, policy_number="SHARED-NUM")
    q1 = compat_asgi_client.post(base, json=p1, headers=admin_headers).json["data"]
    assert compat_asgi_client.post(
        f"{base}/{q1['id']}/review", json={"version": q1["version"]}, headers=admin_headers
    ).status_code == 200
    assert compat_asgi_client.post(
        f"{base}/{q1['id']}/issue",
        json={"version": q1["version"], "financials": None},
        headers=admin_headers,
    ).status_code == 200

    company2 = models.InsuranceCompany(name="Second M5A Insurer")
    db.session.add(company2)
    db.session.flush()
    agreement2 = models.CommissionCompanyAgreement(
        insurance_company_id=company2.id,
        line_of_business_id=lob.id,
        transaction_types="NBS",
        commission_rate=Decimal("0.12"),
        effective_date=date(2020, 1, 1),
    )
    db.session.add(agreement2)
    db.session.commit()

    p2 = _quote_payload(member, company2, lob, agreement2, policy_number="SHARED-NUM")
    q2 = compat_asgi_client.post(base, json=p2, headers=admin_headers).json["data"]
    assert compat_asgi_client.post(
        f"{base}/{q2['id']}/review", json={"version": q2["version"]}, headers=admin_headers
    ).status_code == 200
    assert compat_asgi_client.post(
        f"{base}/{q2['id']}/issue",
        json={"version": q2["version"], "financials": None},
        headers=admin_headers,
    ).status_code == 200

    # Same insurer + same policy_number is still rejected with 409
    p_dup = _quote_payload(member, company, lob, agreement, policy_number="SHARED-NUM")
    q_dup = compat_asgi_client.post(base, json=p_dup, headers=admin_headers).json["data"]
    assert compat_asgi_client.post(
        f"{base}/{q_dup['id']}/review", json={"version": q_dup["version"]}, headers=admin_headers
    ).status_code == 200
    dup_issue = compat_asgi_client.post(
        f"{base}/{q_dup['id']}/issue",
        json={"version": q_dup["version"], "financials": None},
        headers=admin_headers,
    )
    assert dup_issue.status_code == 409

    # Deactivated account blocks quote creation and issuance
    account.active = False
    db.session.commit()
    deact_create = compat_asgi_client.post(
        base, json=_quote_payload(member, company, lob, agreement), headers=admin_headers
    )
    assert deact_create.status_code == 409
    deact_issue = compat_asgi_client.post(
        f"{base}/{q_dup['id']}/issue",
        json={"version": q_dup["version"], "financials": None},
        headers=admin_headers,
    )
    assert deact_issue.status_code == 409


def test_retired_policy_rewrite_rollout_endpoint_and_column_removed(
    compat_asgi_client, db, make_user, admin_headers
):
    assert not hasattr(models.Account, "policy_rewrite_enabled")
    account, _, _, _, _ = _rewrite_auto_setup(db, make_user)
    resp = compat_asgi_client.put(
        f"/api/accounts/{account.customer_code}/policy-rewrite",
        json={"enabled": True, "version": account.version},
        headers=admin_headers,
    )
    assert resp.status_code in (404, 405)


def test_final_pass_money_overflow_whitespace_issue_assets_and_driver_exclusions(
    compat_asgi_client, db, make_user, admin_headers, auth_headers
):
    from app.services.policy.rewrite_auto.driver_contract import derive_driver_exclusions

    account, member, company, lob, agreement = _rewrite_auto_setup(db, make_user)
    base = f"/api/accounts/{account.customer_code}/policy-rewrite/quotes"

    # 1. Out-of-precision MoneyDecimal ("1e30") returns 422 instead of HTTP 500
    bad_money = _quote_payload(member, company, lob, agreement)
    bad_money["premium"] = "1e30"
    resp = compat_asgi_client.post(base, json=bad_money, headers=admin_headers)
    assert resp.status_code == 422

    # 2. Untrimmed policy_number on reviewed quote issues cleanly without autoflush version deadlock
    payload = _quote_payload(member, company, lob, agreement, policy_number="TRIM-100")
    created = compat_asgi_client.post(base, json=payload, headers=admin_headers)
    assert created.status_code == 201, created.json
    quote_data = created.json["data"]
    quote_row = db.session.get(models.PolicyRewriteQuote, quote_data["id"])
    quote_row.policy_number = "  TRIM-100  "
    db.session.commit()
    reviewed = compat_asgi_client.post(
        f"{base}/{quote_row.id}/review",
        json={"version": quote_row.version},
        headers=admin_headers,
    )
    assert reviewed.status_code == 200, reviewed.json
    issued = compat_asgi_client.post(
        f"{base}/{quote_row.id}/issue",
        json={"version": quote_row.version, "financials": None},
        headers=admin_headers,
    )
    assert issued.status_code == 200, issued.json
    assert issued.json["data"]["policy_number"] == "TRIM-100"

    # 3. Non-admin hits 403 on /assets even for a non-existent account (no 404/403 oracle)
    oracle = compat_asgi_client.put(
        "/api/accounts/NO-SUCH-ACCT/policy-rewrite/quotes/1/assets",
        json={"version": 1, "contract_data": {}},
        headers=auth_headers,
    )
    assert oracle.status_code == 403

    # 4. No-op /assets correction short-circuits without breaking version or raising 409 on repeat
    clean_contract = {
        **issued.json["data"]["contract_data"],
        "drivers": [
            {k: v for k, v in d.items() if k != "member_snapshot"}
            for d in issued.json["data"]["contract_data"]["drivers"]
        ],
    }
    noop1 = compat_asgi_client.put(
        f"{base}/{quote_row.id}/assets",
        json={"version": issued.json["data"]["version"], "contract_data": clean_contract},
        headers=admin_headers,
    )
    assert noop1.status_code == 200, noop1.json
    assert noop1.json["data"]["revision_type"] is None
    noop2 = compat_asgi_client.put(
        f"{base}/{quote_row.id}/assets",
        json={"version": noop1.json["data"]["quote"]["version"], "contract_data": clean_contract},
        headers=admin_headers,
    )
    assert noop2.status_code == 200, noop2.json

    # 5. Legacy driver role change from excluded -> principal clears opcf_28a
    vehicles = [{"vehicle_key": "v1", "coverages": [{"coverage_code": "opcf_28a", "state": "included"}]}]
    drivers = [{"principal_vehicle_key": "v1", "role": "principal"}]
    derive_driver_exclusions(vehicles, drivers)
    assert vehicles[0]["coverages"][0]["state"] == "excluded"

    # 6. Garage Auto O.E.F. 81 comparison handles inclusive_limit = 0 without falsy fallback
    garage_adapter = rewrite_lines.adapter_for(
        SimpleNamespace(coverage_type="garage_auto", business_segment="commercial", is_active=True)
    )
    zero_sec1_warnings = garage_adapter.contract_warnings(
        {
            "schema_version": 1,
            "section_1_liability": {
                "included": True,
                "inclusive_limit": 0,
                "bodily_injury_limit": 5_000_000,
            },
            "endorsements": {
                "oef_81_included": True,
                "oef_81_same_as_section_1": False,
                "oef_81_limit": 1_000_000,
            },
        }
    )
    assert any("exceeds the Section 1 Liability limit" in w for w in zero_sec1_warnings)
