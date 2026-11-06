from decimal import Decimal
from datetime import date
import re

from marshmallow import Schema, fields, validate, validates_schema, ValidationError as MarshmallowValidationError, pre_load, post_dump, EXCLUDE, INCLUDE, RAISE
from app.extensions import ma
import models


_STATEMENT_MONTH_PATTERN = r"^[0-9]{4}-(0[1-9]|1[0-2])$"
_VALID_TX_TYPES = set(models.PolicyTransaction.TRANSACTION_TYPES)


class AutoCoverageCatalogueQuerySchema(Schema):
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
        from app.services.auto_policy.coverage_catalogue import MINIMUM_EFFECTIVE_DATE

        if data["effective_date"] < MINIMUM_EFFECTIVE_DATE:
            raise MarshmallowValidationError({
                "effective_date": ["This catalogue supports June 1, 2016 onward."],
            })


class SocialPostDraftInputSchema(Schema):
    title = fields.String(required=True, validate=validate.Length(min=1, max=180))
    caption = fields.String(load_default='', validate=validate.Length(max=5000))
    platforms = fields.List(
        fields.String(validate=validate.OneOf(['facebook', 'instagram'])),
        required=True, validate=validate.Length(min=1, max=2),
    )
    asset_id = fields.Integer(allow_none=True, load_default=None)
    status = fields.String(load_default='draft', validate=validate.OneOf(['draft', 'ready']))

    @pre_load
    def normalize_title(self, data, **kwargs):
        if isinstance(data, dict) and isinstance(data.get('title'), str):
            data = dict(data)
            data['title'] = data['title'].strip()
        return data

    @validates_schema
    def validate_platforms_unique(self, data, **kwargs):
        platforms = data.get('platforms') or []
        if len(platforms) != len(set(platforms)):
            raise MarshmallowValidationError({'platforms': ['Platforms must not contain duplicates.']})


class SocialPostPublishSchema(Schema):
    published_url = fields.Url(allow_none=True, load_default=None, schemes=['http', 'https'])


class SocialBrandProfileSchema(Schema):
    business_name = fields.String(load_default='', validate=validate.Length(max=120))
    broker_name = fields.String(load_default='', validate=validate.Length(max=120))
    tagline = fields.String(load_default='', validate=validate.Length(max=180))
    email = fields.String(load_default='', validate=validate.Length(max=254))
    phone = fields.String(load_default='', validate=validate.Length(max=50))
    website = fields.String(load_default='', validate=validate.Length(max=255))
    primary_color = fields.String(load_default='#152638', validate=validate.Regexp(r'^#[0-9a-fA-F]{6}$'))
    secondary_color = fields.String(load_default='#009ddc', validate=validate.Regexp(r'^#[0-9a-fA-F]{6}$'))
    guidelines = fields.String(load_default='', validate=validate.Length(max=1500))
    logo_asset_id = fields.Integer(allow_none=True, load_default=None, validate=validate.Range(min=1))


class SocialImageGenerationSchema(Schema):
    prompt = fields.String(required=True, validate=validate.Length(min=10, max=1500))
    format = fields.String(required=True, validate=validate.OneOf(['square', 'portrait']))
    apply_branding = fields.Boolean(load_default=True)


class CopilotCampaignBriefSchema(Schema):
    brief = fields.String(required=True, validate=validate.Length(min=4, max=500))
    audience = fields.String(
        required=True,
        validate=validate.OneOf(['home', 'auto', 'commercial', 'general']),
    )
    platforms = fields.List(
        fields.String(validate=validate.OneOf(['facebook', 'instagram'])),
        required=True,
        validate=validate.Length(min=1, max=2),
    )
    tone = fields.String(
        load_default='professional',
        validate=validate.OneOf(['professional', 'friendly', 'educational']),
    )

    @pre_load
    def normalize_brief(self, data, **kwargs):
        if isinstance(data, dict) and isinstance(data.get('brief'), str):
            data = dict(data)
            data['brief'] = data['brief'].strip()
        return data

    @validates_schema
    def validate_platforms_unique(self, data, **kwargs):
        platforms = data.get('platforms') or []
        if len(platforms) != len(set(platforms)):
            raise MarshmallowValidationError({'platforms': ['Platforms must not contain duplicates.']})


class PhoneEntrySchema(Schema):
    type = fields.String(required=True, validate=validate.Length(min=1, max=64))
    number = fields.String(required=True, validate=validate.Length(min=1, max=64))
    is_primary = fields.Boolean()


class EmailEntrySchema(Schema):
    type = fields.String(required=True, validate=validate.Length(min=1, max=64))
    email = fields.Email(required=True, validate=validate.Length(max=254))
    is_primary = fields.Boolean()


class AddressEntrySchema(Schema):
    type = fields.String(required=True, validate=validate.OneOf(["mailing", "home", "billing", "other"]))
    is_primary = fields.Boolean()
    address1 = fields.String(allow_none=True, validate=validate.Length(max=256))
    address2 = fields.String(allow_none=True, validate=validate.Length(max=256))
    city = fields.String(allow_none=True, validate=validate.Length(max=128))
    province = fields.String(allow_none=True, validate=validate.Length(max=64))
    postal_code = fields.String(allow_none=True, validate=validate.Length(max=32))


class _CompleteNested(fields.Nested):
    def _deserialize(self, value, attr, data, partial=None, **kwargs):
        return super()._deserialize(value, attr, data, partial=False, **kwargs)


def _validate_finite_decimal(value):
    if not value.is_finite():
        raise MarshmallowValidationError("Must be a finite decimal value.")


def _normalize_transaction_types(data, **kwargs):
    if not isinstance(data, dict) or not isinstance(data.get("transaction_types"), str):
        return data
    normalized = dict(data)
    normalized["transaction_types"] = ",".join(
        token.strip().upper() for token in normalized["transaction_types"].split(",")
    )
    return normalized


def _validate_transaction_types(raw):
    if not raw:
        return
    types = [token.strip() for token in raw.split(",")]
    invalid = set(types) - _VALID_TX_TYPES
    if invalid:
        raise MarshmallowValidationError(
            f"Unknown transaction type(s): {', '.join(sorted(invalid))}"
        )
    if len(types) != len(set(types)):
        raise MarshmallowValidationError("Transaction types must not contain duplicates.")


def _normalize_statement_month(data, **kwargs):
    if not isinstance(data, dict):
        return data
    raw = data.get("statement_month")
    if raw is None:
        return data
    normalized = dict(data)
    if isinstance(raw, date):
        normalized["statement_month"] = raw.isoformat()[:7]
        return normalized
    if isinstance(raw, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}", raw):
        if not re.fullmatch(r"[0-9]{4}-(0[1-9]|1[0-2])", raw):
            raise MarshmallowValidationError({
                "statement_month": ["Must be a valid calendar month (YYYY-MM)."]
            })
        normalized["statement_month"] = raw
        return normalized
    if isinstance(raw, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", raw):
        try:
            normalized["statement_month"] = date.fromisoformat(raw).isoformat()[:7]
            return normalized
        except ValueError as err:
            raise MarshmallowValidationError({
                "statement_month": ["Must be a valid date (YYYY-MM-DD)."]
            }) from err
    raise MarshmallowValidationError({
        "statement_month": ["Must be a valid month (YYYY-MM) or date (YYYY-MM-DD)."]
    })



class MemberRelationshipTypeSchema(ma.SQLAlchemySchema):
    class Meta:
        model = models.MemberRelationshipType
        load_instance = True

    id          = ma.auto_field(dump_only=True)
    code        = ma.auto_field(required=True, validate=validate.Length(min=1, max=64))
    label       = ma.auto_field(required=True, validate=validate.Length(min=1, max=128))
    member_type = ma.auto_field(required=True, validate=validate.OneOf(['insured', 'contact', 'both']))
    is_active   = ma.auto_field(load_default=True)
    sort_order  = ma.auto_field(load_default=0)


class AccountMemberSchema(ma.SQLAlchemySchema):
    """Global Member identity fields (shared across every account/policy this
    member is linked to). Role/relationship/primary-status are now scoped
    per-account on AccountMemberLink — see AccountMemberLinkSchema below.
    The legacy relationship/is_primary columns still exist on the model for
    data-safety during the transition, but are dump_only here since they no
    longer reflect authoritative state for members linked to more than one
    account. `customer_code` and the stored `is_driver_only` column were
    dropped entirely (see design_docs/members/MEMBERS_MODULE_AUDIT.md
    findings #3-5); `member_type` is now computed from active
    AccountMemberLink rows via AccountMember.primary_member_type (entity >
    insured > contact priority) instead of read from a stale, dual-written
    column.
    """
    class Meta:
        model = models.AccountMember
        load_instance = True

    id            = ma.auto_field(dump_only=True)
    version       = fields.Integer(dump_only=True, attribute='_version')
    member_type   = fields.Method('get_member_type', dump_only=True)
    relationship  = ma.auto_field(dump_only=True)    # deprecated — see AccountMemberLink.relationship
    company_name  = ma.auto_field(validate=validate.Length(max=128))
    first_name    = ma.auto_field(validate=validate.Length(max=64))
    last_name     = ma.auto_field(validate=validate.Length(max=64))
    dob           = ma.auto_field()
    phones        = fields.List(
        _CompleteNested(PhoneEntrySchema), allow_none=True, load_default=list
    )
    emails        = fields.List(
        _CompleteNested(EmailEntrySchema), allow_none=True, load_default=list
    )
    addresses     = fields.List(
        _CompleteNested(AddressEntrySchema), allow_none=True, load_default=list
    )
    is_primary    = ma.auto_field(dump_only=True)    # deprecated — see AccountMemberLink.is_primary
    notes         = ma.auto_field()
    google_contact_id = ma.auto_field(dump_only=True)
    created_at    = ma.auto_field(dump_only=True)
    updated_at    = ma.auto_field(dump_only=True)

    def get_member_type(self, obj):
        return obj.primary_member_type


class AccountMemberLinkSchema(ma.SQLAlchemySchema):
    """Per-account association of a global Member to a Client (account).
    member_type ('insured' | 'contact' | 'entity') and relationship/is_primary
    are scoped to THIS account — the same member can have a different
    member_type on a different account (e.g. insured on their own account,
    contact/dependent on their parents')."""
    class Meta:
        model = models.AccountMemberLink
        load_instance = True

    id            = ma.auto_field(dump_only=True)
    customer_code = ma.auto_field(dump_only=True)
    member_id     = ma.auto_field(dump_only=True)
    member_type   = ma.auto_field(required=True, validate=validate.OneOf(['insured', 'contact', 'entity']))
    relationship  = ma.auto_field(validate=validate.Length(max=64))
    is_primary    = ma.auto_field(load_default=False)
    end_date      = ma.auto_field(dump_only=True)
    created_at    = ma.auto_field(dump_only=True)
    updated_at    = ma.auto_field(dump_only=True)


class MemberProfileUpdateSchema(AccountMemberSchema):
    class Meta(AccountMemberSchema.Meta):
        load_instance = False


class MemberLinkUpdateSchema(AccountMemberLinkSchema):
    class Meta(AccountMemberLinkSchema.Meta):
        load_instance = False


class MemberLinkCreationSchema(MemberLinkUpdateSchema):
    member_id = fields.Integer(strict=True, allow_none=True, validate=validate.Range(min=1))


class AccountMemberCreateCommandSchema(Schema):
    class Meta:
        unknown = RAISE

    member_id = fields.Integer(strict=True, allow_none=True, validate=validate.Range(min=1))
    member_type = fields.String(
        required=True, validate=validate.OneOf(['insured', 'contact', 'entity']),
    )
    relationship = fields.String(allow_none=True, validate=validate.Length(max=64))
    is_primary = fields.Boolean(load_default=False)
    company_name = fields.String(allow_none=True, validate=validate.Length(max=128))
    first_name = fields.String(allow_none=True, validate=validate.Length(max=64))
    last_name = fields.String(allow_none=True, validate=validate.Length(max=64))
    dob = fields.Date(allow_none=True)
    phones = fields.List(_CompleteNested(PhoneEntrySchema), allow_none=True)
    emails = fields.List(_CompleteNested(EmailEntrySchema), allow_none=True)
    addresses = fields.List(_CompleteNested(AddressEntrySchema), allow_none=True)
    notes = fields.String(allow_none=True)


class AccountMergeSchema(Schema):
    dry_run = fields.Boolean(load_default=False)
    preview_token = fields.String(validate=validate.Regexp(r"^[0-9a-f]{64}$"))
    target_version = fields.Integer(strict=True, validate=validate.Range(min=1))
    source_version = fields.Integer(strict=True, validate=validate.Range(min=1))


class MemberMergeSchema(Schema):
    duplicate_id = fields.Integer(strict=True, required=True, validate=validate.Range(min=1))
    survivor_version = fields.Integer(strict=True, required=True, validate=validate.Range(min=1))
    duplicate_version = fields.Integer(strict=True, required=True, validate=validate.Range(min=1))
    overrides = fields.Nested(
        AccountMemberSchema(
            only=("company_name", "first_name", "last_name", "dob", "notes"), load_instance=False,
        ),
        load_default=dict,
    )
    primary_choices = fields.Dict(
        keys=fields.String(validate=validate.OneOf(["phones", "emails", "addresses"])),
        values=fields.Integer(strict=True, validate=validate.Range(min=0)),
        load_default=dict,
    )
    preview_token = fields.String(validate=validate.Regexp(r"^[0-9a-f]{64}$"))


class PolicyInsuredSchema(ma.SQLAlchemySchema):
    class Meta:
        model = models.PolicyInsured
        load_instance = True

    id        = ma.auto_field(dump_only=True)
    policy_id = ma.auto_field(dump_only=True)
    member_id = ma.auto_field(required=True)
    role      = ma.auto_field(load_default='named_insured',
                              validate=validate.OneOf(['named_insured', 'secondary_insured']))
    # Nested member summary for read responses
    member    = fields.Nested(AccountMemberSchema, dump_only=True)


class PolicyInsuredReplacementSchema(Schema):
    version = fields.Integer(strict=True, validate=validate.Range(min=1))
    member_ids = fields.List(
        fields.Integer(strict=True, validate=validate.Range(min=1)), required=True,
    )

    @validates_schema
    def validate_unique_members(self, data, **kwargs):
        member_ids = data["member_ids"]
        if len(member_ids) != len(set(member_ids)):
            raise MarshmallowValidationError({
                "member_ids": ["Member IDs must be unique."]
            })

    @validates_schema
    def validate_unique_members(self, data, **kwargs):
        ids = data["member_ids"]
        if len(ids) != len(set(ids)):
            raise MarshmallowValidationError("Member IDs must be unique.", field_name="member_ids")


class AccountSchema(ma.SQLAlchemySchema):
    class Meta:
        model = models.Account
        load_instance = True
        unknown = EXCLUDE

    version = fields.Integer(dump_only=True, attribute='_version')

    customer_code = ma.auto_field(required=True, validate=validate.Length(equal=6))
    customer_type = ma.auto_field(validate=validate.OneOf(['personal', 'commercial']))
    name = ma.auto_field(required=True, validate=validate.Length(min=1, max=128))
    contact = ma.auto_field()
    
    # JSON array fields (sole source of truth for phone/email contact info)
    phones = fields.List(_CompleteNested(PhoneEntrySchema), allow_none=True)
    emails = fields.List(_CompleteNested(EmailEntrySchema), allow_none=True)
    
    # Helper properties for easy access
    primary_phone = fields.String(dump_only=True)
    primary_email = fields.String(dump_only=True)
    
    address1 = ma.auto_field()
    address2 = ma.auto_field()
    city = ma.auto_field()
    province = ma.auto_field()
    postal_code = ma.auto_field()
    notes = ma.auto_field()
    active = ma.auto_field()
    policy_rewrite_enabled = ma.auto_field(dump_only=True)
    policy_rewrite_available = fields.Method(
        "get_policy_rewrite_available", dump_only=True
    )
    policy_rewrite_global_enabled = fields.Method(
        "get_policy_rewrite_global_enabled", dump_only=True
    )
    is_prospect = ma.auto_field()
    lifecycle_status = ma.auto_field()
    source = ma.auto_field()
    prospect_stage = ma.auto_field()
    converted_from_prospect_id = ma.auto_field()
    do_not_solicit = ma.auto_field()
    follow_up_date = ma.auto_field()
    estimated_annual_premium = ma.auto_field(
        validate=[_validate_finite_decimal, validate.Range(min=0)]
    )
    created_at = ma.auto_field(dump_only=True)
    updated_at = ma.auto_field(dump_only=True)

    # Broker ownership
    brokerage_id    = fields.Integer(strict=True, allow_none=True, validate=validate.Range(min=1))
    branch_id       = fields.Integer(strict=True, allow_none=True, validate=validate.Range(min=1))
    writing_user_id = fields.Integer(strict=True, allow_none=True, validate=validate.Range(min=1))

    # Optional nested relationships - only included when explicitly requested via 'only' parameter
    # NOTE: 'policies' here is deliberately mapped to the `policy_terms` model
    # attribute (one row per term) to preserve the existing API contract —
    # `Account.policies` itself is now the identity-level (one row per
    # renewal chain) relationship after the Policy/PolicyTerm rename.
    policies = fields.Method('get_policies', dump_only=True)
    account_members = fields.Nested('AccountMemberSchema', many=True, dump_only=True)
    
    # Calculated fields - only computed when requested
    total_premium = fields.Method('calculate_total_premium', dump_only=True)
    total_premium_formatted = fields.Method('format_total_premium', dump_only=True)
    total_commission = fields.Method('calculate_total_commission', dump_only=True)
    total_commission_formatted = fields.Method('format_total_commission', dump_only=True)
    
    def calculate_total_premium(self, obj):
        """Calculate total premium from active issued policies (excludes quotes)"""
        if not hasattr(obj, 'policy_terms') or not obj.policy_terms:
            return 0.0
        total = sum(
            float(p.latest_premium if p.latest_premium is not None else p.premium if p.premium is not None else 0)
            for p in obj.policy_terms
            if p.is_active and p.issued_at is not None
        )
        return round(total, 2)

    def get_policy_rewrite_available(self, obj):
        from app.services.policy.rewrite_rollout import is_policy_rewrite_available

        return is_policy_rewrite_available(obj)

    def get_policy_rewrite_global_enabled(self, obj):
        from app.services.policy.rewrite_rollout import is_policy_rewrite_globally_enabled

        return is_policy_rewrite_globally_enabled()

    def __init__(self, *args, include_events=False, **kwargs):
        self.include_policy_events = include_events
        super().__init__(*args, **kwargs)

    def get_policies(self, obj):
        terms = getattr(obj, 'policy_terms', None)
        if terms is None:
            return None
        from app.utils.query_optimization import load_commercial_coverage_flags

        load_commercial_coverage_flags(terms)
        return PolicyListSchema(
            many=True, include_events=self.include_policy_events,
        ).dump(terms)
    
    def format_total_premium(self, obj):
        """Format total premium as currency"""
        total = self.calculate_total_premium(obj)
        return f"${total:,.2f}"
    
    def calculate_total_commission(self, obj):
        """Calculate total commission from active issued policies (excludes quotes)"""
        if not hasattr(obj, 'policy_terms') or not obj.policy_terms:
            return 0.0
        total = sum(
            float(p.actual_commission or 0)
            for p in obj.policy_terms
            if p.is_active and p.actual_commission and p.issued_at is not None
        )
        return round(total, 2)
    
    def format_total_commission(self, obj):
        """Format total commission as currency"""
        total = self.calculate_total_commission(obj)
        return f"${total:,.2f}"


class AccountUpdateInputSchema(AccountSchema):
    class Meta(AccountSchema.Meta):
        load_instance = False


class AccountCreateSchema(AccountSchema):
    class Meta(AccountSchema.Meta):
        load_instance = False

    members = fields.List(
        fields.Nested(AccountMemberCreateCommandSchema), load_default=list,
    )


class ProspectAutoQuoteMemberCommandSchema(Schema):
    class Meta:
        unknown = RAISE

    key = fields.String(required=True, validate=validate.Regexp(r"^[A-Za-z0-9_-]{1,64}$"))
    member_id = fields.Integer(strict=True, allow_none=True, load_default=None, validate=validate.Range(min=1))
    first_name = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=64))
    last_name = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=64))
    dob = fields.Date(allow_none=True, load_default=None)
    relationship = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=64))

    @validates_schema
    def validate_identity_source(self, data, **kwargs):
        if data.get("member_id") is not None:
            if any(data.get(field) for field in ("first_name", "last_name", "dob")):
                raise MarshmallowValidationError({
                    "member_id": ["Choose an existing Member or provide a new profile, not both."]
                })
        elif not (data.get("first_name") or data.get("last_name")):
            raise MarshmallowValidationError({
                "first_name": ["Enter a name or select an existing Member."]
            })


