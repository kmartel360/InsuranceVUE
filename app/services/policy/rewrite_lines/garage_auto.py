"""Garage Auto (Ontario OAF 4) line adapter for the policy rewrite."""

from __future__ import annotations

from copy import deepcopy
from typing import Annotated, Any, Literal

from pydantic import Field, StrictInt, StrictStr, field_validator, model_validator

from app.schemas.coverage_builder_rewrite_definitions import StrictSchemaVersionOne
from app.schemas.policy_rewrite_contracts import FiniteFloat, StrictIsoDate
from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError
from app.validation import DomainValidationError, StrictModel, validate_payload
from .base import ANNUAL_OR_CUSTOM, LineAdapter, register

NonNegativeFloat = Annotated[FiniteFloat, Field(ge=0)]
NonNegativeInt = Annotated[StrictInt, Field(ge=0)]
ShortText = Annotated[StrictStr, Field(max_length=256)]
LongText = Annotated[StrictStr, Field(max_length=4000)]

BusinessTypeLiteral = Literal[
    "automobile_dealer",
    "repair_garage",
    "service_station",
    "storage_garage",
    "parking_lot",
    "other",
]
BUSINESS_TYPE_LABELS: dict[str, str] = {
    "automobile_dealer": "Automobile Dealer",
    "repair_garage": "Repair Garage",
    "service_station": "Service Station",
    "storage_garage": "Storage Garage",
    "parking_lot": "Parking Lot",
    "other": "Other Business",
}

LanguageLiteral = Literal["english", "french"]
MeridiemLiteral = Literal["am", "pm"]
MedRehabOptionLiteral = Literal["standard", "130000", "1000000"]
BenefitConditionLiteral = Literal["catastrophic_only", "an_impairment"]
Section5RatingBasisLiteral = Literal["monthly_average", "co_insurance", "other"]
Section5SubsectionLiteral = Literal["5.1.2", "5.1.3", "5.1.4"]


def location_letter(index: int) -> str:
    """Return OAF 4 location label: A, B, C, ..., Z, AA, AB..."""
    if index < 0:
        return ""
    result = ""
    current = index
    while True:
        result = chr(ord("A") + (current % 26)) + result
        current = current // 26 - 1
        if current < 0:
            break
    return result


class GarageApplicationHeaderModel(StrictModel):
    new_policy: bool = True
    replacing_policy_number: ShortText | None = None
    language_preferred: LanguageLiteral | None = "english"
    from_time: Annotated[StrictStr, Field(max_length=32)] | None = "12:01"
    from_meridiem: MeridiemLiteral | None = "am"
    to_time: Annotated[StrictStr, Field(max_length=32)] | None = "12:01 am"


class GarageLocationModel(StrictModel):
    location_id: Annotated[StrictStr, Field(min_length=1, max_length=128)]
    address1: ShortText | None = None
    address2: ShortText | None = None
    city: Annotated[StrictStr, Field(max_length=128)] | None = None
    province: Annotated[StrictStr, Field(max_length=64)] | None = "ON"
    postal_code: Annotated[StrictStr, Field(max_length=32)] | None = None
    building: bool = False
    lot: bool = False


class GarageBusinessModel(StrictModel):
    business_types: list[BusinessTypeLiteral] = Field(default_factory=list, max_length=6)
    description: LongText | None = None
    estimated_total_payroll: NonNegativeFloat | None = None
    full_time_employees: NonNegativeInt | None = None
    part_time_employees: NonNegativeInt | None = None

    @field_validator("business_types")
    @classmethod
    def _unique_business_types(cls, value: list[BusinessTypeLiteral]) -> list[BusinessTypeLiteral]:
        if len(value) != len(set(value)):
            raise ValueError("Business types must be unique.")
        return value


class GarageSection1LiabilityModel(StrictModel):
    included: bool = True
    inclusive_limit: NonNegativeFloat | None = None
    bodily_injury_limit: NonNegativeFloat | None = None
    bodily_injury_premium: NonNegativeFloat | None = None
    property_damage_limit: NonNegativeFloat | None = None
    property_damage_premium: NonNegativeFloat | None = None
    advance_premium: NonNegativeFloat | None = None


class GarageAccidentBenefitRowModel(StrictModel):
    included: bool = False
    limit: NonNegativeFloat | None = None
    premium: NonNegativeFloat | None = None
    advance_premium: NonNegativeFloat | None = None


