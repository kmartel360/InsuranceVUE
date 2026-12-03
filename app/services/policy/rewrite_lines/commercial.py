"""Coded commercial core, independent of builder-form contracts."""

from __future__ import annotations

import re
import types
from collections.abc import Mapping
from copy import deepcopy
from datetime import date
from decimal import Decimal
from typing import Annotated, Any, Literal, Union, get_args, get_origin

from pydantic import BaseModel, Field, StrictInt, StrictStr, field_validator, model_validator

import models
from app.extensions import db
from app.schemas.coverage_builder_rewrite_definitions import StrictSchemaVersionOne
from app.schemas.policy_rewrite_contracts import FiniteFloat, StrictIsoDate
from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError
from app.validation import DomainValidationError, StrictModel, validate_payload
from .base import ANNUAL_OR_CUSTOM, LineAdapter, register

_APPLICANT_SINCE_RE = re.compile(r"^[0-9]{4}-(0[1-9]|1[0-2])$")
_UNSET: Any = object()
_DANGEROUS_URI_SCHEME_RE = re.compile(r"^\s*(?:javascript|data|vbscript)\s*:", re.I)

NonNegativeFloat = Annotated[FiniteFloat, Field(ge=0, le=9_999_999_999.99)]
LocationText = Annotated[StrictStr, Field(max_length=5000)]

MultiPerilKey = Literal[
    "contractors_equipment",
    "equipment_replacement_cost",
    "rented_borrowed_equipment",
    "rental_charge_reimbursement",
    "contractors_loss_of_income",
    "permission_to_rent",
    "tool_floater",
    "tools_up_to_1000",
    "tools_over_1000",
    "tools_replacement_cost",
    "installation_floater",
    "project_site",
    "transit",
    "other_location",
]
CrimeKey = Literal[
    "comprehensive_3d",
    "employee_dishonesty",
    "form_a",
    "form_b",
    "third_party_extension",
    "inside_premises",
    "outside_premises",
    "money_orders_counterfeit",
    "depositors_forgery",
    "social_engineering",
]
AutoInsuranceOptionKey = Literal[
    "described_automobiles",
    "all_owned_automobiles",
    "leased_automobiles",
]
AutoInsuranceCoverageKey = Literal[
    "combined_liability",
    "bodily_injury_per_person",
    "bodily_injury_per_accident",
    "property_damage",
]
ExcessCoverageKey = Literal["each_occurrence", "aggregate"]
LiabilityOptionKey = Literal[
    "products_completed_operations",
    "employers_liability",
    "cross_liability",
    "waiver_of_subrogation",
    "tenants_legal_liability",
    "pollution_extension",
    "non_owned_automobiles",
    "hired_automobiles",
    "notice_30_days",
    "notice_60_days",
    "hold_harmless",
    "waiver_in_favour",
    "employers_bodily_injury",
    "voluntary_compensation",
    "employee_benefits_eo",
    "crane_hoist",
    "removal_of_xcu",
    "rip_and_tear",
    "broad_form_completed_operations",
    "limited_pollution_liability",
    "cyber_privacy_breach",
    "legal_advice",
    "legal_expense",
]
LiabilityCoverageKey = Literal[
    "general_aggregate",
    "each_occurrence",
    "products_completed_operations",
    "personal_injury",
    "personal_advertising_injury",
    "medical_payments",
    "tenants_legal_liability",
    "pollution_extension",
    "non_owned_automobiles",
    "hired_automobiles",
    "contractors_pollution_liability",
    "umbrella_liability",
]
LocationCoverageKey = Literal[
    "broad_form",
    "named_perils",
    "building",
    "contents",
    "equipment",
    "tenants_improvements",
    "stock",
    "customers_goods",
    "actual_cash_value",
    "replacement_cost",
    "delete_same_site_clause",
    "sewer_backup",
    "flood",
    "earthquake",
    "blanket_coverage",
    "stated_amount",
    "bylaws",
    "extension_endorsement",
    "condo_unit_owners",
    "condo_contingent_unit",
    "condo_loss_assessments",
    "condo_betterments",
    "electronic_data_processing",
    "off_premises_laptops",
    "sign_floater",
]
HighHazardKey = Literal[
    "airport",
    "alarm_systems",
    "asbestos",
    "blasting",
    "bridge_dam",
    "caisson",
    "cranes",
    "demolition",
    "dock_wharf",
    "excavation",
    "explosives",
    "fire_restoration",
    "gas_oil_field",
    "hot_tarring",
    "land_clearing",
    "mould",
    "pesticides",
    "pile_driving",
    "moving_structures",
    "shoring",
    "snow_removal",
    "sprinkler_systems",
    "tunnelling",
    "underpinning",
    "welding",
]


class BrokerDeclarationModel(StrictModel):
    applicant_since: StrictStr | None = None
    new_business_to_office: bool | None = None
    recommend_risk: bool | None = None

    @field_validator("applicant_since")
    @classmethod
    def _validate_applicant_since(cls, value: str | None) -> str | None:
        if value is not None and not _APPLICANT_SINCE_RE.fullmatch(value):
            raise ValueError("String does not match expected pattern.")
        return value


class CommercialAddressModel(StrictModel):
    address1: StrictStr | None = Field(default=None, max_length=256)
    address2: StrictStr | None = Field(default=None, max_length=256)
    city: StrictStr | None = Field(default=None, max_length=128)
    province: StrictStr | None = Field(default=None, max_length=64)
    postal_code: StrictStr | None = Field(default=None, max_length=32)


class CreditConsentModel(StrictModel):
    received: bool = False
    first_name: StrictStr | None = Field(default=None, max_length=128)
    middle_name: StrictStr | None = Field(default=None, max_length=128)
    last_name: StrictStr | None = Field(default=None, max_length=128)
    date_of_birth: StrictIsoDate | None = None
    phone: StrictStr | None = Field(default=None, max_length=64)
    home_address: CommercialAddressModel = Field(default_factory=CommercialAddressModel)
    prior_address: LocationText | None = None


