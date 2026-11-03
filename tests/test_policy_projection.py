"""Approved latest-recorded projection and command-only edit invariants."""

from datetime import date
from decimal import Decimal

import pytest
from marshmallow import ValidationError

import models
from app.api.schemas import PolicySchema
from app.services.policy.history_service import row_snapshot
from app.services.policy.policy_event_handler import PolicyEventHandler
from tests.factories import make_branch, make_policy_event
from tests.test_financial_history import commissioned, issue, policy_payload


def create_event(client, term, headers, kind, effective, premium):
    return client.post("/api/policy-events", headers=headers, json={
        "policy_id": term.id, "transaction_type": kind, "start_date": effective,
        "premium": premium, "statement_month": effective[:7], "version": term.version,
    })


def state(term):
    return {
        "premium": term.latest_premium, "active": term.is_active,
        "status": term.policy_status, "cancelled": term.cancellation_date,
        "commission": term.actual_commission, "origin": term.term_type,
        "renewal": term.is_renewal, "events": term.events_json,
        "identity": row_snapshot(term.identity),
    }


@pytest.mark.parametrize("order", [
    [("RII", "2026-03-01", 2000), ("RII", "2026-02-01", 1500)],
    [("RII", "2026-02-01", 1500), ("RII", "2026-03-01", 2000)],
    [("PCH", "2026-04-01", 100), ("RII", "2026-03-01", 2000)],
])
def test_create_and_replay_use_effective_order(client, db, commissioned, order):
    term, _, _, headers = commissioned
    assert issue(client, term, headers).status_code == 200
    for kind, effective, premium in order:
        response = create_event(client, term, headers, kind, effective, premium)
        assert response.status_code == 201, response.get_json()
        db.session.expire_all()
        before = state(term)
        PolicyEventHandler().rebuild_policy_state(term)
        assert state(term) == before
    assert term.latest_premium == Decimal("2100" if order[0][0] == "PCH" else "2000")
    assert term.term_type == "NBS" and not term.is_renewal


def test_backdated_status_does_not_override_later_reinstatement(client, db, commissioned):
    term, _, _, headers = commissioned
    assert issue(client, term, headers).status_code == 200
    assert create_event(client, term, headers, "REI", "2026-06-01", 0).status_code == 201
    assert create_event(client, term, headers, "XLC", "2026-04-01", -100).status_code == 201
    db.session.expire_all()
    assert term.policy_status == "active" and term.is_active and term.cancellation_date is None
    assert term.latest_premium == Decimal("1000")
    before = state(term)
    PolicyEventHandler().rebuild_policy_state(term)
    assert state(term) == before


def test_same_day_id_ties_future_recording_and_event_cache_share_order(client, db, commissioned):
    term, _, _, headers = commissioned
    assert issue(client, term, headers).status_code == 200
    for kind, effective, premium in [
        ("XLC", "2030-04-01", -100), ("REI", "2030-04-01", 0),
        ("PCH", "2026-03-01", 50), ("RII", "2026-02-01", 1500),
    ]:
        assert create_event(client, term, headers, kind, effective, premium).status_code == 201
    db.session.expire_all()
    assert term.is_active and term.cancellation_date is None
    assert term.latest_premium == Decimal("1550")
    events = term.events_json["events"]
    assert [row["start_date"] for row in events] == sorted(row["start_date"] for row in events)
    before = state(term)
    PolicyEventHandler().rebuild_policy_state(term)
    assert state(term) == before


@pytest.mark.parametrize("operation", ["edit_date", "delete_cancel", "delete_reinstate"])
def test_edit_delete_replays_cancellation_date_and_linked_status(client, db, commissioned, operation):
    from tests.factories import make_home_policy
    term, _, _, headers = commissioned
    assert issue(client, term, headers).status_code == 200
    home = make_home_policy(db, linked_policy_id=term.id, policy_status="active")
    term.home_policy_id = home.id
    db.session.commit()
    assert create_event(client, term, headers, "XLC", "2026-04-01", -100).status_code == 201
    cancel = models.PolicyTransaction.query.filter_by(transaction_type="XLC").one()
    if operation == "edit_date":
        response = client.put(
            f"/api/policy-events/{cancel.id}", headers=headers,
            json=policy_payload(term, {"start_date": "2026-05-01"}),
        )
        expected = ("cancelled", False, date(2026, 5, 1))
    elif operation == "delete_cancel":
        response = client.delete(
            f"/api/policy-events/{cancel.id}", headers=headers, json=policy_payload(term),
        )
        expected = ("active", True, None)
    else:
        assert create_event(client, term, headers, "REI", "2026-06-01", 0).status_code == 201
        reinstate = models.PolicyTransaction.query.filter_by(transaction_type="REI").one()
        response = client.delete(
            f"/api/policy-events/{reinstate.id}", headers=headers, json=policy_payload(term),
        )
        expected = ("cancelled", False, date(2026, 4, 1))
    assert response.status_code == 200, response.get_json()
    db.session.expire_all()
    assert (term.policy_status, term.is_active, term.cancellation_date) == expected
    assert term.identity.policy_status == home.policy_status == expected[0]
    before = state(term)
    PolicyEventHandler().rebuild_policy_state(term)
    assert state(term) == before


