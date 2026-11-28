<template>
  <div class="space-y-4">
    <!-- Page header -->
    <header class="flex flex-wrap items-center justify-between gap-3">
      <div class="min-w-0">
        <h2 class="m-0 text-xl font-semibold tracking-tight text-surface-900">Brokerages</h2>
        <p class="m-0 mt-0.5 text-sm text-surface-500">
          Manage broker organizations and their settings.
        </p>
      </div>
      <Button label="New Brokerage" icon="pi pi-plus" size="small" @click="openCreate" />
    </header>

    <!-- Filters -->
    <section class="im-panel flex flex-wrap items-center justify-between gap-3 px-4 py-2.5">
      <div class="flex flex-wrap items-center gap-2.5">
        <IconField>
          <InputIcon class="pi pi-search" />
          <InputText
            v-model="search"
            placeholder="Search by name or code…"
            size="small"
            class="w-full sm:w-72"
            @keyup.enter="fetchBrokerages"
          />
        </IconField>
        <Select
          v-model="statusFilter"
          :options="statusOptions"
          option-label="label"
          option-value="value"
          placeholder="Status"
          size="small"
          class="w-36"
          show-clear
          @change="fetchBrokerages"
        />
        <Button
          icon="pi pi-refresh"
          severity="secondary"
          outlined
          size="small"
          aria-label="Refresh brokerages"
          @click="fetchBrokerages"
          v-tooltip="'Refresh'"
        />
      </div>
      <span class="text-xs font-medium tabular-nums text-surface-500">
        {{ brokerages.length }} {{ brokerages.length === 1 ? "brokerage" : "brokerages" }}
      </span>
    </section>

    <!-- Table -->
    <section class="im-panel overflow-hidden">
      <DataTable
        :value="brokerages"
        :loading="loading"
        size="small"
        striped-rows
        :rows="25"
        paginator
        paginator-template="RowsPerPageDropdown FirstPageLink PrevPageLink CurrentPageReport NextPageLink LastPageLink"
        :rows-per-page-options="[25, 50, 100]"
        current-page-report-template="{first} to {last} of {totalRecords}"
      >
        <template #empty>
          <div class="py-10 text-center text-sm text-surface-500">
            No brokerages found.
          </div>
        </template>
        <Column field="name" header="Name" sortable>
          <template #body="{ data }">
            <span class="text-sm font-semibold text-surface-900">{{ data.name }}</span>
            <div v-if="data.legal_name" class="text-xs text-surface-500">
              {{ data.legal_name }}
            </div>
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

        <Column field="phone" header="Contact">
          <template #body="{ data }">
            <div v-if="data.phone" class="flex items-center gap-1 text-sm tabular-nums text-surface-700">
              <i class="pi pi-phone text-xs text-surface-400" />{{ data.phone }}
            </div>
            <div v-if="data.email" class="flex items-center gap-1 text-sm text-surface-700">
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

        <Column header="" style="width: 130px; text-align: center">
          <template #body="{ data }">
            <div class="flex items-center justify-center gap-1">
              <Button
                icon="pi pi-sitemap"
                text
                size="small"
                aria-label="View brokerage branches"
                v-tooltip="'View Branches'"
                @click="viewBranches(data.id)"
              />
              <Button
                icon="pi pi-pencil"
                text
                size="small"
                aria-label="Edit brokerage"
                v-tooltip="'Edit'"
                @click="openEdit(data)"
              />
              <Button
                icon="pi pi-trash"
                text
                size="small"
                severity="danger"
                aria-label="Delete brokerage"
                v-tooltip="'Delete'"
                @click="openDelete(data)"
              />
            </div>
          </template>
        </Column>
      </DataTable>
    </section>

    <!-- Create / Edit Dialog -->
    <Dialog
      v-model:visible="dialog"
      :header="editingId ? 'Edit Brokerage' : 'New Brokerage'"
      modal
      :style="{ width: '600px', maxWidth: '95vw' }"
    >
      <div class="grid grid-cols-2 gap-4">
        <div class="col-span-2 flex flex-col gap-1">
          <label class="text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >Brokerage Name *</label
          >
          <InputText
            v-model="form.name"
            placeholder="Brokerage name"
            :class="{ 'p-invalid': nameError }"
          />
          <small v-if="nameError" class="text-red-600">{{ nameError }}</small>
        </div>

        <div class="col-span-2 flex flex-col gap-1">
          <label class="text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >Legal Name</label
          >
          <InputText v-model="form.legal_name" placeholder="Legal registered name" />
        </div>

        <div class="col-span-2 flex flex-col gap-1">
          <label class="text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >Address</label
          >
          <InputText v-model="form.address_line1" placeholder="Street address" />
        </div>

        <div class="flex flex-col gap-1">
          <label class="text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >City</label
          >
          <InputText v-model="form.city" />
        </div>

        <div class="flex flex-col gap-1">
          <label class="text-[11px] font-semibold uppercase tracking-wider text-surface-500"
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
          <label class="text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >Postal Code</label
          >
          <InputText v-model="form.postal_code" />
        </div>

        <div class="flex flex-col gap-1">
          <label class="text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >Phone</label
          >
          <InputText v-model="form.phone" />
        </div>

        <div class="flex flex-col gap-1">
          <label class="text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >Email</label
          >
          <InputText v-model="form.email" type="email" />
        </div>

        <div class="flex flex-col gap-1">
          <label class="text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >Website</label
          >
          <InputText v-model="form.website" placeholder="https://..." />
        </div>

        <div class="flex items-center gap-3 pt-2">
          <ToggleSwitch v-model="form.is_active" input-id="brokerage_is_active" />
          <label for="brokerage_is_active" class="text-sm text-surface-700">Active</label>
        </div>
      </div>

      <template #footer>
        <Button label="Cancel" text size="small" @click="dialog = false" :disabled="saving" />
        <Button label="Save" size="small" :loading="saving" @click="save" />
      </template>
    </Dialog>

    <!-- Delete Confirmation -->
    <Dialog
      v-model:visible="deleteDialog"
      header="Delete Brokerage?"
      modal
      :style="{ width: '440px', maxWidth: '95vw' }"
    >
      <p class="m-0 mb-3 text-sm text-surface-700">
        Are you sure you want to delete <strong>{{ deleteTarget?.name }}</strong
        >?
      </p>
      <Message severity="warn" :closable="false">
        This cannot be undone. The brokerage must have no branches or users to be deleted.
      </Message>
      <template #footer>
        <Button label="Cancel" text size="small" @click="deleteDialog = false" :disabled="deleting" />
        <Button
          label="Delete"
          severity="danger"
          size="small"
          :loading="deleting"
          @click="confirmDelete"
        />
      </template>
    </Dialog>

    <!-- Toast -->
    <Toast />
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from "vue";
import { useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import { brokeragesApi, type Brokerage } from "@/services/organizationsApi";

import Button from "primevue/button";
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
const toast = useToast();

// ─── State ────────────────────────────────────────────────────────────────────

const brokerages = ref<Brokerage[]>([]);
const loading = ref(false);
const search = ref("");
const statusFilter = ref<boolean | null>(null);

const dialog = ref(false);
const deleteDialog = ref(false);
const saving = ref(false);
const deleting = ref(false);
const editingId = ref<number | null>(null);
const deleteTarget = ref<Brokerage | null>(null);
const nameError = ref("");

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

interface BrokerageFormState {
  name: string;
  legal_name: string | null;
  address_line1: string | null;
  city: string | null;
  province: string | null;
  postal_code: string | null;
  phone: string | null;
  email: string | null;
  website: string | null;
  is_active: boolean;
}

const defaultForm = (): BrokerageFormState => ({
  name: "",
  legal_name: null,
  address_line1: null,
  city: null,
  province: null,
  postal_code: null,
  phone: null,
  email: null,
  website: null,
  is_active: true,
});

const form = ref<BrokerageFormState>(defaultForm());

// ─── Data loading ─────────────────────────────────────────────────────────────

async function fetchBrokerages() {
  loading.value = true;
  try {
    const params: { search?: string; is_active?: boolean } = {};
    if (search.value) params.search = search.value;
    if (statusFilter.value !== null) params.is_active = statusFilter.value;
    const res = await brokeragesApi.list(params);
    brokerages.value = res.brokerages ?? [];
  } finally {
    loading.value = false;
  }
}

// ─── Navigation ───────────────────────────────────────────────────────────────

function viewBranches(id: number) {
  router.push({ path: "/admin/branches", query: { brokerage_id: String(id) } });
}

// ─── Dialog helpers ───────────────────────────────────────────────────────────

function openCreate() {
  editingId.value = null;
  form.value = defaultForm();
  nameError.value = "";
  dialog.value = true;
}

function openEdit(item: Brokerage) {
  editingId.value = item.id;
  form.value = {
    name: item.name,
    legal_name: item.legal_name,
    address_line1: item.address_line1,
    city: item.city,
    province: item.province,
    postal_code: item.postal_code,
    phone: item.phone,
    email: item.email,
    website: item.website,
    is_active: item.is_active,
  };
  nameError.value = "";
  dialog.value = true;
}

function openDelete(item: Brokerage) {
  deleteTarget.value = item;
  deleteDialog.value = true;
}

// ─── Save / Delete ────────────────────────────────────────────────────────────

async function save() {
  nameError.value = "";
  if (!form.value.name.trim()) {
    nameError.value = "Name is required.";
    return;
  }

  saving.value = true;
  try {
    if (editingId.value) {
      await brokeragesApi.update(editingId.value, form.value);
      toast.add({
        severity: "success",
        summary: "Saved",
        detail: "Brokerage updated.",
        life: 3000,
      });
    } else {
      await brokeragesApi.create({
        ...form.value,
        country: "CA",
      });
      toast.add({
        severity: "success",
        summary: "Created",
        detail: "Brokerage created.",
        life: 3000,
      });
    }
    dialog.value = false;
    await fetchBrokerages();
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
    await brokeragesApi.remove(deleteTarget.value.id);
    toast.add({
      severity: "success",
      summary: "Deleted",
      detail: "Brokerage deleted.",
      life: 3000,
    });
    deleteDialog.value = false;
    deleteTarget.value = null;
    await fetchBrokerages();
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

onMounted(fetchBrokerages);
</script>
