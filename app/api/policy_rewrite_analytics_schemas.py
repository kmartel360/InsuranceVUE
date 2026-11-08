"""Query validation for rewrite reporting endpoints."""

from marshmallow import Schema, fields, validate


class RewriteEarningsQuerySchema(Schema):
    fiscal_year = fields.Integer(
        required=True,
        validate=validate.Range(min=2000, max=2100),
    )


class RewriteEarningsMonthQuerySchema(Schema):
    month = fields.String(
        required=True,
        validate=validate.Regexp(r"^\d{4}-(0[1-9]|1[0-2])$"),
    )


class RewriteBookOfBusinessQuerySchema(Schema):
    active_only = fields.Boolean(load_default=True)
