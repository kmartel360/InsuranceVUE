"""HTTP regressions for the first Member/Account/Policy safety batch."""

from datetime import date
import json

import pytest

import models
from tests.auth_support import established_session_headers
from tests.factories import (
    make_account, make_auto_policy, make_home_policy, make_branch, make_member, make_policy,
    make_policy_event,
)


def headers_for(user):
    return established_session_headers(user)


def test_account_detail_edit_roundtrip_preserves_all_drawer_fields(asgi_client, db, make_user):
    branch = make_branch(db)
    agent = make_user(branch_id=branch.id, brokerage_id=branch.brokerage_id, user_level="agent")
    headers = headers_for(agent)
    fields = dict(
        notes="Keep these notes", brokerage_id=branch.brokerage_id,
        branch_id=branch.id, writing_user_id=agent.id,
        is_prospect=True, source="referral", follow_up_date=date(2026, 12, 1),
        do_not_solicit=True, estimated_annual_premium=1234,
    )
    account = make_account(db, **fields)
    detail = asgi_client.get(f"/api/accounts/{account.customer_code}", headers=headers).json()
    payload = {key: detail.get(key) for key in fields}
    payload["version"] = detail["version"]
    response = asgi_client.put(f"/api/accounts/{account.customer_code}", headers=headers, json=payload)
    assert response.status_code == 200
    db.session.expire_all()
    reloaded = db.session.get(models.Account, account.customer_code)
    for key, value in fields.items():
        assert getattr(reloaded, key) == value
    assert asgi_client.get(f"/api/accounts/{account.customer_code}", headers=headers).status_code == 200


def test_agent_creates_visible_owned_account_and_can_link_and_edit(asgi_client, db, make_user):
    branch = make_branch(db)
    agent = make_user(branch_id=branch.id, brokerage_id=branch.brokerage_id, user_level="agent")
    headers = headers_for(agent)
    response = asgi_client.post("/api/accounts", headers=headers, json={
        "customer_code": "112233", "name": "Owned Account",
    })
    assert response.status_code == 201
    data = response.json()
    assert (data["branch_id"], data["brokerage_id"], data["writing_user_id"]) == (
        branch.id, branch.brokerage_id, agent.id,
    )
    assert asgi_client.get("/api/accounts/112233", headers=headers).status_code == 200
    linked = asgi_client.post("/api/accounts/112233/members", headers=headers, json={
        "first_name": "New", "last_name": "Member", "member_type": "insured", "is_primary": True,
        "account_version": data["version"],
    })
    assert linked.status_code == 201
    assert asgi_client.put("/api/accounts/112233", headers=headers, json={
        "notes": "Edited", "version": linked.json()["data"]["account_version"],
    }).status_code == 200


@pytest.mark.parametrize("kind", ["agent", "corporate", "admin"])
def test_creation_requires_resolvable_branch(asgi_client, db, make_user, kind):
    user = make_user(user_level=kind, is_admin=kind == "admin")
    response = asgi_client.post("/api/accounts", headers=headers_for(user), json={
        "customer_code": "112233", "name": "Unowned",
    })
    assert response.status_code == 422
    assert db.session.get(models.Account, "112233") is None


def test_creation_rejection_keeps_its_structured_error_body(asgi_client, db, make_user):
    user = make_user(user_level="agent")
    response = asgi_client.post("/api/accounts", headers=headers_for(user), json={
        "customer_code": "112233", "name": "Unowned",
    })
    body = response.json()
    assert response.status_code == 422
    assert body["success"] is False
    assert body["error"] == "Validation failed"
    assert body["message"]
    assert isinstance(body["details"], dict) and body["details"]
    assert db.session.get(models.Account, "112233") is None


@pytest.mark.parametrize("assignment", ["foreign_branch", "wrong_brokerage", "missing_writer", "foreign_writer"])
def test_creation_rejects_invalid_or_out_of_scope_assignment(asgi_client, db, make_user, assignment):
    branch, other = make_branch(db), make_branch(db)
    agent = make_user(branch_id=branch.id, brokerage_id=branch.brokerage_id, user_level="agent")
    foreign = make_user(email="foreign@example.com", branch_id=other.id, brokerage_id=other.brokerage_id)
    fields = {
        "foreign_branch": {"branch_id": other.id},
        "wrong_brokerage": {"brokerage_id": other.brokerage_id},
        "missing_writer": {"writing_user_id": 999999},
        "foreign_writer": {"writing_user_id": foreign.id},
    }[assignment]
    response = asgi_client.post("/api/accounts", headers=headers_for(agent), json={
        "customer_code": "112233", "name": "Invalid assignment", **fields,
    })
    assert response.status_code in (403, 422)
    assert db.session.get(models.Account, "112233") is None


