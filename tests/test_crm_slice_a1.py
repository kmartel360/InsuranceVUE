"""Integration tests for Track A Slice A1: Dashboard Card Stats, Additional Interests & Referrals."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import models
from tests.auth_support import established_session_headers
from tests.factories import make_account


def test_dashboard_card_stats_scopes_clients_rewrite_policies_and_activities(
    asgi_client, db, make_user,
):
    assert asgi_client.get("/api/dashboard/card-stats").status_code == 401

    brok = models.Brokerage(name="Dash Brokerage")
    db.session.add(brok)
    db.session.flush()
    branch_a = models.Branch(brokerage_id=brok.id, office_code="DSHA1", name="Dash A")
    branch_b = models.Branch(brokerage_id=brok.id, office_code="DSHB1", name="Dash B")
    company = models.InsuranceCompany(name="Dash Insurer")
    lob = models.LineOfBusiness(name="Dash Auto", is_active=True)
    db.session.add_all([branch_a, branch_b, company, lob])
    db.session.flush()

    ag = models.CommissionCompanyAgreement(
        insurance_company_id=company.id,
        line_of_business_id=lob.id,
        commission_rate=Decimal("0.125"),
        effective_date=date(2026, 1, 1),
    )
    db.session.add(ag)
    db.session.flush()

    user_a = make_user(
        email="dash-a@example.test",
        brokerage_id=brok.id,
        branch_id=branch_a.id,
        can_view_all_clients=False,
    )
    user_b = make_user(
        email="dash-b@example.test",
        brokerage_id=brok.id,
        branch_id=branch_b.id,
        can_view_all_clients=False,
    )
    headers_a = established_session_headers(user_a)

    acct_a1 = make_account(
        db,
        name="Dash Active A",
        active=True,
        brokerage_id=brok.id,
        branch_id=branch_a.id,
        writing_user_id=user_a.id,
    )
    make_account(
        db,
        name="Dash Inactive A",
        active=False,
        brokerage_id=brok.id,
        branch_id=branch_a.id,
        writing_user_id=user_a.id,
    )
    acct_b = make_account(
        db,
        name="Dash Hidden B",
        active=True,
        brokerage_id=brok.id,
        branch_id=branch_b.id,
        writing_user_id=user_b.id,
    )

    today = datetime.now(UTC).date()
    # Branch A: 1 active rewrite policy, 1 expired rewrite policy
    q_active = models.PolicyRewriteQuote(
        client_customer_code=acct_a1.customer_code,
        status="issued",
        policy_number="DASH-1001",
        insurance_company_id=company.id,
        line_of_business_id=lob.id,
        commission_agreement_id=ag.id,
        brokerage_id=brok.id,
        branch_id=branch_a.id,
        writing_user_id=user_a.id,
        start_date=today - timedelta(days=10),
        expiry_date=today + timedelta(days=355),
        premium=Decimal("1000.00"),
        commission_basis={"company": {"rate": "0.125"}},
    )
    q_expired = models.PolicyRewriteQuote(
        client_customer_code=acct_a1.customer_code,
        status="issued",
        policy_number="DASH-1002",
        insurance_company_id=company.id,
        line_of_business_id=lob.id,
        commission_agreement_id=ag.id,
        brokerage_id=brok.id,
        branch_id=branch_a.id,
        writing_user_id=user_a.id,
        start_date=today - timedelta(days=400),
        expiry_date=today - timedelta(days=35),
        premium=Decimal("900.00"),
        commission_basis={"company": {"rate": "0.125"}},
    )
    # Branch B policy (must not count for user_a)
    q_other = models.PolicyRewriteQuote(
        client_customer_code=acct_b.customer_code,
        status="issued",
        policy_number="DASH-9999",
        insurance_company_id=company.id,
        line_of_business_id=lob.id,
        commission_agreement_id=ag.id,
        brokerage_id=brok.id,
        branch_id=branch_b.id,
        writing_user_id=user_b.id,
        start_date=today - timedelta(days=10),
        expiry_date=today + timedelta(days=355),
        premium=Decimal("2000.00"),
        commission_basis={"company": {"rate": "0.125"}},
    )
    db.session.add_all([q_active, q_expired, q_other])

    # Activities: 2 open in branch A (1 overdue), 1 open overdue in branch B (must NOT leak!)
    db.session.add_all([
        models.ClientActivity(
            client_customer_code=acct_a1.customer_code,
            title="Overdue A",
            activity_type="call",
            status="open",
            follow_up_date=today - timedelta(days=2),
            created_by_user_id=user_a.id,
        ),
        models.ClientActivity(
            client_customer_code=acct_a1.customer_code,
            title="Upcoming A",
            activity_type="call",
            status="open",
            follow_up_date=today + timedelta(days=5),
            created_by_user_id=user_a.id,
        ),
        models.ClientActivity(
            client_customer_code=acct_b.customer_code,
            title="Overdue B hidden",
            activity_type="call",
            status="open",
            follow_up_date=today - timedelta(days=3),
            created_by_user_id=user_b.id,
        ),
    ])
    db.session.commit()

    resp = asgi_client.get("/api/dashboard/card-stats", headers=headers_a)
    assert resp.status_code == 200
    assert resp.json() == {
        "totalClients": 2,
        "activeClients": 1,
        "totalPolicies": 2,
        "activePolicies": 1,
        "openActivities": 2,
        "overdueFollowups": 1,
    }


def test_additional_interests_auth_crud_and_audit(asgi_client, db, admin_headers, make_user):
    assert asgi_client.get("/api/additional-interests").status_code == 401

    # Read-only role user can GET but cannot POST/DELETE
    ro_role = models.Role(name="read_only_ai_test", permissions=["clients.read"])
    db.session.add(ro_role)
    db.session.flush()
    ro_user = make_user(email="ai-readonly@example.test", is_admin=False)
    ro_user.roles = [ro_role]
    db.session.commit()
    ro_headers = established_session_headers(ro_user)

    assert asgi_client.get("/api/additional-interests", headers=ro_headers).status_code == 200
    assert (
        asgi_client.post(
            "/api/additional-interests",
            headers=ro_headers,
            json={"name": "Blocked Bank"},
        ).status_code
        == 403
    )

    # Create
    created = asgi_client.post(
        "/api/additional-interests",
        headers=admin_headers,
        json={
            "name": "TD Canada Trust",
            "address1": "100 Main St",
            "city": "Toronto",
            "province": "on",
            "postal_code": "M5V 1A1",
        },
    )
    assert created.status_code == 201, created.text
    item = created.json()
    assert item["province"] == "ON"
    assert item["name"] == "TD Canada Trust"

    # Search & pagination
    listed = asgi_client.get("/api/additional-interests?search=TD&per_page=10", headers=ro_headers)
    assert listed.status_code == 200
    assert listed.json()["pagination"]["total"] == 1
    assert listed.json()["data"][0]["id"] == item["id"]

    # Update
    updated = asgi_client.put(
        f"/api/additional-interests/{item['id']}",
        headers=admin_headers,
        json={"city": "Ottawa", "address2": "Suite 200"},
    )
    assert updated.status_code == 200
    assert updated.json()["city"] == "Ottawa"
    assert updated.json()["address2"] == "Suite 200"

    # Read-only cannot delete; admin can delete (204)
    assert (
        asgi_client.delete(f"/api/additional-interests/{item['id']}", headers=ro_headers).status_code
        == 403
    )
    assert (
        asgi_client.delete(
            f"/api/additional-interests/{item['id']}", headers=admin_headers
        ).status_code
        == 204
    )
    assert (
        asgi_client.get(f"/api/additional-interests/{item['id']}", headers=admin_headers).status_code
        == 404
    )
    assert models.AuditLog.query.filter_by(entity_type="additional_interest").count() >= 3


def test_referrals_branch_scoping_validation_and_crud(asgi_client, db, make_user):
    assert asgi_client.get("/api/referrals").status_code == 401

    brok = models.Brokerage(name="Ref Scope Brokerage")
    db.session.add(brok)
    db.session.flush()
    branch_a = models.Branch(brokerage_id=brok.id, office_code="REFA1", name="Ref A")
    branch_b = models.Branch(brokerage_id=brok.id, office_code="REFB1", name="Ref B")
    db.session.add_all([branch_a, branch_b])
    db.session.flush()

    broker_a = make_user(
        email="ref-a@example.test",
        brokerage_id=brok.id,
        branch_id=branch_a.id,
        can_view_all_clients=False,
    )
    broker_b = make_user(
        email="ref-b@example.test",
        brokerage_id=brok.id,
        branch_id=branch_b.id,
        can_view_all_clients=False,
    )
    headers_a = established_session_headers(broker_a)
    headers_b = established_session_headers(broker_b)

    acct_a = make_account(
        db,
        name="Referrer A",
        brokerage_id=brok.id,
        branch_id=branch_a.id,
        writing_user_id=broker_a.id,
    )
    acct_b = make_account(
        db,
        name="Referrer B",
        brokerage_id=brok.id,
        branch_id=branch_b.id,
        writing_user_id=broker_b.id,
    )

    # Broker A cannot create a referral pointing at Branch B's account
    cross_create = asgi_client.post(
        "/api/referrals",
        headers=headers_a,
        json={"prospect_name": "Sneaky Prospect", "referrer_customer_code": acct_b.customer_code},
    )
    assert cross_create.status_code == 404

    # Broker A creates a referral for Branch A; Broker B creates one for Branch B
    r_a = asgi_client.post(
        "/api/referrals",
        headers=headers_a,
        json={
            "prospect_name": "Alice Referral",
            "referrer_customer_code": acct_a.customer_code,
            "status": "new",
            "notes": "Friend from work",
        },
    )
    assert r_a.status_code == 201, r_a.text
    ref_a = r_a.json()
    assert ref_a["referrer_name"] == "Referrer A"

    r_b = asgi_client.post(
        "/api/referrals",
        headers=headers_b,
        json={
            "prospect_name": "Bob Referral",
            "referrer_customer_code": acct_b.customer_code,
            "status": "contacted",
        },
    )
    assert r_b.status_code == 201
    ref_b = r_b.json()

    # Branch scoping: Broker A ONLY sees Branch A referrals, gets 404 on Branch B's referral
    list_a = asgi_client.get("/api/referrals?filter[status_eq]=new", headers=headers_a)
    assert list_a.status_code == 200
    assert [row["id"] for row in list_a.json()["data"]] == [ref_a["id"]]
    assert asgi_client.get(f"/api/referrals/{ref_b['id']}", headers=headers_a).status_code == 404
    assert (
        asgi_client.put(
            f"/api/referrals/{ref_b['id']}",
            headers=headers_a,
            json={"status": "lost"},
        ).status_code
        == 404
    )
    assert asgi_client.delete(f"/api/referrals/{ref_b['id']}", headers=headers_a).status_code == 404

    # Broker A updates and deletes own referral
    upd = asgi_client.put(
        f"/api/referrals/{ref_a['id']}",
        headers=headers_a,
        json={"status": "quoted", "notes": "Sent quote"},
    )
    assert upd.status_code == 200
    assert upd.json()["status"] == "quoted"

    deleted = asgi_client.delete(f"/api/referrals/{ref_a['id']}", headers=headers_a)
    assert deleted.status_code == 200
    assert models.AuditLog.query.filter_by(entity_type="referral").count() >= 3
