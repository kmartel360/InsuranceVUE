<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";

import Button from "primevue/button";
import Checkbox from "primevue/checkbox";
import Column from "primevue/column";
import DataTable from "primevue/datatable";
import Dialog from "primevue/dialog";
import IconField from "primevue/iconfield";
import InputIcon from "primevue/inputicon";
import InputText from "primevue/inputtext";
import Message from "primevue/message";
import MultiSelect from "primevue/multiselect";
import Paginator from "primevue/paginator";
import Select from "primevue/select";
import Tab from "primevue/tab";
import TabList from "primevue/tablist";
import TabPanel from "primevue/tabpanel";
import TabPanels from "primevue/tabpanels";
import Tabs from "primevue/tabs";
import Tag from "primevue/tag";

import iamApi, {
  sessionDeviceIcon,
  type AdminActiveSession,
  type IamAuditLogItem,
  type IamOverview,
  type IamRole,
  type IamUser,
  type PermissionDefinition,
  type UserSession,
} from "@/services/iamApi";
import { branchesApi, brokeragesApi } from "@/services/organizationsApi";
import { fmtDateTime } from "@/utils/datetime";

const route = useRoute();
const router = useRouter();
const toast = useToast();

// ─── Top-level state ──────────────────────────────────────────────────────────

const VALID_TABS = new Set(["users", "sessions", "roles", "audit"]);
const resolveTabFromRoute = (): string => {
  const q = typeof route.query.tab === "string" ? route.query.tab : "";
  return VALID_TABS.has(q) ? q : "users";
};
const activeTab = ref(resolveTabFromRoute());
watch(
  () => route.query.tab,
  (nextTab) => {
    if (typeof nextTab === "string" && VALID_TABS.has(nextTab)) {
      activeTab.value = nextTab;
    }
  },
);
const overview = ref<IamOverview | null>(null);
const permissions = ref<PermissionDefinition[]>([]);
const roles = ref<IamRole[]>([]);
const brokerages = ref<{ id: number; name: string }[]>([]);
const branches = ref<{ id: number; name: string; brokerage_id: number }[]>([]);

// ─── Users Matrix state ───────────────────────────────────────────────────────

const users = ref<IamUser[]>([]);
const loadingUsers = ref(false);
const userSearch = ref("");
const userActiveFilter = ref("");
const userRoleFilter = ref("");
const userBrokerageFilter = ref<number | null>(null);
const userScopeFilter = ref("");
const userPage = ref(1);
const userPerPage = ref(25);
const totalUsers = ref(0);
const totalUserPages = ref(1);

// ─── Access Control Editor Dialog ─────────────────────────────────────────────

const accessDialog = ref(false);
const savingAccess = ref(false);
const accessTarget = ref<IamUser | null>(null);
const accessForm = ref({
  active: true,
  is_admin: false,
  user_level: "agent" as "agent" | "branch_manager" | "regional_manager" | "corporate",
  brokerage_id: null as number | null,
  branch_id: null as number | null,
  accessible_branch_ids: [] as number[],
  can_view_all_clients: false,
  can_manage_branches: false,
  role_ids: [] as number[],
});

const userLevelOptions = [
  { label: "Agent", value: "agent" },
  { label: "Branch Manager", value: "branch_manager" },
  { label: "Regional Manager", value: "regional_manager" },
  { label: "Corporate (Brokerage-wide)", value: "corporate" },
];

const scopeFilterOptions = [
  { label: "All Scopes", value: "" },
  { label: "Unrestricted", value: "unrestricted" },
  { label: "Brokerage-wide", value: "brokerage" },
  { label: "Branch-scoped", value: "branch" },
  { label: "No Access (Fail-Closed)", value: "none" },
];

const accessBrokerageBranches = computed(() => {
  if (!accessForm.value.brokerage_id) return branches.value;
  const bid = Number(accessForm.value.brokerage_id);
  return branches.value.filter((b) => Number(b.brokerage_id) === bid);
});

const liveEffectivePreview = computed(() => {
  const f = accessForm.value;
  const hasAdminRole = roles.value.some(
    (r) => f.role_ids.includes(r.id) && r.name.toLowerCase() === "admin",
  );
  if (f.is_admin || hasAdminRole) {
    return {
      severity: "info" as const,
      label: "Unrestricted (Admin)",
      detail: "Full visibility across all brokerages, branches, accounts, and administrative tools.",
    };
  }
  if (f.role_ids.length === 0) {
    return {
      severity: "warn" as const,
      label: "No Role Assigned (Fail-Closed)",
      detail: "User holds zero feature permissions until an IAM role is assigned.",
    };
  }
  if (f.can_view_all_clients) {
    return {
      severity: "success" as const,
      label: "Unrestricted (View All Clients)",
      detail: "Can view and work with clients across all branches regardless of primary branch.",
    };
  }
  if (f.user_level === "corporate") {
    if (f.brokerage_id) {
      return {
        severity: "success" as const,
        label: "Brokerage-wide",
        detail: "Can access all branches belonging to their assigned brokerage.",
      };
    }
    return {
      severity: "warn" as const,
      label: "No Access (Missing Brokerage)",
      detail: "Fail-closed: assign a brokerage so this corporate user can see records.",
    };
  }
  const combined = new Set<number>(f.accessible_branch_ids);
  if (f.branch_id) combined.add(f.branch_id);
  if (combined.size > 0) {
    return {
      severity: "secondary" as const,
      label: combined.size === 1 ? "1 Branch" : `${combined.size} Branches`,
      detail: `Scoped strictly to ${combined.size} branch${combined.size === 1 ? "" : "es"}.`,
    };
  }
  return {
    severity: "warn" as const,
    label: "No Access (Unassigned)",
    detail: "Fail-closed: user has no branch assignment and will see zero client accounts.",
  };
});

// ─── Sessions Dialog ──────────────────────────────────────────────────────────

const sessionsDialog = ref(false);
const sessionsTarget = ref<IamUser | null>(null);
const sessionsList = ref<UserSession[]>([]);
const loadingSessions = ref(false);
const revokingSessions = ref(false);

// ─── Password Reset Dialog ────────────────────────────────────────────────────

const passwordDialog = ref(false);
const passwordTarget = ref<IamUser | null>(null);
const passwordForm = ref({ newPassword: "", confirmPassword: "" });
const savingPassword = ref(false);

const passwordChecks = computed(() => {
  const pw = passwordForm.value.newPassword;
  return {
    length: pw.length >= 12,
    upper: /[A-Z]/.test(pw),
    lower: /[a-z]/.test(pw),
    number: /[0-9]/.test(pw),
    match: !!pw && pw === passwordForm.value.confirmPassword,
  };
});

const passwordValid = computed(
  () =>
    passwordChecks.value.length &&
    passwordChecks.value.upper &&
    passwordChecks.value.lower &&
    passwordChecks.value.number &&
    passwordChecks.value.match,
);

// ─── Roles & Permissions state ────────────────────────────────────────────────

const loadingRoles = ref(false);
const roleDialog = ref(false);
const editingRole = ref<IamRole | null>(null);
const savingRole = ref(false);
const roleForm = ref({
  name: "",
  description: "",
  permissions: [] as string[],
});

const groupedPermissions = computed(() => {
  const groups = new Map<string, PermissionDefinition[]>();
  for (const perm of permissions.value) {
    const existing = groups.get(perm.group) ?? [];
    existing.push(perm);
    groups.set(perm.group, existing);
  }
  return Array.from(groups.entries()).map(([group, items]) => ({ group, items }));
});

// ─── Audit Logs state ─────────────────────────────────────────────────────────

