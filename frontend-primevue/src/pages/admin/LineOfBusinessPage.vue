<template>
  <div class="space-y-4">
    <!-- Page header -->
    <header class="flex flex-wrap items-center justify-between gap-3">
      <div class="min-w-0">
        <h2 class="m-0 text-xl font-semibold tracking-tight text-surface-900">
          Lines of Business
        </h2>
        <p class="m-0 mt-0.5 text-sm text-surface-500">
          Manage available lines of business and their policy coverage forms.
        </p>
      </div>
      <Button
        v-if="canManageInsurers"
        label="New Line of Business"
        icon="pi pi-plus"
        size="small"
        @click="openNew"
      />
    </header>

    <!-- Search bar -->
    <section class="im-panel flex flex-wrap items-center justify-between gap-3 px-4 py-2.5">
      <IconField>
        <InputIcon class="pi pi-search" />
        <InputText
          v-model="search"
          placeholder="Search by name or raw LOBs…"
          size="small"
          class="w-full sm:w-80"
        />
      </IconField>
      <span class="text-xs font-medium tabular-nums text-surface-500">
        {{ filtered.length }} {{ filtered.length === 1 ? "line" : "lines" }}
      </span>
    </section>

    <!-- Table -->
    <section class="im-panel overflow-hidden">
      <DataTable
        :value="filtered"
        :loading="loading"
        size="small"
        striped-rows
        :rows="50"
        paginator
        paginator-template="RowsPerPageDropdown FirstPageLink PrevPageLink CurrentPageReport NextPageLink LastPageLink"
        :rows-per-page-options="[25, 50, 100]"
        current-page-report-template="{first} to {last} of {totalRecords}"
      >
        <template #empty>
          <div class="py-10 text-center text-sm text-surface-500">
            No lines of business found.
          </div>
        </template>
        <Column field="name" header="Name" sortable>
          <template #body="{ data }">
            <span class="text-sm font-semibold text-surface-900">{{ data.name }}</span>
          </template>
        </Column>

        <Column field="business_segment" header="Segment" sortable>
          <template #body="{ data }">
            <Tag
              v-if="data.business_segment"
              :value="data.business_segment === 'commercial' ? 'Commercial' : 'Personal'"
              :severity="data.business_segment === 'commercial' ? 'warn' : 'info'"
            />
            <span v-else class="text-surface-300">—</span>
          </template>
        </Column>

        <Column field="coverage_type" header="Coverage Form" sortable>
          <template #body="{ data }">
            <Tag
              v-if="data.coverage_builder_rewrite_form_id"
              :value="`${data.coverage_builder_rewrite_form_name ?? 'Rewrite form'} (Coverage Builder)`"
              severity="contrast"
            />
            <Tag v-else-if="data.coverage_type === 'auto'" value="Auto" severity="info" />
            <Tag v-else-if="data.coverage_type === 'home'" value="Home" severity="success" />
            <Tag
              v-else-if="data.coverage_type === 'commercial'"
              value="Commercial"
              severity="warn"
            />
            <Tag
              v-else-if="data.coverage_type === 'garage_auto'"
              value="Garage Auto"
              severity="info"
            />
            <span v-else class="text-surface-300">—</span>
          </template>
        </Column>

        <Column field="raw_lobs" header="Raw LOBs">
          <template #body="{ data }">
            <span class="text-sm text-surface-500">{{ data.raw_lobs || "—" }}</span>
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

        <Column v-if="canManageInsurers" header="" style="width: 90px; text-align: center">
          <template #body="{ data }">
            <div class="flex items-center justify-center gap-1">
              <Button
                icon="pi pi-pencil"
                text
                size="small"
                aria-label="Edit line of business"
                v-tooltip="'Edit'"
                @click="openEdit(data)"
              />
              <Button
                icon="pi pi-trash"
                text
                size="small"
                severity="danger"
                aria-label="Delete line of business"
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
      :header="editingId ? 'Edit Line of Business' : 'New Line of Business'"
      modal
      :style="{ width: '560px', maxWidth: '95vw' }"
    >
      <div
        v-if="formError"
        class="mb-4 rounded-[2px] border border-red-200 border-l-[3px] border-l-red-600 bg-red-50 px-3 py-2 dark:border-red-800/70 dark:border-l-red-400 dark:bg-red-950/35"
      >
        <p class="m-0 text-xs text-red-700 dark:text-red-300">{{ formError }}</p>
      </div>

      <div class="grid grid-cols-2 gap-4">
        <div class="col-span-2 flex flex-col gap-1">
          <label class="text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >Name *</label
          >
          <InputText
            v-model="form.name"
            placeholder="e.g. Commercial General Liability"
            :class="{ 'p-invalid': nameError }"
          />
          <small v-if="nameError" class="text-red-600">{{ nameError }}</small>
        </div>

        <div class="flex flex-col gap-1">
          <label class="text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >Business Segment</label
          >
          <Select
            v-model="form.business_segment"
            :options="segmentOptions"
            option-label="label"
            option-value="value"
            placeholder="Select segment"
            show-clear
          />
        </div>

        <div class="flex flex-col gap-1">
          <label class="text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >Coverage Form</label
          >
          <Select
            v-model="coverageFormValue"
            :options="coverageOptions"
            option-label="label"
            option-value="value"
            option-group-label="group"
            option-group-children="items"
            placeholder="Select coverage form"
            show-clear
          />
          <small class="text-xs text-surface-500">
            Choose a coded form or a published Coverage Builder form.
          </small>
          <small v-if="rewriteFormsError" class="text-red-600" role="alert">
            {{ rewriteFormsError }}
          </small>
        </div>

        <div class="flex items-center gap-3">
          <ToggleSwitch v-model="form.is_active" input-id="is_active" />
          <label for="is_active" class="text-sm text-surface-700">Active</label>
        </div>

        <div class="col-span-2 flex flex-col gap-1">
          <label class="text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >Raw LOBs</label
          >
          <InputText v-model="form.raw_lobs" placeholder="Comma-separated raw values" />
          <small class="text-surface-400">Used to match insurer statement import data</small>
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
      header="Delete Line of Business"
      modal
      :style="{ width: '420px', maxWidth: '95vw' }"
    >
      <p class="m-0 text-sm text-surface-700">
        Are you sure you want to delete <strong>{{ deleteTarget?.name }}</strong
        >? This cannot be undone.
      </p>
      <p v-if="deleteError" class="m-0 mt-3 text-sm text-red-600">{{ deleteError }}</p>
      <template #footer>
        <Button label="Cancel" text size="small" @click="deleteDialog = false" :disabled="saving" />
        <Button
          label="Delete"
          severity="danger"
          size="small"
          :loading="saving"
          @click="confirmDelete"
        />
      </template>
    </Dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onActivated } from "vue";