DERIVED = {
    "latest_premium": 1, "actual_commission": 999, "policy_status": "cancelled",
    "is_active": False, "cancellation_date": "2026-05-01", "is_renewal": True,
    "term_type": "RWL", "last_statement_date": "2026-05-01",
}


@pytest.mark.parametrize("field,value", DERIVED.items())
def test_policy_schema_rejects_derived_inputs(db, commissioned, field, value):
    term, _, _, _ = commissioned
    before = row_snapshot(term)
    with pytest.raises(ValidationError):
        PolicySchema().load({field: value}, instance=term, partial=True)
    assert row_snapshot(term) == before


@pytest.mark.parametrize("issued", [False, True])
@pytest.mark.parametrize("field,value", {
    **DERIVED, "client_customer_code": "999999", "policy_id": 999999, "current_term_id": 999999,
}.items())
def test_generic_edit_rejects_derived_or_transfer_fields_without_partial_save(client, db, commissioned, issued, field, value):
    term, _, _, headers = commissioned
    if issued:
        assert issue(client, term, headers).status_code == 200
    before = row_snapshot(term)
    response = client.put(f"/api/policies/{term.id}", headers=headers, json={
        field: value, "mailing_address1": "Must not leak on rejection",
        "version": term.version,
    })
    assert response.status_code in (400, 422), response.get_json()
    db.session.expire_all()
    assert row_snapshot(term) == before


@pytest.mark.parametrize("field", [
    "branch_id", "writing_user_id", "billing_type", "commission_rate",
    "commission_agreement_id", "insurance_company_id", "line_of_business_id",
    "start_date", "expiry_date", "premium",
])
def test_issued_edit_rejects_financial_and_owner_inputs(client, db, commissioned, field):
    term, _, _, headers = commissioned
    assert issue(client, term, headers).status_code == 200
    before = row_snapshot(term)
    value = getattr(term, field)
    if isinstance(value, date):
        value = value.isoformat()
    if isinstance(value, Decimal):
        value = str(value)
    response = client.put(
        f"/api/policies/{term.id}", headers=headers, json=policy_payload(term, {field: value}),
    )
    assert response.status_code in (400, 422), response.get_json()
    db.session.expire_all()
    assert row_snapshot(term) == before


def test_quote_edit_refreshes_existing_nbs_and_issue_uses_updated_dates(client, db, commissioned):
    term, _, _, headers = commissioned
    tx = make_policy_event(db, term)
    response = client.put(f"/api/policies/{term.id}", headers=headers, json={
        "premium": 1200, "start_date": "2026-02-01", "expiry_date": "2027-02-01",
        "policy_number": "UPDATED-QUOTE", "version": term.version,
    })
    assert response.status_code == 200, response.get_json()
    db.session.expire_all()
    assert term.latest_premium == tx.premium == Decimal("1200")
    assert tx.start_date == term.start_date == date(2026, 2, 1)
    assert tx.expiry_date == term.expiry_date == date(2027, 2, 1)
    assert tx.policy_number == term.identity.policy_number == term.policy_number == "UPDATED-QUOTE"
    assert term.policy_status == "pending" and term.actual_commission == 0
    assert issue(client, term, headers).status_code == 200
    db.session.expire_all()
    before = state(term)
    PolicyEventHandler().rebuild_policy_state(term)
    assert state(term) == before


