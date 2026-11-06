from copy import deepcopy
from datetime import date
import importlib.util
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations
from marshmallow import ValidationError
import pytest
import sqlalchemy as sa

import models
from app.api.auto_policy.drivers import _serialize_driver
from app.api.schemas import RewriteAutoDriverInputSchema
from app.services.auto_policy.driver_contract import (
    driver_assignments, normalize_driver_details, validate_driver_assignments, derive_driver_exclusions,
)
from app.services.auto_policy.state_service import AutoPolicyStateService
from tests.factories import make_account, make_auto_policy, make_member, make_policy


VEHICLES = [{"vehicle_uuid": "car-one", "id": 1}, {"vehicle_uuid": "car-two", "id": 2}]


def assignment(key, role="principal"):
    return {"vehicle_key": key, "role": role}


def setup_policy(db):
    account = make_account(db)
    member = make_member(db, account)
    policy = make_auto_policy(db, client_customer_code=account.customer_code)
    state = {
        "vehicles": [
            {"vehicle_uuid": key, "year": 2020, "make": "Honda", "model": model, "coverages": []}
            for key, model in [("car-one", "Civic"), ("car-two", "Accord")]
        ],
        "drivers": [{
            "member_id": member.id, "first_name": "Jane", "last_name": "Doe",
            "vehicle_assignments": [assignment("car-one"), assignment("car-two")],
            "suspensions": [{"date": "2025-01-01", "duration_months": 0,
                             "description": "Administrative", "reinstate_date": None}],
        }],
    }
    AutoPolicyStateService.apply_state(policy.id, state, date(2026, 1, 1))
    db.session.commit()
    return policy, member


def test_role_cardinality_and_unknown_pairings():
    drivers = [{"vehicle_assignments": [assignment("car-one"), assignment("car-two")]}]
    drivers += [{"vehicle_assignments": [assignment("car-one", role)]}
                for role in ["secondary", "secondary", "occasional", "occasional", "excluded"]]
    validate_driver_assignments(VEHICLES, drivers)
    validate_driver_assignments(VEHICLES, [])
    assert driver_assignments({"role": "principal"}, VEHICLES) == []
    assert driver_assignments({"role": "principal", "principal_vehicle_id": 1}, VEHICLES) == [assignment("car-one")]
    assert driver_assignments({"role": "principal", "principal_vehicle_id": 1, "vehicle_assignments": []}, VEHICLES) == []


def test_vehicle_quote_metadata_survives_state_save(db):
    policy, _ = setup_policy(db)
    state = AutoPolicyStateService.snapshot(policy.id)
    state["vehicles"][0].update({
        "class_rating": "01", "liability_star": "4",
        "collision_star": "3", "quoted_premium": 6611,
    })
    AutoPolicyStateService.apply_state(policy.id, state, date(2026, 1, 1))
    db.session.commit()
    vehicle = AutoPolicyStateService.snapshot(policy.id)["vehicles"][0]
    assert {field: vehicle[field] for field in (
        "class_rating", "liability_star", "collision_star", "quoted_premium",
    )} == {
        "class_rating": "01", "liability_star": "4",
        "collision_star": "3", "quoted_premium": 6611,
    }


@pytest.mark.parametrize("drivers,match", [
    ([{"vehicle_assignments": [assignment("car-one")]}, {"vehicle_assignments": [assignment("car-one")]}], "at most one"),
    ([{"vehicle_assignments": [assignment("car-one"), assignment("car-one", "excluded")]}], "only one role"),
    ([{"vehicle_assignments": [assignment("wrong-policy")]}], "not on this policy"),
])
def test_invalid_assignments_rejected(drivers, match):
    with pytest.raises(ValueError, match=match):
        validate_driver_assignments(VEHICLES, drivers)


def test_suspensions_are_separate_nullable_history_without_implicit_effects():
    loaded = RewriteAutoDriverInputSchema().load({
        "member_id": 1, "vehicle_assignments": [assignment("car-one", "secondary")],
        "suspensions": [{"date": "2025-01-01", "description": "Administrative", "duration_months": 0}],
    })
    assert loaded["suspensions"][0]["duration_months"] == 0
    assert loaded["suspensions"][0]["reinstate_date"] is None
    assert loaded["lapses"] == []
    assert loaded["role"] is None
    normalized = normalize_driver_details(loaded)
    assert normalized["suspensions"][0]["date"] == "2025-01-01"
    with pytest.raises(ValidationError):
        RewriteAutoDriverInputSchema().load({
            "member_id": 1,
            "suspensions": [{"date": "2025-02-01", "reinstate_date": "2025-01-01"}],
        })


def test_opcf28a_is_derived_only_from_vehicle_exclusions_not_suspensions():
    vehicles = deepcopy(VEHICLES)
    drivers = [{"vehicle_assignments": [assignment("car-one", "excluded")], "suspensions": [{"duration_months": 0}]}]
    derive_driver_exclusions(vehicles, drivers)
    assert vehicles[0]["coverages"] == [{"coverage_code": "opcf_28a", "is_waived": False}]
    assert vehicles[1]["coverages"] == []
    drivers[0]["vehicle_assignments"] = []
    derive_driver_exclusions(vehicles, drivers)
    assert vehicles[0]["coverages"][0]["is_waived"] is True
    rewrite = [{"vehicle_key": "one"}]
    derive_driver_exclusions(rewrite, [{"vehicle_assignments": [assignment("one", "excluded")]}], vehicle_key="vehicle_key")
    assert rewrite[0]["coverages"] == [{"coverage_code": "opcf_28a", "state": "included"}]


