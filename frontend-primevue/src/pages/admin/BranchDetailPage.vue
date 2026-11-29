<template>
  <div class="space-y-4">
    <!-- Loading -->
    <div v-if="loading" class="flex items-center justify-center py-20">
      <ProgressSpinner style="width: 40px; height: 40px" />
    </div>

    <template v-else-if="branch">
      <!-- Page header -->
      <header class="flex flex-wrap items-center justify-between gap-3">
        <div class="flex min-w-0 items-center gap-2.5">
          <Button
            icon="pi pi-arrow-left"
            severity="secondary"
            outlined
            size="small"
            aria-label="Back to branches"
            @click="router.push('/admin/branches')"
          />
          <div class="min-w-0">
            <div class="flex flex-wrap items-center gap-2">
              <h2 class="m-0 truncate text-xl font-semibold tracking-tight text-surface-900">
                {{ branch.name }}
              </h2>
              <span
                class="inline-flex items-center gap-1.5 rounded-[2px] border px-1.5 py-0.5 text-[11px] font-semibold"
                :class="
                  branch.is_active
                    ? 'border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-800/70 dark:bg-emerald-950/35 dark:text-emerald-300'
                    : 'border-surface-200 bg-surface-100 text-surface-600'
                "
              >
                <span
                  class="h-1.5 w-1.5 shrink-0"
                  :class="branch.is_active ? 'bg-emerald-600' : 'bg-surface-400'"
                />
                {{ branch.is_active ? "Active" : "Inactive" }}
              </span>
            </div>
            <p class="m-0 mt-0.5 text-sm text-surface-500">
              {{ brokerage?.name || "Branch detail" }}
              <span v-if="branch.office_code" class="tabular-nums text-surface-400">
                · {{ branch.office_code }}
              </span>
            </p>
          </div>
        </div>
        <div class="flex items-center gap-2">
          <Button label="Edit Branch" icon="pi pi-pencil" size="small" @click="openEditDialog" />
          <Button
            label="Delete Branch"
            icon="pi pi-trash"
            severity="danger"
            outlined
            size="small"
            @click="deleteDialog = true"
          />
        </div>
      </header>

      <!-- Joined Hairline KPI Strip -->
      <section
        class="grid grid-cols-2 gap-px overflow-hidden rounded-[2px] border border-surface-200 bg-surface-200 md:grid-cols-4"
      >
        <div class="bg-surface-0 px-4 py-3">
          <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Total Users
          </div>
          <div class="mt-1 text-2xl font-bold tabular-nums tracking-tight text-surface-900">
            {{ stats?.total_users ?? 0 }}
          </div>
        </div>
        <div class="bg-surface-0 px-4 py-3">
          <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Active Users
          </div>
          <div class="mt-1 text-2xl font-bold tabular-nums tracking-tight text-emerald-700">
            {{ stats?.active_users ?? 0 }}
          </div>
        </div>
        <div class="bg-surface-0 px-4 py-3">
          <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Policies
          </div>
          <div class="mt-1 text-2xl font-bold tabular-nums tracking-tight text-surface-900">
            {{ stats?.total_policies ?? 0 }}
          </div>
        </div>
        <div class="bg-surface-0 px-4 py-3">
          <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Monthly Premium
          </div>
          <div class="mt-1 text-2xl font-bold tabular-nums tracking-tight text-surface-900">
            ${{ Number(stats?.monthly_premium ?? 0).toLocaleString() }}
          </div>
        </div>
      </section>

      <!-- Brokerage Agreements -->
      <section class="im-panel overflow-hidden">
        <div class="im-panel-header">
          <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Brokerage Agreements
          </h3>
          <Button
            label="Add Agreement"
            icon="pi pi-plus"
            size="small"
            @click="openAddBrokerageAgreement"
          />
        </div>
        <DataTable
          :value="brokerageAgreements"
          class="text-xs"
          size="small"
          :rows="50"
        >
          <template #empty>
            <div class="py-8 text-center text-sm text-surface-500">
              No agreements yet — add NBS and RWL rates above.
            </div>
          </template>
          <Column field="transaction_type" header="Type" style="width: 90px">
            <template #body="{ data }">
              <Tag
                :value="data.transaction_type"
                :severity="data.transaction_type === 'NBS' ? undefined : 'secondary'"
              />
            </template>
          </Column>
          <Column field="brokerage_percentage" header="Brokerage %" style="text-align: right">
            <template #body="{ data }">
              <span class="font-semibold tabular-nums text-surface-900">{{
                formatPct(data.brokerage_percentage)
              }}</span>
            </template>
          </Column>
          <Column field="branch_percentage" header="Branch %" style="text-align: right">
            <template #body="{ data }">
              <span class="tabular-nums text-surface-700">{{
                formatPct(data.branch_percentage)
              }}</span>
            </template>
          </Column>
          <Column field="effective_date" header="Effective">
            <template #body="{ data }">
              <span class="tabular-nums text-surface-700">{{ data.effective_date }}</span>
            </template>
          </Column>
          <Column field="end_date" header="End Date">
            <template #body="{ data }">
              <span class="tabular-nums text-surface-500">{{ data.end_date || "—" }}</span>
            </template>
          </Column>
          <Column field="is_active" header="Status" style="text-align: center">
            <template #body="{ data }">
              <Tag
                :value="data.is_active ? 'Active' : 'Inactive'"
                :severity="data.is_active ? 'success' : 'secondary'"
              />
            </template>
          </Column>
          <Column field="notes" header="Notes">
            <template #body="{ data }">
              <span class="text-surface-500">{{ data.notes || "—" }}</span>
            </template>
          </Column>
          <Column header="" style="width: 80px; text-align: center">
            <template #body="{ data }">
              <div class="flex items-center justify-center gap-1">
                <Button
                  icon="pi pi-pencil"
                  text
                  size="small"
                  aria-label="Edit brokerage agreement"
                  v-tooltip="'Edit'"
                  @click="openEditBrokerageAgreement(data)"
                />
                <Button
                  icon="pi pi-ban"
                  text
                  size="small"
                  severity="danger"
                  aria-label="Deactivate brokerage agreement"
                  v-tooltip="'Deactivate'"
                  :disabled="!data.is_active"
                  @click="deactivateBrokerageAgreement(data)"
                />
              </div>
            </template>
          </Column>
        </DataTable>
      </section>

      <!-- Assigned Users -->
      <section class="im-panel overflow-hidden">
        <div class="im-panel-header">
          <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Assigned Users
          </h3>
          <Button
            label="Assign User"
            icon="pi pi-user-plus"
            size="small"
            @click="openAssignDialog"
          />
        </div>
        <div v-if="users.length" class="divide-y divide-surface-100">
          <div
            v-for="u in users"
            :key="u.id"
            class="flex cursor-pointer items-center justify-between px-4 py-2.5 transition-colors hover:bg-surface-50"
            @click="
              router.push({
                path: `/admin/users/${u.id}/edit`,
                query: { back: 'branch', branchId: String(branchId) },
              })
            "
          >
            <div class="flex min-w-0 items-center gap-3">
              <div
                class="flex h-8 w-8 shrink-0 items-center justify-center rounded-[2px] border border-surface-200 bg-surface-50 text-xs font-semibold text-surface-700"
              >
                {{ (userName(u)[0] ?? "?").toUpperCase() }}
              </div>
              <div class="min-w-0">
                <div class="flex flex-wrap items-center gap-2 text-sm font-semibold text-surface-900">
                  <span class="truncate">{{ userName(u) }}</span>
                  <Tag :value="u.role" size="small" :severity="roleTagSeverity(u.role)" />
                  <Tag v-if="!u.is_active" value="Inactive" size="small" severity="danger" />
                </div>
                <div class="truncate text-xs text-surface-500">{{ u.email }}</div>
              </div>
            </div>
            <Button
              icon="pi pi-user-minus"
              text
              size="small"
              severity="danger"
              aria-label="Remove user from branch"
              v-tooltip="'Remove from branch'"
              @click.stop="removeUser(u)"
            />
          </div>
        </div>
        <div v-else class="px-4 py-8 text-center text-sm text-surface-500">
          No users assigned to this branch.
        </div>
      </section>
    </template>

    <!-- Edit Branch Dialog -->
    <Dialog
      v-model:visible="editDialog"
      header="Edit Branch"
      modal
      :style="{ width: '600px', maxWidth: '95vw' }"
      persistent
    >
      <div class="grid grid-cols-2 gap-4">
        <div class="flex flex-col gap-1">
          <label class="text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >Branch Name</label
          >
          <InputText v-model="editForm.name" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >Office Code</label
          >
          <InputText v-model="editForm.office_code" />
        </div>
        <div class="col-span-2 flex flex-col gap-1">
          <label class="text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >Address Line 1</label
          >
          <InputText v-model="editForm.address1" />
        </div>
        <div class="col-span-2 flex flex-col gap-1">
          <label class="text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >Address Line 2</label
          >
          <InputText v-model="editForm.address2" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >City</label
          >
          <InputText v-model="editForm.city" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >Province</label
          >
          <Select
            v-model="editForm.province"
            :options="provinceOptions"
            option-label="label"
            option-value="value"
            placeholder="Select province"
            show-clear
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >Postal Code</label
          >
          <InputText v-model="editForm.postal_code" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >Phone</label
          >
          <InputText v-model="editForm.phone" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >Email</label
          >
          <InputText v-model="editForm.email" type="email" />
        </div>
        <div class="flex items-center gap-3 pt-2">
          <ToggleSwitch v-model="editForm.is_active" input-id="edit_is_active" />
          <label for="edit_is_active" class="text-sm text-surface-700">Active</label>
        </div>
      </div>
      <template #footer>
        <Button label="Cancel" text size="small" @click="editDialog = false" :disabled="saving" />
        <Button label="Save" size="small" :loading="saving" @click="saveBranch" />
      </template>
    </Dialog>

    <!-- Brokerage Agreement Dialog -->
    <Dialog
      v-model:visible="brokerageDialog"
      :header="editingBrokerageAgreement ? 'Edit Brokerage Agreement' : 'Add Brokerage Agreement'"
      modal
      :style="{ width: '480px', maxWidth: '95vw' }"
      persistent
    >
      <div class="space-y-4">
        <div class="flex flex-col gap-1">
          <label class="text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >Transaction Type</label
          >
          <Select
            v-model="brokerageForm.transaction_type"
            :options="['NBS', 'RWL']"
            placeholder="Select type"
          />
          <small class="text-surface-400">END/CHG/CAN inherit the NBS rate</small>
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >Brokerage % (0–100)</label
          >
          <InputText
            v-model="brokerageForm.brokerage_percentage"
            type="number"
            min="0"
            max="100"
            step="0.01"
          />
          <small class="tabular-nums text-surface-400">
            Branch retains
            {{ (100 - (Number(brokerageForm.brokerage_percentage) || 0)).toFixed(2) }}% before user
            agreements
          </small>
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >Effective Date</label
          >
          <InputText v-model="brokerageForm.effective_date" type="date" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >End Date (optional)</label
          >
          <InputText v-model="brokerageForm.end_date" type="date" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >Notes</label
          >
          <Textarea v-model="brokerageForm.notes" rows="2" auto-resize />
        </div>
        <div v-if="!editingBrokerageAgreement" class="flex items-center gap-2 pt-1">
          <Checkbox
            v-model="brokerageForm.auto_close_previous"
            binary
            input-id="brok-auto-close"
          />
          <label for="brok-auto-close" class="cursor-pointer text-xs text-surface-600">
            Auto-close previous open-ended agreement on the day before this effective date
          </label>
        </div>
      </div>
      <template #footer>
        <Button
          label="Cancel"
          text
          size="small"
          @click="brokerageDialog = false"
          :disabled="savingBrokerage"
        />
        <Button
          label="Save"
          size="small"
          :loading="savingBrokerage"
          @click="saveBrokerageAgreement"
        />
      </template>
    </Dialog>

    <!-- Assign User Dialog -->
    <Dialog
      v-model:visible="assignDialog"
      header="Assign User to Branch"
      modal
      :style="{ width: '440px', maxWidth: '95vw' }"
      persistent
    >
      <div class="flex flex-col gap-1">
        <label class="text-[11px] font-semibold uppercase tracking-wider text-surface-500"
          >Select User</label
        >
        <Select
          v-model="selectedUnassignedUserId"
          :options="
            unassignedUsers.map((u) => ({ label: `${u.full_name} (${u.email})`, value: u.id }))
          "
          option-label="label"
          option-value="value"
          placeholder="Select user"
          :empty-message="'No unassigned users available'"
          filter
        />
      </div>
      <template #footer>
        <Button
          label="Cancel"
          text
          size="small"
          @click="assignDialog = false"
          :disabled="assigning"
        />
        <Button
          label="Assign"
          size="small"
          :loading="assigning"
          :disabled="!selectedUnassignedUserId"
          @click="assignUser"
        />
      </template>
    </Dialog>

    <!-- Delete Branch Dialog -->
    <Dialog
      v-model:visible="deleteDialog"
      header="Delete Branch?"
      modal
      :style="{ width: '480px', maxWidth: '95vw' }"
    >
      <p class="m-0 mb-2 text-sm text-surface-700">
        Are you sure you want to delete <strong>{{ branch?.name }}</strong
        >?
      </p>
      <p class="m-0 text-sm text-surface-500">
        This cannot be undone. The branch must have no users, policies, or child branches to be
        deleted.
      </p>
      <template #footer>
        <Button label="Cancel" text size="small" @click="deleteDialog = false" :disabled="deleting" />
        <Button
          label="Delete"
          severity="danger"
          size="small"
          :loading="deleting"
          @click="deleteBranch"
        />
      </template>
    </Dialog>

    <Toast />
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from "vue";
import { useRouter, useRoute } from "vue-router";
import { useToast } from "primevue/usetoast";
import { useConfirm } from "primevue/useconfirm";
import { usePageTab } from "@/composables/usePageTab";
import {
  branchesApi,
  type Branch,
  type Brokerage,
  type BranchUser,
  type BrokerageAgreement,
  type UserAgreement,
  type UnassignedUser,
  type BranchStats,
} from "@/services/organizationsApi";

