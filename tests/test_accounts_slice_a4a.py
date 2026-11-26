"""Slice A4a regression tests: FastAPI Accounts & Test Account Reset (/api/accounts/*).

Covers the 4 bugs fixed during migration + IAM RBAC boundaries:
1. GET /api/accounts/{code}/financials enforces account_in_scope (cross-branch returns 404).
2. POST /api/accounts/{old_code}/change-code updates ALL child FK tables including
   PolicyRewriteQuote, Referral, AccountMemberLink, and ClientActivity + writes AuditLog.
3. GET /api/accounts/search matches PolicyRewriteQuote.policy_number (as well as legacy PolicyTerm).
4. GET /api/accounts?filter[active_eq]=false returns inactive accounts.
5. IAM RBAC enforces clients.read/write/delete/merge and admin-only change-code/policy-rewrite.
"""

from __future__ import annotations

import models
from tests.auth_support import established_session_headers
from tests.factories import (
    make_account,
    make_branch,
    make_brokerage,
    make_member,
    make_policy,
    make_policy_event,
    make_rewrite_quote,
)


def _assign_role(db, user: models.User, role_name: str, permissions: list[str]) -> None:
    role = models.Role(name=role_name, description=role_name, permissions=permissions)
    db.session.add(role)
    db.session.flush()
    user.roles.append(role)
    db.session.commit()


def test_account_financials_enforces_account_scope(asgi_client, db, make_user):
    brokerage = make_brokerage(db)
    branch_a = make_branch(db, brokerage=brokerage)
    branch_b = make_branch(db, brokerage=brokerage)
    agent_a = make_user(
        email="fin-agent-a@example.com",
        user_level="agent",
        branch_id=branch_a.id,
        brokerage_id=brokerage.id,
    )
    headers_a = established_session_headers(agent_a)

    acct_b = make_account(db, name="Branch B Secret", branch_id=branch_b.id, brokerage_id=brokerage.id)
    term_b = make_policy(db, account=acct_b, branch_id=branch_b.id)
    make_policy_event(db, term_b, premium=1000, actual_commission=150)

    resp = asgi_client.get(f"/api/accounts/{acct_b.customer_code}/financials", headers=headers_a)
    assert resp.status_code == 404


def test_change_customer_code_repoints_rewrite_quotes_and_all_children(
    asgi_client, db, admin_headers, test_user
):
    account = make_account(db, customer_code="310001", name="Code Change Client")
    member = make_member(db, account, first_name="Alex", last_name="Rivera", is_primary=True)
    quote = make_rewrite_quote(db, account, test_user, policy_number="RW-CODE-900")
    referral = models.Referral(
        referrer_customer_code=account.customer_code,
        converted_customer_code=account.customer_code,
        prospect_name="Referred Friend",
    )
    activity = models.ClientActivity(
        client_customer_code=account.customer_code,
        activity_type="manual",
        title="Follow up after code change",
    )
    db.session.add_all([referral, activity])
    db.session.commit()

    quote_id, referral_id, activity_id, member_id = quote.id, referral.id, activity.id, member.id
    resp = asgi_client.post(
        "/api/accounts/310001/change-code",
        headers=admin_headers,
        json={"new_customer_code": "310002", "version": account.version},
    )
    assert resp.status_code == 200, resp.json()
    body = resp.json()
    assert body["old_code"] == "310001"
    assert body["new_code"] == "310002"
    assert body["affected_records"]["rewrite_quotes"] == 1
    assert body["affected_records"]["activities"] == 1
    assert body["affected_records"]["member_links"] == 1

    db.session.expire_all()
    assert db.session.get(models.Account, "310001") is None
    assert db.session.get(models.Account, "310002") is not None
    assert db.session.get(models.PolicyRewriteQuote, quote_id).client_customer_code == "310002"
    reloaded_ref = db.session.get(models.Referral, referral_id)
    assert reloaded_ref.referrer_customer_code == "310002"
    assert reloaded_ref.converted_customer_code == "310002"
    assert db.session.get(models.ClientActivity, activity_id).client_customer_code == "310002"
    link = models.AccountMemberLink.query.filter_by(member_id=member_id).one()
    assert link.customer_code == "310002"
    audit = models.AuditLog.query.filter_by(
        operation="customer_code_change", entity_id="310002"
    ).one()
    assert "310001" in audit.changes


def test_account_search_matches_policy_rewrite_policy_number(
    asgi_client, db, auth_headers, test_user
):
    account = make_account(
        db,
        name="Rewrite Search Client",
        branch_id=test_user.branch_id,
        brokerage_id=test_user.brokerage_id,
    )
    make_rewrite_quote(db, account, test_user, policy_number="RW-SEARCH-7788")

    resp = asgi_client.get(
        "/api/accounts/search",
        params={"q": "RW-SEARCH-7788"},
        headers=auth_headers,
    )
    assert resp.status_code == 200, resp.json()
    results = resp.json()
    assert len(results) == 1
    assert results[0]["customer_code"] == account.customer_code
    assert results[0]["matching_policy"] == "RW-SEARCH-7788"


def test_list_accounts_supports_filter_active_eq_false(asgi_client, db, auth_headers):
    active_acct = make_account(db, name="Still Active", active=True)
    inactive_acct = make_account(db, name="Deactivated One", active=False)

    resp = asgi_client.get(
        "/api/accounts?filter[active_eq]=false",
        headers=auth_headers,
    )
    assert resp.status_code == 200, resp.json()
    codes = [item["customer_code"] for item in resp.json()["data"]]
    assert inactive_acct.customer_code in codes
    assert active_acct.customer_code not in codes


def test_accounts_rbac_enforces_iam_permissions_and_admin_only_routes(
    asgi_client, db, make_user
):
    branch = make_branch(db)
    reader = make_user(
        email="reader-acct@example.com",
        user_level="agent",
        branch_id=branch.id,
        brokerage_id=branch.brokerage_id,
    )
    _assign_role(db, reader, "readonly_accounts_test", ["clients.read"])
    reader_headers = established_session_headers(reader)

    acct = make_account(db, branch_id=branch.id, brokerage_id=branch.brokerage_id)
    other = make_account(db, branch_id=branch.id, brokerage_id=branch.brokerage_id)

    assert asgi_client.get("/api/accounts").status_code == 401
    assert asgi_client.get("/api/accounts", headers=reader_headers).status_code == 200
    assert asgi_client.get(f"/api/accounts/{acct.customer_code}", headers=reader_headers).status_code == 200

    assert (
        asgi_client.post(
            "/api/accounts",
            headers=reader_headers,
            json={"customer_code": "654321", "name": "Blocked"},
        ).status_code
        == 403
    )
    assert (
        asgi_client.put(
            f"/api/accounts/{acct.customer_code}",
            headers=reader_headers,
            json={"notes": "Blocked", "version": acct.version},
        ).status_code
        == 403
    )
    assert (
        asgi_client.request(
            "DELETE",
            f"/api/accounts/{acct.customer_code}",
            headers=reader_headers,
            json={"version": acct.version},
        ).status_code
        == 403
    )
    assert (
        asgi_client.post(
            f"/api/accounts/{acct.customer_code}/merge/{other.customer_code}",
            headers=reader_headers,
            json={"dry_run": True},
        ).status_code
        == 403
    )
    assert (
        asgi_client.post(
            f"/api/accounts/{acct.customer_code}/change-code",
            headers=reader_headers,
            json={"new_customer_code": "654322", "version": acct.version},
        ).status_code
        == 403
    )
