"""Home adapter: homeowner, condo and tenant property and coverages."""

from copy import deepcopy
from decimal import Decimal, InvalidOperation

from app.schemas.policy_rewrite_contracts import (
    PolicyRewriteHomeContractInputModel,
    validate_home_asset_correction_input,
    validate_home_contract_input,
)
from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError
from app.services.policy.rewrite_home.coverage_catalogue import PROPERTY_FIELDS
from app.validation import DomainValidationError
from .base import ANNUAL_OR_CUSTOM, LineAdapter, register

_DOCUMENT_LIMITS = (
    ("dwelling", "dwelling_limit"),
    ("contents", "contents_limit"),
    ("liability", "liability_limit"),
)
_DOCUMENT_ENDORSEMENTS = (
    ("sewer_backup", "Sewer Backup"),
    ("overland_water", "Overland Water"),
    ("ground_water", "Ground Water"),
    ("above_ground_water", "Above Ground Water Damage"),
    ("service_line", "Service Line Coverage"),
    ("bylaws", "By-Laws"),
    ("claim_free_protection", "Claims Forgiveness"),
)


def home_locations(contract):
    """Return a list of location dicts for both v2 (`locations`) and stored v1 Home contracts."""
    if not isinstance(contract, dict):
        return []
    if isinstance(contract.get("locations"), list):
        return contract["locations"]
    if "policy_type" in contract and isinstance(contract.get("property"), dict):
        return [
            {
                "location_id": "location-1",
                "policy_type": contract.get("policy_type"),
                "property": contract.get("property") or {},
                "coverages": contract.get("coverages") or [],
                "mortgages": contract.get("mortgages") or [],
            }
        ]
    return []


def _document_money(value, label):
    try:
        amount = Decimal(str(value))
    except InvalidOperation as error:
        raise PolicyRewriteQuoteError(f"The saved Home {label} is invalid.", 409) from error
    if not amount.is_finite() or amount < 0:
        raise PolicyRewriteQuoteError(f"The saved Home {label} is invalid.", 409)
    return f"${amount:,.2f}"


def _load(contract):
    try:
        return validate_home_contract_input(contract)
    except DomainValidationError as error:
        raise PolicyRewriteQuoteError(f"Invalid Home contract data: {error.details}", 422) from error


def _load_asset_correction(contract):
    try:
        return validate_home_asset_correction_input(contract)
    except DomainValidationError as error:
        raise PolicyRewriteQuoteError(f"Invalid Home contract data: {error.details}", 422) from error


def _prepare_change(account, named_insureds, baseline_contract, source_contract, submitted, line=None):
    baseline_has_no_locations = not home_locations(baseline_contract)
    contract = _load_asset_correction(submitted) if baseline_has_no_locations else _load(submitted)
    _validate(account, named_insureds, contract, False)
    return contract


def _validate(account, named_insureds, contract, for_review):
    if for_review and not named_insureds:
        raise PolicyRewriteQuoteError("At least one named insured is required to review a Home quote.")
    if for_review:
        locations = home_locations(contract)
        if not locations:
            raise PolicyRewriteQuoteError(
                "Add at least one property location before reviewing a Home quote.", 422
            )
        incomplete_locations = []
        for index, location in enumerate(locations, start=1):
            property_data = location["property"]
            missing_fields = []
            for item in PROPERTY_FIELDS:
                value = property_data.get(item["key"])
                if item["required"] and (
                    value is None or isinstance(value, str) and not value.strip()
                ):
                    missing_fields.append(item["label"])
            if missing_fields:
                incomplete_locations.append(
                    f"Location {index}: " + ", ".join(missing_fields)
                )
        if incomplete_locations:
            raise PolicyRewriteQuoteError(
                "Complete required Home property details before review: "
                + "; ".join(incomplete_locations)
                + ".",
                422,
            )


def _contract_warnings(contract):
    """Non-blocking Ontario habitational underwriting advisories."""
    warnings = []
    locations = home_locations(contract)
    for index, location in enumerate(locations, start=1):
        prefix = f"Location {index}" if len(locations) > 1 else "Home location"
        policy_type = location.get("policy_type")
        prop = location.get("property") or {}
        covs = {
            row["code"]: row
            for row in (location.get("coverages") or [])
            if isinstance(row, dict) and row.get("code")
        }

        def _limit(code: str, prop_key: str):
            row = covs.get(code)
            if row is not None:
                return row.get("limit_amount") if row.get("status") == "included" else None
            return prop.get(prop_key)

        if policy_type == "homeowner" and _limit("dwelling", "dwelling_limit") is None:
            warnings.append(f"{prefix}: Dwelling limit is not recorded.")
        if _limit("contents", "contents_limit") is None:
            warnings.append(f"{prefix}: Contents limit is not recorded.")
        if _limit("liability", "liability_limit") is None:
            warnings.append(f"{prefix}: Personal Liability limit is not recorded.")
        base_ded = prop.get("base_deductible")
        if base_ded is None:
            warnings.append(f"{prefix}: Base deductible is not recorded.")

        water_ded = prop.get("water_damage_deductible")
        if base_ded is not None and water_ded is not None:
            try:
                if Decimal(str(water_ded)) < Decimal(str(base_ded)):
                    warnings.append(
                        f"{prefix}: Water Damage Deductible is lower than Base Deductible."
                    )
            except InvalidOperation:
                pass

        overland = covs.get("overland_water") or {}
        sewer = covs.get("sewer_backup") or {}
        if overland.get("status") == "included" and sewer.get("status") != "included":
            warnings.append(
                f"{prefix}: Overland Water is included without Sewer Backup (typically required together in Ontario)."
            )

        year_built = prop.get("year_built")
        roof_year = prop.get("roof_year")
        if isinstance(year_built, int) and isinstance(roof_year, int) and roof_year < year_built:
            warnings.append(f"{prefix}: Roof updated year ({roof_year}) is earlier than year built ({year_built}).")

        if prop.get("basement_present") is False and (prop.get("finished_basement_percent") or 0) > 0:
            warnings.append(f"{prefix}: Finished basement percentage is entered while Basement is set to No.")

        mortgages = location.get("mortgages") or []
        mortgage_count = prop.get("mortgage_count")
        if isinstance(mortgage_count, int) and mortgage_count > 0 and len(mortgages) < mortgage_count:
            warnings.append(
                f"{prefix}: {mortgage_count} mortgage(s) indicated, but only {len(mortgages)} mortgagee(s) recorded."
            )

        occupancy = prop.get("occupancy_type")
        if policy_type == "tenant" and occupancy == "owner_occupied":
            warnings.append(f"{prefix}: Occupancy is 'Owner Occupied' on a Tenant policy.")
        elif policy_type == "homeowner" and occupancy == "tenant_occupied":
            warnings.append(
                f"{prefix}: Occupancy is 'Tenant Occupied' on a standard Homeowner policy (confirm rented dwelling endorsement)."
            )
    return warnings


