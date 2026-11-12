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


class OtherPoliciesSchema(CustomerRowsSchema):
    rows = fields.List(fields.Nested(OtherPolicyRowSchema), load_default=list)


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


class NonLocationCoveragesSchema(CommercialCustomerInputSchema):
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


class CommercialLiabilitySchema(CommercialCustomerInputSchema):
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
    non_location_coverages = fields.Nested(
        NonLocationCoveragesSchema, load_default=lambda: NonLocationCoveragesSchema().load({}),
    )
    liability = fields.Nested(
        CommercialLiabilitySchema, load_default=lambda: CommercialLiabilitySchema().load({}),
    )


def broker_information(branch_id, writing_user_id):
    branch = db.session.get(models.Branch, branch_id) if branch_id else None
    user = db.session.get(models.User, writing_user_id) if writing_user_id else None
    profile = user.personal_info if user else None
    return {
        "branch_name": branch.name if branch else None,
        "broker_name": (profile.full_name or None) if profile else None,
        "broker_phone": profile.phone if profile else None,
    }


def _load(contract):
    try:
        loaded = CommercialContractSchema().load(contract or {})
    except ValidationError as error:
        raise PolicyRewriteQuoteError(f"Invalid commercial contract: {error.messages}", 422) from error
    consent = loaded["credit_consent"]
    if consent.get("date_of_birth"):
        consent["date_of_birth"] = consent["date_of_birth"].isoformat()
    details = loaded["customer_information"]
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


COMMERCIAL = register(LineAdapter(
    key="commercial",
    label="Commercial",
    load_contract=_load,
    term_policy=lambda line, contract: ANNUAL_OR_CUSTOM,
    bind_line=_bind_line,
    snapshot_contract=_snapshot,
    owns_contract=lambda contract: "commercial_schema_version" in contract,
))