class GarageMedicalRehabBenefitModel(StrictModel):
    option: MedRehabOptionLiteral = "standard"
    limit: NonNegativeFloat | None = None
    premium: NonNegativeFloat | None = None
    advance_premium: NonNegativeFloat | None = None


class GarageIncomeReplacementBenefitModel(StrictModel):
    included: bool = False
    weekly_limit: NonNegativeFloat | None = None
    premium: NonNegativeFloat | None = None
    advance_premium: NonNegativeFloat | None = None


class GarageConditionalBenefitRowModel(GarageAccidentBenefitRowModel):
    condition: BenefitConditionLiteral | None = None


class GarageSection2AccidentBenefitsModel(StrictModel):
    standard_benefits_included: bool = True
    standard_advance_premium: NonNegativeFloat | None = None
    medical_rehab_attendant_care: GarageMedicalRehabBenefitModel = Field(
        default_factory=GarageMedicalRehabBenefitModel
    )
    optional_catastrophic_impairment: GarageAccidentBenefitRowModel = Field(
        default_factory=GarageAccidentBenefitRowModel
    )
    income_replacement: GarageIncomeReplacementBenefitModel = Field(
        default_factory=GarageIncomeReplacementBenefitModel
    )
    non_earner: GarageAccidentBenefitRowModel = Field(
        default_factory=GarageAccidentBenefitRowModel
    )
    caregiver: GarageConditionalBenefitRowModel = Field(
        default_factory=GarageConditionalBenefitRowModel
    )
    lost_educational_expenses: GarageAccidentBenefitRowModel = Field(
        default_factory=GarageAccidentBenefitRowModel
    )
    expenses_of_visitors: GarageAccidentBenefitRowModel = Field(
        default_factory=GarageAccidentBenefitRowModel
    )
    housekeeping_home_maintenance: GarageConditionalBenefitRowModel = Field(
        default_factory=GarageConditionalBenefitRowModel
    )
    damage_to_personal_items: GarageAccidentBenefitRowModel = Field(
        default_factory=GarageAccidentBenefitRowModel
    )
    death: GarageAccidentBenefitRowModel = Field(
        default_factory=GarageAccidentBenefitRowModel
    )
    funeral: GarageAccidentBenefitRowModel = Field(
        default_factory=GarageAccidentBenefitRowModel
    )
    dependant_care: GarageAccidentBenefitRowModel = Field(
        default_factory=GarageAccidentBenefitRowModel
    )
    indexation: GarageAccidentBenefitRowModel = Field(
        default_factory=GarageAccidentBenefitRowModel
    )


class GarageSection3UninsuredAutoModel(StrictModel):
    included: bool = True
    advance_premium: NonNegativeFloat | None = None


class GarageSection4DcpdModel(StrictModel):
    included: bool = True
    deductible: NonNegativeFloat | None = 0
    advance_premium: NonNegativeFloat | None = None


class GarageSection5CollisionModel(StrictModel):
    included: bool = False
    deductible: NonNegativeFloat | None = None
    advance_premium: NonNegativeFloat | None = None


class GarageSection5LocationCoverageModel(StrictModel):
    location_id: Annotated[StrictStr, Field(min_length=1, max_length=128)]
    subsections_insured: list[Section5SubsectionLiteral] = Field(default_factory=list, max_length=3)
    limit_of_liability: NonNegativeFloat | None = None
    deductible: NonNegativeFloat | None = None
    advance_premium: NonNegativeFloat | None = None

    @field_validator("subsections_insured")
    @classmethod
    def _unique_subsections(
        cls, value: list[Section5SubsectionLiteral]
    ) -> list[Section5SubsectionLiteral]:
        if len(value) != len(set(value)):
            raise ValueError("Section 5 subsections must be unique per location.")
        return value


class GarageSection5OwnedAutosModel(StrictModel):
    collision_upset: GarageSection5CollisionModel = Field(
        default_factory=GarageSection5CollisionModel
    )
    rating_basis: Section5RatingBasisLiteral | None = None
    rating_basis_other: ShortText | None = None
    location_coverages: list[GarageSection5LocationCoverageModel] = Field(
        default_factory=list, max_length=26
    )

    @field_validator("location_coverages")
    @classmethod
    def _unique_locations(
        cls, value: list[GarageSection5LocationCoverageModel]
    ) -> list[GarageSection5LocationCoverageModel]:
        ids = [row.location_id for row in value]
        if len(ids) != len(set(ids)):
            raise ValueError("Each location may appear only once in Section 5.")
        return value


