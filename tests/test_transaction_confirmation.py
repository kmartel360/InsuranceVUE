"""DR-11/13 confirmation and explicit-zero contracts on PostgreSQL."""

from decimal import Decimal
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor

import pytest

import models
from app.api.schemas import AccountSchema
from app.services.policy import history_service, ledger_service
from app.services.policy.policy_event_handler import PolicyEventHandler
from tests.factories import make_policy_event
from tests.test_financial_history import commissioned, issue, policy_payload


def finances(event):
    return (
        models.CommissionAllocation.query.filter_by(transaction_id=event.id).count(),
        models.BillingLedger.query.filter_by(policy_event_id=event.id).count(),
    )


@pytest.mark.parametrize("premium,month,expected", [
    (None, "2026-02", "pending"), (100, None, "pending"), (0, None, "pending"),
    (None, None, "pending"), (0, "2026-02", "confirmed"), (100, "2026-02", "confirmed"),
    (-100, "2026-02", "confirmed"),
])
def test_creation_confirmation_inputs(client, db, commissioned, premium, month, expected):
    term, _, _, headers = commissioned
    assert issue(client, term, headers).status_code == 200
    event = PolicyEventHandler().create_event(term, {
        "transaction_type": "PCH", "start_date": "2026-02-01",
        "premium": premium, "statement_month": month,
    })
    if ledger_service.should_write_ledger_entries(term, event):
        ledger_service.write_transaction_entries(term, event)
    db.session.flush()
    assert event.status == expected
    assert finances(event) == ((3, 1) if expected == "confirmed" else (0, 0))
    if premium is None:
        assert event.gross_commission is None and event.actual_commission is None


@pytest.mark.parametrize("kind", ["NRW", "LAP"])
def test_nonfinancial_transactions_confirm_without_financial_rows(client, db, commissioned, kind):
    term, _, _, headers = commissioned
    assert issue(client, term, headers).status_code == 200
    event = PolicyEventHandler().create_event(term, {
        "transaction_type": kind, "start_date": "2026-02-01", "premium": None,
    })
    assert event.status == "confirmed"
    assert ledger_service.write_transaction_entries(term, event) == []
    assert finances(event) == (0, 0)
    response = client.put(
        f"/api/policy-events/{event.id}", headers=headers,
        json=policy_payload(term, {"notes": "Still nonfinancial"}),
    )
    assert response.status_code == 200, response.get_json()
    db.session.expire_all()
    assert finances(event) == (0, 0) and event.actual_commission is None


@pytest.mark.parametrize("billing", ["company_bill", "agency_bill"])
@pytest.mark.parametrize("premium", [0, 100, -100])
def test_pending_confirmation_is_atomic_and_retry_does_not_duplicate(client, db, commissioned, billing, premium):
    term, _, _, headers = commissioned
    term.billing_type = billing
    db.session.commit()
    assert issue(client, term, headers).status_code == 200
    event = PolicyEventHandler().create_event(term, {
        "transaction_type": "PCH", "start_date": "2026-02-01",
        "premium": None, "statement_month": "2026-02",
    })
    db.session.commit()
    assert finances(event) == (0, 0)
    for _ in range(2):
        response = client.put(
            f"/api/policy-events/{event.id}", headers=headers,
            json=policy_payload(term, {"premium": premium}),
        )
        assert response.status_code == 200, response.get_json()
        db.session.expire_all()
        assert event.status == "confirmed"
        assert finances(event) == (3, 3 if billing == "agency_bill" else 1)
        assert event.premium == Decimal(premium)
        assert response.get_json()["event"]["status"] == "confirmed"
        if premium == 0:
            assert Decimal(response.get_json()["event"]["premium"]) == 0
            assert event.actual_commission == 0 and event.gross_commission == 0


@pytest.mark.parametrize("field", ["premium", "statement_month"])
def test_confirmed_inputs_cannot_be_cleared(client, db, commissioned, field):
    term, _, _, headers = commissioned
    assert issue(client, term, headers).status_code == 200
    event = models.PolicyTransaction.query.one()
    before = history_service.row_snapshot(event), finances(event)
    response = client.put(
        f"/api/policy-events/{event.id}", headers=headers,
        json=policy_payload(term, {field: None, "notes": "Rejected"}),
    )
    assert response.status_code in (400, 422), response.get_json()
    db.session.expire_all()
    assert (history_service.row_snapshot(event), finances(event)) == before


