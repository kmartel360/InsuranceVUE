"""Independent coverage snapshots for a new renewal term; never commits."""

from copy import deepcopy

import sqlalchemy as sa
from app.validation import DomainValidationError as ValidationError

import models
from app.extensions import db
from app.services.commercial_coverage_v2.state_service import LOCATION_FIELDS
from app.services.home_policy.state_service import SCALAR_FIELDS as HOME_DETAIL_FIELDS


ADDRESS_FIELDS = (
    "mailing_same_as_account", "mailing_address1", "mailing_address2", "mailing_city",
    "mailing_province", "mailing_postal_code", "risk_same_as_mailing", "risk_address1",
    "risk_address2", "risk_city", "risk_province", "risk_postal_code",
)
SHELL_FIELDS = ("insured_name", "insurer_name", "broker_name", "broker_branch", "notes")
COMMERCIAL_FIELDS = (
    "client_customer_code", "status", "application_type_id", "description_of_operations",
    "construction_type", "year_built", "square_footage", "number_of_employees",
    "occupancy_type", "sprinklered", "coverage_data", "attached_specialty_steps",
    "insurance_company_id",
)
VEHICLE_FIELDS = (
    "vehicle_uuid", "year", "make", "model", "trim", "vin", "plate", "use_code", "annual_km",
    "purchase_price", "purchase_date", "purchase_condition", "km_at_purchase",
    "lienholder_name", "lienholder_address", "lienholder_city", "lienholder_province",
    "lienholder_postal", "km_one_way", "business_km", "ownership", "is_commercial", "use_class",
    "pleasure_pct", "business_pct", "normal_radius", "max_radius", "gvw", "class_rating",
    "liability_star", "collision_star", "quoted_premium",
)
VEHICLE_COVERAGE_FIELDS = (
    "coverage_code", "limit_amount", "deductible", "is_waived", "endorsements", "notes",
)
DRIVER_FIELDS = (
    "member_id", "first_name", "last_name", "date_of_birth", "gender", "marital_status",
    "licence_number", "licence_province", "licence_class", "g1_date", "g2_date", "g_date",
    "drivers_training", "years_licensed", "role", "convictions", "claims", "lapses",
    "occupation", "relationship", "retired", "continuously_insured_since",
    "current_company_since", "current_carrier", "suspensions", "vehicle_assignments",
)


def _values(row, fields):
    return {field: deepcopy(getattr(row, field)) for field in fields}


def _source_shell(old, model, link_field):
    shell_id = getattr(old, link_field)
    shells = model.query.filter(sa.or_(
        model.id == shell_id, model.linked_policy_id == old.id,
    )).order_by(model.id).populate_existing().with_for_update().all()
    if not shells and shell_id is None:
        return None
    if (
        len(shells) != 1
        or (shell_id is not None and shells[0].id != shell_id)
        or shells[0].linked_policy_id not in (None, old.id)
    ):
        raise ValidationError({link_field: ["Coverage links are inconsistent; repair them before renewal."]})
    shell = shells[0]
    if models.PolicyTerm.query.filter(
        getattr(models.PolicyTerm, link_field) == shell.id, models.PolicyTerm.id != old.id,
    ).first():
        raise ValidationError({link_field: ["Coverage is shared with another term; repair it before renewal."]})
    return shell


def _new_shell(source, new):
    shell = type(source)(
        **_values(source, SHELL_FIELDS), policy_number=new.policy_number,
        start_date=new.start_date, expiry_date=new.expiry_date, premium=new.premium,
        policy_status="active", linked_policy_id=new.id,
        client_customer_code=new.client_customer_code, branch_id=new.branch_id,
        insurance_company_id=new.insurance_company_id,
    )
    db.session.add(shell)
    db.session.flush()
    return shell


def _copy_auto(source, new):
    from app.services.auto_policy.driver_contract import stored_driver_details, validate_driver_assignments
    shell = _new_shell(source, new)
    new.auto_policy_id = shell.id
    vehicles = {}
    for vehicle in source.vehicles.filter_by(removed_date=None).order_by(
        models.AutoVehicle.id,
    ).populate_existing().all():
        copied = models.AutoVehicle(
            **_values(vehicle, VEHICLE_FIELDS), auto_policy_id=shell.id, added_date=new.start_date,
        )
        db.session.add(copied)
        db.session.flush()
        vehicles[vehicle.id] = copied.id
        coverages = models.AutoVehicleCoverage.query.filter_by(
            auto_vehicle_id=vehicle.id, superseded_in_change_log_id=None,
        ).populate_existing().all()
        for coverage in coverages:
            db.session.add(models.AutoVehicleCoverage(
                **_values(coverage, VEHICLE_COVERAGE_FIELDS), auto_vehicle_id=copied.id,
            ))
    drivers = source.drivers.filter_by(removed_date=None).order_by(
        models.AutoDriver.id,
    ).populate_existing().all()
    try:
        validate_driver_assignments(
            [{"vehicle_uuid": vehicle.vehicle_uuid}
             for vehicle in source.vehicles.filter_by(removed_date=None).all()],
            [stored_driver_details(driver) for driver in drivers],
        )
    except ValueError as exc:
        raise ValidationError({"auto_policy_id": [str(exc)]}) from exc
    for driver in drivers:
        # A stale principal assignment must not silently cross terms or disappear.
        if driver.principal_vehicle_id is not None and driver.principal_vehicle_id not in vehicles:
            raise ValidationError({
                "auto_policy_id": [f"Driver {driver.id} refers to a non-current vehicle; correct it before renewal."],
            })
        db.session.add(models.AutoDriver(
            **_values(driver, DRIVER_FIELDS), auto_policy_id=shell.id, added_date=new.start_date,
            principal_vehicle_id=vehicles.get(driver.principal_vehicle_id),
        ))


def copy_coverage(old, new):
    """Caller holds the identity/term lock, shared with coverage-write routes."""
    auto = _source_shell(old, models.AutoPolicy, "auto_policy_id")
    home = _source_shell(old, models.HomePolicy, "home_policy_id")
    if auto is not None:
        _copy_auto(auto, new)
    if home is not None:
        shell = _new_shell(home, new)
        new.home_policy_id = shell.id
        detail = models.HomePolicyDetail.query.filter_by(
            home_policy_id=home.id,
        ).populate_existing().one_or_none()
        if detail is not None:
            db.session.add(models.HomePolicyDetail(
                **_values(detail, (*HOME_DETAIL_FIELDS, "endorsements")), home_policy_id=shell.id,
            ))
    coverage = models.CommercialPolicyCoverage.query.filter_by(
        policy_id=old.id,
    ).populate_existing().with_for_update().one_or_none()
    if coverage is not None:
        copied = models.CommercialPolicyCoverage(
            **_values(coverage, COMMERCIAL_FIELDS), policy_id=new.id,
        )
        db.session.add(copied)
        db.session.flush()
        locations = models.CommercialPolicyCoverageLocation.query.filter_by(
            coverage_id=coverage.id,
        ).order_by(models.CommercialPolicyCoverageLocation.order_position).populate_existing().all()
        for location in locations:
            db.session.add(models.CommercialPolicyCoverageLocation(
                **_values(location, ("order_position", *LOCATION_FIELDS)), coverage_id=copied.id,
            ))