class GarageSection6CollisionModel(StrictModel):
    included: bool = False
    limit_per_automobile: NonNegativeFloat | None = None
    deductible: NonNegativeFloat | None = None
    advance_premium: NonNegativeFloat | None = None


class GarageSection6LocationCoverageModel(StrictModel):
    location_id: Annotated[StrictStr, Field(min_length=1, max_length=128)]
    included: bool = False
    max_customers_automobiles: NonNegativeInt | None = None
    limit_any_one_occurrence: NonNegativeFloat | None = None
    deductible: NonNegativeFloat | None = None
    advance_premium: NonNegativeFloat | None = None


class GarageSection6CustomersAutosModel(StrictModel):
    collision_upset: GarageSection6CollisionModel = Field(
        default_factory=GarageSection6CollisionModel
    )
    specified_perils_locations: list[GarageSection6LocationCoverageModel] = Field(
        default_factory=list, max_length=26
    )

    @field_validator("specified_perils_locations")
    @classmethod
    def _unique_locations(
        cls, value: list[GarageSection6LocationCoverageModel]
    ) -> list[GarageSection6LocationCoverageModel]:
        ids = [row.location_id for row in value]
        if len(ids) != len(set(ids)):
            raise ValueError("Each location may appear only once in Section 6.")
        return value


class GarageEndorsementsModel(StrictModel):
    oef_71_included: bool = False
    oef_77_included: bool = False
    oef_77_limit: NonNegativeFloat | None = None
    oef_77_deductible: NonNegativeFloat | None = None
    oef_77_advance_premium: NonNegativeFloat | None = None
    oef_81_included: bool | None = True
    oef_81_same_as_section_1: bool = True
    oef_81_limit: NonNegativeFloat | None = None
    oef_81_advance_premium: NonNegativeFloat | None = None


class GarageLienholderModel(StrictModel):
    name: ShortText | None = None
    address: ShortText | None = None
    city: Annotated[StrictStr, Field(max_length=128)] | None = None
    province: Annotated[StrictStr, Field(max_length=64)] | None = None
    postal_code: Annotated[StrictStr, Field(max_length=32)] | None = None


class GaragePremiumSummaryModel(StrictModel):
    minimum_retained_premium: NonNegativeFloat | None = None
    total_advance_premium: NonNegativeFloat | None = None


class GaragePriorHistoryModel(StrictModel):
    cancelled_declined_refused: bool | None = None
    insurer_name: ShortText | None = None
    policy_number: Annotated[StrictStr, Field(max_length=128)] | None = None
    details: LongText | None = None


class GarageLossRowModel(StrictModel):
    id: Annotated[StrictStr, Field(min_length=1, max_length=128)]
    loss_date: StrictIsoDate | None = None
    bi_amount: NonNegativeFloat | None = None
    pd_amount: NonNegativeFloat | None = None
    ab_amount: NonNegativeFloat | None = None
    dcpd_amount: NonNegativeFloat | None = None
    ua_amount: NonNegativeFloat | None = None
    coll_owned_amount: NonNegativeFloat | None = None
    coll_customer_amount: NonNegativeFloat | None = None
    comp_sp_owned_amount: NonNegativeFloat | None = None
    comp_sp_customer_amount: NonNegativeFloat | None = None
    details: LongText | None = None


class GarageRecentAutoInsuranceModel(StrictModel):
    insurer: ShortText | None = None
    policy_number: Annotated[StrictStr, Field(max_length=128)] | None = None
    expiry_date: StrictIsoDate | None = None


class GarageRemarkRowModel(StrictModel):
    id: Annotated[StrictStr, Field(min_length=1, max_length=128)]
    item_no: Annotated[StrictStr, Field(max_length=64)] | None = None
    text: LongText | None = None


