from datetime import datetime

import models
from tests.factories import make_account, make_member, make_policy, make_policy_event


def test_create_account(asgi_client, auth_headers):
    resp = asgi_client.post(
        "/api/accounts",
        headers=auth_headers,
        json={"customer_code": "123456", "name": "Smoke Test Account"},
    )
    assert resp.status_code == 201
    assert resp.json()["customer_code"] == "123456"


def test_create_account_missing_required_field(asgi_client, auth_headers):
    """Validation failure returns structured 422 {'error', 'details'} via FastAPI."""
    resp = asgi_client.post("/api/accounts", headers=auth_headers, json={"name": "No Code"})
    assert resp.status_code == 422
    assert resp.json()["error"] == "Validation failed"
    assert "customer_code" in resp.json()["details"]


def test_list_accounts(asgi_client, auth_headers, db):
    make_account(db, name="Alice")
    make_account(db, name="Bob")
    resp = asgi_client.get("/api/accounts", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    names = [a["name"] for a in data["data"]] if isinstance(data, dict) and "data" in data else [a["name"] for a in data]
    assert "Alice" in names and "Bob" in names


def test_update_account_version_conflict_returns_409(asgi_client, auth_headers, db):
    account = make_account(db, name="Original")
    # Simulate a stale client sending an outdated version number
    resp = asgi_client.put(
        f"/api/accounts/{account.customer_code}",
        headers=auth_headers,
        json={"name": "Changed", "version": account.version + 1},
    )
    assert resp.status_code == 409
    body = resp.json()
    assert body["error"] == "Version conflict"


def test_delete_account_soft_deletes(asgi_client, auth_headers, db):
    """ACCOUNTS_MODULE_AUDIT.md finding #1 — delete must deactivate, not hard-delete."""
    account = make_account(db, name="To Deactivate")
    code = account.customer_code

    resp = asgi_client.request(
        "DELETE",
        f"/api/accounts/{code}",
        headers=auth_headers,
        json={"version": account.version},
    )
    assert resp.status_code == 204

    # Row still exists in the DB, just marked inactive.
    db.session.expire_all()
    reloaded = db.session.get(models.Account, code)
    assert reloaded is not None
    assert reloaded.active is False

    # Excluded from the default (active-only) list...
    list_resp = asgi_client.get("/api/accounts", headers=auth_headers)
    codes = [a["customer_code"] for a in list_resp.json()["data"]]
    assert code not in codes

    # ...but still visible when inactive accounts are explicitly requested.
    list_inactive_resp = asgi_client.get("/api/accounts?filter[active]=false", headers=auth_headers)
    codes_inactive = [a["customer_code"] for a in list_inactive_resp.json()["data"]]
    assert code in codes_inactive


def test_delete_account_with_policy_succeeds(asgi_client, auth_headers, db):
    """Hard-delete used to raise an IntegrityError (no ondelete rule on
    Policy.client_customer_code) for any account with policies. Soft-delete
    has no such constraint, so this must now succeed."""
    account = make_account(db, name="Has A Policy")
    make_policy(db, account=account)

    resp = asgi_client.request(
        "DELETE",
        f"/api/accounts/{account.customer_code}",
        headers=auth_headers,
        json={"version": account.version},
    )
    assert resp.status_code == 204


def test_merge_accounts_moves_member_links(asgi_client, auth_headers, db):
    """ACCOUNTS_MODULE_AUDIT.md finding #2 — merge must re-point AccountMemberLink
    rows, not silently lose them when the source account is deleted."""
    target = make_account(db, name="Target Account")
    source = make_account(db, name="Source Account")
    target_code, source_code = target.customer_code, source.customer_code
    member = make_member(db, source, first_name="John", last_name="Smith", is_primary=True)

    link = models.AccountMemberLink.query.filter_by(member_id=member.id).first()
    link_id = link.id

    resp = asgi_client.post(
        f"/api/accounts/{target_code}/merge/{source_code}",
        headers=auth_headers,
        json={"target_version": target.version, "source_version": source.version},
    )
    assert resp.status_code == 200

    db.session.expire_all()
    moved_link = db.session.get(models.AccountMemberLink, link_id)
    assert moved_link is not None
    assert moved_link.customer_code == target_code
    assert db.session.get(models.Account, source_code) is None


def test_merge_accounts_dry_run_reports_member_links(asgi_client, auth_headers, db):
    target = make_account(db, name="Target Account")
    source = make_account(db, name="Source Account")
    make_member(db, source, first_name="Jane", last_name="Roe")

    resp = asgi_client.post(
        f"/api/accounts/{target.customer_code}/merge/{source.customer_code}?dry_run=true",
        headers=auth_headers,
    )
    assert resp.status_code == 200
    preview = resp.json()["preview"]
    assert preview["member_links_count"] == 1
    assert preview["member_links_moved_count"] == 1
    assert db.session.get(models.Account, source.customer_code) is not None  # not executed


def test_generate_customer_code_unique_and_six_digits(asgi_client, auth_headers, db):
    """ACCOUNTS_MODULE_AUDIT.md finding #7 — route now delegates to Account.generate_customer_code()."""
    resp = asgi_client.get("/api/accounts/generate-code", headers=auth_headers)
    assert resp.status_code == 200
    code = resp.json()["data"]["customer_code"]
    assert len(code) == 6 and code.isdigit()
    assert db.session.get(models.Account, code) is None


def test_financials_attributes_non_nbs_rwl_commission_to_origin_term(asgi_client, auth_headers, db):
    """ACCOUNTS_MODULE_AUDIT.md finding #6 — a PCH (endorsement) event on a
    renewal-term policy must count toward renewal_commission, not be dropped
    from both new_biz/renewal buckets while still inflating total_commission."""
    account = make_account(db, name="Has Endorsement")
    renewal_policy = make_policy(
        db, account=account, term_type="RWL", is_renewal=True, issued_at=datetime(2026, 1, 1),
    )
    make_policy_event(
        db, renewal_policy,
        transaction_type="PCH", actual_commission=50,
        transaction_date=renewal_policy.start_date,
    )

    resp = asgi_client.get(f"/api/accounts/{account.customer_code}/financials", headers=auth_headers)
    assert resp.status_code == 200
    yearly = resp.json()["data"]["yearly_summary"]
    assert len(yearly) == 1
    assert yearly[0]["renewal_commission"] == 50.0
    assert yearly[0]["new_biz_commission"] == 0.0
    assert yearly[0]["total_commission"] == 50.0
