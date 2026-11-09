"""Auto adapter: vehicles, drivers and per-vehicle coverages."""

from copy import deepcopy

from marshmallow import ValidationError

from app.api.policy_rewrite_schemas import RewriteAutoContractInputSchema
from app.services.policy.rewrite_auto_quote_service import (
    PolicyRewriteQuoteError, snapshot_auto_drivers, validate_auto_contract,
)
from .base import ANNUAL_OR_CUSTOM, LineAdapter, TermPolicy, register

PERSONAL_AUTO_TERM = TermPolicy(label="Personal Auto", months=(6, 12), allow_custom_dates=False)


def _load(contract):
    try:
        return RewriteAutoContractInputSchema().load(contract)
    except ValidationError as error:
        raise PolicyRewriteQuoteError(f"Invalid Auto contract data: {error.messages}", 422) from error


def _term_policy(line, contract):
    commercial = line.business_segment == "commercial" or any(
        vehicle.get("is_commercial") for vehicle in contract.get("vehicles") or []
    )
    return ANNUAL_OR_CUSTOM if commercial else PERSONAL_AUTO_TERM


def _parse_quote(path):
    from app.services.policy.rewrite_auto.quote_preview import parse_auto_quote_preview

    return parse_auto_quote_preview(path)


def _coverage_catalogue(effective_date, ownership="owned"):
    from app.services.policy.rewrite_auto.coverage_catalogue import get_coverage_catalogue

    return get_coverage_catalogue(effective_date, ownership)


def _document_context(contract):
    return {
        "vehicles": deepcopy(contract.get("vehicles") or []),
        "drivers": deepcopy(contract.get("drivers") or []),
    }


def _document_field_definitions(contract):
    from .document_fields import schema_fields

    fields = schema_fields(RewriteAutoContractInputSchema())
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
    ])
    return fields


def _prepare_change(account, named_insureds, baseline_contract, source_contract, submitted, line=None):
    contract = _load(submitted)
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


AUTO = register(LineAdapter(
    key="auto",
    label="Auto",
    load_contract=_load,
    term_policy=_term_policy,
    validate_contract=lambda account, insureds, contract, for_review: validate_auto_contract(
        account, insureds, contract, for_review=for_review,
    ),
    snapshot_contract=snapshot_auto_drivers,
    prepare_change=_prepare_change,
    list_identities={
        "vehicles": "vehicle_key",
        "vehicles.coverages": "coverage_code",
        "drivers": "member_id",
    },
    renewal_resets={"vehicles.quoted_premium": None},
    parse_quote=_parse_quote,
    coverage_catalogue=_coverage_catalogue,
    document_context=_document_context,
    document_field_definitions=_document_field_definitions,
))