@pytest.mark.parametrize("kind", ["admin", "corporate", "shared_agent"])
def test_explicit_in_scope_creation_assignment(asgi_client, db, make_user, kind):
    branch = make_branch(db)
    user = make_user(
        is_admin=kind == "admin", user_level="corporate" if kind == "corporate" else "agent",
        brokerage_id=branch.brokerage_id,
        accessible_branch_ids=[branch.id] if kind == "shared_agent" else None,
    )
    response = asgi_client.post("/api/accounts", headers=headers_for(user), json={
        "customer_code": "112233", "name": "Explicit branch", "branch_id": branch.id,
    })
    assert response.status_code == 201
    assert asgi_client.get("/api/accounts/112233", headers=headers_for(user)).status_code == 200


def test_duplicate_creation_cannot_mutate_an_existing_account(asgi_client, auth_headers, db):
    account = make_account(db, notes="Original notes")
    response = asgi_client.post("/api/accounts", headers=auth_headers, json={
        "customer_code": account.customer_code, "name": "Replacement", "notes": "Changed",
    })
    assert response.status_code == 409
    db.session.expire_all()
    assert account.notes == "Original notes"
    assert account.name != "Replacement"


@pytest.fixture
def insured_context(db):
    account = make_account(db)
    term = make_policy(db, account=account)
    original = make_member(db, account)
    replacement = make_member(db, account)
    row = models.PolicyInsured(policy_id=term.id, member_id=original.id, role="secondary_insured")
    db.session.add(row)
    db.session.commit()
    return term.id, row.id, original.id, replacement.id


@pytest.mark.parametrize("payload", [
    {}, {"member_ids": None}, {"member_ids": "invalid"}, {"member_ids": [True]},
    {"member_ids": ["1"]}, {"member_ids": [0]}, {"member_ids": [-1]},
    {"member_ids": [999999]}, [], None,
])
def test_invalid_insured_replacement_preserves_existing_rows(client, auth_headers, db, insured_context, payload):
    term, row, original, replacement = insured_context
    response = client.put(
        f"/api/policies/{term}/insureds", headers=auth_headers,
        data=json.dumps(payload), content_type="application/json",
    )
    assert response.status_code in (400, 422)
    db.session.expire_all()
    stored = models.PolicyInsured.query.filter_by(policy_id=term).one()
    assert (stored.id, stored.member_id, stored.role) == (row, original, "secondary_insured")


def test_mixed_and_duplicate_insured_ids_do_not_replace_any_rows(client, auth_headers, db, insured_context):
    term, row, original, replacement = insured_context
    for ids in ([replacement, 999999], [replacement, replacement]):
        response = client.put(f"/api/policies/{term}/insureds", headers=auth_headers, json={"member_ids": ids})
        assert response.status_code == 422
        db.session.expire_all()
        assert models.PolicyInsured.query.filter_by(policy_id=term).one().id == row


def test_valid_insured_replacement_and_explicit_empty_list(client, auth_headers, db, insured_context):
    term, row, original, replacement = insured_context
    response = client.put(f"/api/policies/{term}/insureds", headers=auth_headers, json={
        "member_ids": [replacement], "version": db.session.get(models.PolicyTerm, term).version,
    })
    assert response.status_code == 200
    assert response.get_json() == {"success": True, "count": 1, "failed": []}
    assert models.PolicyInsured.query.filter_by(policy_id=term).one().member_id == replacement
    assert client.put(f"/api/policies/{term}/insureds", headers=auth_headers, json={
        "member_ids": [], "version": db.session.get(models.PolicyTerm, term).version,
    }).status_code == 200
    assert models.PolicyInsured.query.filter_by(policy_id=term).count() == 0