class WebsiteModel(StrictModel):
    address: StrictStr | None = Field(default=None, max_length=2048)
    reviewed: bool | None = None

    @field_validator("address")
    @classmethod
    def _validate_address(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
            raise ValueError("Website address contains invalid control characters.")
        if _DANGEROUS_URI_SCHEME_RE.match(value):
            raise ValueError("Website address uses an unsupported URI scheme.")
        return value


class ExperienceModel(StrictModel):
    related_experience: LocationText | None = None
    time_under_insured_name: LocationText | None = None
    operated_under_different_name: bool | None = None
    different_name_details: LocationText | None = None


class PolicyHistoryRowModel(StrictModel):
    id: StrictStr = Field(min_length=1, max_length=128)
    policy_type: StrictStr | None = Field(default=None, max_length=256)
    broker: StrictStr | None = Field(default=None, max_length=256)
    insurer: StrictStr | None = Field(default=None, max_length=256)
    expiry_date: StrictIsoDate | None = None


class CurrentPolicyRowModel(PolicyHistoryRowModel):
    expiring_premium: NonNegativeFloat | None = None
    target_premium: NonNegativeFloat | None = None
    renewal_offered: bool | None = None


class OtherPolicyRowModel(PolicyHistoryRowModel):
    marketing: bool | None = None


class LossPayeeRowModel(StrictModel):
    id: StrictStr = Field(min_length=1, max_length=128)
    name_address: LocationText | None = None
    interest: StrictStr | None = Field(default=None, max_length=256)


class ClaimRowModel(StrictModel):
    id: StrictStr = Field(min_length=1, max_length=128)
    loss_date: StrictIsoDate | None = None
    loss_type: StrictStr | None = Field(default=None, max_length=256)
    description: LocationText | None = None
    amount_paid: NonNegativeFloat | None = None
    status: Literal["open", "closed"] | None = None
    reserve: NonNegativeFloat | None = None


def _check_unique_row_ids(rows: list[Any]) -> list[Any]:
    ids = [row.id for row in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("Each row must have a unique ID.")
    return rows


class CurrentPoliciesModel(StrictModel):
    rows: list[CurrentPolicyRowModel] = Field(default_factory=list, max_length=200)
    new_venture: bool = False
    currently_without_insurance: bool = False
    other_explanation: bool = False
    other_explanation_details: LocationText | None = None

    @field_validator("rows")
    @classmethod
    def _unique_rows(cls, value: list[CurrentPolicyRowModel]) -> list[CurrentPolicyRowModel]:
        return _check_unique_row_ids(value)

    @model_validator(mode="after")
    def _validate(self) -> CurrentPoliciesModel:
        if sum(
            bool(val)
            for val in (
                self.new_venture,
                self.currently_without_insurance,
                self.other_explanation,
            )
        ) > 1:
            raise ValueError("Select only one current insurance situation.")
        return self


class OtherPoliciesModel(StrictModel):
    rows: list[OtherPolicyRowModel] = Field(default_factory=list, max_length=200)

    @field_validator("rows")
    @classmethod
    def _unique_rows(cls, value: list[OtherPolicyRowModel]) -> list[OtherPolicyRowModel]:
        return _check_unique_row_ids(value)


class LossPayeesModel(StrictModel):
    rows: list[LossPayeeRowModel] = Field(default_factory=list, max_length=200)

    @field_validator("rows")
    @classmethod
    def _unique_rows(cls, value: list[LossPayeeRowModel]) -> list[LossPayeeRowModel]:
        return _check_unique_row_ids(value)


class LeaseAgreementsModel(StrictModel):
    is_tenant: bool | None = None
    lease_reviewed: bool | None = None


class AdditionalInsuredRowModel(StrictModel):
    id: StrictStr = Field(min_length=1, max_length=128)
    name_address: LocationText | None = None
    with_respect_to: StrictStr | None = Field(default=None, max_length=256)


class AdditionalInsuredsModel(StrictModel):
    rows: list[AdditionalInsuredRowModel] = Field(default_factory=list, max_length=200)

    @field_validator("rows")
    @classmethod
    def _unique_rows(cls, value: list[AdditionalInsuredRowModel]) -> list[AdditionalInsuredRowModel]:
        return _check_unique_row_ids(value)


class CommercialInsuranceHistoryModel(StrictModel):
    cancelled_declined_or_refused: bool | None = None
    explanation: LocationText | None = None


class ClaimsInformationModel(StrictModel):
    rows: list[ClaimRowModel] = Field(default_factory=list, max_length=200)
    new_venture: bool = False
    no_losses: bool = False
    additional_notes: LocationText | None = None

    @field_validator("rows")
    @classmethod
    def _unique_rows(cls, value: list[ClaimRowModel]) -> list[ClaimRowModel]:
        return _check_unique_row_ids(value)


class CustomerInformationModel(StrictModel):
    website: WebsiteModel = Field(default_factory=WebsiteModel)
    experience: ExperienceModel = Field(default_factory=ExperienceModel)
    current_policies: CurrentPoliciesModel = Field(default_factory=CurrentPoliciesModel)
    other_policies: OtherPoliciesModel = Field(default_factory=OtherPoliciesModel)
    insurance_history: CommercialInsuranceHistoryModel = Field(
        default_factory=CommercialInsuranceHistoryModel
    )
    claims: ClaimsInformationModel = Field(default_factory=ClaimsInformationModel)
    lease_agreements: LeaseAgreementsModel = Field(default_factory=LeaseAgreementsModel)
    mortgagees: LossPayeesModel = Field(default_factory=LossPayeesModel)
    loss_payees: LossPayeesModel = Field(default_factory=LossPayeesModel)
    additional_insureds: AdditionalInsuredsModel = Field(default_factory=AdditionalInsuredsModel)


class CommercialAmountCoverageModel(StrictModel):
    included: bool = _UNSET
    deductible: NonNegativeFloat | None = _UNSET
    limit: NonNegativeFloat | None = _UNSET

    @model_validator(mode="before")
    @classmethod
    def _reject_null_included(cls, data: Any) -> Any:
        if isinstance(data, Mapping) and "included" in data and data["included"] is None:
            raise ValueError("included may not be null.")
        return data

    @model_validator(mode="after")
    def _validate_deductible_le_limit(self) -> CommercialAmountCoverageModel:
        if (
            self.included is not False
            and self.deductible is not _UNSET
            and self.deductible is not None
            and self.limit is not _UNSET
            and self.limit is not None
            and self.deductible > self.limit
        ):
            raise ValueError("Deductible cannot exceed the coverage limit.")
        return self

    def to_dict(self) -> dict[str, Any]:
        return {
            key: getattr(self, key)
            for key in self.model_fields_set
            if getattr(self, key) is not _UNSET
        }


class CommercialInterruptionExtensionModel(StrictModel):
    included: bool = False
    limit: NonNegativeFloat | None = None


class CommercialProfitFormModel(StrictModel):
    indemnity_months: StrictInt | None = None
    ordinary_payroll: bool = False
    payroll_days: StrictInt | None = None
    off_premises: CommercialInterruptionExtensionModel = Field(
        default_factory=CommercialInterruptionExtensionModel
    )
    recipient_properties: CommercialInterruptionExtensionModel = Field(
        default_factory=CommercialInterruptionExtensionModel
    )
    contributing_properties: CommercialInterruptionExtensionModel = Field(
        default_factory=CommercialInterruptionExtensionModel
    )

    @field_validator("indemnity_months")
    @classmethod
    def _validate_indemnity_months(cls, value: int | None) -> int | None:
        if value is not None and value not in (12, 18, 24):
            raise ValueError("Must be one of: 12, 18, 24.")
        return value

    @field_validator("payroll_days")
    @classmethod
    def _validate_payroll_days(cls, value: int | None) -> int | None:
        if value is not None and value not in (90, 180):
            raise ValueError("Must be one of: 90, 180.")
        return value


class CommercialSpecifiedProfitFormModel(CommercialProfitFormModel):
    limit: NonNegativeFloat | None = None
    payroll_90_limit: NonNegativeFloat | None = None
    payroll_180_limit: NonNegativeFloat | None = None


class CommercialOtherInterruptionModel(CommercialInterruptionExtensionModel):
    description: LocationText | None = None
    co_insurance: StrictStr | None = Field(default=None, max_length=128)


class CommercialBusinessInterruptionModel(StrictModel):
    basis: Literal["actual_loss_sustained", "specified_limit"] | None = None
    actual_loss_sustained: CommercialProfitFormModel = Field(
        default_factory=CommercialProfitFormModel
    )
    specified_limit: CommercialSpecifiedProfitFormModel = Field(
        default_factory=CommercialSpecifiedProfitFormModel
    )
    gross_rent: CommercialInterruptionExtensionModel = Field(
        default_factory=CommercialInterruptionExtensionModel
    )
    extra_expense: CommercialInterruptionExtensionModel = Field(
        default_factory=CommercialInterruptionExtensionModel
    )
    other: CommercialOtherInterruptionModel = Field(
        default_factory=CommercialOtherInterruptionModel
    )


class CommercialEquipmentBreakdownModel(StrictModel):
    included: bool = False
    deductible: NonNegativeFloat | None = None
    limit: NonNegativeFloat | None = None
    production_machinery: bool = False
    consequential_loss: bool = False
    spoilage_limit: NonNegativeFloat | None = None
    temperature_rise_alarms: bool | None = None
    alarms_monitored: bool | None = None
    backup_power: bool | None = None
    business_interruption_follows_forms: bool = False


class CommercialScheduledItemModel(StrictModel):
    id: StrictStr = Field(min_length=1, max_length=128)
    year: StrictStr | None = Field(default=None, max_length=16)
    description: LocationText | None = None
    serial_number: StrictStr | None = Field(default=None, max_length=128)
    limit: NonNegativeFloat | None = None


class NonLocationCoveragesModel(StrictModel):
    business_interruption: CommercialBusinessInterruptionModel = _UNSET
    equipment_breakdown: CommercialEquipmentBreakdownModel = _UNSET
    multi_peril: dict[MultiPerilKey, CommercialAmountCoverageModel] = Field(default_factory=dict)
    crime: dict[CrimeKey, CommercialAmountCoverageModel] = Field(default_factory=dict)
    equipment_schedule: list[CommercialScheduledItemModel] = Field(
        default_factory=list, max_length=200
    )
    tool_schedule: list[CommercialScheduledItemModel] = Field(
        default_factory=list, max_length=200
    )

    @field_validator("equipment_schedule", "tool_schedule")
    @classmethod
    def _unique_schedule_rows(
        cls, value: list[CommercialScheduledItemModel]
    ) -> list[CommercialScheduledItemModel]:
        return _check_unique_row_ids(value)

    @model_validator(mode="before")
    @classmethod
    def _reject_null_optional_nested(cls, data: Any) -> Any:
        if isinstance(data, Mapping):
            for key in ("business_interruption", "equipment_breakdown"):
                if key in data and data[key] is None:
                    raise ValueError(f"{key} may not be null.")
        return data

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "multi_peril": {k: v.to_dict() for k, v in self.multi_peril.items()},
            "crime": {k: v.to_dict() for k, v in self.crime.items()},
        }
        if (
            "business_interruption" in self.model_fields_set
            and self.business_interruption is not _UNSET
        ):
            out["business_interruption"] = self.business_interruption.model_dump(mode="json")
        if (
            "equipment_breakdown" in self.model_fields_set
            and self.equipment_breakdown is not _UNSET
        ):
            out["equipment_breakdown"] = self.equipment_breakdown.model_dump(mode="json")
        if "equipment_schedule" in self.model_fields_set or self.equipment_schedule:
            out["equipment_schedule"] = [
                row.model_dump(mode="json") for row in self.equipment_schedule
            ]
        if "tool_schedule" in self.model_fields_set or self.tool_schedule:
            out["tool_schedule"] = [row.model_dump(mode="json") for row in self.tool_schedule]
        return out


class CommercialOtherLiabilityPolicyModel(StrictModel):
    included: bool = False
    insurer: StrictStr | None = Field(default=None, max_length=256)
    policy_number: StrictStr | None = Field(default=None, max_length=128)
    effective_date: StrictIsoDate | None = None
    expiry_date: StrictIsoDate | None = None

    @model_validator(mode="after")
    def _validate_dates(self) -> CommercialOtherLiabilityPolicyModel:
        if (
            self.effective_date is not None
            and self.expiry_date is not None
            and self.expiry_date <= self.effective_date
        ):
            raise ValueError("Expiry date must be after the effective date.")
        return self


class CommercialAutoInsuranceModel(CommercialOtherLiabilityPolicyModel):
    options: dict[AutoInsuranceOptionKey, bool] = Field(default_factory=dict)
    coverages: dict[AutoInsuranceCoverageKey, CommercialAmountCoverageModel] = Field(
        default_factory=dict
    )

    def to_dict(self) -> dict[str, Any]:
        out = self.model_dump(mode="json", exclude={"coverages"})
        out["coverages"] = {k: v.to_dict() for k, v in self.coverages.items()}
        return out


class CommercialExcessInsuranceModel(CommercialOtherLiabilityPolicyModel):
    coverages: dict[ExcessCoverageKey, CommercialAmountCoverageModel] = Field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        out = self.model_dump(mode="json", exclude={"coverages"})
        out["coverages"] = {k: v.to_dict() for k, v in self.coverages.items()}
        return out


class CommercialLiabilityModel(StrictModel):
    auto_insurance: CommercialAutoInsuranceModel = Field(
        default_factory=CommercialAutoInsuranceModel
    )
    excess_insurance: CommercialExcessInsuranceModel = Field(
        default_factory=CommercialExcessInsuranceModel
    )
    description_of_operations: LocationText | None = None
    commercial_liability_type: list[Literal["claims_made", "occurrence"]] = Field(
        default_factory=list, max_length=2
    )
    deductible_basis: Literal["property_damage_only", "combined_pd_bi"] | None = None
    tenants_legal_liability_sqft: LocationText | None = None
    hold_harmless_in_favour_of: LocationText | None = None
    waiver_in_favour_of: LocationText | None = None
    options: dict[LiabilityOptionKey, bool] = Field(default_factory=dict)
    coverages: dict[LiabilityCoverageKey, CommercialAmountCoverageModel] = Field(
        default_factory=dict
    )
    crane_jobs_per_year: StrictStr | None = Field(default=None, max_length=256)
    crane_max_limit: StrictStr | None = Field(default=None, max_length=256)
    crane_average_amount: StrictStr | None = Field(default=None, max_length=256)
    crane_required_limit: StrictStr | None = Field(default=None, max_length=256)
    umbrella_cgl_noa_limit: NonNegativeFloat | None = None
    umbrella_owned_auto_tpl_limit: NonNegativeFloat | None = None
    umbrella_other_policies: LocationText | None = None

    @field_validator("commercial_liability_type")
    @classmethod
    def _unique_types(cls, value: list[Literal["claims_made", "occurrence"]]) -> list[Literal["claims_made", "occurrence"]]:
        if len(value) != len(set(value)):
            raise ValueError("Selections must be unique.")
        return value

    def to_dict(self) -> dict[str, Any]:
        out = self.model_dump(
            mode="json",
            exclude={"auto_insurance", "excess_insurance", "coverages"},
        )
        out["auto_insurance"] = self.auto_insurance.to_dict()
        out["excess_insurance"] = self.excess_insurance.to_dict()
        out["coverages"] = {k: v.to_dict() for k, v in self.coverages.items()}
        return out


class CommercialLocationInformationModel(StrictModel):
    broker_visited: bool | None = None
    visit_areas: list[Literal["inside", "outside"]] = Field(default_factory=list, max_length=2)
    visit_date: StrictIsoDate | None = None
    broker_assessment: Literal[
        "excellent", "very_good", "good", "average", "fair", "poor"
    ] | None = None
    operational_on_effective_date: bool | None = None
    not_operational_explanation: LocationText | None = None
    stories: LocationText | None = None
    year_built: LocationText | None = None
    total_building_square_feet: LocationText | None = None
    exterior_walls: LocationText | None = None
    floors: LocationText | None = None
    basement: LocationText | None = None
    roof_construction: LocationText | None = None
    roof_covering: LocationText | None = None
    updates_none_known: bool = False
    roof_update_year: LocationText | None = None
    roof_update_details: LocationText | None = None
    electrical_system: LocationText | None = None
    electrical_update_year: LocationText | None = None
    electrical_update_details: Literal["complete", "partial"] | None = None
    plumbing: LocationText | None = None
    plumbing_update_year: LocationText | None = None
    plumbing_update_details: Literal["complete", "partial"] | None = None
    primary_heating: LocationText | None = None
    heating_fuel: LocationText | None = None
    heating_update_year: LocationText | None = None
    heating_update_details: Literal["complete", "partial"] | None = None
    other_protection: LocationText | None = None
    hydrant_distance: LocationText | None = None
    fire_hall_distance: LocationText | None = None
    portable_extinguishers: bool | None = None
    extinguishing_agent: LocationText | None = None
    sprinkler_system: bool | None = None
    sprinkler_coverage_percent: LocationText | None = None
    sprinkler_design: LocationText | None = None
    fire_alarm_type: LocationText | None = None
    standpipe_hose: bool | None = None
    burglar_alarm_type: LocationText | None = None
    burglar_alarm_other: LocationText | None = None
    safe_type: LocationText | None = None
    safe_class_rating: LocationText | None = None
    insured_square_feet: LocationText | None = None
    occupied_as: LocationText | None = None
    annual_revenue: LocationText | None = None
    others_square_feet: LocationText | None = None
    other_occupants: LocationText | None = None
    building_vacant: bool | None = None
    vacant_square_feet: LocationText | None = None
    vacancy_reason: LocationText | None = None
    vacancy_duration: LocationText | None = None
    left_distance: LocationText | None = None
    left_occupancy: LocationText | None = None
    right_distance: LocationText | None = None
    right_occupancy: LocationText | None = None
    behind_distance: LocationText | None = None
    behind_occupancy: LocationText | None = None
    front_description: LocationText | None = None
    front_distance: LocationText | None = None
    front_occupancy: LocationText | None = None
    exposures_clear_all_directions: bool = False
    exposures_unknown: bool = False
    renovations_planned: bool | None = None
    renovation_start_date: StrictIsoDate | None = None
    renovation_completion_date: StrictIsoDate | None = None
    renovation_description: LocationText | None = None
    structural_work: bool | None = None
    structural_work_details: LocationText | None = None
    renovation_value: LocationText | None = None
    occupied_during_renovations: bool | None = None
    renovation_occupancy_explanation: LocationText | None = None
    renovation_performer: Literal["insured", "contractor"] | None = None
    insured_renovation_experience: LocationText | None = None
    contractor_cgl: bool | None = None

    @field_validator("visit_areas")
    @classmethod
    def _unique_visit_areas(
        cls, value: list[Literal["inside", "outside"]]
    ) -> list[Literal["inside", "outside"]]:
        if len(value) != len(set(value)):
            raise ValueError("Selections must be unique.")
        return value

    @model_validator(mode="after")
    def _validate_renovation_dates(self) -> CommercialLocationInformationModel:
        if (
            self.renovation_start_date is not None
            and self.renovation_completion_date is not None
            and self.renovation_completion_date < self.renovation_start_date
        ):
            raise ValueError("Renovation completion date cannot be earlier than start date.")
        return self


class CommercialLocationCoverageModel(CommercialAmountCoverageModel):
    co_insurance: StrictStr | None = Field(default=_UNSET, max_length=128)


class CommercialLocationCoveragesModel(StrictModel):
    coverages: dict[LocationCoverageKey, CommercialLocationCoverageModel] = Field(
        default_factory=dict
    )
    laptop_count: StrictInt | None = Field(default=None, ge=0, le=100_000)
    laptop_value: NonNegativeFloat | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "coverages": {k: v.to_dict() for k, v in self.coverages.items()},
            "laptop_count": self.laptop_count,
            "laptop_value": self.laptop_value,
        }


