"""
AutoPolicyStateService — snapshot/diff/commit/undo regression coverage
(design_docs/auto_policy/AUTO_POLICY_MODULE_AUDIT.md finding #7).

Covers the hand-rolled vehicle add/remove provenance tracking and undo logic
in app/services/auto_policy/state_service.py, which previously had zero tests.
"""
from datetime import date

import pytest

from tests.factories import make_auto_policy

from app.services.auto_policy.state_service import AutoPolicyStateService
import models


def test_commit_change_adds_vehicle_and_tracks_provenance(db):
    policy = make_auto_policy(db, policy_number="AUTO-STATE-1")

    after_state = {
        "vehicles": [{
            "vehicle_uuid": "veh-1",
            "year": 2022, "make": "Honda", "model": "Civic",
            "coverages": [],
        }],
        "drivers": [],
    }
    change_log = AutoPolicyStateService.commit_change(
        policy_id=policy.id, after_state=after_state,
        effective_date=date(2026, 2, 1), generate_document=False,
    )

    vehicle = models.AutoVehicle.query.filter_by(
        auto_policy_id=policy.id, vehicle_uuid="veh-1"
    ).one()
    assert vehicle.created_in_change_log_id == change_log.id
    assert any(item["after"] == "Added to policy" for item in change_log.change_summary)
    assert "vehicle_add" in change_log.change_types


def test_undo_change_log_removes_vehicle_it_created(db):
    policy = make_auto_policy(db, policy_number="AUTO-STATE-2")
    after_state = {
        "vehicles": [{
            "vehicle_uuid": "veh-2",
            "year": 2020, "make": "Toyota", "model": "Corolla",
            "coverages": [],
        }],
        "drivers": [],
    }
    change_log = AutoPolicyStateService.commit_change(
        policy_id=policy.id, after_state=after_state,
        effective_date=date(2026, 2, 1), generate_document=False,
    )
    assert AutoPolicyStateService.is_latest_change_log(change_log.id)

    AutoPolicyStateService.undo_change_log(change_log.id)
    db.session.commit()

    assert models.AutoVehicle.query.filter_by(
        auto_policy_id=policy.id, vehicle_uuid="veh-2"
    ).first() is None
    assert models.AutoChangeLog.query.get(change_log.id) is None


def test_commit_change_removes_vehicle_and_undo_restores_it(db):
    policy = make_auto_policy(db, policy_number="AUTO-STATE-3")
    vehicle = models.AutoVehicle(
        auto_policy_id=policy.id, vehicle_uuid="veh-3",
        year=2019, make="Ford", model="Focus", added_date=date(2026, 1, 1),
    )
    db.session.add(vehicle)
    db.session.commit()

    change_log = AutoPolicyStateService.commit_change(
        policy_id=policy.id, after_state={"vehicles": [], "drivers": []},
        effective_date=date(2026, 3, 1), generate_document=False,
    )
    db.session.refresh(vehicle)
    assert vehicle.removed_date is not None
    assert vehicle.removed_in_change_log_id == change_log.id
    assert any(item["after"] == "Removed from policy" for item in change_log.change_summary)

    AutoPolicyStateService.undo_change_log(change_log.id)
    db.session.commit()
    db.session.refresh(vehicle)
    assert vehicle.removed_date is None
    assert vehicle.removed_in_change_log_id is None


def test_is_latest_change_log_false_once_superseded(db):
    policy = make_auto_policy(db, policy_number="AUTO-STATE-4")
    first_log = AutoPolicyStateService.commit_change(
        policy_id=policy.id,
        after_state={"vehicles": [{"vehicle_uuid": "veh-4a", "year": 2021, "make": "Kia", "model": "Soul", "coverages": []}], "drivers": []},
        effective_date=date(2026, 1, 1), generate_document=False,
    )
    second_log = AutoPolicyStateService.commit_change(
        policy_id=policy.id,
        after_state={"vehicles": [
            {"vehicle_uuid": "veh-4a", "year": 2021, "make": "Kia", "model": "Soul", "coverages": []},
            {"vehicle_uuid": "veh-4b", "year": 2023, "make": "Mazda", "model": "CX-5", "coverages": []},
        ], "drivers": []},
        effective_date=date(2026, 2, 1), generate_document=False,
    )

    assert not AutoPolicyStateService.is_latest_change_log(first_log.id)
    assert AutoPolicyStateService.is_latest_change_log(second_log.id)


def test_business_km_is_persisted_snapshotted_and_diffed_including_zero(db):
    policy = make_auto_policy(db, policy_number="AUTO-BUSINESS-KM")
    vehicle = models.AutoVehicle(
        auto_policy_id=policy.id, vehicle_uuid="veh-business-km",
        year=2024, make="Honda", model="Civic", added_date=date(2026, 1, 1),
        business_km=6000,
    )
    db.session.add(vehicle)
    db.session.commit()

    after_state = AutoPolicyStateService.snapshot(policy.id)
    assert after_state["vehicles"][0]["business_km"] == 6000
    after_state["vehicles"][0]["business_km"] = 0
    change_log = AutoPolicyStateService.commit_change(
        policy_id=policy.id, after_state=after_state,
        effective_date=date(2026, 2, 1), generate_document=False,
    )

    db.session.refresh(vehicle)
    assert vehicle.business_km == 0
    assert AutoPolicyStateService.snapshot(policy.id)["vehicles"][0]["business_km"] == 0
    assert {
        (item["field"], item["before"], item["after"])
        for item in change_log.change_summary
    } >= {("Business KM", "6000", "0")}


def test_apply_state_rejects_negative_business_km(db):
    policy = make_auto_policy(db, policy_number="AUTO-INVALID-BUSINESS-KM")
    with pytest.raises(ValueError, match="business_km"):
        AutoPolicyStateService.apply_state(
            policy.id,
            {
                "vehicles": [{
                    "vehicle_uuid": "veh-invalid-business-km",
                    "year": 2024, "make": "Honda", "model": "Civic",
                    "business_km": -1, "coverages": [],
                }],
                "drivers": [],
            },
            date(2026, 2, 1),
        )


def test_apply_state_normalizes_null_business_km_to_zero(db):
    policy = make_auto_policy(db, policy_number="AUTO-NULL-BUSINESS-KM")
    AutoPolicyStateService.apply_state(
        policy.id,
        {
            "vehicles": [{
                "vehicle_uuid": "veh-null-business-km",
                "year": 2024, "make": "Honda", "model": "Civic",
                "business_km": None, "coverages": [],
            }],
            "drivers": [],
        },
        date(2026, 2, 1),
    )
    vehicle = models.AutoVehicle.query.filter_by(
        auto_policy_id=policy.id, vehicle_uuid="veh-null-business-km",
    ).one()
    assert vehicle.business_km == 0