@pytest.mark.parametrize("preexisting", [False, True])
@pytest.mark.parametrize("premium,month,status", [
    (None, "2026-01", None), (0, "2026-01", "confirmed"),
    (100, None, "pending"), (100, "2026-01", "confirmed"),
])
def test_issue_uses_same_readiness_with_or_without_quote_nbs(client, db, commissioned, preexisting, premium, month, status):
    term, _, _, headers = commissioned
    term.premium = premium
    if preexisting:
        make_policy_event(db, term, premium=premium, statement_month=None, status="pending")
    db.session.commit()
    response = client.post(
        f"/api/policies/{term.id}/issue", headers=headers,
        json={"statement_month": month, "version": term.version},
    )
    if status is None:
        assert response.status_code == 400, response.get_json()
        db.session.expire_all()
        assert term.issued_at is None
        return
    assert response.status_code == 200, response.get_json()
    db.session.expire_all()
    event = models.PolicyTransaction.query.one()
    assert event.status == status
    assert finances(event) == ((3, 1) if status == "confirmed" else (0, 0))
    assert event.premium == premium
    if status == "pending":
        assert event.actual_commission is None and event.gross_commission is None
        assert term.actual_commission == 0


@pytest.mark.parametrize("premium,month", [(None, "2026-02"), (0, None)])
def test_calculator_cannot_confirm_without_required_inputs(client, db, commissioned, premium, month):
    from app.services.commissions.commission_calculator import CommissionCalculator, CommissionCalculationError
    term, _, _, headers = commissioned
    assert issue(client, term, headers).status_code == 200
    event = make_policy_event(db, term, premium=premium, statement_month=month, status="pending")
    before = history_service.row_snapshot(event)
    with pytest.raises(CommissionCalculationError, match="confirm|premium|statement"):
        CommissionCalculator.calculate_for_transaction(event, commit=False)
    assert history_service.row_snapshot(event) == before and finances(event) == (0, 0)


@pytest.mark.parametrize("premium,latest,expected", [(1000, 0, 0), (1000, None, 1000), (0, None, 0), (None, None, 0), (1000, -50, -50)])
def test_account_total_preserves_zero_and_negative(client, db, commissioned, premium, latest, expected):
    term, _, _, headers = commissioned
    assert issue(client, term, headers).status_code == 200
    term.premium, term.latest_premium = premium, latest
    db.session.flush()
    owner = db.session.get(models.Account, term.client_customer_code)
    assert AccountSchema().calculate_total_premium(owner) == expected


def test_action_response_preserves_zero_values(client, db, commissioned):
    term, _, _, headers = commissioned
    assert issue(client, term, headers).status_code == 200
    response = client.post(f"/api/policies/{term.id}/actions", headers=headers, json={
        "action": "policy_change", "premium": 0, "statement_month": "2026-02", "start_date": "2026-02-01",
        "version": term.version,
    })
    assert response.status_code == 200, response.get_json()
    assert response.get_json()["created_event"]["premium"] == 0
    assert response.get_json()["created_event"]["actual_commission"] == 0


def test_failed_confirmation_rolls_back_financial_rows(client, db, commissioned, monkeypatch):
    term, _, _, headers = commissioned
    assert issue(client, term, headers).status_code == 200
    event = make_policy_event(db, term, premium=None, statement_month="2026-02", status="pending")
    before = history_service.row_snapshot(event)
    def fail(*args, **kwargs):
        raise RuntimeError("Injected audit failure")
    monkeypatch.setattr(history_service, "audit_history", fail)
    response = client.put(
        f"/api/policy-events/{event.id}", headers=headers, json=policy_payload(term, {"premium": 100}),
    )
    assert response.status_code == 500
    db.session.expire_all()
    assert history_service.row_snapshot(event) == before and finances(event) == (0, 0)