class ProspectAutoQuoteIntakeSchema(Schema):
    class Meta:
        unknown = RAISE

    existing_customer_code = fields.String(
        allow_none=True, load_default=None, validate=validate.Regexp(r"^[0-9]{6}$"),
    )
    account_name = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=128))
    members = fields.List(
        fields.Nested(ProspectAutoQuoteMemberCommandSchema),
        required=True, validate=validate.Length(min=1, max=50),
    )
    named_insured_key = fields.String(required=True, validate=validate.Regexp(r"^[A-Za-z0-9_-]{1,64}$"))
    driver_member_keys = fields.List(
        fields.String(validate=validate.Regexp(r"^[A-Za-z0-9_-]{1,64}$")),
        load_default=list, validate=validate.Length(max=50),
    )
    extracted = fields.Dict(required=True, keys=fields.String(), values=fields.Raw())
    start_date = fields.Date(allow_none=True, load_default=None)
    expiry_date = fields.Date(allow_none=True, load_default=None)
    premium = fields.Decimal(
        allow_none=True, load_default=None, places=2, as_string=False,
        validate=[_validate_finite_decimal, validate.Range(min=0)],
    )
    insurer_name = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=255))
    insurance_company_id = fields.Integer(
        strict=True, allow_none=True, load_default=None, validate=validate.Range(min=1),
    )
    line_of_business_id = fields.Integer(
        strict=True, allow_none=True, load_default=None, validate=validate.Range(min=1),
    )

    @validates_schema
    def validate_import_references(self, data, **kwargs):
        members = data.get("members") or []
        keys = [member["key"] for member in members]
        if len(keys) != len(set(keys)):
            raise MarshmallowValidationError({"members": ["Member keys must be unique."]})

        by_key = {member["key"]: member for member in members}
        insured_key = data.get("named_insured_key")
        driver_keys = data.get("driver_member_keys") or []
        if insured_key not in by_key:
            raise MarshmallowValidationError({
                "named_insured_key": ["Select a Member for the named insured."]
            })
        if any(key not in by_key for key in driver_keys):
            raise MarshmallowValidationError({
                "driver_member_keys": ["Every imported driver must resolve to a Member."]
            })
        if len(driver_keys) != len(set(driver_keys)):
            raise MarshmallowValidationError({
                "driver_member_keys": ["Each imported driver must resolve to a distinct Member."]
            })
        if len({member["member_id"] for member in members if member.get("member_id") is not None}) != sum(
            member.get("member_id") is not None for member in members
        ):
            raise MarshmallowValidationError({
                "members": ["A Member cannot be selected more than once."]
            })
        if set(keys) != {insured_key, *driver_keys}:
            raise MarshmallowValidationError({
                "members": ["Remove people who are not the named insured or an imported driver."]
            })
        if not data.get("existing_customer_code") and not (data.get("account_name") or "").strip():
            raise MarshmallowValidationError({
                "account_name": ["An account name is required when creating a prospect."]
            })
        if data.get("start_date") and data.get("expiry_date") and data["expiry_date"] <= data["start_date"]:
            raise MarshmallowValidationError({
                "expiry_date": ["Expiry must be after the effective date."]
            })


class AccountPolicyRewriteEnrollmentSchema(Schema):
    class Meta:
        unknown = RAISE

    enabled = fields.Boolean(required=True)
    version = fields.Integer(required=True, strict=True, validate=validate.Range(min=1))


class RewriteAutoCoverageInputSchema(Schema):
    coverage_code = fields.String(
        required=True,
        validate=validate.OneOf([
            "tpl", "accident_benefits", "dcpd", "uninsured", "collision",
            "comprehensive", "all_perils", "specified_perils", "loss_of_use",
            "opcf27",
            "opcf_44", "opcf_5a", "opcf_23a", "opcf_43", "opcf_28a",
            "conviction_protection", "accident_forgiveness", "opcf48",
        ]),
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
    endorsements = fields.List(
        fields.Dict(keys=fields.String(), values=fields.String()),
        load_default=list,
    )
    notes = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=2000))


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


class AutoDriverAssignmentSchema(Schema):
    vehicle_key = fields.String(required=True, validate=validate.Length(min=1, max=64))
    role = fields.String(
        required=True, validate=validate.OneOf(["principal", "secondary", "occasional", "excluded"]),
    )


class AutoDriverSuspensionSchema(Schema):
    date = fields.Date(allow_none=True, load_default=None)
    description = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=1000))
    duration_months = fields.Integer(allow_none=True, load_default=None, validate=validate.Range(min=0))
    reinstate_date = fields.Date(allow_none=True, load_default=None)

    @validates_schema
    def validate_dates(self, data, **kwargs):
        if data.get("date") and data.get("reinstate_date") and data["reinstate_date"] < data["date"]:
            raise MarshmallowValidationError({"reinstate_date": ["Reinstatement cannot precede suspension."]})


class AutoDriverDetailsSchema(Schema):
    suspensions = fields.List(fields.Nested(AutoDriverSuspensionSchema), validate=validate.Length(max=200))
    vehicle_assignments = fields.List(
        fields.Nested(AutoDriverAssignmentSchema), allow_none=True, validate=validate.Length(max=100),
    )


class RewriteAutoDriverInputSchema(AutoDriverDetailsSchema):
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


class PolicyRewriteAutoQuoteInputSchema(Schema):
    class Meta:
        unknown = RAISE

    insurance_company_id = fields.Integer(required=True, strict=True, validate=validate.Range(min=1))
    line_of_business_id = fields.Integer(required=True, strict=True, validate=validate.Range(min=1))
    commission_agreement_id = fields.Integer(required=True, strict=True, validate=validate.Range(min=1))
    start_date = fields.Date(required=True)
    expiry_date = fields.Date(required=True)
    named_insured_ids = fields.List(
        fields.Integer(strict=True, validate=validate.Range(min=1)),
        required=True,
        validate=validate.Length(min=1, max=50),
    )
    auto_contract = fields.Nested(RewriteAutoContractInputSchema, required=True)
    policy_information = fields.Nested(RewritePolicyInformationInputSchema)
    policy_number = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=64))
    premium = fields.Decimal(
        allow_none=True, load_default=None, places=2, as_string=False,
        validate=[_validate_finite_decimal, validate.Range(min=0)],
    )
    statement_month = fields.String(
        allow_none=True, load_default=None, validate=validate.Regexp(_STATEMENT_MONTH_PATTERN)
    )
    billing_type = fields.String(
        load_default="company_bill",
        validate=validate.OneOf(["company_bill", "agency_bill"]),
    )
    notes = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=4000))

    @validates_schema
    def validate_dates_and_ids(self, data, **kwargs):
        if data.get("start_date") and data.get("expiry_date") <= data["start_date"]:
            raise MarshmallowValidationError({
                "expiry_date": ["Expiry must be after the effective date."]
            })
        member_ids = data.get("named_insured_ids") or []
        if len(member_ids) != len(set(member_ids)):
            raise MarshmallowValidationError({
                "named_insured_ids": ["Named insureds must not contain duplicates."]
            })


class PolicyRewriteAutoQuoteUpdateSchema(PolicyRewriteAutoQuoteInputSchema):
    version = fields.Integer(required=True, strict=True, validate=validate.Range(min=1))


class PolicySchema(ma.SQLAlchemySchema):
    class Meta:
        model = models.PolicyTerm
        load_instance = True
        unknown = RAISE

    id = ma.auto_field(dump_only=True)
    version = fields.Integer(dump_only=True, attribute='_version')
    client_customer_code = ma.auto_field(required=True, validate=validate.Length(equal=6))
    policy_number = ma.auto_field(required=True, validate=validate.Length(min=1, max=64))
    line_of_business_id = ma.auto_field()
    line_of_business = fields.Method('get_line_of_business', dump_only=True)
    start_date = ma.auto_field(required=True)
    expiry_date = ma.auto_field()
    is_renewal = ma.auto_field(dump_only=True)
    term_type = ma.auto_field(dump_only=True)
    premium = ma.auto_field(validate=_validate_finite_decimal)
    latest_premium = ma.auto_field(dump_only=True)
    is_active = ma.auto_field(dump_only=True)
    commission_rate = ma.auto_field(
        validate=[_validate_finite_decimal, validate.Range(min=0, max=1)]
    )
    last_statement_date = ma.auto_field(dump_only=True)
    policy_status = ma.auto_field(dump_only=True)
    renewal_status = ma.auto_field(validate=validate.OneOf(['pending', 'contacted', 'quoted', 'renewed', 'lost', 'non_renewed']))
    cancellation_date = ma.auto_field(dump_only=True)
    issued_at = ma.auto_field(dump_only=True)
    insurance_company_id = ma.auto_field()
    insurance_company = fields.Method('get_insurance_company', dump_only=True)
    actual_commission = ma.auto_field(dump_only=True)
    has_commercial_coverage = fields.Method('get_has_commercial_coverage', dump_only=True)
    lob_coverage_type = fields.Method('get_lob_coverage_type', dump_only=True)
    coverage_template_id = fields.Method('get_coverage_template_id', dump_only=True)
    created_at = ma.auto_field(dump_only=True)
    updated_at = ma.auto_field(dump_only=True)

    # Assignment / billing fields
    branch_id = ma.auto_field()
    writing_user_id = ma.auto_field()
    servicing_user_id = ma.auto_field()
    commission_agreement_id = ma.auto_field()
    billing_type = ma.auto_field(validate=validate.OneOf(['company_bill', 'agency_bill']))

    # Mailing / risk address (Policy Information tab)
    mailing_same_as_account = ma.auto_field()
    mailing_address1 = ma.auto_field()
    mailing_address2 = ma.auto_field()
    mailing_city = ma.auto_field()
    mailing_province = ma.auto_field()
    mailing_postal_code = ma.auto_field()
    risk_same_as_mailing = ma.auto_field()
    risk_address1 = ma.auto_field()
    risk_address2 = ma.auto_field()
    risk_city = ma.auto_field()
    risk_province = ma.auto_field()
    risk_postal_code = ma.auto_field()

    auto_policy_id = ma.auto_field(dump_only=True)
    home_policy_id = ma.auto_field(dump_only=True)

    # Optional nested events - only included when explicitly requested
    # (reads from Policy.transactions — PolicyEvent was dropped in the Phase C cutover,
    # PolicyTransaction is now canonical, but the JSON key stays `events` for the frontend contract)
    events = fields.Nested('PolicyEventSchema', many=True, dump_only=True, attribute='transactions')

    # Named insureds on this policy
    policy_insureds         = fields.Nested('PolicyInsuredSchema', many=True, dump_only=True)
    named_insureds_display  = fields.Method('get_named_insureds_display', dump_only=True)
    client_name             = fields.Method('get_client_name', dump_only=True)

    @validates_schema
    def validate_term_dates(self, data, **kwargs):
        start = data.get("start_date")
        expiry = data.get("expiry_date")
        if start is not None and expiry is not None and expiry <= start:
            raise MarshmallowValidationError({
                "expiry_date": ["Expiry must be after the effective date."]
            })

    def get_client_name(self, obj):
        """Client name — only populated when the query eager-loads client_rel
        (include=client), otherwise this triggers a per-row lazy load."""
        return obj.account_rel.name if obj.account_rel else None

    def get_named_insureds_display(self, obj):
        """Single formatted string of all named insureds for document generation.
        e.g. 'John Smith & Mary Smith'  or  'ABC Corp Ltd.'
        Entity members use company_name; person members use first + last name."""
        insureds = getattr(obj, 'policy_insureds', None) or []
        names = []
        for pi in insureds:
            m = pi.member
            if not m:
                continue
            if m.company_name:
                name = (m.company_name or '').strip()
            else:
                first = (m.first_name or '').strip()
                last  = (m.last_name  or '').strip()
                name  = f"{first}{' ' + last if last else ''}".strip()
            if name:
                names.append(name)
        return ' & '.join(names)

    def get_line_of_business(self, obj):
        """Get line of business name from relationship"""
        if obj.line_of_business_rel:
            return obj.line_of_business_rel.name
        return None

    def get_insurance_company(self, obj):
        """Get insurance company name from relationship"""
        if obj.insurance_company_rel:
            return obj.insurance_company_rel.name
        return None
    
    def get_has_commercial_coverage(self, obj):
        """Check if policy has commercial coverage"""
        return obj.has_commercial_coverage

    def get_lob_coverage_type(self, obj):
        """Return the coverage_type of the policy's line of business ('auto', 'commercial', or None)"""
        if obj.line_of_business_rel:
            return obj.line_of_business_rel.coverage_type
        return None

    def get_coverage_template_id(self, obj):
        """Explicit CoverageTemplate assigned to the policy's LOB, if any. Takes
        priority over lob_coverage_type/name-matching in frontend routing."""
        if obj.line_of_business_rel:
            return obj.line_of_business_rel.coverage_template_id
        return None


