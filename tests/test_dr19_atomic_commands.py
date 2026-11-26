import models
from tests.factories import make_home_policy, make_member
from tests.test_financial_history import commissioned, issue
from tests.test_policy_projection import quote_payload


def test_account_and_initial_members_are_created_in_one_transaction(
    asgi_client, auth_headers, db, test_user,
):
    payload = {
        "customer_code": "912301",
        "branch_id": test_user.branch_id,
        "customer_type": "personal",
        "name": "Atomic Account",
        "members": [{
            "member_type": "insured",
            "relationship": "primary",
            "is_primary": True,
            "first_name": "Primary",
            "last_name": "Insured",
            "phones": [],
            "emails": [],
            "addresses": [],
        }],
    }
    response = asgi_client.post("/api/accounts", headers=auth_headers, json=payload)

    assert response.status_code == 201, response.json()
    account = db.session.get(models.Account, "912301")
    assert account is not None
    link = models.AccountMemberLink.query.filter_by(
        customer_code=account.customer_code,
    ).one()
    assert link.member.first_name == "Primary"
    retry = asgi_client.post("/api/accounts", headers=auth_headers, json=payload)
    assert retry.status_code == 409
    assert retry.json()["success"] is False
    assert "already exists" in retry.json()["message"].lower()
    assert models.AccountMemberLink.query.filter_by(customer_code="912301").count() == 1


def test_account_creation_rolls_back_when_an_initial_member_is_invalid(
    asgi_client, auth_headers, db, test_user,
):
    response = asgi_client.post("/api/accounts", headers=auth_headers, json={
        "customer_code": "912302",
        "branch_id": test_user.branch_id,
        "customer_type": "personal",
        "name": "Atomic Account",
        "members": [
            {
                "member_type": "insured",
                "relationship": "primary",
                "is_primary": True,
                "first_name": "Temporary",
                "last_name": "Member",
            },
            {"member_id": 999999, "member_type": "insured"},
        ],
    })

    assert response.status_code == 422, response.json()
    body = response.json()
    assert body["success"] is False
    assert body["error"] == "Validation failed"
    assert body["message"] == "The Account and its initial Members were not saved."
    assert body["details"]
    assert db.session.get(models.Account, "912302") is None
    assert models.AccountMember.query.count() == 0


def test_policy_creation_sets_named_insureds_atomically(
    client, db, commissioned,
):
    term, _, _, headers = commissioned
    member = make_member(db, term.account_rel, first_name="Named", last_name="Insured")

    response = client.post("/api/policies", headers=headers, json={
        **quote_payload(term),
        "named_insured_ids": [member.id],
    })

    assert response.status_code == 201, response.get_json()
    created = db.session.get(models.PolicyTerm, response.get_json()["id"])
    assert [row.member_id for row in created.policy_insureds] == [member.id]


def test_policy_create_retry_cannot_duplicate_the_term(client, db, commissioned):
    term, _, _, headers = commissioned
    payload = quote_payload(term)

    first = client.post("/api/policies", headers=headers, json=payload)
    before_retry = models.PolicyTerm.query.count()
    retry = client.post("/api/policies", headers=headers, json=payload)

    assert first.status_code == 201, first.get_json()
    assert retry.status_code == 409, retry.get_json()
    assert retry.get_json()["success"] is False
    assert "already in use" in retry.get_json()["message"].lower()
    assert models.PolicyTerm.query.count() == before_retry


def test_policy_creation_rolls_back_when_a_named_insured_is_missing(
    client, db, commissioned,
):
    term, _, _, headers = commissioned
    before = models.PolicyTerm.query.count(), models.Policy.query.count()

    response = client.post("/api/policies", headers=headers, json={
        **quote_payload(term),
        "named_insured_ids": [999999],
    })

    assert response.status_code == 422, response.get_json()
    assert (models.PolicyTerm.query.count(), models.Policy.query.count()) == before


