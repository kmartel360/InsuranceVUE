"""Integration tests for Slice 1 FastAPI Reference Catalogues:
Insurance Companies, Lines of Business (including /policy-types alias), and Short-Rate Tables.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

import models
from app.services.auth.auth_service import generate_access_token
from app.utils.core.password import hash_password
from tests.factories import make_account


def _bearer(user: models.User) -> dict[str, str]:
    return {"Authorization": f"Bearer {generate_access_token(user)}"}


def test_insurance_companies_rbac_crud_uniqueness_and_dependency_safe_delete(
    asgi_client, db, auth_headers, admin_headers, test_user,
):
    # Standard agent cannot create/update/delete insurers (403)
    denied = asgi_client.post(
        "/api/insurance-companies",
        headers=auth_headers,
        json={"name": "Unauthorized Insurer"},
    )
    assert denied.status_code == 403

    # Role with insurers.manage permission CAN manage insurers
    insurer_mgr_role = models.Role(name="insurer_manager", permissions=["insurers.manage"])
    mgr_user = models.User(
        email="insurer.mgr@example.com",
        username="insurer_mgr",
        password=hash_password("StrongPassword123"),
        active=True,
        is_admin=False,
    )
    mgr_user.roles.append(insurer_mgr_role)
    db.session.add_all([insurer_mgr_role, mgr_user])
    db.session.commit()
    mgr_headers = _bearer(mgr_user)

    create_resp = asgi_client.post(
        "/api/insurance-companies",
        headers=mgr_headers,
        json={
            "name": "North Star Mutual",
            "province": "on",
            "city": "Toronto",
            "phones": [{"type": "office", "number": "416-555-0100"}],
            "emails": [{"type": "billing", "email": "billing@northstar.example"}],
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    company = create_resp.json()
    company_id = company["id"]
    assert company["name"] == "North Star Mutual"
    assert company["province"] == "ON"

    # Case-insensitive duplicate name rejected with 409
    dup_resp = asgi_client.post(
        "/api/insurance-companies",
        headers=admin_headers,
        json={"name": "north star mutual"},
    )
    assert dup_resp.status_code == 409

    # Standard agent CAN read/list companies
    list_resp = asgi_client.get("/api/insurance-companies?search=North", headers=auth_headers)
    assert list_resp.status_code == 200
    assert any(c["id"] == company_id for c in list_resp.json()["data"])

    # Update succeeds & writes AuditLog with real operator
    upd_resp = asgi_client.put(
        f"/api/insurance-companies/{company_id}",
        headers=mgr_headers,
        json={"city": "Ottawa"},
    )
    assert upd_resp.status_code == 200
    assert upd_resp.json()["city"] == "Ottawa"

    audit = (
        db.session.query(models.AuditLog)
        .filter_by(operation="insurance_company_update", entity_type="InsuranceCompany", entity_id=str(company_id))
        .first()
    )
    assert audit is not None
    assert audit.operator == mgr_user.email

    # Delete blocked with 409 when referenced by a rewrite quote or short-rate table
    table = models.ShortRateCancellationTable(
        insurance_company_id=company_id,
        name="Standard Short Rate",
        table_type="lookup",
        tiers=[{"day_from": 1, "day_to": 365, "retained_pct": 100}],
    )
    db.session.add(table)
    db.session.commit()

    blocked = asgi_client.delete(f"/api/insurance-companies/{company_id}", headers=admin_headers)
    assert blocked.status_code == 409
    assert "short-rate tables" in blocked.json()["error"]

    # Once referencing rows are removed, delete succeeds with 204
    db.session.delete(table)
    db.session.commit()
    ok_del = asgi_client.delete(f"/api/insurance-companies/{company_id}", headers=admin_headers)
    assert ok_del.status_code == 204


def test_lines_of_business_alias_inactive_filter_and_dependency_safe_delete(
    asgi_client, db, auth_headers, admin_headers, test_user,
):
    # Agent cannot create/delete LOBs (403)
    assert (
        asgi_client.post("/api/line-of-business", headers=auth_headers, json={"name": "Nope"}).status_code
        == 403
    )

    # Create via canonical route
    create_resp = asgi_client.post(
        "/api/line-of-business",
        headers=admin_headers,
        json={
            "name": "Cyber Liability",
            "business_segment": "commercial",
            "coverage_type": "commercial",
            "commission_rate": "0.15",
            "raw_lobs": "CYBER,CYB",
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    lob_id = create_resp.json()["id"]

    # Case-insensitive duplicate returns 409
    dup = asgi_client.post(
        "/api/line-of-business",
        headers=admin_headers,
        json={"name": "cyber liability"},
    )
    assert dup.status_code == 409

    # GET /api/line-of-business returns the new LOB
    lob_list = asgi_client.get("/api/line-of-business", headers=auth_headers)
    assert lob_list.status_code == 200
    assert any(item["id"] == lob_id for item in lob_list.json())

    # Soft-deactivate and verify default list hides it while include_inactive=true shows it
    deact = asgi_client.put(
        f"/api/line-of-business/{lob_id}",
        headers=admin_headers,
        json={"is_active": False},
    )
    assert deact.status_code == 200
    assert deact.json()["is_active"] is False

    active_only = asgi_client.get("/api/line-of-business", headers=auth_headers).json()
    assert not any(item["id"] == lob_id for item in active_only)
    with_inactive = asgi_client.get("/api/line-of-business?include_inactive=true", headers=auth_headers).json()
    assert any(item["id"] == lob_id for item in with_inactive)

    # Attach a CommissionCompanyAgreement + PolicyRewriteQuote referencing this LOB -> DELETE returns 409 (not 500!)
    account = make_account(
        db,
        brokerage_id=test_user.brokerage_id,
        branch_id=test_user.branch_id,
        writing_user_id=test_user.id,
    )
    company = models.InsuranceCompany(name="Cyber Carrier")
    db.session.add(company)
    db.session.flush()
    cca = models.CommissionCompanyAgreement(
        insurance_company_id=company.id,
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
    quote = models.PolicyRewriteQuote(
        client_customer_code=account.customer_code,
        status="quote",
        insurance_company_id=company.id,
        line_of_business_id=lob_id,
        commission_agreement_id=cca.id,
        brokerage_branch_agreement_id=bba.id,
        user_commission_agreement_id=uca.id,
        brokerage_id=account.brokerage_id,
        branch_id=account.branch_id,
        writing_user_id=account.writing_user_id,
        start_date=date(2026, 1, 1),
        expiry_date=date(2027, 1, 1),
        premium=Decimal("1000.00"),
        named_insureds=[],
        contract_data={},
        policy_information={},
        commission_basis={"company": {"rate": "0.15"}},
        created_at=datetime(2026, 1, 1),
    )
    db.session.add(quote)
    db.session.commit()

    blocked_del = asgi_client.delete(f"/api/line-of-business/{lob_id}", headers=admin_headers)
    assert blocked_del.status_code == 409
    assert "policy rewrite quotes/policies" in blocked_del.json()["error"]
    assert "commission agreements" in blocked_del.json()["error"]

    # Remove quote first, then agreement -> delete succeeds
    db.session.delete(quote)
    db.session.flush()
    db.session.delete(cca)
    db.session.commit()
    assert asgi_client.delete(f"/api/line-of-business/{lob_id}", headers=admin_headers).status_code == 204


def test_short_rate_tier_validation_zero_day_rejection_and_calculations(
    asgi_client, db, auth_headers, admin_headers,
):
    company = models.InsuranceCompany(name="ShortRate Co")
    db.session.add(company)
    db.session.commit()

    # Non-admin blocked from creating tables (403)
    assert (
        asgi_client.post(
            "/api/short-rate/tables",
            headers=auth_headers,
            json={
                "insurance_company_id": company.id,
                "name": "Unauthorized Table",
                "table_type": "lookup",
                "tiers": [{"day_from": 1, "day_to": 30, "retained_pct": 20}],
            },
        ).status_code
        == 403
    )

    # Overlapping tiers rejected (422)
    overlap = asgi_client.post(
        "/api/short-rate/tables",
        headers=admin_headers,
        json={
            "insurance_company_id": company.id,
            "name": "Bad Overlap",
            "table_type": "lookup",
            "tiers": [
                {"day_from": 1, "day_to": 30, "retained_pct": 20},
                {"day_from": 25, "day_to": 60, "retained_pct": 35},
            ],
        },
    )
    assert overlap.status_code == 422
    assert "Overlapping tiers" in overlap.json()["error"]

    # Day 0 tier rejected (422)
    zero_tier = asgi_client.post(
        "/api/short-rate/tables",
        headers=admin_headers,
        json={
            "insurance_company_id": company.id,
            "name": "Bad Day 0",
            "table_type": "lookup",
            "tiers": [{"day_from": 0, "day_to": 10, "retained_pct": 10}],
        },
    )
    assert zero_tier.status_code == 422

    # Missing company FK returns 404 (not 500)
    bad_fk = asgi_client.post(
        "/api/short-rate/tables",
        headers=admin_headers,
        json={
            "insurance_company_id": 999999,
            "name": "Missing Insurer",
            "table_type": "lookup",
            "tiers": [{"day_from": 1, "day_to": 30, "retained_pct": 20}],
        },
    )
    assert bad_fk.status_code == 404

    # Create valid formula table (unsorted input gets normalized/sorted)
    create_resp = asgi_client.post(
        "/api/short-rate/tables",
        headers=admin_headers,
        json={
            "insurance_company_id": company.id,
            "name": "Standard Formula",
            "table_type": "formula",
            "tiers": [
                {"day_from": 181, "day_to": 365, "formula": "pro_rata"},
                {"day_from": 1, "day_to": 180, "formula": "pro_rata_plus_penalty", "penalty_pct": 10},
            ],
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    table = create_resp.json()["data"]
    assert table["tiers"][0]["day_from"] == 1
    table_id = table["id"]

    # Standard agent CAN calculate short-rate
    calc_ok = asgi_client.post(
        "/api/short-rate/calculate",
        headers=auth_headers,
        json={
            "table_id": table_id,
            "annual_premium": "1000.00",
            "start_date": "2026-01-01",
            "cancellation_date": "2026-04-11",  # 100 days in force
        },
    )
    assert calc_ok.status_code == 200, calc_ok.text
    res = calc_ok.json()["data"]
    assert res["days_in_force"] == 100
    assert res["term_days"] == 365
    assert res["pro_rata_earned"] == "273.97"
    assert res["penalty_amount"] == "100.00"
    assert res["retained_amount"] == "373.97"
    assert res["refund_amount"] == "626.03"
    assert res["amount_paid"] is None
    assert res["balance_due"] is None
    assert res["net_refund_amount"] is None

    # Optional amount_paid < retained_amount => insured still owes balance_due
    calc_owes = asgi_client.post(
        "/api/short-rate/calculate",
        headers=auth_headers,
        json={
            "table_id": table_id,
            "annual_premium": "1000.00",
            "start_date": "2026-01-01",
            "expiry_date": "2027-01-01",
            "cancellation_date": "2026-04-11",
            "amount_paid": "200.00",
        },
    )
    assert calc_owes.status_code == 200, calc_owes.text
    owes = calc_owes.json()["data"]
    assert owes["term_days"] == 365
    assert owes["amount_paid"] == "200.00"
    assert owes["balance_due"] == "173.97"
    assert owes["net_refund_amount"] == "0.00"

    # Optional amount_paid > retained_amount => net refund due to insured
    calc_refund = asgi_client.post(
        "/api/short-rate/calculate",
        headers=auth_headers,
        json={
            "table_id": table_id,
            "annual_premium": "1000.00",
            "start_date": "2026-01-01",
            "expiry_date": "2027-01-01",
            "cancellation_date": "2026-04-11",
            "amount_paid": "500.00",
        },
    )
    assert calc_refund.status_code == 200, calc_refund.text
    refund = calc_refund.json()["data"]
    assert refund["amount_paid"] == "500.00"
    assert refund["balance_due"] == "0.00"
    assert refund["net_refund_amount"] == "126.03"

    # Optional amount_paid == 0.00 => full short-rate owed is balance_due
    calc_zero_paid = asgi_client.post(
        "/api/short-rate/calculate",
        headers=auth_headers,
        json={
            "table_id": table_id,
            "annual_premium": "1000.00",
            "start_date": "2026-01-01",
            "expiry_date": "2027-01-01",
            "cancellation_date": "2026-04-11",
            "amount_paid": "0.00",
        },
    )
    assert calc_zero_paid.status_code == 200
    assert calc_zero_paid.json()["data"]["balance_due"] == "373.97"
    assert calc_zero_paid.json()["data"]["net_refund_amount"] == "0.00"

    # Non-annual term (expiry_date 200 days after start_date) uses actual term_days for pro rata
    calc_short_term = asgi_client.post(
        "/api/short-rate/calculate",
        headers=auth_headers,
        json={
            "table_id": table_id,
            "annual_premium": "1000.00",
            "start_date": "2026-01-01",
            "expiry_date": "2026-07-20",  # 200-day term
            "cancellation_date": "2026-04-11",  # 100 days in force => 50% pro rata + 10% penalty = 60%
        },
    )
    assert calc_short_term.status_code == 200
    short_term = calc_short_term.json()["data"]
    assert short_term["term_days"] == 200
    assert short_term["pro_rata_earned"] == "500.00"
    assert short_term["retained_amount"] == "600.00"
    assert short_term["refund_amount"] == "400.00"

    # Cancellation after expiry_date or negative amount_paid is rejected (400)
    assert (
        asgi_client.post(
            "/api/short-rate/calculate",
            headers=auth_headers,
            json={
                "table_id": table_id,
                "annual_premium": "1000.00",
                "start_date": "2026-01-01",
                "expiry_date": "2026-07-01",
                "cancellation_date": "2026-07-02",
            },
        ).status_code
        == 400
    )
    assert (
        asgi_client.post(
            "/api/short-rate/calculate",
            headers=auth_headers,
            json={
                "table_id": table_id,
                "annual_premium": "1000.00",
                "start_date": "2026-01-01",
                "cancellation_date": "2026-02-01",
                "amount_paid": "-10.00",
            },
        ).status_code
        == 400
    )

    # 0 days in force (same-day cancel) is strictly rejected (400)
    calc_zero_days = asgi_client.post(
        "/api/short-rate/calculate",
        headers=auth_headers,
        json={
            "table_id": table_id,
            "annual_premium": "1000.00",
            "start_date": "2026-01-01",
            "cancellation_date": "2026-01-01",
        },
    )
    assert calc_zero_days.status_code == 400

    # Zero annual premium is strictly rejected (400 — no ZeroDivisionError 500)
    calc_zero_prem = asgi_client.post(
        "/api/short-rate/calculate",
        headers=auth_headers,
        json={
            "table_id": table_id,
            "annual_premium": "0.00",
            "start_date": "2026-01-01",
            "cancellation_date": "2026-02-01",
        },
    )
    assert calc_zero_prem.status_code == 400

    # Soft-deactivate table -> calculate now returns 404
    deact = asgi_client.delete(f"/api/short-rate/tables/{table_id}", headers=admin_headers)
    assert deact.status_code == 200
    assert (
        asgi_client.post(
            "/api/short-rate/calculate",
            headers=auth_headers,
            json={
                "table_id": table_id,
                "annual_premium": "1000.00",
                "start_date": "2026-01-01",
                "cancellation_date": "2026-02-01",
            },
        ).status_code
        == 404
    )
