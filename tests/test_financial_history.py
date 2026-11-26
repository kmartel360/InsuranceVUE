"""Financial history and writing-agent invariants on disposable PostgreSQL."""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from concurrent.futures import ThreadPoolExecutor
from time import monotonic, sleep
from uuid import uuid4

import pytest
import sqlalchemy as sa
import jwt

import models
from app.auth import JWT_ALGORITHM, JWT_SECRET
from tests.factories import (
    make_account, make_auto_policy, make_branch, make_home_policy, make_member, make_policy, make_policy_event,
)


@pytest.fixture
def commissioned(db, make_user):
    branch = make_branch(db)
    writer = make_user(email="writer@example.test", branch_id=branch.id, brokerage_id=branch.brokerage_id)
    operator = make_user(email="operator@example.test", can_view_all_clients=True)
    company = models.InsuranceCompany(name="History insurer")
    lob = models.LineOfBusiness(name="History LOB")
    db.session.add_all([company, lob])
    db.session.flush()
    agreement = models.CommissionCompanyAgreement(
        insurance_company_id=company.id, line_of_business_id=lob.id,
        commission_rate=Decimal("0.1"), effective_date=date(2020, 1, 1),
    )
    db.session.add(agreement)
    for kind in ("NBS", "RWL"):
        db.session.add(models.BrokerageBranchAgreement(
            brokerage_id=branch.brokerage_id, branch_id=branch.id,
            transaction_type=kind, brokerage_percentage=10,
        ))
        db.session.add(models.UserCommissionAgreement(
            branch_id=branch.id, user_id=writer.id, transaction_type=kind, user_percentage=60,
        ))
    db.session.commit()
    account = make_account(db, branch_id=branch.id, writing_user_id=writer.id)
    term = make_policy(
        db, account=account, writing_user_id=writer.id, branch_id=branch.id,
        insurance_company_id=company.id, line_of_business_id=lob.id,
        commission_agreement_id=agreement.id, premium=1000, latest_premium=1000,
    )
    # Domain tests need an established session, not fresh-token clock timing.
    token = jwt.encode({
        "jti": str(uuid4()), "type": "access", "user_id": operator.id,
        "email": operator.email, "username": operator.username,
        "iat": datetime(2020, 1, 1, tzinfo=timezone.utc),
        "exp": datetime.now(timezone.utc) + timedelta(hours=1),
    }, JWT_SECRET, algorithm=JWT_ALGORITHM)
    headers = {"Authorization": f"Bearer {token}"}
    return term, writer, operator, headers


def issue(client, term, headers):
    return client.post(
        f"/api/policies/{term.id}/issue", headers=headers,
        json={"statement_month": "2026-01", "version": term.version},
    )


def policy_payload(term, payload=None):
    return {"version": term.version, **(payload or {})}


def endorsement(db, term):
    return make_policy_event(db, term, transaction_type="PCH", premium=100, start_date=date(2026, 2, 1))


def ledger(db, term, event=None, **kwargs):
    row = models.BillingLedger(
        policy_id=term.id, policy_event_id=event.id if event else None,
        entry_type=kwargs.pop("entry_type", "COMMISSION_EARNED"),
        amount=10, entry_date=date(2026, 2, 1), **kwargs,
    )
    db.session.add(row)
    db.session.commit()
    return row


def statement_match(db, term, event):
    stmt = models.InsurerStatement(
        insurance_company_id=term.insurance_company_id, statement_month="2026-02",
    )
    db.session.add(stmt)
    db.session.flush()
    item = models.StatementItem(
        statement_id=stmt.id, raw_policy_number=term.policy_number,
        raw_commission=10, policy_id=term.id, policy_event_id=event.id, match_status="manual",
    )
    db.session.add(item)
    db.session.commit()
    return item


@pytest.mark.parametrize("existing", [False, True])
def test_issue_keeps_writer_and_records_operator(client, db, commissioned, existing):
    term, writer, operator, headers = commissioned
    if existing:
        make_policy_event(db, term)
    response = issue(client, term, headers)
    assert response.status_code == 200, response.get_json()
    tx = models.PolicyTransaction.query.filter_by(policy_id=term.id).one()
    assert tx.writing_user_id == writer.id
    assert tx.processed_by_user_id == operator.id
    agent = models.CommissionAllocation.query.filter_by(transaction_id=tx.id, recipient_type="agent").one()
    assert agent.recipient_id == writer.id and agent.calculated_by == operator.id
    assert agent.amount == Decimal("60")
    assert all(row.created_by == operator.id for row in models.BillingLedger.query.all())


