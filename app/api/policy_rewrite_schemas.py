"""Rewrite-owned request contracts, independent of legacy Auto schemas."""

import re
from decimal import Decimal

from marshmallow import (
    RAISE, Schema, fields, pre_load, validate, validates_schema,
    ValidationError as MarshmallowValidationError,
)
from .policy_rewrite_auto_remarks_schemas import RewriteAutoApplicationRemarksSchema
from app.services.policy.rewrite_auto.pak_catalogue import PAK_CODES

_AUTO_COVERAGE_CODES = (
    "tpl", "accident_benefits", "dcpd", "uninsured", "collision",
    "comprehensive", "all_perils", "specified_perils", "loss_of_use",
    "opcf27",
    "opcf_44", "opcf_5a", "opcf_23a", "opcf_43", "opcf_28a",
    "conviction_protection", "accident_forgiveness", "opcf48",
)

_STATEMENT_MONTH_PATTERN = r"^[0-9]{4}-(0[1-9]|1[0-2])$"


def _validate_finite_decimal(value):
    if not value.is_finite():
        raise MarshmallowValidationError("Must be a finite decimal value.")


class PolicyRewriteCorrectionCommandSchema(Schema):
    class Meta:
        unknown = RAISE

    version = fields.Integer(required=True, strict=True, validate=validate.Range(min=1))
    reason = fields.String(required=True, validate=validate.Length(min=1, max=2000))

    @pre_load
    def trim_text(self, data, **kwargs):
        if isinstance(data, dict):
            return {
                key: value.strip() if key in ("reason", "policy_number") and isinstance(value, str) else value
                for key, value in data.items()
            }
        return data


class PolicyRewriteTransactionEditSchema(PolicyRewriteCorrectionCommandSchema):
    premium = fields.Decimal(
        required=True, allow_none=True, places=2,
        validate=[_validate_finite_decimal, validate.Range(min=Decimal("-9999999999.99"), max=Decimal("9999999999.99"))],
    )
    statement_month = fields.String(
        required=True, allow_none=True, validate=validate.Regexp(_STATEMENT_MONTH_PATTERN),
    )
    insurer_rate = fields.Decimal(
        required=True, validate=[_validate_finite_decimal, validate.Range(min=0, max=1)],
    )
    brokerage_percentage = fields.Decimal(
        required=True, validate=[_validate_finite_decimal, validate.Range(min=0, max=100)],
    )
    agent_percentage = fields.Decimal(
        required=True, validate=[_validate_finite_decimal, validate.Range(min=0, max=100)],
    )
    clear_reconciliation = fields.Boolean(required=True)

    @validates_schema
    def valid_split(self, data, **kwargs):
        if data["brokerage_percentage"] + data["agent_percentage"] > 100:
            raise MarshmallowValidationError({"agent_percentage": ["Brokerage and agent shares cannot exceed 100%."]})


class PolicyRewriteDraftRenewalSelectionSchema(Schema):
    class Meta:
        unknown = RAISE

    id = fields.Integer(required=True, strict=True, validate=validate.Range(min=1))
    version = fields.Integer(required=True, strict=True, validate=validate.Range(min=1))


class PolicyRewritePolicyNumberEditSchema(PolicyRewriteCorrectionCommandSchema):
    policy_number = fields.String(required=True, validate=validate.Length(min=1, max=64))
    draft_renewals = fields.List(
        fields.Nested(PolicyRewriteDraftRenewalSelectionSchema), required=True, validate=validate.Length(max=100),
    )

    @validates_schema
    def unique_drafts(self, data, **kwargs):
        ids = [row["id"] for row in data["draft_renewals"]]
        if len(ids) != len(set(ids)):
            raise MarshmallowValidationError({"draft_renewals": ["Select each draft only once."]})


class AccountPolicyRewriteEnrollmentSchema(Schema):
    class Meta:
        unknown = RAISE

    enabled = fields.Boolean(required=True)
    version = fields.Integer(required=True, strict=True, validate=validate.Range(min=1))


class RewriteAutoDriverHistoryQuerySchema(Schema):
    class Meta:
        unknown = RAISE

    exclude_id = fields.Integer(validate=validate.Range(min=1))


