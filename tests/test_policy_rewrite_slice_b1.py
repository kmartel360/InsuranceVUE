"""Track B Slice B1 regression tests: IAM RBAC & FastAPI contracts for
Policy Rewrite Work Queue, Template Lines, and Rewrite Documents.
"""

from __future__ import annotations

import models
from tests.auth_support import established_session_headers
from tests.factories import make_account, make_branch, make_brokerage, make_rewrite_quote


def _assign_role(db, user: models.User, role_name: str, permissions: list[str]) -> None:
    role = models.Role(name=role_name, description=role_name, permissions=permissions)
    db.session.add(role)
    db.session.flush()
    user.roles.append(role)
    db.session.commit()


def test_slice_b1_iam_rbac_permissions(asgi_client, db, make_user):
    brokerage = make_brokerage(db)
    branch = make_branch(db, brokerage=brokerage)
    reader = make_user(
        email="b1-readonly@example.com",
        user_level="agent",
        branch_id=branch.id,
        brokerage_id=brokerage.id,
    )
    _assign_role(db, reader, "b1_readonly_role", ["clients.read", "policies.read", "documents.read"])
    reader_headers = established_session_headers(reader)

    no_policy_user = make_user(
        email="b1-clients-only@example.com",
        user_level="agent",
        branch_id=branch.id,
        brokerage_id=brokerage.id,
    )
    _assign_role(db, no_policy_user, "b1_clients_only_role", ["clients.read"])
    clients_only_headers = established_session_headers(no_policy_user)

    account = make_account(
        db, branch_id=branch.id, brokerage_id=brokerage.id, writing_user_id=reader.id
    )
    quote = make_rewrite_quote(db, account, reader)
    code, quote_id = account.customer_code, quote.id

    # Work queue requires policies.read
    assert asgi_client.get("/api/policy-rewrite/work-queue").status_code == 401
    assert asgi_client.get("/api/policy-rewrite/work-queue", headers=clients_only_headers).status_code == 403
    assert asgi_client.get("/api/policy-rewrite/work-queue", headers=reader_headers).status_code == 200

    # Template endpoints require policies.read
    assert (
        asgi_client.get("/api/policy-rewrite/template-versions/999", headers=clients_only_headers).status_code
        == 403
    )
    assert (
        asgi_client.get("/api/policy-rewrite/template-versions/999", headers=reader_headers).status_code
        == 404
    )

    # Document read endpoints require documents.read; generation requires documents.generate
    assert (
        asgi_client.get("/api/policy-rewrite/document-templates", headers=clients_only_headers).status_code
        == 403
    )
    assert (
        asgi_client.get("/api/policy-rewrite/document-templates", headers=reader_headers).status_code
        == 200
    )
    assert (
        asgi_client.get(
            f"/api/accounts/{code}/policy-rewrite/quotes/{quote_id}/documents",
            headers=reader_headers,
        ).status_code
        == 200
    )
    assert (
        asgi_client.post(
            f"/api/accounts/{code}/policy-rewrite/quotes/{quote_id}/documents",
            headers=reader_headers,
            json={"template_id": 1, "inputs": {}},
        ).status_code
        == 403
    )
    assert (
        asgi_client.post(
            f"/api/accounts/{code}/policy-rewrite/quotes/{quote_id}/liability-slips",
            headers=reader_headers,
            json={"vehicle_keys": ["veh-1"], "saved_quote": True, "version": 1},
        ).status_code
        == 403
    )

    # Admin-only template management & field catalogue return 403 for non-admin
    assert (
        asgi_client.get(
            "/api/policy-rewrite/document-templates?include_inactive=true",
            headers=reader_headers,
        ).status_code
        == 403
    )
    assert (
        asgi_client.get(
            "/api/policy-rewrite/document-field-catalogue",
            headers=reader_headers,
        ).status_code
        == 403
    )
