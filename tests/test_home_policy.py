"""
Home Policy module — RBAC branch scoping + optimistic locking + status/field
lock mirrors Auto Policy's audit findings (see
design_docs/home_policy/HOME_POLICY_MODULE_AUDIT.md), except here these
protections were already baked in when the module was built rather than
needing to be retrofitted — this suite exists to lock that behaviour in with
regression coverage, matching tests/test_auto_policy.py's shape.

- HomePolicy carries its own `branch_id` (set from the writing agent's branch
  at creation — see app/api/home_policy/home_policies.py:_resolve_branch_id),
  scoped via app/api/utils.py:apply_home_policy_visibility / home_policy_in_scope.
- HomePolicy mixes in VersionedMixin for optimistic locking on
  PUT /api/home-policy/<id>.
- Once bound (policy_status != 'quote'), financial/status fields are locked on
  the HomePolicy and must go through the linked PolicyTerm's lifecycle actions
  instead — which mirror status changes back onto the HomePolicy via
  PolicyEventHandler._sync_home_policy_status.
"""
from datetime import datetime

from tests.factories import make_home_policy, make_branch, make_brokerage, make_policy, make_policy_event

from app.auth import generate_token
from app.extensions import db as _db
import models


def _headers_for(app, user):
    with app.app_context():
        token = generate_token(models.User.query.get(user.id))
        _db.session.remove()
    return {"Authorization": f"Bearer {token}"}


def test_list_and_get_scoped_by_own_branch_id(app, make_user, db):
    brokerage = make_brokerage(db)
    branch_a = make_branch(db, brokerage=brokerage)
    branch_b = make_branch(db, brokerage=brokerage)

    agent = make_user(email="home-agent@example.com", user_level="agent", branch_id=branch_a.id)
    headers = _headers_for(app, agent)

    policy_a = make_home_policy(db, policy_number="HOME-A", branch_id=branch_a.id)
    policy_b = make_home_policy(db, policy_number="HOME-B", branch_id=branch_b.id)

    client = app.test_client()
    resp = client.get("/api/home-policy/", headers=headers)
    assert resp.status_code == 200
    numbers = {p["policy_number"] for p in resp.get_json()["data"]}
    assert "HOME-A" in numbers
    assert "HOME-B" not in numbers

    assert client.get(f"/api/home-policy/{policy_a.id}", headers=headers).status_code == 200
    assert client.get(f"/api/home-policy/{policy_b.id}", headers=headers).status_code == 404


def test_admin_sees_all_branches(app, make_user, db):
    brokerage = make_brokerage(db)
    branch_a = make_branch(db, brokerage=brokerage)
    branch_b = make_branch(db, brokerage=brokerage)

    admin = make_user(email="home-admin@example.com", is_admin=True)
    headers = _headers_for(app, admin)

    policy_a = make_home_policy(db, policy_number="HOME-A2", branch_id=branch_a.id)
    policy_b = make_home_policy(db, policy_number="HOME-B2", branch_id=branch_b.id)

    client = app.test_client()
    assert client.get(f"/api/home-policy/{policy_a.id}", headers=headers).status_code == 200
    assert client.get(f"/api/home-policy/{policy_b.id}", headers=headers).status_code == 200


def test_unassigned_user_sees_no_home_policies(app, make_user, db):
    make_home_policy(db, policy_number="HOME-X")

    unassigned = make_user(email="home-unassigned@example.com")
    headers = _headers_for(app, unassigned)

    client = app.test_client()
    resp = client.get("/api/home-policy/", headers=headers)
    assert resp.status_code == 200
    assert resp.get_json()["data"] == []


def test_create_home_policy_stamps_branch_id_from_current_user(app, make_user, db):
    branch = make_branch(db)
    agent = make_user(email="home-creator@example.com", user_level="agent", branch_id=branch.id)
    headers = _headers_for(app, agent)

    client = app.test_client()
    resp = client.post("/api/home-policy/", headers=headers, json={
        "policy_number": "HOME-NEW",
        "insured_name": "New Insured",
        "start_date": "2026-01-01",
    })
    assert resp.status_code == 201
    new_id = resp.get_json()["data"]["id"]

    with app.app_context():
        created = models.HomePolicy.query.get(new_id)
        assert created.branch_id == branch.id