class PolicyListSchema(PolicySchema):
    """Policy list projection with optional relationships loaded only on request."""

    events = fields.Method('get_events', dump_only=True)

    def __init__(self, *args, include_events=False, include_client=False, **kwargs):
        self.include_events = include_events
        self.include_client = include_client
        super().__init__(*args, **kwargs)

    def get_events(self, obj):
        if not self.include_events:
            return None
        return PolicyEventSchema(many=True).dump(obj.transactions)

    def get_client_name(self, obj):
        if not self.include_client:
            return None
        return obj.account_rel.name if obj.account_rel else None

    @post_dump
    def omit_unrequested_includes(self, data, **kwargs):
        if not self.include_events:
            data.pop('events', None)
        if not self.include_client:
            data.pop('client_name', None)
        return data


class PolicyCreateSchema(PolicySchema):
    class Meta(PolicySchema.Meta):
        load_instance = False

    named_insured_ids = fields.List(
        fields.Integer(strict=True, validate=validate.Range(min=1)),
        allow_none=True,
        load_default=None,
    )

    @validates_schema
    def validate_unique_named_insureds(self, data, **kwargs):
        member_ids = data.get("named_insured_ids")
        if member_ids is not None and len(member_ids) != len(set(member_ids)):
            raise MarshmallowValidationError({
                "named_insured_ids": ["Member IDs must be unique."]
            })


class PolicyUpdateSchema(PolicySchema):
    """Validated command inputs, never a dump/round-trip model mutation."""
    class Meta:
        model = models.PolicyTerm
        load_instance = False
        unknown = RAISE
        fields = (
            'version', 'policy_number', 'line_of_business_id', 'insurance_company_id',
            'start_date', 'expiry_date', 'premium', 'commission_rate',
            'commission_agreement_id', 'billing_type', 'branch_id', 'writing_user_id',
            'servicing_user_id', 'renewal_status',
            'mailing_same_as_account', 'mailing_address1', 'mailing_address2',
            'mailing_city', 'mailing_province', 'mailing_postal_code',
            'risk_same_as_mailing', 'risk_address1', 'risk_address2', 'risk_city',
            'risk_province', 'risk_postal_code',
        )

    version = fields.Integer(validate=validate.Range(min=1))


class PolicyEventSchema(ma.SQLAlchemySchema):
    """Serializes PolicyTransaction rows. Named PolicyEventSchema for backward
    compatibility with existing import sites / the `/policy-events` API contract
    (PolicyEvent was dropped in the Phase C rewrite)."""
    class Meta:
        model = models.PolicyTransaction
        load_instance = True

    id = ma.auto_field(dump_only=True)
    policy_version = fields.Method('get_policy_version', dump_only=True)
    policy_id = ma.auto_field(required=True)
    client_customer_code = ma.auto_field()
    policy_number = ma.auto_field()
    transaction_type = ma.auto_field()
    transaction_category = ma.auto_field(dump_only=True)
    status = ma.auto_field(dump_only=True)

    def get_policy_version(self, obj):
        return obj.policy.version if obj.policy is not None else None
    start_date = ma.auto_field()
    expiry_date = ma.auto_field()
    transaction_date = ma.auto_field()
    premium = ma.auto_field(validate=_validate_finite_decimal)
    commission_rate = ma.auto_field(dump_only=True)
    actual_commission = ma.auto_field(dump_only=True)
    statement_month = ma.auto_field()
    commission_agreement_id = ma.auto_field()
    line_of_business_id = ma.auto_field()
    insurance_company_id = ma.auto_field()
    branch_id = ma.auto_field()
    writing_user_id = ma.auto_field()
    notes = ma.auto_field()
    created_at = ma.auto_field(dump_only=True)
    updated_at = ma.auto_field(dump_only=True)


class TransactionFinancialInputsSchema(Schema):
    premium = fields.Decimal(allow_none=True, validate=_validate_finite_decimal)
    commission_rate = fields.Decimal(
        allow_none=True,
        validate=[_validate_finite_decimal, validate.Range(min=0, max=1)],
    )
    actual_commission = fields.Decimal(allow_none=True, validate=_validate_finite_decimal)
    statement_month = fields.String(
        allow_none=True, validate=validate.Regexp(_STATEMENT_MONTH_PATTERN),
    )

    @pre_load
    def normalize_statement_month(self, data, **kwargs):
        return _normalize_statement_month(data)


class PolicyEventCreateSchema(Schema):
    class Meta:
        unknown = INCLUDE

    transaction_type = fields.String(
        required=True, validate=validate.OneOf(models.PolicyTransaction.TRANSACTION_TYPES)
    )
    start_date = fields.Date(required=True)
    expiry_date = fields.Date(allow_none=True)
    transaction_date = fields.Date(allow_none=True)
    policy_id = fields.Integer(strict=True, validate=validate.Range(min=1))
    client_customer_code = fields.String(validate=validate.Length(equal=6))
    policy_number = fields.String(validate=validate.Length(min=1, max=64))
    insurance_company_id = fields.Integer(strict=True, validate=validate.Range(min=1))
    line_of_business_id = fields.Integer(strict=True, validate=validate.Range(min=1))
    premium = fields.Decimal(allow_none=True, validate=_validate_finite_decimal)
    commission_rate = fields.Decimal(
        allow_none=True,
        validate=[_validate_finite_decimal, validate.Range(min=0, max=1)],
    )
    actual_commission = fields.Decimal(allow_none=True, validate=_validate_finite_decimal)
    statement_month = fields.String(
        allow_none=True, validate=validate.Regexp(_STATEMENT_MONTH_PATTERN)
    )
    version = fields.Integer(strict=True, validate=validate.Range(min=1))

    @pre_load
    def normalize_inputs(self, data, **kwargs):
        normalized = _normalize_statement_month(data)
        if isinstance(normalized, dict) and isinstance(normalized.get("transaction_type"), str):
            normalized = dict(normalized)
            normalized["transaction_type"] = normalized["transaction_type"].upper()
        return normalized

    @validates_schema
    def validate_event_dates(self, data, **kwargs):
        tx_type = data.get("transaction_type")
        if tx_type == "NBS":
            required = (
                "client_customer_code", "policy_number", "insurance_company_id",
                "line_of_business_id", "expiry_date",
            )
        else:
            required = ("policy_id",)
        missing = [field for field in required if data.get(field) is None]
        if missing:
            raise MarshmallowValidationError({
                field: ["Missing required field for this transaction type."]
                for field in missing
            })
        start = data.get("start_date")
        expiry = data.get("expiry_date")
        if start is not None and expiry is not None and expiry <= start:
            raise MarshmallowValidationError({
                "expiry_date": ["Expiry must be after the effective date."]
            })


class PolicyEventUpdateSchema(PolicyEventSchema):
    class Meta:
        model = models.PolicyTransaction
        load_instance = False
        unknown = RAISE
        fields = (
            'version', 'policy_number', 'start_date', 'expiry_date', 'transaction_date',
            'premium', 'statement_month', 'commission_agreement_id', 'notes', 'member_ids',
        )

    policy_number = fields.String(validate=validate.Length(min=1, max=64))
    version = fields.Integer(strict=True, validate=validate.Range(min=1))
    member_ids = fields.List(
        fields.Integer(strict=True, validate=validate.Range(min=1)),
        allow_none=True,
    )
    start_date = fields.Date(allow_none=False)
    statement_month = fields.String(
        allow_none=True, validate=validate.Regexp(_STATEMENT_MONTH_PATTERN),
    )

    @validates_schema
    def validate_event_dates(self, data, **kwargs):
        start = data.get("start_date")
        expiry = data.get("expiry_date")
        if start is not None and expiry is not None and expiry <= start:
            raise MarshmallowValidationError({
                "expiry_date": ["Expiry must be after the effective date."]
            })
        member_ids = data.get("member_ids")
        if member_ids is not None and len(member_ids) != len(set(member_ids)):
            raise MarshmallowValidationError({
                "member_ids": ["Member IDs must be unique."]
            })


class InsuranceCompanySchema(ma.SQLAlchemySchema):
    class Meta:
        model = models.InsuranceCompany
        load_instance = True

    id = ma.auto_field(dump_only=True)
    name = ma.auto_field(required=True, validate=validate.Length(min=1, max=200))
    address1 = ma.auto_field()
    address2 = ma.auto_field()
    city = ma.auto_field()
    province = ma.auto_field(validate=validate.Length(max=2))
    postal_code = ma.auto_field()
    phone = ma.auto_field()  # Legacy field
    phones = fields.List(_CompleteNested(PhoneEntrySchema), allow_none=True)
    emails = fields.List(_CompleteNested(EmailEntrySchema), allow_none=True)
    created_at = ma.auto_field(dump_only=True)
    google_contact_id = ma.auto_field(dump_only=True)


class LineOfBusinessSchema(ma.SQLAlchemySchema):
    class Meta:
        model = models.LineOfBusiness
        load_instance = True

    id = ma.auto_field(dump_only=True)
    name = ma.auto_field(required=True)
    commission_rate = ma.auto_field(required=False, allow_none=True)
    raw_lobs = ma.auto_field()
    is_active = ma.auto_field()
    business_segment = ma.auto_field(required=False, allow_none=True)
    coverage_type = ma.auto_field(required=False, allow_none=True)
    coverage_template_id = ma.auto_field(required=False, allow_none=True)
    coverage_template_name = fields.Method('get_coverage_template_name', dump_only=True)

    def get_coverage_template_name(self, obj):
        return obj.coverage_template.name if obj.coverage_template else None


# Backward-compat alias
PolicyTypeSchema = LineOfBusinessSchema


class AdditionalInterestSchema(ma.SQLAlchemySchema):
    class Meta:
        model = models.AdditionalInterest
        load_instance = True

    id = ma.auto_field(dump_only=True)
    name = ma.auto_field(required=True, validate=validate.Length(min=1, max=256))
    address1 = ma.auto_field(validate=validate.Length(max=512))
    address2 = ma.auto_field(validate=validate.Length(max=512))
    city = ma.auto_field(validate=validate.Length(max=128))
    province = ma.auto_field(validate=validate.Length(max=2))
    postal_code = ma.auto_field(validate=validate.Length(max=32))
    created_at = ma.auto_field(dump_only=True)


class ClientActivitySchema(ma.SQLAlchemySchema):
    """
    Schema for ClientActivity model with validation and computed fields.
    """
    class Meta:
        model = models.ClientActivity
        load_instance = True
    
    # Core fields
    id = ma.auto_field(dump_only=True)
    activity_type = ma.auto_field(
        required=True,
        validate=validate.OneOf([
            'manual', 'policy_change', 'policy_renewal', 'policy_cancellation',
            'document_generated', 'document_uploaded', 'email_sent', 
            'certificate_issued', 'follow_up', 'call', 'meeting', 'note'
        ])
    )
    source = ma.auto_field(
        validate=validate.OneOf(['manual', 'system'])
    )
    title = ma.auto_field(
        required=True,
        validate=validate.Length(min=1, max=256)
    )
    description = ma.auto_field(
        validate=validate.Length(max=5000)
    )
    notes = ma.auto_field()
    
    # Status fields
    status = ma.auto_field(
        validate=validate.OneOf(['open', 'closed'])
    )
    priority = ma.auto_field(
        validate=validate.OneOf(['low', 'medium', 'high', 'urgent'])
    )
    
    # Relationships
    client_customer_code = ma.auto_field(required=True)
    related_policy_id = ma.auto_field()
    related_document_id = ma.auto_field()
    
    # User tracking
    created_by_user_id = ma.auto_field(dump_only=True)
    assigned_to_user_id = ma.auto_field()  # Future use
    closed_by_user_id = ma.auto_field(dump_only=True)
    
    # Timestamps
    closed_at = ma.auto_field(dump_only=True)
    follow_up_date = ma.auto_field()
    reminder_sent = ma.auto_field()
    created_at = ma.auto_field(dump_only=True)
    updated_at = ma.auto_field(dump_only=True)
    
    # Computed/enriched fields (dump_only)
    client_name = fields.Method('get_client_name', dump_only=True)
    related_policy_number = fields.Method('get_policy_number', dump_only=True)
    related_document_name = fields.Method('get_document_name', dump_only=True)
    related_document_category = fields.Method('get_document_category', dump_only=True)
    created_by_username = fields.Method('get_created_by_username', dump_only=True)
    closed_by_username = fields.Method('get_closed_by_username', dump_only=True)
    
    def get_client_name(self, obj):
        """Get client name"""
        if obj.client:
            return obj.client.name
        return None
    
    def get_policy_number(self, obj):
        """Get related policy number"""
        if obj.policy:
            return obj.policy.policy_number
        return None
    
    def get_document_name(self, obj):
        """Get related document filename"""
        if obj.document:
            return obj.document.filename
        return None
    
    def get_document_category(self, obj):
        """Get related document category"""
        if obj.document and obj.document.category:
            return obj.document.category.name
        return None

    def get_created_by_username(self, obj):
        """Get username of creator"""
        if obj.created_by:
            return obj.created_by.username
        return None
    
    def get_closed_by_username(self, obj):
        """Get username of person who closed activity"""
        if obj.closed_by:
            return obj.closed_by.username
        return None


