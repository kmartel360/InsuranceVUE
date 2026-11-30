"""Auto adapter: vehicles, drivers and per-vehicle coverages."""

from copy import deepcopy
from decimal import Decimal, InvalidOperation

from app.schemas.policy_rewrite_contracts import (
    RewriteAutoContractInputModel,
    RewriteAutoVehicleRemarksModel,
    validate_auto_asset_correction_input,
    validate_auto_contract_input,
)
from app.services.policy.rewrite_auto_quote_service import (
    PolicyRewriteQuoteError, snapshot_auto_drivers, validate_auto_contract,
)
from app.validation import DomainValidationError
from .base import ANNUAL_OR_CUSTOM, LineAdapter, TermPolicy, register

PERSONAL_AUTO_TERM = TermPolicy(label="Personal Auto", months=(6, 12), allow_custom_dates=False)

_DOCUMENT_COVERAGES = (
    ("tpl", "liability", "Liability", "limit_amount", "limit"),
    ("all_perils", "all_perils", "All Perils", "deductible", "deductible"),
    ("collision", "collision", "Collision", "deductible", "deductible"),
    ("comprehensive", "comprehensive", "Comprehensive", "deductible", "deductible"),
)
_DOCUMENT_COVERAGE_STATES = {
    "included": "Included", "excluded": "Excluded", "unknown": "Unknown", None: "Not specified",
}
_DOCUMENT_ENDORSEMENTS = (
    ("opcf_5a", "OPCF 5A - Permission to Rent or Lease"),
    ("opcf_23a", "OPCF 23A - Lienholder Protection"),
    ("opcf_43", "Waiver of Depreciation"),
    ("loss_of_use", "OPCF 20"),
    ("opcf_19", "OPCF 19 - Limiting the Amount Paid for Loss or Damage"),
    ("opcf_19a", "OPCF 19A - Valued Automobile(s)"),
    ("opcf_21a", "OPCF 21A - Monthly Reporting Basis Fleet"),
    ("opcf_21b", "OPCF 21B - Blanket Basis Fleet"),
    ("opcf_23b", "OPCF 23B - Standard Mortgage Endorsement (Commercial)"),
    ("opcf_25a", "OPCF 25A - Alteration"),
    ("opcf_27b", "OPCF 27B - Business Operations (Non-Owned Auto)"),
    ("opcf_30", "OPCF 30 - Removing Coverage for Attached Machinery"),
    ("opcf_40", "OPCF 40 - Fire & Theft Deductible"),
)


def _document_endorsements(coverages):
    lines = []
    for code, label in _DOCUMENT_ENDORSEMENTS:
        coverage = coverages.get(code) or {}
        state = coverage.get("state")
        if state not in _DOCUMENT_COVERAGE_STATES:
            raise PolicyRewriteQuoteError("The saved Auto coverage status is invalid.", 409)
        if state != "included":
            continue
        value = None
        if code == "opcf_43":
            value = coverage.get("notes")
        elif code in {"loss_of_use", "opcf_19", "opcf_19a", "opcf_27b"}:
            value = coverage.get("limit_amount")
        elif code == "opcf_40":
            value = coverage.get("deductible")
        if value is not None and value != "":
            try:
                amount = Decimal(str(value))
            except InvalidOperation as error:
                raise PolicyRewriteQuoteError(f"The saved Auto endorsement {code} limit is invalid.", 409) from error
            if not amount.is_finite() or amount < 0 or code == "opcf_43" and amount != amount.to_integral_value():
                raise PolicyRewriteQuoteError(f"The saved Auto endorsement {code} limit is invalid.", 409)
            if code == "opcf_43":
                label += f" - {int(amount)} months"
            elif code == "opcf_40":
                label += f" - ${amount:,.2f} deductible"
            else:
                label += f" - ${amount:,.2f}"
        lines.append(label)
    return "\n".join(lines)


def _load(contract):
    try:
        return validate_auto_contract_input(contract)
    except DomainValidationError as error:
        raise PolicyRewriteQuoteError(f"Invalid Auto contract data: {error.details}", 422) from error


def _load_asset_correction(contract):
    try:
        return validate_auto_asset_correction_input(contract)
    except DomainValidationError as error:
        raise PolicyRewriteQuoteError(f"Invalid Auto contract data: {error.details}", 422) from error


def _validate_asset_correction(account, named_insureds, contract, current_contract):
    existing_driver_ids = {
        row["member_id"]
        for row in (current_contract.get("drivers") or [])
        if isinstance(row, dict) and isinstance(row.get("member_id"), int)
    }
    validate_auto_contract(
        account,
        named_insureds,
        contract,
        for_review=False,
        allowed_existing_driver_ids=existing_driver_ids,
    )


def _term_policy(line, contract):
    commercial = line.business_segment == "commercial" or any(
        vehicle.get("is_commercial") for vehicle in contract.get("vehicles") or []
    )
    return ANNUAL_OR_CUSTOM if commercial else PERSONAL_AUTO_TERM


