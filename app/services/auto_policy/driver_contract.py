"""Vehicle-specific roles shared by production state and rewrite contracts."""

from copy import deepcopy


DRIVER_ROLES = ("principal", "secondary", "occasional", "excluded")


def driver_assignments(driver, vehicles, *, vehicle_key="vehicle_uuid"):
    recorded = driver.get("vehicle_assignments")
    if recorded is not None:
        return deepcopy(recorded)
    legacy_key = driver.get("principal_vehicle_key")
    if not legacy_key and driver.get("principal_vehicle_id"):
        vehicle = next(
            (row for row in vehicles if row.get("id") == driver["principal_vehicle_id"]),
            None,
        )
        legacy_key = vehicle.get(vehicle_key) if vehicle else None
    if legacy_key and driver.get("role") in DRIVER_ROLES:
        return [{"vehicle_key": legacy_key, "role": driver["role"]}]
    return []


def validate_driver_assignments(vehicles, drivers, *, vehicle_key="vehicle_uuid"):
    keys = {vehicle[vehicle_key] for vehicle in vehicles}
    principals = set()
    for driver in drivers:
        seen = set()
        for assignment in driver_assignments(driver, vehicles, vehicle_key=vehicle_key):
            key = assignment["vehicle_key"]
            if key not in keys:
                raise ValueError("A driver assignment refers to a vehicle not on this policy.")
            if key in seen:
                raise ValueError("A driver can have only one role on each vehicle.")
            seen.add(key)
            if assignment["role"] == "principal":
                if key in principals:
                    raise ValueError("A vehicle can have at most one principal driver.")
                principals.add(key)


def normalize_driver_details(driver):
    """Validate new JSON fields and serialize dates before JSON persistence."""
    from marshmallow import ValidationError
    from app.api.schemas import AutoDriverDetailsSchema

    fields = {key: driver[key] for key in ("suspensions", "vehicle_assignments") if key in driver}
    try:
        schema = AutoDriverDetailsSchema()
        return {**driver, **schema.dump(schema.load(fields))}
    except ValidationError as exc:
        raise ValueError(f"Invalid driver history or assignments: {exc.messages}") from exc


def legacy_assignment_fields(assignments, vehicles):
    roles = {entry["role"] for entry in assignments}
    principals = [entry["vehicle_key"] for entry in assignments if entry["role"] == "principal"]
    vehicle_id = None
    if len(principals) == 1:
        vehicle_id = next(
            (vehicle["id"] for vehicle in vehicles if vehicle["vehicle_uuid"] == principals[0]),
            None,
        )
    return {"role": next(iter(roles)) if len(roles) == 1 else None,
            "principal_vehicle_id": vehicle_id}


def derive_driver_exclusions(vehicles, drivers, *, vehicle_key="vehicle_uuid"):
    """Keep the compatibility endorsement in step with explicit vehicle roles."""
    if drivers and all(driver.get("vehicle_assignments") is None for driver in drivers):
        return
    excluded = {
        entry["vehicle_key"] for driver in drivers
        for entry in driver_assignments(driver, vehicles, vehicle_key=vehicle_key)
        if entry["role"] == "excluded"
    }
    for vehicle in vehicles:
        rows = vehicle.setdefault("coverages", [])
        row = next((row for row in rows if row["coverage_code"] == "opcf_28a"), None)
        included = vehicle[vehicle_key] in excluded
        if row is None:
            if not included:
                continue
            row = {"coverage_code": "opcf_28a"}
            rows.append(row)
        if vehicle_key == "vehicle_key":
            row["state"] = "included" if included else "excluded"
        else:
            row["is_waived"] = not included
            row.pop("is_unrecorded", None)


def stored_driver_details(driver):
    assignments = deepcopy(driver.vehicle_assignments)
    if assignments is None and driver.principal_vehicle_id and driver.role in DRIVER_ROLES:
        vehicle = driver.principal_vehicle
        if vehicle and vehicle.auto_policy_id == driver.auto_policy_id:
            assignments = [{"vehicle_key": vehicle.vehicle_uuid, "role": driver.role}]
    return {"suspensions": deepcopy(driver.suspensions or []),
            "vehicle_assignments": assignments}
