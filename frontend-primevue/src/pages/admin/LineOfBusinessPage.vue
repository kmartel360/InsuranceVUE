<template>
  <div class="space-y-6">
    <!-- Page header -->
    <div class="flex items-start justify-between">
      <div>
        <h2 class="text-xl font-semibold text-surface-900 m-0">Lines of Business</h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">
          Manage available line of business types and their default commission rates.
        </p>
      </div>
      <Button label="New Line of Business" icon="pi pi-plus" @click="openNew" />
    </div>

    <!-- Search + table -->
    <Card class="!shadow-sm">
      <template #content>
        <div class="mb-4">
          <IconField>
            <InputIcon class="pi pi-search" />
            <InputText v-model="search" placeholder="Search by name or raw LOBs…" class="w-80" />
          </IconField>
        </div>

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
          empty-message="No lines of business found."
        >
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
                v-else-if="data.coverage_template_id"
                :value="`${data.coverage_template_name ?? 'Custom'} (admin built)`"
                severity="secondary"
              />
              <span v-else class="text-surface-300">—</span>
            </template>
          </Column>

          <Column
            field="commission_rate"
            header="Commission Rate"
            sortable
            style="text-align: right"
          >
            <template #body="{ data }">
              <span
                v-if="data.commission_rate !== null"
                class="text-sm font-semibold text-surface-900"
              >
                {{ (data.commission_rate * 100).toFixed(2) }}%
              </span>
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

          <Column header="" style="width: 90px; text-align: center">
            <template #body="{ data }">
              <div class="flex items-center justify-center gap-1">
                <Button
                  icon="pi pi-pencil"
                  text
                  rounded
                  size="small"
                  v-tooltip="'Edit'"
                  @click="openEdit(data)"
                />
                <Button
                  icon="pi pi-trash"
                  text
                  rounded
                  size="small"
                  severity="danger"
                  v-tooltip="'Delete'"
                  @click="openDelete(data)"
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
      :header="editingId ? 'Edit Line of Business' : 'New Line of Business'"
      modal
      :style="{ width: '560px' }"
    >
      <div v-if="formError" class="mb-4 p-3 rounded-lg bg-red-50 border border-red-200">
        <p class="text-sm text-red-700 m-0">{{ formError }}</p>
      </div>

      <div class="grid grid-cols-2 gap-4">
        <div class="col-span-2 flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Name *</label
          >
          <InputText
            v-model="form.name"
            placeholder="e.g. Commercial General Liability"
            :class="{ 'p-invalid': nameError }"
          />
          <small v-if="nameError" class="text-red-500">{{ nameError }}</small>
        </div>

        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Commission Rate</label
          >
          <InputText
            v-model="form.commission_rate"
            type="number"
            step="0.0001"
            min="0"
            max="1"
            placeholder="e.g. 0.1500"
          />
          <small class="text-surface-400">Enter as decimal (0.15 = 15%)</small>
        </div>

        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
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
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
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
          <small class="text-surface-400"
            >Admin-built templates route straight to the v2 coverage page.</small
          >
          <small v-if="rewriteFormsError" class="text-red-600" role="alert">
            {{ rewriteFormsError }}
          </small>
        </div>

        <div class="flex items-center gap-3">
          <ToggleSwitch v-model="form.is_active" input-id="is_active" />
          <label for="is_active" class="text-sm text-surface-700">Active</label>
        </div>

        <div class="col-span-2 flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Raw LOBs</label
          >
          <InputText v-model="form.raw_lobs" placeholder="Comma-separated raw values" />
          <small class="text-surface-400">Used to match insurer statement import data</small>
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
      header="Delete Line of Business"
      modal
      :style="{ width: '420px' }"
    >
      <p class="text-sm text-surface-700 m-0">
        Are you sure you want to delete <strong>{{ deleteTarget?.name }}</strong
        >? This cannot be undone.
      </p>
      <template #footer>
        <Button label="Cancel" text @click="deleteDialog = false" :disabled="saving" />
        <Button label="Delete" severity="danger" :loading="saving" @click="confirmDelete" />
      </template>
    </Dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from "vue";
import { lobApi, type LineOfBusiness } from "@/services/organizationsApi";
import { commercialWizardApi, type CoverageTemplate } from "@/services/commercialWizardApi";
import { formsApi, type FormSummary } from "@/modules/coverage-builder-rewrite/services/formsApi";

import Button from "primevue/button";
import Card from "primevue/card";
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

const items = ref<LineOfBusiness[]>([]);
const loading = ref(false);
const search = ref("");
const coverageTemplates = ref<CoverageTemplate[]>([]);
const rewriteForms = ref<FormSummary[]>([]);
const rewriteFormsError = ref("");