import Button from "primevue/button";
import Checkbox from "primevue/checkbox";
import Column from "primevue/column";
import DataTable from "primevue/datatable";
import Dialog from "primevue/dialog";
import InputText from "primevue/inputtext";
import ProgressSpinner from "primevue/progressspinner";
import Select from "primevue/select";
import Tag from "primevue/tag";
import Textarea from "primevue/textarea";
import Toast from "primevue/toast";
import ToggleSwitch from "primevue/toggleswitch";

const router = useRouter();
const route = useRoute();
const toast = useToast();
const confirm = useConfirm();
const { setTabTitle } = usePageTab();

// ─── IDs ──────────────────────────────────────────────────────────────────────

const branchId = computed(() => parseInt(route.params.id as string, 10));

// ─── State ────────────────────────────────────────────────────────────────────

const loading = ref(false);
const branch = ref<Branch | null>(null);
const brokerage = ref<Brokerage | null>(null);
const users = ref<BranchUser[]>([]);
const stats = ref<BranchStats | null>(null);
const brokerageAgreements = ref<BrokerageAgreement[]>([]);
const userAgreements = ref<UserAgreement[]>([]);

const provinceOptions = [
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

// Edit branch
const editDialog = ref(false);
const saving = ref(false);
const editForm = ref({
  name: "",
  office_code: "",
  address1: null as string | null,
  address2: null as string | null,
  city: null as string | null,
  province: null as string | null,
  postal_code: null as string | null,
  phone: null as string | null,
  email: null as string | null,
  is_active: true,
});

// Delete branch
const deleteDialog = ref(false);
const deleting = ref(false);

// Brokerage agreement
const brokerageDialog = ref(false);
const editingBrokerageAgreement = ref<BrokerageAgreement | null>(null);
const savingBrokerage = ref(false);
const brokerageForm = ref({
  transaction_type: "NBS" as "NBS" | "RWL",
  brokerage_percentage: "0",
  effective_date: new Date().toISOString().slice(0, 10),
  end_date: "",
  notes: "",
  auto_close_previous: true,
});

// Assign user
const assignDialog = ref(false);
const unassignedUsers = ref<UnassignedUser[]>([]);
const selectedUnassignedUserId = ref<number | null>(null);
const assigning = ref(false);

// ─── Helpers ──────────────────────────────────────────────────────────────────

function formatPct(v: number) {
  return `${Number(v).toFixed(2)}%`;
}

function userName(u: BranchUser) {
  return (
    u.full_name ||
    `${u.first_name || ""} ${u.last_name || ""}`.trim() ||
    u.username ||
    u.email
  );
}

function roleTagSeverity(role: string): "danger" | "warn" | undefined {
  if (role === "Admin") return "danger";
  if (role === "Manager") return "warn";
  return undefined;
}

function showSuccess(msg: string) {
  toast.add({ severity: "success", summary: "Success", detail: msg, life: 3000 });
}
function showError(msg: string) {
  toast.add({ severity: "error", summary: "Error", detail: msg, life: 4000 });
}
function apiError(e: unknown): string {
  const err = e as Record<string, unknown>;
  const resp = err?.response as Record<string, unknown> | undefined;
  const data = resp?.data as Record<string, unknown> | undefined;
  return (data?.error as string) ?? (data?.message as string) ?? "Operation failed.";
}

// ─── Data loading ─────────────────────────────────────────────────────────────

async function loadData() {
  loading.value = true;
  try {
    const res = await branchesApi.get(branchId.value);
    if (res.success) {
      branch.value = res.branch;
      if (res.branch?.name) setTabTitle(res.branch.name);
      brokerage.value = res.brokerage;
      users.value = res.users ?? [];
      stats.value = res.stats ?? null;
      brokerageAgreements.value = res.brokerage_agreements ?? [];
      userAgreements.value = res.user_agreements ?? [];
    }
  } catch (e) {
    showError(apiError(e));
  } finally {
    loading.value = false;
  }
}

// ─── Edit Branch ──────────────────────────────────────────────────────────────

function openEditDialog() {
  if (!branch.value) return;
  const b = branch.value;
  editForm.value = {
    name: b.name,
    office_code: b.office_code,
    address1: b.address1,
    address2: b.address2,
    city: b.city,
    province: b.province,
    postal_code: b.postal_code,
    phone: b.phone,
    email: b.email,
    is_active: b.is_active,
  };
  editDialog.value = true;
}

async function saveBranch() {
  saving.value = true;
  try {
    const res = await branchesApi.update(branchId.value, editForm.value);
    if (res.success) {
      editDialog.value = false;
      showSuccess("Branch updated.");
      await loadData();
    } else {
      showError(res.error ?? "Save failed.");
    }
  } catch (e) {
    showError(apiError(e));
  } finally {
    saving.value = false;
  }
}

// ─── Delete Branch ────────────────────────────────────────────────────────────

async function deleteBranch() {
  deleting.value = true;
  try {
    const res = await branchesApi.remove(branchId.value);
    if (res.success) {
      router.push("/admin/branches");
    } else {
      showError(res.error ?? "Delete failed.");
    }
  } catch (e) {
    showError(apiError(e));
  } finally {
    deleting.value = false;
    deleteDialog.value = false;
  }
}

// ─── Brokerage Agreements ─────────────────────────────────────────────────────

function openAddBrokerageAgreement() {
  editingBrokerageAgreement.value = null;
  Object.assign(brokerageForm.value, {
    transaction_type: "NBS",
    brokerage_percentage: "0",
    effective_date: new Date().toISOString().slice(0, 10),
    end_date: "",
    notes: "",
    auto_close_previous: true,
  });
  brokerageDialog.value = true;
}

function openEditBrokerageAgreement(agr: BrokerageAgreement) {
  editingBrokerageAgreement.value = agr;
  Object.assign(brokerageForm.value, {
    transaction_type: agr.transaction_type,
    brokerage_percentage: String(agr.brokerage_percentage),
    effective_date: agr.effective_date ?? "",
    end_date: agr.end_date ?? "",
    notes: agr.notes ?? "",
    auto_close_previous: false,
  });
  brokerageDialog.value = true;
}

async function saveBrokerageAgreement() {
  savingBrokerage.value = true;
  try {
    const basePayload = {
      transaction_type: brokerageForm.value.transaction_type,
      brokerage_percentage: Number(brokerageForm.value.brokerage_percentage) || 0,
      effective_date: brokerageForm.value.effective_date || null,
      end_date: brokerageForm.value.end_date || null,
      notes: brokerageForm.value.notes || null,
    };
    let res: { success?: boolean };
    if (editingBrokerageAgreement.value) {
      res = await branchesApi.updateBrokerageAgreement(
        branchId.value,
        editingBrokerageAgreement.value.id,
        basePayload,
      );
    } else {
      res = await branchesApi.createBrokerageAgreement(branchId.value, {
        ...basePayload,
        is_active: true,
        auto_close_previous: brokerageForm.value.auto_close_previous,
      });
    }
    if (res.success) {
      brokerageDialog.value = false;
      showSuccess("Agreement saved.");
      await loadData();
    } else {
      showError("Save failed.");
    }
  } catch (e) {
    showError(apiError(e));
  } finally {
    savingBrokerage.value = false;
  }
}

function deactivateBrokerageAgreement(agr: BrokerageAgreement) {
  confirm.require({
    header: "Deactivate Agreement",
    message: `Deactivate the ${agr.transaction_type} brokerage agreement?`,
    icon: "pi pi-exclamation-triangle",
    rejectProps: { label: "Cancel", severity: "secondary", outlined: true, size: "small" },
    acceptProps: { label: "Deactivate", severity: "danger", size: "small" },
    accept: async () => {
      try {
        const res = await branchesApi.deleteBrokerageAgreement(branchId.value, agr.id);
        if (res.success) {
          showSuccess("Agreement deactivated.");
          await loadData();
        } else {
          showError("Failed to deactivate.");
        }
      } catch (e) {
        showError(apiError(e));
      }
    },
  });
}

// ─── Assign Users ─────────────────────────────────────────────────────────────

async function openAssignDialog() {
  try {
    const res = await branchesApi.getUnassignedUsers();
    unassignedUsers.value = res.users ?? [];
  } catch (e) {
    unassignedUsers.value = [];
    showError(apiError(e));
  }
  selectedUnassignedUserId.value = null;
  assignDialog.value = true;
}

async function assignUser() {
  if (!selectedUnassignedUserId.value) return;
  assigning.value = true;
  try {
    const res = await branchesApi.assignUser(branchId.value, selectedUnassignedUserId.value);
    if (res.success) {
      assignDialog.value = false;
      showSuccess("User assigned to branch.");
      await loadData();
    } else {
      showError("Failed to assign user.");
    }
  } catch (e) {
    showError(apiError(e));
  } finally {
    assigning.value = false;
  }
}

function removeUser(user: BranchUser) {
  confirm.require({
    header: "Remove User",
    message: `Remove ${userName(user)} from this branch?`,
    icon: "pi pi-exclamation-triangle",
    rejectProps: { label: "Cancel", severity: "secondary", outlined: true, size: "small" },
    acceptProps: { label: "Remove", severity: "danger", size: "small" },
    accept: async () => {
      try {
        const res = await branchesApi.removeUser(branchId.value, user.id);
        if (res.success) {
          showSuccess("User removed from branch.");
          await loadData();
        } else {
          showError("Failed to remove user.");
        }
      } catch (e) {
        showError(apiError(e));
      }
    },
  });
}

onMounted(loadData);
</script>
