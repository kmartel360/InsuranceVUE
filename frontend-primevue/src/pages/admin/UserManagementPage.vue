<script setup lang="ts">
import { ref, onMounted } from "vue";
import { useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";

// ── PrimeVue component imports (required — not auto-registered) ───────────────
import Button from "primevue/button";
import Card from "primevue/card";
import Column from "primevue/column";
import DataTable from "primevue/datatable";
import Dialog from "primevue/dialog";
import IconField from "primevue/iconfield";
import InputIcon from "primevue/inputicon";
import InputText from "primevue/inputtext";
import Message from "primevue/message";
import Paginator from "primevue/paginator";
import Select from "primevue/select";
import Tag from "primevue/tag";
import Toast from "primevue/toast";

import userManagementApi from "@/services/userManagementApi";
import { brokeragesApi, branchesApi } from "@/services/organizationsApi";
import { fmtDateShort } from "@/utils/datetime";

const router = useRouter();
const toast = useToast();

// ─── State ────────────────────────────────────────────────────────────────────

const users = ref<any[]>([]);
const roles = ref<any[]>([]);
const brokerages = ref<any[]>([]);
const loading = ref(false);

const searchQuery = ref("");
const activeFilter = ref<string>("");
const roleFilter = ref("");
const brokerageFilter = ref<number | null>(null);

const page = ref(1);
const perPage = ref(25);
const totalUsers = ref(0);
const totalPages = ref(1);

// Password reset dialog
const passwordDialog = ref(false);
const passwordForm = ref({
  userId: null as number | null,
  userEmail: "",
  newPassword: "",
  confirmPassword: "",
});
const passwordSaving = ref(false);

// Deactivate confirm
const deleteDialog = ref(false);
const deleteTarget = ref<any>(null);

// ─── Helpers ──────────────────────────────────────────────────────────────────

const getUserFullName = (user: any) => {
  const pi = user.personal_info;
  const first = user.first_name || pi?.first_name || "";
  const last = user.last_name || pi?.last_name || "";
  return `${first} ${last}`.trim() || user.username || user.email;
};

const getBranchName = (branchId: any, branches: any[]) => {
  return branches.find((b) => b.id === branchId)?.name || "";
};

const getBrokerageName = (brokerageId: any) => {
  return brokerages.value.find((b) => b.id === brokerageId)?.name || "";
};

const formatDate = fmtDateShort;

// ─── Data loading ─────────────────────────────────────────────────────────────

const branches = ref<any[]>([]);

const loadUsers = async () => {
  loading.value = true;
  try {
    const params: Record<string, any> = { page: page.value, per_page: perPage.value };
    if (searchQuery.value) params.search = searchQuery.value;
    if (activeFilter.value !== "") params.active = activeFilter.value;
    if (roleFilter.value) params.role = roleFilter.value;
    if (brokerageFilter.value) params.brokerage_id = brokerageFilter.value;

    const response = await userManagementApi.getUsers(params);
    users.value = response.data ?? [];
    totalUsers.value = response.total ?? 0;
    totalPages.value = response.total_pages ?? 1;
  } catch (err) {
    console.error("Error loading users:", err);
    toast.add({ severity: "error", summary: "Error", detail: "Failed to load users.", life: 4000 });
  } finally {
    loading.value = false;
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

// ─── Actions ──────────────────────────────────────────────────────────────────

const openPasswordDialog = (user: any) => {
  passwordForm.value = {
    userId: user.id,
    userEmail: user.email,
    newPassword: "",
    confirmPassword: "",
  };
  passwordDialog.value = true;
};

const resetPassword = async () => {
  if (!passwordForm.value.newPassword) {
    toast.add({
      severity: "warn",
      summary: "Validation",
      detail: "New password is required.",
      life: 3000,
    });
    return;
  }
  if (passwordForm.value.newPassword !== passwordForm.value.confirmPassword) {
    toast.add({
      severity: "warn",
      summary: "Validation",
      detail: "Passwords do not match.",
      life: 3000,
    });
    return;
  }
  const pw = passwordForm.value.newPassword;
  if (pw.length < 12 || !/[A-Z]/.test(pw) || !/[a-z]/.test(pw) || !/[0-9]/.test(pw)) {
    toast.add({
      severity: "warn",
      summary: "Validation",
      detail: "Password must be at least 12 characters with uppercase, lowercase, and a number.",
      life: 4000,
    });
    return;
  }
  passwordSaving.value = true;
  try {
    await userManagementApi.resetPassword(
      passwordForm.value.userId!,
      passwordForm.value.newPassword,
    );
    toast.add({
      severity: "success",
      summary: "Done",
      detail: "Password reset successfully.",
      life: 3000,
    });
    passwordDialog.value = false;
  } catch (err: any) {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: err.response?.data?.error ?? "Failed to reset password.",
      life: 4000,
    });
  } finally {
    passwordSaving.value = false;
  }
};

const openDeleteDialog = (user: any) => {
  deleteTarget.value = user;
  deleteDialog.value = true;
};

const deactivateUser = async () => {
  if (!deleteTarget.value) return;
  loading.value = true;
  try {
    await userManagementApi.deleteUser(deleteTarget.value.id);
    toast.add({ severity: "success", summary: "Done", detail: "User deactivated.", life: 3000 });
    deleteDialog.value = false;
    deleteTarget.value = null;
    await loadUsers();
  } catch (err: any) {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: err.response?.data?.error ?? "Failed to deactivate user.",
      life: 4000,
    });
  } finally {
    loading.value = false;
  }
};

