"""Read-only source-driver mapping; never mutates legacy policy records."""

from copy import deepcopy

DRIVER_ROLES = ("principal", "secondary", "occasional", "excluded")

DRIVER_FIELD_LABELS = {
    "first_name": "First Name", "last_name": "Last Name",
    "date_of_birth": "Date of Birth", "gender": "Gender",
    "marital_status": "Marital Status", "licence_number": "Licence Number",
    "licence_province": "Licence Province", "licence_class": "Licence Class",
    "g1_date": "G1 Date", "g2_date": "G2 Date", "g_date": "G Date",
    "drivers_training": "Driver's Training", "years_licensed": "Years Licensed",
    "role": "Driver Role",
}


def serialize_source_driver(d):
    return {
        **stored_driver_details(d),
        "id": d.id,
        "first_name": d.first_name,
        "last_name": d.last_name,
        "full_name": f"{d.first_name} {d.last_name}",
        "date_of_birth": d.date_of_birth.isoformat() if d.date_of_birth else None,
        "gender": d.gender,
        "marital_status": d.marital_status,
        "licence_number": d.licence_number,
        "licence_province": d.licence_province,
        "licence_class": d.licence_class,
        "g1_date": d.g1_date.isoformat() if d.g1_date else None,
        "g2_date": d.g2_date.isoformat() if d.g2_date else None,
        "g_date": d.g_date.isoformat() if d.g_date else None,
        "drivers_training": d.drivers_training,
        "years_licensed": d.years_licensed,
        "role": d.role,
        "principal_vehicle_id": d.principal_vehicle_id,
        "added_date": d.added_date.isoformat() if d.added_date else None,
        "removed_date": d.removed_date.isoformat() if d.removed_date else None,
        "member_id": d.member_id,
        "occupation": d.occupation,
        "relationship": d.relationship,
        "retired": d.retired,
        "continuously_insured_since": d.continuously_insured_since.isoformat() if d.continuously_insured_since else None,
        "current_company_since": d.current_company_since.isoformat() if d.current_company_since else None,
        "current_carrier": d.current_carrier,
        "convictions": d.convictions or [],
        "claims": d.claims or [],
        "lapses": d.lapses or [],
    }


def stored_driver_details(driver):
    assignments = deepcopy(driver.vehicle_assignments)
    if assignments is None and driver.principal_vehicle_id and driver.role in DRIVER_ROLES:
        vehicle = driver.principal_vehicle
        if vehicle and vehicle.auto_policy_id == driver.auto_policy_id:
            assignments = [{"vehicle_key": vehicle.vehicle_uuid, "role": driver.role}]
    return {"suspensions": deepcopy(driver.suspensions or []),
            "vehicle_assignments": assignments}