@pytest.mark.parametrize("payload", [
    {"premium": "invalid"}, {"premium": "NaN"}, {"premium": "Infinity"},
    {"premium": 100, "statement_month": "2026-13"},
])
def test_invalid_financial_inputs_reject_without_partial_event(client, db, commissioned, payload):
    term, _, _, headers = commissioned
    assert issue(client, term, headers).status_code == 200
    before = models.PolicyTransaction.query.count(), history_service.row_snapshot(term)
    response = client.post("/api/policy-events", headers=headers, json={
        "policy_id": term.id, "transaction_type": "PCH", "start_date": "2026-02-01",
        "statement_month": "2026-02", "version": term.version, **payload,
    })
    assert response.status_code == 422, response.get_json()
    db.session.expire_all()
    assert (models.PolicyTransaction.query.count(), history_service.row_snapshot(term)) == before


@pytest.mark.parametrize("operation", ["create", "action"])
def test_omitted_financial_inputs_create_pending_transaction(client, db, commissioned, operation):
    term, _, _, headers = commissioned
    assert issue(client, term, headers).status_code == 200
    if operation == "create":
        response = client.post("/api/policy-events", headers=headers, json={
            "policy_id": term.id, "transaction_type": "PCH", "start_date": "2026-02-01",
            "version": term.version,
        })
    else:
        response = client.post(f"/api/policies/{term.id}/actions", headers=headers, json={
            "action": "policy_change", "start_date": "2026-02-01", "version": term.version,
        })
    assert response.status_code in (200, 201), response.get_json()
    event = models.PolicyTransaction.query.filter_by(transaction_type="PCH").one()
    assert event.premium is None and event.status == "pending" and finances(event) == (0, 0)


def test_missing_month_can_be_confirmed_later_and_quotes_never_allocate(client, db, commissioned):
    term, _, _, headers = commissioned
    quote_event = make_policy_event(db, term, premium=0, statement_month="2026-01", status="pending")
    response = client.put(
        f"/api/policy-events/{quote_event.id}", headers=headers,
        json=policy_payload(term, {"premium": 0}),
    )
    assert response.status_code == 200, response.get_json()
    assert quote_event.status == "pending" and finances(quote_event) == (0, 0)
    assert issue(client, term, headers).status_code == 200
    event = PolicyEventHandler().create_event(term, {
        "transaction_type": "PCH", "start_date": "2026-02-01", "premium": 0,
    })
    db.session.commit()
    assert event.status == "pending" and finances(event) == (0, 0)
    response = client.put(
        f"/api/policy-events/{event.id}", headers=headers,
        json=policy_payload(term, {"statement_month": "2026-02"}),
    )
    assert response.status_code == 200, response.get_json()
    assert event.status == "confirmed" and finances(event) == (3, 1)


def test_repeated_direct_ledger_write_is_idempotent(client, db, commissioned):
    term, _, _, headers = commissioned
    assert issue(client, term, headers).status_code == 200
    event = models.PolicyTransaction.query.one()
    for _ in range(2):
        ledger_service.write_transaction_entries(term, event)
        db.session.flush()
        assert finances(event) == (3, 1)


@pytest.mark.parametrize("premium,commission,gross", [(None, None, None), (0, 0, 50), (-50, -5, -10)])
def test_financial_history_rejects_unknown_and_preserves_explicit_zero(client, db, commissioned, premium, commission, gross):
    term, _, _, headers = commissioned
    term.issued_at = datetime(2026, 1, 1)
    db.session.commit()
    event = make_policy_event(
        db, term, premium=premium, actual_commission=commission, gross_commission=gross,
    )
    response = client.get(f"/api/accounts/{term.client_customer_code}/financials", headers=headers)
    if premium is None or commission is None:
        assert response.status_code == 422, response.get_json()
        assert response.get_json()["error"] == "Incomplete financial history"
        return
    assert response.status_code == 200, response.get_json()
    result = response.get_json()["data"]
    row = next(item for item in result["transactions"] if item["id"] == event.id)
    assert row["premium"] == premium and row["commission"] == commission
    assert result["lifetime_premium"] == (premium if premium is not None else 0)
    assert result["lifetime_commission"] == (commission if commission is not None else 0)
    assert result["yearly_summary"][0]["total_commission"] == (commission if commission is not None else 0)


