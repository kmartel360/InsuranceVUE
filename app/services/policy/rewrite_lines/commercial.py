"""Coded commercial core, independent of builder-form contracts."""

from copy import deepcopy

from marshmallow import RAISE, Schema, ValidationError, fields, validate, validates_schema

import models
from app.extensions import db
from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError
from .base import ANNUAL_OR_CUSTOM, LineAdapter, register


class BrokerDeclarationSchema(Schema):
    class Meta:
        unknown = RAISE

    applicant_since = fields.String(
        allow_none=True, load_default=None,
        validate=validate.Regexp(r"^[0-9]{4}-(0[1-9]|1[0-2])$"),
    )
    new_business_to_office = fields.Boolean(allow_none=True, load_default=None)


class CommercialAddressSchema(Schema):
    class Meta:
        unknown = RAISE

    address1 = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=256))
    address2 = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=256))
    city = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=128))
    province = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=64))
    postal_code = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=32))


class CreditConsentSchema(Schema):
    class Meta:
        unknown = RAISE

    received = fields.Boolean(load_default=False)
    first_name = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=128))
    middle_name = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=128))
    last_name = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=128))
    date_of_birth = fields.Date(allow_none=True, load_default=None)
    phone = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=64))
    home_address = fields.Nested(
        CommercialAddressSchema, load_default=lambda: CommercialAddressSchema().load({}),
    )


class CommercialCustomerInputSchema(Schema):
    class Meta:
        unknown = RAISE


class WebsiteSchema(CommercialCustomerInputSchema):
    address = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=2048))
    reviewed = fields.Boolean(allow_none=True, load_default=None)


class ExperienceSchema(CommercialCustomerInputSchema):
    related_experience = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=5000))
    time_under_insured_name = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=5000))
    operated_under_different_name = fields.Boolean(allow_none=True, load_default=None)
    different_name_details = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=5000))


class PolicyHistoryRowSchema(CommercialCustomerInputSchema):
    id = fields.String(required=True, validate=validate.Length(min=1, max=128))
    policy_type = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=256))
    broker = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=256))
    insurer = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=256))
    expiry_date = fields.Date(allow_none=True, load_default=None)


class CurrentPolicyRowSchema(PolicyHistoryRowSchema):
    expiring_premium = fields.Float(allow_none=True, load_default=None, validate=validate.Range(min=0))
    target_premium = fields.Float(allow_none=True, load_default=None, validate=validate.Range(min=0))
    renewal_offered = fields.Boolean(allow_none=True, load_default=None)


class OtherPolicyRowSchema(PolicyHistoryRowSchema):
    marketing = fields.Boolean(allow_none=True, load_default=None)


class LossPayeeRowSchema(CommercialCustomerInputSchema):
    id = fields.String(required=True, validate=validate.Length(min=1, max=128))
    name_address = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=5000))
    interest = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=256))


class ClaimRowSchema(CommercialCustomerInputSchema):
    id = fields.String(required=True, validate=validate.Length(min=1, max=128))
    loss_date = fields.Date(allow_none=True, load_default=None)
    loss_type = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=256))
    description = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=5000))
    amount_paid = fields.Float(allow_none=True, load_default=None, validate=validate.Range(min=0))
    status = fields.String(allow_none=True, load_default=None, validate=validate.OneOf(["open", "closed"]))
    reserve = fields.Float(allow_none=True, load_default=None, validate=validate.Range(min=0))


class CustomerRowsSchema(CommercialCustomerInputSchema):
    @validates_schema
    def unique_row_ids(self, data, **kwargs):
        ids = [row["id"] for row in data.get("rows", [])]
        if len(ids) != len(set(ids)):
            raise ValidationError({"rows": ["Each row must have a unique ID."]})


class CurrentPoliciesSchema(CustomerRowsSchema):
    rows = fields.List(fields.Nested(CurrentPolicyRowSchema), load_default=list)
    new_venture = fields.Boolean(load_default=False)
    currently_without_insurance = fields.Boolean(load_default=False)
    other_explanation = fields.Boolean(load_default=False)
    other_explanation_details = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=5000))

    @validates_schema
    def single_insurance_situation(self, data, **kwargs):
        if sum(bool(data.get(key)) for key in ("new_venture", "currently_without_insurance", "other_explanation")) > 1:
            raise ValidationError("Select only one current insurance situation.")