class PersonalInfoSchema(ma.SQLAlchemySchema):
    class Meta:
        model = models.PersonalInfo
        load_instance = True

    id = ma.auto_field(dump_only=True)
    user_id = ma.auto_field(dump_only=True)
    first_name = ma.auto_field(validate=validate.Length(max=128))
    middle_name = ma.auto_field(validate=validate.Length(max=128))
    last_name = ma.auto_field(validate=validate.Length(max=128))
    full_name = fields.String(dump_only=True)  # computed @property
    business_name = ma.auto_field(validate=validate.Length(max=200))
    phone = ma.auto_field(validate=validate.Length(max=20))
    address = ma.auto_field(validate=validate.Length(max=200))
    city = ma.auto_field(validate=validate.Length(max=100))
    province = ma.auto_field(validate=validate.Length(max=100))
    postal_code = ma.auto_field(validate=validate.Length(max=10))
    country = ma.auto_field(validate=validate.Length(max=100))
    timezone = ma.auto_field(validate=validate.Length(max=50))
    has_spouse = ma.auto_field()
    num_dependent_children = ma.auto_field(validate=validate.Range(min=0))


class UserSchema(ma.SQLAlchemySchema):
    class Meta:
        model = models.User
        load_instance = True
        unknown = EXCLUDE  # ignore extra fields sent by the frontend
        # password_hash is never declared as auto_field — it is never serialized

    id = ma.auto_field(dump_only=True)
    email = ma.auto_field(required=True, validate=validate.Email())
    username = ma.auto_field(validate=validate.Length(max=100))
    active = ma.auto_field()
    confirmed_at = ma.auto_field(dump_only=True)
    is_admin = ma.auto_field()
    created_at = ma.auto_field(dump_only=True)

    # Organisational / employment / licensing fields (dump only — updates go via raw JSON)
    brokerage_id = ma.auto_field(dump_only=True)
    branch_id = ma.auto_field(dump_only=True)
    user_level = ma.auto_field(dump_only=True)
    department = ma.auto_field(dump_only=True)
    employment_type = ma.auto_field(dump_only=True)
    employee_number = ma.auto_field(dump_only=True)
    hire_date = ma.auto_field(dump_only=True)
    license_number = ma.auto_field(dump_only=True)
    license_expiry = ma.auto_field(dump_only=True)
    license_province = ma.auto_field(dump_only=True)

    # Nested personal_info relationship
    personal_info = fields.Nested(PersonalInfoSchema, dump_only=True)
    branch_name = fields.Method('get_branch_name', dump_only=True)

    def get_branch_name(self, obj):
        branch = getattr(obj, 'branch', None) or getattr(obj, 'branch_rel', None)
        return branch.name if branch else None


class BudgetMonthSchema(ma.SQLAlchemySchema):
    class Meta:
        model = models.BudgetMonth
        load_instance = True

    id = ma.auto_field(dump_only=True)
    budget_id = ma.auto_field(dump_only=True)
    month = ma.auto_field(required=True, validate=validate.Range(min=1, max=12))
    amount = ma.auto_field(required=True)
    actual_amount = ma.auto_field(load_default=None)
    notes = ma.auto_field()
    created_at = ma.auto_field(dump_only=True)
    updated_at = ma.auto_field(dump_only=True)


class BudgetSchema(ma.SQLAlchemySchema):
    class Meta:
        model = models.Budget
        load_instance = True

    id = ma.auto_field(dump_only=True)
    user_id = ma.auto_field(dump_only=True)
    category = ma.auto_field(required=True, validate=validate.Length(min=1, max=128))
    budget_type = ma.auto_field(load_default='expense', validate=validate.OneOf(['income', 'expense']))
    budget_group = ma.auto_field(validate=validate.Length(max=64))
    tax_category_id = ma.auto_field()
    year = ma.auto_field(required=True, validate=validate.Range(min=2000, max=2100))
    is_deductible = ma.auto_field()
    description = ma.auto_field(validate=validate.Length(max=256))
    created_at = ma.auto_field(dump_only=True)
    updated_at = ma.auto_field(dump_only=True)
    
    # Nested relationship for monthly breakdown (use 'monthly' to match projection API)
    monthly = fields.Nested(BudgetMonthSchema, many=True, dump_only=True, attribute='monthly_amounts')
    
    # Computed fields from tax_category relationship
    tax_category_value = fields.Method('get_tax_category_value', dump_only=True)
    tax_category_label = fields.Method('get_tax_category_label', dump_only=True)
    
    def get_tax_category_value(self, obj):
        return obj.tax_category.value if obj.tax_category else None
    
    def get_tax_category_label(self, obj):
        return obj.tax_category.label if obj.tax_category else None


class DebtSchema(ma.SQLAlchemySchema):
    class Meta:
        model = models.Debt
        load_instance = True

    id = ma.auto_field(dump_only=True)
    user_id = ma.auto_field(dump_only=True)
    name = ma.auto_field(required=True, validate=validate.Length(min=1, max=128))
    debt_type = ma.auto_field(load_default='credit_card', validate=validate.OneOf(['credit_card', 'loc', 'other']))
    balance = fields.Float(required=True)
    interest_rate = fields.Float(required=True)  # annual decimal e.g. 0.1999
    minimum_payment = fields.Float(required=True)
    credit_limit = fields.Float(load_default=None, allow_none=True)
    notes = ma.auto_field()
    is_active = ma.auto_field(load_default=True)
    created_at = ma.auto_field(dump_only=True)
    updated_at = ma.auto_field(dump_only=True)


class VehicleExpenseSchema(ma.SQLAlchemySchema):
    class Meta:
        model = models.VehicleExpense
        load_instance = True

    id = ma.auto_field(dump_only=True)
    user_id = ma.auto_field(dump_only=True)
    year = ma.auto_field(required=True)
    vehicle_description = ma.auto_field(required=True)
    purchase_date = ma.auto_field()
    purchase_price = ma.auto_field()
    sale_date = ma.auto_field()
    sale_price = ma.auto_field()
    odometer_start = ma.auto_field()
    odometer_end = ma.auto_field()
    business_km = ma.auto_field()
    personal_km = ma.auto_field()
    cca_class = ma.auto_field()
    cca_rate = ma.auto_field()
    ucc_beginning = ma.auto_field()
    cca_claimed = ma.auto_field()
    ucc_ending = ma.auto_field()
    fuel = ma.auto_field()
    insurance = ma.auto_field()
    license_registration = ma.auto_field()
    maintenance_repairs = ma.auto_field()
    lease_payments = ma.auto_field()
    loan_interest = ma.auto_field()
    created_at = ma.auto_field(dump_only=True)
    updated_at = ma.auto_field(dump_only=True)


class HomeOfficeExpenseSchema(ma.SQLAlchemySchema):
    class Meta:
        model = models.HomeOfficeExpense
        load_instance = True

    id = ma.auto_field(dump_only=True)
    user_id = ma.auto_field(dump_only=True)
    year = ma.auto_field(required=True)
    home_type = ma.auto_field()
    total_square_feet = ma.auto_field()
    office_square_feet = ma.auto_field()
    rent = ma.auto_field()
    mortgage_interest = ma.auto_field()
    property_tax = ma.auto_field()
    home_insurance = ma.auto_field()
    electricity = ma.auto_field()
    heat = ma.auto_field()
    water = ma.auto_field()
    maintenance = ma.auto_field()
    other_expenses = ma.auto_field()
    created_at = ma.auto_field(dump_only=True)
    updated_at = ma.auto_field(dump_only=True)


class DocumentGenerationLogSchema(ma.SQLAlchemySchema):
    """Schema for DocumentGenerationLog model"""
    class Meta:
        model = models.DocumentGenerationLog
        load_instance = True

    id = ma.auto_field(dump_only=True)
    template_id = ma.auto_field(required=True)
    document_id = ma.auto_field()
    client_customer_code = ma.auto_field()
    policy_id = ma.auto_field()
    generated_by = ma.auto_field(required=True)
    generated_at = ma.auto_field(dump_only=True)
    field_values_snapshot = fields.Raw()  # JSON field
    success = ma.auto_field()
    error_message = ma.auto_field()


# Note: Additional schemas should be created as needed based on actual model fields
# Refer to models.py for accurate field names before creating new schemas


class ReferralSchema(ma.SQLAlchemySchema):
    """Schema for Referral model - tracks client referrals"""
    class Meta:
        model = models.Referral
        load_instance = True

    id = ma.auto_field(dump_only=True)
    referrer_customer_code = ma.auto_field()
    referrer_name = fields.Method('get_referrer_name', dump_only=True)
    prospect_name = ma.auto_field(required=True)
    prospect_phone = ma.auto_field()
    prospect_email = ma.auto_field()
    status = ma.auto_field(validate=validate.OneOf(['new', 'contacted', 'scheduled', 'quoted', 'converted', 'lost']))
    notes = ma.auto_field()
    created_at = ma.auto_field(dump_only=True)
    updated_at = ma.auto_field(dump_only=True)
    converted_customer_code = ma.auto_field()

    def get_referrer_name(self, obj):
        return obj.referrer.name if obj.referrer else None


class EmailTemplateSchema(ma.SQLAlchemySchema):
    """Schema for EmailTemplate model"""
    class Meta:
        model = models.EmailTemplate
        load_instance = True

    id = ma.auto_field(dump_only=True)
    key = ma.auto_field(required=True, validate=validate.Length(min=1, max=100))
    name = ma.auto_field(required=True, validate=validate.Length(min=1, max=200))
    subject = ma.auto_field(required=False, load_default="")
    body = ma.auto_field(required=False, load_default="")
    is_system = ma.auto_field(dump_only=True)
    created_at = ma.auto_field(dump_only=True)
    updated_at = ma.auto_field(dump_only=True)


class TaxCategorySchema(ma.SQLAlchemySchema):
    """Schema for TaxCategory model - CRA T2125 expense categories"""
    class Meta:
        model = models.TaxCategory
        load_instance = True

    id = ma.auto_field(dump_only=True)
    value = ma.auto_field(required=True)
    label = ma.auto_field(required=True)
    category_group = ma.auto_field()  # T2125, vehicle, home
    is_active = ma.auto_field()
    display_order = ma.auto_field()
    created_at = ma.auto_field(dump_only=True)
    updated_at = ma.auto_field(dump_only=True)


class TaxProfileSchema(ma.SQLAlchemySchema):
    """Schema for TaxProfile model - tax profile per user per year"""
    class Meta:
        model = models.TaxProfile
        load_instance = True

    id = ma.auto_field(dump_only=True)
    user_id = ma.auto_field(required=True)
    year = ma.auto_field(required=True, validate=validate.Range(min=2000, max=2100))
    marital_status = ma.auto_field()
    spouse_income = ma.auto_field()
    number_of_children = ma.auto_field()
    children_under_7 = ma.auto_field()
    vehicle_business_percent = ma.auto_field()
    home_office_business_percent = ma.auto_field()
    # T2125 operating expenses
    advertising = ma.auto_field()
    insurance = ma.auto_field()
    interest_bank_charges = ma.auto_field()
    professional_fees = ma.auto_field()
    office_expenses = ma.auto_field()
    supplies = ma.auto_field()
    meals_entertainment = ma.auto_field()
    rent = ma.auto_field()
    salaries_wages = ma.auto_field()
    telephone_utilities = ma.auto_field()
    travel = ma.auto_field()
    other_expenses = ma.auto_field()
    cca = ma.auto_field()
    vehicle_fuel = ma.auto_field()
    vehicle_license = ma.auto_field()
    vehicle_maintenance = ma.auto_field()
    rrsp_contributions = ma.auto_field()
    childcare_expenses = ma.auto_field()
    medical_expenses = ma.auto_field()
    tuition_fees = ma.auto_field()
    other_income = ma.auto_field()
    tax_installments_paid = ma.auto_field()
    created_at = ma.auto_field(dump_only=True)
    updated_at = ma.auto_field(dump_only=True)


class SystemSettingsSchema(ma.SQLAlchemySchema):
    """Schema for SystemSettings model - application-wide configuration"""
    class Meta:
        model = models.SystemSettings
        load_instance = True

    id = ma.auto_field(dump_only=True)
    key = ma.auto_field(required=True, validate=validate.Length(min=1, max=100))
    value = ma.auto_field()
    value_type = ma.auto_field(required=True, validate=validate.OneOf(['string', 'int', 'float', 'bool', 'json']))
    category = ma.auto_field(required=True, validate=validate.Length(min=1, max=50))
    description = ma.auto_field()
    is_editable = ma.auto_field()
    created_at = ma.auto_field(dump_only=True)
    updated_at = ma.auto_field(dump_only=True)


# ============================================================================
# Auto Coverage Nested Schemas
# ============================================================================

class ClaimConvictionSchema(Schema):
    """Schema for driver claims/convictions history"""
    date = fields.Date()
    type = fields.Str(validate=validate.OneOf(['claim', 'conviction']))
    description = fields.Str()
    amount = fields.Float()
    at_fault_percentage = fields.Int(validate=validate.Range(min=0, max=100))


class DriverSchema(Schema):
    """Schema for driver information"""
    id = fields.Str()  # Client-side generated ID
    name = fields.Str(validate=validate.Length(min=1, max=200))
    date_of_birth = fields.Date()
    license_number = fields.Str(validate=validate.Length(min=1, max=50))
    license_class = fields.Str(validate=validate.Length(max=10))
    years_licensed = fields.Int(validate=validate.Range(min=0, max=100))
    is_principal = fields.Bool()
    relationship = fields.Str(validate=validate.OneOf(['self', 'spouse', 'child', 'parent', 'sibling', 'other']))
    gender = fields.Str(validate=validate.OneOf(['M', 'F', 'X', 'prefer_not_to_say']))
    marital_status = fields.Str()
    occupation = fields.Str()
    claims_history = fields.List(fields.Nested(ClaimConvictionSchema))
    notes = fields.Str()


class VehicleCoverageSchema(Schema):
    """Schema for vehicle-specific coverage"""
    code = fields.Str()
    name = fields.Str()
    included = fields.Bool()
    limit = fields.Float(allow_none=True)
    deductible = fields.Float(allow_none=True)
    premium = fields.Float(allow_none=True)
    options = fields.Dict()


class LiabilityCoverageSchema(Schema):
    """Schema for liability coverage"""
    limit = fields.Int(validate=validate.OneOf([
        200000, 300000, 500000, 1000000, 2000000, 5000000
    ]))
    version = fields.Integer(strict=True, required=True, validate=validate.Range(min=1))
    premium = fields.Float(allow_none=True)


class AccidentBenefitsCoverageSchema(Schema):
    """Schema for accident benefits coverage"""
    type = fields.Str(validate=validate.OneOf([
        'standard', 'increased_medical', 'optional_enhanced', 
        'Standard', 'Increased Medical', 'Optional Enhanced'
    ]))
    medical_limit = fields.Float(allow_none=True)
    income_replacement = fields.Bool(allow_none=True)
    premium = fields.Float(allow_none=True)


class DCPDCoverageSchema(Schema):
    """Schema for Direct Compensation Property Damage coverage"""
    included = fields.Bool(load_default=True)
    deductible = fields.Float(allow_none=True)
    premium = fields.Float(allow_none=True)


class UninsuredAutoCoverageSchema(Schema):
    """Schema for Uninsured Automobile coverage"""
    included = fields.Bool()
    limit = fields.Float(allow_none=True)
    premium = fields.Float(allow_none=True)


class FamilyProtectionCoverageSchema(Schema):
    """Schema for Family Protection coverage (SEF 44)"""
    included = fields.Bool()
    limit = fields.Float(allow_none=True)
    premium = fields.Float(allow_none=True)


