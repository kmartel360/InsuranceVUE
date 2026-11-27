"""Track B, Slice B3 verification tests: FastAPI Policy Rewrite Lifecycle (Changes, Cancellations, Corrections, Renewals)."""

from __future__ import annotations

import models
from tests.auth_support import established_session_headers
from tests.test_policy_rewrite_auto_quotes import _financial_policy


def _user_with_permissions(db, make_user, *, email: str, permissions: list[str], account: models.Account):
    role = models.Role(
        name=f"role-{email}",
        description="Slice B3 RBAC test role",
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


def test_slice_b3_routes_are_registered_on_fastapi(asgi_app):
    openapi_paths = set(asgi_app.openapi()["paths"].keys())
    assert "/api/accounts/{customer_code}/policy-rewrite/quotes/{quote_id}/changes" in openapi_paths
    assert "/api/accounts/{customer_code}/policy-rewrite/quotes/{quote_id}/cancellations" in openapi_paths
    assert "/api/accounts/{customer_code}/policy-rewrite/quotes/{quote_id}/renewals" in openapi_paths


def test_slice_b3_iam_permissions_enforced_across_lifecycle_routers(
    app, asgi_client, db, make_user, admin_headers,
):
    _, path, quote, account, _ = _financial_policy(app, db, make_user, admin_headers)
    version = quote["version"]

    # Unauthenticated -> 401
    assert asgi_client.get(f"{path}/changes").status_code == 401
    assert asgi_client.get(f"{path}/cancellations").status_code == 401
    assert asgi_client.get(f"{path}/corrections").status_code == 401
    assert asgi_client.get(f"{path}/renewals").status_code == 401
    assert asgi_client.get("/api/policy-rewrite/renewals?window=30").status_code == 401

    # Read-only policy user -> can read changes/cancellations/renewals, denied mutations & corrections
    _, read_only_headers = _user_with_permissions(
        db, make_user, email="b3-readonly@example.test", permissions=["policies.read"], account=account,
    )
    assert asgi_client.get(f"{path}/changes", headers=read_only_headers).status_code == 200
    assert asgi_client.get(f"{path}/cancellations", headers=read_only_headers).status_code == 200
    assert asgi_client.get(f"{path}/renewals", headers=read_only_headers).status_code == 200
    assert asgi_client.get(f"{path}/corrections", headers=read_only_headers).status_code == 403
    assert (
        asgi_client.post(
            f"{path}/changes",
            json={"version": version, "effective_at": "2027-01-01T00:01"},
            headers=read_only_headers,
        ).status_code
        == 403
    )
    assert (
        asgi_client.post(
            f"{path}/cancellations/preview",
            json={"version": version, "effective_at": "2027-01-01T00:01"},
            headers=read_only_headers,
        ).status_code
        == 403
    )
    assert (
        asgi_client.patch(
            f"{path}/policy-number",
            json={"version": version, "policy_number": "NEW-NUM", "reason": "Fix", "draft_renewals": []},
            headers=read_only_headers,
        ).status_code
        == 403
    )

    # User with policies.write (no policies.cancel / no policies.issue) can start a change, cannot cancel
    _, writer_headers = _user_with_permissions(
        db,
        make_user,
        email="b3-writer@example.test",
        permissions=["policies.read", "policies.write"],
        account=account,
    )
    started = asgi_client.post(
        f"{path}/changes",
        json={"version": version, "effective_at": "2027-01-01T00:01"},
        headers=writer_headers,
    )
    assert started.status_code == 201, started.json()
    assert (
        asgi_client.post(
            f"{path}/cancellations/preview",
            json={"version": started.json()["data"]["version"], "effective_at": "2027-01-01T00:01"},
            headers=writer_headers,
        ).status_code
        == 403
    )


def test_slice_b3_list_changes_respects_unrecorded_opening_premium_and_unknown_ledger_404(
    app, asgi_client, db, make_user, admin_headers,
):
    _, path, quote, _, _ = _financial_policy(app, db, make_user, admin_headers)
    stored = db.session.get(models.PolicyRewriteQuote, quote["id"])
    assert stored is not None
    stored.opening_premium_unrecorded = True
    db.session.commit()

    listed = asgi_client.get(f"{path}/changes", headers=admin_headers)
    assert listed.status_code == 200, listed.json()
    assert listed.json()["data"]["premium_complete"] is False
    assert listed.json()["data"]["net_term_premium"] is None

    bad_ledger = asgi_client.patch(
        f"{path}/transactions/invalid_ledger/1",
        json={
            "version": quote["version"],
            "premium": "100.00",
            "statement_month": None,
            "reason": "Test",
            "clear_reconciliation": False,
        },
        headers=admin_headers,
    )
    assert bad_ledger.status_code == 404