class OtherPoliciesSchema(CustomerRowsSchema):
    rows = fields.List(fields.Nested(OtherPolicyRowSchema), load_default=list)


class LossPayeesSchema(CustomerRowsSchema):
    rows = fields.List(fields.Nested(LossPayeeRowSchema), load_default=list)


class CommercialInsuranceHistorySchema(CommercialCustomerInputSchema):
    cancelled_declined_or_refused = fields.Boolean(allow_none=True, load_default=None)
    explanation = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=5000))


class ClaimsInformationSchema(CustomerRowsSchema):
    rows = fields.List(fields.Nested(ClaimRowSchema), load_default=list)
    new_venture = fields.Boolean(load_default=False)
    no_losses = fields.Boolean(load_default=False)
    additional_notes = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=5000))


class CustomerInformationSchema(CommercialCustomerInputSchema):
    website = fields.Nested(WebsiteSchema, load_default=lambda: WebsiteSchema().load({}))
    experience = fields.Nested(ExperienceSchema, load_default=lambda: ExperienceSchema().load({}))
    current_policies = fields.Nested(
        CurrentPoliciesSchema, load_default=lambda: CurrentPoliciesSchema().load({}),
    )
    other_policies = fields.Nested(
        OtherPoliciesSchema, load_default=lambda: OtherPoliciesSchema().load({}),
    )
    insurance_history = fields.Nested(
        CommercialInsuranceHistorySchema,
        load_default=lambda: CommercialInsuranceHistorySchema().load({}),
    )
    claims = fields.Nested(
        ClaimsInformationSchema, load_default=lambda: ClaimsInformationSchema().load({}),
    )
    loss_payees = fields.Nested(
        LossPayeesSchema, load_default=lambda: LossPayeesSchema().load({}),
    )


class CommercialAmountCoverageSchema(CommercialCustomerInputSchema):
    included = fields.Boolean()
    deductible = fields.Float(allow_none=True, validate=validate.Range(min=0))
    limit = fields.Float(allow_none=True, validate=validate.Range(min=0))


def _coverage_rows(keys):
    return fields.Dict(
        keys=fields.String(validate=validate.OneOf(keys)),
        values=fields.Nested(CommercialAmountCoverageSchema),
        load_default=dict,
    )


def _optional_coverage_money():
    return fields.Float(allow_none=True, load_default=None, validate=validate.Range(min=0))


class CommercialInterruptionExtensionSchema(CommercialCustomerInputSchema):
    included = fields.Boolean(load_default=False)
    limit = _optional_coverage_money()


class CommercialProfitFormSchema(CommercialCustomerInputSchema):
    indemnity_months = fields.Integer(
        strict=True, allow_none=True, load_default=None, validate=validate.OneOf([12, 18, 24]),
    )
    ordinary_payroll = fields.Boolean(load_default=False)
    payroll_days = fields.Integer(
        strict=True, allow_none=True, load_default=None, validate=validate.OneOf([90, 180]),
    )
    off_premises = fields.Nested(
        CommercialInterruptionExtensionSchema,
        load_default=lambda: CommercialInterruptionExtensionSchema().load({}),
    )
    recipient_properties = fields.Nested(
        CommercialInterruptionExtensionSchema,
        load_default=lambda: CommercialInterruptionExtensionSchema().load({}),
    )
    contributing_properties = fields.Nested(
        CommercialInterruptionExtensionSchema,
        load_default=lambda: CommercialInterruptionExtensionSchema().load({}),
    )


class CommercialSpecifiedProfitFormSchema(CommercialProfitFormSchema):
    limit = _optional_coverage_money()
    payroll_90_limit = _optional_coverage_money()
    payroll_180_limit = _optional_coverage_money()


class CommercialOtherInterruptionSchema(CommercialInterruptionExtensionSchema):
    description = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=5000))
    co_insurance = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=128))