def test_insured_replacement_rolls_back_if_audit_fails(
    client, auth_headers, db, insured_context, monkeypatch,
):
    from app.services.policy import policy_insured_service

    term, row, original, replacement = insured_context

    def fail_audit(*args, **kwargs):
        raise RuntimeError("Injected audit failure")

    monkeypatch.setattr(policy_insured_service, "create_audit_log", fail_audit)
    response = client.put(f"/api/policies/{term}/insureds", headers=auth_headers, json={
        "member_ids": [replacement], "version": db.session.get(models.PolicyTerm, term).version,
    })
    assert response.status_code == 500
    db.session.expire_all()
    assert models.PolicyInsured.query.filter_by(policy_id=term).one().id == row


@pytest.mark.parametrize("kind", ["auto", "home"])
@pytest.mark.parametrize("ids", [[999999], [True], [1, 1], None])
@pytest.mark.parametrize("linked", [True, False])
def test_bind_insured_replacement_rejects_bad_lists_without_changing_quote(
    client, auth_headers, db, kind, ids, linked,
):
    account = make_account(db)
    shell_factory = make_auto_policy if kind == "auto" else make_home_policy
    shell = shell_factory(db, client_customer_code=account.customer_code)
    term = None
    if linked:
        term = make_policy(db, account=account, policy_status="pending", premium=100)
        shell.linked_policy_id = term.id
        member = make_member(db, account)
        db.session.add(models.PolicyInsured(policy_id=term.id, member_id=member.id))
        db.session.commit()
    count_before = models.PolicyTerm.query.count()
    identity_count = models.Policy.query.count()
    response = client.post(f"/api/{kind}-policy/{shell.id}/bind", headers=auth_headers, json={
        "named_insured_ids": ids, "premium": 777,
    })
    assert response.status_code == 422
    db.session.expire_all()
    assert shell.policy_status == "quote"
    assert models.PolicyTerm.query.count() == count_before
    assert models.Policy.query.count() == identity_count
    if term:
        assert term.premium == 100
        assert models.PolicyInsured.query.filter_by(policy_id=term.id).count() == 1


@pytest.mark.parametrize("kind", ["auto", "home"])
@pytest.mark.parametrize("selection", ["replace", "clear", "omit"])
def test_bind_insured_selection_success_and_omission_preserve_contract(
    client, auth_headers, db, kind, selection, test_user, monkeypatch,
):
    monkeypatch.setattr(
        'app.services.policy.policy_lifecycle_service.CommissionCalculator.calculate_for_transaction',
        lambda **kwargs: [],
    )
    account = make_account(db)
    original, replacement = make_member(db, account), make_member(db, account)
    term = make_policy(
        db, account=account, policy_status="pending", premium=100,
        writing_user_id=test_user.id, branch_id=test_user.branch_id,
    )
    make_policy_event(db, term)
    shell_factory = make_auto_policy if kind == "auto" else make_home_policy
    shell = shell_factory(db, client_customer_code=account.customer_code, linked_policy_id=term.id)
    db.session.add(models.PolicyInsured(policy_id=term.id, member_id=original.id, role="secondary_insured"))
    db.session.commit()
    payload = {} if selection == "omit" else {
        "named_insured_ids": [replacement.id] if selection == "replace" else [],
    }
    payload["version"] = term.version
    response = client.post(f"/api/{kind}-policy/{shell.id}/bind", headers=auth_headers, json=payload)
    assert response.status_code == 200, response.get_json()
    rows = models.PolicyInsured.query.filter_by(policy_id=term.id).all()
    expected = {
        "replace": [(replacement.id, "named_insured")],
        "clear": [],
        "omit": [(original.id, "secondary_insured")],
    }[selection]
    assert [(row.member_id, row.role) for row in rows] == expected


@pytest.mark.parametrize("kind", ["auto", "home"])
@pytest.mark.parametrize("linked", [False, True])
def test_bind_requires_a_current_aggregate_version(client, auth_headers, db, kind, linked):
    account = make_account(db)
    shell_factory = make_auto_policy if kind == "auto" else make_home_policy
    term = make_policy(db, account=account, policy_status="pending", premium=100) if linked else None
    shell = shell_factory(
        db, client_customer_code=account.customer_code,
        linked_policy_id=term.id if term else None,
    )
    path = f"/api/{kind}-policy/{shell.id}/bind"

    missing = client.post(path, headers=auth_headers, json={})
    assert missing.status_code == 422
    stale = client.post(path, headers=auth_headers, json={"version": 999999})
    assert stale.status_code == 409
    db.session.expire_all()
    assert shell.policy_status == "quote"
    if term:
        assert term.issued_at is None