class CommercialLocationModel(StrictModel):
    location_id: StrictStr = Field(min_length=1, max_length=128)
    address: CommercialAddressModel = Field(default_factory=CommercialAddressModel)
    information: CommercialLocationInformationModel = Field(
        default_factory=CommercialLocationInformationModel
    )
    coverages: CommercialLocationCoveragesModel = Field(
        default_factory=CommercialLocationCoveragesModel
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "location_id": self.location_id,
            "address": self.address.model_dump(mode="json"),
            "information": self.information.model_dump(mode="json"),
            "coverages": self.coverages.to_dict(),
        }


class CommercialOperationRevenueModel(StrictModel):
    id: StrictStr = Field(min_length=1, max_length=128)
    description: LocationText | None = None
    estimated_gross_revenue: LocationText | None = None


class CommercialProfessionalLiabilityModel(StrictModel):
    covered_elsewhere: bool = False
    seeking_coverage: bool = False
    without_coverage: bool = False


class CommercialEmployeesModel(StrictModel):
    full_time: LocationText | None = None
    part_time: LocationText | None = None
    annual_payroll: LocationText | None = None
    wsib_covered: bool | None = None
    wsib_not_covered_details: LocationText | None = None


YesNoChoiceList = Annotated[list[Literal["yes", "no"]], Field(max_length=1)]


