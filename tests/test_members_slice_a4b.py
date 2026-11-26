"""Slice A4b regression tests: FastAPI Account Members, Merge/Audit & Relationship Types.

Covers the bugs fixed during migration + IAM RBAC boundaries:
1. GET /api/members/search hides out-of-scope accounts and members linked only to foreign branches.
2. GET /api/members/{id} filters returned accounts and policy_roles by account_in_scope.
3. DELETE /api/members/{id} writes an AuditLog entry on permanent global deletion.
4. POST / PUT / DELETE /api/member-relationship-types enforces admin-only access,
   returns 409 on duplicate code, and writes AuditLog entries.
5. IAM RBAC enforces clients.read / clients.write / clients.delete / clients.merge
   and admin-only /api/members/audit.
"""

from __future__ import annotations

import models
from tests.auth_support import established_session_headers
from tests.factories import (
    make_account,
    make_branch,
    make_brokerage,
    make_member,
    make_policy,
)


def _assign_role(db, user: models.User, role_name: str, permissions: list[str]) -> None:
    role = models.Role(name=role_name, description=role_name, permissions=permissions)
    db.session.add(role)
    db.session.flush()
    user.roles.append(role)
    db.session.commit()


def test_member_search_and_detail_enforce_account_visibility_scope(asgi_client, db, make_user):
    brokerage = make_brokerage(db)
    branch_a = make_branch(db, brokerage=brokerage)
    branch_b = make_branch(db, brokerage=brokerage)

    agent_a = make_user(
        email="member-scope-a@example.com",
        user_level="agent",
        branch_id=branch_a.id,
        brokerage_id=brokerage.id,
    )
    headers_a = established_session_headers(agent_a)

    acct_a = make_account(db, name="Branch A Home", branch_id=branch_a.id, brokerage_id=brokerage.id)
    acct_b = make_account(db, name="Branch B Secret", branch_id=branch_b.id, brokerage_id=brokerage.id)

    # Member linked only to foreign branch B -> must not appear in search or detail
    foreign_member = make_member(db, acct_b, first_name="Hidden", last_name="ScopePerson")

    # Shared member linked to both branch A and branch B -> visible, but branch B account & policy filtered out
    shared_member = make_member(db, acct_a, first_name="Shared", last_name="ScopePerson")
    db.session.add(
        models.AccountMemberLink(
            customer_code=acct_b.customer_code,
            member_id=shared_member.id,
            member_type="contact",
            is_primary=False,
        )
    )
    term_b = make_policy(db, account=acct_b, branch_id=branch_b.id)
    db.session.add(models.PolicyInsured(policy_id=term_b.id, member_id=shared_member.id))
    db.session.commit()

    search_resp = asgi_client.get(
        "/api/members/search",
        params={"q": "ScopePerson"},
        headers=headers_a,
    )
    assert search_resp.status_code == 200, search_resp.json()
    hits = search_resp.json()["data"]
    assert [hit["id"] for hit in hits] == [shared_member.id]
    assert [a["customer_code"] for a in hits[0]["accounts"]] == [acct_a.customer_code]

    assert (
        asgi_client.get(f"/api/members/{foreign_member.id}", headers=headers_a).status_code == 404
    )

    detail_resp = asgi_client.get(f"/api/members/{shared_member.id}", headers=headers_a)
    assert detail_resp.status_code == 200
    detail = detail_resp.json()["data"]
    assert [a["customer_code"] for a in detail["accounts"]] == [acct_a.customer_code]
    assert detail["policy_roles"] == []


def test_global_member_delete_writes_audit_log(asgi_client, db, auth_headers):
    account = make_account(db)
    member = make_member(db, account, customer_code=None, first_name="Orphan", last_name="Member")
    member_id = member.id

    resp = asgi_client.request(
        "DELETE",
        f"/api/members/{member_id}",
        headers=auth_headers,
        json={"version": member.version},
    )
    assert resp.status_code == 204
    audit = models.AuditLog.query.filter_by(
        operation="delete",
        entity_type="member",
        entity_id=str(member_id),
    ).one()
    assert "Orphan" in audit.changes


