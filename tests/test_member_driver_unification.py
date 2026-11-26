"""Regression tests for design_docs/members/MEMBER_DRIVER_UNIFICATION_PLAN.md
(Phase 4): AutoDriver now always resolves to a real AccountMember via
member_id, member hard-delete is blocked while any driver history exists, and
merging members re-points AutoDriver rows correctly.
"""
from datetime import date

import models
from tests.factories import make_account, make_member, make_policy


def make_auto_policy(db, **overrides):
    account = overrides.pop("account", None) or make_account(db)
    defaults = dict(
        policy_number=f"AUTO-{account.customer_code}",
        insured_name="Test Insured",
        start_date=date(2026, 1, 1),
        expiry_date=date(2027, 1, 1),
        policy_status="active",
        client_customer_code=account.customer_code,
    )
    defaults.update(overrides)
    ap = models.AutoPolicy(**defaults)
    db.session.add(ap)
    db.session.commit()
    return ap


def make_driver(db, auto_policy, member, **overrides):
    defaults = dict(
        auto_policy_id=auto_policy.id,
        member_id=member.id,
        first_name=member.first_name,
        last_name=member.last_name,
        added_date=date(2026, 1, 1),
    )
    defaults.update(overrides)
    d = models.AutoDriver(**defaults)
    db.session.add(d)
    db.session.commit()
    return d


def test_delete_member_blocked_with_driver_history(asgi_client, auth_headers, db):
    account = make_account(db)
    member = make_member(db, account)
    auto_policy = make_auto_policy(db, account=account)
    make_driver(db, auto_policy, member)

    resp = asgi_client.request(
        "DELETE",
        f"/api/members/{member.id}",
        headers=auth_headers,
        json={"version": member.version},
    )
    assert resp.status_code == 400
    body = resp.json()
    assert body["success"] is False
    assert body["driver_count"] == 1


def test_delete_member_succeeds_with_no_history(asgi_client, auth_headers, db):
    account = make_account(db)
    member = make_member(db, account, customer_code=None)
    member_id = member.id

    resp = asgi_client.request(
        "DELETE",
        f"/api/members/{member_id}",
        headers=auth_headers,
        json={"version": member.version},
    )
    assert resp.status_code == 204
    db.session.expire_all()
    assert db.session.get(models.AccountMember, member_id) is None


def test_merge_member_repoints_auto_driver(asgi_client, auth_headers, db):
    account = make_account(db)
    survivor = make_member(db, account, first_name="Keep", last_name="Me")
    duplicate = make_member(db, account, first_name="Dup", last_name="licate", customer_code=None)
    auto_policy = make_auto_policy(db, account=account)
    driver = make_driver(db, auto_policy, duplicate)
    survivor_id, duplicate_id, driver_id = survivor.id, duplicate.id, driver.id

    resp = asgi_client.post(
        f"/api/members/{survivor_id}/merge",
        headers=auth_headers,
        json={
            "duplicate_id": duplicate_id,
            "survivor_version": survivor.version,
            "duplicate_version": duplicate.version,
        },
    )
    assert resp.status_code == 200
    db.session.expire_all()
    assert db.session.get(models.AutoDriver, driver_id).member_id == survivor_id
    assert db.session.get(models.AccountMember, duplicate_id) is None


def test_driver_drift_detects_disagreeing_identity_fields(client, auth_headers, db):
    account = make_account(db)
    member = make_member(db, account)
    policy_a = make_auto_policy(db, account=account)
    policy_b = make_auto_policy(db, account=account, policy_number="AUTO-OTHER")
    driver_a = make_driver(db, policy_a, member, licence_number="A111")
    make_driver(db, policy_b, member, licence_number="B222")

    resp = client.get(
        f"/api/auto-policy/members/{member.id}/driver-drift",
        headers=auth_headers,
        query_string={"exclude_id": driver_a.id},
    )
    assert resp.status_code == 200
    drift = resp.get_json()["data"]
    assert len(drift) == 1
    assert drift[0]["diffs"]["licence_number"] == {"this": "A111", "other": "B222"}


def test_driver_drift_ignores_non_identity_fields(client, auth_headers, db):
    """Claims/convictions/lapses aren't in DRIVER_FIELD_LABELS, so differing
    only on those should NOT be reported as drift."""
    account = make_account(db)
    member = make_member(db, account)
    policy_a = make_auto_policy(db, account=account)
    policy_b = make_auto_policy(db, account=account, policy_number="AUTO-OTHER2")
    driver_a = make_driver(db, policy_a, member, claims=[{"id": "1", "at_fault": True}])
    make_driver(db, policy_b, member, claims=[])

    resp = client.get(
        f"/api/auto-policy/members/{member.id}/driver-drift",
        headers=auth_headers,
        query_string={"exclude_id": driver_a.id},
    )
    assert resp.status_code == 200
    assert resp.get_json()["data"] == []