@pytest.mark.parametrize("invalid", ["inactive_branch", "wrong_writer_branch", "unknown_writer", "unknown_servicer", "bad_billing"])
def test_quote_edit_validates_assignment_and_billing_atomically(client, db, commissioned, make_user, invalid):
    term, _, _, headers = commissioned
    branch = make_branch(db)
    if invalid == "inactive_branch":
        branch.is_active = False
        db.session.commit()
        payload = {"branch_id": branch.id}
    elif invalid == "wrong_writer_branch":
        writer = make_user(email="wrong-branch@example.test", branch_id=branch.id)
        payload = {"writing_user_id": writer.id}
    elif invalid == "unknown_writer":
        payload = {"writing_user_id": 999999}
    elif invalid == "unknown_servicer":
        payload = {"servicing_user_id": 999999}
    else:
        payload = {"billing_type": "wrong"}
    before = row_snapshot(term)
    response = client.put(
        f"/api/policies/{term.id}", headers=headers,
        json=policy_payload(term, {**payload, "premium": 999}),
    )
    assert response.status_code in (400, 422), response.get_json()
    db.session.expire_all()
    assert row_snapshot(term) == before


def test_issued_metadata_edit_preserves_financial_history_and_refreshes_identity(client, db, commissioned):
    term, _, _, headers = commissioned
    assert issue(client, term, headers).status_code == 200
    tx = models.PolicyTransaction.query.one()
    tx.reconciled = True
    db.session.commit()
    before = row_snapshot(tx)
    response = client.put(f"/api/policies/{term.id}", headers=headers, json={
        "policy_number": "METADATA-CORRECTION", "mailing_same_as_account": False,
        "mailing_address1": "New address", "renewal_status": "contacted", "version": term.version,
    })
    assert response.status_code == 200, response.get_json()
    db.session.expire_all()
    assert term.identity.policy_number == term.policy_number == "METADATA-CORRECTION"
    assert term.mailing_address1 == "New address" and term.renewal_status == "contacted"
    assert row_snapshot(tx) == before


@pytest.mark.parametrize("field", ["actual_commission", "commission_rate", "insurance_company_id", "line_of_business_id"])
def test_event_edit_cannot_override_derived_commission_or_context(client, db, commissioned, field):
    term, _, _, headers = commissioned
    assert issue(client, term, headers).status_code == 200
    tx = models.PolicyTransaction.query.one()
    before = row_snapshot(tx)
    response = client.put(
        f"/api/policy-events/{tx.id}", headers=headers,
        json=policy_payload(term, {field: 1, "notes": "No partial write"}),
    )
    assert response.status_code in (400, 422), response.get_json()
    db.session.expire_all()
    assert row_snapshot(tx) == before


@pytest.mark.parametrize("payload", [
    {"premium": 100}, {"start_date": None}, {"statement_month": "2026-13"},
    {"start_date": "2028-01-01", "expiry_date": "2027-01-01"},
    {"commission_agreement_id": 999999},
])
def test_invalid_event_edits_preserve_projection_and_finances(client, db, commissioned, payload):
    term, _, _, headers = commissioned
    assert issue(client, term, headers).status_code == 200
    assert create_event(client, term, headers, "XLC", "2026-04-01", -100).status_code == 201
    tx = models.PolicyTransaction.query.filter_by(transaction_type="XLC").one()
    before = row_snapshot(tx), state(term)
    response = client.put(
        f"/api/policy-events/{tx.id}", headers=headers,
        json=policy_payload(term, {**payload, "notes": "Must roll back"}),
    )
    assert response.status_code == 422, response.get_json()
    db.session.expire_all()
    assert (row_snapshot(tx), state(term)) == before


def quote_payload(term):
    return {
        field: getattr(term, field).isoformat() if field.endswith('_date') else getattr(term, field)
        for field in (
            'client_customer_code', 'policy_number', 'insurance_company_id', 'line_of_business_id',
            'start_date', 'expiry_date', 'branch_id', 'writing_user_id', 'commission_agreement_id',
        )
    } | {'policy_number': 'NEW-QUOTE', 'premium': 1200}


def test_quote_creation_initializes_the_same_projection_as_replay(client, db, commissioned):
    term, _, _, headers = commissioned
    response = client.post("/api/policies", headers=headers, json=quote_payload(term))
    assert response.status_code == 201, response.get_json()
    created = db.session.get(models.PolicyTerm, response.get_json()["id"])
    assert created.latest_premium == 1200 and created.policy_status == 'pending'
    before = state(created)
    PolicyEventHandler().rebuild_policy_state(created)
    assert state(created) == before


@pytest.mark.parametrize("invalid", [
    {"is_active": False}, {"premium": 1200, "writing_user_id": 999999},
    {"commission_agreement_id": 999999}, {"billing_type": "invalid"},
    {"start_date": "2028-01-01", "expiry_date": "2027-01-01"},
])
def test_invalid_quote_creation_never_persists_a_term_or_identity(client, db, commissioned, invalid):
    term, _, _, headers = commissioned
    before = models.PolicyTerm.query.count(), models.Policy.query.count()
    response = client.post("/api/policies", headers=headers, json=quote_payload(term) | invalid)
    assert response.status_code in (400, 422), response.get_json()
    db.session.expire_all()
    assert (models.PolicyTerm.query.count(), models.Policy.query.count()) == before


