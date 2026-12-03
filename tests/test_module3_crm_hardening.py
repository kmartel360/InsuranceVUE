"""Module 3 CRM security and business-logic regression suite (M3-01 .. M3-13)."""

from __future__ import annotations

from datetime import date, timedelta

import models
from tests.auth_support import established_session_headers
from tests.factories import (
    make_account,
    make_branch,
    make_brokerage,
    make_member,
    make_rewrite_quote,
)


def _grant_role(db, user, slug: str, perm_keys: list[str]) -> None:
    role = models.Role(name=slug, description=slug.title(), permissions=list(perm_keys))
    db.session.add(role)
    db.session.flush()
    user.roles = [role]
    db.session.commit()


def test_cross_brokerage_member_id_linking_and_shared_edit_blocked(asgi_client, db, make_user):
    """M3-01: Non-admin broker cannot link foreign member_id or edit member shared out of scope."""
    brok_a = make_brokerage(db, name="Brokerage A")
    brok_b = make_brokerage(db, name="Brokerage B")
    branch_a = make_branch(db, brokerage=brok_a)
    branch_b = make_branch(db, brokerage=brok_b)

    user_a = make_user(
        email="m3_a@example.test", username="m3_a", branch_id=branch_a.id, brokerage_id=brok_a.id
    )
    headers_a = established_session_headers(user_a)

    acct_a = make_account(db, brokerage_id=brok_a.id, branch_id=branch_a.id, writing_user_id=user_a.id)
    acct_b = make_account(db, brokerage_id=brok_b.id, branch_id=branch_b.id)
    foreign_member = make_member(db, acct_b, first_name="Foreign", last_name="Person")

    # 1. Linking existing foreign member_id onto own account fails with 404
    resp = asgi_client.post(
        f"/api/accounts/{acct_a.customer_code}/members",
        headers=headers_a,
        json={"member_id": foreign_member.id, "member_type": "insured", "account_version": acct_a.version},
    )
    assert resp.status_code == 404

    # 2. Linking existing foreign member_id during account creation fails (404/422)
    resp_create = asgi_client.post(
        "/api/accounts",
        headers=headers_a,
        json={
            "name": "New Acct",
            "customer_type": "personal",
            "brokerage_id": brok_a.id,
            "branch_id": branch_a.id,
            "writing_user_id": user_a.id,
            "members": [{"member_id": foreign_member.id, "member_type": "insured", "is_primary": True}],
        },
    )
    assert resp_create.status_code in (404, 422)

    # 3. Shared member linked to both Brokerage A and Brokerage B cannot be globally mutated by user A
    shared_member = make_member(db, acct_a, first_name="Shared", last_name="Person")
    db.session.add(
        models.AccountMemberLink(
            customer_code=acct_b.customer_code,
            member_id=shared_member.id,
            member_type="insured",
            is_primary=False,
        )
    )
    db.session.commit()

    # Read still works because user A has at least one visible link
    assert asgi_client.get(f"/api/members/{shared_member.id}", headers=headers_a).status_code == 200
    # Global mutation fails (403/404) because user A does not have access to all linked accounts
    resp_edit = asgi_client.put(
        f"/api/members/{shared_member.id}",
        headers=headers_a,
        json={"first_name": "Hijacked", "version": shared_member.version},
    )
    assert resp_edit.status_code in (403, 404)


