"""Request contracts for the rewrite renewal pipeline."""

from datetime import datetime

from marshmallow import RAISE, Schema, ValidationError, fields, validate, validates_schema

from app.services.policy.rewrite_renewal_pipeline_service import RENEWAL_STATUSES


class RewriteRenewalPipelineQuerySchema(Schema):
    class Meta:
        unknown = RAISE

    month = fields.String(validate=validate.Regexp(r"^\d{4}-(0[1-9]|1[0-2])$"))
    window = fields.String(validate=validate.OneOf(["30", "60", "90"]))

    @validates_schema
    def validate_range(self, data, **kwargs):
        month = data.get("month")
        window = data.get("window")
        if bool(month) == bool(window):
            raise ValidationError("Provide exactly one of month or window.")
        if month:
            try:
                start = datetime.strptime(month, "%Y-%m").date()
            except ValueError as error:
                raise ValidationError({"month": ["Use a valid YYYY-MM month."]}) from error
            if start.year >= 9999:
                raise ValidationError({"month": ["Choose a year before 9999."]})


class RewriteRenewalPipelineStatusSchema(Schema):
    class Meta:
        unknown = RAISE

    version = fields.Integer(required=True, strict=True, validate=validate.Range(min=1))
    renewal_status = fields.String(required=True, validate=validate.OneOf(RENEWAL_STATUSES))