import { lobApi, type LineOfBusiness } from "@/services/organizationsApi";
import { formsApi, type FormSummary } from "@/modules/coverage-builder-rewrite/services/formsApi";
import { useAuthStore } from "@/stores/auth";

import Button from "primevue/button";
import Column from "primevue/column";
import DataTable from "primevue/datatable";
import Dialog from "primevue/dialog";
import IconField from "primevue/iconfield";
import InputIcon from "primevue/inputicon";
import InputText from "primevue/inputtext";
import Select from "primevue/select";
import Tag from "primevue/tag";
import ToggleSwitch from "primevue/toggleswitch";

// ─── State ────────────────────────────────────────────────────────────────────

const authStore = useAuthStore();
const canManageInsurers = computed(
  () =>
    authStore.isAdmin ||
    (typeof authStore.hasPermission === "function"
      ? authStore.hasPermission("insurers.manage")
      : false),
);

const items = ref<LineOfBusiness[]>([]);
const loading = ref(false);
const loadError = ref("");
const search = ref("");
const rewriteForms = ref<FormSummary[]>([]);
const rewriteFormsError = ref("");

const dialog = ref(false);
const deleteDialog = ref(false);
const saving = ref(false);
const editingId = ref<number | null>(null);
const deleteTarget = ref<LineOfBusiness | null>(null);
const deleteError = ref("");

const formError = ref("");
const nameError = ref("");
let firstActivation = true;

const defaultForm = () => ({
  name: "",
  raw_lobs: "",
  is_active: true,
  business_segment: null as "personal" | "commercial" | null,
  coverage_type: null as "auto" | "home" | "commercial" | "garage_auto" | null,
  coverage_builder_rewrite_form_id: null as number | null,
});

const form = ref(defaultForm());

// ─── Options ──────────────────────────────────────────────────────────────────

const segmentOptions = [
  { label: "Personal Lines", value: "personal" },
  { label: "Commercial Lines", value: "commercial" },
];

const coverageOptions = computed(() => [
  {
    group: "Coded Forms",
    items: [
      { label: "Auto Coverage Form", value: "auto" },
      { label: "Home Coverage Form", value: "home" },
      { label: "Commercial Coverage Form", value: "commercial" },
      { label: "Garage Auto Coverage Form", value: "garage_auto" },
    ],
  },
  {
    group: "Coverage Builder Rewrite",
    items: rewriteForms.value
      .filter((form) => form.published_version > 0)
      .map((form) => ({
        label: `${form.name} (v${form.published_version})`,
        value: `rewrite-form:${form.id}`,
      })),
  },
]);