class RewriteAutoCoverageInputSchema(Schema):
    coverage_code = fields.String(
        required=True,
        validate=validate.OneOf(_AUTO_COVERAGE_CODES),
    )
    state = fields.String(
        required=True,
        validate=validate.OneOf(["unknown", "included", "excluded"]),
    )
    limit_amount = fields.Decimal(
        allow_none=True, load_default=None, places=2, as_string=False,
        validate=[_validate_finite_decimal, validate.Range(min=0)],
    )
    deductible = fields.Decimal(
        allow_none=True, load_default=None, places=2, as_string=False,
        validate=[_validate_finite_decimal, validate.Range(min=0)],
    )
    quoted_premium = fields.Decimal(
        allow_none=True, load_default=None, places=2, as_string=False,
        validate=[_validate_finite_decimal, validate.Range(min=0)],
    )
    quoted_premium_breakdown = fields.Dict(
        keys=fields.String(validate=validate.Length(min=1, max=64)),
        values=fields.Decimal(
            allow_none=True, places=2, as_string=False,
            validate=[_validate_finite_decimal, validate.Range(min=0)],
        ),
        allow_none=True,
        load_default=None,
    )
    endorsements = fields.List(
        fields.Dict(keys=fields.String(), values=fields.String()),
        load_default=list,
    )
    notes = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=2000))


class RewriteAutoEndorsementPackageInputSchema(Schema):
    code = fields.String(
        required=True,
        validate=validate.OneOf(PAK_CODES),
    )
    label = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=120))
    items = fields.List(
        fields.String(validate=validate.Length(min=1, max=16)),
        load_default=list,
    )
    coverage_codes = fields.List(
        fields.String(validate=validate.OneOf(_AUTO_COVERAGE_CODES)),
        load_default=list,
    )
    quoted_premium = fields.Decimal(
        allow_none=True, load_default=None, places=2, as_string=False,
        validate=[_validate_finite_decimal, validate.Range(min=0)],
    )

    @pre_load
    def normalize_package(self, data, **kwargs):
        if not isinstance(data, dict):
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


class RewriteAutoVehicleInputSchema(Schema):
    vehicle_key = fields.String(required=True, validate=validate.Length(min=1, max=64))
    year = fields.Integer(required=True, validate=validate.Range(min=1900, max=2100))
    make = fields.String(required=True, validate=validate.Length(min=1, max=100))
    model = fields.String(required=True, validate=validate.Length(min=1, max=100))
    trim = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=100))
    vin = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=17))
    plate = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=15))
    use_code = fields.String(
        allow_none=True, load_default=None,
        validate=validate.OneOf(["pleasure", "commute", "business", "farm"]),
    )
    annual_km = fields.Integer(allow_none=True, load_default=None, validate=validate.Range(min=0))
    km_one_way = fields.Integer(allow_none=True, load_default=None, validate=validate.Range(min=0))
    business_km = fields.Integer(
        load_default=0, validate=validate.Range(min=0)
    )
    ownership = fields.String(
        allow_none=True, load_default=None,
        validate=validate.OneOf(["owned", "leased", "financed"]),
    )
    purchase_price = fields.Decimal(
        allow_none=True, load_default=None, places=2, as_string=False,
        validate=[_validate_finite_decimal, validate.Range(min=0)],
    )
    purchase_date = fields.Date(allow_none=True, load_default=None)
    purchase_condition = fields.String(
        allow_none=True, load_default=None, validate=validate.OneOf(["new", "used"])
    )
    km_at_purchase = fields.Integer(
        allow_none=True, load_default=None, validate=validate.Range(min=0)
    )
    lienholder_name = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=255))
    lienholder_address = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=255))
    lienholder_city = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=100))
    lienholder_province = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=50))
    lienholder_postal = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=10))
    is_commercial = fields.Boolean(load_default=False)
    use_class = fields.Integer(
        allow_none=True, load_default=None, validate=validate.OneOf([35, 36, 44])
    )
    pleasure_pct = fields.Decimal(
        allow_none=True, load_default=None, places=2, as_string=False,
        validate=[_validate_finite_decimal, validate.Range(min=0, max=100)],
    )
    business_pct = fields.Decimal(
        allow_none=True, load_default=None, places=2, as_string=False,
        validate=[_validate_finite_decimal, validate.Range(min=0, max=100)],
    )
    normal_radius = fields.Integer(allow_none=True, load_default=None, validate=validate.Range(min=0))
    max_radius = fields.Integer(allow_none=True, load_default=None, validate=validate.Range(min=0))
    gvw = fields.Integer(allow_none=True, load_default=None, validate=validate.Range(min=0))
    class_rating = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=10))
    liability_star = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=5))
    collision_star = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=5))
    quoted_premium = fields.Decimal(
        allow_none=True, load_default=None, places=2, as_string=False,
        validate=[_validate_finite_decimal, validate.Range(min=0)],
    )
    coverages = fields.List(fields.Nested(RewriteAutoCoverageInputSchema), load_default=list)
    endorsement_packages = fields.List(
        fields.Nested(RewriteAutoEndorsementPackageInputSchema), load_default=list,
    )

    @pre_load
    def null_business_km_is_zero(self, data, **kwargs):
        if isinstance(data, dict) and data.get("business_km") is None:
            data = {**data, "business_km": 0}
        return data


