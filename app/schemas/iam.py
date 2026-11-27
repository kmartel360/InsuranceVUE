"""Pydantic v2 request and response contracts for Users, Roles, and IAM Access Control."""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal
from typing import Annotated, Any, Literal

from pydantic import Field, field_validator, model_validator

from app.schemas.auth import AuthProviderInfo
from app.validation import LenientModel, StrictModel

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
UserLevelLiteral = Literal["agent", "branch_manager", "regional_manager", "corporate"]
AccessScopeLiteral = Literal["unrestricted", "brokerage", "branch", "none"]
PrimaryPhoneTypeLiteral = Literal["office", "mobile"]


def _validate_email_value(value: str) -> str:
    cleaned = value.strip()
    if not _EMAIL_RE.fullmatch(cleaned):
        raise ValueError("Not a valid email address.")
    return cleaned


def _validate_strong_password(value: str) -> str:
    if len(value) < 12:
        raise ValueError("Password must be at least 12 characters long.")
    if not re.search(r"[A-Z]", value):
        raise ValueError("Password must contain at least one uppercase letter.")
    if not re.search(r"[a-z]", value):
        raise ValueError("Password must contain at least one lowercase letter.")
    if not re.search(r"[0-9]", value):
        raise ValueError("Password must contain at least one number.")
    return value


def _empty_str_to_none(value: Any) -> Any:
    if isinstance(value, str) and value.strip() == "":
        return None
    return value


# ---------------------------------------------------------------------------
# Request Contracts
# ---------------------------------------------------------------------------


class AdminCreateUserRequest(LenientModel):
    email: Annotated[str, Field(min_length=1, max_length=255)]
    password: Annotated[str, Field(min_length=12, max_length=256)]
    username: Annotated[str | None, Field(default=None, max_length=255)] = None
    active: bool = True
    is_admin: bool = False
    confirmed: bool = True
    role_ids: list[int] = Field(default_factory=list)

    first_name: Annotated[str | None, Field(default=None, max_length=100)] = None
    middle_name: Annotated[str | None, Field(default=None, max_length=100)] = None
    last_name: Annotated[str | None, Field(default=None, max_length=100)] = None
    business_name: Annotated[str | None, Field(default=None, max_length=256)] = None
    phone: Annotated[str | None, Field(default=None, max_length=64)] = None
    office_phone: Annotated[str | None, Field(default=None, max_length=64)] = None
    mobile_phone: Annotated[str | None, Field(default=None, max_length=64)] = None
    primary_phone_type: PrimaryPhoneTypeLiteral | None = None
    address: Annotated[str | None, Field(default=None, max_length=512)] = None
    city: Annotated[str | None, Field(default=None, max_length=128)] = None
    province: Annotated[str | None, Field(default=None, max_length=64)] = None
    postal_code: Annotated[str | None, Field(default=None, max_length=16)] = None
    country: Annotated[str | None, Field(default=None, max_length=64)] = None

    brokerage_id: int | None = None
    branch_id: int | None = None
    user_level: UserLevelLiteral | None = None
    department: Annotated[str | None, Field(default=None, max_length=100)] = None
    employment_type: Annotated[str | None, Field(default=None, max_length=50)] = None
    employee_number: Annotated[str | None, Field(default=None, max_length=50)] = None
    hire_date: date | None = None
    license_number: Annotated[str | None, Field(default=None, max_length=100)] = None
    license_expiry: date | None = None
    license_province: Annotated[str | None, Field(default=None, max_length=50)] = None

    can_manage_branches: bool = False
    can_view_all_clients: bool = False
    accessible_branch_ids: list[int] = Field(default_factory=list)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return _validate_email_value(value)

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        return _validate_strong_password(value)

    @field_validator(
        "username",
        "business_name",
        "phone",
        "office_phone",
        "mobile_phone",
        "primary_phone_type",
        "address",
        "city",
        "province",
        "postal_code",
        "country",
        "user_level",
        "department",
        "employment_type",
        "employee_number",
        "hire_date",
        "license_number",
        "license_expiry",
        "license_province",
        mode="before",
    )
    @classmethod
    def coerce_empty_to_none(cls, value: Any) -> Any:
        return _empty_str_to_none(value)


