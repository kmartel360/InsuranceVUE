"""DR-07 independent renewal snapshots on disposable PostgreSQL."""

from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from decimal import Decimal
import json
from time import monotonic, sleep

import pytest
import sqlalchemy as sa

import models
from app.services.policy import history_service
from app.services.policy import renewal_snapshot_service as snapshots
from tests.factories import make_auto_policy, make_home_policy, make_member
from tests.test_financial_history import commissioned, issue


PAYLOAD = {
    "action": "renewal", "start_date": "2027-01-01", "expiry_date": "2028-01-01",
    "premium": 0, "statement_month": "2027-01",
}


def renew(client, term, headers, **overrides):
    return client.post(
        f"/api/policies/{term.id}/actions", headers=headers,
        json={**PAYLOAD, "version": term.version, **overrides},
    )


def equal_fields(old, new, excluded):
    for column in old.__table__.columns:
        if column.key not in excluded:
            assert getattr(new, column.key) == getattr(old, column.key), column.key


@pytest.fixture
def snapshot_source(client, db, commissioned):
    term, writer, operator, headers = commissioned
    assert issue(client, term, headers).status_code == 200
    term.servicing_user_id = operator.id
    term.billing_type = "agency_bill"
    term.renewal_status = "contacted"
    term.last_statement_date = date(2026, 12, 1)
    for prefix in ("mailing", "risk"):
        setattr(term, f"{prefix}_address1", f"{prefix} address")
        setattr(term, f"{prefix}_address2", "Unit 2")
        setattr(term, f"{prefix}_city", "Ottawa")
        setattr(term, f"{prefix}_province", "ON")
        setattr(term, f"{prefix}_postal_code", "K1A 0B1")
    term.mailing_same_as_account = term.risk_same_as_mailing = False
    account = term.account_rel
    primary = make_member(db, account)
    secondary = make_member(db, account, first_name="Secondary")
    db.session.add_all([
        models.PolicyInsured(policy_id=term.id, member_id=primary.id, role="named_insured"),
        models.PolicyInsured(policy_id=term.id, member_id=secondary.id, role="secondary_insured"),
    ])
    db.session.commit()
    return term, headers, primary, secondary


def add_auto(db, term, member):
    shell = make_auto_policy(
        db, linked_policy_id=term.id, policy_number=term.policy_number,
        client_customer_code=term.client_customer_code, branch_id=term.branch_id,
        insurance_company_id=term.insurance_company_id, insurer_name="Prior carrier",
        insured_name="Retained insured", broker_name="Broker", broker_branch="Branch",
        notes="Retain reference", premium=1000, policy_status="active",
    )
    term.auto_policy_id = shell.id
    log = models.AutoChangeLog(auto_policy_id=shell.id, effective_date=date(2026, 2, 1))
    db.session.add(log)
    db.session.flush()
    vehicle = models.AutoVehicle(
        auto_policy_id=shell.id, year=2024, make="Honda", model="Civic",
        added_date=date(2026, 1, 1), vin="1" * 17, annual_km=12000,
        business_km=6000,
        purchase_price=Decimal("30000.01"), pleasure_pct=0, business_pct=100,
        class_rating="01", liability_star="2", collision_star="3", quoted_premium=0,
        created_in_change_log_id=log.id,
    )
    removed = models.AutoVehicle(
        auto_policy_id=shell.id, year=2020, make="Ford", model="Removed",
        added_date=date(2026, 1, 1), removed_date=date(2026, 6, 1),
    )
    db.session.add_all([vehicle, removed])
    db.session.flush()
    db.session.add_all([
        models.AutoVehicleCoverage(
            auto_vehicle_id=vehicle.id, coverage_code="tpl", limit_amount=2000000,
            deductible=0, is_waived=False, notes="Current",
            endorsements=[{"code": "OPCF43", "extra": {"value": 1}}],
            created_in_change_log_id=log.id,
        ),
        models.AutoVehicleCoverage(
            auto_vehicle_id=vehicle.id, coverage_code="tpl", limit_amount=1000000,
            superseded_in_change_log_id=log.id,
        ),
        models.AutoDriver(
            auto_policy_id=shell.id, member_id=member.id, first_name="Prior",
            last_name="Snapshot", added_date=date(2026, 1, 1),
            principal_vehicle_id=vehicle.id, role="principal",
            convictions=[{"date": "2025-01-01", "extra": {"value": 1}}],
            claims=[{"at_fault": False}], lapses=[{"duration_months": 2}],
            created_in_change_log_id=log.id,
        ),
        models.AutoDriver(
            auto_policy_id=shell.id, member_id=member.id, first_name="Removed",
            last_name="Driver", added_date=date(2026, 1, 1), removed_date=date(2026, 6, 1),
        ),
    ])
    db.session.commit()
    return shell


