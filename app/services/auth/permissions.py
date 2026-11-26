"""Canonical IAM permission catalogue and effective-access evaluator."""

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


PERMISSION_CATALOGUE: tuple[PermissionDefinition, ...] = (
    # Clients & Accounts
    PermissionDefinition("clients.read", "Clients & Accounts", "View Clients", "Browse and search accounts, members, and prospects within scope."),
    PermissionDefinition("clients.write", "Clients & Accounts", "Edit Clients", "Create and update accounts, members, activities, and prospects."),
    PermissionDefinition("clients.delete", "Clients & Accounts", "Delete Clients", "Soft-delete accounts and reset test accounts."),
    PermissionDefinition("clients.merge", "Clients & Accounts", "Merge Accounts", "Merge duplicate accounts and transfer member links."),
    # Policies & Quotes
    PermissionDefinition("policies.read", "Policies & Quotes", "View Policies", "View quotes, issued policies, renewals, and change history."),
    PermissionDefinition("policies.write", "Policies & Quotes", "Edit Quotes & Changes", "Create/edit quotes, endorsements, and renewal drafts."),
    PermissionDefinition("policies.issue", "Policies & Quotes", "Issue Policies", "Bind and issue quotes, changes, and renewals."),
    PermissionDefinition("policies.cancel", "Policies & Quotes", "Cancel Policies", "Bind cancellations and restore cancelled terms."),
    PermissionDefinition("policies.correct", "Policies & Quotes", "Historical Corrections", "Record administrative transaction and policy-number corrections."),
    # Documents & Templates
    PermissionDefinition("documents.read", "Documents & Templates", "View Documents", "View and download generated client and policy documents."),
    PermissionDefinition("documents.generate", "Documents & Templates", "Generate Documents", "Render proposals, change letters, certificates, and insurer forms."),
    PermissionDefinition("templates.manage", "Documents & Templates", "Manage Templates", "Upload, map, and publish document templates and categories."),
    PermissionDefinition("coverage_builder.manage", "Documents & Templates", "Manage Coverage Forms", "Edit and publish coverage builder components, pages, and forms."),
    # Commissions & Finance
    PermissionDefinition("commissions.read", "Commissions & Finance", "View Own Earnings", "View own commission statements, book of business, and earnings."),
    PermissionDefinition("commissions.manage", "Commissions & Finance", "Manage Commissions", "Configure insurer/branch/user commission agreements and structures."),
    PermissionDefinition("statements.manage", "Commissions & Finance", "Reconcile Statements", "Upload and match insurer commission statements and adjustments."),
    PermissionDefinition("analytics.read", "Commissions & Finance", "View Analytics", "Access dashboard KPIs, trends, and reporting endpoints."),
    # Organization
    PermissionDefinition("organizations.read", "Organization", "View Organization", "View brokerages, branches, insurers, and lines of business."),
    PermissionDefinition("branches.manage", "Organization", "Manage Branches", "Create and configure brokerages and branches."),
    PermissionDefinition("insurers.manage", "Organization", "Manage Insurers & LOBs", "Manage insurance companies, short-rate tables, and lines of business."),
    # IAM & Administration
    PermissionDefinition("users.read", "IAM & Administration", "View Users", "View user directory and team rosters."),
    PermissionDefinition("users.manage", "IAM & Administration", "Manage Users", "Create, edit, deactivate users, reset passwords, and set access scopes."),
    PermissionDefinition("roles.manage", "IAM & Administration", "Manage Roles", "Create, edit, and delete roles and permission sets."),
    PermissionDefinition("sessions.manage", "IAM & Administration", "Manage Sessions", "Inspect active user sessions and force sign-out."),
    PermissionDefinition("audit.read", "IAM & Administration", "View Audit Logs", "Inspect security and entity audit trails."),
    PermissionDefinition("settings.manage", "IAM & Administration", "System Settings", "Modify global system settings and email templates."),
)

ALL_PERMISSION_KEYS: frozenset[str] = frozenset(p.key for p in PERMISSION_CATALOGUE)

DEFAULT_AGENT_PERMISSIONS: frozenset[str] = frozenset({
    "clients.read",
    "clients.write",
    "policies.read",
    "policies.write",
    "policies.issue",
    "documents.read",
    "documents.generate",
    "commissions.read",
    "analytics.read",
    "organizations.read",
})

# Fallback grants for named legacy roles whose DB `permissions` column is NULL.
LEGACY_ROLE_DEFAULT_PERMISSIONS: dict[str, frozenset[str]] = {
    "admin": ALL_PERMISSION_KEYS,
    "commission_admin": frozenset({"commissions.read", "commissions.manage", "statements.manage", "analytics.read"}),
    "document_admin": frozenset({"documents.read", "documents.generate", "templates.manage"}),
    "template_admin": frozenset({"templates.manage", "coverage_builder.manage"}),
}


def validate_permission_keys(keys: list[str]) -> list[str]:
    """Return deduplicated, sorted valid permission keys; raise ValueError on unknowns."""
    unknown = sorted(set(keys) - ALL_PERMISSION_KEYS)
    if unknown:
        raise ValueError(f"Unknown permission key(s): {', '.join(unknown)}")
    return sorted(set(keys))


def role_permissions(role: Any) -> list[str]:
    """Resolve effective permission keys for a single ``Role`` row."""
    if role is None:
        return []
    name = str(getattr(role, "name", "") or "").lower()
    if name == "admin":
        return sorted(ALL_PERMISSION_KEYS)
    raw = getattr(role, "permissions", None)
    if isinstance(raw, list):
        return sorted({str(item) for item in raw if str(item) in ALL_PERMISSION_KEYS})
    return sorted(LEGACY_ROLE_DEFAULT_PERMISSIONS.get(name, frozenset()))


def resolve_user_permissions(user: Any) -> list[str]:
    """Compute the full set of effective feature permission keys for ``user``."""
    if not user or not getattr(user, "active", False):
        return []
    if user_is_admin(user):
        return sorted(ALL_PERMISSION_KEYS)

    granted: set[str] = set(DEFAULT_AGENT_PERMISSIONS)
    if getattr(user, "can_manage_branches", False):
        granted.add("branches.manage")
    if getattr(user, "user_level", None) in ("branch_manager", "regional_manager", "corporate"):
        granted.add("users.read")

    roles: list[Any] = list(getattr(user, "roles", ()) or ())
    for role in roles:
        granted.update(role_permissions(role))

    return sorted(granted)


def user_has_permission(user: Any, permission_key: str) -> bool:
    if not user or not getattr(user, "active", False):
        return False
    if user_is_admin(user):
        return True
    return permission_key in resolve_user_permissions(user)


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