@pytest.mark.parametrize("path", ["event", "action", "renewal"])
def test_actions_and_direct_events_retain_writer_branch_and_operator(client, db, commissioned, path):
    term, writer, operator, headers = commissioned
    assert issue(client, term, headers).status_code == 200
    if path == "event":
        response = client.post("/api/policy-events", headers=headers, json={
            "policy_id": term.id, "transaction_type": "PCH", "start_date": "2026-02-01",
            "premium": 100, "statement_month": "2026-02", "version": term.version,
        })
    else:
        response = client.post(f"/api/policies/{term.id}/actions", headers=headers, json={
            "action": "renewal" if path == "renewal" else "policy_change",
            "start_date": "2027-01-01" if path == "renewal" else "2026-02-01",
            "expiry_date": "2028-01-01" if path == "renewal" else "2027-01-01",
            "premium": 1000, "statement_month": "2027-01" if path == "renewal" else "2026-02",
            "version": term.version,
        })
    assert response.status_code in (200, 201), response.get_json()
    tx = models.PolicyTransaction.query.order_by(models.PolicyTransaction.id.desc()).first()
    assert tx.writing_user_id == writer.id
    assert tx.processed_by_user_id == operator.id
    assert tx.branch_id == term.branch_id
    assert tx.policy.writing_user_id == writer.id
    assert models.CommissionAllocation.query.filter_by(transaction_id=tx.id, recipient_type="agent").one().recipient_id == writer.id


def test_issue_missing_writer_does_not_substitute_operator(client, db, commissioned):
    term, _, _, headers = commissioned
    term.writing_user_id = None
    db.session.commit()
    response = issue(client, term, headers)
    assert response.status_code == 400
    db.session.expire_all()
    assert term.issued_at is None
    assert models.CommissionAllocation.query.count() == 0


@pytest.mark.parametrize("protection", ["reconciled", "paid", "ledger_reconciled", "matched", "cash", "unlinked_cash"])
@pytest.mark.parametrize("operation", ["edit", "delete", "term", "hard", "revert", "calculate"])
def test_protected_history_rejects_all_destructive_entrypoints(client, db, commissioned, protection, operation):
    term, _, operator, headers = commissioned
    assert issue(client, term, headers).status_code == 200
    tx = models.PolicyTransaction.query.filter_by(policy_id=term.id).one()
    if protection == "reconciled":
        tx.reconciled = True
    elif protection == "paid":
        tx.status = "paid"
    elif protection == "ledger_reconciled":
        models.BillingLedger.query.one().reconciled = True
    elif protection == "matched":
        statement_match(db, term, tx)
    elif protection in ("cash", "unlinked_cash"):
        ledger(db, term, tx if protection == "cash" else None, entry_type="COMMISSION_RECEIVED")
    db.session.commit()
    tx_id, term_id = tx.id, term.id
    before = (tx.premium, tx.actual_commission, models.CommissionAllocation.query.count(), models.BillingLedger.query.count())
    if operation == "edit":
        response = client.put(
            f"/api/policy-events/{tx_id}", headers=headers,
            json=policy_payload(term, {"premium": 2000, "notes": "Rejected"}),
        )
    elif operation == "delete":
        response = client.delete(f"/api/policy-events/{tx_id}", headers=headers, json=policy_payload(term))
    elif operation == "term":
        response = client.delete(f"/api/policies/{term_id}", headers=headers, json=policy_payload(term))
    elif operation == "hard":
        operator.is_admin = True
        db.session.commit()
        response = client.post(
            f"/api/admin/policies/{term_id}/hard-delete", headers=headers, json=policy_payload(term),
        )
    elif operation == "revert":
        response = client.post(
            f"/api/policies/{term_id}/revert-to-quote", headers=headers, json=policy_payload(term),
        )
    else:
        operator.is_admin = True
        db.session.commit()
        response = client.post("/api/commissions/calculate", headers=headers, json={"policy_event_id": tx_id})
    assert response.status_code == 400, response.get_json()
    db.session.expire_all()
    tx = db.session.get(models.PolicyTransaction, tx_id)
    assert tx is not None and db.session.get(models.PolicyTerm, term_id) is not None
    assert (tx.premium, tx.actual_commission, models.CommissionAllocation.query.count(), models.BillingLedger.query.count()) == before