def add_home(db, term):
    shell = make_home_policy(
        db, linked_policy_id=term.id, policy_number=term.policy_number,
        client_customer_code=term.client_customer_code, branch_id=term.branch_id,
        insurance_company_id=term.insurance_company_id, premium=1000, policy_status="active",
        notes="Home reference",
    )
    term.home_policy_id = shell.id
    db.session.add_all([
        models.HomePolicyDetail(
            home_policy_id=shell.id, policy_type="homeowner", risk_address="Risk",
            dwelling_limit=500000, contents_limit=0, all_risk_contents=True,
            mortgagee_name="Bank", endorsements=[{"code": "WATER", "extra": {"value": 1}}],
        ),
        models.HomePolicyChangeLog(home_policy_id=shell.id, effective_date=date(2026, 2, 1)),
    ])
    db.session.commit()
    return shell


def add_commercial(db, term):
    coverage = models.CommercialPolicyCoverage(
        policy_id=term.id, client_customer_code=term.client_customer_code, status="confirmed",
        insurance_company_id=term.insurance_company_id, description_of_operations="Operations",
        coverage_data={"limits": {"liability": 2000000}, "premium": 0},
        attached_specialty_steps=[{"step_id": 12, "name": "Specialty"}],
    )
    db.session.add(coverage)
    db.session.flush()
    db.session.add_all([
        models.CommercialPolicyCoverageLocation(
            coverage_id=coverage.id, order_position=i, address_line1=f"Location {i}",
            building_limit=100000 + i, contents_total=0, sewer_backup=True,
        ) for i in (0, 1)
    ])
    db.session.add(models.CommercialCoverageChangeLog(
        coverage_id=coverage.id, effective_date=date(2026, 2, 1),
    ))
    db.session.commit()
    return coverage


def test_shared_snapshot_and_reset_rules(client, db, snapshot_source):
    term, headers, primary, secondary = snapshot_source
    response = renew(client, term, headers)
    assert response.status_code == 200, response.get_json()
    new = db.session.get(models.PolicyTerm, response.get_json()["id"])
    for name in (
        "mailing_same_as_account", "risk_same_as_mailing", "writing_user_id",
        "servicing_user_id", "branch_id", "billing_type", "insurance_company_id", "line_of_business_id",
    ):
        assert getattr(new, name) == getattr(term, name), name
    for prefix in ("mailing", "risk"):
        for field in ("address1", "address2", "city", "province", "postal_code"):
            assert getattr(new, f"{prefix}_{field}") == getattr(term, f"{prefix}_{field}")
    assert new.start_date == date(2027, 1, 1) and new.expiry_date == date(2028, 1, 1)
    assert new.premium == 0 and new.latest_premium == 0
    assert new.renewal_status == "pending" and new.last_statement_date is None
    assert new.cancellation_date is None and new.issued_at is not None
    assert {(r.member_id, r.role) for r in new.policy_insureds} == {
        (primary.id, "named_insured"), (secondary.id, "secondary_insured"),
    }
    assert new.policy_id == term.policy_id and new.term_sequence == term.term_sequence + 1
    assert [r.transaction_type for r in new.transactions] == ["RWL"]
    assert all(not row.reconciled for row in new.transactions)


