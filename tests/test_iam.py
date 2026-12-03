"""Integration tests for FastAPI IAM, User Management, Roles, Sessions, and Access Controls."""

from __future__ import annotations

import models
from app.services.auth.auth_service import generate_access_token
from app.utils.core.password import hash_password


def _bearer(user: models.User) -> dict[str, str]:
    return {"Authorization": f"Bearer {generate_access_token(user)}"}


def test_admin_create_user_uses_argon2_and_user_can_login(asgi_client, db, admin_headers, test_user):
    create_resp = asgi_client.post(
        "/api/users",
        headers=admin_headers,
        json={
            "email": "new.agent@example.com",
            "username": "new_agent",
            "password": "StrongPassword123",
            "first_name": "Alex",
            "last_name": "Agent",
            "brokerage_id": test_user.brokerage_id,
            "branch_id": test_user.branch_id,
            "user_level": "agent",
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    created = create_resp.json()["data"]
    assert created["email"] == "new.agent@example.com"
    assert created["effective_access"]["scope"] == "branch"
    assert created["effective_access"]["accessible_branch_ids"] == [test_user.branch_id]

    # Verify Argon2 hash works end-to-end with /api/auth/login (fixes legacy Werkzeug bug)
    login_resp = asgi_client.post(
        "/api/auth/login",
        json={"email": "new.agent@example.com", "password": "StrongPassword123"},
    )
    assert login_resp.status_code == 200, login_resp.text
    login_data = login_resp.json()
    assert login_data["user"]["email"] == "new.agent@example.com"
    # Fail-closed: a newly created user with zero roles assigned holds no feature permissions
    assert login_data["user"]["permissions"] == []
    assert any("no roles assigned" in w.lower() for w in created["effective_access"]["warnings"])
    assert login_data["user"]["effective_scope"] == "branch"


def test_admin_reset_password_uses_argon2_and_revokes_sessions(asgi_client, db, admin_headers, test_user):
    # First log in as test_user to create an active refresh session
    test_user.password = hash_password("InitialPass123")
    db.session.commit()

    login_resp = asgi_client.post(
        "/api/auth/login",
        json={"email": test_user.email, "password": "InitialPass123"},
    )
    assert login_resp.status_code == 200
    old_refresh = login_resp.json()["refresh_token"]
    # Clear cookies set by TestClient so subsequent requests use admin_headers Bearer auth
    asgi_client.cookies.clear()

    # Confirm active session is visible in IAM sessions endpoint
    sessions_resp = asgi_client.get(f"/api/iam/users/{test_user.id}/sessions", headers=admin_headers)
    assert sessions_resp.status_code == 200
    assert len(sessions_resp.json()["data"]) >= 1

    # Admin resets password
    reset_resp = asgi_client.post(
        f"/api/users/{test_user.id}/reset-password",
        headers=admin_headers,
        json={"new_password": "ResetStrongPass456"},
    )
    assert reset_resp.status_code == 200, reset_resp.text
    assert reset_resp.json()["sessions_revoked"] >= 1

    # Old refresh token must now fail
    refresh_resp = asgi_client.post("/api/auth/refresh", json={"refresh_token": old_refresh})
    assert refresh_resp.status_code == 401

    # New password logs in cleanly
    relogin = asgi_client.post(
        "/api/auth/login",
        json={"email": test_user.email, "password": "ResetStrongPass456"},
    )
    assert relogin.status_code == 200


def test_self_lockout_and_last_admin_protection(asgi_client, db, admin_headers, test_user):
    admin_user = db.session.query(models.User).filter_by(is_admin=True).first()
    assert admin_user is not None

    # Admin cannot deactivate themselves via DELETE or PUT
    del_self = asgi_client.delete(f"/api/users/{admin_user.id}", headers=admin_headers)
    assert del_self.status_code == 400

    put_self_inactive = asgi_client.put(
        f"/api/users/{admin_user.id}",
        headers=admin_headers,
        json={"active": False},
    )
    assert put_self_inactive.status_code == 400

    # Admin cannot remove their own admin flag
    put_self_demote = asgi_client.put(
        f"/api/users/{admin_user.id}",
        headers=admin_headers,
        json={"is_admin": False},
    )
    assert put_self_demote.status_code == 400

    # Create a second admin; now demoting the second admin works, but not the last remaining admin
    second_admin = models.User(
        email="second.admin@example.com",
        username="second_admin",
        password=hash_password("AdminPass12345"),
        active=True,
        is_admin=True,
    )
    db.session.add(second_admin)
    db.session.commit()

    demote_other = asgi_client.put(
        f"/api/users/{second_admin.id}",
        headers=admin_headers,
        json={"is_admin": False},
    )
    assert demote_other.status_code == 200
    assert demote_other.json()["data"]["is_admin"] is False

    # Soft-deactivating a normal user keeps the row in DB and revokes sessions
    deact = asgi_client.delete(f"/api/users/{test_user.id}", headers=admin_headers)
    assert deact.status_code == 200
    db.session.expire_all()
    still_there = db.session.get(models.User, test_user.id)
    assert still_there is not None
    assert still_there.active is False


def test_role_crud_and_effective_permissions(asgi_client, db, admin_headers, test_user):
    # Catalogue available to admin
    cat_resp = asgi_client.get("/api/iam/permissions", headers=admin_headers)
    assert cat_resp.status_code == 200
    keys = {p["key"] for p in cat_resp.json()["data"]}
    assert "commissions.manage" in keys
    assert "roles.manage" in keys

    # Unknown permission key rejected with 422
    bad_role = asgi_client.post(
        "/api/iam/roles",
        headers=admin_headers,
        json={"name": "bad_role", "permissions": ["nonexistent.permission"]},
    )
    assert bad_role.status_code == 422

    # Create valid role
    create_role = asgi_client.post(
        "/api/iam/roles",
        headers=admin_headers,
        json={
            "name": "commission_auditor",
            "description": "Can reconcile statements and manage commissions",
            "permissions": ["commissions.manage", "statements.manage"],
        },
    )
    assert create_role.status_code == 201, create_role.text
    role_id = create_role.json()["data"]["id"]
    assert create_role.json()["data"]["permissions"] == ["commissions.manage", "statements.manage"]

    # Assign role to test_user and verify effective_access + /api/auth/verify pick it up
    assign_resp = asgi_client.put(
        f"/api/users/{test_user.id}",
        headers=admin_headers,
        json={"role_ids": [role_id]},
    )
    assert assign_resp.status_code == 200
    eff_perms = assign_resp.json()["data"]["effective_access"]["permissions"]
    assert "commissions.manage" in eff_perms
    assert "statements.manage" in eff_perms

    verify_resp = asgi_client.get("/api/auth/verify", headers=_bearer(test_user))
    assert verify_resp.status_code == 200
    assert "commissions.manage" in verify_resp.json()["user"]["permissions"]

    # Cannot delete role while assigned to users (409)
    del_busy = asgi_client.delete(f"/api/iam/roles/{role_id}", headers=admin_headers)
    assert del_busy.status_code == 409

    # Unassign role, then delete succeeds
    unassign = asgi_client.put(
        f"/api/users/{test_user.id}",
        headers=admin_headers,
        json={"role_ids": []},
    )
    assert unassign.status_code == 200
    del_ok = asgi_client.delete(f"/api/iam/roles/{role_id}", headers=admin_headers)
    assert del_ok.status_code == 200

    # Built-in admin role cannot be renamed or deleted
    admin_role = models.Role(name="admin", description="System Admin")
    db.session.add(admin_role)
    db.session.commit()
    assert (
        asgi_client.put(
            f"/api/iam/roles/{admin_role.id}",
            headers=admin_headers,
            json={"name": "super_admin"},
        ).status_code
        == 400
    )
    assert asgi_client.delete(f"/api/iam/roles/{admin_role.id}", headers=admin_headers).status_code == 400


def test_authorization_enforced_on_iam_and_extended_user_endpoints(
    asgi_client, db, test_user, auth_headers, admin_headers,
):
    admin_user = db.session.query(models.User).filter_by(is_admin=True).first()
    assert admin_user is not None
    # Ensure test_user is strictly branch-scoped (not view-all) for branch directory test
    test_user.can_view_all_clients = False
    db.session.commit()

    # Non-admin blocked from /api/iam/*
    for path in ("/api/iam/overview", "/api/iam/permissions", "/api/iam/roles", "/api/iam/audit-logs"):
        assert asgi_client.get(path, headers=auth_headers).status_code == 403

    # Non-admin blocked from reading another user's branch-access
    assert asgi_client.get(f"/api/users/{admin_user.id}/branch-access", headers=auth_headers).status_code == 403

    # Self access is allowed
    own_branch = asgi_client.get(f"/api/users/{test_user.id}/branch-access", headers=auth_headers)
    assert own_branch.status_code == 200
    assert own_branch.json()["primary_branch_id"] == test_user.branch_id

    # Branch directory enforces branch scope + fixes legacy is_active filter bug
    other_branch = models.Branch(
        brokerage_id=test_user.brokerage_id,
        name="Other Branch",
        office_code="OBR-01",
    )
    db.session.add(other_branch)
    db.session.commit()

    assert (
        asgi_client.get(f"/api/users/by-branch/{other_branch.id}", headers=auth_headers).status_code == 403
    )
    own_branch_users = asgi_client.get(
        f"/api/users/by-branch/{test_user.branch_id}?is_active=true",
        headers=auth_headers,
    )
    assert own_branch_users.status_code == 200
    assert own_branch_users.json()["count"] >= 1

    # Admin can grant multi-branch access & then user can query other_branch
    grant = asgi_client.put(
        f"/api/users/{test_user.id}/branch-access",
        headers=admin_headers,
        json={"accessible_branch_ids": [test_user.branch_id, other_branch.id]},
    )
    assert grant.status_code == 200
    assert sorted(grant.json()["accessible_branches"]) == sorted([test_user.branch_id, other_branch.id])

    now_allowed = asgi_client.get(f"/api/users/by-branch/{other_branch.id}", headers=auth_headers)
    assert now_allowed.status_code == 200


def test_self_service_profile_locks_admin_fields_allows_phones_and_manages_sessions(
    asgi_client, db, test_user, auth_headers, admin_headers,
):
    test_user.password = hash_password("OldPassword123")
    test_user.can_view_all_clients = False
    db.session.commit()

    # GET /api/users/me returns enriched org names & full_name
    me_resp = asgi_client.get("/api/users/me", headers=auth_headers)
    assert me_resp.status_code == 200, me_resp.text
    me_body = me_resp.json()
    assert me_body["brokerage_name"] == "Fixture brokerage"
    assert me_body["branch_name"] == "Fixture branch"

    # Attempt to mutate admin-managed identity or privilege fields via PUT /api/users/me is rejected
    blocked = asgi_client.put(
        "/api/users/me",
        headers=auth_headers,
        json={
            "email": "hijack@example.test",
            "first_name": "UpdatedFirst",
            "is_admin": True,
            "active": False,
        },
    )
    assert blocked.status_code == 422, blocked.text

    # Setting mobile as primary without a mobile number fails cleanly
    missing_mobile = asgi_client.put(
        "/api/users/me",
        headers=auth_headers,
        json={"office_phone": "416-555-0100", "primary_phone_type": "mobile"},
    )
    assert missing_mobile.status_code == 400

    # Updating office + mobile phones and selecting mobile as primary succeeds & syncs phone
    phone_resp = asgi_client.put(
        "/api/users/me",
        headers=auth_headers,
        json={
            "office_phone": "416-555-0100",
            "mobile_phone": "416-555-0199",
            "primary_phone_type": "mobile",
        },
    )
    assert phone_resp.status_code == 200, phone_resp.text
    pi = phone_resp.json()["personal_info"]
    assert pi["office_phone"] == "416-555-0100"
    assert pi["mobile_phone"] == "416-555-0199"
    assert pi["primary_phone_type"] == "mobile"
    assert pi["phone"] == "416-555-0199"

    # Admin can still update full profile including legal name, address, and phones
    admin_upd = asgi_client.put(
        f"/api/users/{test_user.id}",
        headers=admin_headers,
        json={
            "first_name": "Jane",
            "last_name": "Broker",
            "city": "Toronto",
            "province": "ON",
        },
    )
    assert admin_upd.status_code == 200, admin_upd.text
    assert admin_upd.json()["data"]["personal_info"]["full_name"] == "Jane Broker"
    assert admin_upd.json()["data"]["personal_info"]["city"] == "Toronto"

    # Admin org consistency check rejects mismatched brokerage + branch
    other_brok = models.Brokerage(name="Other Brokerage")
    db.session.add(other_brok)
    db.session.commit()
    mismatch_org = asgi_client.put(
        f"/api/users/{test_user.id}",
        headers=admin_headers,
        json={"brokerage_id": other_brok.id, "branch_id": test_user.branch_id},
    )
    assert mismatch_org.status_code == 400

    # Change own password with confirm_password check
    mismatch = asgi_client.post(
        "/api/users/me/change-password",
        headers=auth_headers,
        json={
            "current_password": "OldPassword123",
            "new_password": "NewStrongPass999",
            "confirm_password": "DifferentPass999",
        },
    )
    assert mismatch.status_code == 422

    ok = asgi_client.post(
        "/api/users/me/change-password",
        headers=auth_headers,
        json={
            "current_password": "OldPassword123",
            "new_password": "NewStrongPass999",
            "confirm_password": "NewStrongPass999",
        },
    )
    assert ok.status_code == 200

    # Self-service sessions: login twice, verify current session & revoke others
    asgi_client.cookies.clear()
    login1 = asgi_client.post(
        "/api/auth/login",
        json={"email": test_user.email, "password": "NewStrongPass999"},
    )
    assert login1.status_code == 200
    login2 = asgi_client.post(
        "/api/auth/login",
        json={"email": test_user.email, "password": "NewStrongPass999"},
    )
    assert login2.status_code == 200
    csrf_token = login2.json()["csrf_token"]

    sessions_resp = asgi_client.get("/api/users/me/sessions")
    assert sessions_resp.status_code == 200
    sessions_data = sessions_resp.json()["data"]
    assert len(sessions_data) == 2
    assert sum(1 for s in sessions_data if s["is_current"]) == 1

    revoke_others = asgi_client.post(
        "/api/users/me/sessions/revoke-others",
        headers={"X-CSRF-Token": csrf_token},
    )
    assert revoke_others.status_code == 200, revoke_others.text
    assert revoke_others.json()["revoked_count"] == 1
    assert len(asgi_client.get("/api/users/me/sessions").json()["data"]) == 1

    # Verify audit trail captured self phone update and self password change
    asgi_client.cookies.clear()
    audit_ops = {
        row["operation"]
        for row in asgi_client.get("/api/iam/audit-logs?per_page=50", headers=admin_headers).json()["data"]
    }
    assert "user_self_update" in audit_ops
    assert "user_password_change" in audit_ops


def test_iam_overview_detects_unscoped_users_and_audit_trail_records_operator(
    asgi_client, db, admin_headers,
):
    admin_user = db.session.query(models.User).filter_by(is_admin=True).first()
    assert admin_user is not None

    unscoped = models.User(
        email="unscoped.agent@example.com",
        username="unscoped_agent",
        password=hash_password("UnscopedPass123"),
        active=True,
        is_admin=False,
        user_level="agent",
        branch_id=None,
    )
    db.session.add(unscoped)
    db.session.commit()

    overview_resp = asgi_client.get("/api/iam/overview", headers=admin_headers)
    assert overview_resp.status_code == 200
    ov = overview_resp.json()
    assert ov["unscoped_active_users"] >= 1
    assert any(u["email"] == "unscoped.agent@example.com" for u in ov["unscoped_user_list"])

    # Trigger an audited IAM action (revoke sessions) and verify audit trail captures real operator
    revoke_resp = asgi_client.post(
        f"/api/iam/users/{unscoped.id}/revoke-sessions",
        headers=admin_headers,
    )
    assert revoke_resp.status_code == 200

    logs_resp = asgi_client.get(
        "/api/iam/audit-logs?operation=session_revoke",
        headers=admin_headers,
    )
    assert logs_resp.status_code == 200
    items = logs_resp.json()["data"]
    assert len(items) >= 1
    assert items[0]["operation"] == "session_revoke"
    assert items[0]["operator"] == admin_user.email


def test_zero_role_fail_closed_preseeded_roles_and_inactive_rbac(
    db, make_user
):
    """M2-03, M2-10, M2-13: zero-role users fail closed; non-admin roles drop unused IAM perms; inactive admins fail RBAC."""
    from types import SimpleNamespace
    from app.services.auth.permissions import (
        BRANCH_MANAGER_PERMISSIONS,
        COMMISSION_ADMIN_PERMISSIONS,
        READ_ONLY_PERMISSIONS,
        resolve_user_permissions,
    )
    from app.services.auth.rbac import account_in_scope, user_is_admin

    # Non-admin preseeded roles should not carry admin-only users.read / audit.read
    assert "users.read" not in BRANCH_MANAGER_PERMISSIONS
    assert "audit.read" not in BRANCH_MANAGER_PERMISSIONS
    assert "audit.read" not in COMMISSION_ADMIN_PERMISSIONS
    assert "audit.read" not in READ_ONLY_PERMISSIONS

    # Removing all roles from a non-admin branch_manager leaves zero feature permissions
    zero_role_mgr = make_user(
        email="zero-role-mgr@example.com",
        user_level="branch_manager",
        roles=[],
    )
    assert resolve_user_permissions(zero_role_mgr) == []

    # Deactivated admin must fail user_is_admin and account_in_scope
    inactive_admin = make_user(
        email="inactive-admin@example.com",
        is_admin=True,
        active=False,
    )
    sample_account = SimpleNamespace(brokerage_id=1, branch_id=1)
    assert user_is_admin(inactive_admin) is False
    assert account_in_scope(inactive_admin, sample_account) is False


def test_case_insensitive_duplicate_email_and_reports_to_self_loop_rejected(
    asgi_client, admin_headers, test_user
):
    """M2-08 & M2-11: case-insensitive email uniqueness returns 409; reports_to self-loop returns 400."""
    dup = asgi_client.post(
        "/api/users",
        headers=admin_headers,
        json={
            "email": test_user.email.upper(),
            "password": "ValidPassword123!",
            "first_name": "Dup",
            "last_name": "Case",
        },
    )
    assert dup.status_code == 409

    self_loop = asgi_client.put(
        f"/api/users/{test_user.id}",
        headers=admin_headers,
        json={"reports_to_user_id": test_user.id},
    )
    assert self_loop.status_code == 400
