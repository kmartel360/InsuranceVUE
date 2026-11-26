"""
RBAC — Account visibility scoping (Phase 1 Auth & Identity, design_docs/auth/AUTH_MODULE_AUDIT.md).

Covers `apply_account_visibility()` / `account_in_scope()` (app/services/auth/rbac.py) as wired
into the FastAPI Accounts list/search/get/update/delete/merge/financials routes:

- agent / branch_manager / unset user_level -> see only their own branch_id
  (plus any explicitly granted accessible_branch_ids)
- corporate -> see every branch in their own brokerage
- admin / can_view_all_clients=True -> unrestricted
- a user with no branch_id and no accessible_branch_ids sees nothing (fail closed)
"""
from tests.factories import make_account, make_branch, make_brokerage

from app.auth import generate_token
from app.extensions import db as _db
import models


def _headers_for(app, user):
    """Build Bearer auth headers for an arbitrary User instance."""
    with app.app_context():
        token = generate_token(models.User.query.get(user.id))
        _db.session.remove()
    return {"Authorization": f"Bearer {token}"}


def test_branch_agent_only_sees_own_branch(app, asgi_client, make_user, db):
    brokerage = make_brokerage(db)
    branch_a = make_branch(db, brokerage=brokerage)
    branch_b = make_branch(db, brokerage=brokerage)

    agent = make_user(email="agent@example.com", user_level="agent", branch_id=branch_a.id)
    headers = _headers_for(app, agent)

    acct_a = make_account(db, name="In Branch A", branch_id=branch_a.id, brokerage_id=brokerage.id)
    make_account(db, name="In Branch B", branch_id=branch_b.id, brokerage_id=brokerage.id)

    resp = asgi_client.get("/api/accounts", headers=headers)
    assert resp.status_code == 200
    names = [a["name"] for a in resp.json()["data"]]
    assert "In Branch A" in names
    assert "In Branch B" not in names

    # Single-record fetch of the out-of-scope account must 404 (not leak existence)
    other = models.Account.query.filter_by(name="In Branch B").first()
    resp2 = asgi_client.get(f"/api/accounts/{other.customer_code}", headers=headers)
    assert resp2.status_code == 404

    # In-scope record is reachable
    resp3 = asgi_client.get(f"/api/accounts/{acct_a.customer_code}", headers=headers)
    assert resp3.status_code == 200


def test_corporate_sees_whole_brokerage_not_other_brokerages(app, asgi_client, make_user, db):
    brokerage_1 = make_brokerage(db)
    brokerage_2 = make_brokerage(db)
    branch_1a = make_branch(db, brokerage=brokerage_1)
    branch_1b = make_branch(db, brokerage=brokerage_1)
    branch_2a = make_branch(db, brokerage=brokerage_2)

    corporate_user = make_user(
        email="corporate@example.com", user_level="corporate", brokerage_id=brokerage_1.id
    )
    headers = _headers_for(app, corporate_user)

    make_account(db, name="Brokerage1 BranchA", branch_id=branch_1a.id, brokerage_id=brokerage_1.id)
    make_account(db, name="Brokerage1 BranchB", branch_id=branch_1b.id, brokerage_id=brokerage_1.id)
    make_account(db, name="Brokerage2 BranchA", branch_id=branch_2a.id, brokerage_id=brokerage_2.id)

    resp = asgi_client.get("/api/accounts", headers=headers)
    assert resp.status_code == 200
    names = {a["name"] for a in resp.json()["data"]}
    assert "Brokerage1 BranchA" in names
    assert "Brokerage1 BranchB" in names
    assert "Brokerage2 BranchA" not in names


def test_unassigned_user_sees_no_accounts(app, asgi_client, make_user, db):
    """Fail closed: a user with no branch_id, no accessible_branch_ids, and
    can_view_all_clients=False must not see any accounts."""
    make_account(db, name="Somebody's Account")

    unassigned = make_user(email="unassigned@example.com")
    headers = _headers_for(app, unassigned)

    resp = asgi_client.get("/api/accounts", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["data"] == []


def test_admin_sees_everything_regardless_of_branch(app, asgi_client, make_user, db):
    brokerage = make_brokerage(db)
    branch_a = make_branch(db, brokerage=brokerage)

    admin = make_user(email="admin-scope@example.com", is_admin=True)
    headers = _headers_for(app, admin)

    make_account(db, name="Branch A Account", branch_id=branch_a.id, brokerage_id=brokerage.id)
    make_account(db, name="No Branch Account")

    resp = asgi_client.get("/api/accounts", headers=headers)
    assert resp.status_code == 200
    names = {a["name"] for a in resp.json()["data"]}
    assert {"Branch A Account", "No Branch Account"}.issubset(names)


def test_accessible_branch_ids_grants_extra_branch(app, asgi_client, make_user, db):
    """A user's own branch_id plus any explicitly granted accessible_branch_ids
    should both be visible."""
    brokerage = make_brokerage(db)
    home_branch = make_branch(db, brokerage=brokerage)
    extra_branch = make_branch(db, brokerage=brokerage)
    other_branch = make_branch(db, brokerage=brokerage)

    agent = make_user(
        email="multi-branch@example.com",
        user_level="agent",
        branch_id=home_branch.id,
        accessible_branch_ids=[extra_branch.id],
    )
    headers = _headers_for(app, agent)

    make_account(db, name="Home Branch Account", branch_id=home_branch.id, brokerage_id=brokerage.id)
    make_account(db, name="Extra Branch Account", branch_id=extra_branch.id, brokerage_id=brokerage.id)
    make_account(db, name="Other Branch Account", branch_id=other_branch.id, brokerage_id=brokerage.id)

    resp = asgi_client.get("/api/accounts", headers=headers)
    assert resp.status_code == 200
    names = {a["name"] for a in resp.json()["data"]}
    assert "Home Branch Account" in names
    assert "Extra Branch Account" in names
    assert "Other Branch Account" not in names
