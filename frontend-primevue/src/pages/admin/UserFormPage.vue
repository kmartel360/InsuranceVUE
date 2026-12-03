<script setup lang="ts">
import { ref, computed, onMounted } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";

// ── PrimeVue component imports (required — not auto-registered) ───────────────
import Button from "primevue/button";
import Checkbox from "primevue/checkbox";
import Column from "primevue/column";
import DataTable from "primevue/datatable";
import Dialog from "primevue/dialog";
import InputNumber from "primevue/inputnumber";
import InputText from "primevue/inputtext";
import Message from "primevue/message";
import MultiSelect from "primevue/multiselect";
import Select from "primevue/select";
import SelectButton from "primevue/selectbutton";
import Tab from "primevue/tab";
import TabList from "primevue/tablist";
import TabPanel from "primevue/tabpanel";
import TabPanels from "primevue/tabpanels";
import Tabs from "primevue/tabs";
import Tag from "primevue/tag";
import Textarea from "primevue/textarea";

import userManagementApi from "@/services/userManagementApi";
import iamApi, { sessionDeviceIcon, type UserSession } from "@/services/iamApi";
import { brokeragesApi, branchesApi, userAgreementsApi } from "@/services/organizationsApi";
import { fmtDateShort, fmtDateTime } from "@/utils/datetime";
import { usePageTab } from "@/composables/usePageTab";

const route = useRoute();
const router = useRouter();
const toast = useToast();
const { setTabTitle } = usePageTab();

// ─── Page state ───────────────────────────────────────────────────────────────

const loading = ref(false);
const roles = ref<any[]>([]);
const brokerages = ref<any[]>([]);
const branches = ref<any[]>([]);
const activeTab = ref("profile");

const isEditMode = computed(() => !!route.params.id);
const pageTitle = computed(() => (isEditMode.value ? "Edit User" : "Create New User"));

const backRoute = computed(() => {
  const branchId = String(route.query.branchId ?? "");
  if (route.query.back === "branch" && /^\d+$/.test(branchId)) {
    return `/admin/branches/${branchId}`;
  }
  return "/admin/iam";
});

// ─── Form ─────────────────────────────────────────────────────────────────────

const form = ref({
  id: null as number | null,
  email: "",
  username: "",
  password: "",
  confirmPassword: "",
  active: true,
  is_admin: false,
  role_ids: [] as number[],
  first_name: "",
  middle_name: "",
  last_name: "",
  business_name: "",
  office_phone: "",
  mobile_phone: "",
  primary_phone_type: "office" as "office" | "mobile",
  address: "",
  city: "",
  province: "",
  postal_code: "",
  brokerage_id: null as number | null,
  branch_id: null as number | null,
  accessible_branch_ids: [] as number[],
  can_view_all_clients: false,
  can_manage_branches: false,
  user_level: "agent",
  department: "",
  employment_type: "full_time",
  employee_number: "",
  hire_date: null as string | null,
  license_number: "",
  license_expiry: null as string | null,
  license_province: "",
});

const linkedStatus = ref({
  google_linked: false,
  google_login_email: null as string | null,
});

const userSessions = ref<UserSession[]>([]);
const loadingSessions = ref(false);
const revokingSessions = ref(false);

const isStrongPassword = (pw: string) =>
  pw.length >= 12 && /[A-Z]/.test(pw) && /[a-z]/.test(pw) && /[0-9]/.test(pw);

// Coerce both sides to Number to avoid string/int mismatch when API returns IDs as strings
const selectedBrokerageBranches = computed(() => {
  if (!form.value.brokerage_id) return [];
  const bid = Number(form.value.brokerage_id);
  return branches.value.filter((b) => Number(b.brokerage_id) === bid);
});

const formValid = computed(() => {
  if (!form.value.email) return false;
  if (!isEditMode.value) {
    if (!isStrongPassword(form.value.password)) return false;
    if (form.value.password !== form.value.confirmPassword) return false;
  }
  return true;
});

const effectiveScopePreview = computed(() => {
  const hasAdminRole = roles.value.some(
    (r) => form.value.role_ids.includes(r.id) && String(r.name).toLowerCase() === "admin",
  );
  if (form.value.is_admin || hasAdminRole) {
    return { severity: "info" as const, text: "Effective Scope: Unrestricted (Administrator)" };
  }
  if (form.value.role_ids.length === 0) {
    return {
      severity: "warn" as const,
      text: "Fail-Closed Warning: No IAM role assigned (user holds zero feature permissions).",
    };
  }
  if (form.value.can_view_all_clients) {
    return { severity: "success" as const, text: "Effective Scope: Unrestricted (View All Clients)" };
  }
  if (form.value.user_level === "corporate") {
    return form.value.brokerage_id
      ? { severity: "success" as const, text: "Effective Scope: Brokerage-wide" }
      : {
          severity: "warn" as const,
          text: "Fail-Closed Warning: Corporate user has no brokerage assigned (sees zero clients).",
        };
  }
  const branchSet = new Set<number>(form.value.accessible_branch_ids);
  if (form.value.branch_id) branchSet.add(form.value.branch_id);
  if (branchSet.size > 0) {
    return {
      severity: "secondary" as const,
      text: `Effective Scope: ${branchSet.size} branch${branchSet.size === 1 ? "" : "es"}`,
    };
  }
  return {
    severity: "warn" as const,
    text: "Fail-Closed Warning: No primary or accessible branches assigned (user sees zero clients).",
  };
});