def _parse_quote(path):
    from app.services.policy.rewrite_auto.quote_preview import parse_auto_quote_preview

    return parse_auto_quote_preview(path)


def _coverage_catalogue(effective_date, ownership="owned", *, commercial=False):
    from app.services.policy.rewrite_auto.coverage_catalogue import get_coverage_catalogue

    return get_coverage_catalogue(effective_date, ownership, commercial=commercial)


def _document_context(contract):
    vehicles = deepcopy(contract.get("vehicles") or [])
    remarks = contract.get("application_remarks") or {}
    vehicle_remarks = {row["vehicle_key"]: row for row in remarks.get("vehicle_records", [])}
    for vehicle in vehicles:
        if vehicle.get("vehicle_key") in vehicle_remarks:
            vehicle["application_remarks"] = deepcopy(vehicle_remarks[vehicle["vehicle_key"]])
            vehicle["application_remarks"].pop("vehicle_key")
        vehicle["year_make_model"] = " ".join(
            str(vehicle[key]).strip() for key in ("year", "make", "model")
            if vehicle.get(key) is not None and str(vehicle[key]).strip()
        )
        coverages = {row["coverage_code"]: row for row in vehicle.get("coverages") or []}
        vehicle["endorsements_display"] = _document_endorsements(coverages)
        for code, key, _label, amount, suffix in _DOCUMENT_COVERAGES:
            coverage = coverages.get(code) or {}
            state = coverage.get("state")
            if state not in _DOCUMENT_COVERAGE_STATES:
                raise PolicyRewriteQuoteError("The saved Auto coverage status is invalid.", 409)
            vehicle[f"{key}_status"] = _DOCUMENT_COVERAGE_STATES[state]
            vehicle[f"{key}_{suffix}"] = coverage.get(amount) if state == "included" else None
    result = {
        "vehicles": vehicles,
        "drivers": deepcopy(contract.get("drivers") or []),
    }
    if "application_remarks" in contract:
        result["application_remarks"] = deepcopy(contract["application_remarks"])
    if "commercial_vehicle_supplement" in contract:
        result["commercial_vehicle_supplement"] = deepcopy(
            contract["commercial_vehicle_supplement"]
        )
    if "fleet_schedule" in contract:
        fleet = deepcopy(contract["fleet_schedule"])
        result["fleet_schedule"] = fleet
        loss_rows = fleet.get("loss_experience") or []
        total_premium = Decimal("0")
        total_losses = Decimal("0")
        total_claims = 0
        for row in loss_rows:
            if row.get("earned_premium") is not None:
                try:
                    total_premium += Decimal(str(row["earned_premium"]))
                except InvalidOperation:
                    pass
            if row.get("incurred_losses") is not None:
                try:
                    total_losses += Decimal(str(row["incurred_losses"]))
                except InvalidOperation:
                    pass
            if isinstance(row.get("claims_count"), int):
                total_claims += row["claims_count"]
        loss_ratio = (
            float((total_losses / total_premium * Decimal("100")).quantize(Decimal("0.01")))
            if total_premium > 0
            else None
        )
        heavy_count = sum(1 for v in vehicles if (v.get("gvw") or 0) > 4500)
        total_value = Decimal("0")
        for v in vehicles:
            if v.get("purchase_price") is not None:
                try:
                    total_value += Decimal(str(v["purchase_price"]))
                except InvalidOperation:
                    pass
        result["fleet_summary"] = {
            "total_units": len(vehicles),
            "heavy_units_over_4500kg": heavy_count,
            "total_scheduled_value": str(total_value) if total_value > 0 else None,
            "experience_years": len(loss_rows),
            "total_earned_premium": str(total_premium) if loss_rows else None,
            "total_incurred_losses": str(total_losses) if loss_rows else None,
            "total_claims": total_claims if loss_rows else None,
            "aggregate_loss_ratio_pct": loss_ratio,
        }
    return result