def test_unreconciled_posted_edit_and_delete_update_financial_totals_atomically(client, db, commissioned):
    term, writer, operator, headers = commissioned
    assert issue(client, term, headers).status_code == 200
    tx = endorsement(db, term)
    ledger(db, term, tx)
    response = client.put(f"/api/policy-events/{tx.id}", headers=headers, json={
        "premium": 200, "commission_agreement_id": term.commission_agreement_id,
        "version": term.version,
    })
    assert response.status_code == 200, response.get_json()
    db.session.expire_all()
    assert tx.actual_commission == Decimal("12")
    assert tx.processed_by_user_id == operator.id
    assert models.BillingLedger.query.filter_by(policy_event_id=tx.id).one().amount == Decimal("20")
    tx_id = tx.id
    response = client.delete(f"/api/policy-events/{tx_id}", headers=headers, json=policy_payload(term))
    assert response.status_code == 200
    assert db.session.get(models.PolicyTransaction, tx_id) is None
    assert models.BillingLedger.query.filter_by(policy_event_id=tx_id).count() == 0
    assert models.CommissionAllocation.query.filter_by(transaction_id=tx_id).count() == 0
    assert models.BillingLedger.query.filter_by(policy_event_id=None).count() == 0
    db.session.expire_all()
    assert term.latest_premium == Decimal("1000")


def chain(db, commissioned):
    original, _, _, _ = commissioned
    original.issued_at = datetime(2026, 1, 1)
    original.is_active, original.policy_status = False, "renewed"
    db.session.flush()
    middle = models.PolicyTerm(
        client_customer_code=original.client_customer_code, policy_number=original.policy_number,
        start_date=date(2027, 1, 1), expiry_date=date(2028, 1, 1), issued_at=datetime(2027, 1, 1),
        writing_user_id=original.writing_user_id, branch_id=original.branch_id,
        is_active=False, policy_status="renewed",
    )
    models.Policy.attach_renewal_term(original, middle)
    current = models.PolicyTerm(
        client_customer_code=original.client_customer_code, policy_number=original.policy_number,
        start_date=date(2028, 1, 1), expiry_date=date(2029, 1, 1), issued_at=datetime(2028, 1, 1),
        writing_user_id=original.writing_user_id, branch_id=original.branch_id,
        is_active=True, policy_status="active",
    )
    models.Policy.attach_renewal_term(middle, current)
    db.session.commit()
    return original, middle, current


@pytest.mark.parametrize("index", [0, 1])
@pytest.mark.parametrize("operation", ["create", "edit", "delete_event", "delete_term", "hard", "metadata", "action"])
def test_superseded_terms_are_read_only(client, db, commissioned, index, operation):
    _, _, operator, headers = commissioned
    terms = chain(db, commissioned)
    old, current = terms[index], terms[2]
    tx = endorsement(db, old)
    current_id = current.id
    if operation == "create":
        response = client.post("/api/policy-events", headers=headers, json={
            "policy_id": old.id, "transaction_type": "PCH", "premium": 10,
            "start_date": "2026-02-01", "statement_month": "2026-02", "version": old.version,
        })
    elif operation == "edit":
        response = client.put(
            f"/api/policy-events/{tx.id}", headers=headers, json=policy_payload(old, {"premium": 20}),
        )
    elif operation == "delete_event":
        response = client.delete(f"/api/policy-events/{tx.id}", headers=headers, json=policy_payload(old))
    elif operation == "delete_term":
        response = client.delete(f"/api/policies/{old.id}", headers=headers, json=policy_payload(old))
    elif operation == "hard":
        operator.is_admin = True
        db.session.commit()
        response = client.post(
            f"/api/admin/policies/{old.id}/hard-delete", headers=headers, json=policy_payload(old),
        )
    elif operation == "metadata":
        response = client.put(
            f"/api/policies/{old.id}", headers=headers,
            json=policy_payload(old, {"policy_number": "Changed-history"}),
        )
    else:
        response = client.post(f"/api/policies/{old.id}/actions", headers=headers, json=policy_payload(old, {
            "action": "cancel", "start_date": "2026-06-01", "premium": -10,
        }))
    assert response.status_code == 400, response.get_json()
    db.session.expire_all()
    assert current.identity.current_term_id == current_id
    assert current.is_active and old.policy_status == "renewed"
    assert client.get(f"/api/policies/{old.id}", headers=headers).status_code == 200