// ─── Security (password reset) state ─────────────────────────────────────────

const securityForm = ref({ newPassword: "", confirmPassword: "" });
const savingPassword = ref(false);

const passwordsMatch = computed(
  () =>
    !securityForm.value.confirmPassword ||
    securityForm.value.newPassword === securityForm.value.confirmPassword,
);

const resetPasswordAdmin = async () => {
  if (!securityForm.value.newPassword) {
    toast.add({
      severity: "warn",
      summary: "Validation",
      detail: "New password is required.",
      life: 3000,
    });
    return;
  }
  if (!passwordsMatch.value) {
    toast.add({
      severity: "warn",
      summary: "Validation",
      detail: "Passwords do not match.",
      life: 3000,
    });
    return;
  }
  if (!isStrongPassword(securityForm.value.newPassword)) {
    toast.add({
      severity: "warn",
      summary: "Validation",
      detail: "Password must be at least 12 characters with uppercase, lowercase, and a number.",
      life: 4000,
    });
    return;
  }
  savingPassword.value = true;
  try {
    await userManagementApi.resetPassword(Number(route.params.id), securityForm.value.newPassword);
    toast.add({
      severity: "success",
      summary: "Done",
      detail: "Password updated successfully.",
      life: 3000,
    });
    securityForm.value = { newPassword: "", confirmPassword: "" };
  } catch (err: any) {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: err.response?.data?.error || "Failed to update password.",
      life: 4000,
    });
  } finally {
    savingPassword.value = false;
  }
};

// ─── Constants ────────────────────────────────────────────────────────────────

const userLevels = [
  { label: "Agent", value: "agent" },
  { label: "Branch Manager", value: "branch_manager" },
  { label: "Regional Manager", value: "regional_manager" },
  { label: "Corporate", value: "corporate" },
];

const employmentTypes = [
  { label: "Full Time", value: "full_time" },
  { label: "Part Time", value: "part_time" },
  { label: "Contractor", value: "contractor" },
  { label: "Commission Only", value: "commission_only" },
];

const provinces = [
  { label: "Alberta (AB)", value: "AB" },
  { label: "British Columbia (BC)", value: "BC" },
  { label: "Manitoba (MB)", value: "MB" },
  { label: "New Brunswick (NB)", value: "NB" },
  { label: "Newfoundland & Labrador (NL)", value: "NL" },
  { label: "Northwest Territories (NT)", value: "NT" },
  { label: "Nova Scotia (NS)", value: "NS" },
  { label: "Nunavut (NU)", value: "NU" },
  { label: "Ontario (ON)", value: "ON" },
  { label: "Prince Edward Island (PE)", value: "PE" },
  { label: "Quebec (QC)", value: "QC" },
  { label: "Saskatchewan (SK)", value: "SK" },
  { label: "Yukon (YT)", value: "YT" },
];

const primaryPhoneOptions = [
  { label: "Office Phone", value: "office" },
  { label: "Mobile / Cell", value: "mobile" },
];

const normalizeProvinceCode = (raw: string | null | undefined): string => {
  if (!raw) return "";
  const cleaned = raw.trim();
  const byCode = provinces.find((p) => p.value.toLowerCase() === cleaned.toLowerCase());
  if (byCode) return byCode.value;
  const byName = provinces.find((p) =>
    p.label.toLowerCase().startsWith(cleaned.toLowerCase()),
  );
  return byName ? byName.value : cleaned;
};

// ─── Commission agreements ────────────────────────────────────────────────────

const agreements = ref<any[]>([]);
const loadingAgreements = ref(false);
const agrDialog = ref(false);
const editingAgr = ref<any>(null);
const savingAgr = ref(false);
const deactivatingAgr = ref<number | null>(null);

const agrForm = ref({
  transaction_type: "NBS" as "NBS" | "RWL",
  user_percentage: 0,
  effective_date: new Date().toISOString().slice(0, 10),
  end_date: "",
  notes: "",
  allow_chargeback: true,
  auto_close_previous: true,
});

// ─── Data loaders ─────────────────────────────────────────────────────────────