const coverageFormValue = computed<string | null>({
  get() {
    if (form.value.coverage_builder_rewrite_form_id)
      return `rewrite-form:${form.value.coverage_builder_rewrite_form_id}`;
    return form.value.coverage_type;
  },
  set(val) {
    if (val && val.startsWith("rewrite-form:")) {
      form.value.coverage_type = null;
      form.value.coverage_builder_rewrite_form_id = Number(val.slice("rewrite-form:".length));
    } else {
      form.value.coverage_type = val as "auto" | "home" | "commercial" | "garage_auto" | null;
      form.value.coverage_builder_rewrite_form_id = null;
    }
  },
});

// ─── Computed ─────────────────────────────────────────────────────────────────

const filtered = computed(() => {
  const q = search.value.toLowerCase();
  if (!q) return items.value;
  return items.value.filter(
    (i) => i.name.toLowerCase().includes(q) || (i.raw_lobs ?? "").toLowerCase().includes(q),
  );
});

// ─── Data loading ─────────────────────────────────────────────────────────────

async function fetchItems() {
  loading.value = true;
  loadError.value = "";
  try {
    items.value = await lobApi.list({ include_inactive: true });
  } catch {
    loadError.value = "Failed to load lines of business.";
  } finally {
    loading.value = false;
  }
}

async function fetchRewriteForms() {
  rewriteFormsError.value = "";
  try {
    rewriteForms.value = await formsApi.list();
  } catch {
    rewriteFormsError.value = "Coverage Builder Rewrite forms could not be loaded.";
  }
}

// ─── Dialog helpers ───────────────────────────────────────────────────────────

function openNew() {
  editingId.value = null;
  form.value = defaultForm();
  formError.value = "";
  nameError.value = "";
  dialog.value = true;
}

function openEdit(item: LineOfBusiness) {
  editingId.value = item.id;
  form.value = {
    name: item.name,
    raw_lobs: item.raw_lobs ?? "",
    is_active: item.is_active,
    business_segment: item.business_segment,
    coverage_type: item.coverage_type,
    coverage_builder_rewrite_form_id: item.coverage_builder_rewrite_form_id ?? null,
  };
  formError.value = "";
  nameError.value = "";
  dialog.value = true;
}

function openDelete(item: LineOfBusiness) {
  deleteTarget.value = item;
  deleteError.value = "";
  deleteDialog.value = true;
}

// ─── Save / Delete ────────────────────────────────────────────────────────────

async function save() {
  formError.value = "";
  nameError.value = "";
  if (!form.value.name.trim()) {
    nameError.value = "Name is required.";
    return;
  }

  const payload = {
    name: form.value.name.trim(),
    raw_lobs: form.value.raw_lobs.trim() || null,
    is_active: form.value.is_active,
    business_segment: form.value.business_segment ?? null,
    coverage_type: form.value.coverage_type ?? null,
    coverage_builder_rewrite_form_id: form.value.coverage_builder_rewrite_form_id,
  };

  saving.value = true;
  try {
    if (editingId.value) {
      const updated = await lobApi.update(editingId.value, payload);
      const idx = items.value.findIndex((i) => i.id === editingId.value);
      if (idx !== -1) items.value[idx] = updated;
    } else {
      const created = await lobApi.create(payload);
      items.value.push(created);
    }
    dialog.value = false;
  } catch (e: unknown) {
    const err = e as Record<string, unknown>;
    const resp = err?.response as Record<string, unknown> | undefined;
    const data = resp?.data as Record<string, unknown> | undefined;
    formError.value = (data?.message as string) ?? (data?.error as string) ?? "Save failed.";
  } finally {
    saving.value = false;
  }
}

async function confirmDelete() {
  if (!deleteTarget.value) return;
  saving.value = true;
  deleteError.value = "";
  try {
    await lobApi.remove(deleteTarget.value.id);
    items.value = items.value.filter((i) => i.id !== deleteTarget.value!.id);
    deleteDialog.value = false;
    deleteTarget.value = null;
  } catch (e: unknown) {
    const err = e as Record<string, unknown>;
    const resp = err?.response as Record<string, unknown> | undefined;
    const data = resp?.data as Record<string, unknown> | undefined;
    deleteError.value =
      (data?.message as string) ?? (data?.error as string) ?? "Failed to delete line of business.";
  } finally {
    saving.value = false;
  }
}

onMounted(() => {
  void fetchItems();
  void fetchRewriteForms();
});

onActivated(() => {
  if (firstActivation) {
    firstActivation = false;
    return;
  }
  void fetchItems();
  void fetchRewriteForms();
});
</script>
