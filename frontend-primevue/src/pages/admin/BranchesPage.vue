<template>
  <div class="space-y-6">
    <!-- Page header -->
    <div class="flex items-start justify-between">
      <div>
        <h2 class="text-xl font-semibold text-surface-900 m-0">Branches</h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">
          Manage branch locations and their settings.
        </p>
      </div>
      <Button label="New Branch" icon="pi pi-plus" @click="openCreate" />
    </div>

    <!-- Brokerage filter banner -->
    <Message
      v-if="filteredBrokerageName"
      severity="info"
      :closable="true"
      @close="clearBrokerageFilter"
    >
      <div class="flex items-center gap-2">
        <i class="pi pi-filter" />
        <span
          >Showing branches for: <strong>{{ filteredBrokerageName }}</strong></span
        >
      </div>
    </Message>

    <!-- Filters -->
    <div class="flex flex-wrap items-center gap-3">
      <IconField>
        <InputIcon class="pi pi-search" />
        <InputText
          v-model="search"
          placeholder="Search by name or code…"
          class="w-72"
          @keyup.enter="fetchBranches"
        />
      </IconField>
      <Select
        v-model="brokerageFilter"
        :options="brokerageOptions"
        option-label="label"
        option-value="value"
        placeholder="All Brokerages"
        class="w-52"
        show-clear
        @change="fetchBranches"
      />
      <Select
        v-model="statusFilter"
        :options="statusOptions"
        option-label="label"
        option-value="value"
        placeholder="Status"
        class="w-36"
        show-clear
        @change="fetchBranches"
      />
      <Button icon="pi pi-refresh" outlined @click="fetchBranches" v-tooltip="'Refresh'" />
    </div>

    <!-- Table -->
    <Card class="!shadow-sm">
      <template #content>
        <DataTable
          :value="branches"
          :loading="loading"
          size="small"
          striped-rows
          :rows="25"
          paginator
          paginator-template="RowsPerPageDropdown FirstPageLink PrevPageLink CurrentPageReport NextPageLink LastPageLink"
          :rows-per-page-options="[25, 50, 100]"
          current-page-report-template="{first} to {last} of {totalRecords}"
          empty-message="No branches found."
          row-hover
          @row-click="(e) => viewBranch(e.data.id)"
          :row-class="() => 'cursor-pointer'"
        >
          <Column field="name" header="Branch" sortable>
            <template #body="{ data }">
              <span class="text-sm font-semibold text-surface-900">{{ data.name }}</span>
            </template>
          </Column>

          <Column field="brokerage_id" header="Brokerage" sortable>
            <template #body="{ data }">
              <span class="text-sm text-surface-700">{{
                getBrokerageName(data.brokerage_id)
              }}</span>
            </template>
          </Column>

          <Column field="office_code" header="Office Code" sortable>
            <template #body="{ data }">
              <Tag :value="data.office_code" severity="info" />
            </template>
          </Column>

          <Column field="city" header="Location" sortable>
            <template #body="{ data }">
              <span v-if="data.city || data.province" class="text-sm text-surface-700">
                {{ [data.city, data.province].filter(Boolean).join(", ") }}
              </span>
              <span v-else class="text-surface-300">—</span>
            </template>
          </Column>

          <Column header="Contact">
            <template #body="{ data }">
              <div v-if="data.phone" class="text-sm text-surface-700 flex items-center gap-1">
                <i class="pi pi-phone text-xs text-surface-400" />{{ data.phone }}
              </div>
              <div v-if="data.email" class="text-sm text-surface-700 flex items-center gap-1">
                <i class="pi pi-envelope text-xs text-surface-400" />{{ data.email }}
              </div>
              <span v-if="!data.phone && !data.email" class="text-surface-300">—</span>
            </template>
          </Column>

          <Column field="is_active" header="Status" sortable style="text-align: center">
            <template #body="{ data }">
              <Tag
                :value="data.is_active ? 'Active' : 'Inactive'"
                :severity="data.is_active ? 'success' : 'secondary'"
              />
            </template>
          </Column>

          <Column header="" style="width: 110px; text-align: center">
            <template #body="{ data }">
              <div class="flex items-center justify-center gap-1">
                <Button
                  icon="pi pi-eye"
                  text
                  rounded
                  size="small"
                  v-tooltip="'View Detail'"
                  @click.stop="viewBranch(data.id)"
                />
                <Button
                  icon="pi pi-pencil"
                  text
                  rounded
                  size="small"
                  v-tooltip="'Edit'"
                  @click.stop="openEdit(data)"
                />
                <Button
                  icon="pi pi-trash"
                  text
                  rounded
                  size="small"
                  severity="danger"
                  v-tooltip="'Delete'"
                  @click.stop="openDelete(data)"
                />
              </div>
            </template>
          </Column>
        </DataTable>
      </template>
    </Card>

    <!-- Create / Edit Dialog -->
    <Dialog
      v-model:visible="dialog"
      :header="editingId ? 'Edit Branch' : 'New Branch'"
      modal
      :style="{ width: '600px' }"
    >
      <div class="grid grid-cols-2 gap-4">
        <div class="col-span-2 flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Brokerage *</label
          >
          <Select
            v-model="form.brokerage_id"
            :options="brokeries"
            option-label="name"
            option-value="id"
            placeholder="Select brokerage"
            :class="{ 'p-invalid': brokerageError }"
          />
          <small v-if="brokerageError" class="text-red-500">{{ brokerageError }}</small>
        </div>

        <div class="col-span-2 flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Branch Name *</label
          >
          <InputText
            v-model="form.name"
            placeholder="Branch name"
            :class="{ 'p-invalid': nameError }"
          />
          <small v-if="nameError" class="text-red-500">{{ nameError }}</small>
        </div>

        <div class="col-span-2 flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Office Code *</label
          >
          <InputText
            v-model="form.office_code"
            placeholder="e.g. TOR01"
            :class="{ 'p-invalid': officeCodeError }"
          />
          <small v-if="officeCodeError" class="text-red-500">{{ officeCodeError }}</small>
        </div>

        <div class="col-span-2 flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Address Line 1</label
          >
          <InputText v-model="form.address1" />
        </div>

        <div class="col-span-2 flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Address Line 2</label
          >
          <InputText v-model="form.address2" />
        </div>

        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >City</label
          >
          <InputText v-model="form.city" />
        </div>

        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Province</label
          >
          <Select
            v-model="form.province"
            :options="provinceOptions"
            option-label="label"
            option-value="value"
            placeholder="Select province"
            show-clear
          />
        </div>

        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Postal Code</label
          >
          <InputText v-model="form.postal_code" />
        </div>

        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Phone</label
          >
          <InputText v-model="form.phone" />
        </div>

        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Email</label
          >
          <InputText v-model="form.email" type="email" />
        </div>

        <div class="flex items-center gap-3 pt-2">
          <ToggleSwitch v-model="form.is_active" input-id="branch_is_active" />
          <label for="branch_is_active" class="text-sm text-surface-700">Active</label>
        </div>
      </div>

      <template #footer>
        <Button label="Cancel" text @click="dialog = false" :disabled="saving" />
        <Button label="Save" :loading="saving" @click="save" />
      </template>
    </Dialog>

    <!-- Delete Confirmation -->
    <Dialog
      v-model:visible="deleteDialog"
      header="Delete Branch?"
      modal
      :style="{ width: '480px' }"
    >
      <p class="text-sm text-surface-700 m-0 mb-3">
        Are you sure you want to delete <strong>{{ deleteTarget?.name }}</strong
        >?
      </p>
      <p class="text-sm text-surface-500 m-0">
        This cannot be undone. The branch must have no users, policies, or child branches to be
        deleted.
      </p>
      <template #footer>
        <Button label="Cancel" text @click="deleteDialog = false" :disabled="deleting" />
        <Button label="Delete" severity="danger" :loading="deleting" @click="confirmDelete" />
      </template>
    </Dialog>

    <Toast />
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from "vue";
import { useRouter, useRoute } from "vue-router";
import { useToast } from "primevue/usetoast";
import {
  branchesApi,
  brokeragesApi,
  type Branch,
  type Brokerage,
} from "@/services/organizationsApi";

