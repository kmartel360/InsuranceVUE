"""Canonical IAM permission catalogue, pre-seeded roles, and effective-access evaluator."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .rbac import get_account_branch_scope, user_is_admin


@dataclass(frozen=True)
class PermissionDefinition:
    key: str
    group: str
    label: str
    description: str


@dataclass(frozen=True)
class PreseededRoleDefinition:
    name: str
    description: str
    permissions: frozenset[str]


PERMISSION_CATALOGUE: tuple[PermissionDefinition, ...] = (
    # Clients & Accounts
    PermissionDefinition("clients.read", "Clients & Accounts", "View Clients", "Browse and search accounts, members, and prospects within scope."),
    PermissionDefinition("clients.write", "Clients & Accounts", "Edit Clients", "Create and update accounts, members, activities, and prospects."),
    PermissionDefinition("clients.delete", "Clients & Accounts", "Deactivate / Delete Clients", "Deactivate accounts and reset test accounts."),
    PermissionDefinition("clients.merge", "Clients & Accounts", "Merge Accounts", "Merge duplicate accounts and transfer member links."),
    PermissionDefinition("clients.assign_owner", "Clients & Accounts", "Assign Account Ownership", "Change brokerage, branch, or writing broker assigned to an account."),
    # Policies & Quotes
    PermissionDefinition("policies.read", "Policies & Quotes", "View Policies", "View quotes, issued policies, renewals, and change history."),
    PermissionDefinition("policies.write", "Policies & Quotes", "Edit Quotes & Changes", "Create/edit quotes, endorsements, and renewal drafts."),
    PermissionDefinition("policies.issue", "Policies & Quotes", "Issue Policies", "Bind and issue quotes, changes, and renewals."),
    PermissionDefinition("policies.cancel", "Policies & Quotes", "Cancel Policies", "Bind cancellations and restore cancelled terms."),
    PermissionDefinition("policies.edit_policy_number", "Policies & Quotes", "Edit Policy Numbers", "Replace binder numbers and correct issued policy numbers."),
    PermissionDefinition("policies.confirm_financials", "Policies & Quotes", "Confirm Financials", "Confirm pending policy, endorsement, and cancellation statement months and commissions."),
    PermissionDefinition("policies.edit_transactions", "Policies & Quotes", "Edit Transactions", "Edit recorded financial transactions, premiums, statement months, and insurer agreements."),
    # Documents & Templates
    PermissionDefinition("documents.read", "Documents & Templates", "View Documents", "View and download generated client and policy documents."),
    PermissionDefinition("documents.generate", "Documents & Templates", "Generate Documents", "Render proposals, change letters, certificates, and insurer forms."),
    PermissionDefinition("documents.upload", "Documents & Templates", "Upload & Merge Documents", "Upload, import, and merge client documents."),
    PermissionDefinition("documents.delete", "Documents & Templates", "Delete Documents", "Permanently delete client documents."),
    PermissionDefinition("templates.manage", "Documents & Templates", "Manage Templates", "Upload, map, and publish document templates and categories."),
    PermissionDefinition("coverage_builder.manage", "Documents & Templates", "Manage Coverage Forms", "Edit and publish coverage builder components, pages, and forms."),
    # Commissions & Finance
    PermissionDefinition("commissions.read", "Commissions & Finance", "View Own Earnings", "View own commission statements, book of business, and earnings."),
    PermissionDefinition("commissions.manage", "Commissions & Finance", "Manage Commissions", "Configure insurer/branch/user commission agreements and structures."),
    PermissionDefinition("statements.manage", "Commissions & Finance", "Reconcile Statements", "Upload and match insurer commission statements and adjustments."),
    PermissionDefinition("analytics.read", "Commissions & Finance", "View Analytics", "Access dashboard KPIs, trends, and reporting endpoints."),
    PermissionDefinition("finance.personal", "Commissions & Finance", "Personal Budget & Tax", "Access personal Budget & Tax and Tax Estimator tools."),
    # Marketing & Content
    PermissionDefinition("marketing.manage", "Marketing & Content", "Social Content & Studio", "Create and manage brokerage social media posts and AI creatives."),
    # Organization
    PermissionDefinition("organizations.read", "Organization", "View Organization", "View brokerages, branches, insurers, and lines of business."),
    PermissionDefinition("branches.manage", "Organization", "Manage Branches", "Create and configure brokerages and branches."),
    PermissionDefinition("insurers.manage", "Organization", "Manage Insurers & LOBs", "Manage insurance companies, short-rate tables, and lines of business."),
    # IAM & Administration (Admin-only routes)
    PermissionDefinition("users.read", "IAM & Administration", "View Users", "View user directory and team rosters (Admin only)."),
    PermissionDefinition("users.manage", "IAM & Administration", "Manage Users", "Create, edit, deactivate users, reset passwords, and set access scopes (Admin only)."),
    PermissionDefinition("roles.manage", "IAM & Administration", "Manage Roles", "Create, edit, and delete roles and permission sets (Admin only)."),
    PermissionDefinition("sessions.manage", "IAM & Administration", "Manage Sessions", "Inspect active user sessions and force sign-out (Admin only)."),
    PermissionDefinition("audit.read", "IAM & Administration", "View Audit Logs", "Inspect security and entity audit trails (Admin only)."),
    PermissionDefinition("settings.manage", "IAM & Administration", "System Settings", "Modify global system settings and email templates."),
)

ALL_PERMISSION_KEYS: frozenset[str] = frozenset(p.key for p in PERMISSION_CATALOGUE)

# Legacy retired permission keys automatically expanded if present in stored role JSON.
LEGACY_PERMISSION_EXPANSIONS: dict[str, frozenset[str]] = {
    "policies.correct": frozenset({"policies.edit_policy_number", "policies.edit_transactions"}),
}

BROKER_PERMISSIONS: frozenset[str] = frozenset({
    "clients.read",
    "clients.write",
    "clients.delete",
    "clients.merge",
    "clients.assign_owner",
    "policies.read",
    "policies.write",
    "policies.issue",
    "policies.cancel",
    "policies.edit_policy_number",
    "policies.confirm_financials",
    "policies.edit_transactions",
    "documents.read",
    "documents.generate",
    "documents.upload",
    "documents.delete",
    "commissions.read",
    "analytics.read",
    "finance.personal",
    "marketing.manage",
    "organizations.read",
})

CSR_PERMISSIONS: frozenset[str] = frozenset({
    "clients.read",
    "clients.write",
    "clients.delete",
    "clients.merge",
    "policies.read",
    "policies.write",
    "policies.issue",
    "policies.cancel",
    "policies.edit_policy_number",
    "documents.read",
    "documents.generate",
    "documents.upload",
    "documents.delete",
    "analytics.read",
    "organizations.read",
})

BRANCH_MANAGER_PERMISSIONS: frozenset[str] = BROKER_PERMISSIONS | frozenset({
    "branches.manage",
})

COMMISSION_ADMIN_PERMISSIONS: frozenset[str] = frozenset({
    "clients.read",
    "policies.read",
    "policies.confirm_financials",
    "policies.edit_transactions",
    "commissions.read",
    "commissions.manage",
    "statements.manage",
    "analytics.read",
    "organizations.read",
})

DOCUMENT_ADMIN_PERMISSIONS: frozenset[str] = frozenset({
    "documents.read",
    "documents.generate",
    "documents.upload",
    "documents.delete",
    "templates.manage",
})

TEMPLATE_ADMIN_PERMISSIONS: frozenset[str] = frozenset({
    "templates.manage",
    "coverage_builder.manage",
})

READ_ONLY_PERMISSIONS: frozenset[str] = frozenset({
    "clients.read",
    "policies.read",
    "documents.read",
    "organizations.read",
    "analytics.read",
})

# Fail-closed: active non-admin users with zero roles assigned hold no feature
# permissions until an administrator explicitly assigns a role.
DEFAULT_AGENT_PERMISSIONS: frozenset[str] = frozenset()

PRESEEDED_ROLES: tuple[PreseededRoleDefinition, ...] = (
    PreseededRoleDefinition(
        name="broker",
        description="Commissioned broker / producer with full control over accounts, policies, documents, and own earnings.",
        permissions=BROKER_PERMISSIONS,
    ),
    PreseededRoleDefinition(
        name="csr",
        description="Customer Service Representative — full account, policy, and document servicing without editing transactions or confirming financials.",
        permissions=CSR_PERMISSIONS,
    ),
    PreseededRoleDefinition(
        name="branch_manager",
        description="Branch manager with full broker permissions plus branch management.",
        permissions=BRANCH_MANAGER_PERMISSIONS,
    ),
    PreseededRoleDefinition(
        name="commission_admin",
        description="Commission and accounting specialist with statement reconciliation, commission structures, and transaction editing.",
        permissions=COMMISSION_ADMIN_PERMISSIONS,
    ),
    PreseededRoleDefinition(
        name="document_admin",
        description="Manages client documents and document templates.",
        permissions=DOCUMENT_ADMIN_PERMISSIONS,
    ),
    PreseededRoleDefinition(
        name="template_admin",
        description="Manages document templates and coverage form builder.",
        permissions=TEMPLATE_ADMIN_PERMISSIONS,
    ),
    PreseededRoleDefinition(
        name="read_only",
        description="View-only access for auditors, compliance reviewers, or trainees.",
        permissions=READ_ONLY_PERMISSIONS,
    ),
)

# Fallback grants for named roles whose DB `permissions` column is NULL.
LEGACY_ROLE_DEFAULT_PERMISSIONS: dict[str, frozenset[str]] = {
    "admin": ALL_PERMISSION_KEYS,
    **{role.name: role.permissions for role in PRESEEDED_ROLES},
}


def validate_permission_keys(keys: list[str]) -> list[str]:
    """Return deduplicated, sorted valid permission keys; raise ValueError on unknowns."""
    expanded: set[str] = set()
    unknown: list[str] = []
    for raw_key in keys:
        key = str(raw_key)
        if key in ALL_PERMISSION_KEYS:
            expanded.add(key)
        elif key in LEGACY_PERMISSION_EXPANSIONS:
            expanded.update(LEGACY_PERMISSION_EXPANSIONS[key])
        else:
            unknown.append(key)
    if unknown:
        raise ValueError(f"Unknown permission key(s): {', '.join(sorted(set(unknown)))}")
    return sorted(expanded)


def role_permissions(role: Any) -> list[str]:
    """Resolve effective permission keys for a single ``Role`` row."""
    if role is None:
        return []
    name = str(getattr(role, "name", "") or "").lower()
    if name == "admin":
        return sorted(ALL_PERMISSION_KEYS)
    raw = getattr(role, "permissions", None)
    if isinstance(raw, list):
        resolved: set[str] = set()
        for item in raw:
            key = str(item)
            if key in ALL_PERMISSION_KEYS:
                resolved.add(key)
            elif key in LEGACY_PERMISSION_EXPANSIONS:
                resolved.update(LEGACY_PERMISSION_EXPANSIONS[key])
        return sorted(resolved)
    return sorted(LEGACY_ROLE_DEFAULT_PERMISSIONS.get(name, frozenset()))


def resolve_user_permissions(user: Any) -> list[str]:
    """Compute the full set of effective feature permission keys for ``user``."""
    if not user or not getattr(user, "active", False):
        return []
    if user_is_admin(user):
        return sorted(ALL_PERMISSION_KEYS)

    roles: list[Any] = list(getattr(user, "roles", ()) or ())
    if roles:
        granted: set[str] = set()
        for role in roles:
            granted.update(role_permissions(role))
    else:
        granted = set(DEFAULT_AGENT_PERMISSIONS)

    if getattr(user, "can_manage_branches", False):
        granted.add("branches.manage")

    return sorted(granted)


def user_has_permission(user: Any, permission_key: str) -> bool:
    if not user or not getattr(user, "active", False):
        return False
    if user_is_admin(user):
        return True
    return permission_key in resolve_user_permissions(user)


def user_owns_record(user: Any, record: Any) -> bool:
    """True when ``user`` is the active writing broker owning ``record`` (Account or Policy)."""
    if not user or not getattr(user, "active", False) or record is None:
        return False
    owner_id = getattr(record, "writing_user_id", None)
    user_id = getattr(user, "id", None)
    return owner_id is not None and user_id is not None and int(owner_id) == int(user_id)


_STRICT_PERMISSION_KEYS: frozenset[str] = frozenset({
    "policies.confirm_financials",
    "policies.edit_transactions",
    "policies.edit_policy_number",
})


def user_can_manage_owned(user: Any, permission_key: str, record: Any = None) -> bool:
    """Allow action if admin, explicitly granted ``permission_key``, or owning writer for non-strict keys.

    Financial and administrative-correction permissions (``policies.confirm_financials``,
    ``policies.edit_transactions``, ``policies.edit_policy_number``) require explicit role
    grants so revoking a financial role cannot be bypassed via historical record ownership.
    """
    if not user or not getattr(user, "active", False):
        return False
    if user_is_admin(user):
        return True
    if permission_key in _STRICT_PERMISSION_KEYS:
        return user_has_permission(user, permission_key)
    if user_owns_record(user, record):
        return True
    return user_has_permission(user, permission_key)


def resolve_effective_access(user: Any) -> dict[str, Any]:
    """Compute a user's data visibility scope, feature permissions, and configuration warnings."""
    permissions = resolve_user_permissions(user)
    warnings: list[str] = []

    if not user:
        return {
            "scope": "none",
            "scope_label": "No Access",
            "accessible_branch_ids": [],
            "permissions": [],
            "warnings": ["User not found."],
        }

    if not getattr(user, "active", False):
        warnings.append("Account is deactivated and cannot sign in.")
    elif not user_is_admin(user) and not list(getattr(user, "roles", ()) or ()):
        warnings.append("Fail-closed: no roles assigned; user holds zero feature permissions.")

    if user_is_admin(user):
        scope = "unrestricted"
        scope_label = "Unrestricted (Admin)"
        branch_ids: list[int] = []
    elif getattr(user, "can_view_all_clients", False):
        scope = "unrestricted"
        scope_label = "Unrestricted (View All Clients)"
        branch_ids = []
    elif getattr(user, "user_level", None) == "corporate":
        if getattr(user, "brokerage_id", None):
            scope = "brokerage"
            scope_label = "Brokerage-wide"
            branch_ids = []
        else:
            scope = "none"
            scope_label = "No Access (Missing Brokerage)"
            branch_ids = []
            warnings.append("Corporate user has no brokerage assigned (fail-closed).")
    else:
        branch_ids = sorted(get_account_branch_scope(user))
        if branch_ids:
            scope = "branch"
            scope_label = f"{len(branch_ids)} Branch" if len(branch_ids) == 1 else f"{len(branch_ids)} Branches"
        else:
            scope = "none"
            scope_label = "No Access (Unassigned)"
            warnings.append("Fail-closed: no primary or accessible branches assigned; user sees zero accounts.")

    return {
        "scope": scope,
        "scope_label": scope_label,
        "accessible_branch_ids": branch_ids,
        "permissions": permissions,
        "warnings": warnings,
    }


def permission_catalogue_payload() -> list[dict[str, str]]:
    return [
        {
            "key": p.key,
            "group": p.group,
            "label": p.label,
            "description": p.description,
        }
        for p in PERMISSION_CATALOGUE
    ]