@pytest.mark.parametrize("kind", ["auto", "home"])
def test_unlinked_bind_accepts_current_quote_version(
    client, auth_headers, db, kind, test_user, monkeypatch,
):
    monkeypatch.setattr(
        "app.services.policy.policy_lifecycle_service.CommissionCalculator.calculate_for_transaction",
        lambda **kwargs: [],
    )
    account = make_account(db)
    shell_factory = make_auto_policy if kind == "auto" else make_home_policy
    shell = shell_factory(
        db, client_customer_code=account.customer_code, premium=100,
        branch_id=test_user.branch_id,
    )

    response = client.post(
        f"/api/{kind}-policy/{shell.id}/bind",
        headers=auth_headers,
        json={"version": shell.version},
    )

    assert response.status_code == 200, response.get_json()
    assert response.get_json()["data"]["policy_status"] == "active"
    assert response.get_json()["data"]["linked_policy_id"] is not None


@pytest.mark.parametrize("invalid", [
    {"transaction_type": "UNKNOWN"},
    {"premium": "not-a-number"},
    {"commission_rate": "1.01"},
    {"statement_month": "2026-13"},
    {"expiry_date": "2026-01-01"},
])
def test_policy_event_create_rejects_invalid_domain_values_before_mutation(
    client, auth_headers, db, invalid,
):
    payload = {
        "transaction_type": "NBS",
        "client_customer_code": "123456",
        "policy_number": "DR14-INVALID",
        "insurance_company_id": 1,
        "line_of_business_id": 1,
        "start_date": "2026-01-01",
        "expiry_date": "2027-01-01",
        "premium": "100.00",
        "statement_month": "2026-01",
        **invalid,
    }
    count_before = models.PolicyTransaction.query.count()

    response = client.post("/api/policy-events", headers=auth_headers, json=payload)

    assert response.status_code == 422
    assert models.PolicyTransaction.query.count() == count_before


@pytest.mark.parametrize("bound,removed", [(False, False), (True, False), (True, True)])
def test_member_driver_roles_use_correct_model_and_identifier(asgi_client, auth_headers, db, bound, removed):
    account = make_account(db)
    member = make_member(db, account)
    shell = make_auto_policy(db, client_customer_code=account.customer_code)
    term = None
    if bound:
        make_policy(db, account=account)
        term = make_policy(db, account=account, auto_policy_id=shell.id)
        shell.linked_policy_id = term.id
        db.session.add(models.PolicyInsured(policy_id=term.id, member_id=member.id))
    db.session.add(models.AutoDriver(
        auto_policy_id=shell.id, member_id=member.id, first_name="Jane", last_name="Doe",
        added_date=date(2026, 1, 1), removed_date=date(2026, 2, 1) if removed else None,
        role=None,
    ))
    db.session.commit()
    term_id = term.id if term else None
    shell_id = shell.id
    account_name = account.name
    response = asgi_client.get(f"/api/members/{member.id}", headers=auth_headers)
    assert response.status_code == 200
    roles = response.json()["data"]["policy_roles"]
    driver = next(role for role in roles if role["role_type"] == "driver")
    assert driver["policy_id"] == term_id
    assert driver["auto_policy_id"] == shell_id
    assert driver["policy_kind"] == ("policy_term" if term_id else "auto_policy")
    assert driver["role"] == "driver"
    assert driver["is_active"] == (bound and not removed)
    assert driver["client_name"] == account_name
    assert driver["removed_date"] == ("2026-02-01" if removed else None)


def test_standalone_driver_member_without_account_is_serialized(asgi_client, auth_headers, db):
    member = models.AccountMember(first_name="Driver", last_name="Only")
    shell = make_auto_policy(db)
    db.session.add(member)
    db.session.flush()
    db.session.add(models.AutoDriver(
        auto_policy_id=shell.id, member_id=member.id, first_name="Driver", last_name="Only",
        added_date=date(2026, 1, 1), role="principal",
    ))
    db.session.commit()
    shell_id = shell.id
    response = asgi_client.get(f"/api/members/{member.id}", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["accounts"] == []
    assert data["policy_roles"][0]["customer_code"] is None
    assert data["policy_roles"][0]["auto_policy_id"] == shell_id