def _document_field_definitions(contract):
    from .document_fields import schema_fields

    fields = schema_fields(RewriteAutoContractInputModel)
    fields.extend(
        {**field, "path": "contract.vehicles[].application_remarks." + field["path"].removeprefix("contract.")}
        for field in schema_fields(RewriteAutoVehicleRemarksModel)
        if field["path"] != "contract.vehicle_key"
    )
    fields.append({
        "path": "contract.vehicles[].year_make_model",
        "label": "Year Make Model (helper)", "type": "string",
    })
    fields.append({
        "path": "contract.vehicles[].endorsements_display",
        "label": "Endorsements (helper)", "type": "string",
    })
    for _code, key, label, _amount, suffix in _DOCUMENT_COVERAGES:
        fields.extend([
            {
                "path": f"contract.vehicles[].{key}_{suffix}",
                "label": f"{label} {suffix.title()} (helper)", "type": "currency",
            },
            {
                "path": f"contract.vehicles[].{key}_status",
                "label": f"{label} Coverage Status (helper)", "type": "string",
            },
        ])
    fields.extend([
        {
            "path": "contract.drivers[].member_snapshot.first_name",
            "label": "Driver First Name",
            "type": "string",
        },
        {
            "path": "contract.drivers[].member_snapshot.last_name",
            "label": "Driver Last Name",
            "type": "string",
        },
        {
            "path": "contract.drivers[].member_snapshot.date_of_birth",
            "label": "Driver Date Of Birth",
            "type": "date",
        },
        {
            "path": "contract.fleet_summary.total_units",
            "label": "Fleet Total Units (helper)",
            "type": "number",
        },
        {
            "path": "contract.fleet_summary.heavy_units_over_4500kg",
            "label": "Fleet Heavy Units Over 4,500 kg (helper)",
            "type": "number",
        },
        {
            "path": "contract.fleet_summary.total_scheduled_value",
            "label": "Fleet Total Scheduled Value (helper)",
            "type": "currency",
        },
        {
            "path": "contract.fleet_summary.aggregate_loss_ratio_pct",
            "label": "Fleet Aggregate Loss Ratio % (helper)",
            "type": "number",
        },
    ])
    return fields


def _prepare_change(account, named_insureds, baseline_contract, source_contract, submitted, line=None):
    baseline_has_partial = (
        not (baseline_contract.get("vehicles") or [])
        or any(
            v.get("year") is None or not v.get("make") or not v.get("model")
            for v in (baseline_contract.get("vehicles") or [])
        )
    )
    contract = _load_asset_correction(submitted) if baseline_has_partial else _load(submitted)
    baseline_vehicles = {
        row["vehicle_key"]: row for row in (baseline_contract.get("vehicles") or [])
    }
    for vehicle in contract["vehicles"]:
        baseline_vehicle = baseline_vehicles.get(vehicle["vehicle_key"])
        if (
            baseline_vehicle
            and "endorsement_packages" not in baseline_vehicle
            and vehicle.get("endorsement_packages") in (None, [])
        ):
            vehicle.pop("endorsement_packages", None)
    baseline_drivers = {
        row["member_id"]: row for row in (baseline_contract.get("drivers") or [])
    }
    for driver in contract["drivers"]:
        baseline = baseline_drivers.get(driver["member_id"])
        if baseline:
            if "suspensions" not in baseline and driver.get("suspensions") in (None, []):
                driver.pop("suspensions", None)
            if "vehicle_assignments" not in baseline and driver.get("vehicle_assignments") is None:
                driver.pop("vehicle_assignments", None)
        if baseline and baseline.get("vehicle_assignments") is None:
            assignments = [{
                "vehicle_key": baseline["principal_vehicle_key"], "role": baseline["role"],
            }] if baseline.get("principal_vehicle_key") and baseline.get("role") else []
            if driver.get("vehicle_assignments") == assignments:
                # The editor's explicit list represents the same recorded assignment.
                if "vehicle_assignments" in baseline:
                    driver["vehicle_assignments"] = None
                else:
                    driver.pop("vehicle_assignments", None)
                driver["role"] = baseline.get("role")
                driver["principal_vehicle_key"] = baseline.get("principal_vehicle_key")

    validate_auto_contract(account, named_insureds, contract)
    source_drivers = {
        row["member_id"]: row for row in (source_contract.get("drivers") or [])
    }
    snapshot_auto_drivers(account, contract)
    for driver in contract["drivers"]:
        old = source_drivers.get(driver["member_id"])
        if old and "member_snapshot" in old:
            driver["member_snapshot"] = deepcopy(old["member_snapshot"])
    return contract


def _prepare_renewal(line, contract):
    contract.pop("application_remarks", None)
    return contract


AUTO = register(LineAdapter(
    key="auto",
    label="Auto",
    load_contract=_load,
    load_asset_correction=_load_asset_correction,
    term_policy=_term_policy,
    validate_contract=lambda account, insureds, contract, for_review: validate_auto_contract(
        account, insureds, contract, for_review=for_review,
    ),
    validate_asset_correction=_validate_asset_correction,
    snapshot_contract=snapshot_auto_drivers,
    prepare_change=_prepare_change,
    list_identities={
        "vehicles": "vehicle_key",
        "vehicles.coverages": "coverage_code",
        "vehicles.endorsement_packages": "code",
        "drivers": "member_id",
        "application_remarks.vehicle_records": "vehicle_key",
    },
    renewal_resets={
        "vehicles.quoted_premium": None,
        "vehicles.coverages.quoted_premium": None,
        "vehicles.coverages.quoted_premium_breakdown": None,
        "vehicles.endorsement_packages.quoted_premium": None,
    },
    prepare_renewal=_prepare_renewal,
    parse_quote=_parse_quote,
    coverage_catalogue=_coverage_catalogue,
    document_context=_document_context,
    document_field_definitions=_document_field_definitions,
))
