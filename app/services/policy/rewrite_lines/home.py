"""Home adapter: homeowner, condo and tenant property and coverages."""

from copy import deepcopy

from marshmallow import ValidationError

from app.api.policy_rewrite_home_schemas import PolicyRewriteHomeContractInputSchema
from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError
from app.services.policy.rewrite_home.coverage_catalogue import PROPERTY_FIELDS
from .base import ANNUAL_OR_CUSTOM, LineAdapter, register


def _load(contract):
    try:
        return PolicyRewriteHomeContractInputSchema().load(contract)
    except ValidationError as error:
        raise PolicyRewriteQuoteError(f"Invalid Home contract data: {error.messages}", 422) from error


def _validate(account, named_insureds, contract, for_review):
    if for_review and not named_insureds:
        raise PolicyRewriteQuoteError("At least one named insured is required to review a Home quote.")
    if for_review:
        incomplete_locations = []
        for index, location in enumerate(contract["locations"], start=1):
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


def _parse_quote(path):
    from app.services.policy.rewrite_home.quote_preview import parse_home_quote_preview

    return parse_home_quote_preview(path)


def _coverage_catalogue(policy_type=None):
    from app.services.policy.rewrite_home.coverage_catalogue import get_home_coverage_catalogue

    return get_home_coverage_catalogue(policy_type)


def _document_context(contract):
    return {"locations": deepcopy(contract.get("locations") or [])}


def _document_field_definitions(contract):
    from .document_fields import schema_fields

    return schema_fields(PolicyRewriteHomeContractInputSchema())


HOME = register(LineAdapter(
    key="home",
    label="Home",
    load_contract=_load,
    term_policy=lambda line, contract: ANNUAL_OR_CUSTOM,
    validate_contract=_validate,
    list_identities={"locations": "location_id", "locations.coverages": "code"},
    renewal_resets={
        "coverages.premium": None,
        "coverages.source_pages": [],
        "locations.coverages.premium": None,
        "locations.coverages.source_pages": [],
    },
    parse_quote=_parse_quote,
    coverage_catalogue=_coverage_catalogue,
    document_context=_document_context,
    document_field_definitions=_document_field_definitions,
))