onMounted(async () => {
  await Promise.all([loadUsers(), loadSupporting()]);
});
</script>

<template>
  <Toast />
  <div>
    <!-- ── Page Header ──────────────────────────────────────────────────────── -->
    <div class="flex items-start justify-between gap-4 mb-6">
      <div>
        <h2 class="text-xl font-semibold text-surface-900 m-0">User Management</h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">
          Create and manage system users, roles, and permissions
        </p>
      </div>
      <div class="flex items-center gap-2">
        <Button
          label="Access Control & IAM"
          icon="pi pi-shield"
          severity="secondary"
          outlined
          @click="router.push('/admin/iam')"
        />
        <Button label="Create User" icon="pi pi-plus" @click="router.push('/admin/users/new')" />
      </div>
    </div>

    <!-- ── Filters ──────────────────────────────────────────────────────────── -->
    <Card class="mb-4">
      <template #content>
        <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
          <IconField class="lg:col-span-2">
            <InputIcon class="pi pi-search" />
            <InputText
              v-model="searchQuery"
              placeholder="Search name, email, username..."
              class="w-full"
              @input="
                page = 1;
                loadUsers();
              "
            />
          </IconField>

          <Select
            v-model="activeFilter"
            :options="[
              { label: 'All Status', value: '' },
              { label: 'Active', value: 'true' },
              { label: 'Inactive', value: 'false' },
            ]"
            option-label="label"
            option-value="value"
            placeholder="Status"
            class="w-full"
            @change="
              page = 1;
              loadUsers();
            "
          />

          <Select
            v-model="roleFilter"
            :options="[
              { label: 'All Roles', value: '' },
              ...roles.map((r) => ({ label: r.name, value: r.name })),
            ]"
            option-label="label"
            option-value="value"
            placeholder="Role"
            class="w-full"
            @change="
              page = 1;
              loadUsers();
            "
          />

          <Select
            v-model="brokerageFilter"
            :options="brokerages"
            option-label="name"
            option-value="id"
            placeholder="Brokerage"
            show-clear
            class="w-full"
            @change="
              page = 1;
              loadUsers();
            "
          />
        </div>
      </template>
    </Card>

    <!-- ── Table ────────────────────────────────────────────────────────────── -->
    <Card>
      <template #content>
        <DataTable :value="users" :loading="loading" size="small" striped-rows class="w-full">
          <template #empty>
            <div class="text-center py-8 text-surface-400">
              <i class="pi pi-users text-4xl mb-3 block opacity-40" />
              <p class="text-sm m-0">No users found</p>
            </div>
          </template>

          <!-- Name / Email -->
          <Column header="Name / Email" class="min-w-48">
            <template #body="{ data }">
              <p class="text-sm font-semibold text-surface-900 m-0">{{ getUserFullName(data) }}</p>
              <p class="text-xs text-surface-500 m-0 mt-0.5">{{ data.email }}</p>
            </template>
          </Column>

          <!-- Employee # -->
          <Column header="Employee #" class="w-32">
            <template #body="{ data }">
              <Tag v-if="data.employee_number" :value="data.employee_number" severity="secondary" />
              <span v-else class="text-surface-300">—</span>
            </template>
          </Column>

          <!-- Branch -->
          <Column header="Branch" class="min-w-40">
            <template #body="{ data }">
              <template v-if="data.branch_id">
                <p class="text-sm text-surface-700 m-0">
                  {{ getBranchName(data.branch_id, branches) }}
                </p>
                <p class="text-xs text-surface-500 m-0 mt-0.5">
                  {{ getBrokerageName(data.brokerage_id) }}
                </p>
              </template>
              <span v-else class="text-surface-300">Not assigned</span>
            </template>
          </Column>

          <!-- Roles / Level -->
          <Column header="Role / Level" class="min-w-36">
            <template #body="{ data }">
              <div class="flex flex-wrap gap-1 mb-1">
                <Tag v-for="role in data.roles" :key="role.id" :value="role.name" severity="info" />
              </div>
              <p v-if="data.user_level" class="text-xs text-surface-500 m-0">
                {{ data.user_level.replace("_", " ").toUpperCase() }}
              </p>
            </template>
          </Column>

          <!-- License -->
          <Column header="License" class="min-w-36">
            <template #body="{ data }">
              <template v-if="data.license_number">
                <p class="text-sm text-surface-700 m-0">{{ data.license_number }}</p>
                <p class="text-xs text-surface-500 m-0 mt-0.5">
                  {{ data.license_province }} · Exp: {{ formatDate(data.license_expiry) }}
                </p>
              </template>
              <span v-else class="text-surface-300">—</span>
            </template>
          </Column>

          <!-- Status -->
          <Column header="Status" class="w-24">
            <template #body="{ data }">
              <Tag
                :value="data.active ? 'Active' : 'Inactive'"
                :severity="data.active ? 'success' : 'danger'"
              />
            </template>
          </Column>

          <!-- Actions -->
          <Column header="" class="w-28">
            <template #body="{ data }">
              <div class="flex items-center gap-1 justify-end">
                <Button
                  icon="pi pi-pencil"
                  severity="secondary"
                  text
                  rounded
                  size="small"
                  v-tooltip.top="'Edit'"
                  @click="router.push(`/admin/users/${data.id}/edit`)"
                />
                <Button
                  icon="pi pi-key"
                  severity="secondary"
                  text
                  rounded
                  size="small"
                  v-tooltip.top="'Reset Password'"
                  @click="openPasswordDialog(data)"
                />
                <Button
                  icon="pi pi-ban"
                  severity="danger"
                  text
                  rounded
                  size="small"
                  v-tooltip.top="'Deactivate'"
                  @click="openDeleteDialog(data)"
                />
              </div>
            </template>
          </Column>
        </DataTable>

        <!-- Pagination -->
        <div class="flex items-center justify-between mt-4 pt-3 border-t border-surface-100">
          <div class="flex items-center gap-2">
            <span class="text-sm text-surface-500">Rows per page:</span>
            <Select
              v-model="perPage"
              :options="[10, 25, 50, 100]"
              class="w-24"
              @change="
                page = 1;
                loadUsers();
              "
            />
          </div>
          <Paginator
            v-if="totalPages > 1"
            :rows="perPage"
            :total-records="totalUsers"
            :first="(page - 1) * perPage"
            @page="
              (e) => {
                page = e.page + 1;
                loadUsers();
              }
            "
            :rows-per-page-options="[]"
          />
          <span class="text-sm text-surface-500">
            Showing {{ users.length }} of {{ totalUsers }}
          </span>
        </div>
      </template>
    </Card>
  </div>

  <!-- ── Password Reset Dialog ──────────────────────────────────────────────── -->
  <Dialog
    v-model:visible="passwordDialog"
    modal
    header="Reset Password"
    :style="{ width: '480px' }"
  >
    <p class="text-sm text-surface-700 mb-4">
      Resetting password for <strong>{{ passwordForm.userEmail }}</strong>
    </p>
    <div class="flex flex-col gap-3">
      <div>
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
          New Password <span class="text-red-500">*</span>
        </label>
        <InputText
          v-model="passwordForm.newPassword"
          type="password"
          placeholder="Min. 12 chars (upper, lower, number)"
          class="w-full"
        />
      </div>
      <div>
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
          Confirm Password <span class="text-red-500">*</span>
        </label>
        <InputText
          v-model="passwordForm.confirmPassword"
          type="password"
          placeholder="Repeat password"
          class="w-full"
          :class="
            passwordForm.confirmPassword &&
            passwordForm.newPassword !== passwordForm.confirmPassword
              ? 'p-invalid'
              : ''
          "
        />
        <small
          v-if="
            passwordForm.confirmPassword &&
            passwordForm.newPassword !== passwordForm.confirmPassword
          "
          class="text-red-500 text-xs mt-1"
        >
          Passwords do not match
        </small>
      </div>
    </div>

    <template #footer>
      <Button label="Cancel" severity="secondary" outlined @click="passwordDialog = false" />
      <Button
        label="Reset Password"
        icon="pi pi-check"
        :loading="passwordSaving"
        @click="resetPassword"
      />
    </template>
  </Dialog>

  <!-- ── Deactivate Confirm Dialog ──────────────────────────────────────────── -->
  <Dialog v-model:visible="deleteDialog" modal header="Deactivate User" :style="{ width: '420px' }">
    <p class="text-sm text-surface-700 mb-3">Are you sure you want to deactivate this user?</p>
    <div class="bg-surface-50 rounded-lg p-3 text-sm mb-3">
      <p class="m-0">
        <span class="text-surface-500">Email:</span>
        <span class="font-semibold">{{ deleteTarget?.email }}</span>
      </p>
      <p class="m-0 mt-1">
        <span class="text-surface-500">Username:</span>
        <span class="font-semibold">{{ deleteTarget?.username || "N/A" }}</span>
      </p>
    </div>
    <Message severity="warn" :closable="false" class="text-sm">
      The user will be set to inactive and will no longer be able to log in.
    </Message>

    <template #footer>
      <Button label="Cancel" severity="secondary" outlined @click="deleteDialog = false" />
      <Button
        label="Deactivate"
        icon="pi pi-ban"
        severity="danger"
        :loading="loading"
        @click="deactivateUser"
      />
    </template>
  </Dialog>
</template>