class CommercialBusinessInterruptionSchema(CommercialCustomerInputSchema):
    basis = fields.String(
        allow_none=True, load_default=None,
        validate=validate.OneOf(["actual_loss_sustained", "specified_limit"]),
    )
    actual_loss_sustained = fields.Nested(
        CommercialProfitFormSchema, load_default=lambda: CommercialProfitFormSchema().load({}),
    )
    specified_limit = fields.Nested(
        CommercialSpecifiedProfitFormSchema,
        load_default=lambda: CommercialSpecifiedProfitFormSchema().load({}),
    )
    gross_rent = fields.Nested(
        CommercialInterruptionExtensionSchema,
        load_default=lambda: CommercialInterruptionExtensionSchema().load({}),
    )
    extra_expense = fields.Nested(
        CommercialInterruptionExtensionSchema,
        load_default=lambda: CommercialInterruptionExtensionSchema().load({}),
    )
    other = fields.Nested(
        CommercialOtherInterruptionSchema,
        load_default=lambda: CommercialOtherInterruptionSchema().load({}),
    )


class CommercialEquipmentBreakdownSchema(CommercialCustomerInputSchema):
    included = fields.Boolean(load_default=False)
    deductible = _optional_coverage_money()
    limit = _optional_coverage_money()
    production_machinery = fields.Boolean(load_default=False)
    consequential_loss = fields.Boolean(load_default=False)
    spoilage_limit = _optional_coverage_money()
    temperature_rise_alarms = fields.Boolean(allow_none=True, load_default=None)
    alarms_monitored = fields.Boolean(allow_none=True, load_default=None)
    backup_power = fields.Boolean(allow_none=True, load_default=None)
    business_interruption_follows_forms = fields.Boolean(load_default=False)


class NonLocationCoveragesSchema(CommercialCustomerInputSchema):
    business_interruption = fields.Nested(CommercialBusinessInterruptionSchema)
    equipment_breakdown = fields.Nested(CommercialEquipmentBreakdownSchema)
    multi_peril = _coverage_rows((
        "contractors_equipment", "equipment_replacement_cost", "rented_borrowed_equipment",
        "rental_charge_reimbursement", "contractors_loss_of_income", "permission_to_rent",
        "tool_floater", "tools_up_to_1000", "tools_over_1000", "tools_replacement_cost",
        "installation_floater", "project_site", "transit", "other_location",
    ))
    crime = _coverage_rows((
        "comprehensive_3d", "employee_dishonesty", "form_a", "form_b",
        "third_party_extension", "inside_premises", "outside_premises",
        "money_orders_counterfeit", "depositors_forgery", "social_engineering",
    ))


class CommercialOtherLiabilityPolicySchema(CommercialCustomerInputSchema):
    included = fields.Boolean(load_default=False)
    insurer = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=256))
    policy_number = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=128))
    effective_date = fields.Date(allow_none=True, load_default=None)
    expiry_date = fields.Date(allow_none=True, load_default=None)


class CommercialAutoInsuranceSchema(CommercialOtherLiabilityPolicySchema):
    options = fields.Dict(
        keys=fields.String(validate=validate.OneOf((
            "described_automobiles", "all_owned_automobiles", "leased_automobiles",
        ))),
        values=fields.Boolean(), load_default=dict,
    )
    coverages = _coverage_rows((
        "combined_liability", "bodily_injury_per_person",
        "bodily_injury_per_accident", "property_damage",
    ))


class CommercialExcessInsuranceSchema(CommercialOtherLiabilityPolicySchema):
    coverages = _coverage_rows(("each_occurrence", "aggregate"))