def test_quote_assignment_change_syncs_the_existing_inception(client, db, commissioned, make_user):
    term, _, _, headers = commissioned
    tx = make_policy_event(db, term)
    branch = make_branch(db)
    writer = make_user(email="new-writer@example.test", branch_id=branch.id, brokerage_id=branch.brokerage_id)
    response = client.put(f"/api/policies/{term.id}", headers=headers, json={
        "branch_id": branch.id, "writing_user_id": writer.id,
        "version": term.version,
    })
    assert response.status_code == 200, response.get_json()
    db.session.expire_all()
    assert term.branch_id == tx.branch_id == term.identity.branch_id == branch.id
    assert term.writing_user_id == tx.writing_user_id == term.identity.writing_user_id == writer.id


def test_quote_assignment_cannot_escape_operator_scope(client, db, commissioned):
    from tests.auth_support import established_session_headers
    term, writer, _, _ = commissioned
    other = make_branch(db)
    headers = established_session_headers(writer)
    before = row_snapshot(term)
    response = client.put(
        f"/api/policies/{term.id}", headers=headers, json=policy_payload(term, {"branch_id": other.id}),
    )
    assert response.status_code == 422, response.get_json()
    assert 'outside your access scope' in str(response.get_json())
    db.session.expire_all()
    assert row_snapshot(term) == before


def test_audit_failure_rolls_back_quote_and_inception_edits(client, db, commissioned, monkeypatch):
    from app.services.policy import history_service
    term, _, _, headers = commissioned
    tx = make_policy_event(db, term)
    before = row_snapshot(tx), row_snapshot(term), row_snapshot(term.identity)
    def fail(*args, **kwargs):
        raise RuntimeError("Injected audit failure")
    monkeypatch.setattr(history_service, "audit_history", fail)
    response = client.put(
        f"/api/policies/{term.id}", headers=headers, json=policy_payload(term, {"premium": 1500}),
    )
    assert response.status_code == 500, response.get_json()
    db.session.expire_all()
    assert (row_snapshot(tx), row_snapshot(term), row_snapshot(term.identity)) == before


def test_standalone_recalculation_refreshes_the_shared_projection(client, db, commissioned):
    from app.services.commissions.commission_calculator import CommissionCalculator
    term, _, _, headers = commissioned
    assert issue(client, term, headers).status_code == 200
    tx = models.PolicyTransaction.query.one()
    tx.actual_commission = Decimal('999')
    db.session.flush()
    CommissionCalculator.calculate_for_transaction(transaction=tx, commit=False)
    db.session.flush()
    assert term.actual_commission == tx.actual_commission != Decimal('999')
    assert term.events_json['events'][0]['actual_commission'] == float(tx.actual_commission)
    before = state(term)
    PolicyEventHandler().rebuild_policy_state(term)
    assert state(term) == before


def test_renewal_projects_both_terms_without_changing_selection_on_replay(client, db, commissioned):
    term, writer, _, headers = commissioned
    assert issue(client, term, headers).status_code == 200
    response = client.post(f"/api/policies/{term.id}/actions", headers=headers, json={
        "action": "renewal", "start_date": "2027-01-01", "expiry_date": "2028-01-01",
        "premium": 1200, "statement_month": "2027-01", "version": term.version,
    })
    assert response.status_code == 200, response.get_json()
    db.session.expire_all()
    renewed = term.identity.current_term
    assert renewed.id != term.id and renewed.term_type == "RWL" and renewed.is_renewal
    assert renewed.writing_user_id == writer.id and renewed.latest_premium == 1200
    assert not term.is_active and term.policy_status == "renewed"
    assert term.events_json['is_active'] is False
    before_current = state(renewed)
    before_old = state(term)
    PolicyEventHandler().rebuild_policy_state(term)
    PolicyEventHandler().rebuild_policy_state(renewed)
    assert state(term) == before_old and state(renewed) == before_current
    assert term.identity.current_term_id == renewed.id