def test_event_edit_and_named_insureds_roll_back_together(client, db, commissioned):
    term, _, _, headers = commissioned
    assert issue(client, term, headers).status_code == 200
    event = models.PolicyTransaction.query.filter_by(
        policy_id=term.id, transaction_type="NBS",
    ).one()
    before_version = term.version
    before_premium = event.premium

    response = client.put(f"/api/policy-events/{event.id}", headers=headers, json={
        "version": before_version,
        "premium": 1200,
        "statement_month": "2026-02",
        "member_ids": [999999],
    })

    assert response.status_code == 422, response.get_json()
    db.session.expire_all()
    assert term.version == before_version
    assert event.premium == before_premium
    assert models.PolicyInsured.query.filter_by(policy_id=term.id).count() == 0


def test_event_edit_and_named_insureds_commit_together(client, db, commissioned):
    term, _, _, headers = commissioned
    assert issue(client, term, headers).status_code == 200
    member = make_member(db, term.account_rel, first_name="Named", last_name="Insured")
    event = models.PolicyTransaction.query.filter_by(
        policy_id=term.id, transaction_type="NBS",
    ).one()
    before_version = term.version
    payload = {
        "version": before_version,
        "premium": 1200,
        "statement_month": "2026-02",
        "member_ids": [member.id],
    }

    response = client.put(f"/api/policy-events/{event.id}", headers=headers, json=payload)

    assert response.status_code == 200, response.get_json()
    retry = client.put(f"/api/policy-events/{event.id}", headers=headers, json=payload)
    assert retry.status_code == 409
    db.session.expire_all()
    assert event.premium == 1200
    assert [row.member_id for row in event.policy.policy_insureds] == [member.id]


def _link_home_policy(db, term):
    home = make_home_policy(
        db,
        policy_number=term.policy_number,
        insured_name=term.account_rel.name,
        linked_policy_id=term.id,
        client_customer_code=term.client_customer_code,
        branch_id=term.branch_id,
    )
    term.home_policy_id = home.id
    db.session.commit()
    return home


def _home_bind_payload(version):
    return {
        "change": {
            "after_state": {"policy_type": "homeowner", "risk_address": "10 Main Street"},
            "effective_date": "2026-03-01",
            "generate_document": False,
        },
        "policy_action": {
            "action": "policy_change",
            "version": version,
            "start_date": "2026-03-01",
            "premium": None,
            "statement_month": "2026-03",
        },
    }


def test_home_change_and_bind_roll_back_together_on_policy_action_failure(
    client, db, commissioned,
):
    term, _, _, headers = commissioned
    home = _link_home_policy(db, term)
    before_version = term.version

    response = client.post(
        f"/api/home-policy/{home.id}/changes/bind",
        headers=headers,
        json=_home_bind_payload(before_version),
    )

    assert response.status_code == 400, response.get_json()
    db.session.expire_all()
    assert models.HomePolicyDetail.query.filter_by(home_policy_id=home.id).first() is None
    assert models.HomePolicyChangeLog.query.filter_by(home_policy_id=home.id).count() == 0
    assert models.PolicyTransaction.query.filter_by(policy_id=term.id).count() == 0
    assert term.version == before_version


def test_home_change_and_policy_bind_commit_as_one_command(client, db, commissioned):
    term, _, _, headers = commissioned
    home = _link_home_policy(db, term)
    assert issue(client, term, headers).status_code == 200
    db.session.expire_all()
    payload = _home_bind_payload(term.version)

    response = client.post(
        f"/api/home-policy/{home.id}/changes/bind",
        headers=headers,
        json=payload,
    )

    assert response.status_code == 200, response.get_json()
    retry = client.post(
        f"/api/home-policy/{home.id}/changes/bind",
        headers=headers,
        json=payload,
    )
    assert retry.status_code == 409
    log_data = response.get_json()["data"]
    event = db.session.get(models.PolicyTransaction, log_data["linked_policy_event_id"])
    detail = models.HomePolicyDetail.query.filter_by(home_policy_id=home.id).one()
    assert event.transaction_type == "PCH"
    assert detail.risk_address == "10 Main Street"
    assert models.HomePolicyChangeLog.query.filter_by(
        id=log_data["id"], linked_policy_event_id=event.id,
    ).one()
