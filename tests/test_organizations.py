"""Integration tests for FastAPI Organizations (Brokerages, Branches, Assignments & Split Agreements)."""

from __future__ import annotations

import models
from tests.auth_support import established_session_headers


def test_brokerage_and_branch_crud_validation_and_safe_delete(
    asgi_client, db, admin_headers, make_user,
):
    # Unauthenticated blocked
    assert asgi_client.get("/api/organizations/brokerages").status_code == 401
    assert asgi_client.get("/api/organizations/branches").status_code == 401

    # Regular user without permissions cannot create brokerage or branch
    agent = make_user(email="org-agent@example.test", can_view_all_clients=False)
    agent_headers = established_session_headers(agent)
    assert (
        asgi_client.post(
            "/api/organizations/brokerages",
            headers=agent_headers,
            json={"name": "Blocked"},
        ).status_code
        == 403
    )

    # Admin creates brokerage (also accepts 'address' alias -> address_line1)
    brok_resp = asgi_client.post(
        "/api/organizations/brokerages",
        headers=admin_headers,
        json={
            "name": "Northstar Insurance",
            "address": "100 King St W",
            "city": "Toronto",
            "province": "on",
        },
    )
    assert brok_resp.status_code == 201, brok_resp.text
    brok = brok_resp.json()["brokerage"]
    assert brok["address_line1"] == "100 King St W"
    assert brok["province"] == "ON"

    # Admin creates parent + child branches (office_code normalized uppercase)
    br1_resp = asgi_client.post(
        "/api/organizations/branches",
        headers=admin_headers,
        json={
            "brokerage_id": brok["id"],
            "office_code": "tor01",
            "name": "Toronto HQ",
            "province": "ON",
        },
    )
    assert br1_resp.status_code == 201, br1_resp.text
    br1 = br1_resp.json()["branch"]
    assert br1["office_code"] == "TOR01"

    # Duplicate office_code rejected with 409
    dup = asgi_client.post(
        "/api/organizations/branches",
        headers=admin_headers,
        json={
            "brokerage_id": brok["id"],
            "office_code": "TOR01",
            "name": "Dup Branch",
        },
    )
    assert dup.status_code == 409

    br2_resp = asgi_client.post(
        "/api/organizations/branches",
        headers=admin_headers,
        json={
            "brokerage_id": brok["id"],
            "office_code": "OTT01",
            "name": "Ottawa Sub",
            "parent_branch_id": br1["id"],
        },
    )
    assert br2_resp.status_code == 201, br2_resp.text
    br2 = br2_resp.json()["branch"]

    # Hierarchy cycle detection rejects making br1 a child of br2
    cycle = asgi_client.put(
        f"/api/organizations/branches/{br1['id']}",
        headers=admin_headers,
        json={"parent_branch_id": br2["id"]},
    )
    assert cycle.status_code == 400

    # Duplicate office_code also rejected on PUT update
    dup_upd = asgi_client.put(
        f"/api/organizations/branches/{br2['id']}",
        headers=admin_headers,
        json={"office_code": "TOR01"},
    )
    assert dup_upd.status_code == 409

    # Safe delete blocks deleting parent branch while child exists (409)
    assert (
        asgi_client.delete(
            f"/api/organizations/branches/{br1['id']}",
            headers=admin_headers,
        ).status_code
        == 409
    )

    # Safe delete blocks deleting brokerage while branches exist (409)
    assert (
        asgi_client.delete(
            f"/api/organizations/brokerages/{brok['id']}",
            headers=admin_headers,
        ).status_code
        == 409
    )

    # Delete child, then parent, then brokerage succeeds cleanly
    assert asgi_client.delete(f"/api/organizations/branches/{br2['id']}", headers=admin_headers).status_code == 200
    assert asgi_client.delete(f"/api/organizations/branches/{br1['id']}", headers=admin_headers).status_code == 200
    assert asgi_client.delete(f"/api/organizations/brokerages/{brok['id']}", headers=admin_headers).status_code == 200


