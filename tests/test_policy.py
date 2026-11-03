import models
from tests.factories import make_account, make_member, make_policy


def test_update_policy_insureds_full_replace(client, auth_headers, db):
    """Regression guard: PUT /policies/<id>/insureds must fully replace the
    named-insured list (add AND remove), matching PolicyInformationPanel.vue's
    save() behavior — see CODE_AUDIT_FINDINGS.md #1 for the related add-only bug
    in the auto-policy bind endpoint.
    """
    account = make_account(db)
    member1 = make_member(db, account, first_name="Alice")
    member2 = make_member(db, account, first_name="Bob")
    policy = make_policy(db, account)

    resp = client.put(
        f"/api/policies/{policy.id}/insureds",
        headers=auth_headers,
        json={"member_ids": [member1.id, member2.id], "version": policy.version},
    )
    assert resp.status_code == 200

    resp = client.get(f"/api/policies/{policy.id}/insureds", headers=auth_headers)
    member_ids = {row["member_id"] for row in resp.get_json()["data"]}
    assert member_ids == {member1.id, member2.id}

    # Replace with only member2 — member1 must be removed, not left dangling
    resp = client.put(
        f"/api/policies/{policy.id}/insureds",
        headers=auth_headers,
        json={"member_ids": [member2.id], "version": policy.version},
    )
    assert resp.status_code == 200

    resp = client.get(f"/api/policies/{policy.id}/insureds", headers=auth_headers)
    member_ids = {row["member_id"] for row in resp.get_json()["data"]}
    assert member_ids == {member2.id}


def test_update_policy_locked_fields_rejected_after_issue(client, auth_headers, db):
    account = make_account(db)
    import datetime

    policy = make_policy(db, account, issued_at=datetime.datetime(2026, 1, 1))

    resp = client.put(
        f"/api/policies/{policy.id}",
        headers=auth_headers,
        json={"premium": 9999, "version": policy.version},
    )
    assert resp.status_code == 400


def test_update_policy_stale_version_returns_conflict(client, auth_headers, db):
    """Regression guard: update_policy() now enforces optimistic locking —
    PolicyUpdateSchema explicitly accepts `version`, and
    check_version()/increment_version() are called. See
    design_docs/policy/POLICY_LIFECYCLE_MODULE_AUDIT.md finding #1.
    """
    account = make_account(db)
    policy = make_policy(db, account)
    original_version = policy.version

    resp = client.put(
        f"/api/policies/{policy.id}",
        headers=auth_headers,
        json={"premium": 500, "version": original_version + 99},
    )
    assert resp.status_code == 409
    body = resp.get_json()
    assert body["error"] == "Version conflict"
    assert body["current_version"] == original_version
    assert body["provided_version"] == original_version + 99

    # The returned opaque counter advances and is the token for the next save.
    resp = client.put(
        f"/api/policies/{policy.id}",
        headers=auth_headers,
        json={"premium": 500, "version": original_version},
    )
    assert resp.status_code == 200
    saved_version = resp.get_json()["version"]
    assert saved_version > original_version
    stale = client.put(
        f"/api/policies/{policy.id}",
        headers=auth_headers,
        json={"premium": 999, "version": original_version},
    )
    assert stale.status_code == 409
    assert stale.get_json()["current_version"] == saved_version
    assert stale.get_json()["provided_version"] == original_version
    assert db.session.get(models.PolicyTerm, policy.id).premium == 500
    current = client.put(
        f"/api/policies/{policy.id}",
        headers=auth_headers,
        json={"premium": 600, "version": saved_version},
    )
    assert current.status_code == 200
    assert current.get_json()["version"] > saved_version
    assert db.session.get(models.PolicyTerm, policy.id).premium == 600


def test_perform_action_blocks_double_cancel(client, auth_headers, db):
    """Regression guard: cancel (and every non-reinstate action) now requires
    is_active=True — applying it to an already-inactive policy must be
    rejected, not silently create a second XLC event. See
    POLICY_LIFECYCLE_MODULE_AUDIT.md finding #2.

    (The policy is seeded as already-cancelled directly, rather than cancelling
    it via a first /actions call, to avoid needing a full commission-agreement
    chain just to exercise the state-machine guard.)
    """
    import datetime

    account = make_account(db)
    policy = make_policy(
        db, account,
        issued_at=datetime.datetime(2026, 1, 1),
        is_active=False,
        policy_status="cancelled",
    )

    resp = client.post(
        f"/api/policies/{policy.id}/actions",
        headers=auth_headers,
        json={"action": "cancel", "start_date": "2026-06-02", "version": policy.version},
    )
    assert resp.status_code == 400
    assert "not currently active" in resp.get_json()["error"]


def test_perform_action_blocks_reinstate_on_superseded_renewed_term(client, auth_headers, db):
    """Regression guard: an old term superseded by a later renewal
    (policy_status='renewed') must never be reinstated — doing so would
    create two simultaneously-active Policy rows sharing one policy_number.
    See POLICY_LIFECYCLE_MODULE_AUDIT.md finding #2.
    """
    import datetime

    account = make_account(db)
    old_term = make_policy(
        db, account,
        issued_at=datetime.datetime(2025, 1, 1),
        is_active=False,
        policy_status="renewed",
    )

    resp = client.post(
        f"/api/policies/{old_term.id}/actions",
        headers=auth_headers,
        json={"action": "reinstate", "start_date": "2026-06-01", "version": old_term.version},
    )
    assert resp.status_code == 400
    assert "superseded" in resp.get_json()["error"]


def test_perform_action_commission_error_returns_400_not_500(client, auth_headers, db, test_user):
    """Regression guard: a missing commission agreement during perform_action()
    must surface as a clean 400 (via PolicyLifecycleError), not an unhandled
    500. Verified empirically — CommissionCalculationError is already wrapped
    in every call site inside policy_lifecycle_service.py. See
    POLICY_LIFECYCLE_MODULE_AUDIT.md finding #6 (confirmed non-issue)."""
    import datetime

    account = make_account(db)
    policy = make_policy(
        db, account,
        issued_at=datetime.datetime(2026, 1, 1),
        writing_user_id=test_user.id, branch_id=test_user.branch_id,
    )

    resp = client.post(
        f"/api/policies/{policy.id}/actions",
        headers=auth_headers,
        json={
            "action": "policy_change", "premium": 100, "statement_month": "2026-02",
            "version": policy.version,
        },
    )
    assert resp.status_code == 400
    assert "Commission calculation failed" in resp.get_json()["error"]


def test_delete_only_term_in_chain_also_deletes_identity(client, auth_headers, db):
    """Regression guard: deleting a quote that is the only PolicyTerm in its
    Policy identity chain must not raise a ForeignKeyViolation/NotNullViolation.
    `Policy.current_term_id` <-> `PolicyTerm.policy_id` is a mutually-dependent
    FK pair — the route must delete the term (and flush) before deleting the
    now-orphaned identity, rather than relying on the ORM to infer order.
    """
    account = make_account(db)
    policy = make_policy(db, account)
    identity_id = policy.policy_id

    resp = client.delete(
        f"/api/policies/{policy.id}", headers=auth_headers, json={"version": policy.version},
    )
    assert resp.status_code == 204

    assert models.PolicyTerm.query.get(policy.id) is None
    assert models.Policy.query.get(identity_id) is None