class AdminUpdateUserRequest(LenientModel):
    email: Annotated[str | None, Field(default=None, max_length=255)] = None
    username: Annotated[str | None, Field(default=None, max_length=255)] = None
    active: bool | None = None
    is_admin: bool | None = None
    role_ids: list[int] | None = None

    first_name: Annotated[str | None, Field(default=None, max_length=100)] = None
    middle_name: Annotated[str | None, Field(default=None, max_length=100)] = None
    last_name: Annotated[str | None, Field(default=None, max_length=100)] = None
    business_name: Annotated[str | None, Field(default=None, max_length=256)] = None
    phone: Annotated[str | None, Field(default=None, max_length=64)] = None
    office_phone: Annotated[str | None, Field(default=None, max_length=64)] = None
    mobile_phone: Annotated[str | None, Field(default=None, max_length=64)] = None
    primary_phone_type: PrimaryPhoneTypeLiteral | None = None
    address: Annotated[str | None, Field(default=None, max_length=512)] = None
    city: Annotated[str | None, Field(default=None, max_length=128)] = None
    province: Annotated[str | None, Field(default=None, max_length=64)] = None
    postal_code: Annotated[str | None, Field(default=None, max_length=16)] = None
    country: Annotated[str | None, Field(default=None, max_length=64)] = None

    brokerage_id: int | None = None
    branch_id: int | None = None
    user_level: UserLevelLiteral | None = None
    department: Annotated[str | None, Field(default=None, max_length=100)] = None
    employment_type: Annotated[str | None, Field(default=None, max_length=50)] = None
    employee_number: Annotated[str | None, Field(default=None, max_length=50)] = None
    hire_date: date | None = None
    termination_date: date | None = None
    reports_to_user_id: int | None = None
    license_number: Annotated[str | None, Field(default=None, max_length=100)] = None
    license_expiry: date | None = None
    license_province: Annotated[str | None, Field(default=None, max_length=50)] = None
    base_salary: Decimal | None = None
    default_commission_structure_id: int | None = None
    monthly_target_policies: int | None = None
    monthly_target_revenue: Decimal | None = None

    can_manage_branches: bool | None = None
    can_view_all_clients: bool | None = None
    accessible_branch_ids: list[int] | None = None

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _validate_email_value(value)

    @field_validator(
        "business_name",
        "phone",
        "office_phone",
        "mobile_phone",
        "primary_phone_type",
        "address",
        "city",
        "province",
        "postal_code",
        "country",
        "user_level",
        "hire_date",
        "termination_date",
        "license_expiry",
        "base_salary",
        "monthly_target_revenue",
        mode="before",
    )
    @classmethod
    def coerce_empty_to_none(cls, value: Any) -> Any:
        return _empty_str_to_none(value)


class UpdateUserOrganizationalRequest(LenientModel):
    brokerage_id: int | None = None
    branch_id: int | None = None
    user_level: UserLevelLiteral | None = None
    department: Annotated[str | None, Field(default=None, max_length=100)] = None
    employment_type: Annotated[str | None, Field(default=None, max_length=50)] = None
    hire_date: date | None = None
    termination_date: date | None = None
    employee_number: Annotated[str | None, Field(default=None, max_length=50)] = None
    reports_to_user_id: int | None = None
    license_number: Annotated[str | None, Field(default=None, max_length=100)] = None
    license_expiry: date | None = None
    license_province: Annotated[str | None, Field(default=None, max_length=50)] = None
    base_salary: Decimal | None = None
    default_commission_structure_id: int | None = None
    can_manage_branches: bool | None = None
    can_view_all_clients: bool | None = None
    accessible_branch_ids: list[int] | None = None
    monthly_target_policies: int | None = None
    monthly_target_revenue: Decimal | None = None

    @field_validator(
        "user_level",
        "hire_date",
        "termination_date",
        "license_expiry",
        "base_salary",
        "monthly_target_revenue",
        mode="before",
    )
    @classmethod
    def coerce_empty_to_none(cls, value: Any) -> Any:
        return _empty_str_to_none(value)


class UpdateBranchAccessRequest(LenientModel):
    accessible_branch_ids: list[int] | None = None
    can_view_all_clients: bool | None = None
    can_manage_branches: bool | None = None


