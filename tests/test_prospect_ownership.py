"""Prospect-backed Accounts must use the normal Account ownership contract."""

import json

import pytest

import models
from tests.auth_support import established_session_headers as headers_for
from tests.factories import make_account, make_branch


def test_prospect_creation_defaults_to_creator_ownership_and_audits(client, db, make_user):
    branch = make_branch(db)
    agent = make_user(branch_id=branch.id, brokerage_id=branch.brokerage_id, user_level="agent")
    response = client.post("/api/prospects", headers=headers_for(agent), json={"name": "New prospect"})
    assert response.status_code == 201, response.get_json()
    account = db.session.query(models.Account).one()
    assert (account.brokerage_id, account.branch_id, account.writing_user_id) == (
        branch.brokerage_id, branch.id, agent.id,
    )
    audit = db.session.query(models.AuditLog).filter_by(
        entity_type="account", entity_id=account.customer_code, operation="create",
    ).one()
    assert audit.operator == agent.email
    assert json.loads(audit.changes)["ownership"]["writing_user_id"] == agent.id


@pytest.mark.parametrize("case", [
    "no_branch", "inactive_branch", "foreign_branch", "wrong_brokerage",
    "foreign_writer", "inactive_writer", "missing_writer", "zero_writer", "string_branch",
])
def test_prospect_creation_rejects_invalid_ownership_without_rows(client, db, make_user, case):
    branch, other = make_branch(db), make_branch(db)
    agent = make_user(
        branch_id=None if case == "no_branch" else branch.id,
        brokerage_id=branch.brokerage_id, user_level="agent",
    )
    writer = make_user(email="other@example.com", branch_id=other.id, brokerage_id=other.brokerage_id)
    if case == "inactive_branch":
        branch.is_active = False
        db.session.commit()
    if case == "inactive_writer":
        writer.branch_id, writer.brokerage_id, writer.active = branch.id, branch.brokerage_id, False
        db.session.commit()
    payload = {
        "foreign_branch": {"branch_id": other.id},
        "wrong_brokerage": {"brokerage_id": other.brokerage_id},
        "foreign_writer": {"assigned_user_id": writer.id},
        "inactive_writer": {"writing_user_id": writer.id},
        "missing_writer": {"writing_user_id": 999999},
        "zero_writer": {"assigned_user_id": 0},
        "string_branch": {"branch_id": str(branch.id)},
    }.get(case, {})
    response = client.post("/api/prospects", headers=headers_for(agent), json={
        "name": "Must not save", **payload,
    })
    assert response.status_code == 422, response.get_json()
    assert db.session.query(models.Account).count() == 0
    assert db.session.query(models.AuditLog).filter_by(entity_type="account", operation="create").count() == 0


def test_prospect_creation_preserves_assigned_user_alias(client, db, make_user):
    branch = make_branch(db)
    admin = make_user(is_admin=True, branch_id=branch.id, brokerage_id=branch.brokerage_id)
    writer = make_user(email="writer@example.com", branch_id=branch.id, brokerage_id=branch.brokerage_id)
    response = client.post("/api/prospects", headers=headers_for(admin), json={
        "name": "Assigned prospect", "branch_id": branch.id, "assigned_user_id": writer.id,
    })
    assert response.status_code == 201, response.get_json()
    assert db.session.query(models.Account).one().writing_user_id == writer.id


@pytest.mark.parametrize(("route", "field"), [
    ("accounts", "branch_id"), ("accounts", "brokerage_id"), ("accounts", "writing_user_id"),
    ("prospects", "branch_id"), ("prospects", "brokerage_id"), ("prospects", "writing_user_id"),
    ("prospects", "assigned_user_id"),
])
def test_edits_cannot_clear_ownership(client, db, make_user, route, field):
    branch = make_branch(db)
    agent = make_user(branch_id=branch.id, brokerage_id=branch.brokerage_id, user_level="agent")
    account = make_account(
        db, is_prospect=True, branch_id=branch.id, brokerage_id=branch.brokerage_id,
        writing_user_id=agent.id, notes="Original",
    )
    expected_version = account.version
    response = client.put(
        f"/api/{route}/{account.customer_code}", headers=headers_for(agent),
        json={field: None, "notes": "Must roll back", "version": expected_version},
    )
    assert response.status_code == 422, response.get_json()
    db.session.expire_all()
    assert (account.branch_id, account.brokerage_id, account.writing_user_id, account.notes, account.version) == (
        branch.id, branch.brokerage_id, agent.id, "Original", expected_version,
    )


