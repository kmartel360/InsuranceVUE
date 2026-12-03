"""Vehicle-specific driver roles for Policy Rewrite Auto contracts."""

from copy import deepcopy

DRIVER_ROLES = ("principal", "secondary", "occasional", "excluded")


def driver_assignments(driver, vehicles, *, vehicle_key="vehicle_key"):
    recorded = driver.get("vehicle_assignments")
    if recorded is not None:
        return deepcopy(recorded)
    legacy_key = driver.get("principal_vehicle_key")
    if legacy_key and driver.get("role") in DRIVER_ROLES:
        return [{"vehicle_key": legacy_key, "role": driver["role"]}]
    return []


def validate_driver_assignments(vehicles, drivers, *, vehicle_key="vehicle_key"):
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


def derive_driver_exclusions(vehicles, drivers, *, vehicle_key="vehicle_key"):
    """Keep OPCF 28A in step with explicit or legacy excluded-driver assignments."""
    has_explicit = any(driver.get("vehicle_assignments") is not None for driver in drivers)
    has_legacy_excluded = any(
        driver.get("vehicle_assignments") is None
        and driver.get("principal_vehicle_key")
        and driver.get("role") == "excluded"
        for driver in drivers
    )
    if drivers and not has_explicit and not has_legacy_excluded:
        return
    excluded = {
        entry["vehicle_key"]
        for driver in drivers
        for entry in driver_assignments(driver, vehicles, vehicle_key=vehicle_key)
        if entry["role"] == "excluded"
    }
    for vehicle in vehicles:
        rows = vehicle.setdefault("coverages", [])
        row = next((r for r in rows if r.get("coverage_code") == "opcf_28a"), None)
        included = vehicle[vehicle_key] in excluded
        if row is None:
            if not included:
                continue
            row = {
                "coverage_code": "opcf_28a",
                "state": "included",
                "limit_amount": None,
                "deductible": None,
                "notes": None,
                "endorsements": [],
            }
            rows.append(row)
        else:
            row["state"] = "included" if included else "excluded"