def test_production_roundtrip_history_undo_and_omitted_fields(db):
    policy, _ = setup_policy(db)
    before = AutoPolicyStateService.snapshot(policy.id)
    assert len(before["drivers"][0]["vehicle_assignments"]) == 2
    driver = db.session.get(models.AutoDriver, before["drivers"][0]["id"])
    assert driver.principal_vehicle_id is None
    assert _serialize_driver(driver)["suspensions"] == before["drivers"][0]["suspensions"]

    after = deepcopy(before)
    after["drivers"][0]["vehicle_assignments"] = [assignment("car-one", "excluded"), assignment("car-two", "secondary")]
    after["drivers"][0]["suspensions"] = []
    log = AutoPolicyStateService.commit_change(
        policy.id, after, date(2026, 2, 1), generate_document=False,
    )
    assert any(item["field"] == "Vehicle Assignments" for item in log.change_summary)
    assert any(item["field"] == "Licence Suspensions" for item in log.change_summary)
    AutoPolicyStateService.undo_change_log(log.id)
    db.session.commit()
    db.session.expire_all()
    assert AutoPolicyStateService.snapshot(policy.id)["drivers"][0]["vehicle_assignments"] == before["drivers"][0]["vehicle_assignments"]
    assert AutoPolicyStateService.snapshot(policy.id)["drivers"][0]["suspensions"] == before["drivers"][0]["suspensions"]
    assert AutoPolicyStateService.snapshot(policy.id)["vehicles"][0]["coverages"] == []
    partial = deepcopy(before)
    del partial["drivers"][0]["suspensions"]
    del partial["drivers"][0]["vehicle_assignments"]
    AutoPolicyStateService.apply_state(policy.id, partial, date(2026, 3, 1))
    db.session.commit()
    assert AutoPolicyStateService.snapshot(policy.id)["drivers"][0]["suspensions"] == before["drivers"][0]["suspensions"]


def test_assignment_validation_prevents_partial_asset_writes(db):
    policy, member = setup_policy(db)
    state = AutoPolicyStateService.snapshot(policy.id)
    state["vehicles"][0]["model"] = "Should not save"
    state["drivers"].append({
        "member_id": member.id, "first_name": "Other", "last_name": "Driver",
        "vehicle_assignments": [assignment("car-one")],
    })
    with pytest.raises(ValueError, match="at most one"):
        AutoPolicyStateService.apply_state(policy.id, state, date(2026, 1, 1))
    db.session.rollback()
    assert AutoPolicyStateService.snapshot(policy.id)["vehicles"][0]["model"] == "Civic"


def test_new_columns_migration_is_reversible_and_does_not_infer_old_assignments(db):
    policy, _ = setup_policy(db)
    path = Path(__file__).resolve().parents[1] / "migrations/versions/auto_driver_assignments_001.py"
    spec = importlib.util.spec_from_file_location("driver_migration", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    connection = db.session.connection()
    with Operations.context(MigrationContext.configure(connection)):
        module.downgrade()
        module.upgrade()
    columns = {column["name"] for column in sa.inspect(connection).get_columns("auto_driver")}
    assert {"suspensions", "vehicle_assignments"} <= columns
    assert connection.execute(sa.text(
        "SELECT suspensions, vehicle_assignments FROM auto_driver WHERE auto_policy_id = :policy_id"
    ), {"policy_id": policy.id}).one() == (None, None)
    assert module.down_revision == "rewrite_quote_ui_001"


def test_renewal_copies_history_and_assignments_to_independent_driver_rows(db):
    from app.services.policy.renewal_snapshot_service import _copy_auto

    source, _ = setup_policy(db)
    target = make_policy(db, start_date=date(2027, 1, 1), expiry_date=date(2028, 1, 1))
    _copy_auto(source, target)
    db.session.commit()
    before = AutoPolicyStateService.snapshot(source.id)
    after = AutoPolicyStateService.snapshot(target.auto_policy_id)
    assert after["drivers"][0]["id"] != before["drivers"][0]["id"]
    assert after["drivers"][0]["vehicle_assignments"] == before["drivers"][0]["vehicle_assignments"]
    assert after["drivers"][0]["suspensions"] == before["drivers"][0]["suspensions"]
    assert {row["vehicle_uuid"] for row in after["vehicles"]} == {"car-one", "car-two"}


def test_production_driver_api_roundtrip_and_validation(app, db, admin_headers):
    policy, member = setup_policy(db)
    client = app.test_client()
    path = f"/api/auto-policy/{policy.id}/drivers"
    response = client.post(path, headers=admin_headers, json={
        "member_id": member.id, "first_name": "Other", "last_name": "Driver",
        "vehicle_assignments": [assignment("car-two", "excluded")],
        "suspensions": [{"date": None, "duration_months": 0}],
    })
    assert response.status_code == 201, response.json
    assert response.json["data"]["vehicle_assignments"] == [assignment("car-two", "excluded")]
    assert response.json["data"]["suspensions"][0]["duration_months"] == 0
    current = AutoPolicyStateService.snapshot(policy.id)
    assert current["vehicles"][1]["coverages"][0]["coverage_code"] == "opcf_28a"
    assert current["vehicles"][1]["coverages"][0]["is_waived"] is False
    conflict = client.post(path, headers=admin_headers, json={
        "member_id": member.id, "first_name": "Other", "last_name": "Driver",
        "vehicle_assignments": [assignment("car-one")],
    })
    assert conflict.status_code == 422
    assert "at most one principal" in conflict.json["message"]
    invalid = client.post(path, headers=admin_headers, json={
        "member_id": member.id, "first_name": "Other", "last_name": "Driver",
        "suspensions": [{"duration_months": -1}],
    })
    assert invalid.status_code == 422