@pytest.mark.parametrize("route", ["accounts", "prospects"])
def test_valid_writer_reassignment_is_audited(client, db, make_user, route):
    branch = make_branch(db)
    agent = make_user(branch_id=branch.id, brokerage_id=branch.brokerage_id, user_level="agent")
    writer = make_user(email="writer@example.com", branch_id=branch.id, brokerage_id=branch.brokerage_id)
    account = make_account(
        db, is_prospect=True, branch_id=branch.id, brokerage_id=branch.brokerage_id,
        writing_user_id=agent.id,
    )
    response = client.put(
        f"/api/{route}/{account.customer_code}", headers=headers_for(agent),
        json={"writing_user_id": writer.id, "version": account.version},
    )
    assert response.status_code == 200, response.get_json()
    db.session.expire_all()
    assert account.writing_user_id == writer.id
    audit = db.session.query(models.AuditLog).filter_by(
        entity_type="account", entity_id=account.customer_code, operation="update",
    ).one()
    assert json.loads(audit.changes)["writing_user_id"] == {"old": agent.id, "new": writer.id}


@pytest.mark.parametrize("route", ["accounts", "prospects"])
def test_unrelated_edit_does_not_assign_legacy_owner(client, db, make_user, route):
    admin = make_user(is_admin=True)
    account = make_account(db, is_prospect=True)
    response = client.put(
        f"/api/{route}/{account.customer_code}", headers=headers_for(admin),
        json={"notes": "Keep unowned", "version": account.version, "writing_user_id": None},
    )
    assert response.status_code == 200, response.get_json()
    db.session.expire_all()
    assert (account.branch_id, account.brokerage_id, account.writing_user_id) == (None, None, None)


@pytest.mark.parametrize("route", ["accounts", "prospects"])
@pytest.mark.parametrize("case", ["foreign_branch", "wrong_brokerage", "foreign_writer", "missing_writer"])
def test_edits_reject_invalid_ownership_without_partial_save(client, db, make_user, route, case):
    branch, other = make_branch(db), make_branch(db)
    agent = make_user(branch_id=branch.id, brokerage_id=branch.brokerage_id, user_level="agent")
    foreign = make_user(email="foreign@example.com", branch_id=other.id, brokerage_id=other.brokerage_id)
    account = make_account(
        db, is_prospect=True, branch_id=branch.id, brokerage_id=branch.brokerage_id,
        writing_user_id=agent.id, notes="Original",
    )
    fields = {
        "foreign_branch": {"branch_id": other.id, "brokerage_id": other.brokerage_id, "writing_user_id": foreign.id},
        "wrong_brokerage": {"brokerage_id": other.brokerage_id},
        "foreign_writer": {"writing_user_id": foreign.id},
        "missing_writer": {"writing_user_id": 999999},
    }[case]
    response = client.put(
        f"/api/{route}/{account.customer_code}", headers=headers_for(agent),
        json={**fields, "notes": "Must roll back", "version": account.version},
    )
    assert response.status_code == 422, response.get_json()
    db.session.expire_all()
    assert (account.branch_id, account.brokerage_id, account.writing_user_id, account.notes) == (
        branch.id, branch.brokerage_id, agent.id, "Original",
    )
    assert db.session.query(models.AuditLog).filter_by(entity_type="account", operation="update").count() == 0


def test_prospect_rejects_conflicting_writer_aliases(client, db, make_user):
    branch = make_branch(db)
    agent = make_user(branch_id=branch.id, brokerage_id=branch.brokerage_id)
    writer = make_user(email="writer@example.com", branch_id=branch.id, brokerage_id=branch.brokerage_id)
    response = client.post("/api/prospects", headers=headers_for(agent), json={
        "name": "Ambiguous", "writing_user_id": agent.id, "assigned_user_id": writer.id,
    })
    assert response.status_code == 422, response.get_json()
    assert db.session.query(models.Account).count() == 0
