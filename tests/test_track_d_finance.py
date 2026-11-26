"""Track D integration tests for FastAPI Personal Finance & Tax router."""

from __future__ import annotations

import models
from tests.auth_support import established_session_headers
from tests.factories import make_branch, make_brokerage


def test_track_d_legacy_flask_routes_are_unregistered(app):
    rules = {rule.rule for rule in app.url_map.iter_rules()}
    for legacy_prefix in (
        "/api/budgets",
        "/api/debts",
        "/api/tax-categories",
        "/api/tax-profiles",
        "/api/vehicle-expenses",
        "/api/home-office-expenses",
    ):
        assert not any(rule.startswith(legacy_prefix) for rule in rules), legacy_prefix


def test_track_d_requires_finance_personal_permission(asgi_client, db, make_user):
    brokerage = make_brokerage(db)
    branch = make_branch(db, brokerage=brokerage)
    csr_role = models.Role(
        name="csr_no_personal_finance",
        description="CSR without personal finance",
        permissions=["clients.read", "policies.read"],
    )
    db.session.add(csr_role)
    db.session.flush()

    csr = make_user(email="csr-fin@example.com", brokerage_id=brokerage.id, branch_id=branch.id)
    csr.roles.append(csr_role)
    db.session.commit()
    headers = established_session_headers(csr)

    assert asgi_client.get("/api/budgets", headers=headers).status_code == 403
    assert asgi_client.get("/api/debts", headers=headers).status_code == 403
    assert asgi_client.get("/api/tax-categories", headers=headers).status_code == 403
    assert asgi_client.get("/api/tax-profiles?year=2026", headers=headers).status_code == 403
    assert asgi_client.get("/api/vehicle-expenses", headers=headers).status_code == 403
    assert asgi_client.get("/api/home-office-expenses", headers=headers).status_code == 403