import Button from "primevue/button";
import Card from "primevue/card";
import Column from "primevue/column";
import DataTable from "primevue/datatable";
import Dialog from "primevue/dialog";
import IconField from "primevue/iconfield";
import InputIcon from "primevue/inputicon";
import InputText from "primevue/inputtext";
import Message from "primevue/message";
import Select from "primevue/select";
import Tag from "primevue/tag";
import Toast from "primevue/toast";
import ToggleSwitch from "primevue/toggleswitch";

const router = useRouter();
const route = useRoute();
const toast = useToast();

// ─── State ────────────────────────────────────────────────────────────────────

const branches = ref<Branch[]>([]);
const brokeries = ref<Brokerage[]>([]);
const loading = ref(false);

const search = ref("");
const brokerageFilter = ref<number | null>(null);
const statusFilter = ref<boolean | null>(null);

const dialog = ref(false);
const deleteDialog = ref(false);
const saving = ref(false);
const deleting = ref(false);
const editingId = ref<number | null>(null);
const deleteTarget = ref<Branch | null>(null);
const nameError = ref("");
const brokerageError = ref("");
const officeCodeError = ref("");

const statusOptions = [
  { label: "Active", value: true },
  { label: "Inactive", value: false },
];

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

const brokerageOptions = computed(() =>
  brokeries.value.map((b) => ({ label: b.name, value: b.id })),
);

const filteredBrokerageName = computed(() => {
  if (!brokerageFilter.value) return null;
  return brokeries.value.find((b) => b.id === brokerageFilter.value)?.name ?? null;
});

interface BranchFormState {
  name: string;
  office_code: string;
  brokerage_id: number;
  address1: string | null;
  address2: string | null;
  city: string | null;
  province: string | null;
  postal_code: string | null;
  phone: string | null;
  email: string | null;
  is_active: boolean;
}