class CommercialOperationsModel(StrictModel):
    description: LocationText | None = None
    other_business_operations: bool | None = None
    other_business_details: LocationText | None = None
    revenue_rows: list[CommercialOperationRevenueModel] = Field(
        default_factory=lambda: [CommercialOperationRevenueModel(id="initial-operation")],
        min_length=1,
        max_length=10,
    )
    subcontractors_hired: YesNoChoiceList = Field(default_factory=list)
    subcontractor_annual_gross_revenue: LocationText | None = None
    subcontractor_insurance_required: YesNoChoiceList = Field(default_factory=list)
    subcontractor_minimum_limit: LocationText | None = None
    subcontractor_work: LocationText | None = None
    employees: CommercialEmployeesModel = Field(default_factory=CommercialEmployeesModel)
    high_hazards: dict[HighHazardKey, bool] = Field(default_factory=dict)
    hazards_by_others: YesNoChoiceList = Field(default_factory=list)
    hazards_by_others_details: LocationText | None = None
    registered_designer: bool | None = None
    registered_code_agent: bool | None = None
    xcu_exposure: bool | None = None
    xcu_details: LocationText | None = None
    usa_operations: bool | None = None
    usa_details: LocationText | None = None
    usa_revenue_percent: LocationText | None = None
    foreign_operations: LocationText | None = None
    foreign_details: LocationText | None = None
    foreign_revenue_percent: LocationText | None = None
    professional_liability: CommercialProfessionalLiabilityModel = Field(
        default_factory=CommercialProfessionalLiabilityModel
    )
    annual_gross_revenue: LocationText | None = None
    canada_revenue: LocationText | None = None
    usa_revenue: LocationText | None = None
    foreign_revenue: LocationText | None = None

    @field_validator("revenue_rows")
    @classmethod
    def _unique_revenue_rows(
        cls, value: list[CommercialOperationRevenueModel]
    ) -> list[CommercialOperationRevenueModel]:
        ids = [row.id for row in value]
        if len(ids) != len(set(ids)):
            raise ValueError("Each row must have a unique ID.")
        return value

    @field_validator("subcontractors_hired", "subcontractor_insurance_required", "hazards_by_others")
    @classmethod
    def _unique_yes_no(cls, value: list[Literal["yes", "no"]]) -> list[Literal["yes", "no"]]:
        if len(value) != len(set(value)):
            raise ValueError("Each choice can only be selected once.")
        return value


