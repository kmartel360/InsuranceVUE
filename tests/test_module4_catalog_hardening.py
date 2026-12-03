"""Regression tests for Module 4 (Insurance Catalog & Short-Rate Rules) hardening."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

import models
from tests.factories import make_account


def _make_quote_prereqs(db, test_user, company_id: int, lob_id: int):
    account = make_account(
        db,
        brokerage_id=test_user.brokerage_id,
        branch_id=test_user.branch_id,
        writing_user_id=test_user.id,
    )
    cca = models.CommissionCompanyAgreement(
        insurance_company_id=company_id,
        line_of_business_id=lob_id,
        transaction_types="NBS",
        commission_rate=Decimal("0.15"),
        effective_date=date(2025, 1, 1),
    )
    bba = models.BrokerageBranchAgreement(
        brokerage_id=account.brokerage_id,
        branch_id=account.branch_id,
        transaction_type="NBS",
        brokerage_percentage=Decimal("10"),
    )
    uca = models.UserCommissionAgreement(
        branch_id=account.branch_id,
        user_id=test_user.id,
        transaction_type="NBS",
        user_percentage=Decimal("60"),
    )
    db.session.add_all([cca, bba, uca])
    db.session.flush()
    return account, cca, bba, uca


def test_short_rate_nan_inf_day_bounds_and_leap_year_fallback(
    asgi_client, db, auth_headers, admin_headers,
):
    company = models.InsuranceCompany(name="LeapYear ShortRate Carrier")
    db.session.add(company)
    db.session.commit()

    # Reject NaN/Inf in tier percentages and day_to > 3660
    for bad_tier in (
        {"day_from": 1, "day_to": 30, "retained_pct": "NaN"},
        {"day_from": 1, "day_to": 30, "retained_pct": "Infinity"},
        {"day_from": 1, "day_to": 4000, "retained_pct": 100},
    ):
        resp = asgi_client.post(
            "/api/short-rate/tables",
            headers=admin_headers,
            json={
                "insurance_company_id": company.id,
                "name": "Invalid Tier Table",
                "table_type": "lookup",
                "tiers": [bad_tier],
            },
        )
        assert resp.status_code == 422, f"Expected 422 for {bad_tier}, got {resp.status_code}: {resp.text}"

    # Partial table [1..180] is allowed to save, but calculating Day 200 MUST return 400 (no silent fallback)
    partial_resp = asgi_client.post(
        "/api/short-rate/tables",
        headers=admin_headers,
        json={
            "insurance_company_id": company.id,
            "name": "Partial 180-Day Table",
            "table_type": "lookup",
            "tiers": [{"day_from": 1, "day_to": 180, "retained_pct": 60}],
        },
    )
    assert partial_resp.status_code == 201, partial_resp.text
    partial_id = partial_resp.json()["data"]["id"]

    gap_calc = asgi_client.post(
        "/api/short-rate/calculate",
        headers=auth_headers,
        json={
            "table_id": partial_id,
            "annual_premium": "1000.00",
            "start_date": "2026-01-01",
            "expiry_date": "2027-01-01",
            "cancellation_date": "2026-07-20",  # 200 days in force > 180
        },
    )
    assert gap_calc.status_code == 400

    # Full 365-day table: supports leap-year Day 366 ONLY when term_days == 366 and last.day_to == 365
    full_resp = asgi_client.post(
        "/api/short-rate/tables",
        headers=admin_headers,
        json={
            "insurance_company_id": company.id,
            "name": "Annual 365 Table",
            "table_type": "lookup",
            "tiers": [{"day_from": 1, "day_to": 365, "retained_pct": 100}],
        },
    )
    assert full_resp.status_code == 201, full_resp.text
    full_id = full_resp.json()["data"]["id"]

    # Reject NaN/Inf annual_premium and amount_paid
    for bad_payload in (
        {"annual_premium": "NaN"},
        {"annual_premium": "Infinity"},
        {"annual_premium": "1000.00", "amount_paid": "NaN"},
        {"annual_premium": "1000.00", "amount_paid": "Infinity"},
    ):
        resp = asgi_client.post(
            "/api/short-rate/calculate",
            headers=auth_headers,
            json={
                "table_id": full_id,
                "start_date": "2026-01-01",
                "cancellation_date": "2026-02-01",
                **bad_payload,
            },
        )
        assert resp.status_code in (400, 422), resp.text

    # Without expiry_date, days_in_force > 365 is rejected with 400
    over_year_no_exp = asgi_client.post(
        "/api/short-rate/calculate",
        headers=auth_headers,
        json={
            "table_id": full_id,
            "annual_premium": "1000.00",
            "start_date": "2024-01-01",
            "cancellation_date": "2025-01-01",  # 366 days, no expiry_date supplied
        },
    )
    assert over_year_no_exp.status_code == 400

    # With explicit leap-year expiry_date (366-day term), Day 366 falls back to the Day-365 tier cleanly
    leap_ok = asgi_client.post(
        "/api/short-rate/calculate",
        headers=auth_headers,
        json={
            "table_id": full_id,
            "annual_premium": "1000.00",
            "start_date": "2024-01-01",
            "expiry_date": "2025-01-01",
            "cancellation_date": "2025-01-01",
        },
    )
    assert leap_ok.status_code == 200, leap_ok.text
    assert leap_ok.json()["data"]["days_in_force"] == 366
    assert leap_ok.json()["data"]["term_days"] == 366
    assert leap_ok.json()["data"]["retained_amount"] == "1000.00"


def test_lob_contract_type_mutation_guards_and_dedicated_form_conflict(
    asgi_client, db, admin_headers, test_user,
):
    form = models.CoverageBuilderRewriteForm(
        name="Custom Contractors Form",
        description="Specialty form",
        definition={"pages": []},
        published_version=1,
        created_by=test_user.email,
        updated_by=test_user.email,
    )
    company = models.InsuranceCompany(name="Contract Guard Carrier")
    db.session.add_all([form, company])
    db.session.commit()

    # Dedicated built-in coverage_type cannot be combined with a custom Coverage Builder form (422)
    for dedicated in ("auto", "home", "garage_auto"):
        bad = asgi_client.post(
            "/api/line-of-business",
            headers=admin_headers,
            json={
                "name": f"Bad {dedicated}",
                "coverage_type": dedicated,
                "coverage_builder_rewrite_form_id": form.id,
            },
        )
        assert bad.status_code == 422, f"{dedicated}: {bad.status_code} {bad.text}"

    # Commercial LOB CAN be linked to a custom Coverage Builder form
    comm_resp = asgi_client.post(
        "/api/line-of-business",
        headers=admin_headers,
        json={
            "name": "Contractors CGL",
            "business_segment": "commercial",
            "coverage_type": "commercial",
            "coverage_builder_rewrite_form_id": form.id,
        },
    )
    assert comm_resp.status_code == 201, comm_resp.text
    comm_lob_id = comm_resp.json()["id"]
    assert comm_resp.json()["coverage_builder_rewrite_form_name"] == "Custom Contractors Form"

    # Attach a real populated PolicyRewriteQuote to comm_lob -> changing coverage_type or form is blocked (409)
    account, cca, bba, uca = _make_quote_prereqs(db, test_user, company.id, comm_lob_id)
    populated_quote = models.PolicyRewriteQuote(
        client_customer_code=account.customer_code,
        status="issued",
        insurance_company_id=company.id,
        line_of_business_id=comm_lob_id,
        commission_agreement_id=cca.id,
        brokerage_branch_agreement_id=bba.id,
        user_commission_agreement_id=uca.id,
        brokerage_id=account.brokerage_id,
        branch_id=account.branch_id,
        writing_user_id=account.writing_user_id,
        start_date=date(2026, 1, 1),
        expiry_date=date(2027, 1, 1),
        premium=Decimal("1500.00"),
        named_insureds=[],
        contract_data={"operations": "Roofing"},
        policy_information={},
        commission_basis={"company": {"rate": "0.15"}},
        created_at=datetime(2026, 1, 1),
    )
    db.session.add(populated_quote)
    db.session.commit()

    assert (
        asgi_client.put(
            f"/api/line-of-business/{comm_lob_id}",
            headers=admin_headers,
            json={"coverage_type": "home", "coverage_builder_rewrite_form_id": None},
        ).status_code
        == 409
    )
    assert (
        asgi_client.put(
            f"/api/line-of-business/{comm_lob_id}",
            headers=admin_headers,
            json={"coverage_builder_rewrite_form_id": None},
        ).status_code
        == 409
    )
    # Non-structural update (e.g. renaming) is still allowed!
    rename_ok = asgi_client.put(
        f"/api/line-of-business/{comm_lob_id}",
        headers=admin_headers,
        json={"name": "Contractors CGL Updated"},
    )
    assert rename_ok.status_code == 200

    # Safe commercial -> garage_auto upgrade still works when existing quotes are unrecorded blank stubs
    stub_lob_resp = asgi_client.post(
        "/api/line-of-business",
        headers=admin_headers,
        json={
            "name": "Garage Auto Upgradeable",
            "business_segment": "commercial",
            "coverage_type": "commercial",
        },
    )
    assert stub_lob_resp.status_code == 201
    stub_lob_id = stub_lob_resp.json()["id"]
    account2, cca2, bba2, uca2 = _make_quote_prereqs(db, test_user, company.id, stub_lob_id)
    from app.services.policy.rewrite_lines.commercial import CommercialContractModel

    blank_stub = models.PolicyRewriteQuote(
        client_customer_code=account2.customer_code,
        status="quote",
        insurance_company_id=company.id,
        line_of_business_id=stub_lob_id,
        commission_agreement_id=cca2.id,
        brokerage_branch_agreement_id=bba2.id,
        user_commission_agreement_id=uca2.id,
        brokerage_id=account2.brokerage_id,
        branch_id=account2.branch_id,
        writing_user_id=account2.writing_user_id,
        start_date=date(2026, 1, 1),
        expiry_date=date(2027, 1, 1),
        premium=Decimal("0.00"),
        assets_unrecorded=False,
        named_insureds=[],
        contract_data=CommercialContractModel(commercial_schema_version=1).to_dict(),
        policy_information={},
        commission_basis={"company": {"rate": "0.15"}},
        created_at=datetime(2026, 1, 1),
    )
    db.session.add(blank_stub)
    db.session.commit()

    # Non-stub quote (assets_unrecorded=False) still blocks commercial -> garage_auto (409)
    assert (
        asgi_client.put(
            f"/api/line-of-business/{stub_lob_id}",
            headers=admin_headers,
            json={"coverage_type": "garage_auto"},
        ).status_code
        == 409
    )

    # Once marked as an unrecorded blank commercial stub, upgrade succeeds atomically (200)
    blank_stub.assets_unrecorded = True
    db.session.commit()

    upgrade_ok = asgi_client.put(
        f"/api/line-of-business/{stub_lob_id}",
        headers=admin_headers,
        json={"coverage_type": "garage_auto"},
    )
    assert upgrade_ok.status_code == 200, upgrade_ok.text
    assert upgrade_ok.json()["coverage_type"] == "garage_auto"


def test_insurance_company_update_counts_like_escaping_and_manual_delete_guard(
    asgi_client, db, auth_headers, admin_headers,
):
    assert not hasattr(models.InsuranceCompany, "phone")

    company = models.InsuranceCompany(
        name="Wildcard Proof Carrier",
        phones=[{"type": "office", "number": "416-555-0101"}],
    )
    lob = models.LineOfBusiness(name="Auto Count LOB")
    db.session.add_all([company, lob])
    db.session.flush()

    active_table = models.ShortRateCancellationTable(
        insurance_company_id=company.id,
        name="Active SR",
        table_type="lookup",
        tiers=[{"day_from": 1, "day_to": 365, "retained_pct": 100}],
        is_active=True,
    )
    inactive_table = models.ShortRateCancellationTable(
        insurance_company_id=company.id,
        name="Inactive SR",
        table_type="lookup",
        tiers=[{"day_from": 1, "day_to": 365, "retained_pct": 100}],
        is_active=False,
    )
    agreement = models.CommissionCompanyAgreement(
        insurance_company_id=company.id,
        line_of_business_id=lob.id,
        transaction_types="NBS",
        commission_rate=Decimal("0.12"),
        effective_date=date(2020, 1, 1),
    )
    db.session.add_all([active_table, inactive_table, agreement])
    db.session.commit()

    # PUT response must include refreshed counts (active short-rate tables only!) and no legacy 'phone' field
    upd = asgi_client.put(
        f"/api/insurance-companies/{company.id}",
        headers=admin_headers,
        json={"city": "Kitchener"},
    )
    assert upd.status_code == 200, upd.text
    body = upd.json()
    assert "phone" not in body
    assert body["active_agreements_count"] == 1
    assert body["short_rate_tables_count"] == 1  # excludes inactive_table
    assert body["auto_offerings_configured"] is False

    # SQL LIKE wildcard '%' in search must be escaped and NOT match unrelated companies
    wildcard_search = asgi_client.get(
        "/api/insurance-companies",
        headers=auth_headers,
        params={"search": "%"},
    )
    assert wildcard_search.status_code == 200
    assert wildcard_search.json()["data"] == []

    # UnderwritingManual dependency blocks DELETE with 409
    db.session.delete(active_table)
    db.session.delete(inactive_table)
    db.session.delete(agreement)
    manual = models.UnderwritingManual(
        insurance_company_id=company.id,
        carrier_name=company.name,
        line_category="personal_auto",
        title="2026 Auto UW Manual",
        original_filename="manual.pdf",
        stored_filename="manual_wildcard_test.pdf",
    )
    db.session.add(manual)
    db.session.commit()

    blocked = asgi_client.delete(f"/api/insurance-companies/{company.id}", headers=admin_headers)
    assert blocked.status_code == 409
    assert "underwriting manuals" in blocked.json()["error"]

    db.session.delete(manual)
    db.session.commit()
    assert asgi_client.delete(f"/api/insurance-companies/{company.id}", headers=admin_headers).status_code == 204


def test_auto_offerings_bundle_duplicate_code_day_unit_and_list_bounds(
    asgi_client, db, admin_headers,
):
    company = models.InsuranceCompany(name="Bundle Guard Carrier")
    db.session.add(company)
    db.session.commit()

    # Duplicate coverage_code inside a bundle's included_items -> 422
    dup_item = asgi_client.put(
        f"/api/insurance-companies/{company.id}/auto-offerings",
        headers=admin_headers,
        json={
            "bundles": [
                {
                    "code": "DUP_PACK",
                    "label": "Duplicate Item Pack",
                    "included_items": [
                        {"coverage_code": "loss_of_use", "fixed_limit": 2000},
                        {"coverage_code": "loss_of_use", "fixed_limit": 3000},
                    ],
                }
            ],
        },
    )
    assert dup_item.status_code == 422, dup_item.text

    # limit_unit="days" on a bundle item whose coverage doesn't support day limits -> 422
    bad_day_unit = asgi_client.put(
        f"/api/insurance-companies/{company.id}/auto-offerings",
        headers=admin_headers,
        json={
            "bundles": [
                {
                    "code": "BAD_DAYS",
                    "label": "Invalid Day Unit Pack",
                    "included_items": [
                        {"coverage_code": "opcf27", "fixed_limit": 30, "limit_unit": "days"},
                    ],
                }
            ],
        },
    )
    assert bad_day_unit.status_code == 422, bad_day_unit.text

    # Oversized allowed_limits (> 50 entries) -> 422
    too_many_limits = asgi_client.put(
        f"/api/insurance-companies/{company.id}/auto-offerings",
        headers=admin_headers,
        json={
            "offerings": [
                {
                    "code": "tpl",
                    "availability": "available",
                    "allowed_limits": list(range(100_000, 100_000 + 55 * 10_000, 10_000)),
                }
            ],
        },
    )
    assert too_many_limits.status_code == 422, too_many_limits.text


def test_catalog_endpoints_reject_non_positive_path_ids(
    asgi_client, auth_headers, admin_headers,
):
    assert asgi_client.get("/api/insurance-companies/0", headers=auth_headers).status_code == 422
    assert asgi_client.get("/api/insurance-companies/-5", headers=auth_headers).status_code == 422
    assert asgi_client.put("/api/line-of-business/0", headers=admin_headers, json={"name": "X"}).status_code == 422
    assert asgi_client.get("/api/short-rate/tables/0", headers=auth_headers).status_code == 422
    assert asgi_client.get("/api/short-rate/tables?insurance_company_id=0", headers=auth_headers).status_code == 422