def test_driver_only_members_fail_closed_and_rewrite_delete_guard(asgi_client, db, make_user, auth_headers):
    """M3-02: Orphan/driver-only members are hidden across tenants and protected from delete."""
    brok_a = make_brokerage(db, name="Driver Brok A")
    brok_b = make_brokerage(db, name="Driver Brok B")
    branch_a = make_branch(db, brokerage=brok_a)
    branch_b = make_branch(db, brokerage=brok_b)

    user_a = make_user(
        email="m3_a@example.test", username="m3_a", branch_id=branch_a.id, brokerage_id=brok_a.id
    )
    user_b = make_user(
        email="m3_b@example.test", username="m3_b", branch_id=branch_b.id, brokerage_id=brok_b.id
    )
    headers_a = established_session_headers(user_a)

    acct_b = make_account(db, brokerage_id=brok_b.id, branch_id=branch_b.id, writing_user_id=user_b.id)
    driver_only = make_member(db, acct_b, customer_code=None, first_name="DriverOnly", last_name="Beta")
    orphan = make_member(db, acct_b, customer_code=None, first_name="Orphan", last_name="Hidden")

    quote_b = make_rewrite_quote(
        db,
        acct_b,
        user_b,
        contract_data={"drivers": [{"member_id": driver_only.id, "name": "DriverOnly Beta"}]},
    )
    db.session.commit()

    # Non-admin in Brokerage A cannot view foreign driver-only or orphan members
    assert asgi_client.get(f"/api/members/{driver_only.id}", headers=headers_a).status_code == 404
    assert asgi_client.get(f"/api/members/{orphan.id}", headers=headers_a).status_code == 404

    # Deleting a member referenced as a driver on a rewrite quote is blocked (400)
    resp_del = asgi_client.request(
        "DELETE",
        f"/api/members/{driver_only.id}",
        headers=auth_headers,
        json={"version": driver_only.version},
    )
    assert resp_del.status_code == 400
    assert resp_del.json()["driver_count"] >= 1
    assert db.session.get(models.PolicyRewriteQuote, quote_b.id) is not None


def test_activity_cross_brokerage_references_and_system_source_guard(asgi_client, db, make_user, auth_headers):
    """M3-03 & M3-13: Activity references are scoped and system activities are admin-protected."""
    brok_a = make_brokerage(db, name="Act Brok A")
    brok_b = make_brokerage(db, name="Act Brok B")
    branch_a = make_branch(db, brokerage=brok_a)
    branch_b = make_branch(db, brokerage=brok_b)

    user_a = make_user(
        email="m3_a@example.test", username="m3_a", branch_id=branch_a.id, brokerage_id=brok_a.id
    )
    user_b = make_user(
        email="m3_b@example.test", username="m3_b", branch_id=branch_b.id, brokerage_id=brok_b.id
    )
    _grant_role(db, user_a, "act_broker_a", [
        "clients.read", "clients.write", "activities.read", "activities.write", "activities.delete",
    ])
    headers_a = established_session_headers(user_a)

    acct_a = make_account(db, brokerage_id=brok_a.id, branch_id=branch_a.id, writing_user_id=user_a.id)
    acct_b = make_account(db, brokerage_id=brok_b.id, branch_id=branch_b.id, writing_user_id=user_b.id)
    quote_b = make_rewrite_quote(db, acct_b, user_b)

    cat = models.DocumentCategory(name="Act Cat")
    db.session.add(cat)
    db.session.flush()
    doc_b = models.Document(
        client_customer_code=acct_b.customer_code,
        document_category_id=cat.id,
        filename="secret.pdf",
        stored_filename="secret.pdf",
        file_path="/tmp/secret.pdf",
    )
    db.session.add(doc_b)
    db.session.commit()

    # Cross-brokerage related_policy_id rejected
    assert asgi_client.post(
        "/api/activities",
        headers=headers_a,
        json={
            "client_customer_code": acct_a.customer_code,
            "activity_type": "manual",
            "title": "Bad Policy",
            "related_policy_id": quote_b.id,
        },
    ).status_code == 404

    # Cross-brokerage related_document_id rejected
    assert asgi_client.post(
        "/api/activities",
        headers=headers_a,
        json={
            "client_customer_code": acct_a.customer_code,
            "activity_type": "manual",
            "title": "Bad Doc",
            "related_document_id": doc_b.id,
        },
    ).status_code == 404

    # Cross-brokerage assigned_to_user_id rejected
    assert asgi_client.post(
        "/api/activities",
        headers=headers_a,
        json={
            "client_customer_code": acct_a.customer_code,
            "activity_type": "manual",
            "title": "Bad Assignee",
            "assigned_to_user_id": user_b.id,
        },
    ).status_code == 404

    # Non-admin trying to create source='system' is coerced to 'manual'
    resp_create = asgi_client.post(
        "/api/activities",
        headers=headers_a,
        json={
            "client_customer_code": acct_a.customer_code,
            "activity_type": "manual",
            "title": "Spoofed System",
            "source": "system",
        },
    )
    assert resp_create.status_code == 201
    body_create = resp_create.json()
    assert (body_create.get("data") or body_create)["source"] == "manual"

    # System activity created directly in DB cannot have its title edited or be deleted by non-admin
    sys_act = models.ClientActivity(
        client_customer_code=acct_a.customer_code,
        activity_type="policy_renewal",
        title="System Renewal",
        source="system",
        status="open",
        assigned_to_user_id=user_a.id,
    )
    db.session.add(sys_act)
    db.session.commit()

    assert asgi_client.put(
        f"/api/activities/{sys_act.id}",
        headers=headers_a,
        json={"title": "Tampered"},
    ).status_code == 403
    assert asgi_client.delete(f"/api/activities/{sys_act.id}", headers=headers_a).status_code == 403
    # Closing a system activity is still allowed for the broker
    assert asgi_client.put(
        f"/api/activities/{sys_act.id}",
        headers=headers_a,
        json={"status": "closed"},
    ).status_code == 200
    # Admin can still delete system activity
    admin = make_user(email="act_admin@example.test", username="act_admin", is_admin=True)
    assert asgi_client.delete(
        f"/api/activities/{sys_act.id}", headers=established_session_headers(admin)
    ).status_code == 204