class CommercialContractModel(StrictModel):
    commercial_schema_version: StrictSchemaVersionOne
    broker_declaration: BrokerDeclarationModel = Field(default_factory=BrokerDeclarationModel)
    credit_consent: CreditConsentModel = Field(default_factory=CreditConsentModel)
    postal_address: CommercialAddressModel = Field(default_factory=CommercialAddressModel)
    customer_information: CustomerInformationModel = Field(
        default_factory=CustomerInformationModel
    )
    operations: CommercialOperationsModel = Field(default_factory=CommercialOperationsModel)
    non_location_coverages: NonLocationCoveragesModel = Field(
        default_factory=NonLocationCoveragesModel
    )
    liability: CommercialLiabilityModel = Field(default_factory=CommercialLiabilityModel)
    locations: list[CommercialLocationModel] = Field(default_factory=list, max_length=100)

    @field_validator("locations")
    @classmethod
    def _unique_location_ids(
        cls, value: list[CommercialLocationModel]
    ) -> list[CommercialLocationModel]:
        ids = [loc.location_id for loc in value]
        if len(ids) != len(set(ids)):
            raise ValueError("Each location must have a unique ID.")
        return value

    def to_dict(self) -> dict[str, Any]:
        return {
            "commercial_schema_version": self.commercial_schema_version,
            "broker_declaration": self.broker_declaration.model_dump(mode="json"),
            "credit_consent": self.credit_consent.model_dump(mode="json"),
            "postal_address": self.postal_address.model_dump(mode="json"),
            "customer_information": self.customer_information.model_dump(mode="json"),
            "operations": self.operations.model_dump(mode="json"),
            "non_location_coverages": self.non_location_coverages.to_dict(),
            "liability": self.liability.to_dict(),
            "locations": [loc.to_dict() for loc in self.locations],
        }