class CommercialLiabilitySchema(CommercialCustomerInputSchema):
    auto_insurance = fields.Nested(
        CommercialAutoInsuranceSchema, load_default=lambda: CommercialAutoInsuranceSchema().load({}),
    )
    excess_insurance = fields.Nested(
        CommercialExcessInsuranceSchema, load_default=lambda: CommercialExcessInsuranceSchema().load({}),
    )
    description_of_operations = fields.String(
        allow_none=True, load_default=None, validate=validate.Length(max=5000),
    )
    commercial_liability_type = fields.List(
        fields.String(validate=validate.OneOf(("claims_made", "occurrence"))),
        load_default=list, validate=validate.Length(max=2),
    )
    options = fields.Dict(
        keys=fields.String(validate=validate.OneOf((
            "products_completed_operations", "employers_liability", "cross_liability",
            "waiver_of_subrogation", "tenants_legal_liability", "pollution_extension",
            "non_owned_automobiles", "hired_automobiles", "notice_30_days", "notice_60_days",
            "hold_harmless", "waiver_in_favour", "employers_bodily_injury",
            "voluntary_compensation", "employee_benefits_eo", "crane_hoist",
            "rip_and_tear", "broad_form_completed_operations",
        ))),
        values=fields.Boolean(), load_default=dict,
    )
    coverages = _coverage_rows((
        "general_aggregate", "each_occurrence", "products_completed_operations",
        "personal_injury", "personal_advertising_injury", "medical_payments",
        "tenants_legal_liability", "pollution_extension", "non_owned_automobiles",
        "hired_automobiles",
    ))
    crane_jobs_per_year = fields.String(
        allow_none=True, load_default=None, validate=validate.Length(max=256),
    )
    crane_max_limit = fields.String(
        allow_none=True, load_default=None, validate=validate.Length(max=256),
    )
    crane_average_amount = fields.String(
        allow_none=True, load_default=None, validate=validate.Length(max=256),
    )
    crane_required_limit = fields.String(
        allow_none=True, load_default=None, validate=validate.Length(max=256),
    )

    @validates_schema
    def unique_insurance_types(self, data, **kwargs):
        types = data.get("commercial_liability_type", [])
        if len(types) != len(set(types)):
            raise ValidationError({"commercial_liability_type": ["Selections must be unique."]})


def _location_text(choices=None):
    validators = [validate.Length(max=5000)]
    if choices is not None:
        validators.append(validate.OneOf(choices))
    return fields.String(allow_none=True, load_default=None, validate=validators)


class CommercialLocationInformationSchema(CommercialCustomerInputSchema):
    broker_visited = fields.Boolean(allow_none=True, load_default=None)
    visit_areas = fields.List(
        fields.String(validate=validate.OneOf(("inside", "outside"))),
        load_default=list, validate=validate.Length(max=2),
    )
    visit_date = fields.Date(allow_none=True, load_default=None)
    broker_assessment = _location_text(("excellent", "very_good", "good", "average", "fair"))
    operational_on_effective_date = fields.Boolean(allow_none=True, load_default=None)
    not_operational_explanation = _location_text()
    exterior_walls = _location_text()
    floors = _location_text()
    basement = _location_text()
    roof_construction = _location_text()
    roof_covering = _location_text()
    roof_update_year = _location_text()
    roof_update_details = _location_text()
    electrical_system = _location_text()
    electrical_update_year = _location_text()
    electrical_update_details = _location_text(("complete", "partial"))
    plumbing = _location_text()
    plumbing_update_year = _location_text()
    plumbing_update_details = _location_text(("complete", "partial"))
    primary_heating = _location_text()
    heating_fuel = _location_text()
    heating_update_year = _location_text()
    heating_update_details = _location_text(("complete", "partial"))
    other_protection = _location_text()
    hydrant_distance = _location_text()
    fire_hall_distance = _location_text()
    portable_extinguishers = fields.Boolean(allow_none=True, load_default=None)
    extinguishing_agent = _location_text()
    sprinkler_system = fields.Boolean(allow_none=True, load_default=None)
    sprinkler_design = _location_text()
    fire_alarm_type = _location_text()
    standpipe_hose = fields.Boolean(allow_none=True, load_default=None)
    burglar_alarm_type = _location_text()
    safe_type = _location_text()
    safe_class_rating = _location_text()
    insured_square_feet = _location_text()
    occupied_as = _location_text()
    others_square_feet = _location_text()
    other_occupants = _location_text()
    building_vacant = fields.Boolean(allow_none=True, load_default=None)
    vacant_square_feet = _location_text()
    vacancy_reason = _location_text()
    vacancy_duration = _location_text()
    left_distance = _location_text()
    left_occupancy = _location_text()
    right_distance = _location_text()
    right_occupancy = _location_text()
    behind_distance = _location_text()
    behind_occupancy = _location_text()
    front_description = _location_text()
    front_distance = _location_text()
    front_occupancy = _location_text()
    renovations_planned = fields.Boolean(allow_none=True, load_default=None)
    renovation_start_date = fields.Date(allow_none=True, load_default=None)
    renovation_completion_date = fields.Date(allow_none=True, load_default=None)
    renovation_description = _location_text()
    structural_work = fields.Boolean(allow_none=True, load_default=None)
    structural_work_details = _location_text()
    renovation_value = _location_text()
    occupied_during_renovations = fields.Boolean(allow_none=True, load_default=None)
    renovation_occupancy_explanation = _location_text()
    renovation_performer = _location_text(("insured", "contractor"))
    insured_renovation_experience = _location_text()
    contractor_cgl = fields.Boolean(allow_none=True, load_default=None)

    @validates_schema
    def unique_visit_areas(self, data, **kwargs):
        areas = data.get("visit_areas", [])
        if len(areas) != len(set(areas)):
            raise ValidationError({"visit_areas": ["Selections must be unique."]})


