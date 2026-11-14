"""Prospect identity commands paired with a rewrite-only quote."""

from marshmallow import RAISE, Schema, fields, validate

from .schemas import ProspectAutoQuoteIntakeSchema
from .policy_rewrite_schemas import PolicyRewriteQuoteInputSchema


class RewriteProspectQuoteIntakeSchema(ProspectAutoQuoteIntakeSchema):
    class Meta:
        unknown = RAISE
        fields = (
            "existing_customer_code", "account_name", "members",
            "named_insured_key", "driver_member_keys", "coverage_type", "quote",
        )

    coverage_type = fields.String(required=True, validate=validate.OneOf(["auto", "home"]))
    quote = fields.Nested(
        PolicyRewriteQuoteInputSchema(exclude=("named_insured_ids",)),
        required=True,
    )


class RewriteProspectQuoteOptionsSchema(Schema):
    class Meta:
        unknown = RAISE

    coverage_type = fields.String(required=True, validate=validate.OneOf(["auto", "home"]))
    start_date = fields.Date(required=True)
    existing_customer_code = fields.String(
        validate=validate.Regexp(r"^[0-9]{6}$"),
    )