@pytest.mark.parametrize("kind", ["auto", "home", "commercial"])
def test_independent_coverage_snapshot(client, db, snapshot_source, kind):
    term, headers, member, _ = snapshot_source
    source = {"auto": lambda: add_auto(db, term, member),
              "home": lambda: add_home(db, term),
              "commercial": lambda: add_commercial(db, term)}[kind]()
    response = renew(client, term, headers)
    assert response.status_code == 200, response.get_json()
    new = db.session.get(models.PolicyTerm, response.get_json()["id"])
    if kind == "commercial":
        copied = models.CommercialPolicyCoverage.query.filter_by(policy_id=new.id).one()
        equal_fields(source, copied, {"id", "policy_id", "_version", "created_at", "updated_at"})
        for old_location, new_location in zip(source.locations, copied.locations, strict=True):
            equal_fields(old_location, new_location, {"id", "coverage_id", "created_at", "updated_at"})
            assert old_location.id != new_location.id
        copied.coverage_data["limits"]["liability"] = 1
        copied.attached_specialty_steps[0]["name"] = "Changed"
        assert source.coverage_data["limits"]["liability"] == 2000000
        assert source.attached_specialty_steps[0]["name"] == "Specialty"
        assert models.CommercialCoverageChangeLog.query.filter_by(coverage_id=copied.id).count() == 0
    else:
        copied = db.session.get(type(source), getattr(new, f"{kind}_policy_id"))
        assert copied is not None and copied.id != source.id
        assert copied.linked_policy_id == new.id and source.linked_policy_id == term.id
        equal_fields(source, copied, {
            "id", "linked_policy_id", "premium", "start_date", "expiry_date", "_version",
            "created_at", "updated_at",
        })
        assert copied.premium == 0 and copied.start_date == new.start_date
        assert copied.expiry_date == new.expiry_date and copied.policy_status == "active"
        assert copied.change_logs.count() == 0
        if kind == "home":
            equal_fields(source.detail, copied.detail, {"id", "home_policy_id", "created_at", "updated_at"})
            copied.detail.endorsements[0]["extra"]["value"] = 2
            assert source.detail.endorsements[0]["extra"]["value"] == 1
            copied.detail.contents_limit = 123
        else:
            old_v = source.vehicles.filter_by(removed_date=None).one()
            new_v = copied.vehicles.one()
            equal_fields(old_v, new_v, {
                "id", "auto_policy_id", "added_date", "created_in_change_log_id", "created_at", "updated_at",
                "business_km",
            })
            assert new_v.added_date == new.start_date and new_v.created_in_change_log_id is None
            assert len(new_v.coverages) == 1
            old_c = next(c for c in old_v.coverages if c.superseded_in_change_log_id is None)
            new_c = new_v.coverages[0]
            equal_fields(old_c, new_c, {"id", "auto_vehicle_id", "created_in_change_log_id"})
            old_d = source.drivers.filter_by(removed_date=None).one()
            new_d = copied.drivers.one()
            equal_fields(old_d, new_d, {
                "id", "auto_policy_id", "added_date", "principal_vehicle_id",
                "created_in_change_log_id", "created_at", "updated_at",
            })
            assert new_d.principal_vehicle_id == new_v.id
            assert new_d.member_id == member.id and new_d.added_date == new.start_date
            new_d.convictions[0]["extra"]["value"] = 2
            new_c.endorsements[0]["extra"]["value"] = 2
            assert old_d.convictions[0]["extra"]["value"] == 1
            assert old_c.endorsements[0]["extra"]["value"] == 1
            new_v.make = "Changed"
        db.session.commit()
        db.session.expire_all()
        if kind == "home":
            assert source.detail.contents_limit == 0
        else:
            assert source.vehicles.filter_by(removed_date=None).one().make == "Honda"


@pytest.mark.parametrize("selection", [[], "secondary"])
def test_explicit_insured_selection(client, db, snapshot_source, selection):
    term, headers, primary, secondary = snapshot_source
    ids = [secondary.id] if selection == "secondary" else []
    response = renew(client, term, headers, named_insured_ids=ids)
    assert response.status_code == 200, response.get_json()
    assert {(r.member_id, r.role) for r in term.identity.current_term.policy_insureds} == {
        (mid, "named_insured") for mid in ids
    }
    assert len(term.policy_insureds) == 2


@pytest.mark.parametrize("selection", [[True], ["1"], [0], [-1], [1, 1], [99999999], "bad"])
def test_invalid_insured_selection_rolls_back(client, db, snapshot_source, selection):
    term, headers, _, _ = snapshot_source
    before = history_service.row_snapshot(term)
    response = renew(client, term, headers, named_insured_ids=selection)
    assert response.status_code == 422, response.get_json()
    db.session.expire_all()
    assert history_service.row_snapshot(term) == before
    assert models.PolicyTerm.query.count() == 1