def test_account_merge_and_change_code_certificates_and_guards(
    asgi_client, db, test_user, auth_headers, make_user
):
    """M3-04 & M3-12: Certificates survive merge/change-code; cross-brokerage, test mix, missing token blocked."""
    brok_a = make_brokerage(db, name="Merge Brok A")
    brok_b = make_brokerage(db, name="Merge Brok B")
    branch_a = make_branch(db, brokerage=brok_a)
    branch_b = make_branch(db, brokerage=brok_b)

    acct_a1 = make_account(db, brokerage_id=brok_a.id, branch_id=branch_a.id)
    acct_a2 = make_account(db, brokerage_id=brok_a.id, branch_id=branch_a.id)
    acct_b = make_account(db, brokerage_id=brok_b.id, branch_id=branch_b.id)
    acct_test = make_account(db, brokerage_id=brok_a.id, branch_id=branch_a.id, is_test_data=True)

    # Cross-brokerage merge blocked (400)
    assert asgi_client.post(
        f"/api/accounts/{acct_a1.customer_code}/merge/{acct_b.customer_code}",
        headers=auth_headers,
        json={"dry_run": True},
    ).status_code == 400

    # Prod + test merge blocked (400)
    assert asgi_client.post(
        f"/api/accounts/{acct_a1.customer_code}/merge/{acct_test.customer_code}",
        headers=auth_headers,
        json={"dry_run": True},
    ).status_code == 400

    # Missing preview_token rejected (400)
    assert asgi_client.post(
        f"/api/accounts/{acct_a1.customer_code}/merge/{acct_a2.customer_code}",
        headers=auth_headers,
        json={"target_version": acct_a1.version, "source_version": acct_a2.version},
    ).status_code == 400

    # Certificate on acct_a2 survives merge into acct_a1
    quote = make_rewrite_quote(db, acct_a2, test_user)
    cert = models.PolicyRewriteCertificate(
        quote_id=quote.id,
        client_customer_code=acct_a2.customer_code,
    )
    db.session.add(cert)
    db.session.commit()
    cert_id = cert.id

    preview = asgi_client.post(
        f"/api/accounts/{acct_a1.customer_code}/merge/{acct_a2.customer_code}",
        headers=auth_headers,
        json={"dry_run": True},
    )
    assert preview.status_code == 200
    token = preview.json()["preview"]["preview_token"]

    resp_merge = asgi_client.post(
        f"/api/accounts/{acct_a1.customer_code}/merge/{acct_a2.customer_code}",
        headers=auth_headers,
        json={"target_version": acct_a1.version, "source_version": acct_a2.version, "preview_token": token},
    )
    assert resp_merge.status_code == 200, resp_merge.json()
    db.session.expire_all()
    assert db.session.get(models.PolicyRewriteCertificate, cert_id).client_customer_code == acct_a1.customer_code

    # Certificate also survives change-code on acct_a1 (admin-only)
    acct_a1 = db.session.get(models.Account, acct_a1.customer_code)
    assert asgi_client.post(
        f"/api/accounts/{acct_a1.customer_code}/change-code",
        headers=auth_headers,
        json={"new_customer_code": "987654", "version": acct_a1.version},
    ).status_code == 403

    admin = make_user(email="m3_admin@example.test", username="m3_admin", is_admin=True)
    admin_hdrs = established_session_headers(admin)
    resp_code = asgi_client.post(
        f"/api/accounts/{acct_a1.customer_code}/change-code",
        headers=admin_hdrs,
        json={"new_customer_code": "987654", "version": acct_a1.version},
    )
    assert resp_code.status_code == 200, resp_code.json()
    db.session.expire_all()
    assert db.session.get(models.PolicyRewriteCertificate, cert_id).client_customer_code == "987654"


