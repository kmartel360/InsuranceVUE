"""Pydantic v2 contract validation models for Policy Rewrite Auto & Home lines.

Replaces ``app/api/policy_rewrite_schemas.py``,
``app/api/policy_rewrite_home_schemas.py``, and
``app/api/policy_rewrite_auto_remarks_schemas.py``.
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal

from pydantic import (
    AfterValidator,
    BeforeValidator,
    Field,
    StrictInt,
    StrictStr,
    field_validator,
    model_validator,
)

from app.services.policy.rewrite_auto.pak_catalogue import PAK_CODES
from app.services.policy.rewrite_home.coverage_catalogue import (
    COVERAGES,
    ENDORSEMENTS,
    POLICY_TYPES,
)
from app.validation import (
    DomainValidationError,
    MoneyDecimal,
    PositiveStrictInt,
    StrictModel,
    validate_payload,
)

_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_BOUND_TIME_RE = re.compile(r"^(?:[01][0-9]|2[0-3]):[0-5][0-9]$")

_AUTO_COVERAGE_CODES: tuple[str, ...] = (
    "tpl",
    "accident_benefits",
    "dcpd",
    "uninsured",
    "collision",
    "comprehensive",
    "all_perils",
    "specified_perils",
    "loss_of_use",
    "opcf27",
    "opcf_44",
    "opcf_5a",
    "opcf_23a",
    "opcf_43",
    "opcf_28a",
    "conviction_protection",
    "accident_forgiveness",
    "opcf48",
    "opcf_19",
    "opcf_19a",
    "opcf_21a",
    "opcf_21b",
    "opcf_23b",
    "opcf_25a",
    "opcf_27b",
    "opcf_30",
    "opcf_40",
)
_AUTO_COVERAGE_SET = frozenset(_AUTO_COVERAGE_CODES)
_PAK_CODE_SET = frozenset(PAK_CODES)
_POLICY_TYPE_VALUES: tuple[str, ...] = tuple(item["value"] for item in POLICY_TYPES)
_POLICY_TYPE_SET = frozenset(_POLICY_TYPE_VALUES)


def _parse_iso_date(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, datetime):
        raise ValueError("Not a valid date.")
    if isinstance(value, date):
        return value
    if isinstance(value, str) and _ISO_DATE_RE.fullmatch(value):
        try:
            return date.fromisoformat(value)
        except ValueError as exc:
            raise ValueError("Not a valid date.") from exc
    raise ValueError("Not a valid date.")


def _reject_bool_int(value: Any) -> Any:
    if isinstance(value, bool):
        raise ValueError("Not a valid integer.")
    return value


def _check_finite_float(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, bool):
        raise ValueError("Not a valid number.")
    try:
        num = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError("Not a valid number.") from exc
    if not math.isfinite(num):
        raise ValueError("Must be a finite number.")
    return num


_MAX_CONTRACT_MONEY = Decimal("9999999999.99")


def _validate_non_negative_decimal(value: Decimal) -> Decimal:
    if value < 0:
        raise ValueError("Must be greater than or equal to 0.")
    if value > _MAX_CONTRACT_MONEY:
        raise ValueError("Must be at most 9999999999.99.")
    return value


def _validate_percent_decimal(value: Decimal) -> Decimal:
    if value < 0 or value > 100:
        raise ValueError("Must be between 0 and 100.")
    return value


def _validate_auto_coverage_code(value: str) -> str:
    if value not in _AUTO_COVERAGE_SET:
        raise ValueError("Unsupported auto coverage code.")
    return value


def _validate_pak_code(value: str) -> str:
    if value not in _PAK_CODE_SET:
        raise ValueError("Unsupported endorsement package code.")
    return value


def _validate_policy_type(value: str) -> str:
    if value not in _POLICY_TYPE_SET:
        raise ValueError("Unsupported home policy type.")
    return value


def _validate_use_class(value: int) -> int:
    if value not in (35, 36, 44):
        raise ValueError("Must be one of: 35, 36, 44.")
    return value


def _validate_schema_v2(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value != 2:
        raise ValueError("Must be equal to 2.")
    return value


StrictIsoDate = Annotated[date, BeforeValidator(_parse_iso_date)]
NonBoolInt = Annotated[int, BeforeValidator(_reject_bool_int)]
FiniteFloat = Annotated[float, BeforeValidator(_check_finite_float)]
NonNegativeMoney = Annotated[MoneyDecimal, AfterValidator(_validate_non_negative_decimal)]
PercentMoney = Annotated[MoneyDecimal, AfterValidator(_validate_percent_decimal)]
AutoCoverageCode = Annotated[StrictStr, AfterValidator(_validate_auto_coverage_code)]
PakCode = Annotated[StrictStr, AfterValidator(_validate_pak_code)]
HomePolicyType = Annotated[StrictStr, AfterValidator(_validate_policy_type)]
UseClassInt = Annotated[NonBoolInt, AfterValidator(_validate_use_class)]
SchemaVersionTwo = Annotated[int, BeforeValidator(_validate_schema_v2)]

ApplicabilityLiteral = Literal["applicable", "not_applicable"]
DiscussionLiteral = Literal["applicable", "declined", "does_not_qualify"]
TelematicsDiscussionLiteral = Literal["accepted", "declined", "does_not_qualify"]
DriverRoleLiteral = Literal["principal", "secondary", "occasional", "excluded"]


# ---------------------------------------------------------------------------
# Auto Application Remarks
# ---------------------------------------------------------------------------


class RewriteAutoOtherOperatorModel(StrictModel):
    name: StrictStr | None = Field(default=None, max_length=255)
    relationship: StrictStr | None = Field(default=None, max_length=255)
    licence_number: StrictStr | None = Field(default=None, max_length=100)
    insurance_company: StrictStr | None = Field(default=None, max_length=255)
    policy_number: StrictStr | None = Field(default=None, max_length=128)
    expiry_date: StrictIsoDate | None = None


class RewriteAutoCoverageDiscussionModel(StrictModel):
    collision: DiscussionLiteral | None = None
    comprehensive: DiscussionLiteral | None = None
    all_perils: DiscussionLiteral | None = None
    opcf_43: DiscussionLiteral | None = None
    loss_of_use: DiscussionLiteral | None = None
    opcf27: DiscussionLiteral | None = None
    accident_forgiveness: DiscussionLiteral | None = None
    conviction_protection: DiscussionLiteral | None = None
    telematics: TelematicsDiscussionLiteral | None = None


class RewriteAutoVehicleRemarksModel(StrictModel):
    vehicle_key: StrictStr = Field(min_length=1, max_length=64)
    pleasure_use: ApplicabilityLiteral | None = None
    pleasure_reason: StrictStr | None = Field(default=None, max_length=5000)
    business_use: ApplicabilityLiteral | None = None
    business_percentage: FiniteFloat | None = Field(default=None, ge=0, le=100)
    business_use_type: StrictStr | None = Field(default=None, max_length=5000)
    coverage_discussions: RewriteAutoCoverageDiscussionModel | None = None

    @model_validator(mode="before")
    @classmethod
    def _reject_null_nested(cls, data: Any) -> Any:
        if (
            isinstance(data, Mapping)
            and "coverage_discussions" in data
            and data["coverage_discussions"] is None
        ):
            raise ValueError("coverage_discussions may not be null.")
        return data


class RewriteAutoApplicationRemarksModel(StrictModel):
    underwriter_name: StrictStr | None = Field(default=None, max_length=255)
    referral_reason: StrictStr | None = Field(default=None, max_length=5000)
    account_executive: StrictStr | None = Field(default=None, max_length=255)
    bound_date: StrictIsoDate | None = None
    bound_time: StrictStr | None = None
    insured_relationship: StrictStr | None = Field(default=None, max_length=5000)
    home_cross_file: ApplicabilityLiteral | None = None
    home_policy_number: StrictStr | None = Field(default=None, max_length=128)
    payment_method: Literal["full_pay", "monthly"] | None = None
    ownership_reviewed: bool | None = None
    company_approval: Literal["yes", "no", "not_applicable"] | None = None
    company_approval_explanation: StrictStr | None = Field(default=None, max_length=5000)
    opcf28a: ApplicabilityLiteral | None = None
    opcf28a_details: StrictStr | None = Field(default=None, max_length=5000)
    non_payment_history: ApplicabilityLiteral | None = None
    non_payment_details: StrictStr | None = Field(default=None, max_length=5000)
    autoplus_other_operators: ApplicabilityLiteral | None = None
    autoplus_operators: list[RewriteAutoOtherOperatorModel] = Field(
        default_factory=list, max_length=200
    )
    household_other_operators: ApplicabilityLiteral | None = None
    household_operators: list[RewriteAutoOtherOperatorModel] = Field(
        default_factory=list, max_length=200
    )
    spouse_unlicensed: ApplicabilityLiteral | None = None
    spouse_unlicensed_reason: StrictStr | None = Field(default=None, max_length=5000)
    commercial_ridesharing: ApplicabilityLiteral | None = None
    commercial_ridesharing_details: StrictStr | None = Field(default=None, max_length=5000)
    vehicle_records: list[RewriteAutoVehicleRemarksModel] = Field(
        default_factory=list, max_length=100
    )

    @model_validator(mode="before")
    @classmethod
    def _validate_bound_time_and_lists(cls, data: Any) -> Any:
        if isinstance(data, Mapping):
            for key in ("autoplus_operators", "household_operators", "vehicle_records"):
                if key in data and data[key] is None:
                    raise ValueError(f"{key} may not be null.")
        return data

    @field_validator("bound_time")
    @classmethod
    def _validate_bound_time(cls, value: str | None) -> str | None:
        if value is not None and not _BOUND_TIME_RE.fullmatch(value):
            raise ValueError("String does not match expected pattern.")
        return value

    @field_validator("vehicle_records")
    @classmethod
    def _validate_vehicle_records(
        cls, value: list[RewriteAutoVehicleRemarksModel]
    ) -> list[RewriteAutoVehicleRemarksModel]:
        keys = [record.vehicle_key for record in value]
        if len(keys) != len(set(keys)):
            raise ValueError("Record each vehicle only once.")
        return value


# ---------------------------------------------------------------------------
# Auto Commercial Vehicle Supplement (CSIO CVS / CA3101e)
# ---------------------------------------------------------------------------

CvsOperationTypeLiteral = Literal[
    "private_carrier",
    "contract_carrier",
    "common_carrier",
    "artisan",
    "general_contractor",
    "road_construction",
    "courier",
    "wholesale_delivery",
    "retail_delivery",
    "towing",
    "landscaping_snow",
    "farm",
    "leased_to_others",
    "pickup_customer_goods",
    "other",
]
CvsSafetyRatingLiteral = Literal[
    "satisfactory",
    "satisfactory_unaudited",
    "conditional",
    "unsatisfactory",
    "not_applicable",
]
CvsTrailerOwnershipLiteral = Literal["owned", "non_owned", "both"]
CvsPermittedDriversLiteral = Literal["employees_only", "employees_and_family", "other"]


class RewriteAutoCvsMountedEquipmentModel(StrictModel):
    description: StrictStr | None = Field(default=None, max_length=255)
    ownership: Literal["owned", "leased"] | None = None
    value: NonNegativeMoney | None = None
    opcf_30_excluded: bool | None = None


class RewriteAutoCvsFilingModel(StrictModel):
    auto_no: StrictStr | None = Field(default=None, max_length=32)
    jurisdiction: StrictStr | None = Field(default=None, max_length=255)
    us_dot_number: StrictStr | None = Field(default=None, max_length=64)
    docket_number: StrictStr | None = Field(default=None, max_length=64)
    filing_type: StrictStr | None = Field(default=None, max_length=128)
    filing_name: StrictStr | None = Field(default=None, max_length=255)


class RewriteAutoCvsNonOwnedVehicleModel(StrictModel):
    vehicle_type: StrictStr | None = Field(default=None, max_length=255)
    avg_count: NonBoolInt | None = Field(default=None, ge=0)
    avg_value: NonNegativeMoney | None = None
    max_count: NonBoolInt | None = Field(default=None, ge=0)
    most_expensive_value: NonNegativeMoney | None = None


class RewriteAutoCommercialVehicleSupplementModel(StrictModel):
    # 1. Business & Carrier Profile
    nature_of_business: StrictStr | None = Field(default=None, max_length=1000)
    years_in_business: NonBoolInt | None = Field(default=None, ge=0, le=200)
    year_business_started: NonBoolInt | None = Field(default=None, ge=1800, le=2100)
    ibc_industry_code: StrictStr | None = Field(default=None, max_length=64)
    operation_types: list[CvsOperationTypeLiteral] = Field(default_factory=list, max_length=20)
    other_operation_details: StrictStr | None = Field(default=None, max_length=500)
    cvor_number: StrictStr | None = Field(default=None, max_length=64)
    nsc_number: StrictStr | None = Field(default=None, max_length=64)
    rin_number: StrictStr | None = Field(default=None, max_length=64)
    cvor_safety_rating: CvsSafetyRatingLiteral | None = None
    cvor_violation_rate_pct: PercentMoney | None = None

    # 2. Operations, Cargo & Commodities
    commodities_hauled: StrictStr | None = Field(default=None, max_length=1000)
    max_cargo_value: NonNegativeMoney | None = None
    hauling_for_others: bool | None = None
    hauling_for_others_details: StrictStr | None = Field(default=None, max_length=2000)
    dangerous_goods: bool | None = None
    dangerous_goods_details: StrictStr | None = Field(default=None, max_length=2000)
    explosives_or_radioactive: bool | None = None
    artisan_sites_per_day: NonBoolInt | None = Field(default=None, ge=0, le=200)
    artisan_pleasure_use: bool | None = None
    snow_removal: bool | None = None
    snow_removal_details: StrictStr | None = Field(default=None, max_length=2000)
    leased_or_rented_to_others: bool | None = None
    leased_or_rented_details: StrictStr | None = Field(default=None, max_length=2000)

    # 3. Radius, Garaging & Cross-Border (U.S.) Travel
    garaging_locations: StrictStr | None = Field(default=None, max_length=1000)
    garaging_location_list: list[Annotated[StrictStr, Field(max_length=255)]] = Field(
        default_factory=list, max_length=10
    )
    normal_radius_km: NonBoolInt | None = Field(default=None, ge=0)
    max_radius_km: NonBoolInt | None = Field(default=None, ge=0)
    pct_trips_within_40km: PercentMoney | None = None
    pct_trips_41_to_80km: PercentMoney | None = None
    pct_trips_81_to_160km: PercentMoney | None = None
    pct_trips_over_160km: PercentMoney | None = None
    us_travel: bool | None = None
    us_destinations: StrictStr | None = Field(default=None, max_length=1000)
    us_trips_per_year: NonBoolInt | None = Field(default=None, ge=0)
    us_max_distance_from_border_km: NonBoolInt | None = Field(default=None, ge=0)
    us_filing_required: bool | None = None
    us_dot_or_mc_number: StrictStr | None = Field(default=None, max_length=64)
    filings: list[RewriteAutoCvsFilingModel] = Field(default_factory=list, max_length=10)

    # 4. Trailers & Mounted Equipment
    pulls_trailers: bool | None = None
    trailer_ownership: CvsTrailerOwnershipLiteral | None = None
    trailer_max_tonnage: FiniteFloat | None = Field(default=None, ge=0)
    trailer_beyond_80km: bool | None = None
    trailer_train: bool | None = None
    trailer_details: StrictStr | None = Field(default=None, max_length=2000)
    mounted_equipment: list[RewriteAutoCvsMountedEquipmentModel] = Field(
        default_factory=list, max_length=50
    )

    # 5. Driver Controls, Non-Owned Auto & Specialty Triggers
    permitted_drivers: CvsPermittedDriversLiteral | None = None
    mvr_checks_performed: bool | None = None
    driver_control_notes: StrictStr | None = Field(default=None, max_length=2000)
    liability_assumed_under_contract: bool | None = None
    needs_opcf_27b: bool | None = None
    non_owned_auto_exposure: bool | None = None
    non_owned_auto_details: StrictStr | None = Field(default=None, max_length=2000)
    non_owned_vehicles: list[RewriteAutoCvsNonOwnedVehicleModel] = Field(
        default_factory=list, max_length=10
    )
    prior_insurer: StrictStr | None = Field(default=None, max_length=255)
    years_continuously_insured: NonBoolInt | None = Field(default=None, ge=0, le=100)
    five_year_loss_summary: StrictStr | None = Field(default=None, max_length=5000)
    public_transportation: bool | None = None
    carries_passengers_for_hire: bool | None = None
    emergency_or_municipal_use: bool | None = None
    driving_school_use: bool | None = None
    specialty_use_details: StrictStr | None = Field(default=None, max_length=2000)
    additional_notes: StrictStr | None = Field(default=None, max_length=5000)

    @model_validator(mode="before")
    @classmethod
    def _reject_null_lists(cls, data: Any) -> Any:
        if isinstance(data, Mapping):
            for key in (
                "operation_types",
                "mounted_equipment",
                "garaging_location_list",
                "filings",
                "non_owned_vehicles",
            ):
                if key in data and data[key] is None:
                    raise ValueError(f"{key} may not be null.")
        return data

    @field_validator("operation_types")
    @classmethod
    def _dedupe_operation_types(
        cls, value: list[CvsOperationTypeLiteral]
    ) -> list[CvsOperationTypeLiteral]:
        return list(dict.fromkeys(value))


FleetEndorsementBasisLiteral = Literal[
    "opcf_21b_blanket",
    "opcf_21a_monthly_reporting",
    "scheduled",
]
FleetAdjustmentBasisLiteral = Literal[
    "mileage",
    "gross_receipts",
    "payroll",
    "unit_count",
    "flat",
]
FleetDriverReviewFrequencyLiteral = Literal[
    "annual",
    "semi_annual",
    "quarterly",
    "hire_only",
    "none",
]


class RewriteAutoFleetLossYearModel(StrictModel):
    policy_year: StrictStr | None = Field(default=None, max_length=32)
    insurer: StrictStr | None = Field(default=None, max_length=200)
    power_units: NonBoolInt | None = Field(default=None, ge=0, le=10000)
    earned_premium: NonNegativeMoney | None = None
    claims_count: NonBoolInt | None = Field(default=None, ge=0, le=10000)
    incurred_losses: NonNegativeMoney | None = None
    notes: StrictStr | None = Field(default=None, max_length=500)


class RewriteAutoFleetScheduleModel(StrictModel):
    endorsement_basis: FleetEndorsementBasisLiteral | None = None
    fleet_rating_applied: bool | None = None
    annual_adjustment_basis: FleetAdjustmentBasisLiteral | None = None
    estimated_annual_exposure: NonNegativeMoney | None = None
    deposit_premium_pct: PercentMoney | None = None
    automatic_acquisition_limit: NonNegativeMoney | None = None
    automatic_acquisition_days: NonBoolInt | None = Field(default=None, ge=0, le=365)
    blanket_tpl_limit: NonNegativeMoney | None = None
    blanket_all_perils_deductible: NonNegativeMoney | None = None
    blanket_collision_deductible: NonNegativeMoney | None = None
    blanket_comprehensive_deductible: NonNegativeMoney | None = None
    has_written_safety_program: bool | None = None
    driver_abstract_review_frequency: FleetDriverReviewFrequencyLiteral | None = None
    telematics_or_dashcams: bool | None = None
    telematics_provider: StrictStr | None = Field(default=None, max_length=200)
    maintenance_program: StrictStr | None = Field(default=None, max_length=500)
    fleet_manager_name: StrictStr | None = Field(default=None, max_length=200)
    fleet_manager_contact: StrictStr | None = Field(default=None, max_length=200)
    loss_experience: list[RewriteAutoFleetLossYearModel] = Field(
        default_factory=list, max_length=10
    )
    notes: StrictStr | None = Field(default=None, max_length=5000)

    @model_validator(mode="before")
    @classmethod
    def _reject_null_loss_experience(cls, data: Any) -> Any:
        if (
            isinstance(data, Mapping)
            and "loss_experience" in data
            and data["loss_experience"] is None
        ):
            raise ValueError("loss_experience may not be null.")
        return data


# ---------------------------------------------------------------------------
# Auto Contract Models
# ---------------------------------------------------------------------------


class RewriteAutoCoverageInputModel(StrictModel):
    coverage_code: AutoCoverageCode
    state: Literal["unknown", "included", "excluded"]
    limit_amount: NonNegativeMoney | None = None
    deductible: NonNegativeMoney | None = None
    quoted_premium: NonNegativeMoney | None = None
    quoted_premium_breakdown: (
        dict[Annotated[StrictStr, Field(min_length=1, max_length=64)], NonNegativeMoney | None]
        | None
    ) = None
    endorsements: list[dict[StrictStr, StrictStr]] = Field(default_factory=list, max_length=50)
    notes: StrictStr | None = Field(default=None, max_length=2000)

    @field_validator("quoted_premium_breakdown")
    @classmethod
    def _cap_breakdown(
        cls, value: dict[str, Decimal | None] | None
    ) -> dict[str, Decimal | None] | None:
        if value is not None and len(value) > 30:
            raise ValueError("quoted_premium_breakdown may have at most 30 entries.")
        return value

    @field_validator("endorsements")
    @classmethod
    def _validate_endorsements(
        cls, value: list[dict[str, str]]
    ) -> list[dict[str, str]]:
        for entry in value:
            if len(entry) > 20:
                raise ValueError("Each endorsement entry may have at most 20 fields.")
            for k, v in entry.items():
                if not k or len(k) > 128 or len(v) > 512:
                    raise ValueError("Endorsement keys must be 1–128 chars and values at most 512 chars.")
        return value


class RewriteAutoEndorsementPackageInputModel(StrictModel):
    code: PakCode
    label: StrictStr | None = Field(default=None, max_length=120)
    items: list[Annotated[StrictStr, Field(min_length=1, max_length=16)]] = Field(
        default_factory=list, max_length=16
    )
    coverage_codes: list[AutoCoverageCode] = Field(default_factory=list, max_length=16)
    quoted_premium: NonNegativeMoney | None = None

    @model_validator(mode="before")
    @classmethod
    def _normalize_package(cls, data: Any) -> Any:
        if not isinstance(data, Mapping):
            return data
        updated = dict(data)
        if isinstance(updated.get("code"), str):
            updated["code"] = updated["code"].strip().upper()
        if isinstance(updated.get("label"), str):
            updated["label"] = updated["label"].strip() or None
        if isinstance(updated.get("items"), list):
            updated["items"] = [
                item.strip().upper() if isinstance(item, str) else item
                for item in updated["items"]
            ]
        return updated

    @model_validator(mode="after")
    def _validate_pak_items(self) -> RewriteAutoEndorsementPackageInputModel:
        if self.items:
            from app.services.policy.rewrite_auto.pak_catalogue import PAK_DEFINITIONS

            allowed_items = {
                item for combo in PAK_DEFINITIONS.get(self.code, ()) for item in combo
            }
            unknown = [item for item in self.items if item not in allowed_items]
            if unknown:
                raise ValueError(
                    f"Unsupported items for {self.code}: {', '.join(unknown)}."
                )
        return self


class RewriteAutoVehicleInputModel(StrictModel):
    vehicle_key: StrictStr = Field(min_length=1, max_length=64)
    year: NonBoolInt = Field(ge=1900, le=2100)
    make: StrictStr = Field(min_length=1, max_length=100)
    model: StrictStr = Field(min_length=1, max_length=100)
    trim: StrictStr | None = Field(default=None, max_length=100)
    vin: StrictStr | None = Field(default=None, max_length=17)
    plate: StrictStr | None = Field(default=None, max_length=15)
    use_code: Literal["pleasure", "commute", "business", "farm"] | None = None
    annual_km: NonBoolInt | None = Field(default=None, ge=0, le=2_000_000)
    km_one_way: NonBoolInt | None = Field(default=None, ge=0, le=50_000)
    business_km: NonBoolInt = Field(default=0, ge=0, le=2_000_000)
    ownership: Literal["owned", "leased", "financed"] | None = None
    purchase_price: NonNegativeMoney | None = None
    purchase_date: StrictIsoDate | None = None
    purchase_condition: Literal["new", "used", "demo"] | None = None
    km_at_purchase: NonBoolInt | None = Field(default=None, ge=0, le=5_000_000)
    lienholder_name: StrictStr | None = Field(default=None, max_length=255)
    lienholder_address: StrictStr | None = Field(default=None, max_length=255)
    lienholder_city: StrictStr | None = Field(default=None, max_length=100)
    lienholder_province: StrictStr | None = Field(default=None, max_length=50)
    lienholder_postal: StrictStr | None = Field(default=None, max_length=10)
    is_commercial: bool = False
    use_class: UseClassInt | None = None
    pleasure_pct: PercentMoney | None = None
    business_pct: PercentMoney | None = None
    normal_radius: NonBoolInt | None = Field(default=None, ge=0, le=50_000)
    max_radius: NonBoolInt | None = Field(default=None, ge=0, le=50_000)
    gvw: NonBoolInt | None = Field(default=None, ge=0, le=500_000)
    class_rating: StrictStr | None = Field(default=None, max_length=10)
    liability_star: StrictStr | None = Field(default=None, max_length=5)
    collision_star: StrictStr | None = Field(default=None, max_length=5)
    quoted_premium: NonNegativeMoney | None = None
    coverages: list[RewriteAutoCoverageInputModel] = Field(default_factory=list, max_length=50)
    endorsement_packages: list[RewriteAutoEndorsementPackageInputModel] = Field(
        default_factory=list, max_length=20
    )

    @model_validator(mode="before")
    @classmethod
    def _null_business_km_is_zero(cls, data: Any) -> Any:
        if isinstance(data, Mapping) and data.get("business_km") is None:
            updated = dict(data)
            updated["business_km"] = 0
            return updated
        return data

    @model_validator(mode="after")
    def _validate_vehicle_bounds(self) -> RewriteAutoVehicleInputModel:
        if self.annual_km is not None and self.business_km > self.annual_km:
            raise ValueError("Business km cannot exceed annual km.")
        if (
            self.normal_radius is not None
            and self.max_radius is not None
            and self.normal_radius > self.max_radius
        ):
            raise ValueError("Normal operating radius cannot exceed maximum radius.")
        if (
            self.pleasure_pct is not None
            and self.business_pct is not None
            and self.pleasure_pct + self.business_pct > Decimal("100")
        ):
            raise ValueError("Pleasure and business use percentages cannot exceed 100%.")
        return self


class RewriteAutoConvictionInputModel(StrictModel):
    speed_kmh: NonBoolInt | None = Field(default=None, ge=0)
    date: StrictIsoDate | None = None
    conviction_type: StrictStr = Field(min_length=1, max_length=100)
    severity: StrictStr | None = Field(default=None, max_length=32)

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "date": self.date,
            "conviction_type": self.conviction_type,
            "severity": self.severity,
        }
        if "speed_kmh" in self.model_fields_set:
            out["speed_kmh"] = self.speed_kmh
        return out


class RewriteAutoClaimInputModel(StrictModel):
    date: StrictIsoDate | None = None
    at_fault: bool | None = None
    description: StrictStr = Field(min_length=1, max_length=1000)
    source_charge: Literal["Yes", "No"] | None = None
    vehicle_involved: StrictStr | None = Field(default=None, max_length=255)
    payments: (
        dict[
            Literal["tp_bi", "tp_pd", "ab", "collision", "other_pd"],
            Annotated[FiniteFloat, Field(ge=0)] | None,
        ]
        | None
    ) = None

    @model_validator(mode="before")
    @classmethod
    def _reject_null_payments(cls, data: Any) -> Any:
        if isinstance(data, Mapping) and "payments" in data and data["payments"] is None:
            raise ValueError("payments may not be null.")
        return data

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "date": self.date,
            "at_fault": self.at_fault,
            "description": self.description,
        }
        for key in ("source_charge", "vehicle_involved", "payments"):
            if key in self.model_fields_set:
                out[key] = getattr(self, key)
        return out


class RewriteAutoLapseInputModel(StrictModel):
    date: StrictIsoDate | None = None
    duration_months: NonBoolInt | None = Field(default=None, ge=0, le=1200)
    description: StrictStr | None = Field(default=None, max_length=1000)
    reinstate_date: StrictIsoDate | None = None

    @model_validator(mode="after")
    def _validate_dates(self) -> RewriteAutoLapseInputModel:
        if self.date and self.reinstate_date and self.reinstate_date < self.date:
            raise ValueError("Reinstatement cannot precede lapse.")
        return self


class RewriteAutoDriverAssignmentModel(StrictModel):
    vehicle_key: StrictStr = Field(min_length=1, max_length=64)
    role: DriverRoleLiteral


class RewriteAutoDriverSuspensionModel(StrictModel):
    date: StrictIsoDate | None = None
    description: StrictStr | None = Field(default=None, max_length=1000)
    duration_months: NonBoolInt | None = Field(default=None, ge=0)
    reinstate_date: StrictIsoDate | None = None

    @model_validator(mode="after")
    def _validate_dates(self) -> RewriteAutoDriverSuspensionModel:
        if self.date and self.reinstate_date and self.reinstate_date < self.date:
            raise ValueError("Reinstatement cannot precede suspension.")
        return self


class RewriteAutoDriverDetailsModel(StrictModel):
    suspensions: list[RewriteAutoDriverSuspensionModel] = Field(
        default_factory=list, max_length=200
    )
    vehicle_assignments: list[RewriteAutoDriverAssignmentModel] | None = Field(
        default=None, max_length=100
    )

    @model_validator(mode="before")
    @classmethod
    def _reject_null_suspensions(cls, data: Any) -> Any:
        if isinstance(data, Mapping) and "suspensions" in data and data["suspensions"] is None:
            raise ValueError("suspensions may not be null.")
        return data


class RewriteAutoDriverInputModel(RewriteAutoDriverDetailsModel):
    member_id: PositiveStrictInt
    first_name: StrictStr | None = Field(default=None, max_length=128)
    last_name: StrictStr | None = Field(default=None, max_length=128)
    date_of_birth: StrictIsoDate | None = None
    gender: StrictStr | None = Field(default=None, max_length=16)
    marital_status: StrictStr | None = Field(default=None, max_length=20)
    role: DriverRoleLiteral | None = None
    principal_vehicle_key: StrictStr | None = Field(default=None, max_length=64)
    licence_number: StrictStr | None = Field(default=None, max_length=20)
    licence_province: StrictStr | None = Field(default=None, max_length=5)
    licence_class: (
        Literal["G", "G2", "G1", "M1", "M2", "M", "A", "AZ", "B", "C", "D", "DZ", "E", "F"] | None
    ) = None
    g1_date: StrictIsoDate | None = None
    g2_date: StrictIsoDate | None = None
    g_date: StrictIsoDate | None = None
    years_licensed: NonBoolInt | None = Field(default=None, ge=0, le=100)
    drivers_training: bool = False
    relationship: StrictStr | None = Field(default=None, max_length=50)
    convictions: list[RewriteAutoConvictionInputModel] = Field(default_factory=list, max_length=200)
    claims: list[RewriteAutoClaimInputModel] = Field(default_factory=list, max_length=200)
    lapses: list[RewriteAutoLapseInputModel] = Field(default_factory=list, max_length=200)
    occupation: StrictStr | None = Field(default=None, max_length=100)
    retired: bool = False
    continuously_insured_since: StrictIsoDate | None = None
    current_company_since: StrictIsoDate | None = None
    current_carrier: StrictStr | None = Field(default=None, max_length=255)

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "member_id": self.member_id,
            "first_name": self.first_name,
            "last_name": self.last_name,
            "date_of_birth": self.date_of_birth,
            "gender": self.gender,
            "marital_status": self.marital_status,
            "role": self.role,
            "principal_vehicle_key": self.principal_vehicle_key,
            "licence_number": self.licence_number,
            "licence_province": self.licence_province,
            "licence_class": self.licence_class,
            "g1_date": self.g1_date,
            "g2_date": self.g2_date,
            "g_date": self.g_date,
            "years_licensed": self.years_licensed,
            "drivers_training": self.drivers_training,
            "relationship": self.relationship,
            "convictions": [c.to_dict() for c in self.convictions],
            "claims": [c.to_dict() for c in self.claims],
            "lapses": [lapse.model_dump() for lapse in self.lapses],
            "occupation": self.occupation,
            "retired": self.retired,
            "continuously_insured_since": self.continuously_insured_since,
            "current_company_since": self.current_company_since,
            "current_carrier": self.current_carrier,
        }
        if "suspensions" in self.model_fields_set:
            out["suspensions"] = [s.model_dump() for s in self.suspensions]
        if "vehicle_assignments" in self.model_fields_set:
            out["vehicle_assignments"] = (
                None
                if self.vehicle_assignments is None
                else [a.model_dump() for a in self.vehicle_assignments]
            )
        return out


class RewriteAutoContractInputModel(StrictModel):
    application_remarks: RewriteAutoApplicationRemarksModel | None = None
    commercial_vehicle_supplement: RewriteAutoCommercialVehicleSupplementModel | None = None
    fleet_schedule: RewriteAutoFleetScheduleModel | None = None
    vehicles: list[RewriteAutoVehicleInputModel] = Field(min_length=1, max_length=500)
    drivers: list[RewriteAutoDriverInputModel] = Field(default_factory=list, max_length=500)

    @model_validator(mode="before")
    @classmethod
    def _reject_null_remarks(cls, data: Any) -> Any:
        if isinstance(data, Mapping):
            for key in ("application_remarks", "commercial_vehicle_supplement", "fleet_schedule"):
                if key in data and data[key] is None:
                    raise ValueError(f"{key} may not be null.")
        return data

    @model_validator(mode="after")
    def _validate_contract(self) -> RewriteAutoContractInputModel:
        vehicle_keys = [v.vehicle_key for v in self.vehicles]
        if len(vehicle_keys) != len(set(vehicle_keys)):
            raise DomainValidationError(
                {"vehicles": ["Vehicle keys must be unique within the contract."]}
            )
        key_set = set(vehicle_keys)
        if self.application_remarks is not None and any(
            record.vehicle_key not in key_set
            for record in self.application_remarks.vehicle_records
        ):
            raise DomainValidationError(
                {
                    "application_remarks": [
                        "Vehicle remarks must refer to a vehicle on this application."
                    ]
                }
            )
        for vehicle in self.vehicles:
            codes = [c.coverage_code for c in vehicle.coverages]
            if len(codes) != len(set(codes)):
                raise DomainValidationError(
                    {"vehicles": ["Coverage codes must be unique for each vehicle."]}
                )
            pkg_codes = [p.code for p in vehicle.endorsement_packages]
            if len(pkg_codes) != len(set(pkg_codes)):
                raise DomainValidationError(
                    {"vehicles": ["Endorsement package codes must be unique for each vehicle."]}
                )
        driver_ids = [d.member_id for d in self.drivers]
        if len(driver_ids) != len(set(driver_ids)):
            raise DomainValidationError(
                {"drivers": ["A member can only be listed once as an Auto driver."]}
            )
        return self

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "vehicles": [v.model_dump() for v in self.vehicles],
            "drivers": [d.to_dict() for d in self.drivers],
        }
        if "application_remarks" in self.model_fields_set and self.application_remarks is not None:
            out["application_remarks"] = self.application_remarks.model_dump(exclude_unset=True)
        if (
            "commercial_vehicle_supplement" in self.model_fields_set
            and self.commercial_vehicle_supplement is not None
        ):
            out["commercial_vehicle_supplement"] = self.commercial_vehicle_supplement.model_dump(
                exclude_unset=True
            )
        if "fleet_schedule" in self.model_fields_set and self.fleet_schedule is not None:
            out["fleet_schedule"] = self.fleet_schedule.model_dump(exclude_unset=True)
        return out


def validate_auto_coverage_input(payload: Any) -> dict[str, Any]:
    return validate_payload(RewriteAutoCoverageInputModel, payload).model_dump()


def validate_auto_driver_input(payload: Any) -> dict[str, Any]:
    return validate_payload(RewriteAutoDriverInputModel, payload).to_dict()


class RewriteAutoAssetCorrectionVehicleInputModel(RewriteAutoVehicleInputModel):
    """Lenient vehicle schema for admin asset corrections (partial vehicle details allowed)."""

    year: NonBoolInt | None = Field(default=None, ge=1900, le=2100)
    make: StrictStr = Field(default="", max_length=100)
    model: StrictStr = Field(default="", max_length=100)

    @model_validator(mode="before")
    @classmethod
    def _coerce_null_make_model(cls, data: Any) -> Any:
        if isinstance(data, Mapping):
            updated = dict(data)
            if updated.get("make") is None:
                updated["make"] = ""
            if updated.get("model") is None:
                updated["model"] = ""
            return updated
        return data


class RewriteAutoAssetCorrectionConvictionInputModel(RewriteAutoConvictionInputModel):
    conviction_type: StrictStr = Field(default="", max_length=100)

    @model_validator(mode="before")
    @classmethod
    def _coerce_null_conviction_type(cls, data: Any) -> Any:
        if isinstance(data, Mapping) and data.get("conviction_type") is None:
            return {**data, "conviction_type": ""}
        return data


class RewriteAutoAssetCorrectionClaimInputModel(RewriteAutoClaimInputModel):
    description: StrictStr = Field(default="", max_length=1000)

    @model_validator(mode="before")
    @classmethod
    def _coerce_null_description(cls, data: Any) -> Any:
        if isinstance(data, Mapping) and data.get("description") is None:
            return {**data, "description": ""}
        return data


class RewriteAutoAssetCorrectionDriverInputModel(RewriteAutoDriverInputModel):
    convictions: list[RewriteAutoAssetCorrectionConvictionInputModel] = Field(
        default_factory=list, max_length=200
    )
    claims: list[RewriteAutoAssetCorrectionClaimInputModel] = Field(
        default_factory=list, max_length=200
    )


class RewriteAutoAssetCorrectionContractInputModel(RewriteAutoContractInputModel):
    """Lenient Auto contract schema for admin asset corrections (0 vehicles & partial entries allowed)."""

    vehicles: list[RewriteAutoAssetCorrectionVehicleInputModel] = Field(
        default_factory=list, max_length=500
    )
    drivers: list[RewriteAutoAssetCorrectionDriverInputModel] = Field(
        default_factory=list, max_length=500
    )


def validate_auto_contract_input(payload: Any) -> dict[str, Any]:
    return validate_payload(RewriteAutoContractInputModel, payload).to_dict()


def validate_auto_asset_correction_input(payload: Any) -> dict[str, Any]:
    return validate_payload(RewriteAutoAssetCorrectionContractInputModel, payload).to_dict()


# ---------------------------------------------------------------------------
# Home Contract Models
# ---------------------------------------------------------------------------


class RewriteHomePropertyInputModel(StrictModel):
    risk_address: StrictStr | None = Field(default=None, max_length=256)
    risk_city: StrictStr | None = Field(default=None, max_length=100)
    risk_province: StrictStr | None = Field(default=None, max_length=2)
    risk_postal_code: StrictStr | None = Field(default=None, max_length=10)
    year_built: NonBoolInt | None = Field(default=None, ge=1600, le=2100)
    construction_type: StrictStr | None = Field(default=None, max_length=100)
    roof_type: StrictStr | None = Field(default=None, max_length=100)
    roof_year: NonBoolInt | None = Field(default=None, ge=1600, le=2100)
    square_footage: NonBoolInt | None = Field(default=None, ge=0, le=1_000_000)
    num_stories: NonBoolInt | None = Field(default=None, ge=0, le=100)
    num_full_baths: NonBoolInt | None = Field(default=None, ge=0, le=100)
    num_half_baths: NonBoolInt | None = Field(default=None, ge=0, le=100)
    occupancy_type: Literal["owner_occupied", "tenant_occupied", "seasonal", "rental_property"] | None = None
    structure_type: StrictStr | None = Field(default=None, max_length=100)
    dwelling_occupied_since: StrictIsoDate | None = None
    mortgage_count: NonBoolInt | None = Field(default=None, ge=0, le=20)
    family_count: NonBoolInt | None = Field(default=None, ge=0, le=50)
    number_of_units: NonBoolInt | None = Field(default=None, ge=0, le=500)
    in_law_suite: bool | None = None
    basement_present: bool | None = None
    garage_type: StrictStr | None = Field(default=None, max_length=100)
    garage_spaces: NonBoolInt | None = Field(default=None, ge=0, le=50)
    basement_area_sqft: NonBoolInt | None = Field(default=None, ge=0, le=1_000_000)
    finished_basement_percent: NonBoolInt | None = Field(default=None, ge=0, le=100)
    metres_to_hydrant: FiniteFloat | None = Field(default=None, ge=0, le=100_000)
    kilometres_to_firehall: FiniteFloat | None = Field(default=None, ge=0, le=10_000)
    coverage_type: StrictStr | None = Field(default=None, max_length=100)
    single_limit: bool | None = None
    replacement_cost_guaranteed: bool | None = None
    dwelling_limit: NonNegativeMoney | None = None
    detached_structures: NonNegativeMoney | None = None
    improvements_limit: NonNegativeMoney | None = None
    loss_assessment: NonNegativeMoney | None = None
    unit_owners_protection: bool | None = None
    contents_limit: NonNegativeMoney | None = None
    contents_deductible: NonNegativeMoney | None = None
    additional_living: NonNegativeMoney | None = None
    liability_limit: NonNegativeMoney | None = None
    base_deductible: NonNegativeMoney | None = None
    water_damage_deductible: NonNegativeMoney | None = None
    all_risk_contents: bool | None = None
    all_peril_deductible: NonNegativeMoney | None = None

    @field_validator("risk_province")
    @classmethod
    def _normalize_risk_province(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip().upper()
        return cleaned or None


class RewriteHomeCoverageInputModel(StrictModel):
    code: StrictStr = Field(min_length=1, max_length=100)
    label: StrictStr = Field(min_length=1, max_length=160)
    status: Literal["included", "unavailable", "unknown"]
    limit_amount: NonNegativeMoney | None = None
    deductible: NonNegativeMoney | None = None
    premium: NonNegativeMoney | None = None
    source_pages: list[Annotated[StrictInt, Field(ge=1)]] = Field(
        default_factory=list, max_length=100
    )
    notes: StrictStr | None = Field(default=None, max_length=2000)


class RewriteHomeMortgageInputModel(StrictModel):
    name: StrictStr = Field(min_length=1, max_length=256)
    address: StrictStr | None = Field(default=None, max_length=1024)
    city: StrictStr | None = Field(default=None, max_length=128)
    province: StrictStr | None = Field(default=None, max_length=64)
    postal_code: StrictStr | None = Field(default=None, max_length=32)

    @field_validator("name")
    @classmethod
    def _validate_name(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Mortgage company name cannot be blank.")
        return value


class RewriteHomeLocationInputModel(StrictModel):
    location_id: StrictStr = Field(min_length=1, max_length=64)
    policy_type: HomePolicyType
    property: RewriteHomePropertyInputModel
    coverages: list[RewriteHomeCoverageInputModel] = Field(default_factory=list, max_length=200)
    mortgages: list[RewriteHomeMortgageInputModel] = Field(default_factory=list, max_length=20)


_V1_HOME_KEYS = frozenset({"schema_version", "policy_type", "property", "coverages", "mortgages"})


class PolicyRewriteHomeContractInputModel(StrictModel):
    schema_version: SchemaVersionTwo = 2
    locations: list[RewriteHomeLocationInputModel] = Field(min_length=1, max_length=50)

    @model_validator(mode="before")
    @classmethod
    def _migrate_single_location(cls, data: Any) -> Any:
        if not isinstance(data, Mapping) or "locations" in data:
            return data
        if "policy_type" not in data or "property" not in data:
            return data
        extra = set(data.keys()) - _V1_HOME_KEYS
        if extra:
            raise ValueError(f"Unexpected fields in Home v1 contract: {', '.join(sorted(extra))}.")
        sv = data.get("schema_version")
        if sv is not None and (isinstance(sv, bool) or sv != 1):
            raise ValueError("Single-location Home contracts must have schema_version 1.")
        return {
            "schema_version": 2,
            "locations": [
                {
                    "location_id": "location-1",
                    "policy_type": data["policy_type"],
                    "property": data["property"],
                    "coverages": data.get("coverages", []),
                    "mortgages": data.get("mortgages", []),
                }
            ],
        }


_HOME_PROPERTY_KEYS: dict[str, str | None] = {
    "dwelling": "dwelling_limit",
    "detached_structures": "detached_structures",
    "contents": "contents_limit",
    "additional_living": "additional_living",
    "liability": "liability_limit",
    "improvements": "improvements_limit",
    "loss_assessment": "loss_assessment",
    "contingent_liability": None,
    "unit_owners_protection": None,
}


def _normalize_and_validate_home_location(location: dict[str, Any]) -> None:
    policy_type = location["policy_type"]
    rows: list[dict[str, Any]] = location.get("coverages") or []
    location["coverages"] = rows

    aliases: dict[str, str] = {
        item["key"].lower(): item.get("source_code", item["key"])
        for item in COVERAGES
        if item.get("source_code")
    }
    for item in ENDORSEMENTS:
        aliases[item["code"].lower()] = item.get("source_code", item["code"].lower())
    for row in rows:
        row["code"] = aliases.get(row["code"].lower(), row["code"])

    codes = [row["code"] for row in rows]
    if len(codes) != len(set(codes)):
        raise DomainValidationError(
            {"coverages": ["Coverage codes must be unique within the location."]}
        )

    applicable: dict[str, Any] = {}
    for item in COVERAGES:
        applicable[item.get("source_code", item["key"])] = item["applies_to"]
        applicable[item["key"]] = item["applies_to"]
    for item in ENDORSEMENTS:
        applicable[item.get("source_code", item["code"].lower())] = item["applies_to"]
        applicable[item["code"].lower()] = item["applies_to"]

    invalid = [
        row["code"]
        for row in rows
        if not row["code"].startswith("other:")
        and row["code"] in applicable
        and policy_type not in applicable[row["code"]]
    ]
    unknown = [
        row["code"]
        for row in rows
        if not row["code"].startswith("other:") and row["code"] not in applicable
    ]
    if invalid or unknown:
        errors: list[str] = []
        if invalid:
            errors.append(
                "These coverages do not apply to the selected policy type: "
                + ", ".join(invalid)
                + "."
            )
        if unknown:
            errors.append(
                "Unclassified source coverages must use an other: code: "
                + ", ".join(unknown)
                + "."
            )
        raise DomainValidationError({"coverages": errors})

    property_data = location["property"]
    rows_by_code = {row["code"]: row for row in rows}
    provided_codes = set(rows_by_code.keys())
    for item in COVERAGES:
        code = item.get("source_code", item["key"])
        property_key = _HOME_PROPERTY_KEYS.get(code)
        if policy_type not in item["applies_to"]:
            if property_key:
                property_data[property_key] = None
            elif code == "unit_owners_protection":
                property_data["unit_owners_protection"] = None
            continue
        row = rows_by_code.get(code)
        if item.get("required"):
            is_rental_property = property_data.get("occupancy_type") == "rental_property"
            default_label = (
                "Rental Income"
                if code == "additional_living" and is_rental_property
                else item["label"]
            )
            if row is None:
                row = {
                    "code": code,
                    "label": default_label,
                    "status": "included",
                    "limit_amount": property_data.get(property_key) if property_key else None,
                    "deductible": None,
                    "premium": None,
                    "source_pages": [],
                    "notes": None,
                }
                rows.append(row)
                rows_by_code[code] = row
            else:
                row["status"] = "included"
        if row is not None and property_key:
            if code in provided_codes:
                property_data[property_key] = (
                    row["limit_amount"] if row["status"] == "included" else None
                )
            elif property_data.get(property_key) is None:
                property_data[property_key] = row["limit_amount"]
    if policy_type == "condo":
        uop_row = rows_by_code.get("unit_owners_protection")
        if uop_row is not None:
            if uop_row["status"] == "included":
                property_data["unit_owners_protection"] = True
            elif uop_row["status"] == "unavailable":
                property_data["unit_owners_protection"] = False


class PolicyRewriteHomeAssetCorrectionContractInputModel(PolicyRewriteHomeContractInputModel):
    """Lenient Home contract schema for admin asset corrections (0 locations allowed)."""

    locations: list[RewriteHomeLocationInputModel] = Field(default_factory=list, max_length=50)


def validate_home_contract_input(payload: Any) -> dict[str, Any]:
    """Validate and normalize a Policy Rewrite Home contract (v1 or v2)."""
    model = validate_payload(PolicyRewriteHomeContractInputModel, payload)
    return _finalize_home_contract(model.model_dump())


def validate_home_asset_correction_input(payload: Any) -> dict[str, Any]:
    """Validate and normalize a Policy Rewrite Home contract during admin asset correction."""
    model = validate_payload(PolicyRewriteHomeAssetCorrectionContractInputModel, payload)
    return _finalize_home_contract(model.model_dump())


def _finalize_home_contract(result: dict[str, Any]) -> dict[str, Any]:
    locations: list[dict[str, Any]] = result["locations"]
    ids = [loc["location_id"] for loc in locations]
    if len(ids) != len(set(ids)):
        raise DomainValidationError(
            {"locations": ["Location IDs must be unique within the contract."]}
        )
    for index, location in enumerate(locations):
        try:
            _normalize_and_validate_home_location(location)
        except DomainValidationError as exc:
            raise DomainValidationError({"locations": {index: exc.details}}) from exc
    return result