@pytest.mark.parametrize("kind", ["auto", "home", "commercial"])
@pytest.mark.parametrize("failure", ["calculator", "audit"])
def test_snapshot_creation_rolls_back_on_failure(client, db, snapshot_source, monkeypatch, kind, failure):
    term, headers, member, _ = snapshot_source
    {"auto": lambda: add_auto(db, term, member), "home": lambda: add_home(db, term),
     "commercial": lambda: add_commercial(db, term)}[kind]()
    tracked = (
        models.Policy, models.PolicyTerm, models.PolicyTransaction, models.PolicyInsured,
        models.AutoPolicy, models.AutoVehicle, models.AutoVehicleCoverage, models.AutoDriver,
        models.HomePolicy, models.HomePolicyDetail, models.CommercialPolicyCoverage,
        models.CommercialPolicyCoverageLocation, models.CommissionAllocation, models.BillingLedger,
    )
    before = {model: model.query.count() for model in tracked}
    old_state = deepcopy(history_service.row_snapshot(term))

    def fail(*args, **kwargs):
        raise RuntimeError("Injected renewal failure")

    if failure == "calculator":
        monkeypatch.setattr(
            "app.services.commissions.commission_calculator.CommissionCalculator.calculate_for_transaction", fail,
        )
    else:
        monkeypatch.setattr("app.services.policy.history_service.create_audit_log", fail)
    response = renew(client, term, headers)
    assert response.status_code == 500, response.get_json()
    db.session.expire_all()
    assert {model: model.query.count() for model in tracked} == before
    assert history_service.row_snapshot(term) == old_state
    assert term.identity.current_term_id == term.id


@pytest.mark.parametrize("kind", ["auto", "home"])
@pytest.mark.parametrize("links", ["forward", "reverse", "both"])
def test_legacy_link_directions_are_copied_without_relinking_source(client, db, snapshot_source, kind, links):
    term, headers, member, _ = snapshot_source
    source = add_auto(db, term, member) if kind == "auto" else add_home(db, term)
    if links == "forward":
        source.linked_policy_id = None
    elif links == "reverse":
        setattr(term, f"{kind}_policy_id", None)
    db.session.commit()
    before = history_service.row_snapshot(source)
    response = renew(client, term, headers)
    assert response.status_code == 200, response.get_json()
    copied = db.session.get(type(source), getattr(term.identity.current_term, f"{kind}_policy_id"))
    assert copied is not None and copied.id != source.id
    assert history_service.row_snapshot(source) == before


@pytest.mark.parametrize("kind", ["auto", "home"])
def test_ambiguous_coverage_links_reject_atomically(client, db, snapshot_source, kind):
    term, headers, member, _ = snapshot_source
    if kind == "auto":
        add_auto(db, term, member)
        make_auto_policy(db, linked_policy_id=term.id)
    else:
        add_home(db, term)
        make_home_policy(db, linked_policy_id=term.id)
    before = history_service.row_snapshot(term)
    response = renew(client, term, headers)
    assert response.status_code == 422, response.get_json()
    db.session.expire_all()
    assert history_service.row_snapshot(term) == before
    assert models.PolicyTerm.query.count() == 1


def test_noncurrent_principal_vehicle_rejects_instead_of_losing_assignment(client, db, snapshot_source):
    term, headers, member, _ = snapshot_source
    shell = add_auto(db, term, member)
    driver = shell.drivers.filter_by(removed_date=None).one()
    driver.principal_vehicle_id = shell.vehicles.filter(
        models.AutoVehicle.removed_date.is_not(None),
    ).one().id
    db.session.commit()
    response = renew(client, term, headers)
    assert response.status_code == 422, response.get_json()
    db.session.expire_all()
    assert term.identity.current_term_id == term.id
    assert models.AutoPolicy.query.count() == 1


@pytest.mark.parametrize("kind", ["auto", "home", "commercial"])
def test_new_term_edits_are_independent_and_historical_coverage_is_readonly(client, db, snapshot_source, kind):
    term, headers, member, _ = snapshot_source
    source = {"auto": lambda: add_auto(db, term, member), "home": lambda: add_home(db, term),
              "commercial": lambda: add_commercial(db, term)}[kind]()
    response = renew(client, term, headers)
    assert response.status_code == 200, response.get_json()
    new = term.identity.current_term
    if kind == "commercial":
        copied = models.CommercialPolicyCoverage.query.filter_by(policy_id=new.id).one()
        path, field = "/api/commercial-coverage-v2", "description_of_operations"
    else:
        copied = db.session.get(type(source), getattr(new, f"{kind}_policy_id"))
        path, field = f"/api/{kind}-policy", "notes"
    before = getattr(source, field)
    response = client.put(f"{path}/{copied.id}", headers=headers, json={field: "New term only"})
    assert response.status_code == 200, response.get_json()
    response = client.put(f"{path}/{source.id}", headers=headers, json={field: "Must not change"})
    assert response.status_code == 400, response.get_json()
    db.session.expire_all()
    assert getattr(copied, field) == "New term only" and getattr(source, field) == before