class GarageAutoContractModel(StrictModel):
    schema_version: StrictSchemaVersionOne = 1
    application: GarageApplicationHeaderModel = Field(default_factory=GarageApplicationHeaderModel)
    locations: list[GarageLocationModel] = Field(default_factory=list, max_length=26)
    business: GarageBusinessModel = Field(default_factory=GarageBusinessModel)
    section_1_liability: GarageSection1LiabilityModel = Field(
        default_factory=GarageSection1LiabilityModel
    )
    section_2_accident_benefits: GarageSection2AccidentBenefitsModel = Field(
        default_factory=GarageSection2AccidentBenefitsModel
    )
    section_3_uninsured_auto: GarageSection3UninsuredAutoModel = Field(
        default_factory=GarageSection3UninsuredAutoModel
    )
    section_4_dcpd: GarageSection4DcpdModel = Field(default_factory=GarageSection4DcpdModel)
    section_5_owned_automobiles: GarageSection5OwnedAutosModel = Field(
        default_factory=GarageSection5OwnedAutosModel
    )
    section_6_customers_automobiles: GarageSection6CustomersAutosModel = Field(
        default_factory=GarageSection6CustomersAutosModel
    )
    endorsements: GarageEndorsementsModel = Field(default_factory=GarageEndorsementsModel)
    lienholder: GarageLienholderModel = Field(default_factory=GarageLienholderModel)
    premium_summary: GaragePremiumSummaryModel = Field(default_factory=GaragePremiumSummaryModel)
    prior_insurance_history: GaragePriorHistoryModel = Field(
        default_factory=GaragePriorHistoryModel
    )
    losses: list[GarageLossRowModel] = Field(default_factory=list, max_length=50)
    recent_auto_insurance: GarageRecentAutoInsuranceModel = Field(
        default_factory=GarageRecentAutoInsuranceModel
    )
    remarks: list[GarageRemarkRowModel] = Field(default_factory=list, max_length=50)

    @field_validator("locations")
    @classmethod
    def _unique_location_ids(cls, value: list[GarageLocationModel]) -> list[GarageLocationModel]:
        ids = [row.location_id for row in value]
        if len(ids) != len(set(ids)):
            raise ValueError("Each premises location must have a unique ID.")
        return value

    @field_validator("losses")
    @classmethod
    def _unique_loss_ids(cls, value: list[GarageLossRowModel]) -> list[GarageLossRowModel]:
        ids = [row.id for row in value]
        if len(ids) != len(set(ids)):
            raise ValueError("Each loss history row must have a unique ID.")
        return value

    @field_validator("remarks")
    @classmethod
    def _unique_remark_ids(cls, value: list[GarageRemarkRowModel]) -> list[GarageRemarkRowModel]:
        ids = [row.id for row in value]
        if len(ids) != len(set(ids)):
            raise ValueError("Each remark row must have a unique ID.")
        return value

    @model_validator(mode="after")
    def _validate_location_references(self) -> GarageAutoContractModel:
        known_ids = {loc.location_id for loc in self.locations}
        for row in self.section_5_owned_automobiles.location_coverages:
            if row.location_id not in known_ids:
                raise ValueError(
                    f"Section 5 location coverage references unknown location '{row.location_id}'."
                )
        for row in self.section_6_customers_automobiles.specified_perils_locations:
            if row.location_id not in known_ids:
                raise ValueError(
                    f"Section 6 location coverage references unknown location '{row.location_id}'."
                )
        return self


def _load(contract):
    payload = {} if contract is None else contract
    try:
        return validate_payload(GarageAutoContractModel, payload).model_dump(mode="json")
    except DomainValidationError as error:
        raise PolicyRewriteQuoteError(
            f"Invalid Garage Auto contract data: {error.details}", 422
        ) from error