def broker_information(branch_id, writing_user_id, *, session=None):
    active_session = session or db.session
    branch = active_session.get(models.Branch, branch_id) if branch_id else None
    user = active_session.get(models.User, writing_user_id) if writing_user_id else None
    profile = user.personal_info if user else None
    return {
        "branch_name": branch.name if branch else None,
        "broker_name": (profile.full_name or None) if profile else None,
        "broker_phone": profile.phone if profile else None,
        "broker_email": user.email if user else None,
    }


def _load(contract):
    try:
        return validate_payload(CommercialContractModel, contract or {}).to_dict()
    except DomainValidationError as error:
        raise PolicyRewriteQuoteError(f"Invalid commercial contract: {error.details}", 422) from error


def _bind_line(line, contract):
    if line.business_segment != "commercial" or line.coverage_type in ("auto", "home", "garage_auto"):
        raise PolicyRewriteQuoteError("Select a commercial line of business for this contract.", 422)
    return contract


def _snapshot(account, contract):
    result = deepcopy(contract)
    result["postal_address"] = {
        key: getattr(account, key)
        for key in ("address1", "address2", "city", "province", "postal_code")
    }
    return result


def _prepare_change(
    account,
    named_insureds,
    baseline_contract,
    source_contract,
    contract_data,
    *,
    line=None,
):
    result = _load(contract_data)
    if line is not None:
        _bind_line(line, result)
    # Preserve the issued policy's historical postal_address across mid-term changes.
    for candidate in (source_contract, baseline_contract):
        if isinstance(candidate, dict) and isinstance(candidate.get("postal_address"), dict):
            result["postal_address"] = deepcopy(candidate["postal_address"])
            return result
    return _snapshot(account, result)


def _contract_warnings(contract):
    """Non-blocking Ontario commercial underwriting advisories (preserves comparative quoting)."""
    warnings = []
    if not isinstance(contract, dict):
        return warnings

    cust = contract.get("customer_information") or {}
    claims = cust.get("claims") or {}
    if claims.get("no_losses") and (claims.get("rows") or []):
        warnings.append("Claims section marks 'No losses' while claim history rows are recorded.")

    nlc = contract.get("non_location_coverages") or {}
    crime = nlc.get("crime") or {}
    if (crime.get("form_a") or {}).get("included") and (crime.get("form_b") or {}).get("included"):
        warnings.append("Crime coverage selects both Form A and Form B simultaneously.")

    liab = contract.get("liability") or {}
    liab_types = liab.get("commercial_liability_type") or []
    if "claims_made" in liab_types and "occurrence" in liab_types:
        warnings.append("Liability selects both Claims-Made and Occurrence forms simultaneously.")
    liab_opts = liab.get("options") or {}
    if liab_opts.get("notice_30_days") and liab_opts.get("notice_60_days"):
        warnings.append("Liability selects both 30 Days and 60 Days Notice of Cancellation.")

    ops = contract.get("operations") or {}
    prof = ops.get("professional_liability") or {}
    if prof.get("covered_elsewhere") and prof.get("without_coverage"):
        warnings.append("Professional Liability selects both 'Covered elsewhere' and 'Without coverage'.")

    for idx, loc in enumerate(contract.get("locations") or [], start=1):
        prefix = f"Location {idx}"
        info = loc.get("information") or {}
        if info.get("exposures_clear_all_directions") and info.get("exposures_unknown"):
            warnings.append(f"{prefix}: Exposures marked both 'Clear all directions' and 'Unknown'.")
        covs = (loc.get("coverages") or {}).get("coverages") or {}
        if (covs.get("broad_form") or {}).get("included") and (covs.get("named_perils") or {}).get("included"):
            warnings.append(f"{prefix}: Selects both Broad Form and Named Perils simultaneously.")
        if (covs.get("actual_cash_value") or {}).get("included") and (covs.get("replacement_cost") or {}).get("included"):
            warnings.append(f"{prefix}: Selects both Actual Cash Value and Replacement Cost simultaneously.")
    return warnings


def _unwrap_type(annotation: Any) -> Any:
    current = annotation
    while True:
        origin = get_origin(current)
        if origin is Annotated:
            current = get_args(current)[0]
            continue
        if origin in (Union, types.UnionType):
            non_none = [arg for arg in get_args(current) if arg is not type(None)]
            if len(non_none) == 1:
                current = non_none[0]
                continue
        return current


def _is_model(candidate: Any) -> bool:
    return isinstance(candidate, type) and issubclass(candidate, BaseModel)


