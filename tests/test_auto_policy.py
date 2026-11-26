"""
Auto Policy module — RBAC branch scoping + optimistic locking + status/field
(design_docs/auto_policy/AUTO_POLICY_MODULE_AUDIT.md findings #1, #2, and #3).

- AutoPolicy now carries its own `branch_id` (set from the writing agent's
  branch at creation — see app/api/auto_policy/policies.py:_resolve_branch_id),
  scoped via app/api/utils.py:apply_auto_policy_visibility / auto_policy_in_scope,
  mirroring the PolicyTerm/PolicyTransaction convention.
- AutoPolicy now mixes in VersionedMixin for optimistic locking on
  PUT /api/auto-policy/<id>, mirroring Account/PolicyTerm.
- Once bound (policy_status != 'quote'), financial/status fields are locked on
  the AutoPolicy and must go through the linked PolicyTerm's lifecycle actions
  instead — which now mirror status changes back onto the AutoPolicy via
  PolicyEventHandler._sync_auto_policy_status.
"""
from datetime import datetime

from tests.factories import make_auto_policy, make_branch, make_brokerage, make_policy, make_policy_event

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

    agent = make_user(email="auto-agent@example.com", user_level="agent", branch_id=branch_a.id)
    headers = _headers_for(app, agent)

    policy_a = make_auto_policy(db, policy_number="AUTO-A", branch_id=branch_a.id)
    policy_b = make_auto_policy(db, policy_number="AUTO-B", branch_id=branch_b.id)

    client = app.test_client()
    resp = client.get("/api/auto-policy/", headers=headers)
    assert resp.status_code == 200
    numbers = {p["policy_number"] for p in resp.get_json()["data"]}
    assert "AUTO-A" in numbers
    assert "AUTO-B" not in numbers

    assert client.get(f"/api/auto-policy/{policy_a.id}", headers=headers).status_code == 200
    assert client.get(f"/api/auto-policy/{policy_b.id}", headers=headers).status_code == 404


def test_admin_sees_all_branches(app, make_user, db):
    brokerage = make_brokerage(db)
    branch_a = make_branch(db, brokerage=brokerage)
    branch_b = make_branch(db, brokerage=brokerage)

    admin = make_user(email="auto-admin@example.com", is_admin=True)
    headers = _headers_for(app, admin)

    policy_a = make_auto_policy(db, policy_number="AUTO-A2", branch_id=branch_a.id)
    policy_b = make_auto_policy(db, policy_number="AUTO-B2", branch_id=branch_b.id)

    client = app.test_client()
    assert client.get(f"/api/auto-policy/{policy_a.id}", headers=headers).status_code == 200
    assert client.get(f"/api/auto-policy/{policy_b.id}", headers=headers).status_code == 200


def test_unassigned_user_sees_no_auto_policies(app, make_user, db):
    make_auto_policy(db, policy_number="AUTO-X")

    unassigned = make_user(email="auto-unassigned@example.com")
    headers = _headers_for(app, unassigned)

    client = app.test_client()
    resp = client.get("/api/auto-policy/", headers=headers)
    assert resp.status_code == 200
    assert resp.get_json()["data"] == []


def test_create_auto_policy_stamps_branch_id_from_current_user(app, make_user, db):
    branch = make_branch(db)
    agent = make_user(email="auto-creator@example.com", user_level="agent", branch_id=branch.id)
    headers = _headers_for(app, agent)

    client = app.test_client()
    resp = client.post("/api/auto-policy/", headers=headers, json={
        "policy_number": "AUTO-NEW",
        "insured_name": "New Insured",
        "start_date": "2026-01-01",
    })
    assert resp.status_code == 201
    new_id = resp.get_json()["data"]["id"]

    with app.app_context():
        created = models.AutoPolicy.query.get(new_id)
        assert created.branch_id == branch.id


def test_update_auto_policy_version_conflict_returns_409(app, make_user, db):
    admin = make_user(email="auto-version@example.com", is_admin=True)
    headers = _headers_for(app, admin)
    policy = make_auto_policy(db, policy_number="AUTO-VER")

    client = app.test_client()
    resp = client.put(f"/api/auto-policy/{policy.id}", headers=headers, json={
        "notes": "stale update",
        "version": policy.version - 1 if policy.version > 1 else 0,
    })
    assert resp.status_code == 409
    body = resp.get_json()
    assert body["error"] == "Version conflict"
    assert body["current_version"] == policy.version


