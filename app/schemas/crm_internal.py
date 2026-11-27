"""Pydantic v2 validation models and serializers for internal CRM & intake workflows.

Replaces the legacy Marshmallow ``app/api/schemas.py`` and
``app/api/policy_rewrite_intake_schemas.py`` modules while preserving exact
wire-format compatibility, strict contact/ID validation, and query-count
gating on Account / PolicyTerm projections.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from copy import deepcopy
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal

from pydantic import (
    AfterValidator,
    BeforeValidator,
    Field,
    StrictBool,
    StrictStr,
    model_validator,
)

from app.validation import (
    DomainValidationError,
    FiniteDecimal,
    LenientModel,
    PositiveStrictInt,
    StrictModel,
    validate_payload,
)

# ---------------------------------------------------------------------------
# Shared domain scalars & helpers
# ---------------------------------------------------------------------------

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_KEY_RE = r"^[A-Za-z0-9_-]{1,64}$"
_CUSTOMER_CODE_RE = r"^[0-9]{6}$"


def _parse_iso_date(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, datetime):
        raise ValueError("Not a valid date.")
    if isinstance(value, date):
        return value
    if isinstance(value, str) and _ISO_DATE_RE.fullmatch(value):
        try:
            return date.fromisoformat(value)
        except ValueError as exc:
            raise ValueError("Not a valid date.") from exc
    raise ValueError("Not a valid date.")


def _validate_email_str(value: str) -> str:
    if not _EMAIL_RE.fullmatch(value):
        raise ValueError("Not a valid email address.")
    return value


def _reject_bool_int(value: Any) -> Any:
    if isinstance(value, bool):
        raise ValueError("Not a valid integer.")
    return value


def _validate_non_negative_decimal(value: Decimal) -> Decimal:
    if value < 0:
        raise ValueError("Must be greater than or equal to 0.")
    return value


def _validate_commission_rate(value: Decimal) -> Decimal:
    if value < 0 or value > 1:
        raise ValueError("Must be between 0 and 1.")
    return value


StrictIsoDate = Annotated[date, BeforeValidator(_parse_iso_date)]
NonBoolInt = Annotated[int, BeforeValidator(_reject_bool_int)]
NonBoolNonNegativeInt = Annotated[int, BeforeValidator(_reject_bool_int), Field(ge=0)]
NonNegativeFiniteDecimal = Annotated[
    FiniteDecimal,
    AfterValidator(_validate_non_negative_decimal),
]
CommissionRateDecimal = Annotated[
    FiniteDecimal,
    AfterValidator(_validate_commission_rate),
]
EmailStr = Annotated[
    StrictStr,
    Field(min_length=1, max_length=254),
    AfterValidator(_validate_email_str),
]


def _fmt_date(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return str(value)


def _fmt_decimal(value: Any, *, places: int = 2) -> float | None:
    if value is None:
        return None
    return round(float(value), places)


def _dump_contact_list(value: Any) -> list[dict[str, Any]] | None:
    if value is None:
        return None
    if not isinstance(value, list):
        return None
    return [deepcopy(item) if isinstance(item, dict) else item for item in value]


# ---------------------------------------------------------------------------
# Contact array entry models
# ---------------------------------------------------------------------------


class PhoneEntryModel(StrictModel):
    type: StrictStr = Field(min_length=1, max_length=64)
    number: StrictStr = Field(min_length=1, max_length=64)
    is_primary: StrictBool = False


class EmailEntryModel(StrictModel):
    type: StrictStr = Field(min_length=1, max_length=64)
    email: EmailStr
    is_primary: StrictBool = False


class AddressEntryModel(StrictModel):
    type: Literal["mailing", "home", "billing", "other"]
    is_primary: StrictBool = False
    address1: StrictStr | None = Field(default=None, max_length=256)
    address2: StrictStr | None = Field(default=None, max_length=256)
    city: StrictStr | None = Field(default=None, max_length=128)
    province: StrictStr | None = Field(default=None, max_length=64)
    postal_code: StrictStr | None = Field(default=None, max_length=32)


class _PhonesContainer(StrictModel):
    phones: list[PhoneEntryModel] | None = None


class _EmailsContainer(StrictModel):
    emails: list[EmailEntryModel] | None = None


class _AddressesContainer(StrictModel):
    addresses: list[AddressEntryModel] | None = None


_CONTACT_CONTAINERS: dict[str, type[StrictModel]] = {
    "phones": _PhonesContainer,
    "emails": _EmailsContainer,
    "addresses": _AddressesContainer,
}


def validate_member_contact_field(field: str, values: Any) -> list[dict[str, Any]]:
    """Validate a single Member contact array (``phones``, ``emails``, or ``addresses``)."""
    container_cls = _CONTACT_CONTAINERS.get(field)
    if container_cls is None:
        raise DomainValidationError({field: [f"Unsupported contact field: {field}"]})
    model = validate_payload(container_cls, {field: values})
    dumped = model.model_dump(exclude_unset=True)
    result = dumped.get(field)
    return list(result) if isinstance(result, list) else []


# ---------------------------------------------------------------------------
# Member input models & serializers
# ---------------------------------------------------------------------------


class MemberProfileUpdateModel(StrictModel):
    company_name: StrictStr | None = Field(default=None, max_length=128)
    first_name: StrictStr | None = Field(default=None, max_length=64)
    last_name: StrictStr | None = Field(default=None, max_length=64)
    dob: StrictIsoDate | None = None
    phones: list[PhoneEntryModel] | None = None
    emails: list[EmailEntryModel] | None = None
    addresses: list[AddressEntryModel] | None = None
    notes: StrictStr | None = None


class MemberLinkUpdateModel(StrictModel):
    member_type: Literal["insured", "contact", "entity"] = "contact"
    relationship: StrictStr | None = Field(default=None, max_length=64)
    is_primary: bool = False


class MemberLinkCreationModel(StrictModel):
    member_id: PositiveStrictInt | None = None
    member_type: Literal["insured", "contact", "entity"]
    relationship: StrictStr | None = Field(default=None, max_length=64)
    is_primary: bool = False


class AccountMemberCreateCommandModel(StrictModel):
    member_id: PositiveStrictInt | None = None
    member_type: Literal["insured", "contact", "entity"]
    relationship: StrictStr | None = Field(default=None, max_length=64)
    is_primary: bool = False
    company_name: StrictStr | None = Field(default=None, max_length=128)
    first_name: StrictStr | None = Field(default=None, max_length=64)
    last_name: StrictStr | None = Field(default=None, max_length=64)
    dob: StrictIsoDate | None = None
    phones: list[PhoneEntryModel] | None = None
    emails: list[EmailEntryModel] | None = None
    addresses: list[AddressEntryModel] | None = None
    notes: StrictStr | None = None


def validate_member_profile(payload: Any, *, partial: bool = True) -> dict[str, Any]:
    """Validate Member profile fields (rejecting unknown or read-only keys)."""
    model = validate_payload(MemberProfileUpdateModel, payload)
    data = model.model_dump(exclude_unset=True)
    if not partial:
        for array_field in ("phones", "emails", "addresses"):
            if array_field not in data:
                data[array_field] = []
    return data


def validate_member_link_update(payload: Any, *, partial: bool = True) -> dict[str, Any]:
    """Validate per-account link updates."""
    if not isinstance(payload, Mapping):
        raise DomainValidationError({"_schema": ["Invalid input type."]})
    if not partial and "member_type" not in payload:
        raise DomainValidationError({"member_type": ["Missing data for required field."]})
    model = validate_payload(MemberLinkUpdateModel, payload)
    data = model.model_dump(exclude_unset=True)
    if not partial and "is_primary" not in data:
        data["is_primary"] = False
    return data


def validate_member_link_creation(payload: Any) -> dict[str, Any]:
    """Validate per-account link creation payload."""
    model = validate_payload(MemberLinkCreationModel, payload)
    data = model.model_dump(exclude_unset=True)
    if "is_primary" not in data:
        data["is_primary"] = False
    return data


def dump_member(member: Any) -> dict[str, Any]:
    """Serialize an ``AccountMember`` ORM row matching the legacy wire contract."""
    return {
        "id": member.id,
        "version": getattr(member, "_version", None),
        "member_type": member.primary_member_type,
        "relationship": member.relationship,
        "company_name": member.company_name,
        "first_name": member.first_name,
        "last_name": member.last_name,
        "dob": _fmt_date(member.dob),
        "phones": _dump_contact_list(member.phones),
        "emails": _dump_contact_list(member.emails),
        "addresses": _dump_contact_list(member.addresses),
        "is_primary": member.is_primary,
        "notes": member.notes,
        "google_contact_id": member.google_contact_id,
        "created_at": _fmt_date(member.created_at),
        "updated_at": _fmt_date(member.updated_at),
    }


# ---------------------------------------------------------------------------
# Account input models & serializers
# ---------------------------------------------------------------------------


class AccountUpdateModel(LenientModel):
    customer_code: StrictStr = Field(default="000000", min_length=6, max_length=6)
    customer_type: Literal["personal", "commercial"] | None = None
    name: StrictStr = Field(default="placeholder", min_length=1, max_length=128)
    contact: StrictStr | None = Field(default=None, max_length=128)
    phones: list[PhoneEntryModel] | None = None
    emails: list[EmailEntryModel] | None = None
    address1: StrictStr | None = Field(default=None, max_length=256)
    address2: StrictStr | None = Field(default=None, max_length=256)
    city: StrictStr | None = Field(default=None, max_length=128)
    province: StrictStr | None = Field(default=None, max_length=64)
    postal_code: StrictStr | None = Field(default=None, max_length=32)
    notes: StrictStr | None = None
    active: bool | None = None
    is_prospect: bool = False
    lifecycle_status: StrictStr | None = Field(default=None, max_length=32)
    source: StrictStr | None = Field(default=None, max_length=64)
    prospect_stage: StrictStr | None = Field(default=None, max_length=64)
    converted_from_prospect_id: NonBoolInt | None = None
    do_not_solicit: bool = False
    follow_up_date: StrictIsoDate | None = None
    estimated_annual_premium: NonNegativeFiniteDecimal | None = None
    brokerage_id: PositiveStrictInt | None = None
    branch_id: PositiveStrictInt | None = None
    writing_user_id: PositiveStrictInt | None = None


class AccountCreateModel(LenientModel):
    customer_code: StrictStr = Field(min_length=6, max_length=6)
    customer_type: Literal["personal", "commercial"] | None = None
    name: StrictStr = Field(min_length=1, max_length=128)
    contact: StrictStr | None = Field(default=None, max_length=128)
    phones: list[PhoneEntryModel] | None = None
    emails: list[EmailEntryModel] | None = None
    address1: StrictStr | None = Field(default=None, max_length=256)
    address2: StrictStr | None = Field(default=None, max_length=256)
    city: StrictStr | None = Field(default=None, max_length=128)
    province: StrictStr | None = Field(default=None, max_length=64)
    postal_code: StrictStr | None = Field(default=None, max_length=32)
    notes: StrictStr | None = None
    active: bool | None = None
    is_prospect: bool = False
    lifecycle_status: StrictStr | None = Field(default=None, max_length=32)
    source: StrictStr | None = Field(default=None, max_length=64)
    prospect_stage: StrictStr | None = Field(default=None, max_length=64)
    converted_from_prospect_id: NonBoolInt | None = None
    do_not_solicit: bool = False
    follow_up_date: StrictIsoDate | None = None
    estimated_annual_premium: NonNegativeFiniteDecimal | None = None
    brokerage_id: PositiveStrictInt | None = None
    branch_id: PositiveStrictInt | None = None
    writing_user_id: PositiveStrictInt | None = None
    members: list[AccountMemberCreateCommandModel] = Field(default_factory=list)


class AccountOwnershipModel(LenientModel):
    brokerage_id: PositiveStrictInt
    branch_id: PositiveStrictInt
    writing_user_id: PositiveStrictInt


def validate_account_create(payload: Any) -> dict[str, Any]:
    """Validate Account creation payload (silently ignores read-only / unknown keys)."""
    model = validate_payload(AccountCreateModel, payload)
    data = model.model_dump(exclude_unset=True)
    member_cmds: list[dict[str, Any]] = []
    for member_model in model.members:
        entry = member_model.model_dump(exclude_unset=True)
        if "is_primary" not in entry:
            entry["is_primary"] = False
        member_cmds.append(entry)
    data["members"] = member_cmds
    return data


def validate_account_update(payload: Any) -> dict[str, Any]:
    """Validate partial Account update payload (silently ignores read-only / unknown keys)."""
    model = validate_payload(AccountUpdateModel, payload)
    return model.model_dump(exclude_unset=True)


def validate_account_ownership(payload: Any) -> dict[str, int]:
    """Validate required non-null ownership IDs on an Account ownership update."""
    model = validate_payload(AccountOwnershipModel, payload)
    return {
        "brokerage_id": model.brokerage_id,
        "branch_id": model.branch_id,
        "writing_user_id": model.writing_user_id,
    }


_ACCOUNT_DEFAULT_FIELDS: tuple[str, ...] = (
    "version",
    "customer_code",
    "customer_type",
    "name",
    "contact",
    "phones",
    "emails",
    "primary_phone",
    "primary_email",
    "address1",
    "address2",
    "city",
    "province",
    "postal_code",
    "notes",
    "active",
    "policy_rewrite_enabled",
    "is_test_data",
    "policy_rewrite_available",
    "policy_rewrite_global_enabled",
    "is_prospect",
    "lifecycle_status",
    "source",
    "prospect_stage",
    "converted_from_prospect_id",
    "do_not_solicit",
    "follow_up_date",
    "estimated_annual_premium",
    "created_at",
    "updated_at",
    "brokerage_id",
    "branch_id",
    "writing_user_id",
    "account_members",
)


def dump_account(
    account: Any,
    *,
    only: Iterable[str] | None = None,
    include_events: bool = False,
) -> dict[str, Any]:
    """Serialize an ``Account`` ORM row matching ``AccountSchema.dump``."""
    del include_events  # legacy parameter retained for signature compatibility
    fields = list(only) if only is not None else list(_ACCOUNT_DEFAULT_FIELDS)
    out: dict[str, Any] = {}

    for field in fields:
        if field == "version":
            out["version"] = getattr(account, "_version", None)
        elif field in (
            "customer_code",
            "customer_type",
            "name",
            "contact",
            "primary_phone",
            "primary_email",
            "address1",
            "address2",
            "city",
            "province",
            "postal_code",
            "notes",
            "active",
            "policy_rewrite_enabled",
            "is_test_data",
            "is_prospect",
            "lifecycle_status",
            "source",
            "prospect_stage",
            "converted_from_prospect_id",
            "do_not_solicit",
            "brokerage_id",
            "branch_id",
            "writing_user_id",
        ):
            out[field] = getattr(account, field)
        elif field == "phones":
            out["phones"] = _dump_contact_list(account.phones)
        elif field == "emails":
            out["emails"] = _dump_contact_list(account.emails)
        elif field == "follow_up_date":
            out["follow_up_date"] = _fmt_date(account.follow_up_date)
        elif field == "estimated_annual_premium":
            out["estimated_annual_premium"] = _fmt_decimal(
                account.estimated_annual_premium, places=2
            )
        elif field == "created_at":
            out["created_at"] = _fmt_date(account.created_at)
        elif field == "updated_at":
            out["updated_at"] = _fmt_date(account.updated_at)
        elif field == "policy_rewrite_available":
            from app.services.policy.rewrite_rollout import is_policy_rewrite_available

            out["policy_rewrite_available"] = is_policy_rewrite_available(account)
        elif field == "policy_rewrite_global_enabled":
            from app.services.policy.rewrite_rollout import is_policy_rewrite_globally_enabled

            out["policy_rewrite_global_enabled"] = is_policy_rewrite_globally_enabled()
        elif field == "account_members":
            members = getattr(account, "account_members", None)
            out["account_members"] = (
                [dump_member(m) for m in members] if members is not None else None
            )

    return out


def dump_accounts(
    accounts: Iterable[Any],
    *,
    only: Iterable[str] | None = None,
    include_events: bool = False,
) -> list[dict[str, Any]]:
    return [
        dump_account(account, only=only, include_events=include_events)
        for account in accounts
    ]


# ---------------------------------------------------------------------------
# Auto driver details normalization (used by driver_contract.py)
# ---------------------------------------------------------------------------


class AutoDriverAssignmentModel(StrictModel):
    vehicle_key: StrictStr = Field(min_length=1, max_length=64)
    role: Literal["principal", "secondary", "occasional", "excluded"]


class AutoDriverSuspensionModel(StrictModel):
    date: StrictIsoDate | None = None
    description: StrictStr | None = Field(default=None, max_length=1000)
    duration_months: NonBoolNonNegativeInt | None = None
    reinstate_date: StrictIsoDate | None = None

    @model_validator(mode="after")
    def validate_dates(self) -> AutoDriverSuspensionModel:
        if self.date and self.reinstate_date and self.reinstate_date < self.date:
            raise DomainValidationError(
                {"reinstate_date": ["Reinstatement cannot precede suspension."]}
            )
        return self


class AutoDriverDetailsModel(StrictModel):
    suspensions: list[AutoDriverSuspensionModel] = Field(default_factory=list, max_length=200)
    vehicle_assignments: list[AutoDriverAssignmentModel] | None = Field(
        default=None, max_length=100
    )


def normalize_driver_details_payload(fields: Mapping[str, Any]) -> dict[str, Any]:
    """Validate and JSON-normalize ``suspensions`` and ``vehicle_assignments``."""
    model = validate_payload(AutoDriverDetailsModel, fields)
    result: dict[str, Any] = {}
    if "suspensions" in model.model_fields_set:
        result["suspensions"] = [item.model_dump(mode="json") for item in model.suspensions]
    if "vehicle_assignments" in model.model_fields_set:
        result["vehicle_assignments"] = (
            None
            if model.vehicle_assignments is None
            else [item.model_dump(mode="json") for item in model.vehicle_assignments]
        )
    return result


# ---------------------------------------------------------------------------
# Prospect Quote Intake models
# ---------------------------------------------------------------------------


class ProspectAutoQuoteMemberCommandModel(StrictModel):
    key: StrictStr = Field(pattern=_KEY_RE)
    member_id: PositiveStrictInt | None = None
    first_name: StrictStr | None = Field(default=None, max_length=64)
    last_name: StrictStr | None = Field(default=None, max_length=64)
    dob: StrictIsoDate | None = None
    relationship: StrictStr | None = Field(default=None, max_length=64)
    phones: list[PhoneEntryModel] = Field(default_factory=list, max_length=50)
    emails: list[EmailEntryModel] = Field(default_factory=list, max_length=50)
    addresses: list[AddressEntryModel] = Field(default_factory=list, max_length=50)
    merge_contacts: bool = False
    member_version: PositiveStrictInt = 1

    def to_command_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "key": self.key,
            "member_id": self.member_id,
            "first_name": self.first_name,
            "last_name": self.last_name,
            "dob": self.dob,
            "relationship": self.relationship,
            "merge_contacts": self.merge_contacts,
        }
        if "phones" in self.model_fields_set:
            out["phones"] = [p.model_dump(exclude_unset=True) for p in self.phones]
        if "emails" in self.model_fields_set:
            out["emails"] = [e.model_dump(exclude_unset=True) for e in self.emails]
        if "addresses" in self.model_fields_set:
            out["addresses"] = [a.model_dump(exclude_unset=True) for a in self.addresses]
        if "member_version" in self.model_fields_set:
            out["member_version"] = self.member_version
        return out


def _validate_member_commands(members: list[ProspectAutoQuoteMemberCommandModel]) -> None:
    member_errors: dict[int, dict[str, list[str]]] = {}
    for index, member in enumerate(members):
        if member.member_id is not None:
            if any(getattr(member, field) for field in ("first_name", "last_name", "dob")):
                member_errors[index] = {
                    "member_id": [
                        "Choose an existing Member or provide a new profile, not both."
                    ]
                }
                continue
            if member.merge_contacts:
                if "member_version" not in member.model_fields_set:
                    member_errors[index] = {
                        "member_version": [
                            "Reload the Member profile before merging contacts."
                        ]
                    }
                    continue
            elif any(
                field in member.model_fields_set for field in ("phones", "emails", "addresses")
            ):
                member_errors[index] = {
                    "merge_contacts": [
                        "Explicitly approve adding contact details to an existing Member."
                    ]
                }
                continue
        elif not (member.first_name or member.last_name):
            member_errors[index] = {
                "first_name": ["Enter a name or select an existing Member."]
            }
            continue
        if member.member_id is None and (
            member.merge_contacts or "member_version" in member.model_fields_set
        ):
            member_errors[index] = {
                "merge_contacts": ["Contact merging applies only to an existing Member."]
            }
    if member_errors:
        raise DomainValidationError({"members": member_errors})


def _validate_intake_references(
    *,
    members: list[ProspectAutoQuoteMemberCommandModel],
    named_insured_key: str,
    driver_member_keys: list[str],
    existing_customer_code: str | None,
    account_name: str | None,
    start_date: date | None = None,
    expiry_date: date | None = None,
) -> None:
    keys = [member.key for member in members]
    if len(keys) != len(set(keys)):
        raise DomainValidationError({"members": ["Member keys must be unique."]})

    by_key = {member.key: member for member in members}
    if named_insured_key not in by_key:
        raise DomainValidationError(
            {"named_insured_key": ["Select a Member for the named insured."]}
        )
    if any(key not in by_key for key in driver_member_keys):
        raise DomainValidationError(
            {"driver_member_keys": ["Every imported driver must resolve to a Member."]}
        )
    if len(driver_member_keys) != len(set(driver_member_keys)):
        raise DomainValidationError(
            {"driver_member_keys": ["Each imported driver must resolve to a distinct Member."]}
        )
    selected_ids = [member.member_id for member in members if member.member_id is not None]
    if len(set(selected_ids)) != len(selected_ids):
        raise DomainValidationError(
            {"members": ["A Member cannot be selected more than once."]}
        )
    if set(keys) != {named_insured_key, *driver_member_keys}:
        raise DomainValidationError(
            {"members": ["Remove people who are not the named insured or an imported driver."]}
        )
    if not existing_customer_code and not (account_name or "").strip():
        raise DomainValidationError(
            {"account_name": ["An account name is required when creating a prospect."]}
        )
    if start_date and expiry_date and expiry_date <= start_date:
        raise DomainValidationError(
            {"expiry_date": ["Expiry must be after the effective date."]}
        )


class ProspectAutoQuoteIntakeModel(StrictModel):
    existing_customer_code: StrictStr | None = Field(default=None, pattern=_CUSTOMER_CODE_RE)
    account_name: StrictStr | None = Field(default=None, max_length=128)
    members: list[ProspectAutoQuoteMemberCommandModel] = Field(min_length=1, max_length=50)
    named_insured_key: StrictStr = Field(pattern=_KEY_RE)
    driver_member_keys: list[Annotated[StrictStr, Field(pattern=_KEY_RE)]] = Field(
        default_factory=list, max_length=50
    )
    extracted: dict[str, Any]
    start_date: StrictIsoDate | None = None
    expiry_date: StrictIsoDate | None = None
    premium: NonNegativeFiniteDecimal | None = None
    insurer_name: StrictStr | None = Field(default=None, max_length=255)
    insurance_company_id: PositiveStrictInt | None = None
    line_of_business_id: PositiveStrictInt | None = None


class RewriteProspectQuoteIntakeModel(StrictModel):
    existing_customer_code: StrictStr | None = Field(default=None, pattern=_CUSTOMER_CODE_RE)
    account_name: StrictStr | None = Field(default=None, max_length=128)
    members: list[ProspectAutoQuoteMemberCommandModel] = Field(min_length=1, max_length=50)
    named_insured_key: StrictStr = Field(pattern=_KEY_RE)
    driver_member_keys: list[Annotated[StrictStr, Field(pattern=_KEY_RE)]] = Field(
        default_factory=list, max_length=50
    )
    coverage_type: Literal["auto", "home"]
    quote: dict[str, Any]


def validate_prospect_auto_quote_intake(payload: Any) -> dict[str, Any]:
    """Validate a prospect auto-quote intake command."""
    model = validate_payload(ProspectAutoQuoteIntakeModel, payload)
    _validate_member_commands(model.members)
    _validate_intake_references(
        members=model.members,
        named_insured_key=model.named_insured_key,
        driver_member_keys=model.driver_member_keys,
        existing_customer_code=model.existing_customer_code,
        account_name=model.account_name,
        start_date=model.start_date,
        expiry_date=model.expiry_date,
    )
    return {
        "existing_customer_code": model.existing_customer_code,
        "account_name": model.account_name,
        "members": [member.to_command_dict() for member in model.members],
        "named_insured_key": model.named_insured_key,
        "driver_member_keys": list(model.driver_member_keys),
        "extracted": dict(model.extracted),
        "start_date": model.start_date,
        "expiry_date": model.expiry_date,
        "premium": model.premium,
        "insurer_name": model.insurer_name,
        "insurance_company_id": model.insurance_company_id,
        "line_of_business_id": model.line_of_business_id,
    }


def validate_rewrite_prospect_quote_intake(payload: Any) -> dict[str, Any]:
    """Validate a rewrite prospect quote intake command (auto or home)."""
    from app.schemas.policy_rewrite import PolicyRewriteProspectQuoteInput

    model = validate_payload(RewriteProspectQuoteIntakeModel, payload)
    _validate_member_commands(model.members)
    _validate_intake_references(
        members=model.members,
        named_insured_key=model.named_insured_key,
        driver_member_keys=model.driver_member_keys,
        existing_customer_code=model.existing_customer_code,
        account_name=model.account_name,
    )
    try:
        validated_quote = validate_payload(PolicyRewriteProspectQuoteInput, model.quote).to_command_dict()
    except DomainValidationError as exc:
        raise DomainValidationError({"quote": exc.details}) from exc

    return {
        "existing_customer_code": model.existing_customer_code,
        "account_name": model.account_name,
        "members": [member.to_command_dict() for member in model.members],
        "named_insured_key": model.named_insured_key,
        "driver_member_keys": list(model.driver_member_keys),
        "coverage_type": model.coverage_type,
        "quote": validated_quote,
    }
