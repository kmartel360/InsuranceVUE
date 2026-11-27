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
from tests.factories import make_account, make_branch, make_brokerage


def _headers_for(app, user):
    with app.app_context():
        token = generate_token(models.User.query.get(user.id))
        _db.session.remove()
    return {"Authorization": f"Bearer {token}"}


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