@pytest.mark.parametrize("operation", ["ordinary", "hard", "event"])
def test_current_renewal_deletion_restores_immediate_predecessor(client, db, commissioned, operation):
    _, _, operator, headers = commissioned
    original, middle, current = chain(db, commissioned)
    tx = make_policy_event(db, current, transaction_type="RWL")
    current_id, middle_id, identity_id = current.id, middle.id, current.policy_id
    if operation == "ordinary":
        response = client.delete(
            f"/api/policies/{current_id}", headers=headers, json=policy_payload(current),
        )
    elif operation == "hard":
        operator.is_admin = True
        db.session.commit()
        response = client.post(
            f"/api/admin/policies/{current_id}/hard-delete", headers=headers, json=policy_payload(current),
        )
    else:
        response = client.delete(f"/api/policy-events/{tx.id}", headers=headers, json=policy_payload(current))
    assert response.status_code in (200, 204), response.get_json()
    db.session.expire_all()
    assert db.session.get(models.PolicyTerm, current_id) is None
    identity = db.session.get(models.Policy, identity_id)
    assert identity.current_term_id == middle_id
    assert middle.is_active and middle.policy_status == "active"
    assert not original.is_active


def test_deleting_only_nbs_removes_empty_identity(client, db, commissioned):
    term, _, _, headers = commissioned
    assert issue(client, term, headers).status_code == 200
    tx = models.PolicyTransaction.query.one()
    identity_id, term_id, tx_id = term.policy_id, term.id, tx.id
    response = client.delete(f"/api/policy-events/{tx_id}", headers=headers, json=policy_payload(term))
    assert response.status_code == 200, response.get_json()
    assert db.session.get(models.Policy, identity_id) is None
    assert db.session.get(models.PolicyTerm, term_id) is None
    assert models.BillingLedger.query.count() == 0


@pytest.mark.parametrize("newer", [False, True])
def test_home_endorsement_delete_undoes_only_latest_coverage(client, db, commissioned, newer):
    term, _, _, headers = commissioned
    assert issue(client, term, headers).status_code == 200
    tx = endorsement(db, term)
    ledger(db, term, tx)
    home = make_home_policy(db, linked_policy_id=term.id, policy_status="active")
    term.home_policy_id = home.id
    detail = models.HomePolicyDetail(home_policy_id=home.id, policy_type="homeowner", dwelling_limit=600000)
    log = models.HomePolicyChangeLog(
        home_policy_id=home.id, effective_date=date(2026, 2, 1),
        before_state={"policy_type": "homeowner", "dwelling_limit": 500000},
        after_state={"policy_type": "homeowner", "dwelling_limit": 600000},
        linked_policy_event_id=tx.id,
    )
    db.session.add_all([detail, log])
    db.session.flush()
    if newer:
        db.session.add(models.HomePolicyChangeLog(
            home_policy_id=home.id, effective_date=date(2026, 3, 1), before_state={}, after_state={},
        ))
    tx_id, log_id = tx.id, log.id
    db.session.commit()
    response = client.delete(f"/api/policy-events/{tx_id}", headers=headers, json=policy_payload(term))
    assert response.status_code == (400 if newer else 200), response.get_json()
    db.session.expire_all()
    assert detail.dwelling_limit == Decimal("600000" if newer else "500000")
    assert (db.session.get(models.PolicyTransaction, tx_id) is not None) == newer
    assert (db.session.get(models.HomePolicyChangeLog, log_id) is not None) == newer


def test_delete_audit_failure_rolls_back_ledger_and_event(client, db, commissioned, monkeypatch):
    from app.services.policy import history_service

    term, _, _, headers = commissioned
    assert issue(client, term, headers).status_code == 200
    tx = endorsement(db, term)
    row = ledger(db, term, tx)
    tx_id, ledger_id = tx.id, row.id

    def fail(*args, **kwargs):
        raise RuntimeError("Injected financial audit failure")

    monkeypatch.setattr(history_service, "create_audit_log", fail)
    response = client.delete(f"/api/policy-events/{tx_id}", headers=headers, json=policy_payload(term))
    assert response.status_code == 500
    db.session.expire_all()
    assert db.session.get(models.PolicyTransaction, tx_id) is not None
    assert db.session.get(models.BillingLedger, ledger_id).policy_event_id == tx_id