def _contract_warnings(contract: dict[str, Any]) -> list[str]:
    """Return non-blocking Ontario Garage Auto (OAF 4) statutory & consistency advisories."""
    warnings: list[str] = []
    sec1 = contract.get("section_1_liability") or {}
    if not sec1.get("included", True):
        warnings.append("Section 1 (Third-Party Liability) is mandatory in Ontario.")
    else:
        inclusive = sec1.get("inclusive_limit")
        bi = sec1.get("bodily_injury_limit")
        pd = sec1.get("property_damage_limit")
        if inclusive is not None and (bi is not None or pd is not None):
            warnings.append("Section 1 has both inclusive and split BI/PD limits populated.")
        effective_limit = inclusive if inclusive is not None else bi
        if effective_limit is not None and effective_limit < 200_000:
            warnings.append(
                f"Section 1 liability limit (${effective_limit:,.0f}) is below Ontario's $200,000 statutory minimum."
            )

    sec2 = contract.get("section_2_accident_benefits") or {}
    if not sec2.get("standard_benefits_included", True):
        warnings.append("Section 2 (Standard Accident Benefits) is mandatory in Ontario.")

    sec3 = contract.get("section_3_uninsured_auto") or {}
    if not sec3.get("included", True):
        warnings.append("Section 3 (Uninsured Automobile) is mandatory in Ontario.")

    sec5 = contract.get("section_5_owned_automobiles") or {}
    sec5_coll = (sec5.get("collision_upset") or {}).get("included")
    sec5_locs = sec5.get("location_coverages") or []
    has_sec5_loc = any(bool(row.get("subsections_insured")) for row in sec5_locs if isinstance(row, dict))
    endorsements = contract.get("endorsements") or {}
    if endorsements.get("oef_71_included") and (sec5_coll or has_sec5_loc):
        warnings.append(
            "O.E.F. 71 (Excluding Owned Automobiles) conflicts with active Section 5 Owned Automobile coverages."
        )
    for row in sec5_locs:
        if isinstance(row, dict) and len(row.get("subsections_insured") or []) > 1:
            warnings.append(
                f"Section 5 location {row.get('location_id')} selects multiple mutually exclusive subsections ({', '.join(row.get('subsections_insured') or [])})."
            )
    if sec5.get("rating_basis") == "other" and not (sec5.get("rating_basis_other") or "").strip():
        warnings.append(
            "Section 5 rating basis is set to 'Other' without a description."
        )
    if endorsements.get("oef_81_included") and not endorsements.get("oef_81_same_as_section_1", True):
        if endorsements.get("oef_81_limit") is None:
            warnings.append(
                "O.E.F. 81 Family Protection uses a custom limit, but no limit amount is entered."
            )
        else:
            sec1_limit = (
                sec1.get("inclusive_limit")
                if sec1.get("inclusive_limit") is not None
                else sec1.get("bodily_injury_limit")
            )
            if sec1_limit is not None and endorsements["oef_81_limit"] > sec1_limit:
                warnings.append("O.E.F. 81 Family Protection limit exceeds the Section 1 Liability limit.")

    return warnings


def _validate(account, named_insureds, contract, for_review):
    if for_review and not named_insureds:
        raise PolicyRewriteQuoteError(
            "At least one named insured is required to review a Garage Auto quote."
        )
    if for_review:
        locations = contract.get("locations") or []
        if not locations:
            raise PolicyRewriteQuoteError(
                "Add at least one business premises location before reviewing a Garage Auto quote.",
                422,
            )
        incomplete = []
        for idx, loc in enumerate(locations):
            letter = location_letter(idx)
            missing = []
            if not (loc.get("address1") or "").strip():
                missing.append("Street Address")
            if not (loc.get("city") or "").strip():
                missing.append("City")
            if missing:
                incomplete.append(f"Location ({letter}): " + ", ".join(missing))
        if incomplete:
            raise PolicyRewriteQuoteError(
                "Complete required Garage Auto premises details before review: "
                + "; ".join(incomplete)
                + ".",
                422,
            )


def _format_address(data: dict[str, Any], *, line1_key: str = "address1") -> str:
    parts = [
        (data.get(key) or "").strip()
        for key in (line1_key, "address2", "city", "province", "postal_code")
    ]
    return ", ".join(part for part in parts if part)


def _document_context(contract):
    result = deepcopy(contract)
    locations = result.get("locations") or []
    letter_by_id: dict[str, str] = {}
    for index, loc in enumerate(locations):
        letter = location_letter(index)
        letter_by_id[loc.get("location_id", "")] = letter
        loc["letter"] = letter
        loc["address_display"] = _format_address(loc)

    business = result.get("business") or {}
    types = business.get("business_types") or []
    business["business_types_display"] = ", ".join(
        BUSINESS_TYPE_LABELS.get(item, item) for item in types
    )

    sec5 = result.get("section_5_owned_automobiles") or {}
    for row in sec5.get("location_coverages") or []:
        row["location_letter"] = letter_by_id.get(row.get("location_id", ""), "")
        row["subsections_display"] = ", ".join(row.get("subsections_insured") or [])

    sec6 = result.get("section_6_customers_automobiles") or {}
    for row in sec6.get("specified_perils_locations") or []:
        row["location_letter"] = letter_by_id.get(row.get("location_id", ""), "")

    endorsements = result.get("endorsements") or {}
    selected_endorsements: list[str] = []
    if endorsements.get("oef_71_included"):
        selected_endorsements.append("O.E.F. 71 - Excluding Owned Automobiles")
    if endorsements.get("oef_77_included"):
        selected_endorsements.append(
            "O.E.F. 77 - Liability for Comprehensive Damage to a Customer's Automobile"
        )
    if endorsements.get("oef_81_included"):
        selected_endorsements.append("O.E.F. 81 - Garage Family Protection Endorsement")
    endorsements["selected_display"] = "\n".join(selected_endorsements)

    lienholder = result.get("lienholder") or {}
    lienholder_address = _format_address(lienholder, line1_key="address")
    lienholder["display"] = "\n".join(
        part for part in ((lienholder.get("name") or "").strip(), lienholder_address) if part
    )
    return result