class AdminResetPasswordRequest(LenientModel):
    new_password: Annotated[str, Field(min_length=12, max_length=256)]

    @field_validator("new_password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        return _validate_strong_password(value)


class UpdateSelfProfileRequest(StrictModel):
    """Self-service profile updates are restricted strictly to broker phone numbers.

    Identity (email, username, legal name), address, organization, licensing, and
    access controls are strictly administrator-managed and rejected if submitted here.
    """

    office_phone: Annotated[str | None, Field(default=None, max_length=64)] = None
    mobile_phone: Annotated[str | None, Field(default=None, max_length=64)] = None
    primary_phone_type: PrimaryPhoneTypeLiteral | None = None

    @field_validator("office_phone", "mobile_phone", "primary_phone_type", mode="before")
    @classmethod
    def coerce_empty_to_none(cls, value: Any) -> Any:
        return _empty_str_to_none(value)


class ChangeSelfPasswordRequest(LenientModel):
    current_password: Annotated[str, Field(min_length=1, max_length=256)]
    new_password: Annotated[str, Field(min_length=12, max_length=256)]
    confirm_password: Annotated[str | None, Field(default=None, max_length=256)] = None

    @field_validator("new_password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        return _validate_strong_password(value)

    @model_validator(mode="after")
    def validate_confirm_match(self) -> ChangeSelfPasswordRequest:
        if self.confirm_password is not None and self.new_password != self.confirm_password:
            raise ValueError("Passwords do not match.")
        return self


class CreateRoleRequest(LenientModel):
    name: Annotated[str, Field(min_length=2, max_length=80)]
    description: Annotated[str | None, Field(default=None, max_length=255)] = None
    permissions: list[str] = Field(default_factory=list)


class UpdateRoleRequest(LenientModel):
    name: Annotated[str | None, Field(default=None, min_length=2, max_length=80)] = None
    description: Annotated[str | None, Field(default=None, max_length=255)] = None
    permissions: list[str] | None = None


# ---------------------------------------------------------------------------
# Response Contracts (Source of Truth for OpenAPI → TypeScript)
# ---------------------------------------------------------------------------


class PermissionDefinitionResponse(LenientModel):
    key: str
    group: str
    label: str
    description: str


class PermissionCatalogueResponse(LenientModel):
    data: list[PermissionDefinitionResponse]


class EffectiveAccessResponse(LenientModel):
    scope: AccessScopeLiteral
    scope_label: str
    accessible_branch_ids: list[int]
    permissions: list[str]
    warnings: list[str]


class IamRoleSummary(LenientModel):
    id: int
    name: str
    description: str | None = None
    permissions: list[str] = Field(default_factory=list)


class IamRoleResponse(IamRoleSummary):
    user_count: int = 0
    is_system: bool = False


class RolesListResponse(LenientModel):
    data: list[IamRoleResponse]


class RoleEnvelope(LenientModel):
    message: str
    data: IamRoleResponse


class BranchRefResponse(LenientModel):
    id: int
    name: str


class PersonalInfoResponse(LenientModel):
    id: int
    first_name: str | None = None
    middle_name: str | None = None
    last_name: str | None = None
    full_name: str | None = None
    business_name: str | None = None
    email: str | None = None
    phone: str | None = None
    office_phone: str | None = None
    mobile_phone: str | None = None
    primary_phone_type: PrimaryPhoneTypeLiteral | None = None
    address: str | None = None
    city: str | None = None
    province: str | None = None
    postal_code: str | None = None
    country: str | None = None
    timezone: str | None = None
    has_spouse: bool = False
    num_dependent_children: int | None = None


class IamUserResponse(LenientModel):
    id: int
    email: str
    username: str | None = None
    active: bool
    is_admin: bool
    confirmed_at: str | None = None
    created_at: str | None = None
    brokerage_id: int | None = None
    brokerage_name: str | None = None
    branch_id: int | None = None
    branch_name: str | None = None
    user_level: str | None = None
    department: str | None = None
    employment_type: str | None = None
    hire_date: str | None = None
    termination_date: str | None = None
    employee_number: str | None = None
    reports_to_user_id: int | None = None
    license_number: str | None = None
    license_expiry: str | None = None
    license_province: str | None = None
    base_salary: float | None = None
    default_commission_structure_id: int | None = None
    can_manage_branches: bool = False
    can_view_all_clients: bool = False
    accessible_branch_ids: list[int] = Field(default_factory=list)
    accessible_branches: list[BranchRefResponse] = Field(default_factory=list)
    monthly_target_policies: int | None = None
    monthly_target_revenue: float | None = None
    first_name: str | None = None
    middle_name: str | None = None
    last_name: str | None = None
    personal_info: PersonalInfoResponse | None = None
    roles: list[IamRoleSummary] = Field(default_factory=list)
    google_linked: bool = False
    google_login_email: str | None = None
    copilot_linked: bool = False
    active_sessions: int = 0
    effective_access: EffectiveAccessResponse


class UsersListResponse(LenientModel):
    data: list[IamUserResponse]
    total: int
    page: int
    per_page: int
    total_pages: int


class UserDetailEnvelope(LenientModel):
    data: IamUserResponse


class UserMutationResponse(LenientModel):
    success: bool = True
    message: str
    data: IamUserResponse


class UserOrganizationalResponse(LenientModel):
    success: bool = True
    user: IamUserResponse
    message: str


class DeactivateUserResponse(LenientModel):
    success: bool = True
    message: str
    sessions_revoked: int


class PasswordResetResponse(LenientModel):
    success: bool = True
    message: str
    sessions_revoked: int


class BranchAccessResponse(LenientModel):
    success: bool = True
    user_id: int
    primary_branch_id: int | None = None
    can_manage_branches: bool = False
    can_view_all_clients: bool = False
    accessible_branches: list[int] = Field(default_factory=list)
    effective_access: EffectiveAccessResponse


class BranchAccessUpdateResponse(BranchAccessResponse):
    message: str


class UsersByBranchResponse(LenientModel):
    success: bool = True
    branch_id: int
    users: list[IamUserResponse]
    count: int


class UserSessionResponse(LenientModel):
    id: int
    jti_prefix: str
    issued_at: str | None = None
    expires_at: str | None = None
    is_current: bool = False


class UserSessionsEnvelope(LenientModel):
    user_id: int
    data: list[UserSessionResponse]


class RevokeSessionsResponse(LenientModel):
    success: bool = True
    user_id: int
    revoked_count: int
    message: str


class UnscopedUserAlert(LenientModel):
    id: int
    email: str
    username: str | None = None
    user_level: str | None = None


class IamOverviewResponse(LenientModel):
    total_users: int
    active_users: int
    inactive_users: int
    admin_users: int
    unscoped_active_users: int
    unscoped_user_list: list[UnscopedUserAlert]
    total_roles: int
    active_sessions: int
    google_linked_users: int
    copilot_linked_users: int
    auth_providers: list[AuthProviderInfo]


class IamAuditLogItem(LenientModel):
    id: int
    operator: str
    operation: str
    entity_type: str
    entity_id: int | None = None
    changes: Any = None
    note: str | None = None
    timestamp: str | None = None


class IamAuditLogsResponse(LenientModel):
    data: list[IamAuditLogItem]
    total: int
    page: int
    per_page: int
    total_pages: int


class UserCommissionSummaryMetrics(LenientModel):
    total_policies: int
    by_transaction_type: dict[str, int]
    total_premium: float
    total_commission_earned: float
    agent_share: float
    average_commission_per_policy: float
    ytd_total: float
    ytd_policies: int


class UserMonthlyTargetAchievement(LenientModel):
    target_policies: int | None = None
    target_revenue: float | None = None
    achievement_policies: float | None = None
    achievement_revenue: float | None = None


class UserCommissionSummaryResponse(LenientModel):
    success: bool = True
    user_id: int
    period: str
    summary: UserCommissionSummaryMetrics
    monthly_target: UserMonthlyTargetAchievement | None = None


class UserTargetsConfig(LenientModel):
    monthly_target_policies: int | None = None
    monthly_target_revenue: float | None = None


class UserMonthlyTargetPerformance(LenientModel):
    policies: int
    revenue: float
    target_policies: int | None = None
    target_revenue: float | None = None
    achievement_policies: float | None = None
    achievement_revenue: float | None = None


class UserTargetsYtdSummary(LenientModel):
    total_policies: int
    total_revenue: float
    target_policies: int
    target_revenue: float
    achievement_policies: float | None = None
    achievement_revenue: float | None = None


class UserTargetsResponse(LenientModel):
    success: bool = True
    user_id: int
    year: int
    targets: UserTargetsConfig
    performance: dict[str, UserMonthlyTargetPerformance]
    ytd_summary: UserTargetsYtdSummary