def test_member_merge_repoints_rewrite_quote_refs_and_preserves_primary(asgi_client, db, test_user, auth_headers):
    """M3-05: Member merge repoints PolicyRewriteQuote named_insureds & drivers and preserves is_primary."""
    acct = make_account(db)
    survivor = make_member(db, acct, first_name="Surv", last_name="One", is_primary=False)
    duplicate = make_member(db, acct, first_name="Dup", last_name="Two", is_primary=True)
    quote = make_rewrite_quote(
        db,
        acct,
        test_user,
        named_insureds=[{"member_id": duplicate.id, "role": "primary"}],
        contract_data={"drivers": [{"member_id": duplicate.id, "name": "Dup Two"}]},
    )
    db.session.commit()
    quote_id, survivor_id, duplicate_id = quote.id, survivor.id, duplicate.id

    preview = asgi_client.get(f"/api/members/{survivor_id}/merge-preview/{duplicate_id}", headers=auth_headers)
    assert preview.status_code == 200
    token = preview.json()["data"]["preview_token"]

    resp = asgi_client.post(
        f"/api/members/{survivor_id}/merge",
        headers=auth_headers,
        json={
            "duplicate_id": duplicate_id,
            "survivor_version": survivor.version,
            "duplicate_version": duplicate.version,
            "preview_token": token,
        },
    )
    assert resp.status_code == 200, resp.json()
    db.session.expire_all()

    reloaded_quote = db.session.get(models.PolicyRewriteQuote, quote_id)
    assert reloaded_quote.named_insureds[0]["member_id"] == survivor_id
    assert reloaded_quote.contract_data["drivers"][0]["member_id"] == survivor_id
    active_link = models.AccountMemberLink.query.filter_by(
        customer_code=acct.customer_code, member_id=survivor_id, end_date=None
    ).one()
    assert active_link.is_primary is True


def test_account_update_blocks_identity_tampering_active_and_ownership(asgi_client, db, make_user):
    """M3-06 & M3-08: Account update ignores code/is_prospect, gates active and ownership."""
    brok = make_brokerage(db, name="Gate Brok")
    branch = make_branch(db, brokerage=brok)
    user = make_user(email="gate_u1@example.test", username="gate_u1", branch_id=branch.id, brokerage_id=brok.id)
    other = make_user(email="gate_u2@example.test", username="gate_u2", branch_id=branch.id, brokerage_id=brok.id)
    _grant_role(db, user, "basic_client_editor", ["clients.read", "clients.write"])
    headers = established_session_headers(user)

    acct = make_account(db, brokerage_id=brok.id, branch_id=branch.id, writing_user_id=user.id, active=True)
    orig_code = acct.customer_code

    # Toggling active without clients.delete is rejected (403)
    assert asgi_client.put(
        f"/api/accounts/{orig_code}",
        headers=headers,
        json={"version": acct.version, "active": False},
    ).status_code == 403

    # Reassigning writing_user_id without clients.assign_owner is rejected (403)
    assert asgi_client.put(
        f"/api/accounts/{orig_code}",
        headers=headers,
        json={"version": acct.version, "writing_user_id": other.id},
    ).status_code == 403

    # Attempting to overwrite customer_code or flip client to prospect is ignored
    resp = asgi_client.put(
        f"/api/accounts/{orig_code}",
        headers=headers,
        json={"version": acct.version, "notes": "Safe edit", "customer_code": "999999", "is_prospect": True},
    )
    assert resp.status_code == 200
    db.session.expire_all()
    reloaded = db.session.get(models.Account, orig_code)
    assert reloaded is not None
    assert reloaded.is_prospect is False
    assert reloaded.notes == "Safe edit"