@pytest.mark.parametrize("with_events", [False, True])
def test_historical_rebuild_preserves_current_identity_projection(db, commissioned, with_events):
    from app.services.policy.policy_event_handler import PolicyEventHandler
    from app.services.policy.history_service import row_snapshot
    old, _, current = chain(db, commissioned)
    if with_events:
        make_policy_event(db, old)
        make_policy_event(db, old, transaction_type="XLC", premium=-100, start_date=date(2026, 6, 1))
    before = row_snapshot(current.identity)
    PolicyEventHandler().rebuild_policy_state(old)
    db.session.commit()
    assert row_snapshot(current.identity) == before
    assert old.policy_status == "renewed" and not old.is_active


def test_home_financial_only_log_does_not_remove_existing_detail(client, db, commissioned):
    term, _, _, headers = commissioned
    assert issue(client, term, headers).status_code == 200
    tx = endorsement(db, term)
    home = make_home_policy(db, linked_policy_id=term.id)
    detail = models.HomePolicyDetail(home_policy_id=home.id, policy_type="homeowner", dwelling_limit=500000)
    log = models.HomePolicyChangeLog(
        home_policy_id=home.id, effective_date=date(2026, 2, 1), linked_policy_event_id=tx.id,
    )
    db.session.add_all([detail, log])
    db.session.commit()
    response = client.delete(f"/api/policy-events/{tx.id}", headers=headers, json=policy_payload(term))
    assert response.status_code == 200, response.get_json()
    db.session.expire_all()
    assert db.session.get(models.HomePolicyDetail, detail.id).dwelling_limit == Decimal("500000")


@pytest.mark.parametrize("newer", [False, True])
def test_auto_undo_preserves_latest_only_rule(client, db, commissioned, newer):
    term, _, _, headers = commissioned
    assert issue(client, term, headers).status_code == 200
    tx = endorsement(db, term)
    ledger(db, term, tx)
    auto = make_auto_policy(db, linked_policy_id=term.id)
    log = models.AutoChangeLog(auto_policy_id=auto.id, effective_date=date(2026, 2, 1), linked_policy_event_id=tx.id)
    db.session.add(log)
    db.session.flush()
    member = make_member(db, db.session.get(models.Account, term.client_customer_code))
    driver = models.AutoDriver(
        auto_policy_id=auto.id, first_name="Added", last_name="Driver",
        created_in_change_log_id=log.id, added_date=date(2026, 2, 1), member_id=member.id,
    )
    db.session.add(driver)
    if newer:
        db.session.add(models.AutoChangeLog(auto_policy_id=auto.id, effective_date=date(2026, 3, 1)))
    db.session.commit()
    driver_id, tx_id = driver.id, tx.id
    response = client.delete(f"/api/policy-events/{tx_id}", headers=headers, json=policy_payload(term))
    assert response.status_code == (400 if newer else 200), response.get_json()
    db.session.expire_all()
    assert (db.session.get(models.AutoDriver, driver_id) is not None) == newer
    assert (db.session.get(models.PolicyTransaction, tx_id) is not None) == newer


@pytest.mark.parametrize("kind", ["auto", "home"])
@pytest.mark.parametrize("operation", ["assets", "financial_log", "insureds"])
def test_bound_historical_coverage_is_read_only(client, db, commissioned, kind, operation):
    _, _, _, headers = commissioned
    old, _, _ = chain(db, commissioned)
    factory = make_auto_policy if kind == "auto" else make_home_policy
    shell = factory(db, linked_policy_id=old.id)
    if operation == "assets":
        suffix, payload = ("assets", {"vehicles": [], "drivers": []}) if kind == "auto" else ("detail", {"dwelling_limit": 1})
        response = client.put(f"/api/{kind}-policy/{shell.id}/{suffix}", headers=headers, json=payload)
    elif operation == "insureds":
        response = client.put(
            f"/api/policies/{old.id}/insureds", headers=headers,
            json=policy_payload(old, {"member_ids": []}),
        )
    else:
        response = client.post(f"/api/{kind}-policy/{shell.id}/transactions", headers=headers, json={
            "effective_date": "2026-02-01", "premium_change": 100,
        })
    assert response.status_code == 400, response.get_json()


