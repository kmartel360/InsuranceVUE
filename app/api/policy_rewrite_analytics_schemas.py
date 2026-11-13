"""Query validation for rewrite reporting endpoints."""

from marshmallow import Schema, fields, pre_load, validate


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


class RewriteDashboardStatsQuerySchema(Schema):
    months = fields.List(
        fields.String(validate=validate.Regexp(r"^\d{4}-(0[1-9]|1[0-2])$")),
        required=True,
        validate=validate.Length(min=1, max=36),
    )

    @pre_load
    def split_months(self, data, **kwargs):
        raw = data.get("months")
        if isinstance(raw, str):
            return {**data, "months": [month.strip() for month in raw.split(",") if month.strip()]}
        return data


class RewriteCommissionTrendQuerySchema(Schema):
    months = fields.Integer(load_default=6, validate=validate.Range(min=1, max=24))


class RewriteReconcileSchema(Schema):
    reconciled = fields.Boolean(required=True)