def test_casl_do_not_solicit_hard_blocks_emails(asgi_client, db, test_user, auth_headers):
    """M3-11: CASL do_not_solicit hard-blocks prospect email logging and template sending."""
    prospect = make_account(
        db,
        is_prospect=True,
        lifecycle_status="quoted",
        do_not_solicit=True,
        emails=[{"type": "primary", "email": "optout@example.test"}],
    )
    quote = make_rewrite_quote(db, prospect, test_user)
    db.session.commit()

    resp_log = asgi_client.post(
        f"/api/prospects/{prospect.customer_code}/log-email",
        headers=auth_headers,
        json={
            "version": prospect.version,
            "quote_id": quote.id,
            "quote_version": quote.version,
            "subject": "Follow-up",
            "schedule_follow_up": True,
        },
    )
    assert resp_log.status_code == 403

    resp_send = asgi_client.post(
        "/api/email-templates/send",
        headers=auth_headers,
        json={
            "to_email": "optout@example.test",
            "subject": "Promo",
            "body": "Hello",
            "customer_code": prospect.customer_code,
        },
    )
    assert resp_send.status_code == 403

    resp_eml = asgi_client.post(
        "/api/email-templates/export-eml",
        headers=auth_headers,
        json={
            "to_email": "optout@example.test",
            "subject": "Promo",
            "body": "Hello",
            "customer_code": prospect.customer_code,
        },
    )
    assert resp_eml.status_code == 403

    resp_ext = asgi_client.post(
        "/api/email-templates/log-external",
        headers=auth_headers,
        json={
            "delivery_method": "mailto",
            "to_email": "optout@example.test",
            "subject": "Promo",
            "body": "Hello",
            "customer_code": prospect.customer_code,
        },
    )
    assert resp_ext.status_code == 403