@pytest.mark.parametrize("field,value", [
    ("policy_id", 9999), ("transaction_type", "NBS"), ("writing_user_id", 9999), ("branch_id", 9999),
])
def test_edit_cannot_relocate_or_reassign_transaction(client, db, commissioned, field, value):
    term, _, _, headers = commissioned
    assert issue(client, term, headers).status_code == 200
    tx = endorsement(db, term)
    old = getattr(tx, field)
    response = client.put(
        f"/api/policy-events/{tx.id}", headers=headers,
        json=policy_payload(term, {field: value, "premium": 777}),
    )
    assert response.status_code == 400, response.get_json()
    db.session.expire_all()
    assert getattr(tx, field) == old and tx.premium == Decimal("100")


@pytest.mark.parametrize("source", ["payment", "statement", "reconciliation"])
def test_concurrent_financial_protection_serializes_before_delete(app, client, db, commissioned, source):
    from app.services.policy.history_service import lock_term
    from app.services.policy.ledger_service import record_payment
    from app.services.commissions.statement_service import manual_match_item

    term, _, operator, headers = commissioned
    assert issue(client, term, headers).status_code == 200
    tx = endorsement(db, term)
    tx_id = tx.id
    engine = db.engine
    schema = db.session.execute(sa.text("SELECT current_schema()")).scalar_one()
    blocker = db.session.execute(sa.text("SELECT pg_backend_pid()")).scalar_one()
    lock_term(term)
    if source == "payment":
        record_payment(term.id, Decimal("10"), "COMMISSION_RECEIVED", date(2026, 2, 1), created_by=operator.id)
    elif source == "statement":
        stmt = models.InsurerStatement(insurance_company_id=term.insurance_company_id, statement_month="2026-02")
        db.session.add(stmt)
        db.session.flush()
        item = models.StatementItem(statement_id=stmt.id, raw_policy_number=term.policy_number, raw_commission=10)
        db.session.add(item)
        db.session.flush()
        manual_match_item(item.id, tx_id)
    else:
        tx.reconciled = True
        tx.reconciled_by = operator.id
    db.session.flush()

    def execute():
        with app.test_client() as worker:
            return worker.delete(
                f"/api/policy-events/{tx_id}", headers=headers, json=policy_payload(term),
            ).status_code

    with ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(execute)
        try:
            deadline, blocked = monotonic() + 4, False
            while monotonic() < deadline:
                with engine.connect() as observer:
                    blocked = observer.execute(sa.text(
                        "SELECT EXISTS (SELECT 1 FROM pg_stat_activity "
                        "WHERE application_name = :schema AND wait_event_type = 'Lock' "
                        "AND :blocker = ANY(pg_blocking_pids(pid)))"
                    ), {"schema": schema, "blocker": blocker}).scalar_one()
                if blocked:
                    break
                sleep(0.02)
            assert blocked, "Delete did not wait for the financial producer's chain lock."
            db.session.commit()
        finally:
            db.session.rollback()
        assert future.result(timeout=10) == 400
    db.session.expire_all()
    assert db.session.get(models.PolicyTransaction, tx_id) is not None