class VehicleSchema(Schema):
    """Schema for vehicle information with all coverages and endorsements"""
    id = fields.Str()  # Client-side generated ID
    vin = fields.Str(required=False, allow_none=True, validate=validate.Length(equal=17))
    year = fields.Int(validate=validate.Range(min=1900, max=2030))
    make = fields.Str(validate=validate.Length(min=1, max=100))
    model = fields.Str(validate=validate.Length(min=1, max=100))
    trim = fields.Str(validate=validate.Length(max=100))
    vehicle_type = fields.Str(validate=validate.OneOf([
        'private_passenger', 'commercial', 'motorcycle', 'trailer', 'other'
    ]))
    usage = fields.Str(validate=validate.OneOf(['pleasure', 'commute', 'business']))
    annual_kilometers = fields.Int(validate=validate.Range(min=0, max=200000))
    commute_distance = fields.Int(validate=validate.Range(min=0, max=1000))
    purchase_date = fields.Date()
    purchase_price = fields.Float()
    current_value = fields.Float()
    ownership = fields.Str(validate=validate.OneOf(['owned', 'leased', 'financed']))
    lienholder_name = fields.Str(validate=validate.Length(max=200))
    primary_driver_id = fields.Str()
    occasional_driver_ids = fields.List(fields.Str())
    
    # Physical damage coverages (collision, comprehensive, etc.)
    physical_damage_coverages = fields.List(fields.Nested(VehicleCoverageSchema))
    
    # Statutory coverages for this vehicle
    liability = fields.Nested(LiabilityCoverageSchema)
    accident_benefits = fields.Nested(AccidentBenefitsCoverageSchema)
    dcpd = fields.Nested(DCPDCoverageSchema)
    uninsured_auto = fields.Nested(UninsuredAutoCoverageSchema)
    family_protection = fields.Nested(FamilyProtectionCoverageSchema)
    
    # Endorsements specific to this vehicle
    endorsements = fields.List(fields.Nested('EndorsementSchema'))
    
    notes = fields.Str()
    
    @pre_load
    def clean_vin(self, data, **kwargs):
        """Convert empty VIN strings to None to pass validation"""
        if 'vin' in data and data['vin'] == '':
            data['vin'] = None
        return data


class AdditionalCoverageSchema(Schema):
    """Schema for additional coverages"""
    code = fields.Str()
    name = fields.Str()
    included = fields.Bool()
    limit = fields.Float()
    deductible = fields.Float()
    premium = fields.Float()
    description = fields.Str()


class PolicyCoveragesSchema(Schema):
    """Schema for policy-level coverages"""
    liability = fields.Nested(LiabilityCoverageSchema)
    accident_benefits = fields.Nested(AccidentBenefitsCoverageSchema)
    dcpd = fields.Nested(DCPDCoverageSchema)
    uninsured_auto = fields.Nested(UninsuredAutoCoverageSchema)
    family_protection = fields.Nested(FamilyProtectionCoverageSchema)
    additional = fields.List(fields.Nested(AdditionalCoverageSchema))


class EndorsementSchema(Schema):
    """Schema for endorsements (OPCF forms) at vehicle level"""
    id = fields.Str()  # Client-side generated ID
    code = fields.Str(required=False)  # OPCF code or endorsement code
    opcf_code = fields.Str(required=False, validate=validate.Length(max=50))  # Alternative field name
    name = fields.Str(validate=validate.Length(min=1, max=200))
    description = fields.Str(required=False)
    premium = fields.Float(allow_none=True)
    limit = fields.Float(allow_none=True)
    included = fields.Bool(load_default=False)  # Frontend uses 'included' instead of 'active'
    active = fields.Bool(required=False)  # Alternative field name
    details = fields.Dict(required=False)


class DocumentCategorySchema(ma.SQLAlchemySchema):
    """Schema for DocumentCategory model - document organization"""
    class Meta:
        model = models.DocumentCategory
        load_instance = True

    id = ma.auto_field(dump_only=True)
    name = ma.auto_field(required=True)
    description = ma.auto_field()
    category_type = ma.auto_field()  # client_document, tax_document, general
    requires_policy = ma.auto_field()
    sort_order = ma.auto_field()
    is_active = ma.auto_field()
    created_at = ma.auto_field(dump_only=True)
    updated_at = ma.auto_field(dump_only=True)


class DocumentSchema(ma.SQLAlchemySchema):
    """Schema for Document model - unified document storage"""
    class Meta:
        model = models.Document
        load_instance = True

    id = ma.auto_field(dump_only=True)
    # Client documents
    client_customer_code = ma.auto_field()
    policy_id = ma.auto_field()
    # Business/tax documents
    user_id = ma.auto_field()
    tax_category_id = ma.auto_field()
    expense_date = ma.auto_field()
    expense_amount = ma.auto_field()
    # Template system
    template_id = ma.auto_field()
    # Common fields
    document_category_id = ma.auto_field(required=True)
    document_type = ma.auto_field(required=True)  # client, tax, general
    filename = ma.auto_field(required=True)
    stored_filename = ma.auto_field(required=True)
    file_path = ma.auto_field(required=True)
    file_size = ma.auto_field()
    mime_type = ma.auto_field()
    notes = ma.auto_field()
    metadata_json = ma.auto_field()  # JSON string
    uploaded_by = ma.auto_field()
    uploaded_at = ma.auto_field(dump_only=True)


class AuditLogSchema(ma.SQLAlchemySchema):
    """Schema for AuditLog model - audit trail for entity changes"""
    class Meta:
        model = models.AuditLog
        load_instance = True

    id = ma.auto_field(dump_only=True)
    operator = ma.auto_field(required=True)
    operation = ma.auto_field(required=True)  # create, update, delete, merge
    entity_type = ma.auto_field(required=True)  # client, policy, etc.
    entity_id = ma.auto_field(required=True)
    changes = ma.auto_field()  # JSON string of changes
    note = ma.auto_field()
    timestamp = ma.auto_field(dump_only=True)


# Common API response schemas for error handling and responses

class ErrorSchema(Schema):
    """Generic error response schema"""
    error = fields.String(required=True)
    message = fields.String()
    details = fields.Dict()


class VersionConflictSchema(Schema):
    """Version conflict error for optimistic locking"""
    error = fields.String(required=True)
    message = fields.String(required=True)
    current_version = fields.Integer(required=True)
    provided_version = fields.Integer(required=True)


class PaginationQuerySchema(Schema):
    """Common pagination query parameters"""
    page = fields.Integer(load_default=1, validate=validate.Range(min=1))
    limit = fields.Integer(load_default=50, validate=validate.Range(min=1, max=500))
    sort = fields.String(load_default='id')
    order = fields.String(load_default='asc', validate=validate.OneOf(['asc', 'desc']))


class AccountListResponseSchema(Schema):
    """Response schema for list of clients"""
    clients = fields.List(fields.Nested(AccountSchema))
    total = fields.Integer()
    page = fields.Integer()
    limit = fields.Integer()


class MessageSchema(Schema):
    """Simple message response"""
    message = fields.String(required=True)


class ActivityParamsSchema(Schema):
    """Schema for activity tracking parameters in policy actions"""
    status = fields.String(validate=validate.OneOf(['open', 'closed']), load_default='closed')
    priority = fields.String(validate=validate.OneOf(['low', 'medium', 'high', 'urgent']), load_default='medium')
    description = fields.String(allow_none=True)
    follow_up_date = fields.Date(allow_none=True)


class CommercialCoverageTermLinkSchema(Schema):
    class Meta:
        unknown = EXCLUDE

    policy_id = fields.Integer(strict=True, allow_none=True, validate=validate.Range(min=1))


class PolicyActionSchema(Schema):
    """Schema for policy action requests"""
    class Meta:
        unknown = EXCLUDE

    action = fields.String(required=True, validate=validate.OneOf([
        'renewal', 'policy_change', 'cancel', 'reinstate', 'non_renew', 'lapse'
    ]))
    version = fields.Integer(required=True, strict=True, validate=validate.Range(min=1))
    start_date = fields.Date(allow_none=True)
    premium = fields.Decimal(
        as_string=True, allow_none=True, validate=_validate_finite_decimal
    )
    commission_rate = fields.Decimal(
        as_string=True,
        allow_none=True,
        validate=[_validate_finite_decimal, validate.Range(min=0, max=1)],
    )
    commission_agreement_id = fields.Integer(allow_none=True)
    statement_month = fields.String(
        validate=validate.Regexp(_STATEMENT_MONTH_PATTERN), allow_none=True
    )
    transaction_date = fields.Date(allow_none=True)
    expiry_date = fields.Date(allow_none=True)
    notes = fields.String(allow_none=True)
    activity = fields.Nested(ActivityParamsSchema, allow_none=True)
    # List of AccountMember IDs to set as named insureds on the (new) policy term.
    # Used on renewal to carry forward the insured selection; ignored for other actions.
    named_insured_ids = fields.List(
        fields.Integer(strict=True, validate=validate.Range(min=1)),
        load_default=None, allow_none=True,
    )

    @validates_schema
    def validate_action_dates(self, data, **kwargs):
        start = data.get("start_date")
        expiry = data.get("expiry_date")
        if start is not None and expiry is not None and expiry <= start:
            raise MarshmallowValidationError({
                "expiry_date": ["Expiry must be after the effective date."]
            })


# ============================================================================
# SHORT RATE CANCELLATION TABLE SCHEMAS
# ============================================================================

class ShortRateCancellationTableSchema(ma.SQLAlchemySchema):
    class Meta:
        model = models.ShortRateCancellationTable
        load_instance = True

    id = ma.auto_field(dump_only=True)
    insurance_company_id = ma.auto_field(required=True)
    line_of_business_id = ma.auto_field(allow_none=True)
    name = ma.auto_field(required=True, validate=validate.Length(min=1, max=200))
    table_type = ma.auto_field(validate=validate.OneOf(['lookup', 'formula']))
    tiers = fields.Raw()          # JSON array validated at service layer
    is_active = ma.auto_field()
    notes = ma.auto_field(allow_none=True)
    created_at = ma.auto_field(dump_only=True)

    # Read-only denormalized names for display
    insurance_company_name = fields.String(dump_only=True, attribute='insurance_company.name')
    line_of_business_name = fields.String(dump_only=True, attribute='line_of_business.name')


class ShortRateCalculateSchema(Schema):
    """Input schema for the calculate endpoint."""
    table_id = fields.Integer(required=True)
    annual_premium = fields.Decimal(required=True, as_string=True)
    start_date = fields.Date(required=True)
    cancellation_date = fields.Date(required=True)


# ============================================================================
# PHASE 1: MODULAR COMMERCIAL DOCUMENT SYSTEM SCHEMAS
# ============================================================================

class CommAppDocumentTemplateSchema(ma.SQLAlchemySchema):
    """Schema for commercial application document templates"""
    class Meta:
        model = models.CommAppDocumentTemplate
        load_instance = True
    
    id = ma.auto_field(dump_only=True)
    name = ma.auto_field(required=True, validate=validate.Length(min=1, max=200))
    description = ma.auto_field()
    category = ma.auto_field(validate=validate.OneOf(['commercial_application', 'certificate', 'letter']))
    file_path = ma.auto_field(required=True)
    file_size = ma.auto_field()
    mime_type = ma.auto_field()
    version = ma.auto_field()
    is_active = ma.auto_field()
    parent_template_id = ma.auto_field()
    placeholder_count = ma.auto_field(dump_only=True)
    placeholders = fields.Raw(dump_only=True)  # JSON array
    uploaded_by = ma.auto_field()
    uploaded_at = ma.auto_field(dump_only=True)
    updated_at = ma.auto_field(dump_only=True)
    
    # Relationships
    parent = fields.Nested('CommAppDocumentTemplateSchema', dump_only=True, exclude=('parent', 'versions'))
    versions = fields.Nested('CommAppDocumentTemplateSchema', many=True, dump_only=True, exclude=('parent', 'versions'))


class FormComponentSchema(ma.SQLAlchemySchema):
    """Schema for reusable form components"""
    class Meta:
        model = models.FormComponent
        load_instance = True
        unknown = EXCLUDE

    id = ma.auto_field(dump_only=True)
    code = ma.auto_field(required=True, validate=validate.Length(min=1, max=100))
    name = ma.auto_field(required=True, validate=validate.Length(min=1, max=200))
    display_label = ma.auto_field(allow_none=True)
    category = ma.auto_field(allow_none=True)
    description = ma.auto_field()
    section_type = ma.auto_field(validate=validate.OneOf(['form', 'form_group', 'table', 'repeater', 'conditional', 'checkbox_group', 'vueform', 'property_locations']))
    vue_component_name = ma.auto_field()
    field_schema = fields.Raw(required=True)
    usage_count = ma.auto_field(dump_only=True)
    used_in_components = fields.Raw(dump_only=True)
    icon = ma.auto_field()
    default_props = fields.Raw(allow_none=True)
    is_active = ma.auto_field()
    created_at = ma.auto_field(dump_only=True)
    updated_at = ma.auto_field(dump_only=True)

    reusability_info = fields.Method('get_reusability_info', dump_only=True)

    def get_reusability_info(self, obj):
        return {
            'usage_count': obj.usage_count or 0,
            'is_reusable': (obj.usage_count or 0) > 1,
            'used_in_components': obj.used_in_components or []
        }

    # Field types whose key is never used for storage — see field_resolver.py's
    # _LAYOUT_ONLY_FIELD_TYPES, which must stay in sync with this set.
    _LAYOUT_ONLY_FIELD_TYPES = {'label', 'heading', 'divider', 'vdivider', 'break'}

    @validates_schema
    def validate_unique_field_keys(self, data, **kwargs):
        schema = data.get('field_schema')
        raw_fields = schema.get('fields', []) if isinstance(schema, dict) else (schema or [])
        seen = {}
        dupes = set()
        for f in raw_fields:
            if not isinstance(f, dict) or f.get('type') in self._LAYOUT_ONLY_FIELD_TYPES:
                continue
            key = f.get('name') or f.get('key')
            if not key:
                continue
            if key in seen:
                dupes.add(key)
            seen[key] = True
        if dupes:
            raise MarshmallowValidationError(
                {'field_schema': [f'Duplicate field key(s) used by more than one field: {", ".join(sorted(dupes))}']}
            )


class TemplateSectionComponentsSchema(ma.SQLAlchemySchema):
    """Schema for the section-component junction table (links template sections to form components)"""
    class Meta:
        model = models.TemplateSectionComponents
        load_instance = True
    
    id = ma.auto_field(dump_only=True)
    wizard_step_id = ma.auto_field(required=True)
    form_component_id = ma.auto_field(required=True)
    order_position = ma.auto_field()
    is_required = ma.auto_field()
    conditional_logic = fields.Raw()  # JSON object for display conditions
    
    # Nested relationships for richer API responses
    form_component = fields.Nested('FormComponentSchema', dump_only=True)
    wizard_step = fields.Nested('TemplateSectionSchema', dump_only=True, exclude=('step_links', 'form_components'))


class TemplateSectionSchema(ma.SQLAlchemySchema):
    """Schema for wizard steps (high-level steps composed of form components)"""
    class Meta:
        model = models.TemplateSection
        load_instance = True
        unknown = EXCLUDE
    
    id = ma.auto_field(dump_only=True)
    code = ma.auto_field(required=True, validate=validate.Length(min=1, max=100))
    name = ma.auto_field(required=True, validate=validate.Length(min=1, max=200))
    description = ma.auto_field()
    category = ma.auto_field(validate=validate.Length(max=100))
    depends_on_components = fields.Raw(allow_none=True)  # JSON array of step codes
    icon = ma.auto_field()
    order_priority = ma.auto_field()
    is_specialty = ma.auto_field()
    is_active = ma.auto_field()
    created_at = ma.auto_field(dump_only=True)
    updated_at = ma.auto_field(dump_only=True)
    
    # Nested relationships - include form components with their details
    form_components = fields.Nested('FormComponentSchema', many=True, dump_only=True)
    step_links = fields.Nested('TemplateSectionComponentsSchema', many=True, dump_only=True, exclude=('wizard_step',))
    
    # Calculated fields
    component_count = fields.Method('get_component_count', dump_only=True)
    has_required_components = fields.Method('check_required_components', dump_only=True)
    
    def get_component_count(self, obj):
        """Return number of form components in this wizard step"""
        if hasattr(obj, 'form_components'):
            return len(obj.form_components)
        return models.TemplateSectionComponents.query.filter_by(wizard_step_id=obj.id).count()
    
    def check_required_components(self, obj):
        """Check if step has any required form components"""
        if hasattr(obj, 'step_links'):
            return any(link.is_required for link in obj.step_links)
        return models.TemplateSectionComponents.query.filter_by(
            wizard_step_id=obj.id, 
            is_required=True
        ).first() is not None


