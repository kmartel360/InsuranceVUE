"""Coded commercial core, independent of builder-form contracts."""

from copy import deepcopy

from marshmallow import RAISE, Schema, ValidationError, fields, validate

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


class CommercialContractSchema(Schema):
    class Meta:
        unknown = RAISE

    commercial_schema_version = fields.Integer(strict=True, required=True, validate=validate.Equal(1))
    broker_declaration = fields.Nested(
        BrokerDeclarationSchema, load_default=lambda: BrokerDeclarationSchema().load({}),
    )
    credit_consent = fields.Nested(CreditConsentSchema, load_default=lambda: CreditConsentSchema().load({}))
    postal_address = fields.Nested(
        CommercialAddressSchema, load_default=lambda: CommercialAddressSchema().load({}),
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