const loadUser = async () => {
  if (!route.params.id) return;
  loading.value = true;
  try {
    const user = await userManagementApi.getUser(Number(route.params.id));
    const pi = (user as any).personal_info || {};
    const officePhone = pi.office_phone || (!pi.mobile_phone ? pi.phone || "" : "");
    const mobilePhone = pi.mobile_phone || "";
    const primaryType: "office" | "mobile" =
      pi.primary_phone_type === "mobile" || (!officePhone && mobilePhone) ? "mobile" : "office";
    const fullName = [
      (user as any).first_name || pi.first_name,
      (user as any).last_name || pi.last_name,
    ]
      .filter(Boolean)
      .join(" ")
      .trim();
    setTabTitle(fullName || user.username || user.email);
    form.value = {
      id: user.id ?? null,
      email: user.email,
      username: user.username || "",
      password: "",
      confirmPassword: "",
      active: user.active,
      is_admin: user.is_admin,
      role_ids: user.roles?.map((r: any) => r.id) || [],
      first_name: (user as any).first_name || pi.first_name || "",
      middle_name: (user as any).middle_name || pi.middle_name || "",
      last_name: (user as any).last_name || pi.last_name || "",
      business_name: pi.business_name || "",
      office_phone: officePhone,
      mobile_phone: mobilePhone,
      primary_phone_type: primaryType,
      address: pi.address || "",
      city: pi.city || "",
      province: normalizeProvinceCode(pi.province),
      postal_code: pi.postal_code || "",
      brokerage_id: user.brokerage_id != null ? Number(user.brokerage_id) : null,
      branch_id: user.branch_id != null ? Number(user.branch_id) : null,
      accessible_branch_ids: (user.accessible_branch_ids ?? []).map(Number),
      can_view_all_clients: Boolean(user.can_view_all_clients),
      can_manage_branches: Boolean(user.can_manage_branches),
      user_level: user.user_level || "agent",
      department: (user as any).department || "",
      employment_type: (user as any).employment_type || "full_time",
      employee_number: (user as any).employee_number || "",
      hire_date: (user as any).hire_date || null,
      license_number: (user as any).license_number || "",
      license_expiry: (user as any).license_expiry || null,
      license_province: normalizeProvinceCode((user as any).license_province),
    };
    linkedStatus.value = {
      google_linked: Boolean((user as any).google_linked),
      google_login_email: (user as any).google_login_email ?? null,
    };
  } catch (err) {
    console.error("Error loading user:", err);
    toast.add({ severity: "error", summary: "Error", detail: "Failed to load user.", life: 4000 });
  } finally {
    loading.value = false;
  }
};

const loadUserSessions = async () => {
  if (!route.params.id) return;
  loadingSessions.value = true;
  try {
    userSessions.value = await iamApi.getUserSessions(Number(route.params.id));
  } catch {
    userSessions.value = [];
  } finally {
    loadingSessions.value = false;
  }
};

const revokeAllUserSessions = async () => {
  if (!route.params.id) return;
  revokingSessions.value = true;
  try {
    const res = await iamApi.revokeUserSessions(Number(route.params.id));
    toast.add({
      severity: "success",
      summary: "Sessions Revoked",
      detail: res.message,
      life: 3500,
    });
    userSessions.value = [];
  } catch (err: any) {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: err.response?.data?.error || "Failed to revoke sessions.",
      life: 4000,
    });
  } finally {
    revokingSessions.value = false;
  }
};

const loadAgreements = async () => {
  if (!route.params.id) return;
  loadingAgreements.value = true;
  try {
    const res = await userAgreementsApi.getUserCommissionAgreements(Number(route.params.id), true);
    agreements.value = res.agreements || [];
  } catch (e) {
    console.error("Failed to load commission agreements", e);
  } finally {
    loadingAgreements.value = false;
  }
};

const loadSupporting = async () => {
  const [rolesRes, brokeragesRes, branchesRes] = await Promise.allSettled([
    userManagementApi.getRoles(),
    brokeragesApi.list({ is_active: true }),
    branchesApi.list({ is_active: true }),
  ]);
  if (rolesRes.status === "fulfilled") roles.value = rolesRes.value.data ?? [];
  if (brokeragesRes.status === "fulfilled")
    brokerages.value = (brokeragesRes.value as any).brokerages ?? [];
  if (branchesRes.status === "fulfilled")
    branches.value = (branchesRes.value as any).branches ?? [];
};

// ─── Save user ────────────────────────────────────────────────────────────────

const saveUser = async () => {
  if (!formValid.value) {
    toast.add({
      severity: "warn",
      summary: "Validation",
      detail: "Please fix form errors before saving.",
      life: 3000,
    });
    return;
  }
  loading.value = true;
  try {
    const effectivePrimaryType =
      form.value.primary_phone_type === "mobile" && form.value.mobile_phone.trim()
        ? "mobile"
        : form.value.office_phone.trim()
          ? "office"
          : form.value.mobile_phone.trim()
            ? "mobile"
            : null;
    const userData: any = {
      email: form.value.email,
      username: form.value.username || null,
      active: form.value.active,
      is_admin: form.value.is_admin,
      role_ids: form.value.role_ids,
      first_name: form.value.first_name,
      middle_name: form.value.middle_name,
      last_name: form.value.last_name,
      business_name: form.value.business_name || null,
      office_phone: form.value.office_phone.trim() || null,
      mobile_phone: form.value.mobile_phone.trim() || null,
      primary_phone_type: effectivePrimaryType,
      address: form.value.address || null,
      city: form.value.city || null,
      province: form.value.province || null,
      postal_code: form.value.postal_code || null,
      brokerage_id: form.value.brokerage_id,
      branch_id: form.value.branch_id,
      accessible_branch_ids: form.value.accessible_branch_ids,
      can_view_all_clients: form.value.can_view_all_clients,
      can_manage_branches: form.value.can_manage_branches,
      user_level: form.value.user_level,
      department: form.value.department,
      employment_type: form.value.employment_type,
      employee_number: form.value.employee_number,
      hire_date: form.value.hire_date,
      license_number: form.value.license_number,
      license_expiry: form.value.license_expiry,
      license_province: form.value.license_province,
    };
    if (isEditMode.value) {
      await userManagementApi.updateUser(Number(route.params.id), userData);
      toast.add({
        severity: "success",
        summary: "Saved",
        detail: "User updated successfully.",
        life: 3000,
      });
    } else {
      await userManagementApi.createUser({
        ...userData,
        password: form.value.password,
        confirmed: true,
      });
      toast.add({
        severity: "success",
        summary: "Created",
        detail: "User created successfully.",
        life: 3000,
      });
      setTimeout(() => router.push(backRoute.value), 800);
    }
  } catch (err: any) {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: err.response?.data?.error || "Failed to save user.",
      life: 4000,
    });
  } finally {
    loading.value = false;
  }
};