class CoverageTemplateSchema(ma.SQLAlchemySchema):
    """Schema for coverage template configurations (hand-built coverage pages per line of business)"""
    class Meta:
        model = models.CoverageTemplate
        load_instance = True
    
    id = ma.auto_field(dump_only=True)
    code = ma.auto_field(required=True, validate=validate.Length(min=1, max=100))
    name = ma.auto_field(required=True, validate=validate.Length(min=1, max=200))
    description = ma.auto_field()
    category = ma.auto_field()
    template_id = ma.auto_field()
    enabled_components = fields.Raw(required=True)  # JSON array of FormComponent IDs
    required_components = fields.Raw()  # JSON array of TemplateSection IDs
    optional_components = fields.Raw()  # JSON array of TemplateSection IDs
    available_coverages = fields.Raw()  # JSON array of coverage codes
    default_coverages = fields.Raw()  # JSON array
    step_order = fields.Raw()  # JSON array for section flow
    section_config = fields.Raw()  # JSON object for UI configuration
    is_active = ma.auto_field()
    is_default = ma.auto_field()
    created_at = ma.auto_field(dump_only=True)
    updated_at = ma.auto_field(dump_only=True)
    
    # Nested relationships with full template details
    template = fields.Nested('CommAppDocumentTemplateSchema', dump_only=True)
    
    # Calculated fields with wizard step details
    step_details = fields.Method('get_step_details', dump_only=True)
    wizard_summary = fields.Method('get_wizard_summary', dump_only=True)
    
    def get_step_details(self, obj):
        """Return detailed information about enabled wizard steps"""
        # Handle None, empty list, or empty array
        enabled = obj.enabled_components
        
        # More robust empty check - handle JSON that might be parsed as empty list
        if not enabled or (hasattr(enabled, '__len__') and len(enabled) == 0):
            return []
        
        # Ensure it's a list
        if not isinstance(enabled, (list, tuple)):
            return []
        
        steps = models.TemplateSection.query.filter(
            models.TemplateSection.id.in_(enabled),
            models.TemplateSection.is_active
        ).all()
        
        return [{
            'id': s.id,
            'code': s.code,
            'name': s.name,
            'category': s.category,
            'is_required': s.id in (obj.required_components or []),
            'is_optional': s.id in (obj.optional_components or []),
            'order_priority': s.order_priority
        } for s in steps]
    
    def get_wizard_summary(self, obj):
        """Return summary of wizard configuration"""
        return {
            'total_sections': len(obj.enabled_components or []),
            'required_components': len(obj.required_components or []),
            'optional_components': len(obj.optional_components or []),
            'total_coverages': len(obj.available_coverages or []),
            'default_coverages': len(obj.default_coverages or []),
            'has_template': obj.template_id is not None,
            'template_name': obj.template.name if obj.template_id and hasattr(obj, 'template') else None
        }


# List/Collection Schemas for Phase 1

class CommAppDocumentTemplateListSchema(Schema):
    """Response schema for list of commercial app document templates"""
    templates = fields.List(fields.Nested(CommAppDocumentTemplateSchema))
    total = fields.Integer()
    page = fields.Integer()
    limit = fields.Integer()


class FormComponentListSchema(Schema):
    """Response schema for list of form components"""
    components = fields.List(fields.Nested(FormComponentSchema))
    total = fields.Integer()
    page = fields.Integer()
    limit = fields.Integer()


class TemplateSectionListSchema(Schema):
    """Response schema for list of template sections"""
    steps = fields.List(fields.Nested(TemplateSectionSchema))
    total = fields.Integer()
    page = fields.Integer()
    limit = fields.Integer()


class CoverageTemplateListSchema(Schema):
    """Response schema for list of coverage templates"""
    application_types = fields.List(fields.Nested(CoverageTemplateSchema))
    total = fields.Integer()
    page = fields.Integer()
    limit = fields.Integer()


# ============================================================================
# ORGANIZATION SCHEMAS (Brokerage / Branch)
# ============================================================================

class BrokerageSchema(ma.SQLAlchemySchema):
    """Schema for Brokerage model - top-level organization entity"""
    class Meta:
        model = models.Brokerage
        load_instance = True

    id = ma.auto_field(dump_only=True)
    name = ma.auto_field(required=True, validate=validate.Length(min=1, max=255))
    legal_name = ma.auto_field(validate=validate.Length(max=255))
    tax_id = ma.auto_field(validate=validate.Length(max=50))
    address_line1 = ma.auto_field(validate=validate.Length(max=255))
    address_line2 = ma.auto_field(validate=validate.Length(max=255))
    city = ma.auto_field(validate=validate.Length(max=100))
    province = ma.auto_field(validate=validate.Length(max=2))
    postal_code = ma.auto_field(validate=validate.Length(max=10))
    country = ma.auto_field(validate=validate.Length(equal=2))
    phone = ma.auto_field(validate=validate.Length(max=20))
    email = ma.auto_field(validate=validate.Email())
    website = ma.auto_field(validate=validate.Length(max=255))
    logo_url = ma.auto_field(validate=validate.Length(max=500))
    primary_color = ma.auto_field(validate=validate.Length(max=7))
    default_commission_structure_id = ma.auto_field()
    settings = fields.Raw()
    is_active = ma.auto_field()
    created_at = ma.auto_field(dump_only=True)
    updated_at = ma.auto_field(dump_only=True)


class BranchSchema(ma.SQLAlchemySchema):
    """Schema for Branch model - branch/office entity"""
    class Meta:
        model = models.Branch
        load_instance = True

    id = ma.auto_field(dump_only=True)
    brokerage_id = ma.auto_field(required=True)
    office_code = ma.auto_field(required=True, validate=validate.Length(min=1, max=20))
    name = ma.auto_field(required=True, validate=validate.Length(min=1, max=255))
    address1 = ma.auto_field(validate=validate.Length(max=255))
    address2 = ma.auto_field(validate=validate.Length(max=255))
    city = ma.auto_field(validate=validate.Length(max=100))
    province = ma.auto_field(validate=validate.Length(max=2))
    postal_code = ma.auto_field(validate=validate.Length(max=10))
    phone = ma.auto_field(validate=validate.Length(max=20))
    email = ma.auto_field(validate=validate.Email())
    manager_user_id = ma.auto_field()
    commission_structure_id = ma.auto_field()
    branch_type = ma.auto_field(validate=validate.OneOf(['standard', 'sub', 'virtual', 'remote']))
    parent_branch_id = ma.auto_field()
    cost_center_code = ma.auto_field(validate=validate.Length(max=50))
    region = ma.auto_field(validate=validate.Length(max=100))
    separate_accounting = ma.auto_field()
    bank_account = ma.auto_field(validate=validate.Length(max=100))
    operating_hours = fields.Raw()
    target_monthly_revenue = ma.auto_field()
    target_monthly_policies = ma.auto_field()
    is_active = ma.auto_field()
    created_at = ma.auto_field(dump_only=True)
    updated_at = ma.auto_field(dump_only=True)


# ============================================================================
# COMMISSION SCHEMAS
# ============================================================================

class CommissionStructureSchema(ma.SQLAlchemySchema):
    """Schema for CommissionStructure model - three-way commission split"""
    class Meta:
        model = models.CommissionStructure
        load_instance = True

    id = ma.auto_field(dump_only=True)
    name = ma.auto_field(required=True, validate=validate.Length(min=1, max=255))
    code = ma.auto_field(required=True, validate=validate.Length(min=1, max=50))
    description = ma.auto_field()
    brokerage_percentage = ma.auto_field(required=True, validate=validate.Range(min=0, max=100))
    branch_percentage = ma.auto_field(required=True, validate=validate.Range(min=0, max=100))
    user_percentage = ma.auto_field(required=True, validate=validate.Range(min=0, max=100))
    is_active = ma.auto_field()
    is_default = ma.auto_field()
    transaction_types = ma.auto_field(validate=validate.Length(max=100))
    user_id = ma.auto_field()
    branch_id = ma.auto_field()
    effective_date = ma.auto_field()
    end_date = ma.auto_field()
    notes = ma.auto_field()
    created_at = ma.auto_field(dump_only=True)
    updated_at = ma.auto_field(dump_only=True)
    created_by = ma.auto_field(dump_only=True)

    @validates_schema
    def validate_split_and_dates(self, data, **kwargs):
        percentages = (
            data.get("brokerage_percentage"),
            data.get("branch_percentage"),
            data.get("user_percentage"),
        )
        if all(value is not None for value in percentages) and sum(percentages) != Decimal("100.00"):
            raise MarshmallowValidationError({
                "_schema": ["Commission percentages must sum exactly to 100."]
            })
        effective = data.get("effective_date")
        end = data.get("end_date")
        if effective is not None and end is not None and end < effective:
            raise MarshmallowValidationError({
                "end_date": ["end_date must be on or after effective_date."]
            })


class CommissionCalculationSchema(ma.SQLAlchemySchema):
    """Schema for CommissionCalculation model - audit record of commission calculation"""
    class Meta:
        model = models.CommissionCalculation
        load_instance = True

    id = ma.auto_field(dump_only=True)
    policy_event_id = ma.auto_field()
    policy_id = ma.auto_field(required=True)
    commission_structure_id = ma.auto_field()
    premium = ma.auto_field(required=True)
    commission_rate = ma.auto_field(
        required=True, validate=[_validate_finite_decimal, validate.Range(min=0, max=1)]
    )
    total_commission = ma.auto_field(required=True)
    brokerage_amount = ma.auto_field(required=True)
    branch_amount = ma.auto_field(required=True)
    user_amount = ma.auto_field(required=True)
    override_reason = ma.auto_field()
    calculated_at = ma.auto_field(dump_only=True)
    calculated_by = ma.auto_field(dump_only=True)
    notes = ma.auto_field()


class CommissionCompanyAgreementSchema(ma.SQLAlchemySchema):
    """Schema for CommissionCompanyAgreement model - insurer-specific commission rates"""
    class Meta:
        model = models.CommissionCompanyAgreement
        load_instance = True

    id = ma.auto_field(dump_only=True)
    insurance_company_id = ma.auto_field(required=True)
    line_of_business_id = ma.auto_field(required=True)
    label = ma.auto_field(validate=validate.Length(max=100))
    transaction_types = ma.auto_field(validate=validate.Length(max=100))
    commission_rate = ma.auto_field(
        required=True, validate=[_validate_finite_decimal, validate.Range(min=0, max=1)]
    )
    criteria = fields.Raw()
    commission_structure_id = ma.auto_field()
    effective_date = ma.auto_field(required=True)
    end_date = ma.auto_field()
    priority = ma.auto_field(validate=validate.Range(min=0))
    notes = ma.auto_field()
    created_at = ma.auto_field(dump_only=True)
    updated_at = ma.auto_field(dump_only=True)
    created_by = ma.auto_field(dump_only=True)

    @validates_schema
    def validate_agreement_dates(self, data, **kwargs):
        effective = data.get("effective_date")
        end = data.get("end_date")
        if effective is not None and end is not None and end < effective:
            raise MarshmallowValidationError({
                "end_date": ["end_date must be on or after effective_date."]
            })


class BrokerageBranchAgreementSchema(ma.SQLAlchemySchema):
    """Schema for BrokerageBranchAgreement model - brokerage/branch commission split"""
    class Meta:
        model = models.BrokerageBranchAgreement
        load_instance = True

    id = ma.auto_field(dump_only=True)
    brokerage_id = ma.auto_field(required=True)
    branch_id = ma.auto_field(required=True)
    transaction_type = ma.auto_field(required=True, validate=validate.OneOf(['NBS', 'RWL']))
    brokerage_percentage = ma.auto_field(required=True, validate=validate.Range(min=0, max=100))
    branch_percentage = fields.Method('get_branch_percentage', dump_only=True)
    effective_date = ma.auto_field()
    end_date = ma.auto_field()
    is_active = ma.auto_field()
    notes = ma.auto_field(validate=validate.Length(max=512))
    created_at = ma.auto_field(dump_only=True)
    created_by = ma.auto_field(dump_only=True)

    @validates_schema
    def validate_agreement_dates(self, data, **kwargs):
        effective = data.get("effective_date")
        end = data.get("end_date")
        if effective is not None and end is not None and end < effective:
            raise MarshmallowValidationError({
                "end_date": ["end_date must be on or after effective_date."]
            })

    def get_branch_percentage(self, obj):
        if obj.brokerage_percentage is not None:
            return float(100 - float(obj.brokerage_percentage))
        return 100.0


class UserCommissionAgreementSchema(ma.SQLAlchemySchema):
    """Schema for UserCommissionAgreement model - user commission percentage"""
    class Meta:
        model = models.UserCommissionAgreement
        load_instance = True

    id = ma.auto_field(dump_only=True)
    branch_id = ma.auto_field(required=True)
    user_id = ma.auto_field(required=True)
    transaction_type = ma.auto_field(required=True, validate=validate.OneOf(['NBS', 'RWL']))
    user_percentage = ma.auto_field(required=True, validate=validate.Range(min=0, max=100))
    effective_date = ma.auto_field()
    end_date = ma.auto_field()
    is_active = ma.auto_field()
    allow_chargeback = ma.auto_field(load_default=True)
    notes = ma.auto_field(validate=validate.Length(max=512))
    created_at = ma.auto_field(dump_only=True)
    created_by = ma.auto_field(dump_only=True)

    @validates_schema
    def validate_agreement_dates(self, data, **kwargs):
        effective = data.get("effective_date")
        end = data.get("end_date")
        if effective is not None and end is not None and end < effective:
            raise MarshmallowValidationError({
                "end_date": ["end_date must be on or after effective_date."]
            })


# ============================================================================
# BILLING / STATEMENTS SCHEMAS
# ============================================================================

class BillingLedgerSchema(ma.SQLAlchemySchema):
    """Schema for BillingLedger model - transaction-level financial ledger"""
    class Meta:
        model = models.BillingLedger
        load_instance = True

    id = ma.auto_field(dump_only=True)
    policy_id = ma.auto_field(required=True)
    policy_event_id = ma.auto_field()
    insurance_company_id = ma.auto_field()
    entry_type = ma.auto_field(required=True, validate=validate.OneOf([
        'PREMIUM_RECEIVABLE', 'PREMIUM_RECEIVED', 'REMITTANCE_DUE',
        'REMITTANCE_PAID', 'COMMISSION_EARNED', 'COMMISSION_RECEIVED',
    ]))
    amount = ma.auto_field(required=True)
    entry_date = ma.auto_field(required=True)
    statement_month = ma.auto_field(validate=validate.Regexp(_STATEMENT_MONTH_PATTERN))
    reconciled = ma.auto_field()
    notes = ma.auto_field(validate=validate.Length(max=512))
    created_at = ma.auto_field(dump_only=True)
    created_by = ma.auto_field(dump_only=True)