def test_home_conversion_preserves_zero_projected_premium(client, db, commissioned):
    term, _, _, headers = commissioned
    term.latest_premium = Decimal(0)
    db.session.commit()
    response = client.post(f"/api/home-policy/convert-legacy/{term.id}", headers=headers, json={})
    assert response.status_code == 200, response.get_json()
    assert models.HomePolicy.query.filter_by(linked_policy_id=term.id).one().premium == 0


@pytest.mark.parametrize("premium", [None, 0])
def test_renewal_requires_known_premium_but_accepts_zero(client, db, commissioned, premium):
    term, _, _, headers = commissioned
    assert issue(client, term, headers).status_code == 200
    old_current = term.identity.current_term_id
    response = client.post(f"/api/policies/{term.id}/actions", headers=headers, json={
        "action": "renewal", "premium": premium, "start_date": "2027-01-01",
        "expiry_date": "2028-01-01", "statement_month": "2027-01", "version": term.version,
    })
    assert response.status_code == (400 if premium is None else 200), response.get_json()
    db.session.expire_all()
    if premium is None:
        assert term.identity.current_term_id == old_current
    else:
        renewed = term.identity.current_term
        assert renewed.premium == renewed.latest_premium == 0
        tx = models.PolicyTransaction.query.filter_by(policy_id=renewed.id).one()
        assert tx.status == "confirmed" and finances(tx) == (3, 1)


def test_renewal_estimate_uses_explicit_zero_instead_of_original_premium(client, db, commissioned):
    term, _, _, headers = commissioned
    assert issue(client, term, headers).status_code == 200
    term.latest_premium = Decimal(0)
    db.session.commit()
    response = client.get("/api/renewals?month=2027-01", headers=headers)
    assert response.status_code == 200, response.get_json()
    row = next(item for item in response.get_json()["data"]["terms"] if item["id"] == term.id)
    assert row["at_risk_commission"] == 0


def test_concurrent_confirmation_retries_do_not_duplicate_financial_rows(app, client, db, commissioned):
    term, _, _, headers = commissioned
    assert issue(client, term, headers).status_code == 200
    event = PolicyEventHandler().create_event(term, {
        "transaction_type": "PCH", "start_date": "2026-02-01",
        "premium": None, "statement_month": "2026-02",
    })
    db.session.commit()
    event_id = event.id
    policy_version = term.version
    db.session.remove()
    def confirm():
        with app.test_client() as worker:
            response = worker.put(
                f"/api/policy-events/{event_id}", headers=headers,
                json={"premium": 100, "version": policy_version},
            )
            return response.status_code, response.get_json()
    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(lambda _: confirm(), range(2)))
    assert sorted(status for status, _ in results) == [200, 409], results
    event = db.session.get(models.PolicyTransaction, event_id)
    assert event.status == "confirmed" and event.premium == 100
    assert finances(event) == (3, 1)


def test_calculation_failure_rolls_back_confirmation_inputs(client, db, commissioned, monkeypatch):
    from app.services.commissions.commission_calculator import CommissionCalculator, CommissionCalculationError
    term, _, _, headers = commissioned
    assert issue(client, term, headers).status_code == 200
    event = PolicyEventHandler().create_event(term, {
        "transaction_type": "PCH", "start_date": "2026-02-01",
        "premium": None, "statement_month": "2026-02",
    })
    db.session.commit()
    before = history_service.row_snapshot(event), history_service.row_snapshot(term)
    def fail(*args, **kwargs):
        raise CommissionCalculationError("Injected missing agreement")
    monkeypatch.setattr(CommissionCalculator, "calculate_for_transaction", fail)
    response = client.put(
        f"/api/policy-events/{event.id}", headers=headers, json=policy_payload(term, {"premium": 0}),
    )
    assert response.status_code == 400, response.get_json()
    db.session.expire_all()
    assert (history_service.row_snapshot(event), history_service.row_snapshot(term)) == before
    assert finances(event) == (0, 0)