// ─── Agreement actions ─────────────────────────────────────────────────────────

const openAddAgreement = () => {
  editingAgr.value = null;
  Object.assign(agrForm.value, {
    transaction_type: "NBS",
    user_percentage: 0,
    effective_date: new Date().toISOString().slice(0, 10),
    end_date: "",
    notes: "",
    allow_chargeback: true,
    auto_close_previous: true,
  });
  agrDialog.value = true;
};

const openEditAgreement = (agr: any) => {
  editingAgr.value = agr;
  Object.assign(agrForm.value, {
    transaction_type: agr.transaction_type,
    user_percentage: agr.user_percentage,
    effective_date: agr.effective_date || "",
    end_date: agr.end_date || "",
    notes: agr.notes || "",
    allow_chargeback: agr.allow_chargeback ?? true,
  });
  agrDialog.value = true;
};

const saveAgreement = async () => {
  if (!form.value.branch_id) {
    toast.add({
      severity: "warn",
      summary: "No Branch",
      detail: "User must be assigned to a branch first.",
      life: 3000,
    });
    return;
  }
  savingAgr.value = true;
  try {
    const payload = {
      ...agrForm.value,
      user_id: Number(route.params.id),
      end_date: agrForm.value.end_date || null,
    };
    let res;
    if (editingAgr.value) {
      const targetBranchId = editingAgr.value.branch_id ?? form.value.branch_id!;
      res = await branchesApi.updateUserAgreement(
        targetBranchId,
        editingAgr.value.id,
        payload as any,
      );
    } else {
      res = await branchesApi.createUserAgreement(form.value.branch_id!, payload as any);
    }
    if ((res as any).success) {
      agrDialog.value = false;
      toast.add({ severity: "success", summary: "Saved", detail: "Agreement saved.", life: 3000 });
      await loadAgreements();
    } else {
      toast.add({
        severity: "error",
        summary: "Error",
        detail: (res as any).error || "Save failed.",
        life: 4000,
      });
    }
  } catch (e: any) {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: e.response?.data?.error || "Save failed.",
      life: 4000,
    });
  } finally {
    savingAgr.value = false;
  }
};

const deactivateAgreement = async (agr: any) => {
  deactivatingAgr.value = agr.id;
  try {
    const branchId = agr.branch_id ?? form.value.branch_id;
    const res = await branchesApi.deleteUserAgreement(branchId, agr.id);
    if ((res as any).success) {
      toast.add({
        severity: "success",
        summary: "Deactivated",
        detail: "Agreement deactivated.",
        life: 3000,
      });
      await loadAgreements();
    } else {
      toast.add({
        severity: "error",
        summary: "Error",
        detail: (res as any).error || "Failed.",
        life: 4000,
      });
    }
  } catch (e: any) {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: e.response?.data?.error || "Failed.",
      life: 4000,
    });
  } finally {
    deactivatingAgr.value = null;
  }
};

const formatPct = (v: any) => `${Number(v).toFixed(2)}%`;
const formatDate = fmtDateShort;

// ─── Lifecycle ────────────────────────────────────────────────────────────────

onMounted(async () => {
  await loadSupporting();
  if (isEditMode.value) {
    await Promise.all([loadUser(), loadAgreements(), loadUserSessions()]);
  }
});
</script>