@pytest.mark.parametrize("operation", ["ordinary", "hard", "event"])
def test_term_deletion_preserves_documents_coverage_and_provenance(client, db, commissioned, tmp_path, operation):
    term, _, operator, headers = commissioned
    assert issue(client, term, headers).status_code == 200
    tx = models.PolicyTransaction.query.one()
    home = make_home_policy(db, linked_policy_id=term.id, policy_status="active")
    auto = make_auto_policy(db, linked_policy_id=term.id, policy_status="active")
    coverage = models.CommercialPolicyCoverage(policy_id=term.id, client_customer_code=term.client_customer_code)
    db.session.add(coverage)
    db.session.flush()
    logs = [
        models.AutoChangeLog(auto_policy_id=auto.id, effective_date=date(2026, 1, 1), linked_policy_event_id=tx.id),
        models.HomePolicyChangeLog(home_policy_id=home.id, effective_date=date(2026, 1, 1), linked_policy_event_id=tx.id),
        models.CommercialCoverageChangeLog(coverage_id=coverage.id, effective_date=date(2026, 1, 1), linked_policy_event_id=tx.id),
    ]
    category = models.DocumentCategory(name="History evidence")
    db.session.add(category)
    db.session.flush()
    file = tmp_path / "issued-evidence.pdf"
    file.write_bytes(b"Keep immutable issued evidence")
    document = models.Document(
        client_customer_code=term.client_customer_code, policy_id=term.id,
        document_category_id=category.id, filename="Issued.pdf", stored_filename=file.name, file_path=str(file),
    )
    legacy = models.ClientDocument(client_customer_code=term.client_customer_code, policy_id=term.id, filename="legacy.pdf")
    activity = models.ClientActivity(
        client_customer_code=term.client_customer_code, related_policy_id=term.id,
        activity_type="manual", title="Retained policy activity",
    )
    db.session.add_all([document, legacy, activity, *logs])
    db.session.commit()
    term_id, identity_id, tx_id = term.id, term.policy_id, tx.id
    if operation == "ordinary":
        response = client.delete(f"/api/policies/{term_id}", headers=headers, json=policy_payload(term))
    elif operation == "hard":
        operator.is_admin = True
        db.session.commit()
        response = client.post(
            f"/api/admin/policies/{term_id}/hard-delete", headers=headers, json=policy_payload(term),
        )
    else:
        response = client.delete(f"/api/policy-events/{tx_id}", headers=headers, json=policy_payload(term))
    assert response.status_code in (200, 204), response.get_json()
    db.session.expire_all()
    assert db.session.get(models.PolicyTerm, term_id) is None
    assert db.session.get(models.Policy, identity_id) is None
    assert models.BillingLedger.query.count() == models.CommissionAllocation.query.count() == 0
    assert document.policy_id is None and legacy.policy_id is None and activity.related_policy_id is None
    assert coverage.policy_id is None
    assert auto.linked_policy_id is None and home.linked_policy_id is None
    assert auto.policy_status == home.policy_status == "quote"
    assert all(row.linked_policy_event_id is None for row in logs)
    assert file.read_bytes() == b"Keep immutable issued evidence"
    audit = models.AuditLog.query.filter_by(operation="delete", entity_type="policy").one()
    assert "coverage_links" in audit.changes and term.policy_number in audit.changes


def test_statement_reconciliation_cannot_be_applied_twice_even_with_discrepancy(client, db, commissioned):
    from app.services.commissions.statement_service import reconcile_statement, unmatch_item
    term, _, operator, headers = commissioned
    assert issue(client, term, headers).status_code == 200
    tx = models.PolicyTransaction.query.one()
    item = statement_match(db, term, tx)
    item.discrepancy_amount = 1
    db.session.commit()
    result = reconcile_statement(item.statement_id, user_id=operator.id)
    assert result["status"] == "discrepancy"
    db.session.commit()
    for callback in (
        lambda: reconcile_statement(item.statement_id, user_id=operator.id),
        lambda: unmatch_item(item.id),
    ):
        with pytest.raises(ValueError, match="closed"):
            callback()
        db.session.rollback()
    assert models.BillingLedger.query.filter_by(entry_type="COMMISSION_RECEIVED").count() == 1


def test_protected_renewal_cannot_be_bypassed_by_rewrite(client, db, commissioned):
    term, _, _, headers = commissioned
    assert issue(client, term, headers).status_code == 200
    tx = make_policy_event(db, term, transaction_type="RWL")
    tx.reconciled = True
    db.session.commit()
    response = client.post("/api/policy-events", headers=headers, json={
        "policy_id": term.id, "transaction_type": "REW", "premium": 2000,
        "start_date": "2026-01-01", "statement_month": "2026-01", "version": term.version,
    })
    assert response.status_code == 400, response.get_json()
    db.session.expire_all()
    assert db.session.get(models.PolicyTransaction, tx.id).reconciled
    assert models.PolicyTransaction.query.filter_by(transaction_type="REW").count() == 0


def test_direct_recalculation_refreshes_accruals_and_operator_without_changing_writer(client, db, commissioned):
    term, writer, operator, headers = commissioned
    assert issue(client, term, headers).status_code == 200
    tx = models.PolicyTransaction.query.one()
    agreement = db.session.get(models.CommissionCompanyAgreement, term.commission_agreement_id)
    agreement.commission_rate = Decimal("0.2")
    operator.is_admin = True
    db.session.commit()
    response = client.post("/api/commissions/calculate", headers=headers, json={"policy_event_id": tx.id})
    assert response.status_code == 200, response.get_json()
    assert response.get_json()["calculation"]["agent_amount"] == 120
    db.session.expire_all()
    assert models.BillingLedger.query.one().amount == Decimal("200")
    assert term.actual_commission == tx.actual_commission == Decimal("120")
    assert tx.writing_user_id == writer.id and tx.processed_by_user_id == operator.id


