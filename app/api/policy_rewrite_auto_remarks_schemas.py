"""Optional recorded application remarks; never purchase or decline coverage."""

from marshmallow import Schema, ValidationError, fields, validate, validates_schema


def _text(maximum=5000):
    return fields.String(allow_none=True, validate=validate.Length(max=maximum))


def _applicability():
    return fields.String(allow_none=True, validate=validate.OneOf(("applicable", "not_applicable")))


def _discussion(first="applicable"):
    return fields.String(allow_none=True, validate=validate.OneOf((first, "declined", "does_not_qualify")))


class RewriteAutoOtherOperatorSchema(Schema):
    name = _text(255)
    relationship = _text(255)
    licence_number = _text(100)
    insurance_company = _text(255)
    policy_number = _text(128)
    expiry_date = fields.Date(allow_none=True)


class RewriteAutoCoverageDiscussionSchema(Schema):
    collision = _discussion()
    comprehensive = _discussion()
    all_perils = _discussion()
    opcf_43 = _discussion()
    loss_of_use = _discussion()
    opcf27 = _discussion()
    accident_forgiveness = _discussion()
    conviction_protection = _discussion()
    telematics = _discussion("accepted")


class RewriteAutoVehicleRemarksSchema(Schema):
    vehicle_key = fields.String(required=True, validate=validate.Length(min=1, max=64))
    pleasure_use = _applicability()
    pleasure_reason = _text()
    business_use = _applicability()
    business_percentage = fields.Float(allow_none=True, validate=validate.Range(min=0, max=100))
    business_use_type = _text()
    coverage_discussions = fields.Nested(RewriteAutoCoverageDiscussionSchema)


class RewriteAutoApplicationRemarksSchema(Schema):
    underwriter_name = _text(255)
    referral_reason = _text()
    account_executive = _text(255)
    bound_date = fields.Date(allow_none=True)
    bound_time = fields.String(allow_none=True, validate=validate.Regexp(r"^(?:[01][0-9]|2[0-3]):[0-5][0-9]$"))
    insured_relationship = _text()
    home_cross_file = _applicability()
    home_policy_number = _text(128)
    payment_method = fields.String(allow_none=True, validate=validate.OneOf(("full_pay", "monthly")))
    ownership_reviewed = fields.Boolean(allow_none=True)
    company_approval = fields.String(allow_none=True, validate=validate.OneOf(("yes", "no", "not_applicable")))
    company_approval_explanation = _text()
    opcf28a = _applicability()
    opcf28a_details = _text()
    non_payment_history = _applicability()
    non_payment_details = _text()
    autoplus_other_operators = _applicability()
    autoplus_operators = fields.List(fields.Nested(RewriteAutoOtherOperatorSchema), validate=validate.Length(max=200))
    household_other_operators = _applicability()
    household_operators = fields.List(fields.Nested(RewriteAutoOtherOperatorSchema), validate=validate.Length(max=200))
    spouse_unlicensed = _applicability()
    spouse_unlicensed_reason = _text()
    commercial_ridesharing = _applicability()
    commercial_ridesharing_details = _text()
    vehicle_records = fields.List(fields.Nested(RewriteAutoVehicleRemarksSchema), validate=validate.Length(max=100))

    @validates_schema
    def distinct_vehicle_records(self, data, **kwargs):
        keys = [record["vehicle_key"] for record in data.get("vehicle_records", [])]
        if len(keys) != len(set(keys)):
            raise ValidationError({"vehicle_records": ["Record each vehicle only once."]})