<template>
  <div class="space-y-4">
    <!-- ── Page Header ──────────────────────────────────────────────────────── -->
    <header class="flex flex-wrap items-center justify-between gap-3">
      <div class="flex min-w-0 items-center gap-2.5">
        <Button
          icon="pi pi-arrow-left"
          severity="secondary"
          outlined
          size="small"
          aria-label="Back"
          @click="router.push(backRoute)"
        />
        <div class="min-w-0">
          <h2 class="m-0 text-xl font-semibold tracking-tight text-surface-900">{{ pageTitle }}</h2>
          <p class="m-0 mt-0.5 text-sm text-surface-500">
            {{
              isEditMode
                ? "Update user details and commission agreements"
                : "Fill in the details to create a new system user"
            }}
          </p>
        </div>
      </div>
    </header>

    <!-- ── Tabs ────────────────────────────────────────────────────────────── -->
    <Tabs v-model:value="activeTab">
      <TabList>
        <Tab value="profile"> <i class="pi pi-user mr-2" />Profile </Tab>
        <Tab v-if="isEditMode" value="agreements">
          <i class="pi pi-dollar mr-2" />Commission Agreements
        </Tab>
        <Tab v-if="isEditMode" value="security"> <i class="pi pi-lock mr-2" />Security </Tab>
      </TabList>

      <TabPanels>
        <!-- ── Profile Tab ─────────────────────────────────────────────────── -->
        <TabPanel value="profile">
          <section class="im-panel mt-2 overflow-hidden">
            <div class="space-y-6 p-4">
              <!-- Account Information -->
              <div>
                <h3
                  class="m-0 mb-4 border-b border-surface-100 pb-2 text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                >
                  Account Information
                </h3>
                <div class="grid grid-cols-1 gap-4 md:grid-cols-2">
                  <div>
                    <label
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      Email <span class="text-red-600">*</span>
                    </label>
                    <InputText
                      v-model="form.email"
                      type="email"
                      placeholder="user@example.com"
                      size="small"
                      class="w-full"
                    />
                  </div>
                  <div>
                    <label
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      Username
                    </label>
                    <InputText
                      v-model="form.username"
                      placeholder="Optional login username"
                      size="small"
                      class="w-full"
                    />
                  </div>
                  <div v-if="!isEditMode">
                    <label
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      Password <span class="text-red-600">*</span>
                    </label>
                    <InputText
                      v-model="form.password"
                      type="password"
                      placeholder="Min. 12 chars (upper, lower, number)"
                      size="small"
                      class="w-full"
                    />
                    <small
                      v-if="form.password && !isStrongPassword(form.password)"
                      class="mt-1 block text-xs text-amber-700"
                    >
                      Requires 12+ characters, uppercase, lowercase, and a number
                    </small>
                  </div>
                  <div v-if="!isEditMode">
                    <label
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      Confirm Password <span class="text-red-600">*</span>
                    </label>
                    <InputText
                      v-model="form.confirmPassword"
                      type="password"
                      placeholder="Repeat password"
                      size="small"
                      class="w-full"
                      :class="
                        form.confirmPassword && form.password !== form.confirmPassword
                          ? 'p-invalid'
                          : ''
                      "
                    />
                    <small
                      v-if="form.confirmPassword && form.password !== form.confirmPassword"
                      class="mt-1 text-xs text-red-600"
                      >Passwords do not match</small
                    >
                  </div>
                </div>
              </div>

              <!-- Personal & Contact Information -->
              <div>
                <h3
                  class="m-0 mb-4 border-b border-surface-100 pb-2 text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                >
                  Personal &amp; Contact Information
                </h3>
                <div class="mb-4 grid grid-cols-1 gap-4 md:grid-cols-3">
                  <div>
                    <label
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      First Name
                    </label>
                    <InputText
                      v-model="form.first_name"
                      placeholder="First name"
                      size="small"
                      class="w-full"
                    />
                  </div>
                  <div>
                    <label
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      Middle Name
                    </label>
                    <InputText
                      v-model="form.middle_name"
                      placeholder="Middle name"
                      size="small"
                      class="w-full"
                    />
                  </div>
                  <div>
                    <label
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      Last Name
                    </label>
                    <InputText
                      v-model="form.last_name"
                      placeholder="Last name"
                      size="small"
                      class="w-full"
                    />
                  </div>
                </div>

                <div class="mb-4 grid grid-cols-1 gap-4 md:grid-cols-3">
                  <div>
                    <label
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      Office Phone
                    </label>
                    <InputText
                      v-model="form.office_phone"
                      placeholder="e.g. (416) 555-0100"
                      size="small"
                      class="w-full tabular-nums"
                    />
                  </div>
                  <div>
                    <label
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      Mobile / Cell Phone
                    </label>
                    <InputText
                      v-model="form.mobile_phone"
                      placeholder="e.g. (416) 555-0199"
                      size="small"
                      class="w-full tabular-nums"
                    />
                  </div>
                  <div>
                    <label
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      Primary Contact Phone
                    </label>
                    <SelectButton
                      v-model="form.primary_phone_type"
                      :options="primaryPhoneOptions"
                      option-label="label"
                      option-value="value"
                      size="small"
                      :allow-empty="false"
                    />
                  </div>
                </div>

                <div class="mb-4 grid grid-cols-1 gap-4 md:grid-cols-2">
                  <div>
                    <label
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      Business / Producer Name
                    </label>
                    <InputText
                      v-model="form.business_name"
                      placeholder="Optional incorporated / DBA name"
                      size="small"
                      class="w-full"
                    />
                  </div>
                  <div>
                    <label
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      Street Address
                    </label>
                    <InputText
                      v-model="form.address"
                      placeholder="123 Main Street"
                      size="small"
                      class="w-full"
                    />
                  </div>
                </div>

                <div class="grid grid-cols-1 gap-4 md:grid-cols-3">
                  <div>
                    <label
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      City
                    </label>
                    <InputText v-model="form.city" placeholder="Toronto" size="small" class="w-full" />
                  </div>
                  <div>
                    <label
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      Province
                    </label>
                    <Select
                      v-model="form.province"
                      :options="provinces"
                      option-label="label"
                      option-value="value"
                      placeholder="Select province"
                      size="small"
                      show-clear
                      class="w-full"
                    />
                  </div>
                  <div>
                    <label
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      Postal Code
                    </label>
                    <InputText
                      v-model="form.postal_code"
                      placeholder="M5V 3A8"
                      size="small"
                      class="w-full tabular-nums"
                    />
                  </div>
                </div>
              </div>

              <!-- Organization -->
              <div>
                <h3
                  class="m-0 mb-4 border-b border-surface-100 pb-2 text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                >
                  Organization
                </h3>
                <div class="grid grid-cols-1 gap-4 md:grid-cols-2">
                  <div>
                    <label
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      Brokerage
                    </label>
                    <Select
                      v-model="form.brokerage_id"
                      :options="brokerages"
                      option-label="name"
                      option-value="id"
                      placeholder="Select brokerage"
                      size="small"
                      show-clear
                      class="w-full"
                      @change="form.branch_id = null"
                    />
                  </div>
                  <div>
                    <label
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      Branch
                    </label>
                    <Select
                      v-model="form.branch_id"
                      :options="selectedBrokerageBranches"
                      option-label="name"
                      option-value="id"
                      placeholder="Select branch"
                      size="small"
                      show-clear
                      :disabled="!form.brokerage_id"
                      class="w-full"
                    />
                  </div>
                  <div>
                    <label
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      User Level
                    </label>
                    <Select
                      v-model="form.user_level"
                      :options="userLevels"
                      option-label="label"
                      option-value="value"
                      size="small"
                      class="w-full"
                    />
                  </div>
                  <div>
                    <label
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      Department
                    </label>
                    <InputText
                      v-model="form.department"
                      placeholder="e.g. Personal Lines"
                      size="small"
                      class="w-full"
                    />
                  </div>
                </div>
              </div>

              <!-- Employment -->
              <div>
                <h3
                  class="m-0 mb-4 border-b border-surface-100 pb-2 text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                >
                  Employment
                </h3>
                <div class="grid grid-cols-1 gap-4 md:grid-cols-3">
                  <div>
                    <label
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      Employee Number
                    </label>
                    <InputText
                      v-model="form.employee_number"
                      placeholder="EMP-001"
                      size="small"
                      class="w-full tabular-nums"
                    />
                  </div>
                  <div>
                    <label
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      Employment Type
                    </label>
                    <Select
                      v-model="form.employment_type"
                      :options="employmentTypes"
                      option-label="label"
                      option-value="value"
                      size="small"
                      class="w-full"
                    />
                  </div>
                  <div>
                    <label
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      Hire Date
                    </label>
                    <InputText v-model="form.hire_date" type="date" size="small" class="w-full" />
                  </div>
                </div>
              </div>

              <!-- Licensing -->
              <div>
                <h3
                  class="m-0 mb-4 border-b border-surface-100 pb-2 text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                >
                  Licensing
                </h3>
                <div class="grid grid-cols-1 gap-4 md:grid-cols-3">
                  <div>
                    <label
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      License Number
                    </label>
                    <InputText
                      v-model="form.license_number"
                      placeholder="License #"
                      size="small"
                      class="w-full tabular-nums"
                    />
                  </div>
                  <div>
                    <label
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      Province
                    </label>
                    <Select
                      v-model="form.license_province"
                      :options="provinces"
                      option-label="label"
                      option-value="value"
                      placeholder="Province"
                      size="small"
                      show-clear
                      class="w-full"
                    />
                  </div>
                  <div>
                    <label
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      Expiry Date
                    </label>
                    <InputText
                      v-model="form.license_expiry"
                      type="date"
                      size="small"
                      class="w-full"
                    />
                  </div>
                </div>
              </div>

              <!-- Roles & Access Controls -->
              <div>
                <h3
                  class="m-0 mb-4 border-b border-surface-100 pb-2 text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                >
                  Roles &amp; Access Controls
                </h3>
                <Message
                  :severity="effectiveScopePreview.severity"
                  :closable="false"
                  class="mb-4 text-xs"
                >
                  {{ effectiveScopePreview.text }}
                </Message>
                <div class="grid grid-cols-1 gap-4 md:grid-cols-2">
                  <div>
                    <label
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      Roles
                    </label>
                    <MultiSelect
                      v-model="form.role_ids"
                      :options="roles"
                      option-label="name"
                      option-value="id"
                      placeholder="Select roles"
                      display="chip"
                      size="small"
                      class="w-full"
                    />
                  </div>
                  <div>
                    <label
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      Additional Accessible Branches
                    </label>
                    <MultiSelect
                      v-model="form.accessible_branch_ids"
                      :options="branches"
                      option-label="name"
                      option-value="id"
                      placeholder="Optional multi-branch visibility"
                      display="chip"
                      size="small"
                      filter
                      class="w-full"
                    />
                  </div>
                  <div class="flex flex-col justify-center gap-3">
                    <div class="flex items-center gap-2">
                      <Checkbox v-model="form.can_view_all_clients" binary input-id="chk-view-all" />
                      <label for="chk-view-all" class="cursor-pointer text-sm text-surface-700"
                        >Can View All Clients (Unrestricted)</label
                      >
                    </div>
                    <div class="flex items-center gap-2">
                      <Checkbox
                        v-model="form.can_manage_branches"
                        binary
                        input-id="chk-manage-branches"
                      />
                      <label for="chk-manage-branches" class="cursor-pointer text-sm text-surface-700"
                        >Can Manage Branches</label
                      >
                    </div>
                  </div>
                  <div class="flex flex-col justify-center gap-3">
                    <div class="flex items-center gap-2">
                      <Checkbox v-model="form.is_admin" binary input-id="chk-admin" />
                      <label for="chk-admin" class="cursor-pointer text-sm text-surface-700"
                        >Admin User</label
                      >
                    </div>
                    <div class="flex items-center gap-2">
                      <Checkbox v-model="form.active" binary input-id="chk-active" />
                      <label for="chk-active" class="cursor-pointer text-sm text-surface-700"
                        >Active</label
                      >
                    </div>
                  </div>
                </div>
              </div>
            </div>

            <!-- Actions -->
            <div
              class="flex justify-end gap-2 border-t border-surface-200 bg-surface-50 px-4 py-3"
            >
              <Button
                label="Cancel"
                severity="secondary"
                outlined
                size="small"
                @click="router.push(backRoute)"
              />
              <Button
                :label="isEditMode ? 'Update User' : 'Create User'"
                icon="pi pi-save"
                size="small"
                :loading="loading"
                :disabled="!formValid"
                @click="saveUser"
              />
            </div>
          </section>
        </TabPanel>

        <!-- ── Commission Agreements Tab (edit mode only) ───────────────────── -->
        <TabPanel v-if="isEditMode" value="agreements">
          <section class="im-panel mt-2 overflow-hidden">
            <div class="im-panel-header">
              <div class="min-w-0">
                <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
                  Commission Agreements
                </h3>
              </div>
              <Button
                label="Add Agreement"
                icon="pi pi-plus"
                size="small"
                :disabled="!form.branch_id"
                @click="openAddAgreement"
              />
            </div>

            <div v-if="!form.branch_id" class="border-b border-surface-100 px-4 py-3">
              <Message severity="info" :closable="false" class="text-xs">
                This user is not assigned to a branch. Assign them on the Profile tab first.
              </Message>
            </div>

            <DataTable
              :value="agreements"
              :loading="loadingAgreements"
              size="small"
              striped-rows
              class="w-full"
            >
              <template #empty>
                <div class="py-6 text-center text-sm text-surface-400">
                  No commission agreements yet
                </div>
              </template>

              <Column header="Type" class="w-24">
                <template #body="{ data }">
                  <Tag
                    :value="data.transaction_type"
                    :severity="data.transaction_type === 'NBS' ? 'info' : 'secondary'"
                  />
                </template>
              </Column>

              <Column header="User %" class="w-24 text-right">
                <template #body="{ data }">
                  <span class="text-sm font-semibold tabular-nums text-surface-900">{{
                    formatPct(data.user_percentage)
                  }}</span>
                </template>
              </Column>

              <Column header="Branch" class="min-w-36">
                <template #body="{ data }">
                  <span class="text-sm text-surface-700">{{ data.branch_name || "—" }}</span>
                </template>
              </Column>

              <Column header="Effective" class="w-32">
                <template #body="{ data }">
                  <span class="text-sm tabular-nums text-surface-700">{{
                    formatDate(data.effective_date)
                  }}</span>
                </template>
              </Column>

              <Column header="End Date" class="w-32">
                <template #body="{ data }">
                  <span class="text-sm tabular-nums text-surface-500">{{
                    data.end_date ? formatDate(data.end_date) : "—"
                  }}</span>
                </template>
              </Column>

              <Column header="Status" class="w-24">
                <template #body="{ data }">
                  <Tag
                    :value="data.is_active ? 'Active' : 'Inactive'"
                    :severity="data.is_active ? 'success' : 'danger'"
                  />
                </template>
              </Column>

              <Column header="Chargeback" class="w-28">
                <template #body="{ data }">
                  <Tag
                    :value="data.allow_chargeback ? 'Allowed' : 'No'"
                    :severity="data.allow_chargeback ? 'success' : 'warn'"
                  />
                </template>
              </Column>

              <Column header="Notes" class="min-w-32">
                <template #body="{ data }">
                  <span class="text-sm text-surface-500">{{ data.notes || "—" }}</span>
                </template>
              </Column>

              <Column header="" class="w-20">
                <template #body="{ data }">
                  <div class="flex items-center justify-end gap-1">
                    <Button
                      icon="pi pi-pencil"
                      severity="secondary"
                      text
                      size="small"
                      aria-label="Edit user agreement"
                      v-tooltip.top="'Edit'"
                      @click="openEditAgreement(data)"
                    />
                    <Button
                      icon="pi pi-ban"
                      severity="danger"
                      text
                      size="small"
                      aria-label="Deactivate user agreement"
                      v-tooltip.top="'Deactivate'"
                      :disabled="!data.is_active"
                      :loading="deactivatingAgr === data.id"
                      @click="deactivateAgreement(data)"
                    />
                  </div>
                </template>
              </Column>
            </DataTable>
          </section>
        </TabPanel>

        <!-- ── Security Tab ────────────────────────────────────────────────── -->
        <TabPanel v-if="isEditMode" value="security">
          <div class="mt-2 grid grid-cols-1 gap-4 lg:grid-cols-2">
            <section class="im-panel overflow-hidden">
              <div class="im-panel-header">
                <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
                  Reset Password
                </h3>
              </div>
              <div class="p-4">
                <p class="m-0 mb-4 text-xs text-surface-500">
                  Set a new password for <strong class="text-surface-900">{{ form.email }}</strong
                  >. Existing sessions will be signed out immediately.
                </p>

                <div class="flex flex-col gap-4">
                  <div>
                    <label
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      New Password <span class="text-red-600">*</span>
                    </label>
                    <InputText
                      v-model="securityForm.newPassword"
                      type="password"
                      placeholder="Min. 12 chars (upper, lower, number)"
                      size="small"
                      class="w-full"
                    />
                  </div>
                  <div>
                    <label
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      Confirm New Password <span class="text-red-600">*</span>
                    </label>
                    <InputText
                      v-model="securityForm.confirmPassword"
                      type="password"
                      placeholder="Repeat new password"
                      size="small"
                      class="w-full"
                      :class="securityForm.confirmPassword && !passwordsMatch ? 'p-invalid' : ''"
                    />
                    <small
                      v-if="securityForm.confirmPassword && !passwordsMatch"
                      class="mt-1 text-xs text-red-600"
                    >
                      Passwords do not match
                    </small>
                  </div>
                  <div class="pt-1">
                    <Button
                      label="Update Password"
                      icon="pi pi-lock"
                      size="small"
                      :loading="savingPassword"
                      :disabled="!securityForm.newPassword || !passwordsMatch"
                      @click="resetPasswordAdmin"
                    />
                  </div>
                </div>
              </div>
            </section>

            <section class="im-panel overflow-hidden">
              <div class="im-panel-header">
                <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
                  Active Sessions &amp; Linked Accounts
                </h3>
                <Button
                  label="Revoke All Sessions"
                  icon="pi pi-sign-out"
                  severity="danger"
                  outlined
                  size="small"
                  :disabled="userSessions.length === 0"
                  :loading="revokingSessions"
                  @click="revokeAllUserSessions"
                />
              </div>

              <div class="border-b border-surface-100 px-4 py-3">
                <div class="flex flex-wrap gap-2">
                  <Tag
                    :value="
                      linkedStatus.google_linked
                        ? `Google SSO: ${linkedStatus.google_login_email || 'Linked'}`
                        : 'Google SSO: Not linked'
                    "
                    :severity="linkedStatus.google_linked ? 'success' : 'secondary'"
                    icon="pi pi-google"
                  />
                </div>
              </div>

              <DataTable
                :value="userSessions"
                :loading="loadingSessions"
                size="small"
                striped-rows
                class="w-full"
              >
                <template #empty>
                  <div class="py-6 text-center text-sm text-surface-400">
                    No active refresh sessions
                  </div>
                </template>
                <Column header="Device &amp; Session">
                  <template #body="{ data }">
                    <div class="flex items-start gap-2">
                      <i
                        :class="sessionDeviceIcon(data.device_label)"
                        class="mt-0.5 text-sm text-surface-500"
                      />
                      <div>
                        <div class="text-xs font-semibold text-surface-900">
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
                    <span class="text-xs tabular-nums">{{
                      fmtDateTime(data.last_seen_at || data.issued_at)
                    }}</span>
                  </template>
                </Column>
                <Column header="Issued">
                  <template #body="{ data }">
                    <span class="text-xs tabular-nums">{{ fmtDateTime(data.issued_at) }}</span>
                  </template>
                </Column>
                <Column header="Expires">
                  <template #body="{ data }">
                    <span class="text-xs tabular-nums">{{ fmtDateTime(data.expires_at) }}</span>
                  </template>
                </Column>
              </DataTable>
            </section>
          </div>
        </TabPanel>
      </TabPanels>
    </Tabs>
  </div>

  <!-- ── Agreement Dialog ───────────────────────────────────────────────────── -->
  <Dialog
    v-model:visible="agrDialog"
    modal
    :header="editingAgr ? 'Edit Commission Agreement' : 'Add Commission Agreement'"
    :style="{ width: '480px', maxWidth: '95vw' }"
  >
    <div class="flex flex-col gap-4">
      <div>
        <label class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Transaction Type <span class="text-red-600">*</span>
        </label>
        <SelectButton
          v-model="agrForm.transaction_type"
          :options="['NBS', 'RWL']"
          size="small"
          :disabled="!!editingAgr"
        />
      </div>
      <div>
        <label class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          User Percentage (0–100) <span class="text-red-600">*</span>
        </label>
        <InputNumber
          v-model="agrForm.user_percentage"
          :min="0"
          :max="100"
          :min-fraction-digits="2"
          :max-fraction-digits="2"
          suffix="%"
          size="small"
          class="w-full"
        />
      </div>
      <div>
        <label class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Effective Date <span class="text-red-600">*</span>
        </label>
        <InputText v-model="agrForm.effective_date" type="date" size="small" class="w-full" />
      </div>
      <div>
        <label class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          End Date <span class="ml-1 text-xs font-normal normal-case text-surface-400">(optional)</span>
        </label>
        <InputText v-model="agrForm.end_date" type="date" size="small" class="w-full" />
      </div>
      <div>
        <label class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Notes
        </label>
        <Textarea v-model="agrForm.notes" rows="2" class="w-full" />
      </div>
      <div class="flex items-center gap-2">
        <Checkbox v-model="agrForm.allow_chargeback" binary input-id="agr-chargeback" />
        <label for="agr-chargeback" class="cursor-pointer text-sm text-surface-700">
          Allow chargeback
        </label>
      </div>
      <div v-if="!editingAgr" class="flex items-center gap-2">
        <Checkbox v-model="agrForm.auto_close_previous" binary input-id="agr-auto-close" />
        <label for="agr-auto-close" class="cursor-pointer text-sm text-surface-700">
          Auto-close previous open-ended agreement on the day before this effective date
        </label>
      </div>
    </div>

    <template #footer>
      <Button
        label="Cancel"
        severity="secondary"
        outlined
        size="small"
        @click="agrDialog = false"
      />
      <Button
        label="Save"
        icon="pi pi-check"
        size="small"
        :loading="savingAgr"
        @click="saveAgreement"
      />
    </template>
  </Dialog>
</template>