def test_budgets_crud_monthly_rollover_actuals_copy_year_projection_and_isolation(
    asgi_client, db, make_user,
):
    brokerage = make_brokerage(db)
    branch = make_branch(db, brokerage=brokerage)
    user_a = make_user(email="budget-a@example.com", brokerage_id=brokerage.id, branch_id=branch.id)
    user_b = make_user(email="budget-b@example.com", brokerage_id=brokerage.id, branch_id=branch.id)

    tax_cat = models.TaxCategory(
        value="advertising_d", label="T2125 - Advertising", category_group="T2125", is_active=True
    )
    db.session.add(tax_cat)
    db.session.commit()

    headers_a = established_session_headers(user_a)
    headers_b = established_session_headers(user_b)

    # Tax categories list
    cats = asgi_client.get("/api/tax-categories", headers=headers_a)
    assert cats.status_code == 200
    assert any(row["value"] == tax_cat.id and row["title"] == "T2125 - Advertising" for row in cats.json())

    # Create budget (initializes 12 monthly rows)
    created = asgi_client.post(
        "/api/budgets",
        headers=headers_a,
        json={
            "category": "Online Ads",
            "budget_type": "expense",
            "budget_group": "Marketing",
            "tax_category_id": tax_cat.id,
            "year": 2025,
            "is_deductible": True,
            "description": "Meta & Google ads",
            "initial_amount": 250.0,
        },
    )
    assert created.status_code == 201, created.json()
    budget = created.json()
    budget_id = budget["id"]
    assert len(budget["monthly"]) == 12
    assert budget["monthly"][0]["amount"] == 250.0
    assert budget["tax_category_value"] == "advertising_d"

    # User B cannot see or mutate User A's budget
    assert asgi_client.get("/api/budgets", headers=headers_b).json() == []
    assert asgi_client.get(f"/api/budgets/{budget_id}", headers=headers_b).status_code == 404
    assert (
        asgi_client.put(
            f"/api/budgets/{budget_id}", headers=headers_b, json={"category": "Stolen"}
        ).status_code
        == 404
    )
    assert asgi_client.delete(f"/api/budgets/{budget_id}", headers=headers_b).status_code == 404

    # Monthly rollover (months 6..12 updated to 400) + actual amount
    rolled = asgi_client.put(
        f"/api/budgets/{budget_id}/monthly/6?rollover=true",
        headers=headers_a,
        json={"amount": 400.0, "notes": "Summer push"},
    )
    assert rolled.status_code == 200
    months = {m["month"]: m for m in rolled.json()["monthly"]}
    assert months[5]["amount"] == 250.0
    assert months[6]["amount"] == 400.0
    assert months[6]["notes"] == "Summer push"
    assert months[12]["amount"] == 400.0

    actual = asgi_client.put(
        f"/api/budgets/{budget_id}/monthly/6/actual",
        headers=headers_a,
        json={"actual_amount": 385.5},
    )
    assert actual.status_code == 200
    assert next(m for m in actual.json()["monthly"] if m["month"] == 6)["actual_amount"] == 385.5

    # Invalid month returns 400
    assert (
        asgi_client.put(
            f"/api/budgets/{budget_id}/monthly/13", headers=headers_a, json={"amount": 10}
        ).status_code
        == 400
    )

    # Filter & pagination
    filtered = asgi_client.get(
        "/api/budgets?filter[year_eq]=2025&filter[is_deductible_eq]=true&include_monthly=false",
        headers=headers_a,
    )
    assert filtered.status_code == 200
    assert len(filtered.json()) == 1
    assert "monthly" not in filtered.json()[0]

    paginated = asgi_client.get("/api/budgets?page=1&limit=10", headers=headers_a)
    assert paginated.status_code == 200
    assert paginated.json()["pagination"]["total"] == 1

    # Projection for 2026 before copy uses 2025 averages
    proj = asgi_client.get("/api/budgets/projection/2026", headers=headers_a)
    assert proj.status_code == 200
    assert proj.json()["is_projection"] is True
    assert len(proj.json()["budgets"]) == 1

    # Copy 2025 -> 2026 succeeds once, then 409 on repeat
    copied = asgi_client.post(
        "/api/budgets/copy-year", headers=headers_a, json={"from_year": 2025, "to_year": 2026}
    )
    assert copied.status_code == 201
    assert copied.json()["copied_count"] == 1

    copied_again = asgi_client.post(
        "/api/budgets/copy-year", headers=headers_a, json={"from_year": 2025, "to_year": 2026}
    )
    assert copied_again.status_code == 409

    # Projection for 2026 now returns actual budgets (is_projection=False)
    actual_proj = asgi_client.get("/api/budgets/projection/2026", headers=headers_a)
    assert actual_proj.status_code == 200
    assert actual_proj.json()["is_projection"] is False

    # Delete budget
    assert asgi_client.delete(f"/api/budgets/{budget_id}", headers=headers_a).status_code == 204
    assert (
        models.AuditLog.query.filter_by(
            operation="delete", entity_type="budget", entity_id=str(budget_id)
        ).first()
        is not None
    )