def test_update_auto_policy_valid_version_succeeds_and_increments(app, make_user, db):
    admin = make_user(email="auto-version-ok@example.com", is_admin=True)
    headers = _headers_for(app, admin)
    policy = make_auto_policy(db, policy_number="AUTO-VER-OK")
    original_version = policy.version

    client = app.test_client()
    resp = client.put(f"/api/auto-policy/{policy.id}", headers=headers, json={
        "notes": "fresh update",
        "version": original_version,
    })
    assert resp.status_code == 200

    with app.app_context():
        updated = models.AutoPolicy.query.get(policy.id)
        assert updated.notes == "fresh update"
        assert updated.version == original_version + 1


def test_update_auto_policy_rejects_invalid_status(app, make_user, db):
    admin = make_user(email="auto-badstatus@example.com", is_admin=True)
    headers = _headers_for(app, admin)
    policy = make_auto_policy(db, policy_number="AUTO-BAD")

    client = app.test_client()
    resp = client.put(f"/api/auto-policy/{policy.id}", headers=headers, json={
        "policy_status": "not_a_real_status",
    })
    assert resp.status_code == 422


def test_update_auto_policy_locks_financial_fields_once_bound(app, make_user, db):
    """Finding #3: once bound, premium/dates/status must come from the linked
    PolicyTerm's lifecycle actions, not a raw field edit on the AutoPolicy."""
    admin = make_user(email="auto-locked@example.com", is_admin=True)
    headers = _headers_for(app, admin)
    linked = make_policy(db)
    policy = make_auto_policy(
        db, policy_number="AUTO-LOCKED", policy_status="active", linked_policy_id=linked.id,
    )

    client = app.test_client()
    resp = client.put(f"/api/auto-policy/{policy.id}", headers=headers, json={
        "premium": 999,
        "version": policy.version,
    })
    assert resp.status_code == 400
    assert resp.get_json()["error"] == "Field locked"

    # Non-financial fields remain editable once bound.
    resp2 = client.put(f"/api/auto-policy/{policy.id}", headers=headers, json={
        "notes": "ok to edit once bound",
        "version": policy.version,
    })
    assert resp2.status_code == 200


def test_rebuild_policy_state_syncs_cancelled_status_to_linked_auto_policy(app, db):
    """Finding #3: cancelling the main Policy must mirror onto the linked
    AutoPolicy's status so the two don't drift."""
    from app.services.policy.policy_event_handler import PolicyEventHandler

    policy = make_policy(db, policy_status="active")
    policy.issued_at = datetime.utcnow()
    db.session.commit()

    auto_policy = make_auto_policy(
        db, policy_number=policy.policy_number, policy_status="active",
        linked_policy_id=policy.id, client_customer_code=policy.client_customer_code,
    )
    policy.auto_policy_id = auto_policy.id
    db.session.commit()

    make_policy_event(db, policy, transaction_type="XLC", premium=-100)

    PolicyEventHandler().rebuild_policy_state(policy)
    db.session.commit()

    refreshed = models.AutoPolicy.query.get(auto_policy.id)
    assert refreshed.policy_status == "cancelled"


def test_business_km_vehicle_create_and_assets_update_roundtrip(app, make_user, db):
    admin = make_user(email="auto-business-km@example.com", is_admin=True)
    headers = _headers_for(app, admin)
    policy = make_auto_policy(db, policy_number="AUTO-BUSINESS-KM-API")
    client = app.test_client()

    created = client.post(
        f"/api/auto-policy/{policy.id}/vehicles",
        headers=headers,
        json={
            "year": 2024, "make": "Honda", "model": "Civic",
            "business_km": None, "coverages": [],
        },
    )
    assert created.status_code == 201
    vehicle = created.get_json()["data"]
    assert vehicle["business_km"] == 0

    updated = client.put(
        f"/api/auto-policy/{policy.id}/assets",
        headers=headers,
        json={
            "vehicles": [{
                "vehicle_uuid": vehicle["vehicle_uuid"],
                "year": 2024, "make": "Honda", "model": "Civic",
                "business_km": 6000, "coverages": [],
            }],
            "drivers": [],
        },
    )
    assert updated.status_code == 200
    assert updated.get_json()["data"]["vehicles"][0]["business_km"] == 6000

    rejected = client.put(
        f"/api/auto-policy/{policy.id}/assets",
        headers=headers,
        json={
            "vehicles": [{
                "vehicle_uuid": vehicle["vehicle_uuid"],
                "year": 2024, "make": "Honda", "model": "Civic",
                "business_km": -1, "coverages": [],
            }],
            "drivers": [],
        },
    )
    assert rejected.status_code == 400
    with app.app_context():
        persisted = models.AutoVehicle.query.filter_by(
            auto_policy_id=policy.id, vehicle_uuid=vehicle["vehicle_uuid"],
        ).one()
        assert persisted.business_km == 6000
