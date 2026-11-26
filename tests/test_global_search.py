"""Tests for FastAPI GET /api/search (clients, members, rewrite policies — no activities)."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal

import models
from tests.auth_support import established_session_headers


def test_global_search_returns_members_and_omits_activities(asgi_client, auth_headers, db, test_user):
    # Unauthenticated blocked
    assert asgi_client.get("/api/search?q=Elena").status_code == 401

    account = models.Account(
        customer_code="900001",
        name="Searchable Household",
        customer_type="personal",
        phones=[{"type": "mobile", "number": "519-555-0101", "is_primary": True}],
        emails=[{"type": "personal", "email": "household@example.com", "is_primary": True}],
        writing_user_id=test_user.id,
        branch_id=test_user.branch_id,
        brokerage_id=test_user.brokerage_id,
    )
    member = models.AccountMember(
        first_name="Elena",
        last_name="Vance",
        phones=[{"type": "mobile", "number": "519-555-8822", "is_primary": True}],
        emails=[{"type": "personal", "email": "elena.vance@example.com", "is_primary": True}],
    )
    activity = models.ClientActivity(
        client_customer_code="900001",
        title="Elena follow-up call",
        activity_type="call",
        status="open",
        created_by_user_id=test_user.id,
        assigned_to_user_id=test_user.id,
    )
    db.session.add_all([account, member])
    db.session.flush()
    db.session.add(
        models.AccountMemberLink(
            customer_code=account.customer_code,
            member_id=member.id,
            member_type="insured",
            is_primary=True,
        )
    )
    db.session.add(activity)
    db.session.commit()

    resp = asgi_client.get("/api/search?q=Elena", headers=auth_headers)
    assert resp.status_code == 200
    payload = resp.json()

    assert "activities" not in payload
    assert payload["clients"] == []
    assert payload["policies"] == []
    assert len(payload["members"]) == 1
    hit = payload["members"][0]
    assert hit["type"] == "member"
    assert hit["id"] == member.id
    assert hit["name"] == "Elena Vance"
    assert hit["member_type"] == "insured"
    assert hit["phone"] == "519-555-8822"
    assert hit["email"] == "elena.vance@example.com"
    assert hit["account_names"] == ["Searchable Household"]


def test_global_search_matches_member_by_normalized_phone(asgi_client, auth_headers, db):
    member = models.AccountMember(
        first_name="Marcus",
        last_name="Bell",
        phones=[{"type": "mobile", "number": "(519) 555-9944", "is_primary": True}],
        emails=[],
    )
    db.session.add(member)
    db.session.commit()

    resp = asgi_client.get("/api/search?q=5195559944", headers=auth_headers)
    assert resp.status_code == 200
    payload = resp.json()
    assert len(payload["members"]) == 1
    assert payload["members"][0]["id"] == member.id
    assert payload["members"][0]["account_names"] == []


def test_global_search_finds_scoped_rewrite_policies_and_hides_other_branches(
    asgi_client, db, make_user,
):
    brok = models.Brokerage(name="Search Brokerage")
    db.session.add(brok)
    db.session.flush()
    branch_a = models.Branch(brokerage_id=brok.id, office_code="SRCA1", name="Branch A")
    branch_b = models.Branch(brokerage_id=brok.id, office_code="SRCB1", name="Branch B")
    company = models.InsuranceCompany(name="Search Insurer")
    lob = models.LineOfBusiness(name="Search Auto", is_active=True)
    db.session.add_all([branch_a, branch_b, company, lob])
    db.session.flush()

    agreement = models.CommissionCompanyAgreement(
        insurance_company_id=company.id,
        line_of_business_id=lob.id,
        commission_rate=Decimal("0.125"),
        effective_date=date(2026, 1, 1),
    )
    db.session.add(agreement)
    db.session.flush()

    user_a = make_user(
        email="search-a@example.test",
        brokerage_id=brok.id,
        branch_id=branch_a.id,
        can_view_all_clients=False,
    )
    user_b = make_user(
        email="search-b@example.test",
        brokerage_id=brok.id,
        branch_id=branch_b.id,
        can_view_all_clients=False,
    )
    headers_a = established_session_headers(user_a)

    acct_a = models.Account(
        customer_code="910001",
        name="Alpha Visible Client",
        customer_type="personal",
        brokerage_id=brok.id,
        branch_id=branch_a.id,
        writing_user_id=user_a.id,
    )
    acct_b = models.Account(
        customer_code="910002",
        name="Alpha Hidden Client",
        customer_type="personal",
        brokerage_id=brok.id,
        branch_id=branch_b.id,
        writing_user_id=user_b.id,
    )
    db.session.add_all([acct_a, acct_b])
    db.session.flush()

    # Issued active rewrite policy on branch A
    q_active = models.PolicyRewriteQuote(
        client_customer_code=acct_a.customer_code,
        status="issued",
        policy_number="RWPOL-77001",
        insurance_company_id=company.id,
        line_of_business_id=lob.id,
        commission_agreement_id=agreement.id,
        brokerage_id=brok.id,
        branch_id=branch_a.id,
        writing_user_id=user_a.id,
        start_date=date(2026, 1, 1),
        expiry_date=date(2028, 1, 1),
        premium=Decimal("1200.00"),
        commission_basis={"company": {"rate": "0.125"}},
    )
    # Issued cancelled rewrite policy on branch A
    q_cancelled = models.PolicyRewriteQuote(
        client_customer_code=acct_a.customer_code,
        status="issued",
        policy_number="RWPOL-77002",
        insurance_company_id=company.id,
        line_of_business_id=lob.id,
        commission_agreement_id=agreement.id,
        brokerage_id=brok.id,
        branch_id=branch_a.id,
        writing_user_id=user_a.id,
        start_date=date(2026, 1, 1),
        expiry_date=date(2028, 1, 1),
        premium=Decimal("1200.00"),
        commission_basis={"company": {"rate": "0.125"}},
    )
    # Issued active rewrite policy on branch B (must be hidden from user_a!)
    q_hidden = models.PolicyRewriteQuote(
        client_customer_code=acct_b.customer_code,
        status="issued",
        policy_number="RWPOL-77003",
        insurance_company_id=company.id,
        line_of_business_id=lob.id,
        commission_agreement_id=agreement.id,
        brokerage_id=brok.id,
        branch_id=branch_b.id,
        writing_user_id=user_b.id,
        start_date=date(2026, 1, 1),
        expiry_date=date(2028, 1, 1),
        premium=Decimal("1200.00"),
        commission_basis={"company": {"rate": "0.125"}},
    )
    db.session.add_all([q_active, q_cancelled, q_hidden])
    db.session.flush()

    db.session.add(
        models.PolicyRewriteCancellation(
            quote_id=q_cancelled.id,
            effective_at=datetime(2026, 6, 1, tzinfo=UTC),
            cancellation_type="ordinary",
            bound_at=datetime(2026, 6, 1, tzinfo=UTC),
            contract_snapshot={},
            affected_change_ids=[],
            invalidated_draft_ids=[],
            reason="Insured request",
        )
    )
    db.session.commit()

    resp = asgi_client.get("/api/search?q=RWPOL-770", headers=headers_a)
    assert resp.status_code == 200
    policies = resp.json()["policies"]
    by_number = {p["policy_number"]: p for p in policies}

    assert set(by_number.keys()) == {"RWPOL-77001", "RWPOL-77002"}
    assert by_number["RWPOL-77001"]["is_active"] is True
    assert by_number["RWPOL-77001"]["line_of_business"] == "Search Auto"
    assert by_number["RWPOL-77001"]["insurance_company"] == "Search Insurer"
    assert by_number["RWPOL-77002"]["is_active"] is False