def _document_shape(contract):
    definitions: dict[str, dict[str, str]] = {}

    def visit(annotation: Any, value: Any, path: str, key: str) -> Any:
        unwrapped = _unwrap_type(annotation)
        origin = get_origin(unwrapped)

        if _is_model(unwrapped):
            if value is not None and not isinstance(value, dict):
                raise PolicyRewriteQuoteError("The saved commercial document source is invalid.", 409)
            source = value if isinstance(value, dict) else {}
            return {
                name: visit(child.annotation, source.get(name), f"{path}.{name}", name)
                for name, child in unwrapped.model_fields.items()
            }
        if origin is dict:
            if value is not None and not isinstance(value, dict):
                raise PolicyRewriteQuoteError("The saved commercial document source is invalid.", 409)
            args = get_args(unwrapped)
            key_ann = _unwrap_type(args[0]) if len(args) >= 1 else Any
            val_ann = args[1] if len(args) >= 2 else Any
            choices = get_args(key_ann) if get_origin(key_ann) is Literal else ()
            source = value if isinstance(value, dict) else {}
            return {name: visit(val_ann, source.get(name), f"{path}.{name}", name) for name in choices}
        label = key.replace("_", " ").title()
        if origin is list:
            if value is not None and not isinstance(value, list):
                raise PolicyRewriteQuoteError("The saved commercial document source is invalid.", 409)
            definitions[path] = {"path": path, "label": label, "type": "array"}
            args = get_args(unwrapped)
            inner = _unwrap_type(args[0]) if args else Any
            if _is_model(inner):
                visit(inner, None, f"{path}[]", key)
                return [visit(inner, item, f"{path}[]", key) for item in (value or [])]
            return deepcopy(value or [])
        kind = (
            "boolean" if unwrapped is bool
            else "date" if unwrapped is date
            else "currency" if unwrapped in (int, float, Decimal) and any(
                word in key for word in ("premium", "limit", "deductible", "amount", "reserve", "value")
            )
            else "number" if unwrapped in (int, float, Decimal)
            else "string"
        )
        definitions[path] = {"path": path, "label": label, "type": kind}
        return deepcopy(value)

    result = visit(CommercialContractModel, contract, "contract", "contract")
    consent = result["credit_consent"]
    if consent["received"] is not True:
        for key in ("first_name", "middle_name", "last_name", "date_of_birth", "phone", "prior_address"):
            consent[key] = None
        consent["home_address"] = {key: None for key in consent["home_address"]}
    consent["home_address_display"] = ", ".join(
        str(consent["home_address"][key]).strip()
        for key in ("address1", "address2", "city", "province", "postal_code")
        if consent["home_address"][key]
    ) or None
    result["postal_address"]["street_display"] = ", ".join(
        str(result["postal_address"][key]).strip()
        for key in ("address1", "address2")
        if result["postal_address"][key]
    ) or None
    def _clear_disabled_amount_map(mapping: dict[str, Any]) -> None:
        for row in mapping.values():
            if isinstance(row, dict) and row.get("included") is False:
                for field in ("deductible", "limit", "co_insurance"):
                    if field in row:
                        row[field] = None

    def _clear_profit_form(pf: dict[str, Any], *, full: bool = False) -> None:
        if full:
            for field in ("indemnity_months", "payroll_days", "limit", "payroll_90_limit", "payroll_180_limit"):
                if field in pf:
                    pf[field] = None
            pf["ordinary_payroll"] = False
            for ext_key in ("off_premises", "recipient_properties", "contributing_properties"):
                ext = pf.get(ext_key)
                if isinstance(ext, dict):
                    ext["included"] = False
                    ext["limit"] = None
            return
        if pf.get("ordinary_payroll") is False:
            for field in ("payroll_days", "payroll_90_limit", "payroll_180_limit"):
                if field in pf:
                    pf[field] = None
        for ext_key in ("off_premises", "recipient_properties", "contributing_properties"):
            ext = pf.get(ext_key)
            if isinstance(ext, dict) and ext.get("included") is False:
                ext["limit"] = None

    cust_info = result["customer_information"]
    if cust_info["experience"].get("operated_under_different_name") is False:
        cust_info["experience"]["different_name_details"] = None
    if cust_info["current_policies"].get("other_explanation") is False:
        cust_info["current_policies"]["other_explanation_details"] = None
    if cust_info["insurance_history"].get("cancelled_declined_or_refused") is False:
        cust_info["insurance_history"]["explanation"] = None
    if cust_info["lease_agreements"].get("is_tenant") is False:
        cust_info["lease_agreements"]["lease_reviewed"] = None
    for claim_row in cust_info["claims"].get("rows") or []:
        if isinstance(claim_row, dict) and claim_row.get("status") == "closed":
            claim_row["reserve"] = None

    nlc_doc = result["non_location_coverages"]
    _clear_disabled_amount_map(nlc_doc.get("multi_peril") or {})
    _clear_disabled_amount_map(nlc_doc.get("crime") or {})
    eb = nlc_doc.get("equipment_breakdown")
    if isinstance(eb, dict):
        if eb.get("included") is False:
            eb["deductible"] = None
            eb["limit"] = None
            eb["production_machinery"] = False
            eb["consequential_loss"] = False
            eb["spoilage_limit"] = None
            eb["temperature_rise_alarms"] = None
            eb["alarms_monitored"] = None
            eb["backup_power"] = None
            eb["business_interruption_follows_forms"] = False
        elif eb.get("consequential_loss") is False:
            eb["spoilage_limit"] = None
            eb["temperature_rise_alarms"] = None
            eb["alarms_monitored"] = None
            eb["backup_power"] = None
    bi = nlc_doc.get("business_interruption")
    if isinstance(bi, dict):
        basis = bi.get("basis")
        if basis == "actual_loss_sustained":
            _clear_profit_form(bi["actual_loss_sustained"], full=False)
            _clear_profit_form(bi["specified_limit"], full=True)
        elif basis == "specified_limit":
            _clear_profit_form(bi["actual_loss_sustained"], full=True)
            _clear_profit_form(bi["specified_limit"], full=False)
        else:
            _clear_profit_form(bi["actual_loss_sustained"], full=False)
            _clear_profit_form(bi["specified_limit"], full=False)
        for ext_key in ("gross_rent", "extra_expense", "other"):
            ext = bi.get(ext_key)
            if isinstance(ext, dict) and ext.get("included") is False:
                ext["limit"] = None
                if "description" in ext:
                    ext["description"] = None
                if "co_insurance" in ext:
                    ext["co_insurance"] = None

    for location in result["locations"]:
        addr = location["address"]
        addr["street_display"] = ", ".join(
            str(addr[key]).strip() for key in ("address1", "address2") if addr[key]
        ) or None
        info = location["information"]
        if info.get("visited") is False:
            info["visit_areas"] = []
        if info.get("operational") is True:
            info["not_operational_explanation"] = None
        if info.get("renovations_planned") is False:
            for field in (
                "renovation_start_date",
                "renovation_completion_date",
                "renovation_description",
                "structural_work",
                "structural_work_details",
                "renovation_value",
                "occupied_during_renovations",
                "renovation_occupancy_explanation",
                "renovation_performer",
                "insured_renovation_experience",
                "contractor_cgl",
            ):
                if field in info:
                    info[field] = None
        alarm_type = (info.get("burglar_alarm_type") or "").strip()
        alarm_other = (info.get("burglar_alarm_other") or "").strip()
        if alarm_type and not alarm_type.lower().startswith("other"):
            info["burglar_alarm_other"] = None
            info["burglar_alarm_display"] = alarm_type
        elif alarm_type and alarm_other:
            info["burglar_alarm_display"] = f"{alarm_type} — {alarm_other}"
        else:
            info["burglar_alarm_display"] = alarm_type or alarm_other or None
        loc_covs = (location.get("coverages") or {}).get("coverages")
        if isinstance(loc_covs, dict):
            _clear_disabled_amount_map(loc_covs)

    ops = result["operations"]
    if ops.get("employees", {}).get("wsib_covered") is True:
        ops["employees"]["wsib_not_covered_details"] = None
    if ops.get("usa_operations") is False:
        ops["usa_details"] = None
        ops["usa_revenue_percent"] = None
    for prefix in ("usa", "foreign"):
        details = (ops.get(f"{prefix}_details") or "").strip()
        pct = (ops.get(f"{prefix}_revenue_percent") or "").strip()
        if details and pct:
            pct_label = pct if "%" in pct else f"{pct}%"
            ops[f"{prefix}_details_display"] = f"{details} ({pct_label} of revenue)"
        elif pct:
            pct_label = pct if "%" in pct else f"{pct}%"
            ops[f"{prefix}_details_display"] = f"{pct_label} of revenue"
        else:
            ops[f"{prefix}_details_display"] = details or None

    liab = result["liability"]
    _clear_disabled_amount_map(liab.get("coverages") or {})
    for other_key in ("auto_insurance", "excess_insurance"):
        other_pol = liab.get(other_key)
        if isinstance(other_pol, dict) and other_pol.get("included") is False:
            for field in ("insurer", "policy_number", "effective_date", "expiry_date"):
                other_pol[field] = None
            if isinstance(other_pol.get("options"), dict):
                other_pol["options"] = {k: False for k in other_pol["options"]}
            if isinstance(other_pol.get("coverages"), dict):
                for cov in other_pol["coverages"].values():
                    if isinstance(cov, dict):
                        cov["included"] = False
                        cov["deductible"] = None
                        cov["limit"] = None
    umbrella_cov = (liab.get("coverages") or {}).get("umbrella_liability")
    if isinstance(umbrella_cov, dict) and umbrella_cov.get("included") is False:
        liab["umbrella_cgl_noa_limit"] = None
        liab["umbrella_owned_auto_tpl_limit"] = None
        liab["umbrella_other_policies"] = None
    liab["umbrella_cgl_noa_included"] = liab.get("umbrella_cgl_noa_limit") is not None
    liab["umbrella_owned_auto_included"] = liab.get("umbrella_owned_auto_tpl_limit") is not None
    liab["umbrella_other_policies_included"] = bool((liab.get("umbrella_other_policies") or "").strip())
    situation = result["customer_information"]["current_policies"]
    selected = [
        key
        for key in ("new_venture", "currently_without_insurance", "other_explanation")
        if situation[key]
    ]
    if len(selected) > 1:
        raise PolicyRewriteQuoteError(
            "Current insurance situation has conflicting saved answers. "
            "Correct it before generating documents.",
            422,
        )
    situation["insurance_situation"] = selected[0] if selected else None
    for path, label, kind in (
        ("contract.credit_consent.home_address_display", "Credit Consent Home Address (helper)", "string"),
        ("contract.postal_address.street_display", "Postal Street Address (helper)", "string"),
        ("contract.locations[].address.street_display", "Location Street Address (helper)", "string"),
        (
            "contract.locations[].information.burglar_alarm_display",
            "Burglar Alarm Display (helper)",
            "string",
        ),
        ("contract.operations.usa_details_display", "USA Operations Details & % (helper)", "string"),
        (
            "contract.operations.foreign_details_display",
            "Foreign Operations Details & % (helper)",
            "string",
        ),
        (
            "contract.liability.umbrella_cgl_noa_included",
            "Umbrella Underlying CGL/NOA Included (helper)",
            "boolean",
        ),
        (
            "contract.liability.umbrella_owned_auto_included",
            "Umbrella Underlying Owned Auto Included (helper)",
            "boolean",
        ),
        (
            "contract.liability.umbrella_other_policies_included",
            "Umbrella Underlying Other Policies Included (helper)",
            "boolean",
        ),
        (
            "contract.customer_information.current_policies.insurance_situation",
            "Current Insurance Situation (helper)",
            "string",
        ),
    ):
        definitions[path] = {"path": path, "label": label, "type": kind}
    return result, list(definitions.values())


COMMERCIAL = register(LineAdapter(
    key="commercial",
    label="Commercial",
    load_contract=_load,
    term_policy=lambda line, contract: ANNUAL_OR_CUSTOM,
    bind_line=_bind_line,
    snapshot_contract=_snapshot,
    prepare_change=_prepare_change,
    contract_warnings=_contract_warnings,
    list_identities={
        "locations": "location_id",
        "customer_information.current_policies.rows": "id",
        "customer_information.other_policies.rows": "id",
        "customer_information.loss_payees.rows": "id",
        "customer_information.mortgagees.rows": "id",
        "customer_information.additional_insureds.rows": "id",
        "customer_information.claims.rows": "id",
        "operations.revenue_rows": "id",
        "non_location_coverages.equipment_schedule": "id",
        "non_location_coverages.tool_schedule": "id",
    },
    renewal_resets={
        "broker_declaration.new_business_to_office": False,
        "customer_information.current_policies.new_venture": False,
        "customer_information.claims.new_venture": False,
    },
    owns_contract=lambda contract: "commercial_schema_version" in contract,
    document_context=lambda contract: _document_shape(contract)[0],
    document_field_definitions=lambda contract: _document_shape(contract)[1],
))