class RewriteAutoConvictionInputSchema(Schema):
    speed_kmh = fields.Integer(allow_none=True, validate=validate.Range(min=0))
    date = fields.Date(allow_none=True, load_default=None)
    conviction_type = fields.String(required=True, validate=validate.Length(min=1, max=100))
    severity = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=32))


class RewriteAutoClaimInputSchema(Schema):
    date = fields.Date(allow_none=True, load_default=None)
    at_fault = fields.Boolean(allow_none=True, load_default=None)
    description = fields.String(required=True, validate=validate.Length(min=1, max=1000))
    source_charge = fields.String(allow_none=True, validate=validate.OneOf(["Yes", "No"]))
    vehicle_involved = fields.String(allow_none=True, validate=validate.Length(max=255))
    payments = fields.Dict(
        keys=fields.String(validate=validate.OneOf(["tp_bi", "tp_pd", "ab", "collision", "other_pd"])),
        values=fields.Float(allow_none=True, validate=validate.Range(min=0)),
    )


class RewriteAutoLapseInputSchema(Schema):
    date = fields.Date(allow_none=True, load_default=None)
    duration_months = fields.Integer(allow_none=True, load_default=None, validate=validate.Range(min=0))
    description = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=1000))
    reinstate_date = fields.Date(allow_none=True, load_default=None)


class RewriteAutoDriverAssignmentSchema(Schema):
    vehicle_key = fields.String(required=True, validate=validate.Length(min=1, max=64))
    role = fields.String(
        required=True, validate=validate.OneOf(["principal", "secondary", "occasional", "excluded"]),
    )


class RewriteAutoDriverSuspensionSchema(Schema):
    date = fields.Date(allow_none=True, load_default=None)
    description = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=1000))
    duration_months = fields.Integer(allow_none=True, load_default=None, validate=validate.Range(min=0))
    reinstate_date = fields.Date(allow_none=True, load_default=None)

    @validates_schema
    def validate_dates(self, data, **kwargs):
        if data.get("date") and data.get("reinstate_date") and data["reinstate_date"] < data["date"]:
            raise MarshmallowValidationError({"reinstate_date": ["Reinstatement cannot precede suspension."]})


class RewriteAutoDriverDetailsSchema(Schema):
    suspensions = fields.List(fields.Nested(RewriteAutoDriverSuspensionSchema), validate=validate.Length(max=200))
    vehicle_assignments = fields.List(
        fields.Nested(RewriteAutoDriverAssignmentSchema), allow_none=True, validate=validate.Length(max=100),
    )