def test_debts_tax_profile_vehicle_and_home_office_crud_and_isolation(
    asgi_client, db, make_user,
):
    brokerage = make_brokerage(db)
    branch = make_branch(db, brokerage=brokerage)
    user_a = make_user(email="fin-a@example.com", brokerage_id=brokerage.id, branch_id=branch.id)
    user_b = make_user(email="fin-b@example.com", brokerage_id=brokerage.id, branch_id=branch.id)
    headers_a = established_session_headers(user_a)
    headers_b = established_session_headers(user_b)

    # ── Debts ────────────────────────────────────────────────────────────────
    debt_resp = asgi_client.post(
        "/api/debts",
        headers=headers_a,
        json={
            "name": "Business Visa",
            "debt_type": "credit_card",
            "balance": 4500.0,
            "interest_rate": 0.1999,
            "minimum_payment": 135.0,
            "credit_limit": 10000.0,
        },
    )
    assert debt_resp.status_code == 201, debt_resp.json()
    debt_id = debt_resp.json()["id"]
    assert len(asgi_client.get("/api/debts", headers=headers_a).json()) == 1
    assert asgi_client.get("/api/debts", headers=headers_b).json() == []
    assert (
        asgi_client.put(f"/api/debts/{debt_id}", headers=headers_b, json={"balance": 0}).status_code
        == 404
    )
    assert (
        asgi_client.put(
            f"/api/debts/{debt_id}", headers=headers_a, json={"balance": 4000.0}
        ).json()["balance"]
        == 4000.0
    )
    assert asgi_client.delete(f"/api/debts/{debt_id}", headers=headers_a).status_code == 204

    # ── Tax Profile ──────────────────────────────────────────────────────────
    empty_tp = asgi_client.get("/api/tax-profiles?year=2026", headers=headers_a)
    assert empty_tp.status_code == 200
    assert empty_tp.json()["marital_status"] == "single"
    assert empty_tp.json()["rrsp_contributions"] == 0.0

    saved_tp = asgi_client.post(
        "/api/tax-profiles",
        headers=headers_a,
        json={
            "year": 2026,
            "marital_status": "married",
            "rrsp_contributions": 12000.0,
            "vehicle_business_percent": 65.0,
        },
    )
    assert saved_tp.status_code == 200, saved_tp.json()
    tp_id = saved_tp.json()["id"]
    assert saved_tp.json()["rrsp_contributions"] == 12000.0
    assert asgi_client.delete(f"/api/tax-profiles/{tp_id}", headers=headers_b).status_code == 404
    assert asgi_client.delete(f"/api/tax-profiles/{tp_id}", headers=headers_a).status_code == 200

    # ── Vehicle Expenses & CCA ───────────────────────────────────────────────
    veh_resp = asgi_client.post(
        "/api/vehicle-expenses",
        headers=headers_a,
        json={
            "year": 2026,
            "vehicle_description": "2024 Honda CR-V",
            "business_km": 15000,
            "personal_km": 5000,
            "cca_rate": 0.30,
            "ucc_beginning": 30000.0,
            "fuel": 3200.0,
            "insurance": 1800.0,
        },
    )
    assert veh_resp.status_code == 201, veh_resp.json()
    veh_id = veh_resp.json()["id"]
    assert veh_resp.json()["business_percent"] == 75.0
    assert veh_resp.json()["total_expenses"] == 5000.0
    assert veh_resp.json()["deductible_expenses"] == 3750.0

    # Duplicate vehicle returns 409
    assert (
        asgi_client.post(
            "/api/vehicle-expenses",
            headers=headers_a,
            json={"year": 2026, "vehicle_description": "2024 Honda CR-V"},
        ).status_code
        == 409
    )

    # Half-year CCA calculation: 30000 * 0.30 * 0.5 = 4500; deductible = 4500 * 0.75 = 3375
    cca_resp = asgi_client.post(
        f"/api/vehicle-expenses/{veh_id}/calculate-cca",
        headers=headers_a,
        json={"half_year_rule": True},
    )
    assert cca_resp.status_code == 200
    assert cca_resp.json()["cca_claimed"] == 4500.0
    assert cca_resp.json()["deductible_cca"] == 3375.0
    assert cca_resp.json()["ucc_ending"] == 25500.0
    assert asgi_client.get(f"/api/vehicle-expenses/{veh_id}", headers=headers_b).status_code == 404
    assert asgi_client.delete(f"/api/vehicle-expenses/{veh_id}", headers=headers_a).status_code == 204

    # ── Home Office Expenses ─────────────────────────────────────────────────
    ho_resp = asgi_client.post(
        "/api/home-office-expenses",
        headers=headers_a,
        json={
            "year": 2026,
            "home_type": "own",
            "total_square_feet": 2000.0,
            "office_square_feet": 250.0,
            "property_tax": 4000.0,
            "electricity": 2000.0,
        },
    )
    assert ho_resp.status_code == 201, ho_resp.json()
    ho_id = ho_resp.json()["id"]
    assert ho_resp.json()["business_percent"] == 12.5
    assert ho_resp.json()["total_expenses"] == 6000.0
    assert ho_resp.json()["deductible_amount"] == 750.0

    assert (
        asgi_client.post(
            "/api/home-office-expenses", headers=headers_a, json={"year": 2026}
        ).status_code
        == 409
    )
    assert (
        asgi_client.get("/api/home-office-expenses/by-year/2026", headers=headers_a).status_code
        == 200
    )
    assert (
        asgi_client.get("/api/home-office-expenses/by-year/2026", headers=headers_b).status_code
        == 404
    )
    assert (
        asgi_client.delete(f"/api/home-office-expenses/{ho_id}", headers=headers_a).status_code
        == 204
    )