def test_direct_calculation_cannot_redirect_commission_to_operator(client, db, commissioned):
    term, writer, operator, headers = commissioned
    assert issue(client, term, headers).status_code == 200
    tx = models.PolicyTransaction.query.one()
    operator.is_admin = True
    db.session.commit()
    response = client.post("/api/commissions/calculate", headers=headers, json={
        "policy_event_id": tx.id, "user_id": operator.id,
    })
    assert response.status_code == 400, response.get_json()
    db.session.expire_all()
    assert models.CommissionAllocation.query.filter_by(transaction_id=tx.id, recipient_type="agent").one().recipient_id == writer.id


def test_eligible_revert_clears_financial_history_but_preserves_home_coverage(client, db, commissioned):
    term, _, _, headers = commissioned
    assert issue(client, term, headers).status_code == 200
    tx = models.PolicyTransaction.query.one()
    home = make_home_policy(db, linked_policy_id=term.id, policy_status="active")
    term.home_policy_id = home.id
    detail = models.HomePolicyDetail(home_policy_id=home.id, policy_type="homeowner", dwelling_limit=500000)
    log = models.HomePolicyChangeLog(
        home_policy_id=home.id, effective_date=date(2026, 1, 1), linked_policy_event_id=tx.id,
        before_state={}, after_state={"policy_type": "homeowner", "dwelling_limit": 500000},
    )
    db.session.add_all([detail, log])
    db.session.commit()
    tx_id = tx.id
    response = client.post(
        f"/api/policies/{term.id}/revert-to-quote", headers=headers, json=policy_payload(term),
    )
    assert response.status_code == 200, response.get_json()
    db.session.expire_all()
    assert term.issued_at is None and home.policy_status == "quote"
    assert log.linked_policy_event_id is None and detail.dwelling_limit == Decimal("500000")
    assert db.session.get(models.PolicyTransaction, tx_id) is None
    assert models.BillingLedger.query.count() == models.CommissionAllocation.query.count() == 0


@pytest.mark.parametrize("operation", ["edit", "ordinary", "hard", "revert"])
def test_financial_audit_failure_cannot_be_committed_by_after_request(client, db, commissioned, monkeypatch, operation):
    from app.services.policy import history_service
    term, _, operator, headers = commissioned
    assert issue(client, term, headers).status_code == 200
    tx = models.PolicyTransaction.query.one()
    term_id, identity_id, tx_id = term.id, term.policy_id, tx.id

    def fail(*args, **kwargs):
        raise RuntimeError("Injected financial audit failure")

    monkeypatch.setattr(history_service, "create_audit_log", fail)
    if operation == "edit":
        response = client.put(
            f"/api/policy-events/{tx_id}", headers=headers,
            json=policy_payload(term, {"premium": 777}),
        )
    elif operation == "ordinary":
        response = client.delete(f"/api/policies/{term_id}", headers=headers, json=policy_payload(term))
    elif operation == "hard":
        operator.is_admin = True
        db.session.commit()
        response = client.post(
            f"/api/admin/policies/{term_id}/hard-delete", headers=headers, json=policy_payload(term),
        )
    else:
        response = client.post(
            f"/api/policies/{term_id}/revert-to-quote", headers=headers, json=policy_payload(term),
        )
    assert response.status_code == 500, response.get_json()
    db.session.expire_all()
    assert db.session.get(models.Policy, identity_id).current_term_id == term_id
    assert db.session.get(models.PolicyTerm, term_id).issued_at is not None
    assert db.session.get(models.PolicyTransaction, tx_id).premium == Decimal("1000")
    assert models.BillingLedger.query.one().amount == Decimal("100")
    assert models.CommissionAllocation.query.count() == 3


def test_ambiguous_same_date_chain_deletion_requires_explicit_correction(client, db, commissioned):
    _, _, _, headers = commissioned
    _, middle, current = chain(db, commissioned)
    current.start_date = middle.start_date
    db.session.commit()
    current_id = current.id
    response = client.delete(f"/api/policies/{current_id}", headers=headers, json=policy_payload(current))
    assert response.status_code == 400, response.get_json()
    db.session.expire_all()
    assert current.identity.current_term_id == current_id and current.is_active
    assert not middle.is_active
