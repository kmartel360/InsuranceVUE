"""Track B, Slice B4 verification tests: FastAPI Coverage Builder Rewrite."""

from __future__ import annotations

import models
from tests.auth_support import established_session_headers
from tests.factories import make_account, make_branch


def _user_with_permissions(
    db,
    make_user,
    *,
    email: str,
    permissions: list[str],
    brokerage_id: int,
    branch_id: int,
    can_view_all_clients: bool = False,
):
    role = models.Role(
        name=f"role-{email}",
        description="Slice B4 RBAC test role",
        permissions=permissions,
    )
    db.session.add(role)
    db.session.flush()
    user = make_user(
        email=email,
        brokerage_id=brokerage_id,
        branch_id=branch_id,
        can_view_all_clients=can_view_all_clients,
    )
    user.roles.append(role)
    db.session.commit()
    return user, established_session_headers(user)


def test_slice_b4_legacy_flask_routes_are_unregistered(app, asgi_app):
    flask_rules = {rule.rule for rule in app.url_map.iter_rules()}
    assert not any(
        rule.startswith("/api/coverage-builder-rewrite/") for rule in flask_rules
    ), f"Legacy Flask Coverage Builder routes still registered: {flask_rules}"

    openapi_paths = set(asgi_app.openapi()["paths"].keys())
    expected = {
        "/api/coverage-builder-rewrite/components",
        "/api/coverage-builder-rewrite/components/{component_id}",
        "/api/coverage-builder-rewrite/components/{component_id}/publish",
        "/api/coverage-builder-rewrite/components/{component_id}/publish-readiness",
        "/api/coverage-builder-rewrite/components/{component_id}/versions/{number}",
        "/api/coverage-builder-rewrite/pages",
        "/api/coverage-builder-rewrite/pages/{page_id}",
        "/api/coverage-builder-rewrite/pages/{page_id}/publish",
        "/api/coverage-builder-rewrite/pages/{page_id}/versions/{number}",
        "/api/coverage-builder-rewrite/forms",
        "/api/coverage-builder-rewrite/forms/{form_id}",
        "/api/coverage-builder-rewrite/forms/{form_id}/publish",
        "/api/coverage-builder-rewrite/forms/{form_id}/versions/{number}",
        "/api/coverage-builder-rewrite/source-context/{customer_code}",
    }
    assert expected <= openapi_paths


def test_slice_b4_iam_permission_and_source_context_scoping(
    asgi_client, db, make_user, admin_headers,
):
    brokerage = models.Brokerage(name="Builder Brokerage")
    db.session.add(brokerage)
    db.session.flush()
    branch_a = make_branch(db, brokerage=brokerage, name="Branch A")
    branch_b = make_branch(db, brokerage=brokerage, name="Branch B")
    in_scope = make_account(db, brokerage_id=brokerage.id, branch_id=branch_a.id)
    out_of_scope = make_account(db, brokerage_id=brokerage.id, branch_id=branch_b.id)
    db.session.commit()

    # Unauthenticated -> 401 across all 4 sub-areas
    assert asgi_client.get("/api/coverage-builder-rewrite/components").status_code == 401
    assert asgi_client.get("/api/coverage-builder-rewrite/pages").status_code == 401
    assert asgi_client.get("/api/coverage-builder-rewrite/forms").status_code == 401
    assert (
        asgi_client.get(
            f"/api/coverage-builder-rewrite/source-context/{in_scope.customer_code}"
        ).status_code
        == 401
    )

    # Broker without coverage_builder.manage -> 403
    _, broker_headers = _user_with_permissions(
        db,
        make_user,
        email="cb-broker@example.test",
        permissions=["policies.read", "clients.read"],
        brokerage_id=brokerage.id,
        branch_id=branch_a.id,
    )
    assert (
        asgi_client.get("/api/coverage-builder-rewrite/components", headers=broker_headers).status_code
        == 403
    )
    assert (
        asgi_client.get("/api/coverage-builder-rewrite/pages", headers=broker_headers).status_code
        == 403
    )
    assert (
        asgi_client.get("/api/coverage-builder-rewrite/forms", headers=broker_headers).status_code
        == 403
    )

    # Non-admin user with coverage_builder.manage -> 200 on library + in-scope source context, 404 out-of-scope
    _, builder_headers = _user_with_permissions(
        db,
        make_user,
        email="cb-manager@example.test",
        permissions=["coverage_builder.manage"],
        brokerage_id=brokerage.id,
        branch_id=branch_a.id,
        can_view_all_clients=False,
    )
    assert (
        asgi_client.get("/api/coverage-builder-rewrite/components", headers=builder_headers).status_code
        == 200
    )
    assert (
        asgi_client.get("/api/coverage-builder-rewrite/pages", headers=builder_headers).status_code
        == 200
    )
    assert (
        asgi_client.get("/api/coverage-builder-rewrite/forms", headers=builder_headers).status_code
        == 200
    )
    assert (
        asgi_client.get(
            f"/api/coverage-builder-rewrite/source-context/{in_scope.customer_code}",
            headers=builder_headers,
        ).status_code
        == 200
    )
    assert (
        asgi_client.get(
            f"/api/coverage-builder-rewrite/source-context/{out_of_scope.customer_code}",
            headers=builder_headers,
        ).status_code
        == 404
    )

    # Admin sees both accounts on source-context
    assert (
        asgi_client.get(
            f"/api/coverage-builder-rewrite/source-context/{out_of_scope.customer_code}",
            headers=admin_headers,
        ).status_code
        == 200
    )