@pytest.mark.parametrize("kind", ["auto", "home", "commercial"])
def test_renewal_waits_for_coverage_write_and_copies_committed_state(app, client, db, snapshot_source, kind):
    term, headers, member, _ = snapshot_source
    source = {"auto": lambda: add_auto(db, term, member), "home": lambda: add_home(db, term),
              "commercial": lambda: add_commercial(db, term)}[kind]()
    engine, term_id = db.engine, term.id
    policy_version = term.version
    schema = db.session.execute(sa.text("SELECT current_schema()")).scalar_one()
    blocker = db.session.execute(sa.text("SELECT pg_backend_pid()")).scalar_one()
    if kind == "commercial":
        history_service.lock_commercial_coverage(source)
        source.description_of_operations = "Committed before renewal"
    else:
        history_service.lock_coverage_policy(source)
        source.notes = "Committed before renewal"
    db.session.flush()

    def execute():
        with app.test_client() as worker:
            response = worker.post(
                f"/api/policies/{term_id}/actions", headers=headers,
                json={**PAYLOAD, "version": policy_version},
            )
            return response.status_code, response.get_json()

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
            assert blocked, "Renewal did not wait for the coverage writer."
            db.session.commit()
        finally:
            db.session.rollback()
        status, body = future.result(timeout=10)
        assert status == 200, body
    db.session.expire_all()
    new = term.identity.current_term
    if kind == "commercial":
        copied = models.CommercialPolicyCoverage.query.filter_by(policy_id=new.id).one()
        assert copied.description_of_operations == "Committed before renewal"
    else:
        copied = db.session.get(type(source), getattr(new, f"{kind}_policy_id"))
        assert copied.notes == "Committed before renewal"


@pytest.mark.parametrize("kind", ["auto", "home", "commercial"])
def test_second_renewal_keeps_each_snapshot_separate(client, db, snapshot_source, kind):
    term, headers, member, _ = snapshot_source
    source = {"auto": lambda: add_auto(db, term, member), "home": lambda: add_home(db, term),
              "commercial": lambda: add_commercial(db, term)}[kind]()
    assert renew(client, term, headers).status_code == 200
    middle = term.identity.current_term
    response = renew(
        client, middle, headers, start_date="2028-01-01", expiry_date="2029-01-01",
        statement_month="2028-01",
    )
    assert response.status_code == 200, response.get_json()
    latest = term.identity.current_term
    assert len({term.id, middle.id, latest.id}) == 3
    if kind == "commercial":
        rows = models.CommercialPolicyCoverage.query.order_by(models.CommercialPolicyCoverage.id).all()
    else:
        rows = type(source).query.order_by(type(source).id).all()
    assert len(rows) == 3 and len({row.id for row in rows}) == 3
    assert not term.is_active and not middle.is_active and latest.is_active


@pytest.mark.parametrize("model,carried,reset", [
    (models.AutoVehicle, snapshots.VEHICLE_FIELDS, {
        "auto_policy_id", "added_date", "removed_date", "created_in_change_log_id", "removed_in_change_log_id",
    }),
    (models.AutoDriver, snapshots.DRIVER_FIELDS, {
        "auto_policy_id", "added_date", "removed_date", "principal_vehicle_id",
        "created_in_change_log_id", "removed_in_change_log_id",
    }),
    (models.AutoVehicleCoverage, snapshots.VEHICLE_COVERAGE_FIELDS, {
        "auto_vehicle_id", "created_in_change_log_id", "superseded_in_change_log_id",
    }),
    (models.HomePolicyDetail, (*snapshots.HOME_DETAIL_FIELDS, "endorsements"), {"home_policy_id"}),
    (models.CommercialPolicyCoverage, snapshots.COMMERCIAL_FIELDS, {"policy_id", "_version"}),
    (models.CommercialPolicyCoverageLocation, ("order_position", *snapshots.LOCATION_FIELDS), {"coverage_id"}),
])
def test_snapshot_matrix_classifies_every_model_column(model, carried, reset):
    lifecycle = {"id", "created_at", "updated_at"} & set(model.__table__.columns.keys())
    assert set(model.__table__.columns.keys()) == set(carried) | reset | lifecycle
    assert not set(carried) & reset


