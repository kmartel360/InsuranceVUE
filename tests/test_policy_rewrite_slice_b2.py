"""Track B, Slice B2 verification tests: FastAPI Policy Rewrite Quotes, Options, Intake & Catalogues."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import models
from tests.auth_support import established_session_headers
from tests.test_policy_rewrite_auto_quotes import _quote_payload, _rewrite_auto_setup


def _user_with_permissions(db, make_user, *, email: str, permissions: list[str], account: models.Account):
    role = models.Role(
        name=f"role-{email}",
        description="Slice B2 RBAC test role",
        permissions=permissions,
    )
    db.session.add(role)
    db.session.flush()
    user = make_user(
        email=email,
        brokerage_id=account.brokerage_id,
        branch_id=account.branch_id,
        can_view_all_clients=True,
    )
    user.roles.append(role)
    db.session.commit()
    return user, established_session_headers(user)


def test_slice_b2_legacy_flask_routes_are_unregistered(app):
    rules = {rule.rule for rule in app.url_map.iter_rules()}
    removed = {
        "/api/policy-rewrite/prospects/import-quote",
        "/api/policy-rewrite/prospects/quote-options",
        "/api/policy-rewrite/auto/coverage-catalogue",
        "/api/policy-rewrite/auto/parse-quote",
        "/api/policy-rewrite/auto/members/<int:member_id>/driver-history",
        "/api/policy-rewrite/home/coverage-catalogue",
        "/api/policy-rewrite/home/parse-quote",
        "/api/accounts/<customer_code>/policy-rewrite/quote-options",
        "/api/accounts/<customer_code>/policy-rewrite/lines/<int:line_id>/coverage-form",
        "/api/policy-rewrite/quotes/<int:quote_id>/coverage-form",
        "/api/accounts/<customer_code>/policy-rewrite/quotes",
        "/api/accounts/<customer_code>/policy-rewrite/quotes/<int:quote_id>",
        "/api/accounts/<customer_code>/policy-rewrite/quotes/<int:quote_id>/withdraw",
        "/api/accounts/<customer_code>/policy-rewrite/quotes/<int:quote_id>/revisions",
        "/api/accounts/<customer_code>/policy-rewrite/quotes/<int:quote_id>/review",
        "/api/accounts/<customer_code>/policy-rewrite/quotes/<int:quote_id>/issue",
        "/api/accounts/<customer_code>/policy-rewrite/quotes/<int:quote_id>/finalize-financials",
        "/api/accounts/<customer_code>/policy-rewrite/quotes/<int:quote_id>/assets",
    }
    assert rules.isdisjoint(removed), f"Legacy Flask routes still registered: {rules & removed}"


def test_slice_b2_iam_permissions_enforced_across_quote_lifecycle(
    asgi_client, db, make_user, admin_headers,
):
    account, member, company, lob, agreement = _rewrite_auto_setup(db, make_user)
    base = f"/api/accounts/{account.customer_code}/policy-rewrite/quotes"
    payload = _quote_payload(member, company, lob, agreement, premium="1200.00")

    # Unauthenticated requests return 401
    assert asgi_client.get(base).status_code == 401
    assert asgi_client.post(base, json=payload).status_code == 401
    assert asgi_client.get("/api/policy-rewrite/home/coverage-catalogue").status_code == 401
    assert asgi_client.get("/api/policy-rewrite/auto/coverage-catalogue?effective_date=2026-07-01").status_code == 401

    # User with only clients.read cannot read/write quotes or catalogues
    _, no_policy_headers = _user_with_permissions(
        db, make_user, email="no-policy@example.test", permissions=["clients.read"], account=account,
    )
    assert asgi_client.get(base, headers=no_policy_headers).status_code == 403
    assert asgi_client.post(base, json=payload, headers=no_policy_headers).status_code == 403
    assert (
        asgi_client.get(
            "/api/policy-rewrite/home/coverage-catalogue",
            headers=no_policy_headers,
        ).status_code
        == 403
    )

    # Read-only policy user can list/read/quote-options, cannot create/update/review/issue
    _, read_only_headers = _user_with_permissions(
        db, make_user, email="read-only@example.test", permissions=["policies.read"], account=account,
    )
    assert asgi_client.get(base, headers=read_only_headers).status_code == 200
    assert (
        asgi_client.get(
            f"/api/accounts/{account.customer_code}/policy-rewrite/quote-options",
            params={"coverage_type": "auto", "start_date": "2026-12-01"},
            headers=read_only_headers,
        ).status_code
        == 200
    )
    assert asgi_client.post(base, json=payload, headers=read_only_headers).status_code == 403

    # Writer without policies.issue can create & review, cannot issue
    _, writer_headers = _user_with_permissions(
        db,
        make_user,
        email="writer-only@example.test",
        permissions=["policies.read", "policies.write"],
        account=account,
    )
    created = asgi_client.post(base, json=payload, headers=writer_headers)
    assert created.status_code == 201, created.json()
    quote = created.json()["data"]
    path = f"{base}/{quote['id']}"
    assert asgi_client.post(f"{path}/review", json={"version": quote["version"]}, headers=writer_headers).status_code == 200
    assert asgi_client.post(f"{path}/issue", json={"version": quote["version"]}, headers=writer_headers).status_code == 403

    # Issuer without policies.confirm_financials can issue with financials=None, cannot confirm
    _, issuer_headers = _user_with_permissions(
        db,
        make_user,
        email="issuer-only@example.test",
        permissions=["policies.read", "policies.write", "policies.issue"],
        account=account,
    )
    denied_confirm = asgi_client.post(
        f"{path}/issue",
        json={"version": quote["version"], "financials": {"statement_month": "2026-12"}},
        headers=issuer_headers,
    )
    assert denied_confirm.status_code == 403

    issued = asgi_client.post(
        f"{path}/issue",
        json={"version": quote["version"], "financials": None},
        headers=issuer_headers,
    )
    assert issued.status_code == 200, issued.json()
    issued_quote = issued.json()["data"]
    assert issued_quote["transaction"]["status"] == "pending"

    # Non-admin cannot correct assets or finalize financials without policies.confirm_financials
    assert (
        asgi_client.post(
            f"{path}/finalize-financials",
            json={"version": issued_quote["version"], "statement_month": "2026-12"},
            headers=issuer_headers,
        ).status_code
        == 403
    )
    assert (
        asgi_client.put(
            f"{path}/assets",
            json={"version": issued_quote["version"], "contract_data": payload["contract_data"]},
            headers=issuer_headers,
        ).status_code
        == 403
    )

    # Admin can finalize financials
    finalized = asgi_client.post(
        f"{path}/finalize-financials",
        json={"version": issued_quote["version"], "statement_month": "2026-12"},
        headers=admin_headers,
    )
    assert finalized.status_code == 200, finalized.json()
    assert finalized.json()["data"]["transaction"]["status"] == "confirmed"


def test_list_quotes_filters_coded_commercial_quotes_correctly(
    asgi_client, db, make_user, admin_headers,
):
    """Regression test: coverage_type=commercial must match coded commercial quotes
    even when LineOfBusiness.coverage_type is NULL (business_segment='commercial')."""
    account, member, company, auto_lob, auto_agreement = _rewrite_auto_setup(db, make_user)
    comm_lob = models.LineOfBusiness(
        name="Commercial General Liability",
        coverage_type=None,
        business_segment="commercial",
        is_active=True,
    )
    db.session.add(comm_lob)
    db.session.flush()
    comm_agreement = models.CommissionCompanyAgreement(
        insurance_company_id=company.id,
        line_of_business_id=comm_lob.id,
        transaction_types="NBS",
        commission_rate=Decimal("0.15"),
        effective_date=date(2020, 1, 1),
    )
    db.session.add(comm_agreement)
    db.session.commit()

    base = f"/api/accounts/{account.customer_code}/policy-rewrite/quotes"
    auto_res = asgi_client.post(
        base,
        json=_quote_payload(member, company, auto_lob, auto_agreement, policy_number="AUTO-1"),
        headers=admin_headers,
    )
    assert auto_res.status_code == 201, auto_res.json()

    comm_payload = {
        "contract_type": "commercial",
        "insurance_company_id": company.id,
        "line_of_business_id": comm_lob.id,
        "commission_agreement_id": comm_agreement.id,
        "start_date": "2026-12-01",
        "expiry_date": "2027-12-01",
        "named_insured_ids": [member.id],
        "contract_data": {"commercial_schema_version": 1},
        "policy_number": "COMM-1",
        "premium": "2500.00",
    }
    comm_res = asgi_client.post(base, json=comm_payload, headers=admin_headers)
    assert comm_res.status_code == 201, comm_res.json()
    comm_id = comm_res.json()["data"]["id"]

    listed = asgi_client.get(base, params={"coverage_type": "commercial"}, headers=admin_headers)
    assert listed.status_code == 200, listed.json()
    assert [row["id"] for row in listed.json()["data"]] == [comm_id]
    assert listed.json()["data"][0]["contract_type"] == "commercial"