def test_split_agreements_overlap_auto_close_sum_invariant_and_privacy(
    asgi_client, db, admin_headers, make_user,
):
    brok = models.Brokerage(name="Split Test Brokerage")
    db.session.add(brok)
    db.session.flush()
    branch = models.Branch(brokerage_id=brok.id, office_code="SPL01", name="Split Branch")
    db.session.add(branch)
    db.session.commit()

    agent_a = make_user(
        email="split-a@example.test",
        branch_id=branch.id,
        brokerage_id=brok.id,
        can_view_all_clients=False,
    )
    agent_b = make_user(
        email="split-b@example.test",
        branch_id=branch.id,
        brokerage_id=brok.id,
        can_view_all_clients=False,
    )
    headers_a = established_session_headers(agent_a)

    # 1. Create open-ended Brokerage NBS agreement (20%)
    ba1 = asgi_client.post(
        f"/api/organizations/branches/{branch.id}/agreements/brokerage",
        headers=admin_headers,
        json={
            "transaction_type": "NBS",
            "brokerage_percentage": 20,
            "effective_date": "2026-01-01",
        },
    )
    assert ba1.status_code == 201, ba1.text
    ba1_id = ba1.json()["agreement"]["id"]
    assert ba1.json()["agreement"]["branch_percentage"] == 80.0

    # 2. Overlapping NBS agreement rejected with 409 when auto_close_previous=False
    overlap = asgi_client.post(
        f"/api/organizations/branches/{branch.id}/agreements/brokerage",
        headers=admin_headers,
        json={
            "transaction_type": "NBS",
            "brokerage_percentage": 25,
            "effective_date": "2026-06-01",
            "auto_close_previous": False,
        },
    )
    assert overlap.status_code == 409

    # 3. With auto_close_previous=True, prior open-ended agreement closes on 2026-05-31
    ba2 = asgi_client.post(
        f"/api/organizations/branches/{branch.id}/agreements/brokerage",
        headers=admin_headers,
        json={
            "transaction_type": "NBS",
            "brokerage_percentage": 25,
            "effective_date": "2026-06-01",
            "auto_close_previous": True,
        },
    )
    assert ba2.status_code == 201, ba2.text
    assert ba2.json()["auto_closed_agreement_id"] == ba1_id

    db.session.expire_all()
    prev = db.session.get(models.BrokerageBranchAgreement, ba1_id)
    assert prev is not None
    assert prev.end_date.isoformat() == "2026-05-31"

    # 4. User split exceeding 100 - brokerage_percentage (25% + 80% = 105%) is rejected with 422
    too_high = asgi_client.post(
        f"/api/organizations/branches/{branch.id}/agreements/users",
        headers=admin_headers,
        json={
            "user_id": agent_a.id,
            "transaction_type": "NBS",
            "user_percentage": 80,
            "effective_date": "2026-06-01",
        },
    )
    assert too_high.status_code == 422

    # 5. Valid user splits (60% for A, 55% for B) succeed
    ua_a = asgi_client.post(
        f"/api/organizations/branches/{branch.id}/agreements/users",
        headers=admin_headers,
        json={
            "user_id": agent_a.id,
            "transaction_type": "NBS",
            "user_percentage": 60,
            "effective_date": "2026-06-01",
        },
    )
    assert ua_a.status_code == 201, ua_a.text
    ua_b = asgi_client.post(
        f"/api/organizations/branches/{branch.id}/agreements/users",
        headers=admin_headers,
        json={
            "user_id": agent_b.id,
            "transaction_type": "NBS",
            "user_percentage": 55,
            "effective_date": "2026-06-01",
        },
    )
    assert ua_b.status_code == 201, ua_b.text

    # 6. Raising brokerage % to 45% now conflicts with agent A's 60% (105% > 100%)
    ba2_id = ba2.json()["agreement"]["id"]
    raise_brok = asgi_client.put(
        f"/api/organizations/branches/{branch.id}/agreements/brokerage/{ba2_id}",
        headers=admin_headers,
        json={"brokerage_percentage": 45},
    )
    assert raise_brok.status_code == 422

    # 7. Privacy: agent A can read own commission agreements, NOT agent B's
    own_resp = asgi_client.get(
        f"/api/organizations/users/{agent_a.id}/commission-agreements",
        headers=headers_a,
    )
    assert own_resp.status_code == 200
    assert len(own_resp.json()["agreements"]) == 1

    other_resp = asgi_client.get(
        f"/api/organizations/users/{agent_b.id}/commission-agreements",
        headers=headers_a,
    )
    assert other_resp.status_code == 403

    # Branch detail for agent A hides agent B's private split rate
    branch_detail_a = asgi_client.get(
        f"/api/organizations/branches/{branch.id}",
        headers=headers_a,
    )
    assert branch_detail_a.status_code == 200
    visible_user_ids = {a["user_id"] for a in branch_detail_a.json()["user_agreements"]}
    assert visible_user_ids == {agent_a.id}