def test_update_home_policy_version_conflict_returns_409(app, make_user, db):
    admin = make_user(email="home-version@example.com", is_admin=True)
    headers = _headers_for(app, admin)
    policy = make_home_policy(db, policy_number="HOME-VER")

    client = app.test_client()
    resp = client.put(f"/api/home-policy/{policy.id}", headers=headers, json={
        "notes": "stale update",
        "version": policy.version - 1 if policy.version > 1 else 0,
    })
    assert resp.status_code == 409
    body = resp.get_json()
    assert body["error"] == "Version conflict"
    assert body["current_version"] == policy.version


def test_update_home_policy_valid_version_succeeds_and_increments(app, make_user, db):
    admin = make_user(email="home-version-ok@example.com", is_admin=True)
    headers = _headers_for(app, admin)
    policy = make_home_policy(db, policy_number="HOME-VER-OK")
    original_version = policy.version

    client = app.test_client()
    resp = client.put(f"/api/home-policy/{policy.id}", headers=headers, json={
        "notes": "fresh update",
        "version": original_version,
    })
    assert resp.status_code == 200

    with app.app_context():
        updated = models.HomePolicy.query.get(policy.id)
        assert updated.notes == "fresh update"
        assert updated.version == original_version + 1


def test_update_home_policy_rejects_invalid_status(app, make_user, db):
    admin = make_user(email="home-badstatus@example.com", is_admin=True)
    headers = _headers_for(app, admin)
    policy = make_home_policy(db, policy_number="HOME-BAD")

    client = app.test_client()
    resp = client.put(f"/api/home-policy/{policy.id}", headers=headers, json={
        "policy_status": "not_a_real_status",
    })
    assert resp.status_code == 422


def test_update_home_policy_locks_financial_fields_once_bound(app, make_user, db):
    """Once bound, premium/dates/status must come from the linked PolicyTerm's
    lifecycle actions, not a raw field edit on the HomePolicy."""
    admin = make_user(email="home-locked@example.com", is_admin=True)
    headers = _headers_for(app, admin)
    linked = make_policy(db)
    policy = make_home_policy(
        db, policy_number="HOME-LOCKED", policy_status="active", linked_policy_id=linked.id,
    )

    client = app.test_client()
    resp = client.put(f"/api/home-policy/{policy.id}", headers=headers, json={
        "premium": 999,
        "version": policy.version,
    })
    assert resp.status_code == 400
    assert resp.get_json()["error"] == "Field locked"

    # Non-financial fields remain editable once bound.
    resp2 = client.put(f"/api/home-policy/{policy.id}", headers=headers, json={
        "notes": "ok to edit once bound",
        "version": policy.version,
    })
    assert resp2.status_code == 200


def test_rebuild_policy_state_syncs_cancelled_status_to_linked_home_policy(app, db):
    """Cancelling the main Policy must mirror onto the linked HomePolicy's
    status so the two don't drift."""
    from app.services.policy.policy_event_handler import PolicyEventHandler

    policy = make_policy(db, policy_status="active")
    policy.issued_at = datetime.utcnow()
    db.session.commit()

    home_policy = make_home_policy(
        db, policy_number=policy.policy_number, policy_status="active",
        linked_policy_id=policy.id, client_customer_code=policy.client_customer_code,
    )
    policy.home_policy_id = home_policy.id
    db.session.commit()

    make_policy_event(db, policy, transaction_type="XLC", premium=-100)

    PolicyEventHandler().rebuild_policy_state(policy)
    db.session.commit()

    refreshed = models.HomePolicy.query.get(home_policy.id)
    assert refreshed.policy_status == "cancelled"