def test_same_day_later_cancellation_wins_and_processing_dates_do_not_reorder(client, db, commissioned):
    term, _, _, headers = commissioned
    assert issue(client, term, headers).status_code == 200
    assert create_event(client, term, headers, "REI", "2026-04-01", 0).status_code == 201
    assert create_event(client, term, headers, "XLC", "2026-04-01", -100).status_code == 201
    txs = models.PolicyTransaction.query.order_by(models.PolicyTransaction.id).all()
    for idx, tx in enumerate(txs):
        tx.transaction_date = date(2030 - idx, 1, 1)
    PolicyEventHandler().rebuild_policy_state(term)
    assert term.policy_status == "cancelled" and term.cancellation_date == date(2026, 4, 1)
    assert [row["id"] for row in term.events_json["events"]] == [row.id for row in txs]


def test_legacy_null_effective_date_sorts_first_and_soft_deleted_events_are_excluded(db, commissioned):
    term, _, _, _ = commissioned
    tx = make_policy_event(db, term, start_date=None, premium=1000)
    make_policy_event(db, term, transaction_type="PCH", start_date=date(2026, 3, 1), premium=50)
    make_policy_event(db, term, transaction_type="RII", start_date=date(2026, 4, 1), premium=9000, deleted_at=date(2026, 5, 1))
    PolicyEventHandler().rebuild_policy_state(term)
    assert term.latest_premium == 1050
    assert term.events_json["events"][0]["id"] == tx.id
    assert len(term.events_json["events"]) == 2


@pytest.mark.parametrize("context", ["same_brokerage", "other_brokerage", "inactive"])
def test_issued_servicing_assignment_is_validated_without_rewriting_history(client, db, commissioned, make_user, context):
    term, _, _, headers = commissioned
    assert issue(client, term, headers).status_code == 200
    branch = make_branch(db, brokerage=term.branch.brokerage) if context != "other_brokerage" else make_branch(db)
    servicer = make_user(
        email="servicing@example.test", branch_id=branch.id, brokerage_id=branch.brokerage_id,
        active=context != "inactive",
    )
    tx = models.PolicyTransaction.query.one()
    before = row_snapshot(tx), row_snapshot(term)
    response = client.put(
        f"/api/policies/{term.id}", headers=headers,
        json=policy_payload(term, {"servicing_user_id": servicer.id}),
    )
    assert response.status_code == (200 if context == "same_brokerage" else 422), response.get_json()
    db.session.expire_all()
    assert row_snapshot(tx) == before[0]
    if context == "same_brokerage":
        assert term.servicing_user_id == servicer.id
    else:
        assert row_snapshot(term) == before[1]


def test_issue_rejects_an_agreement_for_a_different_insurer_before_mutation(client, db, commissioned):
    term, _, _, headers = commissioned
    company = models.InsuranceCompany(name="Other insurer")
    db.session.add(company)
    db.session.flush()
    agreement = models.CommissionCompanyAgreement(
        insurance_company_id=company.id, line_of_business_id=term.line_of_business_id,
        commission_rate=Decimal("0.1"), effective_date=date(2020, 1, 1),
    )
    db.session.add(agreement)
    db.session.commit()
    before = row_snapshot(term)
    response = client.post(f"/api/policies/{term.id}/issue", headers=headers, json={
        "commission_agreement_id": agreement.id, "version": term.version,
    })
    assert response.status_code == 400, response.get_json()
    db.session.expire_all()
    assert row_snapshot(term) == before and models.PolicyTransaction.query.count() == 0


def test_new_business_creation_uses_the_same_ownership_validation(client, db, commissioned):
    term, _, _, headers = commissioned
    before = models.PolicyTerm.query.count(), models.Policy.query.count()
    response = client.post("/api/policy-events", headers=headers, json=quote_payload(term) | {
        "transaction_type": "NBS", "statement_month": "2026-01", "writing_user_id": 999999,
        "version": term.version,
    })
    assert response.status_code == 422, response.get_json()
    db.session.expire_all()
    assert (models.PolicyTerm.query.count(), models.Policy.query.count()) == before


def test_quote_insurer_change_can_explicitly_clear_stale_agreement_context(client, db, commissioned):
    term, _, _, headers = commissioned
    tx = make_policy_event(db, term)
    company = models.InsuranceCompany(name="New quote insurer")
    db.session.add(company)
    db.session.commit()
    response = client.put(f"/api/policies/{term.id}", headers=headers, json={
        "insurance_company_id": company.id, "commission_agreement_id": None, "commission_rate": None,
        "version": term.version,
    })
    assert response.status_code == 200, response.get_json()
    db.session.expire_all()
    assert term.insurance_company_id == tx.insurance_company_id == company.id
    assert term.commission_agreement_id is None and tx.commission_agreement_id is None
    assert term.commission_rate is None and tx.commission_rate is None