@pytest.mark.parametrize("kind", ["auto", "home"])
def test_empty_coverage_shells_do_not_invent_assets_or_detail(client, db, snapshot_source, kind):
    term, headers, _, _ = snapshot_source
    factory = make_auto_policy if kind == "auto" else make_home_policy
    source = factory(
        db, linked_policy_id=term.id, policy_number=term.policy_number,
        client_customer_code=term.client_customer_code, branch_id=term.branch_id,
        insurance_company_id=term.insurance_company_id, policy_status="active",
    )
    setattr(term, f"{kind}_policy_id", source.id)
    db.session.commit()
    response = renew(client, term, headers)
    assert response.status_code == 200, response.get_json()
    copied = db.session.get(type(source), getattr(term.identity.current_term, f"{kind}_policy_id"))
    if kind == "auto":
        assert copied.vehicles.count() == copied.drivers.count() == 0
    else:
        assert copied.detail is None


@pytest.mark.parametrize("kind", ["auto", "home", "commercial"])
def test_renewal_keeps_prior_paid_finances_and_evidence(client, db, snapshot_source, kind):
    term, headers, member, _ = snapshot_source
    {"auto": lambda: add_auto(db, term, member), "home": lambda: add_home(db, term),
     "commercial": lambda: add_commercial(db, term)}[kind]()
    event = models.PolicyTransaction.query.filter_by(policy_id=term.id).one()
    event.status = "paid"
    event.reconciled = True
    db.session.commit()
    before = (
        history_service.row_snapshot(event),
        [history_service.row_snapshot(row) for row in event.allocations],
        [history_service.row_snapshot(row) for row in event.ledger_entries],
    )
    response = renew(client, term, headers)
    assert response.status_code == 200, response.get_json()
    db.session.expire_all()
    assert (
        history_service.row_snapshot(event),
        [history_service.row_snapshot(row) for row in event.allocations],
        [history_service.row_snapshot(row) for row in event.ledger_entries],
    ) == before
    new = term.identity.current_term
    audit = models.AuditLog.query.filter_by(entity_type="policy", entity_id=str(new.id), operation="renew").one()
    assert json.loads(audit.changes)["before"]["source_term_id"] == term.id


@pytest.mark.parametrize("operation", ["create", "relink", "location", "specialty", "commit"])
def test_commercial_historical_mutations_cannot_bypass_snapshot_boundary(client, db, snapshot_source, operation):
    term, headers, _, _ = snapshot_source
    source = add_commercial(db, term)
    assert renew(client, term, headers).status_code == 200
    current = models.CommercialPolicyCoverage.query.filter_by(policy_id=term.identity.current_term_id).one()
    root = "/api/commercial-coverage-v2"
    if operation == "create":
        source.policy_id = None
        db.session.commit()
        response = client.post(f"{root}/", headers=headers, json={"policy_id": term.id})
    elif operation == "relink":
        response = client.put(f"{root}/{current.id}", headers=headers, json={"policy_id": term.id})
    elif operation == "location":
        response = client.post(f"{root}/{source.id}/locations", headers=headers, json={"address_line1": "Wrong"})
    elif operation == "specialty":
        response = client.post(f"{root}/{source.id}/specialty/9999", headers=headers)
    else:
        response = client.post(f"{root}/{source.id}/changes/commit", headers=headers, json={})
    assert response.status_code == 400, response.get_json()
    db.session.expire_all()
    assert models.CommercialPolicyCoverage.query.count() == 2
    assert current.policy_id == term.identity.current_term_id


def test_standalone_commercial_create_still_allows_unlinked_draft(client, db, snapshot_source):
    _, headers, _, _ = snapshot_source
    response = client.post("/api/commercial-coverage-v2/", headers=headers, json={
        "status": "draft", "coverage_data": {"standalone": True},
    })
    assert response.status_code == 201, response.get_json()
    coverage = db.session.get(models.CommercialPolicyCoverage, response.get_json()["data"]["id"])
    assert coverage.policy_id is None and coverage.coverage_data == {"standalone": True}