class RewriteAutoDriverInputSchema(RewriteAutoDriverDetailsSchema):
    member_id = fields.Integer(required=True, strict=True, validate=validate.Range(min=1))
    first_name = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=128))
    last_name = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=128))
    member_snapshot = fields.Dict(dump_only=True)
    date_of_birth = fields.Date(allow_none=True, load_default=None)
    gender = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=16))
    marital_status = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=20))
    role = fields.String(
        allow_none=True, load_default=None,
        validate=validate.OneOf(["principal", "secondary", "occasional", "excluded"]),
    )
    principal_vehicle_key = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=64))
    licence_number = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=20))
    licence_province = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=5))
    licence_class = fields.String(
        allow_none=True, load_default=None,
        validate=validate.OneOf(["G", "G2", "G1", "M1", "M2", "M"]),
    )
    g1_date = fields.Date(allow_none=True, load_default=None)
    g2_date = fields.Date(allow_none=True, load_default=None)
    g_date = fields.Date(allow_none=True, load_default=None)
    years_licensed = fields.Integer(allow_none=True, load_default=None, validate=validate.Range(min=0, max=100))
    drivers_training = fields.Boolean(load_default=False)
    relationship = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=50))
    convictions = fields.List(fields.Nested(RewriteAutoConvictionInputSchema), load_default=list)
    claims = fields.List(fields.Nested(RewriteAutoClaimInputSchema), load_default=list)
    lapses = fields.List(fields.Nested(RewriteAutoLapseInputSchema), load_default=list)
    occupation = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=100))
    retired = fields.Boolean(load_default=False)
    continuously_insured_since = fields.Date(allow_none=True, load_default=None)
    current_company_since = fields.Date(allow_none=True, load_default=None)
    current_carrier = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=255))


class RewriteAutoContractInputSchema(Schema):
    application_remarks = fields.Nested(RewriteAutoApplicationRemarksSchema)
    vehicles = fields.List(
        fields.Nested(RewriteAutoVehicleInputSchema),
        required=True,
        validate=validate.Length(min=1, max=100),
    )
    drivers = fields.List(
        fields.Nested(RewriteAutoDriverInputSchema),
        load_default=list,
        validate=validate.Length(max=200),
    )

    @validates_schema
    def remarks_refer_to_recorded_vehicles(self, data, **kwargs):
        keys = {vehicle["vehicle_key"] for vehicle in data.get("vehicles", [])}
        if any(
            record["vehicle_key"] not in keys
            for record in data.get("application_remarks", {}).get("vehicle_records", [])
        ):
            raise MarshmallowValidationError({"application_remarks": ["Vehicle remarks must refer to a vehicle on this application."]})

    @validates_schema
    def validate_unique_contract_keys(self, data, **kwargs):
        vehicles = data.get("vehicles") or []
        keys = [vehicle["vehicle_key"] for vehicle in vehicles]
        if len(keys) != len(set(keys)):
            raise MarshmallowValidationError({
                "vehicles": ["Vehicle keys must be unique within the contract."]
            })
        for vehicle in vehicles:
            coverages = vehicle.get("coverages") or []
            codes = [coverage["coverage_code"] for coverage in coverages]
            if len(codes) != len(set(codes)):
                raise MarshmallowValidationError({
                    "vehicles": ["Coverage codes must be unique for each vehicle."]
                })
            packages = vehicle.get("endorsement_packages") or []
            package_codes = [pack["code"] for pack in packages]
            if len(package_codes) != len(set(package_codes)):
                raise MarshmallowValidationError({
                    "vehicles": ["Endorsement package codes must be unique for each vehicle."]
                })
        drivers = data.get("drivers") or []
        driver_ids = [driver["member_id"] for driver in drivers]
        if len(driver_ids) != len(set(driver_ids)):
            raise MarshmallowValidationError({
                "drivers": ["A member can only be listed once as an Auto driver."]
            })


class RewritePolicyInformationInputSchema(Schema):
    class Meta:
        unknown = RAISE

    mailing_same_as_account = fields.Boolean(load_default=True)
    mailing_address1 = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=256))
    mailing_address2 = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=256))
    mailing_city = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=128))
    mailing_province = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=64))
    mailing_postal_code = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=32))
    risk_same_as_mailing = fields.Boolean(load_default=True)
    risk_address1 = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=256))
    risk_address2 = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=256))
    risk_city = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=128))
    risk_province = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=64))
    risk_postal_code = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=32))


class PolicyRewriteQuoteListSchema(Schema):
    class Meta:
        unknown = RAISE

    coverage_type = fields.String(validate=validate.Length(min=1, max=50))