const defaultBranchForm = (): BranchFormState => ({
  name: "",
  office_code: "",
  brokerage_id: brokerageFilter.value ?? 0,
  address1: null,
  address2: null,
  city: null,
  province: null,
  postal_code: null,
  phone: null,
  email: null,
  is_active: true,
});

const form = ref<BranchFormState>(defaultBranchForm());

// ─── Data loading ─────────────────────────────────────────────────────────────

async function fetchBranches() {
  loading.value = true;
  try {
    const params: { search?: string; is_active?: boolean; brokerage_id?: number } = {};
    if (search.value) params.search = search.value;
    if (statusFilter.value !== null) params.is_active = statusFilter.value;
    if (brokerageFilter.value) params.brokerage_id = brokerageFilter.value;
    const res = await branchesApi.list(params);
    branches.value = res.branches ?? [];
  } finally {
    loading.value = false;
  }
}

async function fetchBrokerages() {
  try {
    const res = await brokeragesApi.list();
    brokeries.value = res.brokerages ?? [];
  } catch {
    brokeries.value = [];
  }
}

// ─── Helpers ──────────────────────────────────────────────────────────────────

function getBrokerageName(id: number) {
  return brokeries.value.find((b) => b.id === id)?.name ?? "—";
}

function clearBrokerageFilter() {
  brokerageFilter.value = null;
  fetchBranches();
  router.replace({ query: {} });
}

function viewBranch(id: number) {
  router.push({ name: "admin-branch-detail", params: { id: String(id) } });
}

// ─── Dialog helpers ───────────────────────────────────────────────────────────

function openCreate() {
  editingId.value = null;
  form.value = defaultBranchForm();
  nameError.value = "";
  brokerageError.value = "";
  officeCodeError.value = "";
  dialog.value = true;
}

function openEdit(item: Branch) {
  editingId.value = item.id;
  form.value = {
    name: item.name,
    office_code: item.office_code,
    brokerage_id: item.brokerage_id,
    address1: item.address1,
    address2: item.address2,
    city: item.city,
    province: item.province,
    postal_code: item.postal_code,
    phone: item.phone,
    email: item.email,
    is_active: item.is_active,
  };
  nameError.value = "";
  brokerageError.value = "";
  officeCodeError.value = "";
  dialog.value = true;
}

function openDelete(item: Branch) {
  deleteTarget.value = item;
  deleteDialog.value = true;
}

// ─── Save / Delete ────────────────────────────────────────────────────────────

async function save() {
  nameError.value = "";
  brokerageError.value = "";
  officeCodeError.value = "";

  if (!form.value.name.trim()) {
    nameError.value = "Name is required.";
    return;
  }
  if (!form.value.brokerage_id) {
    brokerageError.value = "Brokerage is required.";
    return;
  }
  if (!form.value.office_code.trim()) {
    officeCodeError.value = "Office code is required.";
    return;
  }

  saving.value = true;
  try {
    if (editingId.value) {
      await branchesApi.update(editingId.value, form.value);
      toast.add({ severity: "success", summary: "Saved", detail: "Branch updated.", life: 3000 });
    } else {
      await branchesApi.create({
        ...form.value,
        branch_type: "standard",
        separate_accounting: false,
      });
      toast.add({ severity: "success", summary: "Created", detail: "Branch created.", life: 3000 });
    }
    dialog.value = false;
    await fetchBranches();
  } catch (e: unknown) {
    const err = e as Record<string, unknown>;
    const resp = err?.response as Record<string, unknown> | undefined;
    const data = resp?.data as Record<string, unknown> | undefined;
    toast.add({
      severity: "error",
      summary: "Error",
      detail: (data?.error as string) ?? (data?.message as string) ?? "Save failed.",
      life: 4000,
    });
  } finally {
    saving.value = false;
  }
}

async function confirmDelete() {
  if (!deleteTarget.value) return;
  deleting.value = true;
  try {
    await branchesApi.remove(deleteTarget.value.id);
    toast.add({ severity: "success", summary: "Deleted", detail: "Branch deleted.", life: 3000 });
    deleteDialog.value = false;
    deleteTarget.value = null;
    await fetchBranches();
  } catch (e: unknown) {
    const err = e as Record<string, unknown>;
    const resp = err?.response as Record<string, unknown> | undefined;
    const data = resp?.data as Record<string, unknown> | undefined;
    toast.add({
      severity: "error",
      summary: "Error",
      detail: (data?.error as string) ?? "Delete failed.",
      life: 4000,
    });
  } finally {
    deleting.value = false;
  }
}

// ─── Lifecycle ────────────────────────────────────────────────────────────────

onMounted(async () => {
  const qBrokerage = route.query.brokerage_id;
  if (qBrokerage) {
    brokerageFilter.value = parseInt(qBrokerage as string, 10);
  }
  await Promise.all([fetchBrokerages(), fetchBranches()]);
});
</script>