const dialog = ref(false);
const deleteDialog = ref(false);
const saving = ref(false);
const editingId = ref<number | null>(null);
const deleteTarget = ref<LineOfBusiness | null>(null);

const formError = ref("");
const nameError = ref("");

const defaultForm = () => ({
  name: "",
  commission_rate: "",
  raw_lobs: "",
  is_active: true,
  business_segment: null as "personal" | "commercial" | null,
  coverage_type: null as "auto" | "home" | "commercial" | null,
  coverage_template_id: null as number | null,
  coverage_builder_rewrite_form_id: null as number | null,
});

const form = ref(defaultForm());

// ─── Options ──────────────────────────────────────────────────────────────────

const segmentOptions = [
  { label: "Personal Lines", value: "personal" },
  { label: "Commercial Lines", value: "commercial" },
];

// Combined "Coverage Form" options: the two hardcoded coded forms, plus every
// active admin-built CoverageTemplate (prefixed so its value is unambiguous).
const coverageOptions = computed(() => [
  {
    group: "Coded Forms",
    items: [
      { label: "Auto Coverage Form", value: "auto" },
      { label: "Home Coverage Form", value: "home" },
      { label: "Commercial Coverage Form", value: "commercial" },
    ],
  },
  {
    group: "Admin-Built Templates",
    items: coverageTemplates.value.map((t) => ({
      label: `${t.name} (admin built)`,
      value: `template:${t.id}`,
    })),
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

// Bridges the combined select value to/from form.coverage_type + form.coverage_template_id
const coverageFormValue = computed<string | null>({
  get() {
    if (form.value.coverage_template_id) return `template:${form.value.coverage_template_id}`;
    if (form.value.coverage_builder_rewrite_form_id)
      return `rewrite-form:${form.value.coverage_builder_rewrite_form_id}`;
    return form.value.coverage_type;
  },
  set(val) {
    if (val && val.startsWith("template:")) {
      form.value.coverage_type = null;
      form.value.coverage_template_id = Number(val.slice("template:".length));
      form.value.coverage_builder_rewrite_form_id = null;
    } else if (val && val.startsWith("rewrite-form:")) {
      form.value.coverage_type = null;
      form.value.coverage_template_id = null;
      form.value.coverage_builder_rewrite_form_id = Number(val.slice("rewrite-form:".length));
    } else {
      form.value.coverage_type = val as "auto" | "home" | "commercial" | null;
      form.value.coverage_template_id = null;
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
  try {
    items.value = await lobApi.list();
  } finally {
    loading.value = false;
  }
}

async function fetchCoverageTemplates() {
  try {
    const res = await commercialWizardApi.getCoverageTemplates({ is_active: true });
    coverageTemplates.value = res.data.application_types;
  } catch {
    // silent — Coverage Form select just won't offer admin-built templates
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
    commission_rate: item.commission_rate !== null ? String(item.commission_rate) : "",
    raw_lobs: item.raw_lobs ?? "",
    is_active: item.is_active,
    business_segment: item.business_segment,
    coverage_type: item.coverage_type,
    coverage_template_id: item.coverage_template_id,
    coverage_builder_rewrite_form_id: item.coverage_builder_rewrite_form_id ?? null,
  };
  formError.value = "";
  nameError.value = "";
  dialog.value = true;
}

function openDelete(item: LineOfBusiness) {
  deleteTarget.value = item;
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

  const payload: Omit<LineOfBusiness, "id"> = {
    name: form.value.name.trim(),
    commission_rate:
      form.value.commission_rate === "" ? null : parseFloat(form.value.commission_rate as string),
    raw_lobs: form.value.raw_lobs.trim() || null,
    is_active: form.value.is_active,
    ...(form.value.business_segment
      ? { business_segment: form.value.business_segment }
      : { business_segment: null }),
    ...(form.value.coverage_type
      ? { coverage_type: form.value.coverage_type }
      : { coverage_type: null }),
    coverage_template_id: form.value.coverage_template_id,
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
    formError.value = (data?.error as string) ?? (data?.message as string) ?? "Save failed.";
  } finally {
    saving.value = false;
  }
}

async function confirmDelete() {
  if (!deleteTarget.value) return;
  saving.value = true;
  try {
    await lobApi.remove(deleteTarget.value.id);
    items.value = items.value.filter((i) => i.id !== deleteTarget.value!.id);
    deleteDialog.value = false;
    deleteTarget.value = null;
  } catch {
    // silent — user can retry
  } finally {
    saving.value = false;
  }
}

onMounted(() => {
  fetchItems();
  fetchCoverageTemplates();
  fetchRewriteForms();
});
</script>
