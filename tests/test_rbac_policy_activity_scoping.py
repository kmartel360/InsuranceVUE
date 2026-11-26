"""
RBAC — Policy / PolicyEvent / ClientActivity visibility scoping
(Phase 1 Auth & Identity follow-up, design_docs/auth/AUTH_MODULE_AUDIT.md Finding #2).

- Policy / PolicyEvent carry their own `branch_id` (set from the writing agent's
  branch at creation — see app/api/policy.py:_resolve_policy_user_context), so
  they're scoped directly via that column (app/api/utils.py:apply_policy_visibility).
- ClientActivity has no branch ownership of its own, so it's scoped via the
  Account it's attached to (app/api/utils.py:apply_activity_visibility).
"""
import models
from app.auth import generate_token
from app.extensions import db as _db
from tests.factories import make_account, make_branch, make_brokerage, make_policy


def _headers_for(app, user):
    with app.app_context():
        token = generate_token(models.User.query.get(user.id))
        _db.session.remove()
    return {"Authorization": f"Bearer {token}"}


def test_policy_list_and_get_scoped_by_own_branch_id(app, make_user, db):
    brokerage = make_brokerage(db)
    branch_a = make_branch(db, brokerage=brokerage)
    branch_b = make_branch(db, brokerage=brokerage)
    account = make_account(db, branch_id=branch_a.id, brokerage_id=brokerage.id)

    agent = make_user(email="policy-agent@example.com", user_level="agent", branch_id=branch_a.id)
    headers = _headers_for(app, agent)

    policy_a = make_policy(db, account=account, policy_number="POL-A", branch_id=branch_a.id)
    policy_b = make_policy(db, account=account, policy_number="POL-B", branch_id=branch_b.id)

    client = app.test_client()
    resp = client.get("/api/policies", headers=headers)
    assert resp.status_code == 200
    numbers = {p["policy_number"] for p in resp.get_json()["data"]}
    assert "POL-A" in numbers
    assert "POL-B" not in numbers

    assert client.get(f"/api/policies/{policy_a.id}", headers=headers).status_code == 200
    assert client.get(f"/api/policies/{policy_b.id}", headers=headers).status_code == 404


def test_policy_corporate_sees_whole_brokerage(app, make_user, db):
    brokerage_1 = make_brokerage(db)
    brokerage_2 = make_brokerage(db)
    branch_1a = make_branch(db, brokerage=brokerage_1)
    branch_2a = make_branch(db, brokerage=brokerage_2)
    account = make_account(db)

    corporate_user = make_user(
        email="policy-corporate@example.com", user_level="corporate", brokerage_id=brokerage_1.id
    )
    headers = _headers_for(app, corporate_user)

    make_policy(db, account=account, policy_number="POL-B1", branch_id=branch_1a.id)
    make_policy(db, account=account, policy_number="POL-B2", branch_id=branch_2a.id)

    client = app.test_client()
    resp = client.get("/api/policies", headers=headers)
    assert resp.status_code == 200
    numbers = {p["policy_number"] for p in resp.get_json()["data"]}
    assert "POL-B1" in numbers
    assert "POL-B2" not in numbers


def test_unassigned_user_sees_no_policies(app, make_user, db):
    account = make_account(db)
    make_policy(db, account=account, policy_number="POL-X")

    unassigned = make_user(email="policy-unassigned@example.com")
    headers = _headers_for(app, unassigned)

    client = app.test_client()
    resp = client.get("/api/policies", headers=headers)
    assert resp.status_code == 200
    assert resp.get_json()["data"] == []


def test_activity_scoped_via_owning_account_branch(app, asgi_client, make_user, db):
    brokerage = make_brokerage(db)
    branch_a = make_branch(db, brokerage=brokerage)
    branch_b = make_branch(db, brokerage=brokerage)

    account_a = make_account(db, branch_id=branch_a.id, brokerage_id=brokerage.id)
    account_b = make_account(db, branch_id=branch_b.id, brokerage_id=brokerage.id)

    activity_a = models.ClientActivity(
        activity_type="manual", title="A's activity", client_customer_code=account_a.customer_code
    )
    activity_b = models.ClientActivity(
        activity_type="manual", title="B's activity", client_customer_code=account_b.customer_code
    )
    db.session.add_all([activity_a, activity_b])
    db.session.commit()

    agent = make_user(email="activity-agent@example.com", user_level="agent", branch_id=branch_a.id)
    headers = _headers_for(app, agent)

    resp = asgi_client.get("/api/activities", headers=headers)
    assert resp.status_code == 200
    titles = {a["title"] for a in resp.json()}
    assert "A's activity" in titles
    assert "B's activity" not in titles

    assert asgi_client.get(f"/api/activities/{activity_a.id}", headers=headers).status_code == 200
    assert asgi_client.get(f"/api/activities/{activity_b.id}", headers=headers).status_code == 404