class PolicyRewriteQuoteInputSchema(Schema):
    """Line-neutral quote fields with contract_data validated by the LOB service."""
    class Meta:
        unknown = RAISE

    insurance_company_id = fields.Integer(required=True, strict=True, validate=validate.Range(min=1))
    line_of_business_id = fields.Integer(required=True, strict=True, validate=validate.Range(min=1))
    commission_agreement_id = fields.Integer(required=True, strict=True, validate=validate.Range(min=1))
    start_date = fields.Date(required=True)
    expiry_date = fields.Date(required=True)
    named_insured_ids = fields.List(
        fields.Integer(strict=True, validate=validate.Range(min=1)),
        required=True, validate=validate.Length(min=1, max=50),
    )
    contract_data = fields.Dict(keys=fields.String(), values=fields.Raw(), required=True)
    contract_type = fields.String(validate=validate.OneOf(["commercial"]))
    policy_information = fields.Nested(RewritePolicyInformationInputSchema)
    policy_number = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=64))
    premium = fields.Decimal(
        allow_none=True, load_default=None, places=2, as_string=False,
        validate=[_validate_finite_decimal, validate.Range(min=0)],
    )
    statement_month = fields.String(
        allow_none=True, load_default=None, validate=validate.Regexp(_STATEMENT_MONTH_PATTERN),
    )
    notes = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=4000))

    @validates_schema
    def validate_dates_and_ids(self, data, **kwargs):
        if data.get("start_date") and data.get("expiry_date") <= data["start_date"]:
            raise MarshmallowValidationError({"expiry_date": ["Expiry must be after the effective date."]})
        member_ids = data.get("named_insured_ids") or []
        if len(member_ids) != len(set(member_ids)):
            raise MarshmallowValidationError({"named_insured_ids": ["Named insureds must not contain duplicates."]})


class PolicyRewriteQuoteUpdateSchema(PolicyRewriteQuoteInputSchema):
    version = fields.Integer(required=True, strict=True, validate=validate.Range(min=1))


class PolicyRewriteAssetCorrectionSchema(Schema):
    class Meta:
        unknown = RAISE

    version = fields.Integer(required=True, strict=True, validate=validate.Range(min=1))
    contract_data = fields.Dict(keys=fields.String(), values=fields.Raw(), required=True)


class PolicyRewriteFinancialInputSchema(Schema):
    class Meta:
        unknown = RAISE

    statement_month = fields.String(
        required=True,
        validate=[validate.Length(equal=7), validate.Regexp(_STATEMENT_MONTH_PATTERN)],
    )


class PolicyRewriteFinancialFinalizeSchema(PolicyRewriteFinancialInputSchema):
    version = fields.Integer(required=True, strict=True, validate=validate.Range(min=1))


class PolicyRewriteAutoIssueSchema(Schema):
    class Meta:
        unknown = RAISE

    version = fields.Integer(required=True, strict=True, validate=validate.Range(min=1))
    # Omitted preserves older callers; null explicitly leaves financials pending.
    financials = fields.Nested(PolicyRewriteFinancialInputSchema, allow_none=True)


class PolicyRewriteAutoQuoteWithdrawSchema(Schema):
    class Meta:
        unknown = RAISE

    version = fields.Integer(required=True, strict=True, validate=validate.Range(min=1))


class PolicyRewriteChangeCommandSchema(Schema):
    class Meta:
        unknown = RAISE

    version = fields.Integer(required=True, strict=True, validate=validate.Range(min=1))


class PolicyRewriteChangeStartSchema(PolicyRewriteChangeCommandSchema):
    effective_at = fields.DateTime(required=True, format="%Y-%m-%dT%H:%M")


class PolicyRewriteChangeUpdateSchema(PolicyRewriteChangeStartSchema):
    named_insured_ids = fields.List(
        fields.Integer(strict=True, validate=validate.Range(min=1)),
        required=True, validate=validate.Length(min=1, max=50),
    )
    contract_data = fields.Dict(keys=fields.String(), values=fields.Raw(), required=True)
    policy_information = fields.Nested(RewritePolicyInformationInputSchema, required=True)
    premium = fields.Decimal(
        required=True, allow_none=True, places=2, as_string=False,
        validate=[_validate_finite_decimal, validate.Range(min=-9999999999.99, max=9999999999.99)],
    )
    notes = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=4000))

    @validates_schema
    def unique_insureds(self, data, **kwargs):
        ids = data["named_insured_ids"]
        if len(ids) != len(set(ids)):
            raise MarshmallowValidationError({"named_insured_ids": ["Named insureds must not contain duplicates."]})


class PolicyRewriteChangeReverseSchema(PolicyRewriteChangeCommandSchema):
    financials = fields.Nested(PolicyRewriteFinancialInputSchema, required=True, allow_none=True)