def test_relationship_types_crud_duplicate_conflict_and_audit(
    asgi_client, db, admin_headers, auth_headers
):
    # Non-admin can list, cannot mutate
    list_resp = asgi_client.get("/api/member-relationship-types", headers=auth_headers)
    assert list_resp.status_code == 200

    assert (
        asgi_client.post(
            "/api/member-relationship-types",
            headers=auth_headers,
            json={"code": "partner", "label": "Partner", "member_type": "both"},
        ).status_code
        == 403
    )

    # Admin create
    created = asgi_client.post(
        "/api/member-relationship-types",
        headers=admin_headers,
        json={"code": "trustee", "label": "Trustee", "member_type": "contact", "sort_order": 5},
    )
    assert created.status_code == 201, created.json()
    type_id = created.json()["data"]["id"]

    # Duplicate code returns 409 Conflict instead of 500
    dup = asgi_client.post(
        "/api/member-relationship-types",
        headers=admin_headers,
        json={"code": "trustee", "label": "Duplicate Trustee", "member_type": "both"},
    )
    assert dup.status_code == 409

    # Update + deactivate
    updated = asgi_client.put(
        f"/api/member-relationship-types/{type_id}",
        headers=admin_headers,
        json={"label": "Estate Trustee", "is_active": False},
    )
    assert updated.status_code == 200
    assert updated.json()["data"]["label"] == "Estate Trustee"
    assert updated.json()["data"]["is_active"] is False

    # Active-only hides it; active=false shows it
    active_ids = [
        item["id"]
        for item in asgi_client.get(
            "/api/member-relationship-types?active=true", headers=auth_headers
        ).json()["data"]
    ]
    all_ids = [
        item["id"]
        for item in asgi_client.get(
            "/api/member-relationship-types?active=false", headers=auth_headers
        ).json()["data"]
    ]
    assert type_id not in active_ids
    assert type_id in all_ids

    # Delete
    deleted = asgi_client.delete(
        f"/api/member-relationship-types/{type_id}",
        headers=admin_headers,
    )
    assert deleted.status_code == 204
    assert (
        models.AuditLog.query.filter_by(
            entity_type="member_relationship_type", entity_id=str(type_id)
        ).count()
        == 3
    )


def test_members_iam_rbac_permissions(asgi_client, db, make_user):
    branch = make_branch(db)
    reader = make_user(
        email="reader-member@example.com",
        user_level="agent",
        branch_id=branch.id,
        brokerage_id=branch.brokerage_id,
    )
    _assign_role(db, reader, "readonly_members_test", ["clients.read"])
    reader_headers = established_session_headers(reader)

    acct = make_account(db, branch_id=branch.id, brokerage_id=branch.brokerage_id)
    member = make_member(db, acct, first_name="Read", last_name="Only")
    other = make_member(db, acct, first_name="Other", last_name="Only")

    assert asgi_client.get("/api/members/search?q=Read").status_code == 401
    assert asgi_client.get("/api/members/search?q=Read", headers=reader_headers).status_code == 200
    assert (
        asgi_client.get(f"/api/accounts/{acct.customer_code}/members", headers=reader_headers).status_code
        == 200
    )
    assert asgi_client.get("/api/members/audit", headers=reader_headers).status_code == 403
    assert (
        asgi_client.post(
            f"/api/accounts/{acct.customer_code}/members",
            headers=reader_headers,
            json={"first_name": "X", "last_name": "Y", "member_type": "insured", "account_version": acct.version},
        ).status_code
        == 403
    )
    assert (
        asgi_client.put(
            f"/api/members/{member.id}",
            headers=reader_headers,
            json={"notes": "blocked", "version": member.version},
        ).status_code
        == 403
    )
    assert (
        asgi_client.request(
            "DELETE",
            f"/api/accounts/{acct.customer_code}/members/{member.id}",
            headers=reader_headers,
            json={"account_version": acct.version},
        ).status_code
        == 403
    )
    assert (
        asgi_client.get(
            f"/api/members/{member.id}/merge-preview/{other.id}",
            headers=reader_headers,
        ).status_code
        == 403
    )
    assert (
        asgi_client.post(
            f"/api/members/{member.id}/merge",
            headers=reader_headers,
            json={
                "duplicate_id": other.id,
                "survivor_version": member.version,
                "duplicate_version": other.version,
            },
        ).status_code
        == 403
    )
