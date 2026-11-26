"""Integration tests for FastAPI Commissions, Earnings Adjustments & Legacy Route Locks."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

import models
from app.services.commissions.commission_calculator import (
    CommissionCalculationError,
    CommissionCalculator,
)
from tests.auth_support import established_session_headers
from tests.factories import make_account


def _seed_company_and_lobs(db):
    company = models.InsuranceCompany(name="Aviva Slice3 Test")
    lob_auto = models.LineOfBusiness(name="Personal Auto Slice3", is_active=True)
    lob_home = models.LineOfBusiness(name="Personal Property Slice3", is_active=True)
    db.session.add_all([company, lob_auto, lob_home])
    db.session.commit()
    return company, lob_auto, lob_home


def test_company_agreements_auth_crud_filters_conflicts_and_safe_delete(
    asgi_client, db, admin_headers, make_user,
):
    company, lob_auto, lob_home = _seed_company_and_lobs(db)

    # Unauthenticated blocked
    assert asgi_client.get("/api/commissions/agreements").status_code == 401
    assert asgi_client.post("/api/commissions/agreements", json={}).status_code == 401

    # Regular broker can read agreements (for quoting), but cannot mutate or check conflicts
    broker = make_user(email="comm-broker@example.test", can_view_all_clients=False)
    broker_headers = established_session_headers(broker)
    assert asgi_client.get("/api/commissions/agreements", headers=broker_headers).status_code == 200
    assert (
        asgi_client.post(
            "/api/commissions/agreements",
            headers=broker_headers,
            json={
                "insurance_company_id": company.id,
                "line_of_business_id": lob_auto.id,
                "commission_rate": 0.125,
                "effective_date": "2026-01-01",
            },
        ).status_code
        == 403
    )

    # Admin creates two active agreements across two LOBs + one expired agreement
    create_auto = asgi_client.post(
        "/api/commissions/agreements",
        headers=admin_headers,
        json={
            "insurance_company_id": company.id,
            "line_of_business_id": lob_auto.id,
            "label": "Standard Auto",
            "commission_rate": 0.125,
            "effective_date": "2026-01-01",
            "end_date": "2027-12-31",
            "transaction_types": "nbs, rwl, nbs",
            "notes": "Initial rate",
        },
    )
    assert create_auto.status_code == 201, create_auto.text
    auto_ag = create_auto.json()["agreement"]
    assert auto_ag["transaction_types"] == "NBS,RWL"
    assert auto_ag["created_by"] is not None
    assert auto_ag["commission_rate_percent"] == 12.5

    create_home = asgi_client.post(
        "/api/commissions/agreements",
        headers=admin_headers,
        json={
            "insurance_company_id": company.id,
            "line_of_business_id": lob_home.id,
            "commission_rate": 0.20,
            "effective_date": "2026-01-01",
        },
    )
    assert create_home.status_code == 201, create_home.text
    home_ag = create_home.json()["agreement"]

    # Regression: is_active=true + line_of_business_id WITHOUT insurance_company_id must filter by LOB!
    filtered = asgi_client.get(
        f"/api/commissions/agreements?is_active=true&line_of_business_id={lob_auto.id}&as_of_date=2026-06-01",
        headers=broker_headers,
    )
    assert filtered.status_code == 200
    rows = filtered.json()["agreements"]
    assert [r["id"] for r in rows] == [auto_ag["id"]]

    # Conflict check detects overlapping agreement
    conflict_check = asgi_client.post(
        "/api/commissions/agreements/conflicts",
        headers=admin_headers,
        json={
            "insurance_company_id": company.id,
            "line_of_business_id": lob_auto.id,
            "effective_date": "2026-06-01",
            "transaction_types": "RWL",
        },
    )
    assert conflict_check.status_code == 200
    assert conflict_check.json()["has_conflicts"] is True
    assert conflict_check.json()["count"] == 1

    # Overlap on create returns 409 when check_conflicts=True
    overlap_create = asgi_client.post(
        "/api/commissions/agreements",
        headers=admin_headers,
        json={
            "insurance_company_id": company.id,
            "line_of_business_id": lob_home.id,
            "commission_rate": 0.22,
            "effective_date": "2026-07-01",
            "check_conflicts": True,
        },
    )
    assert overlap_create.status_code == 409
    assert len(overlap_create.json()["conflicts"]) == 1

    # auto_close_previous closes the prior open-ended agreement at effective_date - 1 day
    auto_close_resp = asgi_client.post(
        "/api/commissions/agreements",
        headers=admin_headers,
        json={
            "insurance_company_id": company.id,
            "line_of_business_id": lob_home.id,
            "commission_rate": 0.22,
            "effective_date": "2026-07-01",
            "auto_close_previous": True,
        },
    )
    assert auto_close_resp.status_code == 201, auto_close_resp.text
    closed_prev = asgi_client.get(
        f"/api/commissions/agreements/{home_ag['id']}",
        headers=admin_headers,
    ).json()["agreement"]
    assert closed_prev["end_date"] == "2026-06-30"

    # Update can explicitly clear end_date back to null, and validates unknown LOB -> 404
    bad_lob = asgi_client.put(
        f"/api/commissions/agreements/{auto_ag['id']}",
        headers=admin_headers,
        json={"line_of_business_id": 999999},
    )
    assert bad_lob.status_code == 404

    cleared = asgi_client.put(
        f"/api/commissions/agreements/{auto_ag['id']}",
        headers=admin_headers,
        json={"end_date": None, "label": None, "check_conflicts": False},
    )
    assert cleared.status_code == 200, cleared.text
    assert cleared.json()["agreement"]["end_date"] is None
    assert cleared.json()["agreement"]["label"] is None

    # End-dating endpoint rejects end_date < effective_date (422) and accepts valid date
    bad_end = asgi_client.put(
        f"/api/commissions/agreements/{auto_ag['id']}/end",
        headers=admin_headers,
        json={"end_date": "2025-12-31"},
    )
    assert bad_end.status_code == 422

    good_end = asgi_client.put(
        f"/api/commissions/agreements/{auto_ag['id']}/end",
        headers=admin_headers,
        json={"end_date": "2026-12-31", "notes": "Rate superseded"},
    )
    assert good_end.status_code == 200
    assert good_end.json()["agreement"]["end_date"] == "2026-12-31"
    assert "Rate superseded" in (good_end.json()["agreement"]["notes"] or "")

    # Safe delete blocks with 409 when referenced by a PolicyRewriteQuote
    brok = models.Brokerage(name="Ref Brokerage")
    db.session.add(brok)
    db.session.flush()
    branch = models.Branch(brokerage_id=brok.id, office_code="REF01", name="Ref Branch")
    db.session.add(branch)
    db.session.flush()
    acct = make_account(
        db,
        name="Ref Client",
        brokerage_id=brok.id,
        branch_id=branch.id,
        writing_user_id=broker.id,
    )
    quote = models.PolicyRewriteQuote(
        client_customer_code=acct.customer_code,
        line_of_business_id=lob_auto.id,
        insurance_company_id=company.id,
        commission_agreement_id=auto_ag["id"],
        brokerage_id=brok.id,
        branch_id=branch.id,
        writing_user_id=broker.id,
        start_date=date(2026, 6, 1),
        expiry_date=date(2027, 6, 1),
        premium=Decimal("1500.00"),
        commission_basis={"company": {"rate": "0.125"}},
        status="quote",
    )
    db.session.add(quote)
    db.session.commit()

    blocked_delete = asgi_client.delete(
        f"/api/commissions/agreements/{auto_ag['id']}",
        headers=admin_headers,
    )
    assert blocked_delete.status_code == 409
    assert "End-date" in blocked_delete.json()["error"]

    # Unreferenced agreement deletes cleanly
    new_home_id = auto_close_resp.json()["agreement"]["id"]
    ok_delete = asgi_client.delete(
        f"/api/commissions/agreements/{new_home_id}",
        headers=admin_headers,
    )
    assert ok_delete.status_code == 200

    # Audit logs recorded for agreement mutations
    audit_count = models.AuditLog.query.filter_by(entity_type="commission_company_agreement").count()
    assert audit_count >= 4


def test_commission_calculator_rejects_negative_branch_percentage(db, make_user):
    brok = models.Brokerage(name="Guard Brokerage")
    db.session.add(brok)
    db.session.flush()
    branch = models.Branch(brokerage_id=brok.id, office_code="GRD01", name="Guard Branch")
    db.session.add(branch)
    db.session.flush()
    agent = make_user(email="guard-agent@example.test", brokerage_id=brok.id, branch_id=branch.id)

    bba = models.BrokerageBranchAgreement(
        brokerage_id=brok.id,
        branch_id=branch.id,
        transaction_type="NBS",
        brokerage_percentage=Decimal("40.00"),
        effective_date=date(2026, 1, 1),
        is_active=True,
    )
    uca = models.UserCommissionAgreement(
        user_id=agent.id,
        branch_id=branch.id,
        transaction_type="NBS",
        user_percentage=Decimal("70.00"),
        effective_date=date(2026, 1, 1),
        is_active=True,
    )
    db.session.add_all([bba, uca])
    db.session.commit()

    with pytest.raises(CommissionCalculationError, match="exceeds 100%"):
        CommissionCalculator._find_structure(
            user_id=agent.id,
            branch_id=branch.id,
            transaction_type="NBS",
            effective_date=date(2026, 6, 1),
        )


def test_earnings_adjustments_auth_validation_attribution_and_no_header_spoof(
    asgi_client, db, make_user,
):
    admin = make_user(email="adj-admin@example.test", is_admin=True)
    admin_headers = established_session_headers(admin)
    brok = models.Brokerage(name="Adj Brokerage")
    db.session.add(brok)
    db.session.flush()
    branch = models.Branch(brokerage_id=brok.id, office_code="ADJ01", name="Adj Branch")
    db.session.add(branch)
    db.session.commit()

    broker = make_user(email="adj-broker@example.test", brokerage_id=brok.id, branch_id=branch.id)
    broker_headers = established_session_headers(broker)

    # Unauthenticated blocked
    assert asgi_client.get("/api/earnings-adjustments").status_code == 401
    assert asgi_client.post("/api/earnings-adjustments", json={}).status_code == 401

    # Regular broker can read, but cannot create/modify/delete without statements.manage / commissions.manage
    assert asgi_client.get("/api/earnings-adjustments", headers=broker_headers).status_code == 200
    assert (
        asgi_client.post(
            "/api/earnings-adjustments",
            headers=broker_headers,
            json={"payment_month": "2026-03", "amount": 100.0},
        ).status_code
        == 403
    )

    # Invalid payment_month values rejected with 422
    for bad_month in ("2026-00", "2026-13", "2026-99", "abcd-ef", "2026-3"):
        resp = asgi_client.post(
            "/api/earnings-adjustments",
            headers=admin_headers,
            json={"payment_month": bad_month, "amount": 50.0},
        )
        assert resp.status_code == 422, f"Expected 422 for {bad_month}, got {resp.status_code}"

    # Invalid user_id / branch_id rejected with 404
    assert (
        asgi_client.post(
            "/api/earnings-adjustments",
            headers=admin_headers,
            json={"payment_month": "2026-03", "amount": 50.0, "user_id": 999999},
        ).status_code
        == 404
    )

    # Spoofed X-Operator / X-User headers are IGNORED; verified JWT actor email is recorded
    spoof_headers = {
        **admin_headers,
        "X-Operator": "attacker@evil.test",
        "X-User": "attacker",
    }
    created = asgi_client.post(
        "/api/earnings-adjustments",
        headers=spoof_headers,
        json={
            "payment_month": "2026-03",
            "amount": -248.01,
            "description": "Orphaned reversal",
            "user_id": broker.id,
            "branch_id": branch.id,
        },
    )
    assert created.status_code == 201, created.text
    adj = created.json()["data"]
    assert adj["created_by"] == admin.email
    assert adj["user_id"] == broker.id
    assert adj["branch_id"] == branch.id
    assert adj["amount"] == pytest.approx(-248.01)

    # Filter by fiscal_year, payment_month, user_id, branch_id
    by_user = asgi_client.get(
        f"/api/earnings-adjustments?fiscal_year=2026&user_id={broker.id}&branch_id={branch.id}",
        headers=broker_headers,
    )
    assert by_user.status_code == 200
    assert [row["id"] for row in by_user.json()["data"]] == [adj["id"]]

    # Update supports clearing attribution to null
    updated = asgi_client.put(
        f"/api/earnings-adjustments/{adj['id']}",
        headers=admin_headers,
        json={"amount": 125.5, "description": "Corrected", "user_id": None, "branch_id": None},
    )
    assert updated.status_code == 200
    assert updated.json()["data"]["amount"] == pytest.approx(125.5)
    assert updated.json()["data"]["user_id"] is None
    assert updated.json()["data"]["branch_id"] is None

    # Delete
    deleted = asgi_client.delete(f"/api/earnings-adjustments/{adj['id']}", headers=admin_headers)
    assert deleted.status_code == 200
    assert deleted.json()["deleted_id"] == adj["id"]

    # Audit logs written
    assert models.AuditLog.query.filter_by(entity_type="earnings_adjustment").count() >= 3


def test_legacy_commission_and_statement_blueprints_require_iam_permissions(
    asgi_client, db, admin_headers, make_user,
):
    broker = make_user(email="legacy-lock-broker@example.test", can_view_all_clients=False)
    broker_headers = established_session_headers(broker)

    # Unauthenticated -> 401
    assert asgi_client.get("/api/commissions/structures").status_code == 401
    assert asgi_client.get("/api/commissions/calculations/1").status_code == 401
    assert asgi_client.get("/api/statements/").status_code == 401

    # Regular broker without commissions.manage / statements.manage -> 403
    assert asgi_client.get("/api/commissions/structures", headers=broker_headers).status_code == 403
    assert asgi_client.get("/api/commissions/calculations/1", headers=broker_headers).status_code == 403
    assert asgi_client.get("/api/statements/", headers=broker_headers).status_code == 403

    # Admin passes the blueprint IAM guards
    assert asgi_client.get("/api/commissions/structures", headers=admin_headers).status_code == 200
    assert asgi_client.get("/api/statements/", headers=admin_headers).status_code == 200