class CommercialLocationCoverageSchema(CommercialAmountCoverageSchema):
    co_insurance = fields.String(allow_none=True, validate=validate.Length(max=128))


class CommercialLocationCoveragesSchema(CommercialCustomerInputSchema):
    coverages = fields.Dict(
        keys=fields.String(validate=validate.OneOf((
            "broad_form", "named_perils", "building", "contents", "equipment",
            "tenants_improvements", "stock", "customers_goods", "actual_cash_value",
            "replacement_cost", "delete_same_site_clause", "sewer_backup", "flood",
            "earthquake", "blanket_coverage", "stated_amount", "bylaws",
            "extension_endorsement", "condo_unit_owners", "condo_contingent_unit",
            "condo_loss_assessments", "condo_betterments", "electronic_data_processing",
            "off_premises_laptops", "sign_floater",
        ))),
        values=fields.Nested(CommercialLocationCoverageSchema), load_default=dict,
    )
    laptop_count = fields.Integer(
        strict=True, allow_none=True, load_default=None, validate=validate.Range(min=0),
    )
    laptop_value = fields.Float(
        allow_none=True, load_default=None, validate=validate.Range(min=0),
    )


class CommercialLocationSchema(CommercialCustomerInputSchema):
    location_id = fields.String(required=True, validate=validate.Length(min=1, max=128))
    address = fields.Nested(
        CommercialAddressSchema, load_default=lambda: CommercialAddressSchema().load({}),
    )
    information = fields.Nested(
        CommercialLocationInformationSchema,
        load_default=lambda: CommercialLocationInformationSchema().load({}),
    )
    coverages = fields.Nested(
        CommercialLocationCoveragesSchema,
        load_default=lambda: CommercialLocationCoveragesSchema().load({}),
    )


class CommercialOperationRevenueSchema(CommercialCustomerInputSchema):
    id = fields.String(required=True, validate=validate.Length(min=1, max=128))
    description = _location_text()
    estimated_gross_revenue = _location_text()


class CommercialProfessionalLiabilitySchema(CommercialCustomerInputSchema):
    covered_elsewhere = fields.Boolean(load_default=False)
    seeking_coverage = fields.Boolean(load_default=False)
    without_coverage = fields.Boolean(load_default=False)


def _operation_yes_no_choices():
    return fields.List(
        fields.String(validate=validate.OneOf(["yes", "no"])),
        load_default=list, validate=validate.Length(max=1),
    )