class StatementItemSchema(ma.SQLAlchemySchema):
    """Schema for StatementItem model - single line on an insurer statement"""
    class Meta:
        model = models.StatementItem
        load_instance = True

    id = ma.auto_field(dump_only=True)
    statement_id = ma.auto_field(required=True)
    raw_policy_number = ma.auto_field(required=True, validate=validate.Length(min=1, max=64))
    raw_transaction_type = ma.auto_field(validate=validate.Length(max=32))
    raw_premium = ma.auto_field()
    raw_commission_rate = ma.auto_field()
    raw_commission = ma.auto_field(required=True)
    raw_insured_name = ma.auto_field(validate=validate.Length(max=256))
    policy_id = ma.auto_field()
    policy_event_id = ma.auto_field()
    match_status = ma.auto_field(validate=validate.OneOf(['unmatched', 'auto', 'manual']))
    discrepancy_amount = ma.auto_field()
    ledger_entry_id = ma.auto_field(dump_only=True)
    notes = ma.auto_field(validate=validate.Length(max=512))
    created_at = ma.auto_field(dump_only=True)


class InsurerStatementSchema(ma.SQLAlchemySchema):
    """Schema for InsurerStatement model - monthly statement from insurance company"""
    class Meta:
        model = models.InsurerStatement
        load_instance = True

    id = ma.auto_field(dump_only=True)
    insurance_company_id = ma.auto_field(required=True)
    statement_month = ma.auto_field(
        required=True,
        validate=validate.Regexp(_STATEMENT_MONTH_PATTERN, error='Must be a valid YYYY-MM month')
    )
    statement_date = ma.auto_field()
    reported_premium = ma.auto_field()
    reported_commission = ma.auto_field()
    status = ma.auto_field(validate=validate.OneOf([
        'uploaded', 'in_review', 'reconciled', 'discrepancy'
    ]))
    file_name = ma.auto_field(validate=validate.Length(max=255))
    notes = ma.auto_field()
    created_at = ma.auto_field(dump_only=True)
    uploaded_by = ma.auto_field(dump_only=True)
    reconciled_at = ma.auto_field(dump_only=True)
    reconciled_by = ma.auto_field(dump_only=True)

    # Nested items (dump only — items are created separately)
    items = fields.Nested(StatementItemSchema, many=True, dump_only=True)


# ============================================================================
# MISC MISSING SCHEMAS
# ============================================================================

class HomeOfficeSettingsSchema(ma.SQLAlchemySchema):
    """Schema for HomeOfficeSettings model - per-user home office room ratio"""
    class Meta:
        model = models.HomeOfficeSettings
        load_instance = True

    id = ma.auto_field(dump_only=True)
    user_id = ma.auto_field(dump_only=True)
    total_rooms = ma.auto_field(required=True, validate=validate.Range(min=0))
    office_rooms = ma.auto_field(required=True, validate=validate.Range(min=0))
    updated_at = ma.auto_field(dump_only=True)


class TaxBracketSchema(ma.SQLAlchemySchema):
    """Schema for TaxBracket model - CRA tax brackets per year/jurisdiction"""
    class Meta:
        model = models.TaxBracket
        load_instance = True

    id = ma.auto_field(dump_only=True)
    year = ma.auto_field(required=True, validate=validate.Range(min=2000, max=2100))
    jurisdiction = ma.auto_field(required=True, validate=validate.Length(min=1, max=32))
    bracket_min = ma.auto_field(required=True)
    bracket_max = ma.auto_field()
    rate = ma.auto_field(required=True, validate=validate.Range(min=0, max=1))
    basic_personal_amount = ma.auto_field()
    lowest_rate = ma.auto_field()
    created_at = ma.auto_field(dump_only=True)
    updated_at = ma.auto_field(dump_only=True)


# ---------------------------------------------------------------------------
# Commission input schemas (plain Schema — not model-bound)
# ---------------------------------------------------------------------------

class CommissionAgreementInputSchema(Schema):
    insurance_company_id = fields.Int(required=True)
    line_of_business_id  = fields.Int(required=True)
    commission_rate      = fields.Decimal(
        required=True, validate=[_validate_finite_decimal, validate.Range(min=0, max=1)]
    )
    effective_date       = fields.Date(required=True)
    label                = fields.Str(load_default=None, validate=validate.Length(max=100))
    transaction_types    = fields.Str(load_default=None, validate=validate.Length(max=100))
    end_date             = fields.Date(load_default=None)
    priority             = fields.Int(load_default=1, validate=validate.Range(min=0))
    notes                = fields.Str(load_default=None)
    check_conflicts      = fields.Bool(load_default=False)

    @validates_schema
    def validate_dates(self, data, **kwargs):
        if data.get('end_date') and data.get('effective_date'):
            if data['end_date'] < data['effective_date']:
                raise MarshmallowValidationError({'end_date': ['end_date must be on or after effective_date.']})

    @validates_schema
    def validate_tx_types(self, data, **kwargs):
        try:
            _validate_transaction_types(data.get("transaction_types"))
        except MarshmallowValidationError as err:
            raise MarshmallowValidationError({"transaction_types": [str(err)]}) from err

    @pre_load
    def normalize_transaction_types(self, data, **kwargs):
        return _normalize_transaction_types(data)


class CommissionAgreementUpdateSchema(Schema):
    """All fields optional — only provided fields are updated."""
    commission_rate   = fields.Decimal(
        validate=[_validate_finite_decimal, validate.Range(min=0, max=1)]
    )
    line_of_business_id = fields.Int()
    effective_date    = fields.Date()
    end_date          = fields.Date(allow_none=True)
    transaction_types = fields.Str(allow_none=True, validate=validate.Length(max=100))
    priority          = fields.Int(validate=validate.Range(min=0))
    label             = fields.Str(allow_none=True, validate=validate.Length(max=100))
    notes             = fields.Str(allow_none=True)
    check_conflicts   = fields.Bool(load_default=True)

    @validates_schema
    def validate_tx_types(self, data, **kwargs):
        try:
            _validate_transaction_types(data.get("transaction_types"))
        except MarshmallowValidationError as err:
            raise MarshmallowValidationError({"transaction_types": [str(err)]}) from err

    @validates_schema
    def validate_agreement_dates(self, data, **kwargs):
        effective = data.get("effective_date")
        end = data.get("end_date")
        if effective is not None and end is not None and end < effective:
            raise MarshmallowValidationError({
                "end_date": ["end_date must be on or after effective_date."]
            })

    @pre_load
    def normalize_transaction_types(self, data, **kwargs):
        return _normalize_transaction_types(data)


class EndAgreementSchema(Schema):
    end_date = fields.Date(required=True)
    notes    = fields.Str(load_default=None)


class ConflictCheckSchema(Schema):
    insurance_company_id = fields.Int(required=True)
    line_of_business_id  = fields.Int(required=True)
    effective_date        = fields.Date(required=True)
    end_date              = fields.Date(load_default=None)
    transaction_types     = fields.Str(load_default=None)
    exclude_agreement_id  = fields.Int(load_default=None)


class CommissionStructureInputSchema(Schema):
    code                 = fields.Str(required=True, validate=validate.Length(min=1, max=50))
    name                 = fields.Str(required=True, validate=validate.Length(min=1, max=255))
    description          = fields.Str(load_default=None)
    brokerage_percentage = fields.Decimal(
        required=True, validate=[_validate_finite_decimal, validate.Range(min=0, max=100)]
    )
    branch_percentage    = fields.Decimal(
        required=True, validate=[_validate_finite_decimal, validate.Range(min=0, max=100)]
    )
    user_percentage      = fields.Decimal(
        required=True, validate=[_validate_finite_decimal, validate.Range(min=0, max=100)]
    )
    transaction_types    = fields.Str(load_default=None, validate=validate.Length(max=100))
    effective_date       = fields.Date(load_default=None)
    end_date             = fields.Date(load_default=None)
    user_id              = fields.Int(load_default=None)
    branch_id            = fields.Int(load_default=None)
    is_active            = fields.Bool(load_default=True)
    is_default           = fields.Bool(load_default=False)
    notes                = fields.Str(load_default=None)

    @validates_schema
    def validate_percentages(self, data, **kwargs):
        total = (
            data.get('brokerage_percentage', 0)
            + data.get('branch_percentage', 0)
            + data.get('user_percentage', 0)
        )
        if total != Decimal("100.00"):
            raise MarshmallowValidationError(
                {'_schema': [f'brokerage + branch + user percentages must sum exactly to 100 (got {total}).']})

    @validates_schema
    def validate_dates(self, data, **kwargs):
        if data.get('end_date') and data.get('effective_date'):
            if data['end_date'] < data['effective_date']:
                raise MarshmallowValidationError({'end_date': ['end_date must be on or after effective_date.']})

    @validates_schema
    def validate_tx_types(self, data, **kwargs):
        try:
            _validate_transaction_types(data.get("transaction_types"))
        except MarshmallowValidationError as err:
            raise MarshmallowValidationError({"transaction_types": [str(err)]}) from err

    @pre_load
    def normalize_transaction_types(self, data, **kwargs):
        return _normalize_transaction_types(data)


class CommissionStructureUpdateSchema(Schema):
    """All fields optional — only provided fields are updated."""
    name                 = fields.Str(validate=validate.Length(min=1, max=255))
    description          = fields.Str(allow_none=True)
    brokerage_percentage = fields.Decimal(
        validate=[_validate_finite_decimal, validate.Range(min=0, max=100)]
    )
    branch_percentage    = fields.Decimal(
        validate=[_validate_finite_decimal, validate.Range(min=0, max=100)]
    )
    user_percentage      = fields.Decimal(
        validate=[_validate_finite_decimal, validate.Range(min=0, max=100)]
    )
    transaction_types    = fields.Str(allow_none=True, validate=validate.Length(max=100))
    effective_date       = fields.Date(allow_none=True)
    end_date             = fields.Date(allow_none=True)
    is_active            = fields.Bool()
    is_default           = fields.Bool()
    notes                = fields.Str(allow_none=True)

    @validates_schema
    def validate_dates(self, data, **kwargs):
        effective = data.get("effective_date")
        end = data.get("end_date")
        if effective is not None and end is not None and end < effective:
            raise MarshmallowValidationError({
                "end_date": ["end_date must be on or after effective_date."]
            })

    @validates_schema
    def validate_tx_types(self, data, **kwargs):
        try:
            _validate_transaction_types(data.get("transaction_types"))
        except MarshmallowValidationError as err:
            raise MarshmallowValidationError({"transaction_types": [str(err)]}) from err

    @pre_load
    def normalize_transaction_types(self, data, **kwargs):
        return _normalize_transaction_types(data)


class PreviewCalculationSchema(Schema):
    structure_id    = fields.Int(required=True)
    premium         = fields.Decimal(required=True, validate=validate.Range(min=0))
    commission_rate = fields.Decimal(required=True, validate=validate.Range(min=0, max=1))


class CalculationRequestSchema(Schema):
    policy_event_id = fields.Int(required=True)
    user_id         = fields.Int(load_default=None)


class RecalculationRequestSchema(Schema):
    start_date = fields.Date(required=True)
    end_date   = fields.Date(required=True)
    user_id    = fields.Int(load_default=None)
    branch_id  = fields.Int(load_default=None)
    force      = fields.Bool(load_default=False)

    @validates_schema
    def validate_date_range(self, data, **kwargs):
        if data.get('end_date') and data.get('start_date'):
            if data['end_date'] < data['start_date']:
                raise MarshmallowValidationError({'end_date': ['end_date must be on or after start_date.']})


# ---------------------------------------------------------------------------
# Auth / User input schemas
# ---------------------------------------------------------------------------

def _check_password_strength(password: str, field_name: str = 'password') -> None:
    """Raise MarshmallowValidationError if password does not meet strength rules."""
    import re as _re
    errors = []
    if len(password) < 12:
        errors.append('Must be at least 12 characters.')
    if not _re.search(r'[A-Z]', password):
        errors.append('Must contain at least one uppercase letter.')
    if not _re.search(r'[a-z]', password):
        errors.append('Must contain at least one lowercase letter.')
    if not _re.search(r'[0-9]', password):
        errors.append('Must contain at least one number.')
    if errors:
        raise MarshmallowValidationError({field_name: errors})


class LoginSchema(Schema):
    email       = fields.Email(required=True)
    password    = fields.Str(required=True, validate=validate.Length(min=1))
    remember_me = fields.Bool(load_default=True)


class ForgotPasswordSchema(Schema):
    email = fields.Email(required=True)


class ResetPasswordSchema(Schema):
    reset_token  = fields.Str(required=True, validate=validate.Length(min=1))
    new_password = fields.Str(required=True, validate=validate.Length(min=1))

    @validates_schema
    def validate_strength(self, data, **kwargs):
        if data.get('new_password'):
            _check_password_strength(data['new_password'], 'new_password')


class ChangePasswordSchema(Schema):
    current_password = fields.Str(required=True, validate=validate.Length(min=1))
    new_password     = fields.Str(required=True, validate=validate.Length(min=1))
    confirm_password = fields.Str(required=True, validate=validate.Length(min=1))

    @validates_schema
    def validate_match_and_strength(self, data, **kwargs):
        new     = data.get('new_password', '')
        confirm = data.get('confirm_password', '')
        if new and confirm and new != confirm:
            raise MarshmallowValidationError({'confirm_password': ['Passwords do not match.']})
        if new:
            _check_password_strength(new, 'new_password')


class CreateUserSchema(Schema):
    email            = fields.Email(required=True)
    password         = fields.Str(required=True, validate=validate.Length(min=1))
    username         = fields.Str(load_default=None, validate=validate.Length(max=100))
    active           = fields.Bool(load_default=True)
    is_admin         = fields.Bool(load_default=False)
    confirmed        = fields.Bool(load_default=True)
    role_ids         = fields.List(fields.Int(), load_default=list)
    brokerage_id     = fields.Int(load_default=None)
    branch_id        = fields.Int(load_default=None)
    user_level       = fields.Str(load_default=None)
    department       = fields.Str(load_default=None)
    employment_type  = fields.Str(load_default=None)
    employee_number  = fields.Str(load_default=None)
    hire_date        = fields.Date(load_default=None)
    license_number   = fields.Str(load_default=None)
    license_expiry   = fields.Date(load_default=None)
    license_province = fields.Str(load_default=None, validate=validate.Length(max=2))
    first_name       = fields.Str(load_default=None)
    middle_name      = fields.Str(load_default=None)
    last_name        = fields.Str(load_default=None)

    @validates_schema
    def validate_password_strength(self, data, **kwargs):
        if data.get('password'):
            _check_password_strength(data['password'], 'password')


class AdminResetPasswordSchema(Schema):
    new_password = fields.Str(required=True, validate=validate.Length(min=1))

    @validates_schema
    def validate_strength(self, data, **kwargs):
        if data.get('new_password'):
            _check_password_strength(data['new_password'], 'new_password')


# ---------------------------------------------------------------------------
# Document / Template input schemas
# ---------------------------------------------------------------------------

class DocumentCategoryInputSchema(Schema):
    name             = fields.Str(required=True, validate=validate.Length(min=1, max=255))
    description      = fields.Str(load_default='')
    category_type    = fields.Str(load_default='client_document',
                                  validate=validate.OneOf(['client_document', 'tax_document', 'general']))
    requires_policy  = fields.Bool(load_default=False)
    sort_order       = fields.Int(load_default=None, allow_none=True)
    is_active        = fields.Bool(load_default=True)


class DocumentCategoryUpdateSchema(Schema):
    name             = fields.Str(validate=validate.Length(min=1, max=255))
    description      = fields.Str(allow_none=True)
    category_type    = fields.Str(validate=validate.OneOf(['client_document', 'tax_document', 'general']))
    requires_policy  = fields.Bool()
    sort_order       = fields.Int()
    is_active        = fields.Bool()