const auditLogs = ref<IamAuditLogItem[]>([]);
const loadingAudit = ref(false);
const auditOperationFilter = ref("");
const auditOperatorFilter = ref("");
const auditPage = ref(1);
const auditPerPage = ref(25);
const totalAuditLogs = ref(0);
const totalAuditPages = ref(1);

const auditOperationOptions = [
  { label: "All IAM Events", value: "" },
  { label: "User Created", value: "user_create" },
  { label: "User Updated (Admin)", value: "user_update" },
  { label: "Self Phone Update", value: "user_self_update" },
  { label: "User Deactivated", value: "user_delete" },
  { label: "Password Reset (Admin)", value: "user_password_reset" },
  { label: "Password Changed (Self)", value: "user_password_change" },
  { label: "Branch Access Updated", value: "user_branch_access_update" },
  { label: "Role Created", value: "role_create" },
  { label: "Role Updated", value: "role_update" },
  { label: "Role Deleted", value: "role_delete" },
  { label: "Sessions Revoked", value: "session_revoke" },
];

// ─── Formatting helpers ───────────────────────────────────────────────────────

const getUserDisplayName = (user: IamUser) => {
  const first = user.first_name || user.personal_info?.first_name || "";
  const last = user.last_name || user.personal_info?.last_name || "";
  return `${first} ${last}`.trim() || user.username || user.email;
};

const getBranchName = (id: number | null | undefined) =>
  id ? branches.value.find((b) => b.id === id)?.name || `Branch #${id}` : "—";

const getBrokerageName = (id: number | null | undefined) =>
  id ? brokerages.value.find((b) => b.id === id)?.name || "" : "";

const scopeSeverity = (scope: string): "info" | "success" | "secondary" | "danger" => {
  if (scope === "unrestricted") return "info";
  if (scope === "brokerage") return "success";
  if (scope === "branch") return "secondary";
  return "danger";
};

const auditSeverity = (op: string): "success" | "info" | "warn" | "danger" | "secondary" => {
  if (op.endsWith("_create")) return "success";
  if (op.endsWith("_delete") || op === "session_revoke") return "danger";
  if (
    op === "user_password_reset" ||
    op === "user_password_change" ||
    op === "user_branch_access_update"
  ) {
    return "warn";
  }
  return "info";
};

const formatChangesPreview = (changes: unknown): string => {
  if (!changes) return "—";
  if (typeof changes === "string") return changes;
  try {
    const text = JSON.stringify(changes);
    return text.length > 140 ? `${text.slice(0, 140)}…` : text;
  } catch {
    return String(changes);
  }
};

const extractError = (err: unknown, fallback: string): string => {
  const e = err as { response?: { data?: { error?: string; message?: string } }; message?: string };
  return e?.response?.data?.error || e?.response?.data?.message || e?.message || fallback;
};

// ─── Loaders ──────────────────────────────────────────────────────────────────

const loadOverview = async () => {
  try {
    overview.value = await iamApi.getOverview();
  } catch (err) {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: extractError(err, "Failed to load IAM overview."),
      life: 4000,
    });
  }
};

const loadUsers = async () => {
  loadingUsers.value = true;
  try {
    const params: Record<string, string | number> = {
      page: userPage.value,
      per_page: userPerPage.value,
    };
    if (userSearch.value.trim()) params.search = userSearch.value.trim();
    if (userActiveFilter.value !== "") params.active = userActiveFilter.value;
    if (userRoleFilter.value) params.role = userRoleFilter.value;
    if (userBrokerageFilter.value) params.brokerage_id = userBrokerageFilter.value;
    if (userScopeFilter.value) params.scope = userScopeFilter.value;

    const res = await iamApi.getUsers(params);
    users.value = res.data;
    totalUsers.value = res.total;
    totalUserPages.value = res.total_pages || 1;
  } catch (err) {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: extractError(err, "Failed to load users."),
      life: 4000,
    });
  } finally {
    loadingUsers.value = false;
  }
};

const loadRolesAndCatalogue = async () => {
  loadingRoles.value = true;
  try {
    const [rolesData, permsData] = await Promise.all([iamApi.getRoles(), iamApi.getPermissions()]);
    roles.value = rolesData;
    permissions.value = permsData;
  } catch (err) {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: extractError(err, "Failed to load roles and permissions."),
      life: 4000,
    });
  } finally {
    loadingRoles.value = false;
  }
};

const loadAuditLogs = async () => {
  loadingAudit.value = true;
  try {
    const params: { page: number; per_page: number; operation?: string; operator?: string } = {
      page: auditPage.value,
      per_page: auditPerPage.value,
    };
    if (auditOperationFilter.value) params.operation = auditOperationFilter.value;
    if (auditOperatorFilter.value.trim()) params.operator = auditOperatorFilter.value.trim();
    const res = await iamApi.getAuditLogs(params);
    auditLogs.value = res.data;
    totalAuditLogs.value = res.total;
    totalAuditPages.value = res.total_pages || 1;
  } catch (err) {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: extractError(err, "Failed to load audit logs."),
      life: 4000,
    });
  } finally {
    loadingAudit.value = false;
  }
};

const loadOrgReference = async () => {
  const [brokRes, branchRes] = await Promise.allSettled([
    brokeragesApi.list({ is_active: true }),
    branchesApi.list({ is_active: true }),
  ]);
  if (brokRes.status === "fulfilled") {
    brokerages.value = (brokRes.value as { brokerages?: { id: number; name: string }[] }).brokerages ?? [];
  }
  if (branchRes.status === "fulfilled") {
    branches.value =
      (branchRes.value as { branches?: { id: number; name: string; brokerage_id: number }[] }).branches ?? [];
  }
};

// ─── Global Active Sessions Tab state ────────────────────────────────────────

const allSessions = ref<AdminActiveSession[]>([]);
const loadingAllSessions = ref(false);
const sessionsSearch = ref("");
const sessionsPage = ref(1);
const sessionsPerPage = ref(50);
const totalActiveSessions = ref(0);
const uniqueActiveUsers = ref(0);
const revokingSingleSessionId = ref<number | null>(null);
const revokingUserSessionsId = ref<number | null>(null);

const loadAllSessions = async () => {
  loadingAllSessions.value = true;
  try {
    const trimmed = sessionsSearch.value.trim();
    const res = await iamApi.getAllSessions({
      page: sessionsPage.value,
      per_page: sessionsPerPage.value,
      ...(trimmed ? { search: trimmed } : {}),
    });
    allSessions.value = res.data;
    totalActiveSessions.value = res.total;
    uniqueActiveUsers.value = res.unique_users;
  } catch (err) {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: extractError(err, "Failed to load active sessions."),
      life: 4000,
    });
  } finally {
    loadingAllSessions.value = false;
  }
};

const revokeAdminSingleSession = async (sessionItem: {
  id: number;
  user_email?: string | undefined;
}) => {
  revokingSingleSessionId.value = sessionItem.id;
  try {
    await iamApi.revokeSessionById(sessionItem.id);
    toast.add({
      severity: "success",
      summary: "Session Revoked",
      detail: sessionItem.user_email
        ? `Revoked session for ${sessionItem.user_email}.`
        : "Session revoked.",
      life: 3000,
    });
    await Promise.all([loadAllSessions(), loadOverview(), loadUsers()]);
    if (sessionsDialog.value && sessionsTarget.value) {
      sessionsList.value = await iamApi.getUserSessions(sessionsTarget.value.id);
    }
  } catch (err) {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: extractError(err, "Failed to revoke session."),
      life: 4500,
    });
  } finally {
    revokingSingleSessionId.value = null;
  }
};