def test_prospect_import_quote_enforces_clients_write_and_protects_live_client(
    asgi_client, db, make_user, test_user, auth_headers
):
    """M3-09: import-quote requires clients.write, protects live client primary, marks prospect quoted."""
    from decimal import Decimal

    brok = make_brokerage(db, name="Intake Brok")
    branch = make_branch(db, brokerage=brok)
    test_user.brokerage_id = brok.id
    test_user.branch_id = branch.id
    policy_only = make_user(
        email="policy_only@example.test", username="policy_only", branch_id=branch.id, brokerage_id=brok.id
    )
    _grant_role(db, policy_only, "policy_only_role", ["clients.read", "policies.read", "policies.write"])
    headers_policy_only = established_session_headers(policy_only)

    insurer = models.InsuranceCompany(name="Intake Insurer")
    lob = models.LineOfBusiness(name="Home Intake", business_segment="personal", coverage_type="home")
    db.session.add_all([insurer, lob])
    db.session.flush()
    company_ag = models.CommissionCompanyAgreement(
        insurance_company_id=insurer.id,
        line_of_business_id=lob.id,
        transaction_types="NBS,RWL",
        commission_rate=Decimal("0.15"),
        effective_date=date(2020, 1, 1),
    )
    db.session.add_all([
        company_ag,
        models.BrokerageBranchAgreement(
            brokerage_id=brok.id, branch_id=branch.id, transaction_type="NBS", brokerage_percentage=Decimal("10")
        ),
        models.UserCommissionAgreement(
            branch_id=branch.id, user_id=test_user.id, transaction_type="NBS", user_percentage=Decimal("60")
        ),
    ])
    db.session.commit()

    payload_base = {
        "account_name": "Intake Prospect",
        "coverage_type": "home",
        "named_insured_key": "p1",
        "driver_member_keys": [],
        "members": [
            {
                "key": "p1",
                "first_name": "Imported",
                "last_name": "Applicant",
                "phones": [],
                "emails": [],
                "addresses": [],
            }
        ],
        "quote": {
            "insurance_company_id": insurer.id,
            "line_of_business_id": lob.id,
            "commission_agreement_id": company_ag.id,
            "start_date": (date.today() + timedelta(days=30)).isoformat(),
            "expiry_date": (date.today() + timedelta(days=395)).isoformat(),
            "premium": "1200.00",
            "contract_data": {
                "schema_version": 2,
                "locations": [
                    {
                        "location_id": "loc-1",
                        "policy_type": "homeowner",
                        "property": {},
                    }
                ],
            },
        },
    }

    # Missing clients.write returns 403
    resp_forbidden = asgi_client.post(
        "/api/policy-rewrite/prospects/import-quote",
        headers=headers_policy_only,
        json=payload_base,
    )
    assert resp_forbidden.status_code == 403

    # Importing against an existing active client must NOT demote/overwrite its primary insured
    live_client = make_account(
        db, brokerage_id=brok.id, branch_id=branch.id, writing_user_id=test_user.id, is_prospect=False
    )
    primary = make_member(db, live_client, first_name="Original", last_name="Insured", is_primary=True)
    resp_live = asgi_client.post(
        "/api/policy-rewrite/prospects/import-quote",
        headers=auth_headers,
        json={**payload_base, "existing_customer_code": live_client.customer_code},
    )
    assert resp_live.status_code == 201, resp_live.json()
    db.session.expire_all()
    primary_link = models.AccountMemberLink.query.filter_by(
        customer_code=live_client.customer_code, member_id=primary.id, end_date=None
    ).one()
    assert primary_link.is_primary is True

    # Importing a brand new prospect sets lifecycle_status='quoted'
    resp_new = asgi_client.post(
        "/api/policy-rewrite/prospects/import-quote",
        headers=auth_headers,
        json=payload_base,
    )
    assert resp_new.status_code == 201, resp_new.json()
    new_data = resp_new.json()["data"]
    created_code = new_data.get("customer_code") or new_data["quote"]["client_customer_code"]
    db.session.expire_all()
    assert db.session.get(models.Account, created_code).lifecycle_status == "quoted"


def test_query_filters_invalid_types_return_422_and_escape_like_wildcards(asgi_client, db, auth_headers):
    """M3-13: Malformed filter[...] returns 422 and LIKE wildcards in search are escaped."""
    make_account(db, name="1000 Dollar Corp")
    make_account(db, name="100% Real Coverage")

    # Malformed boolean/date filters must return 422, not 500
    assert asgi_client.get("/api/accounts?filter[active_eq]=notabool", headers=auth_headers).status_code == 422
    assert asgi_client.get("/api/activities?filter[follow_up_date_gte]=notadate", headers=auth_headers).status_code == 422

    # Searching '100%' must only match the literal '%' account, not '1000 Dollar Corp'
    resp = asgi_client.get("/api/accounts/search?q=100%25", headers=auth_headers)
    assert resp.status_code == 200
    payload = resp.json()
    rows = payload["data"] if isinstance(payload, dict) else payload
    names = [row["name"] for row in rows]
    assert "100% Real Coverage" in names
    assert "1000 Dollar Corp" not in names


def test_prospect_update_requires_version_and_blocks_lost_or_inactive_convert(asgi_client, db, auth_headers):
    """M3-11: Prospect PUT requires version; lost/inactive prospects cannot be converted."""
    lost_p = make_account(db, is_prospect=True, lifecycle_status="lost", active=True)
    inactive_p = make_account(db, is_prospect=True, lifecycle_status="new", active=False)

    # Missing version -> 422
    assert asgi_client.put(
        f"/api/prospects/{lost_p.customer_code}",
        headers=auth_headers,
        json={"notes": "No version"},
    ).status_code == 422

    # Converting a 'lost' prospect -> 409
    assert asgi_client.post(
        f"/api/prospects/{lost_p.customer_code}/convert",
        headers=auth_headers,
        json={"version": lost_p.version},
    ).status_code == 409

    # Converting an inactive prospect -> 409
    assert asgi_client.post(
        f"/api/prospects/{inactive_p.customer_code}/convert",
        headers=auth_headers,
        json={"version": inactive_p.version},
    ).status_code == 409