class _CategoryOrderItemSchema(Schema):
    id         = fields.Int(required=True)
    sort_order = fields.Int(required=True)


class ReorderCategoriesSchema(Schema):
    categories = fields.List(
        fields.Nested(_CategoryOrderItemSchema()),
        required=True,
        validate=validate.Length(min=1),
    )


class MergeDocumentsSchema(Schema):
    document_ids         = fields.List(fields.Int(), required=True,
                                       validate=validate.Length(min=2,
                                                                error='At least 2 documents are required for merging.'))
    client_customer_code = fields.Str(required=True, validate=validate.Length(min=1))
    output_filename      = fields.Str(load_default='Merged_Document.pdf')
    policy_id            = fields.Int(load_default=None, allow_none=True)
    category_id          = fields.Int(load_default=None, allow_none=True)
    notes                = fields.Str(load_default='')
    uploaded_by          = fields.Str(load_default='system')


class DocumentUpdateSchema(Schema):
    document_category_id = fields.Int(load_default=None, allow_none=True)
    notes                = fields.Str(load_default=None, allow_none=True)
    policy_id            = fields.Int(load_default=None, allow_none=True)


class DocumentReassignSchema(Schema):
    policy_id = fields.Int(load_default=None, allow_none=True)


class _ImportFileItemSchema(Schema):
    file_path            = fields.Str(required=True)
    filename             = fields.Str(required=True)
    document_category_id = fields.Int(required=True)
    policy_id            = fields.Int(load_default=None, allow_none=True)
    mime_type            = fields.Str(load_default='application/octet-stream')
    notes                = fields.Str(load_default='Imported from filesystem')


class DocumentImportSchema(Schema):
    files = fields.List(
        fields.Nested(_ImportFileItemSchema()),
        required=True,
        validate=validate.Length(min=1),
    )


class TemplateUpdateSchema(Schema):
    name                     = fields.Str(validate=validate.Length(min=1, max=255))
    description              = fields.Str(allow_none=True)
    category                 = fields.Str(allow_none=True)
    is_active                = fields.Bool()
    requires_policy          = fields.Bool()
    default_filename_pattern = fields.Str(allow_none=True)
    show_coverages           = fields.Bool()
    show_certificate_holder  = fields.Bool()
    show_named_insured       = fields.Bool()
    policy_type              = fields.Str(allow_none=True)
    template_purpose         = fields.Str(allow_none=True)
    coverage_template_id     = fields.Integer(allow_none=True)


class FieldMappingsSchema(Schema):
    database_fields = fields.List(fields.Dict(), load_default=list)
    custom_fields   = fields.List(fields.Dict(), load_default=list)


# ---------------------------------------------------------------------------
# Migration input schemas
# ---------------------------------------------------------------------------

class _AgreementOverrideItemSchema(Schema):
    insurance_company_id = fields.Int(required=True)
    line_of_business_id  = fields.Int(required=True)
    agreement_id         = fields.Int(allow_none=True, load_default=None)


class AssignUserSchema(Schema):
    user_id            = fields.Int(required=True)
    dry_run            = fields.Bool(load_default=False)
    overwrite_existing = fields.Bool(load_default=False)


class UpdatePolicyLobSchema(Schema):
    line_of_business_id = fields.Int(required=True)


class UpdatePolicyAgreementSchema(Schema):
    # Key must be present; value may be null (means clear the agreement)
    agreement_id = fields.Int(required=True, allow_none=True)


class AssignAgreementsSchema(Schema):
    dry_run   = fields.Bool(load_default=False)
    overrides = fields.List(fields.Nested(_AgreementOverrideItemSchema()), load_default=list)


class RunAllSchema(Schema):
    user_id             = fields.Int(required=True)
    dry_run             = fields.Bool(load_default=False)
    overwrite_existing  = fields.Bool(load_default=False)
    agreement_overrides = fields.List(fields.Nested(_AgreementOverrideItemSchema()), load_default=list)


# ---------------------------------------------------------------------------
# Statement input schemas
# ---------------------------------------------------------------------------

class InsurerStatementInputSchema(Schema):
    insurance_company_id = fields.Int(required=True)
    # YYYY-MM format
    statement_month      = fields.Str(
        required=True,
        validate=validate.Regexp(_STATEMENT_MONTH_PATTERN, error='Must be a valid YYYY-MM month.'),
    )
    statement_date       = fields.Date(load_default=None, allow_none=True)
    reported_premium     = fields.Decimal(load_default=None, allow_none=True)
    reported_commission  = fields.Decimal(load_default=None, allow_none=True)
    file_name            = fields.Str(load_default=None, allow_none=True)
    notes                = fields.Str(load_default=None, allow_none=True)


class StatementItemInputSchema(Schema):
    raw_policy_number    = fields.Str(required=True, validate=validate.Length(min=1))
    raw_commission       = fields.Decimal(required=True)
    raw_transaction_type = fields.Str(load_default=None, allow_none=True)
    raw_premium          = fields.Decimal(load_default=None, allow_none=True)
    raw_commission_rate  = fields.Decimal(load_default=None, allow_none=True)
    raw_insured_name     = fields.Str(load_default=None, allow_none=True)
    notes                = fields.Str(load_default=None, allow_none=True)


class StatementItemUpdateSchema(Schema):
    raw_policy_number    = fields.Str(validate=validate.Length(min=1))
    raw_transaction_type = fields.Str(allow_none=True)
    raw_premium          = fields.Decimal(allow_none=True)
    raw_commission_rate  = fields.Decimal(allow_none=True)
    raw_commission       = fields.Decimal(allow_none=True)
    raw_insured_name     = fields.Str(allow_none=True)
    notes                = fields.Str(allow_none=True)


class ManualMatchSchema(Schema):
    policy_event_id = fields.Int(required=True)
    notes           = fields.Str(load_default=None, allow_none=True)


class ReconcileSchema(Schema):
    allow_unmatched = fields.Bool(load_default=False)


# ---------------------------------------------------------------------------
# Change-log commit schemas (auto_policy / commercial_coverage_v2 / home_policy)
# Same shape duplicated across three modules' /changes/commit routes.
# ---------------------------------------------------------------------------

class ChangeLogCommitSchema(Schema):
    after_state       = fields.Dict(required=True)
    effective_date    = fields.Date(required=True)
    notes             = fields.Str(load_default=None, allow_none=True)
    requested_by      = fields.Str(load_default=None, allow_none=True)
    generate_document = fields.Bool(load_default=True)
    premium_change    = fields.Decimal(load_default=None, allow_none=True)
    premium_type      = fields.Str(load_default=None, allow_none=True)
    premium_notes     = fields.Str(load_default=None, allow_none=True)


class HomePolicyChangeBindSchema(Schema):
    class Meta:
        unknown = RAISE

    change = fields.Nested(ChangeLogCommitSchema, required=True)
    policy_action = fields.Nested(PolicyActionSchema, required=True)

    @validates_schema
    def validate_policy_change_action(self, data, **kwargs):
        if data["policy_action"]["action"] != "policy_change":
            raise MarshmallowValidationError({
                "policy_action": ["Only a policy_change action can bind a Home policy change."]
            })


class ChangeLogTransactionSchema(Schema):
    """For financial-only change log entries (no structural change)."""
    effective_date = fields.Date(required=True)
    premium_change = fields.Decimal(required=True)
    premium_type   = fields.Str(load_default=None, allow_none=True)
    premium_notes  = fields.Str(load_default=None, allow_none=True)
    notes          = fields.Str(load_default=None, allow_none=True)
    requested_by   = fields.Str(load_default=None, allow_none=True)


# ---------------------------------------------------------------------------
# Auto policy / driver / vehicle creation schemas
# ---------------------------------------------------------------------------

class AutoPolicyCreateSchema(Schema):
    policy_number         = fields.Str(required=True, validate=validate.Length(min=1))
    insured_name          = fields.Str(required=True, validate=validate.Length(min=1))
    start_date            = fields.Date(required=True)
    insurer_name          = fields.Str(load_default=None, allow_none=True)
    insurance_company_id  = fields.Int(load_default=None, allow_none=True)
    broker_name           = fields.Str(load_default=None, allow_none=True)
    broker_branch         = fields.Str(load_default=None, allow_none=True)
    expiry_date           = fields.Date(load_default=None, allow_none=True)
    premium               = fields.Decimal(load_default=None, allow_none=True)
    policy_status         = fields.Str(load_default='active', validate=validate.OneOf(['quote', 'active', 'cancelled', 'expired']))
    notes                 = fields.Str(load_default=None, allow_none=True)
    linked_policy_id      = fields.Int(load_default=None, allow_none=True)
    client_customer_code  = fields.Str(load_default=None, allow_none=True)


class AutoPolicyUpdateSchema(Schema):
    """Partial-update schema for PUT /auto-policies/<id> — every field optional.
    Includes `version` for optimistic locking (see app/utils/optimistic_locking.py)."""
    class Meta:
        unknown = EXCLUDE
    version               = fields.Int(load_default=None, allow_none=True)
    policy_number         = fields.Str(validate=validate.Length(min=1))
    insured_name          = fields.Str(validate=validate.Length(min=1))
    start_date            = fields.Date()
    insurer_name          = fields.Str(allow_none=True)
    insurance_company_id  = fields.Int(allow_none=True)
    broker_name           = fields.Str(allow_none=True)
    broker_branch         = fields.Str(allow_none=True)
    expiry_date           = fields.Date(allow_none=True)
    premium               = fields.Decimal(allow_none=True)
    policy_status         = fields.Str(validate=validate.OneOf(['quote', 'active', 'cancelled', 'expired']))
    notes                 = fields.Str(allow_none=True)
    linked_policy_id      = fields.Int(allow_none=True)
    client_customer_code  = fields.Str(allow_none=True)


class AutoDriverCreateSchema(AutoDriverDetailsSchema):
    class Meta:
        unknown = EXCLUDE
    first_name = fields.Str(required=True, validate=validate.Length(min=1))
    last_name  = fields.Str(required=True, validate=validate.Length(min=1))
    member_id  = fields.Int(required=True)


# ---------------------------------------------------------------------------
# Home policy quote-shell creation schemas — mirrors AutoPolicyCreateSchema /
# AutoPolicyUpdateSchema exactly (HomePolicy has the same quote-shell field
# shape as AutoPolicy; vehicle/driver specifics don't apply here).
# ---------------------------------------------------------------------------

class HomePolicyCreateSchema(Schema):
    policy_number         = fields.Str(required=True, validate=validate.Length(min=1))
    insured_name          = fields.Str(required=True, validate=validate.Length(min=1))
    start_date            = fields.Date(required=True)
    insurer_name          = fields.Str(load_default=None, allow_none=True)
    insurance_company_id  = fields.Int(load_default=None, allow_none=True)
    broker_name           = fields.Str(load_default=None, allow_none=True)
    broker_branch         = fields.Str(load_default=None, allow_none=True)
    expiry_date           = fields.Date(load_default=None, allow_none=True)
    premium               = fields.Decimal(load_default=None, allow_none=True)
    policy_status         = fields.Str(load_default='active', validate=validate.OneOf(['quote', 'active', 'cancelled', 'expired']))
    notes                 = fields.Str(load_default=None, allow_none=True)
    linked_policy_id      = fields.Int(load_default=None, allow_none=True)
    client_customer_code  = fields.Str(load_default=None, allow_none=True)


class HomePolicyUpdateSchema(Schema):
    """Partial-update schema for PUT /home-policy/<id> — every field optional.
    Includes `version` for optimistic locking (see app/utils/optimistic_locking.py)."""
    class Meta:
        unknown = EXCLUDE
    version               = fields.Int(load_default=None, allow_none=True)
    policy_number         = fields.Str(validate=validate.Length(min=1))
    insured_name          = fields.Str(validate=validate.Length(min=1))
    start_date            = fields.Date()
    insurer_name          = fields.Str(allow_none=True)
    insurance_company_id  = fields.Int(allow_none=True)
    broker_name           = fields.Str(allow_none=True)
    broker_branch         = fields.Str(allow_none=True)
    expiry_date           = fields.Date(allow_none=True)
    premium               = fields.Decimal(allow_none=True)
    policy_status         = fields.Str(validate=validate.OneOf(['quote', 'active', 'cancelled', 'expired']))
    notes                 = fields.Str(allow_none=True)
    linked_policy_id      = fields.Int(allow_none=True)
    client_customer_code  = fields.Str(allow_none=True)


class AutoVehicleCreateSchema(Schema):
    class Meta:
        unknown = EXCLUDE
    year  = fields.Int(required=True)
    make  = fields.Str(required=True, validate=validate.Length(min=1))
    model = fields.Str(required=True, validate=validate.Length(min=1))
    business_km = fields.Integer(
        load_default=0, validate=validate.Range(min=0)
    )

    @pre_load
    def null_business_km_is_zero(self, data, **kwargs):
        if isinstance(data, dict) and data.get("business_km") is None:
            data = {**data, "business_km": 0}
        return data


# ---------------------------------------------------------------------------
# System setting value update
# ---------------------------------------------------------------------------

class SystemSettingValueSchema(Schema):
    value = fields.Raw(required=True, allow_none=True)


# ---------------------------------------------------------------------------
# Form-data upload schemas (validate request.form.to_dict(), not JSON bodies)
# ---------------------------------------------------------------------------

class ClientDocumentUploadSchema(Schema):
    class Meta:
        unknown = EXCLUDE
    document_category_id = fields.Int(required=True)
    policy_id             = fields.Int(load_default=None, allow_none=True)
    notes                 = fields.Str(load_default=None, allow_none=True)


class CommAppDocumentTemplateUploadSchema(Schema):
    class Meta:
        unknown = EXCLUDE
    name        = fields.Str(required=True, validate=validate.Length(min=1))
    description = fields.Str(load_default='', allow_none=True)
    category    = fields.Str(load_default='commercial_application')


class DocumentTemplateUploadSchema(Schema):
    class Meta:
        unknown = EXCLUDE
    name                    = fields.Str(required=True, validate=validate.Length(min=1))
    description             = fields.Str(load_default=None, allow_none=True)
    category                = fields.Str(load_default='general')
    requires_policy         = fields.Boolean(load_default=False)
    policy_type             = fields.Str(load_default=None, allow_none=True)
    show_coverages          = fields.Boolean(load_default=False)
    show_certificate_holder = fields.Boolean(load_default=False)
    show_named_insured      = fields.Boolean(load_default=False)
    template_purpose        = fields.Str(load_default=None, allow_none=True)
    coverage_template_id    = fields.Int(load_default=None, allow_none=True)


class CommAppSignOffCreateSchema(Schema):
    class Meta:
        unknown = EXCLUDE
    name        = fields.Str(required=True, validate=validate.Length(min=1))
    category    = fields.Str(required=True, validate=validate.Length(min=1))
    description = fields.Str(load_default=None, allow_none=True)

    @pre_load
    def _strip_fields(self, data, **kwargs):
        data = dict(data)
        for key in ('name', 'category', 'description'):
            if isinstance(data.get(key), str):
                data[key] = data[key].strip() or None
        return data


class SuggestFieldMappingsSchema(Schema):
    variable              = fields.Str(load_default=None, allow_none=True)
    variables             = fields.List(fields.Str(), load_default=None, allow_none=True)
    top_n                 = fields.Int(load_default=5)
    document_template_id  = fields.Raw(load_default=None, allow_none=True)

    @validates_schema
    def _require_variable_or_variables(self, data, **kwargs):
        if not data.get('variables') and not data.get('variable'):
            raise MarshmallowValidationError("'variable' or 'variables' is required")