class CommercialOperationsSchema(CommercialCustomerInputSchema):
    description = _location_text()
    other_business_operations = fields.Boolean(allow_none=True, load_default=None)
    other_business_details = _location_text()
    revenue_rows = fields.List(
        fields.Nested(CommercialOperationRevenueSchema),
        load_default=lambda: [CommercialOperationRevenueSchema().load({"id": "initial-operation"})],
        validate=validate.Length(min=1, max=10),
    )
    subcontractors_hired = _operation_yes_no_choices()
    subcontractor_annual_gross_revenue = _location_text()
    subcontractor_insurance_required = _operation_yes_no_choices()
    subcontractor_minimum_limit = _location_text()
    subcontractor_work = _location_text()
    high_hazards = fields.Dict(
        keys=fields.String(validate=validate.OneOf([
            "airport", "alarm_systems", "asbestos", "blasting", "bridge_dam", "caisson",
            "cranes", "demolition", "dock_wharf", "excavation", "explosives",
            "fire_restoration", "gas_oil_field", "hot_tarring", "land_clearing",
            "mould", "pesticides", "pile_driving", "moving_structures", "shoring",
            "snow_removal", "sprinkler_systems", "tunnelling", "underpinning", "welding",
        ])), values=fields.Boolean(), load_default=dict,
    )
    hazards_by_others = _operation_yes_no_choices()
    hazards_by_others_details = _location_text()
    registered_designer = fields.Boolean(allow_none=True, load_default=None)
    registered_code_agent = fields.Boolean(allow_none=True, load_default=None)
    xcu_exposure = fields.Boolean(allow_none=True, load_default=None)
    xcu_details = _location_text()
    usa_operations = fields.Boolean(allow_none=True, load_default=None)
    usa_details = _location_text()
    usa_revenue_percent = _location_text()
    foreign_operations = _location_text()
    foreign_details = _location_text()
    foreign_revenue_percent = _location_text()
    professional_liability = fields.Nested(
        CommercialProfessionalLiabilitySchema,
        load_default=lambda: CommercialProfessionalLiabilitySchema().load({}),
    )
    annual_gross_revenue = _location_text()
    canada_revenue = _location_text()
    usa_revenue = _location_text()
    foreign_revenue = _location_text()

    @validates_schema
    def unique_answers_and_rows(self, data, **kwargs):
        ids = [row["id"] for row in data.get("revenue_rows", [])]
        if len(ids) != len(set(ids)):
            raise ValidationError({"revenue_rows": ["Each row must have a unique ID."]})
        for key in ("subcontractors_hired", "subcontractor_insurance_required", "hazards_by_others"):
            choices = data.get(key, [])
            if len(choices) != len(set(choices)):
                raise ValidationError({key: ["Each choice can only be selected once."]})


class CommercialContractSchema(CommercialCustomerInputSchema):
    commercial_schema_version = fields.Integer(strict=True, required=True, validate=validate.Equal(1))
    broker_declaration = fields.Nested(
        BrokerDeclarationSchema, load_default=lambda: BrokerDeclarationSchema().load({}),
    )
    credit_consent = fields.Nested(CreditConsentSchema, load_default=lambda: CreditConsentSchema().load({}))
    postal_address = fields.Nested(
        CommercialAddressSchema, load_default=lambda: CommercialAddressSchema().load({}),
    )
    customer_information = fields.Nested(
        CustomerInformationSchema, load_default=lambda: CustomerInformationSchema().load({}),
    )
    operations = fields.Nested(
        CommercialOperationsSchema, load_default=lambda: CommercialOperationsSchema().load({}),
    )
    non_location_coverages = fields.Nested(
        NonLocationCoveragesSchema, load_default=lambda: NonLocationCoveragesSchema().load({}),
    )
    liability = fields.Nested(
        CommercialLiabilitySchema, load_default=lambda: CommercialLiabilitySchema().load({}),
    )
    locations = fields.List(fields.Nested(CommercialLocationSchema), load_default=list)

    @validates_schema
    def unique_location_ids(self, data, **kwargs):
        ids = [location["location_id"] for location in data.get("locations", [])]
        if len(ids) != len(set(ids)):
            raise ValidationError({"locations": ["Each location must have a unique ID."]})


def broker_information(branch_id, writing_user_id):
    branch = db.session.get(models.Branch, branch_id) if branch_id else None
    user = db.session.get(models.User, writing_user_id) if writing_user_id else None
    profile = user.personal_info if user else None
    return {
        "branch_name": branch.name if branch else None,
        "broker_name": (profile.full_name or None) if profile else None,
        "broker_phone": profile.phone if profile else None,
        "broker_email": user.email if user else None,
    }


def _load(contract):
    try:
        loaded = CommercialContractSchema().load(contract or {})
    except ValidationError as error:
        raise PolicyRewriteQuoteError(f"Invalid commercial contract: {error.messages}", 422) from error
    consent = loaded["credit_consent"]
    if consent.get("date_of_birth"):
        consent["date_of_birth"] = consent["date_of_birth"].isoformat()
    for kind in ("auto_insurance", "excess_insurance"):
        policy = loaded["liability"][kind]
        for key in ("effective_date", "expiry_date"):
            if policy[key]:
                policy[key] = policy[key].isoformat()
    details = loaded["customer_information"]
    for location in loaded["locations"]:
        information = location["information"]
        for key in ("visit_date", "renovation_start_date", "renovation_completion_date"):
            if information[key]:
                information[key] = information[key].isoformat()
    for group, date_key in (
        ("current_policies", "expiry_date"), ("other_policies", "expiry_date"),
        ("claims", "loss_date"),
    ):
        for row in details[group]["rows"]:
            if row[date_key]:
                row[date_key] = row[date_key].isoformat()
    return loaded