const revokeAdminAllForUser = async (userId: number, userEmail: string) => {
  revokingUserSessionsId.value = userId;
  try {
    const res = await iamApi.revokeUserSessions(userId);
    toast.add({
      severity: "success",
      summary: "Sessions Revoked",
      detail: `${res.message} (${userEmail})`,
      life: 3500,
    });
    await Promise.all([loadAllSessions(), loadOverview(), loadUsers()]);
  } catch (err) {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: extractError(err, "Failed to revoke user sessions."),
      life: 4500,
    });
  } finally {
    revokingUserSessionsId.value = null;
  }
};

const refreshAll = async () => {
  await Promise.all([
    loadOverview(),
    loadUsers(),
    loadAllSessions(),
    loadRolesAndCatalogue(),
    loadAuditLogs(),
  ]);
};

// ─── User Access actions ──────────────────────────────────────────────────────

const openAccessDialog = (user: IamUser) => {
  accessTarget.value = user;
  accessForm.value = {
    active: user.active,
    is_admin: user.is_admin,
    user_level: (user.user_level as typeof accessForm.value.user_level) || "agent",
    brokerage_id: user.brokerage_id ?? null,
    branch_id: user.branch_id ?? null,
    accessible_branch_ids: [...(user.accessible_branch_ids ?? [])],
    can_view_all_clients: Boolean(user.can_view_all_clients),
    can_manage_branches: Boolean(user.can_manage_branches),
    role_ids: (user.roles ?? []).map((r) => r.id),
  };
  accessDialog.value = true;
};

const openAccessForAlertUser = async (userId: number) => {
  const existing = users.value.find((u) => u.id === userId);
  if (existing) {
    openAccessDialog(existing);
    return;
  }
  userScopeFilter.value = "none";
  userPage.value = 1;
  await loadUsers();
  const loaded = users.value.find((u) => u.id === userId);
  if (loaded) openAccessDialog(loaded);
};

const saveAccessChanges = async () => {
  if (!accessTarget.value) return;
  savingAccess.value = true;
  try {
    await iamApi.updateUser(accessTarget.value.id, {
      active: accessForm.value.active,
      is_admin: accessForm.value.is_admin,
      user_level: accessForm.value.user_level,
      brokerage_id: accessForm.value.brokerage_id,
      branch_id: accessForm.value.branch_id,
      accessible_branch_ids: accessForm.value.accessible_branch_ids,
      can_view_all_clients: accessForm.value.can_view_all_clients,
      can_manage_branches: accessForm.value.can_manage_branches,
      role_ids: accessForm.value.role_ids,
    });
    toast.add({
      severity: "success",
      summary: "Access Updated",
      detail: `Updated access controls for ${accessTarget.value.email}.`,
      life: 3000,
    });
    accessDialog.value = false;
    await refreshAll();
  } catch (err) {
    toast.add({
      severity: "error",
      summary: "Update Failed",
      detail: extractError(err, "Could not update user access."),
      life: 4500,
    });
  } finally {
    savingAccess.value = false;
  }
};

const toggleUserActive = async (user: IamUser) => {
  try {
    if (user.active) {
      await iamApi.deactivateUser(user.id);
      toast.add({
        severity: "success",
        summary: "User Deactivated",
        detail: `${user.email} was deactivated and signed out of active sessions.`,
        life: 3500,
      });
    } else {
      await iamApi.updateUser(user.id, { active: true });
      toast.add({
        severity: "success",
        summary: "User Reactivated",
        detail: `${user.email} is now active.`,
        life: 3000,
      });
    }
    await refreshAll();
  } catch (err) {
    toast.add({
      severity: "error",
      summary: "Action Blocked",
      detail: extractError(err, "Could not change user status."),
      life: 4500,
    });
  }
};

// ─── Session actions ──────────────────────────────────────────────────────────

const openSessionsDialog = async (user: IamUser) => {
  sessionsTarget.value = user;
  sessionsList.value = [];
  sessionsDialog.value = true;
  loadingSessions.value = true;
  try {
    sessionsList.value = await iamApi.getUserSessions(user.id);
  } catch (err) {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: extractError(err, "Failed to load active sessions."),
      life: 4000,
    });
  } finally {
    loadingSessions.value = false;
  }
};

const revokeAllSessions = async () => {
  if (!sessionsTarget.value) return;
  revokingSessions.value = true;
  try {
    const res = await iamApi.revokeUserSessions(sessionsTarget.value.id);
    toast.add({
      severity: "success",
      summary: "Sessions Revoked",
      detail: res.message,
      life: 3500,
    });
    sessionsList.value = [];
    await Promise.all([loadOverview(), loadUsers(), loadAuditLogs()]);
  } catch (err) {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: extractError(err, "Failed to revoke sessions."),
      life: 4000,
    });
  } finally {
    revokingSessions.value = false;
  }
};

// ─── Password Reset actions ───────────────────────────────────────────────────

const openPasswordDialog = (user: IamUser) => {
  passwordTarget.value = user;
  passwordForm.value = { newPassword: "", confirmPassword: "" };
  passwordDialog.value = true;
};

const submitPasswordReset = async () => {
  if (!passwordTarget.value || !passwordValid.value) return;
  savingPassword.value = true;
  try {
    const res = await iamApi.resetPassword(passwordTarget.value.id, passwordForm.value.newPassword);
    toast.add({
      severity: "success",
      summary: "Password Reset",
      detail: `Password updated for ${passwordTarget.value.email} (${res.sessions_revoked} session(s) signed out).`,
      life: 4000,
    });
    passwordDialog.value = false;
    await Promise.all([loadOverview(), loadUsers(), loadAuditLogs()]);
  } catch (err) {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: extractError(err, "Failed to reset password."),
      life: 4500,
    });
  } finally {
    savingPassword.value = false;
  }
};

// ─── Role CRUD actions ────────────────────────────────────────────────────────

const openCreateRole = () => {
  editingRole.value = null;
  roleForm.value = { name: "", description: "", permissions: [] };
  roleDialog.value = true;
};

const openEditRole = (role: IamRole) => {
  editingRole.value = role;
  roleForm.value = {
    name: role.name,
    description: role.description || "",
    permissions: [...(role.permissions ?? [])],
  };
  roleDialog.value = true;
};

const togglePermissionGroup = (groupItems: PermissionDefinition[], selectAll: boolean) => {
  const keys = groupItems.map((i) => i.key);
  const current = new Set(roleForm.value.permissions);
  for (const k of keys) {
    if (selectAll) current.add(k);
    else current.delete(k);
  }
  roleForm.value.permissions = Array.from(current);
};

const saveRole = async () => {
  if (!roleForm.value.name.trim()) return;
  savingRole.value = true;
  try {
    if (editingRole.value) {
      const payload = editingRole.value.is_system
        ? { description: roleForm.value.description.trim() || null }
        : {
            name: roleForm.value.name.trim(),
            description: roleForm.value.description.trim() || null,
            permissions: roleForm.value.permissions,
          };
      await iamApi.updateRole(editingRole.value.id, payload);
      toast.add({
        severity: "success",
        summary: "Role Updated",
        detail: `Saved changes to role "${roleForm.value.name}".`,
        life: 3000,
      });
    } else {
      await iamApi.createRole({
        name: roleForm.value.name.trim(),
        description: roleForm.value.description.trim() || null,
        permissions: roleForm.value.permissions,
      });
      toast.add({
        severity: "success",
        summary: "Role Created",
        detail: `Created role "${roleForm.value.name}".`,
        life: 3000,
      });
    }
    roleDialog.value = false;
    await refreshAll();
  } catch (err) {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: extractError(err, "Failed to save role."),
      life: 4500,
    });
  } finally {
    savingRole.value = false;
  }
};