def _document_context(contract):
    locations = deepcopy(home_locations(contract))
    for location in locations:
        property_data = location.get("property") or {}
        location["risk_address_display"] = ", ".join(
            value.strip() for key in ("risk_address", "risk_city", "risk_province", "risk_postal_code")
            if (value := property_data.get(key)) and value.strip()
        )
        coverages = {row["code"]: row for row in location.get("coverages") or []}
        location["base_deductible"] = next((
            value for value in (
                property_data.get("base_deductible"),
                property_data.get("all_peril_deductible"),
                property_data.get("contents_deductible"),
                (coverages.get("all_peril_deductible") or {}).get("deductible"),
            ) if value is not None
        ), None)
        location["water_damage_deductible"] = property_data.get("water_damage_deductible")
        for code, key in _DOCUMENT_LIMITS:
            row = coverages.get(code)
            if row is not None and row["status"] not in {"included", "unavailable", "unknown"}:
                raise PolicyRewriteQuoteError("The saved Home coverage status is invalid.", 409)
            location[key] = (
                row.get("limit_amount") if row["status"] == "included" else None
            ) if row is not None else property_data.get(key)
        guaranteed = property_data.get("replacement_cost_guaranteed")
        if guaranteed is not None and not isinstance(guaranteed, bool):
            raise PolicyRewriteQuoteError("The saved Home Guaranteed Replacement Cost selection is invalid.", 409)
        location["guaranteed_replacement_cost_status"] = (
            "Yes" if guaranteed is True else "No" if guaranteed is False else "Not recorded"
        )
        endorsements = []
        for code, label in _DOCUMENT_ENDORSEMENTS:
            row = coverages.get(code) or {}
            if row.get("status") not in {None, "included", "unavailable", "unknown"}:
                raise PolicyRewriteQuoteError("The saved Home coverage status is invalid.", 409)
            if row.get("status") != "included":
                continue
            parts = [label]
            if row.get("limit_amount") is not None:
                parts.append("Limit: " + _document_money(row["limit_amount"], f"{label} limit"))
            deductible = row.get("deductible")
            if deductible is None:
                deductible = location["base_deductible"]
            if deductible is not None:
                parts.append("Deductible: " + _document_money(deductible, f"{label} deductible"))
            endorsements.append(" - ".join(parts))
        location["endorsements_display"] = "\n".join(endorsements)
        location["mortgages"] = location.get("mortgages") or []
        for mortgage in location["mortgages"]:
            address = ", ".join(
                value.strip() for key in ("address", "city", "province", "postal_code")
                if (value := mortgage.get(key)) and value.strip()
            )
            mortgage["display"] = "\n".join(
                value for value in ((mortgage.get("name") or "").strip(), address) if value
            )
    return {"locations": locations}


def _document_field_definitions(contract):
    from .document_fields import schema_fields

    return [
        *schema_fields(PolicyRewriteHomeContractInputModel),
        *[
            {"path": f"contract.locations[].{key}", "label": label + " (helper)", "type": kind}
            for key, label, kind in (
                ("risk_address_display", "Risk Address - Full", "string"),
                ("dwelling_limit", "Dwelling Limit", "currency"),
                ("contents_limit", "Contents Limit", "currency"),
                ("liability_limit", "Liability Limit", "currency"),
                ("base_deductible", "Base Deductible", "currency"),
                ("water_damage_deductible", "Water Damage Deductible", "currency"),
                ("guaranteed_replacement_cost_status", "Guaranteed Replacement Cost Status", "string"),
                ("endorsements_display", "Endorsements", "string"),
                ("mortgages[].display", "Mortgage Company and Address", "string"),
            )
        ],
    ]


HOME = register(LineAdapter(
    key="home",
    label="Home",
    load_contract=_load,
    load_asset_correction=_load_asset_correction,
    prepare_change=_prepare_change,
    term_policy=lambda line, contract: ANNUAL_OR_CUSTOM,
    validate_contract=_validate,
    contract_warnings=_contract_warnings,
    list_identities={"locations": "location_id", "locations.coverages": "code"},
    renewal_resets={
        "coverages.premium": None,
        "coverages.source_pages": [],
        "locations.coverages.premium": None,
        "locations.coverages.source_pages": [],
    },
    document_context=_document_context,
    document_field_definitions=_document_field_definitions,
))