def _document_field_definitions(contract):
    from .document_fields import schema_fields

    return [
        *schema_fields(GarageAutoContractModel),
        {
            "path": "contract.locations[].letter",
            "label": "Location Letter (A/B/C/D) (helper)",
            "type": "string",
        },
        {
            "path": "contract.locations[].address_display",
            "label": "Location Full Address (helper)",
            "type": "string",
        },
        {
            "path": "contract.business.business_types_display",
            "label": "Business Types (helper)",
            "type": "string",
        },
        {
            "path": "contract.section_5_owned_automobiles.location_coverages[].location_letter",
            "label": "Section 5 Location Letter (helper)",
            "type": "string",
        },
        {
            "path": "contract.section_5_owned_automobiles.location_coverages[].subsections_display",
            "label": "Section 5 Subsections Insured (helper)",
            "type": "string",
        },
        {
            "path": "contract.section_6_customers_automobiles.specified_perils_locations[].location_letter",
            "label": "Section 6 Location Letter (helper)",
            "type": "string",
        },
        {
            "path": "contract.endorsements.selected_display",
            "label": "Selected Endorsements (helper)",
            "type": "string",
        },
        {
            "path": "contract.lienholder.display",
            "label": "Lienholder Name and Address (helper)",
            "type": "string",
        },
    ]


def _is_garage_auto_contract(contract: Any) -> bool:
    return (
        isinstance(contract, dict)
        and "form_id" not in contract
        and "commercial_schema_version" not in contract
        and "section_5_owned_automobiles" in contract
        and "section_6_customers_automobiles" in contract
    )


def is_blank_commercial_contract(contract: Any) -> bool:
    """Return True when *contract* is a commercial shell with no user-entered answers."""
    if not isinstance(contract, dict) or "commercial_schema_version" not in contract:
        return False
    from .commercial import CommercialContractModel

    blank = CommercialContractModel(commercial_schema_version=1).to_dict()
    candidate = deepcopy(contract)
    cand_postal = candidate.pop("postal_address", None)
    blank.pop("postal_address", None)
    if isinstance(cand_postal, dict) and any(
        isinstance(v, str) and v.strip()
        for k, v in cand_postal.items()
        if k != "province"
    ):
        return False
    return candidate == blank


def _clip(value: Any, limit: int) -> str | None:
    if not isinstance(value, str):
        return None
    trimmed = value.strip()
    return trimmed[:limit] if trimmed else None


def default_contract_from_commercial(source: Any = None) -> dict[str, Any]:
    """Build a valid Garage Auto (OAF 4) contract, carrying over any commercial locations/ops."""
    locations: list[dict[str, Any]] = []
    seen_loc_ids: set[str] = set()
    description: str | None = None

    if isinstance(source, dict):
        ops = source.get("operations")
        if isinstance(ops, dict):
            description = _clip(ops.get("description"), 4000)
        raw_locs = source.get("locations")
        if isinstance(raw_locs, list):
            for loc in raw_locs[:26]:
                if not isinstance(loc, dict):
                    continue
                addr = loc.get("address") if isinstance(loc.get("address"), dict) else {}
                base_id = _clip(loc.get("location_id"), 128) or f"loc-{len(locations) + 1}"
                loc_id = base_id
                suffix = 2
                while loc_id in seen_loc_ids:
                    loc_id = f"{base_id[:120]}-{suffix}"
                    suffix += 1
                seen_loc_ids.add(loc_id)
                locations.append(
                    {
                        "location_id": loc_id,
                        "address1": _clip(addr.get("address1"), 256),
                        "address2": _clip(addr.get("address2"), 256),
                        "city": _clip(addr.get("city"), 128),
                        "province": _clip(addr.get("province"), 64) or "ON",
                        "postal_code": _clip(addr.get("postal_code"), 32),
                        "building": False,
                        "lot": False,
                    }
                )

    if not locations:
        locations = [
            {
                "location_id": "loc-a",
                "address1": None,
                "address2": None,
                "city": None,
                "province": "ON",
                "postal_code": None,
                "building": False,
                "lot": False,
            }
        ]

    raw = {
        "schema_version": 1,
        "locations": locations,
        "business": {"description": description},
        "section_5_owned_automobiles": {
            "location_coverages": [
                {"location_id": loc["location_id"]} for loc in locations
            ],
        },
        "section_6_customers_automobiles": {
            "specified_perils_locations": [
                {"location_id": loc["location_id"]} for loc in locations
            ],
        },
    }
    return _load(raw)