const confirmDeleteRole = async (role: IamRole) => {
  try {
    await iamApi.deleteRole(role.id);
    toast.add({
      severity: "success",
      summary: "Role Deleted",
      detail: `Deleted role "${role.name}".`,
      life: 3000,
    });
    await refreshAll();
  } catch (err) {
    toast.add({
      severity: "error",
      summary: "Cannot Delete Role",
      detail: extractError(err, "Failed to delete role."),
      life: 4500,
    });
  }
};

onMounted(async () => {
  await loadOrgReference();
  await refreshAll();
});
</script>

<template>
  <div class="space-y-4">
    <!-- ── Header ──────────────────────────────────────────────────────────── -->
    <header class="flex flex-wrap items-center justify-between gap-3">
      <div class="flex min-w-0 items-center gap-2.5">
        <Button
          icon="pi pi-arrow-left"
          severity="secondary"
          outlined
          size="small"
          aria-label="Back to admin"
          @click="router.push('/admin')"
        />
        <div class="min-w-0">
          <h2 class="m-0 text-xl font-semibold tracking-tight text-surface-900">
            Users &amp; Access Control
          </h2>
          <p class="m-0 mt-0.5 text-sm text-surface-500">
            Manage system users, visibility scopes, role permissions, active sessions, and security
            audit trail
          </p>
        </div>
      </div>
      <div class="flex flex-wrap items-center gap-2">
        <div v-if="overview?.auth_providers?.length" class="mr-1 flex items-center gap-1.5">
          <Tag
            v-for="provider in overview.auth_providers"
            :key="provider.id"
            :value="provider.name"
            :severity="provider.enabled ? 'success' : 'secondary'"
            :icon="provider.kind === 'oidc' ? 'pi pi-shield' : 'pi pi-key'"
          />
        </div>
        <Button
          label="Refresh"
          icon="pi pi-refresh"
          severity="secondary"
          outlined
          size="small"
          @click="refreshAll"
        />
        <Button
          label="Create User"
          icon="pi pi-user-plus"
          size="small"
          @click="router.push('/admin/users/new')"
        />
      </div>
    </header>

    <!-- ── Joined Hairline KPI Strip ───────────────────────────────────────── -->
    <section
      v-if="overview"
      class="grid grid-cols-2 gap-px overflow-hidden rounded-[2px] border border-surface-200 bg-surface-200 md:grid-cols-3 xl:grid-cols-6"
    >
      <div class="bg-surface-0 px-4 py-3">
        <p class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Active Users
        </p>
        <p class="m-0 mt-1 text-2xl font-bold tabular-nums tracking-tight text-surface-900">
          {{ overview.active_users }}
          <span class="text-xs font-normal text-surface-400">/ {{ overview.total_users }}</span>
        </p>
      </div>

      <div class="bg-surface-0 px-4 py-3">
        <p class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Administrators
        </p>
        <p class="m-0 mt-1 text-2xl font-bold tabular-nums tracking-tight text-surface-900">
          {{ overview.admin_users }}
        </p>
      </div>

      <div
        class="px-4 py-3"
        :class="
          overview.unscoped_active_users > 0
            ? 'bg-amber-50 dark:bg-amber-950/30'
            : 'bg-surface-0'
        "
      >
        <p class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Fail-Closed Users
        </p>
        <p
          class="m-0 mt-1 text-2xl font-bold tabular-nums tracking-tight"
          :class="
            overview.unscoped_active_users > 0
              ? 'text-amber-700 dark:text-amber-300'
              : 'text-emerald-700 dark:text-emerald-400'
          "
        >
          {{ overview.unscoped_active_users }}
        </p>
      </div>

      <button
        type="button"
        class="cursor-pointer border-0 bg-surface-0 px-4 py-3 text-left transition-colors hover:bg-surface-50"
        @click="activeTab = 'sessions'"
      >
        <p class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Active Sessions
        </p>
        <p class="m-0 mt-1 text-2xl font-bold tabular-nums tracking-tight text-surface-900">
          {{ overview.active_sessions }}
        </p>
      </button>

      <div class="bg-surface-0 px-4 py-3">
        <p class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Roles Defined
        </p>
        <p class="m-0 mt-1 text-2xl font-bold tabular-nums tracking-tight text-surface-900">
          {{ overview.total_roles }}
        </p>
      </div>

      <div class="bg-surface-0 px-4 py-3">
        <p class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Google SSO Linked
        </p>
        <p class="m-0 mt-1 text-2xl font-bold tabular-nums tracking-tight text-surface-900">
          {{ overview.google_linked_users }}
        </p>
      </div>
    </section>

    <!-- ── Fail-Closed Alert Banner ────────────────────────────────────────── -->
    <div
      v-if="overview && overview.unscoped_active_users > 0"
      class="flex flex-col gap-2 rounded-[2px] border border-amber-200 border-l-[3px] border-l-amber-500 bg-amber-50 px-3.5 py-2.5 text-xs text-amber-800 dark:border-amber-800/70 dark:border-l-amber-400 dark:bg-amber-950/35 dark:text-amber-300"
    >
      <div class="flex items-center gap-2 font-semibold">
        <span class="h-1.5 w-1.5 shrink-0 bg-amber-500" />
        <span>
          {{ overview.unscoped_active_users }} active user(s) have no branch or brokerage scope
          (fail-closed — they see zero accounts):
        </span>
      </div>
      <div class="flex flex-wrap gap-2">
        <Button
          v-for="u in overview.unscoped_user_list"
          :key="u.id"
          :label="`Configure ${u.email}`"
          icon="pi pi-sliders-h"
          severity="warn"
          outlined
          size="small"
          @click="openAccessForAlertUser(u.id)"
        />
      </div>
    </div>

    <!-- ── Main Tabs ───────────────────────────────────────────────────────── -->
    <Tabs v-model:value="activeTab">
      <TabList>
        <Tab value="users"> <i class="pi pi-users mr-2" />Users &amp; Access Matrix </Tab>
        <Tab value="sessions">
          <i class="pi pi-desktop mr-2" />Active Sessions
          <Tag
            v-if="overview"
            :value="String(overview.active_sessions)"
            severity="secondary"
            class="ml-2 text-[11px]"
          />
        </Tab>
        <Tab value="roles"> <i class="pi pi-shield mr-2" />Roles &amp; Permissions </Tab>
        <Tab value="audit"> <i class="pi pi-history mr-2" />IAM Audit Trail </Tab>
      </TabList>

      <TabPanels>
        <!-- ── TAB 1: Users & Access Matrix ────────────────────────────────── -->
        <TabPanel value="users">
          <div class="space-y-4 pt-2">
            <section class="im-panel px-4 py-3">
              <div class="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-6">
                <IconField class="lg:col-span-2">
                  <InputIcon class="pi pi-search" />
                  <InputText
                    v-model="userSearch"
                    placeholder="Search email or username..."
                    size="small"
                    class="w-full"
                    @input="
                      userPage = 1;
                      loadUsers();
                    "
                  />
                </IconField>

                <Select
                  v-model="userScopeFilter"
                  :options="scopeFilterOptions"
                  option-label="label"
                  option-value="value"
                  placeholder="Visibility Scope"
                  size="small"
                  class="w-full"
                  @change="
                    userPage = 1;
                    loadUsers();
                  "
                />

                <Select
                  v-model="userActiveFilter"
                  :options="[
                    { label: 'All Status', value: '' },
                    { label: 'Active', value: 'true' },
                    { label: 'Inactive', value: 'false' },
                  ]"
                  option-label="label"
                  option-value="value"
                  placeholder="Status"
                  size="small"
                  class="w-full"
                  @change="
                    userPage = 1;
                    loadUsers();
                  "
                />

                <Select
                  v-model="userRoleFilter"
                  :options="[
                    { label: 'All Roles', value: '' },
                    ...roles.map((r) => ({ label: r.name, value: r.name })),
                  ]"
                  option-label="label"
                  option-value="value"
                  placeholder="Role"
                  size="small"
                  class="w-full"
                  @change="
                    userPage = 1;
                    loadUsers();
                  "
                />

                <Select
                  v-model="userBrokerageFilter"
                  :options="brokerages"
                  option-label="name"
                  option-value="id"
                  placeholder="Brokerage"
                  size="small"
                  show-clear
                  class="w-full"
                  @change="
                    userPage = 1;
                    loadUsers();
                  "
                />
              </div>
            </section>

            <section class="im-panel overflow-hidden">
              <DataTable :value="users" :loading="loadingUsers" size="small" striped-rows class="w-full">
                <template #empty>
                  <div class="py-8 text-center text-sm text-surface-400">No matching users found.</div>
                </template>

                <Column header="User" class="min-w-48">
                  <template #body="{ data }">
                    <div class="flex items-center gap-2">
                      <div>
                        <p class="m-0 text-sm font-semibold text-surface-900">
                          {{ getUserDisplayName(data) }}
                        </p>
                        <p class="m-0 text-xs text-surface-500">{{ data.email }}</p>
                      </div>
                    </div>
                  </template>
                </Column>

                <Column header="Effective Scope" class="min-w-48">
                  <template #body="{ data }">
                    <div class="flex flex-col gap-1">
                      <div class="flex flex-wrap items-center gap-1.5">
                        <Tag
                          :value="data.effective_access.scope_label"
                          :severity="scopeSeverity(data.effective_access.scope)"
                        />
                        <Tag v-if="data.can_manage_branches" value="Branch Mgr" severity="warn" />
                      </div>
                      <p v-if="data.branch_id || data.brokerage_id" class="m-0 text-xs text-surface-500">
                        {{ getBranchName(data.branch_id) }}
                        <span v-if="getBrokerageName(data.brokerage_id)">
                          · {{ getBrokerageName(data.brokerage_id) }}
                        </span>
                      </p>
                      <p
                        v-for="w in data.effective_access.warnings"
                        :key="w"
                        class="m-0 text-xs text-amber-700"
                      >
                        <i class="pi pi-exclamation-triangle mr-1" />{{ w }}
                      </p>
                    </div>
                  </template>
                </Column>

                <Column header="Roles &amp; Permissions" class="min-w-44">
                  <template #body="{ data }">
                    <div class="mb-1 flex flex-wrap gap-1">
                      <Tag v-if="data.is_admin" value="admin flag" severity="danger" />
                      <Tag v-for="r in data.roles" :key="r.id" :value="r.name" severity="info" />
                      <span v-if="!data.is_admin && !data.roles?.length" class="text-xs text-surface-400">
                        Default Agent
                      </span>
                    </div>
                    <p class="m-0 text-xs tabular-nums text-surface-500">
                      {{ data.effective_access.permissions.length }} effective permission(s)
                    </p>
                  </template>
                </Column>

                <Column header="Sessions &amp; Identity" class="w-40">
                  <template #body="{ data }">
                    <div class="flex flex-wrap items-center gap-1.5">
                      <Tag
                        :value="`${data.active_sessions} session${data.active_sessions === 1 ? '' : 's'}`"
                        :severity="data.active_sessions > 0 ? 'success' : 'secondary'"
                      />
                      <Tag v-if="data.google_linked" value="Google" severity="info" />
                    </div>
                  </template>
                </Column>

                <Column header="Status" class="w-24">
                  <template #body="{ data }">
                    <Tag
                      :value="data.active ? 'Active' : 'Inactive'"
                      :severity="data.active ? 'success' : 'danger'"
                    />
                  </template>
                </Column>

                <Column header="Actions" class="w-48">
                  <template #body="{ data }">
                    <div class="flex items-center justify-end gap-1">
                      <Button
                        icon="pi pi-sliders-h"
                        severity="primary"
                        text
                        size="small"
                        aria-label="Configure user access"
                        v-tooltip.top="'Configure Access'"
                        @click="openAccessDialog(data)"
                      />
                      <Button
                        icon="pi pi-desktop"
                        severity="secondary"
                        text
                        size="small"
                        aria-label="Manage user sessions"
                        v-tooltip.top="'Sessions / Force Sign-Out'"
                        @click="openSessionsDialog(data)"
                      />
                      <Button
                        icon="pi pi-key"
                        severity="secondary"
                        text
                        size="small"
                        aria-label="Reset user password"
                        v-tooltip.top="'Reset Password'"
                        @click="openPasswordDialog(data)"
                      />
                      <Button
                        icon="pi pi-user-edit"
                        severity="secondary"
                        text
                        size="small"
                        aria-label="Open full user profile"
                        v-tooltip.top="'Full User Profile'"
                        @click="router.push(`/admin/users/${data.id}/edit`)"
                      />
                      <Button
                        :icon="data.active ? 'pi pi-ban' : 'pi pi-check-circle'"
                        :severity="data.active ? 'danger' : 'success'"
                        text
                        size="small"
                        :aria-label="data.active ? 'Deactivate user' : 'Reactivate user'"
                        v-tooltip.top="data.active ? 'Deactivate User' : 'Reactivate User'"
                        @click="toggleUserActive(data)"
                      />
                    </div>
                  </template>
                </Column>
              </DataTable>

              <div
                class="flex items-center justify-between border-t border-surface-200 bg-surface-50 px-4 py-2.5"
              >
                <span class="text-xs tabular-nums text-surface-500">
                  Showing {{ users.length }} of {{ totalUsers }} user(s)
                </span>
                <Paginator
                  v-if="totalUserPages > 1"
                  :rows="userPerPage"
                  :total-records="totalUsers"
                  :first="(userPage - 1) * userPerPage"
                  @page="
                    (e) => {
                      userPage = e.page + 1;
                      loadUsers();
                    }
                  "
                  :rows-per-page-options="[]"
                />
              </div>
            </section>
          </div>
        </TabPanel>

        <!-- ── TAB 2: Roles & Permissions ──────────────────────────────────── -->
        <TabPanel value="roles">
          <div class="space-y-4 pt-2">
            <section class="im-panel overflow-hidden">
              <div class="im-panel-header">
                <p class="m-0 text-xs text-surface-500">
                  Define reusable permission bundles and assign them to users. Administrators always
                  hold all
                  <strong class="tabular-nums text-surface-900">{{ permissions.length }}</strong>
                  permissions.
                </p>
                <Button label="Create Role" icon="pi pi-plus" size="small" @click="openCreateRole" />
              </div>

              <DataTable :value="roles" :loading="loadingRoles" size="small" striped-rows class="w-full">
                <Column header="Role" class="min-w-44">
                  <template #body="{ data }">
                    <div class="flex items-center gap-2">
                      <span class="font-semibold text-surface-900">{{ data.name }}</span>
                      <Tag v-if="data.is_system" value="System" severity="danger" />
                    </div>
                    <p v-if="data.description" class="m-0 mt-0.5 text-xs text-surface-500">
                      {{ data.description }}
                    </p>
                  </template>
                </Column>

                <Column header="Users" class="w-24">
                  <template #body="{ data }">
                    <Tag :value="String(data.user_count)" severity="secondary" class="tabular-nums" />
                  </template>
                </Column>

                <Column header="Permissions" class="min-w-72">
                  <template #body="{ data }">
                    <div class="flex flex-wrap gap-1">
                      <Tag
                        v-for="perm in data.permissions.slice(0, 6)"
                        :key="perm"
                        :value="perm"
                        severity="info"
                      />
                      <Tag
                        v-if="data.permissions.length > 6"
                        :value="`+${data.permissions.length - 6} more`"
                        severity="secondary"
                      />
                      <span v-if="!data.permissions.length" class="text-xs text-surface-400">
                        No extra permissions (inherits default agent set)
                      </span>
                    </div>
                  </template>
                </Column>

                <Column header="" class="w-28">
                  <template #body="{ data }">
                    <div class="flex items-center justify-end gap-1">
                      <Button
                        icon="pi pi-pencil"
                        severity="secondary"
                        text
                        size="small"
                        aria-label="Edit role"
                        v-tooltip.top="'Edit Role'"
                        @click="openEditRole(data)"
                      />
                      <Button
                        icon="pi pi-trash"
                        severity="danger"
                        text
                        size="small"
                        aria-label="Delete role"
                        :disabled="data.is_system || data.user_count > 0"
                        v-tooltip.top="
                          data.is_system
                            ? 'System role cannot be deleted'
                            : data.user_count > 0
                              ? 'Unassign all users before deleting'
                              : 'Delete Role'
                        "
                        @click="confirmDeleteRole(data)"
                      />
                    </div>
                  </template>
                </Column>
              </DataTable>
            </section>
          </div>
        </TabPanel>

        <!-- ── TAB 2: Active Sessions ─────────────────────────────────────── -->
        <TabPanel value="sessions">
          <div class="space-y-4 pt-2">
            <section class="im-panel px-4 py-3">
              <div class="flex flex-wrap items-center justify-between gap-3">
                <div class="flex flex-1 flex-wrap items-center gap-3">
                  <IconField class="w-full max-w-md">
                    <InputIcon class="pi pi-search" />
                    <InputText
                      v-model="sessionsSearch"
                      placeholder="Search user, email, device, IP, or location..."
                      size="small"
                      class="w-full"
                      @input="
                        sessionsPage = 1;
                        loadAllSessions();
                      "
                    />
                  </IconField>
                  <span class="text-xs text-surface-500">
                    <strong class="tabular-nums text-surface-800">{{ totalActiveSessions }}</strong>
                    active session(s) across
                    <strong class="tabular-nums text-surface-800">{{ uniqueActiveUsers }}</strong>
                    logged-in user(s)
                  </span>
                </div>
                <Button
                  label="Refresh"
                  icon="pi pi-refresh"
                  severity="secondary"
                  outlined
                  size="small"
                  :loading="loadingAllSessions"
                  @click="loadAllSessions"
                />
              </div>
            </section>

            <section class="im-panel overflow-hidden">
              <DataTable
                :value="allSessions"
                :loading="loadingAllSessions"
                size="small"
                striped-rows
                class="w-full"
              >
                <template #empty>
                  <div class="py-8 text-center text-sm text-surface-400">
                    No active sessions match your filter.
                  </div>
                </template>

                <Column header="User">
                  <template #body="{ data }">
                    <div class="min-w-0">
                      <div class="flex flex-wrap items-center gap-1.5">
                        <button
                          type="button"
                          class="cursor-pointer border-0 bg-transparent p-0 text-left text-xs font-semibold text-surface-900 hover:text-primary hover:underline"
                          @click="router.push(`/admin/users/${data.user_id}/edit`)"
                        >
                          {{ data.user_name || data.user_email }}
                        </button>
                        <Tag v-if="data.is_admin" value="Admin" severity="info" />
                      </div>
                      <div class="mt-0.5 text-[11px] text-surface-500">
                        {{ data.user_email }}
                        <span v-if="data.branch_name || data.brokerage_name" class="text-surface-400">
                          · {{ [data.brokerage_name, data.branch_name].filter(Boolean).join(" / ") }}
                        </span>
                      </div>
                    </div>
                  </template>
                </Column>

                <Column header="Device">
                  <template #body="{ data }">
                    <div class="flex items-start gap-2">
                      <i
                        :class="sessionDeviceIcon(data.device_label)"
                        class="mt-0.5 text-sm text-surface-500"
                      />
                      <div>
                        <div class="flex flex-wrap items-center gap-1.5">
                          <span class="text-xs font-medium text-surface-800">
                            {{ data.device_label || "Unknown device" }}
                          </span>
                          <Tag v-if="data.is_current" value="This Device" severity="success" />
                        </div>
                        <div class="mt-0.5 text-[11px] tabular-nums text-surface-400">
                          ID {{ data.jti_prefix }}…
                        </div>
                      </div>
                    </div>
                  </template>
                </Column>

                <Column header="Location &amp; IP">
                  <template #body="{ data }">
                    <div class="text-xs text-surface-700">{{ data.location || "—" }}</div>
                    <div
                      v-if="data.ip_address"
                      class="mt-0.5 text-[11px] tabular-nums text-surface-400"
                    >
                      {{ data.ip_address }}
                    </div>
                  </template>
                </Column>

                <Column header="Last Active">
                  <template #body="{ data }">
                    <span class="text-xs tabular-nums text-surface-700">
                      {{ fmtDateTime(data.last_seen_at || data.issued_at) }}
                    </span>
                  </template>
                </Column>

                <Column header="Signed In / Expires">
                  <template #body="{ data }">
                    <div class="text-xs tabular-nums text-surface-700">
                      {{ data.issued_at ? fmtDateTime(data.issued_at) : "—" }}
                    </div>
                    <div class="mt-0.5 text-[11px] tabular-nums text-surface-400">
                      Exp {{ data.expires_at ? fmtDateTime(data.expires_at) : "—" }}
                    </div>
                  </template>
                </Column>

                <Column header="" class="w-44 text-right">
                  <template #body="{ data }">
                    <div class="flex items-center justify-end gap-1">
                      <Button
                        v-if="!data.is_current"
                        label="Revoke"
                        severity="danger"
                        text
                        size="small"
                        :loading="revokingSingleSessionId === data.id"
                        @click="revokeAdminSingleSession(data)"
                      />
                      <Button
                        v-if="!data.is_current"
                        icon="pi pi-sign-out"
                        severity="danger"
                        text
                        size="small"
                        title="Revoke all sessions for this user"
                        aria-label="Revoke all sessions for this user"
                        :loading="revokingUserSessionsId === data.user_id"
                        @click="revokeAdminAllForUser(data.user_id, data.user_email)"
                      />
                    </div>
                  </template>
                </Column>
              </DataTable>

              <Paginator
                v-if="totalActiveSessions > sessionsPerPage"
                :rows="sessionsPerPage"
                :total-records="totalActiveSessions"
                :first="(sessionsPage - 1) * sessionsPerPage"
                class="border-t border-surface-200"
                @page="
                  (e) => {
                    sessionsPage = e.page + 1;
                    loadAllSessions();
                  }
                "
              />
            </section>
          </div>
        </TabPanel>

        <!-- ── TAB 3: IAM Audit Trail ──────────────────────────────────────── -->
        <TabPanel value="audit">
          <div class="space-y-4 pt-2">
            <section class="im-panel px-4 py-3">
              <div class="grid grid-cols-1 gap-3 sm:grid-cols-3">
                <Select
                  v-model="auditOperationFilter"
                  :options="auditOperationOptions"
                  option-label="label"
                  option-value="value"
                  placeholder="Event Type"
                  size="small"
                  class="w-full"
                  @change="
                    auditPage = 1;
                    loadAuditLogs();
                  "
                />
                <IconField>
                  <InputIcon class="pi pi-search" />
                  <InputText
                    v-model="auditOperatorFilter"
                    placeholder="Filter by operator email..."
                    size="small"
                    class="w-full"
                    @input="
                      auditPage = 1;
                      loadAuditLogs();
                    "
                  />
                </IconField>
                <div class="flex justify-end">
                  <Button
                    label="Refresh Logs"
                    icon="pi pi-refresh"
                    severity="secondary"
                    outlined
                    size="small"
                    @click="loadAuditLogs"
                  />
                </div>
              </div>
            </section>

            <section class="im-panel overflow-hidden">
              <DataTable :value="auditLogs" :loading="loadingAudit" size="small" striped-rows class="w-full">
                <template #empty>
                  <div class="py-8 text-center text-sm text-surface-400">
                    No IAM audit events recorded yet.
                  </div>
                </template>

                <Column header="Timestamp" class="w-44">
                  <template #body="{ data }">
                    <span class="text-xs tabular-nums text-surface-600">{{
                      data.timestamp ? fmtDateTime(data.timestamp) : "—"
                    }}</span>
                  </template>
                </Column>

                <Column header="Operator" class="min-w-44">
                  <template #body="{ data }">
                    <span class="text-sm font-medium text-surface-800">{{ data.operator }}</span>
                  </template>
                </Column>

                <Column header="Event" class="w-44">
                  <template #body="{ data }">
                    <Tag :value="data.operation" :severity="auditSeverity(data.operation)" />
                  </template>
                </Column>

                <Column header="Target" class="w-32">
                  <template #body="{ data }">
                    <span class="text-xs tabular-nums text-surface-600">
                      {{ data.entity_type }}#{{ data.entity_id ?? "—" }}
                    </span>
                  </template>
                </Column>

                <Column header="Details" class="min-w-64">
                  <template #body="{ data }">
                    <p v-if="data.note" class="m-0 text-xs text-surface-700">{{ data.note }}</p>
                    <p class="m-0 mt-0.5 break-all text-xs tabular-nums text-surface-500">
                      {{ formatChangesPreview(data.changes) }}
                    </p>
                  </template>
                </Column>
              </DataTable>

              <div
                class="flex items-center justify-between border-t border-surface-200 bg-surface-50 px-4 py-2.5"
              >
                <span class="text-xs tabular-nums text-surface-500">
                  Showing {{ auditLogs.length }} of {{ totalAuditLogs }} event(s)
                </span>
                <Paginator
                  v-if="totalAuditPages > 1"
                  :rows="auditPerPage"
                  :total-records="totalAuditLogs"
                  :first="(auditPage - 1) * auditPerPage"
                  @page="
                    (e) => {
                      auditPage = e.page + 1;
                      loadAuditLogs();
                    }
                  "
                  :rows-per-page-options="[]"
                />
              </div>
            </section>
          </div>
        </TabPanel>
      </TabPanels>
    </Tabs>
  </div>

  <!-- ── Configure User Access Dialog ────────────────────────────────────────── -->
  <Dialog
    v-model:visible="accessDialog"
    modal
    :header="`Configure Access — ${accessTarget?.email ?? ''}`"
    :style="{ width: '640px', maxWidth: '95vw' }"
  >
    <div class="flex flex-col gap-4">
      <Message :severity="liveEffectivePreview.severity" :closable="false">
        <div>
          <strong class="text-sm">Effective Scope: {{ liveEffectivePreview.label }}</strong>
          <p class="m-0 mt-0.5 text-xs">{{ liveEffectivePreview.detail }}</p>
        </div>
      </Message>

      <div class="grid grid-cols-1 gap-4 md:grid-cols-2">
        <div>
          <label class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            User Level
          </label>
          <Select
            v-model="accessForm.user_level"
            :options="userLevelOptions"
            option-label="label"
            option-value="value"
            class="w-full"
          />
        </div>

        <div>
          <label class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Roles
          </label>
          <MultiSelect
            v-model="accessForm.role_ids"
            :options="roles"
            option-label="name"
            option-value="id"
            placeholder="Select roles"
            display="chip"
            class="w-full"
          />
        </div>

        <div>
          <label class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Brokerage
          </label>
          <Select
            v-model="accessForm.brokerage_id"
            :options="brokerages"
            option-label="name"
            option-value="id"
            placeholder="Select brokerage"
            show-clear
            class="w-full"
          />
        </div>

        <div>
          <label class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Primary Branch
          </label>
          <Select
            v-model="accessForm.branch_id"
            :options="accessBrokerageBranches"
            option-label="name"
            option-value="id"
            placeholder="Select primary branch"
            show-clear
            class="w-full"
          />
        </div>
      </div>

      <div>
        <label class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Additional Accessible Branches
        </label>
        <MultiSelect
          v-model="accessForm.accessible_branch_ids"
          :options="branches"
          option-label="name"
          option-value="id"
          placeholder="Optional multi-branch visibility"
          display="chip"
          filter
          class="w-full"
        />
        <small class="text-xs text-surface-500">
          Combined with the user's primary branch for branch-scoped client and policy visibility.
        </small>
      </div>

      <div class="grid grid-cols-1 gap-3 border-t border-surface-100 pt-2 sm:grid-cols-2">
        <div class="flex items-center gap-2">
          <Checkbox v-model="accessForm.can_view_all_clients" binary input-id="iam-view-all" />
          <label for="iam-view-all" class="cursor-pointer text-sm text-surface-700">
            Can View All Clients (Unrestricted)
          </label>
        </div>
        <div class="flex items-center gap-2">
          <Checkbox v-model="accessForm.can_manage_branches" binary input-id="iam-manage-branches" />
          <label for="iam-manage-branches" class="cursor-pointer text-sm text-surface-700">
            Can Manage Branches
          </label>
        </div>
        <div class="flex items-center gap-2">
          <Checkbox v-model="accessForm.is_admin" binary input-id="iam-is-admin" />
          <label for="iam-is-admin" class="cursor-pointer text-sm font-semibold text-surface-800">
            Administrator Privileges
          </label>
        </div>
        <div class="flex items-center gap-2">
          <Checkbox v-model="accessForm.active" binary input-id="iam-active" />
          <label for="iam-active" class="cursor-pointer text-sm text-surface-700">
            Account Active
          </label>
        </div>
      </div>
    </div>

    <template #footer>
      <Button
        label="Cancel"
        severity="secondary"
        outlined
        size="small"
        @click="accessDialog = false"
      />
      <Button
        label="Save Access Controls"
        icon="pi pi-check"
        size="small"
        :loading="savingAccess"
        @click="saveAccessChanges"
      />
    </template>
  </Dialog>

  <!-- ── Sessions Dialog ─────────────────────────────────────────────────────── -->
  <Dialog
    v-model:visible="sessionsDialog"
    modal
    :header="`Active Sessions — ${sessionsTarget?.email ?? ''}`"
    :style="{ width: '760px', maxWidth: '95vw' }"
  >
    <DataTable :value="sessionsList" :loading="loadingSessions" size="small" class="mb-4 w-full">
      <template #empty>
        <div class="py-6 text-center text-sm text-surface-400">
          No active refresh sessions for this user.
        </div>
      </template>
      <Column header="Device">
        <template #body="{ data }">
          <div class="flex items-start gap-2">
            <i
              :class="sessionDeviceIcon(data.device_label)"
              class="mt-0.5 text-sm text-surface-500"
            />
            <div>
              <div class="text-xs font-medium text-surface-800">
                {{ data.device_label || "Unknown device" }}
              </div>
              <div class="mt-0.5 text-[11px] tabular-nums text-surface-400">
                ID {{ data.jti_prefix }}…
              </div>
            </div>
          </div>
        </template>
      </Column>
      <Column header="Location &amp; IP">
        <template #body="{ data }">
          <div class="text-xs text-surface-700">{{ data.location || "—" }}</div>
          <div v-if="data.ip_address" class="mt-0.5 text-[11px] tabular-nums text-surface-400">
            {{ data.ip_address }}
          </div>
        </template>
      </Column>
      <Column header="Last Active">
        <template #body="{ data }">
          <span class="text-xs tabular-nums">{{
            fmtDateTime(data.last_seen_at || data.issued_at)
          }}</span>
        </template>
      </Column>
      <Column header="Signed In / Expires">
        <template #body="{ data }">
          <div class="text-xs tabular-nums">
            {{ data.issued_at ? fmtDateTime(data.issued_at) : "—" }}
          </div>
          <div class="mt-0.5 text-[11px] tabular-nums text-surface-400">
            Exp {{ data.expires_at ? fmtDateTime(data.expires_at) : "—" }}
          </div>
        </template>
      </Column>
      <Column header="" class="w-24 text-right">
        <template #body="{ data }">
          <Button
            label="Revoke"
            severity="danger"
            text
            size="small"
            :loading="revokingSingleSessionId === data.id"
            @click="revokeAdminSingleSession({ id: data.id, user_email: sessionsTarget?.email })"
          />
        </template>
      </Column>
    </DataTable>

    <template #footer>
      <Button
        label="Close"
        severity="secondary"
        outlined
        size="small"
        @click="sessionsDialog = false"
      />
      <Button
        label="Revoke All Sessions"
        icon="pi pi-sign-out"
        severity="danger"
        size="small"
        :disabled="!sessionsList.length"
        :loading="revokingSessions"
        @click="revokeAllSessions"
      />
    </template>
  </Dialog>

  <!-- ── Password Reset Dialog ───────────────────────────────────────────────── -->
  <Dialog
    v-model:visible="passwordDialog"
    modal
    :header="`Reset Password — ${passwordTarget?.email ?? ''}`"
    :style="{ width: '480px', maxWidth: '95vw' }"
  >
    <div class="flex flex-col gap-3">
      <Message severity="info" :closable="false" class="text-xs">
        Resetting the password immediately hashes with Argon2 and revokes all active refresh
        sessions for this user.
      </Message>
      <div>
        <label class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          New Password <span class="text-red-600">*</span>
        </label>
        <InputText
          v-model="passwordForm.newPassword"
          type="password"
          placeholder="Min. 12 chars, upper, lower, number"
          class="w-full"
        />
      </div>
      <div>
        <label class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Confirm Password <span class="text-red-600">*</span>
        </label>
        <InputText
          v-model="passwordForm.confirmPassword"
          type="password"
          placeholder="Repeat password"
          class="w-full"
        />
      </div>
      <ul
        class="m-0 list-none space-y-1 rounded-[2px] border border-surface-200 bg-surface-50 p-2.5 text-xs"
      >
        <li :class="passwordChecks.length ? 'text-emerald-700' : 'text-surface-500'">
          <i :class="passwordChecks.length ? 'pi pi-check mr-1' : 'pi pi-circle mr-1'" />At least 12
          characters
        </li>
        <li
          :class="passwordChecks.upper && passwordChecks.lower ? 'text-emerald-700' : 'text-surface-500'"
        >
          <i
            :class="passwordChecks.upper && passwordChecks.lower ? 'pi pi-check mr-1' : 'pi pi-circle mr-1'"
          />Uppercase and lowercase letters
        </li>
        <li :class="passwordChecks.number ? 'text-emerald-700' : 'text-surface-500'">
          <i :class="passwordChecks.number ? 'pi pi-check mr-1' : 'pi pi-circle mr-1'" />At least
          one number
        </li>
        <li :class="passwordChecks.match ? 'text-emerald-700' : 'text-surface-500'">
          <i :class="passwordChecks.match ? 'pi pi-check mr-1' : 'pi pi-circle mr-1'" />Passwords
          match
        </li>
      </ul>
    </div>

    <template #footer>
      <Button
        label="Cancel"
        severity="secondary"
        outlined
        size="small"
        @click="passwordDialog = false"
      />
      <Button
        label="Reset Password"
        icon="pi pi-check"
        size="small"
        :disabled="!passwordValid"
        :loading="savingPassword"
        @click="submitPasswordReset"
      />
    </template>
  </Dialog>

  <!-- ── Create / Edit Role Dialog ───────────────────────────────────────────── -->
  <Dialog
    v-model:visible="roleDialog"
    modal
    :header="editingRole ? `Edit Role — ${editingRole.name}` : 'Create New Role'"
    :style="{ width: '720px', maxWidth: '95vw' }"
  >
    <div class="flex flex-col gap-4">
      <Message v-if="editingRole?.is_system" severity="info" :closable="false">
        The built-in <strong>admin</strong> role cannot be renamed and always holds all permissions.
        You may update its description.
      </Message>

      <div class="grid grid-cols-1 gap-3 md:grid-cols-2">
        <div>
          <label class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Role Name <span class="text-red-600">*</span>
          </label>
          <InputText
            v-model="roleForm.name"
            :disabled="Boolean(editingRole?.is_system)"
            placeholder="e.g. underwriter, commission_auditor"
            class="w-full"
          />
        </div>
        <div>
          <label class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Description
          </label>
          <InputText
            v-model="roleForm.description"
            placeholder="Brief summary of responsibilities"
            class="w-full"
          />
        </div>
      </div>

      <div class="max-h-96 space-y-3 overflow-y-auto pr-1">
        <div
          v-for="group in groupedPermissions"
          :key="group.group"
          class="overflow-hidden rounded-[2px] border border-surface-200 bg-surface-0"
        >
          <div
            class="flex items-center justify-between border-b border-surface-200 bg-surface-50 px-3 py-2"
          >
            <span class="text-[11px] font-semibold uppercase tracking-wider text-surface-600">
              {{ group.group }}
            </span>
            <div v-if="!editingRole?.is_system" class="flex items-center gap-2">
              <Button
                label="All"
                text
                size="small"
                @click="togglePermissionGroup(group.items, true)"
              />
              <Button
                label="None"
                text
                severity="secondary"
                size="small"
                @click="togglePermissionGroup(group.items, false)"
              />
            </div>
          </div>
          <div class="grid grid-cols-1 gap-2 p-2.5 md:grid-cols-2">
            <div
              v-for="perm in group.items"
              :key="perm.key"
              class="flex items-start gap-2 rounded p-1.5 hover:bg-surface-50"
            >
              <Checkbox
                v-model="roleForm.permissions"
                :value="perm.key"
                :input-id="`perm-${perm.key}`"
                :disabled="Boolean(editingRole?.is_system)"
              />
              <label :for="`perm-${perm.key}`" class="cursor-pointer">
                <div class="text-sm font-medium text-surface-800">{{ perm.label }}</div>
                <div class="text-xs text-surface-500">{{ perm.description }}</div>
              </label>
            </div>
          </div>
        </div>
      </div>
    </div>

    <template #footer>
      <Button
        label="Cancel"
        severity="secondary"
        outlined
        size="small"
        @click="roleDialog = false"
      />
      <Button
        :label="editingRole ? 'Save Role' : 'Create Role'"
        icon="pi pi-check"
        size="small"
        :disabled="!roleForm.name.trim()"
        :loading="savingRole"
        @click="saveRole"
      />
    </template>
  </Dialog>
</template>