class PolicyRewriteChangeIssueSchema(PolicyRewriteChangeReverseSchema):
    bound_at = fields.DateTime(allow_none=True, load_default=None, format="%Y-%m-%dT%H:%M")
    generate_change_letter = fields.Boolean(load_default=True)


class PolicyRewriteChangeFinalizeSchema(PolicyRewriteFinancialFinalizeSchema):
    premium = fields.Decimal(
        required=True, places=2, as_string=False,
        validate=[_validate_finite_decimal, validate.Range(min=-9999999999.99, max=9999999999.99)],
    )


class PolicyRewriteCancellationPreviewSchema(PolicyRewriteChangeStartSchema):
    pass


class PolicyRewriteRenewalOptionsSchema(Schema):
    class Meta:
        unknown = RAISE

    insurer_issued_at = fields.DateTime(allow_none=True, load_default=None, format="%Y-%m-%dT%H:%M")


class PolicyRewriteRenewalCreateSchema(PolicyRewriteChangeCommandSchema):
    insurer_issued_at = fields.DateTime(allow_none=True, load_default=None, format="%Y-%m-%dT%H:%M")
    commission_agreement_id = fields.Integer(allow_none=True, load_default=None, strict=True, validate=validate.Range(min=1))
    expiry_date = fields.Date(required=True)
    premium = fields.Decimal(
        required=True, places=2, as_string=False,
        validate=[_validate_finite_decimal, validate.Range(min=0)],
    )


class PolicyRewriteRenewalIssueSchema(PolicyRewriteRenewalCreateSchema):
    financials = fields.Nested(PolicyRewriteFinancialInputSchema, required=True, allow_none=True)


class PolicyRewriteCancellationCreateSchema(PolicyRewriteCancellationPreviewSchema):
    affected_change_ids = fields.List(
        fields.Integer(strict=True, validate=validate.Range(min=1)), required=True,
    )
    premium = fields.Decimal(
        required=True, allow_none=True, places=2, as_string=False,
        validate=[_validate_finite_decimal, validate.Range(min=-9999999999.99, max=9999999999.99)],
    )
    financials = fields.Nested(PolicyRewriteFinancialInputSchema, required=True, allow_none=True)
    bound_at = fields.DateTime(allow_none=True, load_default=None, format="%Y-%m-%dT%H:%M")
    reason = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=4000))


class PolicyRewriteRestorationSchema(PolicyRewriteChangeReverseSchema):
    action = fields.String(required=True, validate=validate.OneOf(["rescind", "reinstate"]))


class PolicyRewriteRenewalCancellationSchema(PolicyRewriteChangeReverseSchema):
    affected_change_ids = fields.List(
        fields.Integer(strict=True, validate=validate.Range(min=1)), required=True,
    )
    bound_at = fields.DateTime(allow_none=True, load_default=None, format="%Y-%m-%dT%H:%M")
    reason = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=4000))


class PolicyRewriteAdjustmentSchema(PolicyRewriteChangeReverseSchema):
    premium = fields.Decimal(
        required=True, places=2, as_string=False,
        validate=[_validate_finite_decimal, validate.Range(min=-9999999999.99, max=9999999999.99)],
    )
    reason = fields.String(required=True, validate=[
        validate.Length(min=1, max=4000), validate.Regexp(r"(?s).*\S.*"),
    ])


class RewriteAutoCoverageCatalogueQuerySchema(Schema):
    effective_date = fields.Date(required=True)
    ownership = fields.String(
        load_default="owned", validate=validate.OneOf(["owned", "leased", "financed"]),
    )

    @pre_load
    def require_iso_date(self, data, **kwargs):
        value = data.get("effective_date")
        if value is not None and (
            not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value)
        ):
            raise MarshmallowValidationError({
                "effective_date": ["Use a calendar date in YYYY-MM-DD format."],
            })
        return data

    @validates_schema
    def validate_supported_period(self, data, **kwargs):
        from app.services.policy.rewrite_auto.coverage_catalogue import MINIMUM_EFFECTIVE_DATE

        if data["effective_date"] < MINIMUM_EFFECTIVE_DATE:
            raise MarshmallowValidationError({
                "effective_date": ["This catalogue supports June 1, 2016 onward."],
            })