GARAGE_AUTO = register(
    LineAdapter(
        key="garage_auto",
        label="Garage Auto",
        load_contract=_load,
        term_policy=lambda line, contract: ANNUAL_OR_CUSTOM,
        validate_contract=_validate,
        owns_contract=_is_garage_auto_contract,
        list_identities={
            "locations": "location_id",
            "section_5_owned_automobiles.location_coverages": "location_id",
            "section_6_customers_automobiles.specified_perils_locations": "location_id",
            "losses": "id",
            "remarks": "id",
        },
        renewal_resets={
            "application.new_policy": False,
            "application.replacing_policy_number": None,
            "section_1_liability.bodily_injury_premium": None,
            "section_1_liability.property_damage_premium": None,
            "section_1_liability.advance_premium": None,
            "section_2_accident_benefits.standard_advance_premium": None,
            "section_2_accident_benefits.medical_rehab_attendant_care.premium": None,
            "section_2_accident_benefits.medical_rehab_attendant_care.advance_premium": None,
            "section_2_accident_benefits.optional_catastrophic_impairment.premium": None,
            "section_2_accident_benefits.optional_catastrophic_impairment.advance_premium": None,
            "section_2_accident_benefits.income_replacement.premium": None,
            "section_2_accident_benefits.income_replacement.advance_premium": None,
            "section_2_accident_benefits.non_earner.premium": None,
            "section_2_accident_benefits.non_earner.advance_premium": None,
            "section_2_accident_benefits.caregiver.premium": None,
            "section_2_accident_benefits.caregiver.advance_premium": None,
            "section_2_accident_benefits.lost_educational_expenses.premium": None,
            "section_2_accident_benefits.lost_educational_expenses.advance_premium": None,
            "section_2_accident_benefits.expenses_of_visitors.premium": None,
            "section_2_accident_benefits.expenses_of_visitors.advance_premium": None,
            "section_2_accident_benefits.housekeeping_home_maintenance.premium": None,
            "section_2_accident_benefits.housekeeping_home_maintenance.advance_premium": None,
            "section_2_accident_benefits.damage_to_personal_items.premium": None,
            "section_2_accident_benefits.damage_to_personal_items.advance_premium": None,
            "section_2_accident_benefits.death.premium": None,
            "section_2_accident_benefits.death.advance_premium": None,
            "section_2_accident_benefits.funeral.premium": None,
            "section_2_accident_benefits.funeral.advance_premium": None,
            "section_2_accident_benefits.dependant_care.premium": None,
            "section_2_accident_benefits.dependant_care.advance_premium": None,
            "section_2_accident_benefits.indexation.premium": None,
            "section_2_accident_benefits.indexation.advance_premium": None,
            "section_3_uninsured_auto.advance_premium": None,
            "section_4_dcpd.advance_premium": None,
            "section_5_owned_automobiles.collision_upset.advance_premium": None,
            "section_5_owned_automobiles.location_coverages.advance_premium": None,
            "section_6_customers_automobiles.collision_upset.advance_premium": None,
            "section_6_customers_automobiles.specified_perils_locations.advance_premium": None,
            "endorsements.oef_77_advance_premium": None,
            "endorsements.oef_81_advance_premium": None,
            "premium_summary.minimum_retained_premium": None,
            "premium_summary.total_advance_premium": None,
        },
        contract_warnings=_contract_warnings,
        document_context=_document_context,
        document_field_definitions=_document_field_definitions,
    )
)