def test_user_branch_removal_preserves_corporate_brokerage(
    asgi_client, db, admin_headers, make_user,
):
    brok = models.Brokerage(name="Corp Brokerage")
    db.session.add(brok)
    db.session.flush()
    branch = models.Branch(brokerage_id=brok.id, office_code="CRP01", name="Corp Branch")
    db.session.add(branch)
    db.session.commit()

    corp_user = make_user(
        email="corp-exec@example.test",
        user_level="corporate",
        brokerage_id=brok.id,
        branch_id=None,
    )

    assign = asgi_client.post(
        f"/api/organizations/branches/{branch.id}/users/{corp_user.id}/assign",
        headers=admin_headers,
    )
    assert assign.status_code == 200

    remove = asgi_client.delete(
        f"/api/organizations/branches/{branch.id}/users/{corp_user.id}/remove",
        headers=admin_headers,
    )
    assert remove.status_code == 200

    db.session.expire_all()
    refreshed = db.session.get(models.User, corp_user.id)
    assert refreshed is not None
    assert refreshed.branch_id is None
    assert refreshed.brokerage_id == brok.id


def test_cross_brokerage_commission_branch_hijack_and_url_validation_blocked(
    asgi_client, db, admin_headers, make_user
):
    """M2-01, M2-02, M2-11: fail-closed commission brokerage checks, cross-brokerage branch move/manager blocked, URL scheme validated."""
    from app.services.auth.auth_service import generate_access_token

    brok_a = models.Brokerage(name="Brokerage Alpha")
    brok_b = models.Brokerage(name="Brokerage Beta")
    db.session.add_all([brok_a, brok_b])
    db.session.flush()
    branch_a = models.Branch(brokerage_id=brok_a.id, office_code="ALP01", name="Alpha Main")
    branch_b = models.Branch(brokerage_id=brok_b.id, office_code="BET01", name="Beta Main")
    db.session.add_all([branch_a, branch_b])
    db.session.flush()

    comm_role = models.Role(
        name="comm_mgr_test",
        description="Commission manager test role",
        permissions=["commissions.manage", "commissions.read", "organizations.read"],
    )
    db.session.add(comm_role)
    db.session.commit()

    # M2-01a: Non-admin with commissions.manage but brokerage_id=None must be denied (fail-closed)
    orphan_comm = make_user(
        email="orphan-comm@example.test",
        brokerage_id=None,
        branch_id=None,
        roles=[comm_role],
    )
    orphan_headers = {"Authorization": f"Bearer {generate_access_token(orphan_comm)}"}
    orphan_resp = asgi_client.post(
        f"/api/organizations/branches/{branch_a.id}/agreements/brokerage",
        headers=orphan_headers,
        json={
            "transaction_type": "NBS",
            "brokerage_percentage": 50.0,
            "branch_percentage": 50.0,
            "effective_date": "2026-01-01",
        },
    )
    assert orphan_resp.status_code == 403

    # M2-01b: Brokerage A commission admin cannot create a user agreement for a Brokerage B user
    comm_a = make_user(
        email="comm-alpha@example.test",
        brokerage_id=brok_a.id,
        branch_id=branch_a.id,
        roles=[comm_role],
    )
    agent_b = make_user(
        email="agent-beta@example.test",
        brokerage_id=brok_b.id,
        branch_id=branch_b.id,
    )
    comm_a_headers = {"Authorization": f"Bearer {generate_access_token(comm_a)}"}
    cross_create = asgi_client.post(
        f"/api/organizations/branches/{branch_a.id}/agreements/users",
        headers=comm_a_headers,
        json={
            "user_id": agent_b.id,
            "transaction_type": "NBS",
            "user_percentage": 50.0,
            "effective_date": "2026-01-01",
        },
    )
    assert cross_create.status_code == 403

    # M2-02: Brokerage A branch manager cannot move branch_a into brok_b or assign agent_b as manager
    mgr_a = make_user(
        email="mgr-alpha@example.test",
        brokerage_id=brok_a.id,
        branch_id=branch_a.id,
        user_level="branch_manager",
        can_manage_branches=True,
    )
    mgr_a_headers = {"Authorization": f"Bearer {generate_access_token(mgr_a)}"}
    hijack_brok = asgi_client.put(
        f"/api/organizations/branches/{branch_a.id}",
        headers=mgr_a_headers,
        json={"brokerage_id": brok_b.id},
    )
    assert hijack_brok.status_code == 403

    bad_mgr = asgi_client.put(
        f"/api/organizations/branches/{branch_a.id}",
        headers=mgr_a_headers,
        json={"manager_user_id": agent_b.id},
    )
    assert bad_mgr.status_code == 400

    # M2-11: javascript: / data: URLs rejected on brokerage website & logo_url
    bad_url = asgi_client.post(
        "/api/organizations/brokerages",
        headers=admin_headers,
        json={"name": "XSS Brokerage", "website": "javascript:alert(1)"},
    )
    assert bad_url.status_code == 422

    bad_logo = asgi_client.post(
        "/api/organizations/brokerages",
        headers=admin_headers,
        json={"name": "Data Logo Brokerage", "logo_url": "data:image/svg+xml,<svg/>"},
    )
    assert bad_logo.status_code == 422