def _bind_line(line, contract):
    if line.business_segment != "commercial" or line.coverage_type in ("auto", "home"):
        raise PolicyRewriteQuoteError("Select a commercial line of business for this contract.", 422)
    return contract


def _snapshot(account, contract):
    result = deepcopy(contract)
    result["postal_address"] = {
        key: getattr(account, key)
        for key in ("address1", "address2", "city", "province", "postal_code")
    }
    return result


def _document_shape(contract):
    definitions = {}

    def visit(field, value, path, key):
        if isinstance(field, fields.Nested):
            if value is not None and not isinstance(value, dict):
                raise PolicyRewriteQuoteError("The saved commercial document source is invalid.", 409)
            source = value if isinstance(value, dict) else {}
            return {
                name: visit(child, source.get(name), f"{path}.{name}", name)
                for name, child in field.schema.fields.items()
            }
        if isinstance(field, fields.Dict):
            if value is not None and not isinstance(value, dict):
                raise PolicyRewriteQuoteError("The saved commercial document source is invalid.", 409)
            choices = next(
                (validator.choices for validator in field.key_field.validators
                 if isinstance(validator, validate.OneOf)),
                (),
            )
            source = value if isinstance(value, dict) else {}
            return {name: visit(field.value_field, source.get(name), f"{path}.{name}", name) for name in choices}
        label = key.replace("_", " ").title()
        if isinstance(field, fields.List):
            if value is not None and not isinstance(value, list):
                raise PolicyRewriteQuoteError("The saved commercial document source is invalid.", 409)
            definitions[path] = {"path": path, "label": label, "type": "array"}
            if isinstance(field.inner, fields.Nested):
                visit(field.inner, None, f"{path}[]", key)
                return [visit(field.inner, item, f"{path}[]", key) for item in (value or [])]
            return deepcopy(value or [])
        kind = (
            "boolean" if isinstance(field, fields.Boolean)
            else "date" if isinstance(field, fields.Date)
            else "currency" if isinstance(field, fields.Number) and any(
                word in key for word in ("premium", "limit", "deductible", "amount", "reserve")
            )
            else "number" if isinstance(field, fields.Number)
            else "string"
        )
        definitions[path] = {"path": path, "label": label, "type": kind}
        return deepcopy(value)

    result = visit(fields.Nested(CommercialContractSchema), contract, "contract", "contract")
    consent = result["credit_consent"]
    if consent["received"] is not True:
        for key in ("first_name", "middle_name", "last_name", "date_of_birth", "phone"):
            consent[key] = None
        consent["home_address"] = {key: None for key in consent["home_address"]}
    consent["home_address_display"] = ", ".join(
        str(consent["home_address"][key]).strip()
        for key in ("address1", "address2", "city", "province", "postal_code")
        if consent["home_address"][key]
    ) or None
    situation = result["customer_information"]["current_policies"]
    selected = [key for key in ("new_venture", "currently_without_insurance", "other_explanation") if situation[key]]
    if len(selected) > 1:
        raise PolicyRewriteQuoteError("Current insurance situation has conflicting saved answers. Correct it before generating documents.", 422)
    situation["insurance_situation"] = selected[0] if selected else None
    for path, label in (
        ("contract.credit_consent.home_address_display", "Credit Consent Home Address (helper)"),
        ("contract.customer_information.current_policies.insurance_situation", "Current Insurance Situation (helper)"),
    ):
        definitions[path] = {"path": path, "label": label, "type": "string"}
    return result, list(definitions.values())


COMMERCIAL = register(LineAdapter(
    key="commercial",
    label="Commercial",
    load_contract=_load,
    term_policy=lambda line, contract: ANNUAL_OR_CUSTOM,
    bind_line=_bind_line,
    snapshot_contract=_snapshot,
    owns_contract=lambda contract: "commercial_schema_version" in contract,
    document_context=lambda contract: _document_shape(contract)[0],
    document_field_definitions=lambda contract: _document_shape(contract)[1],
))
