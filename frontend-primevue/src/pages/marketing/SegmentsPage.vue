<template>
  <div class="flex flex-col gap-5">
    <!-- Header -->
    <div class="flex items-center justify-between">
      <div>
        <h2 class="text-xl font-semibold text-surface-900 m-0">Audience Segments</h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">
          Define saved audience filters to target clients in campaigns
        </p>
      </div>
      <Button label="New Segment" icon="pi pi-plus" @click="openCreate" />
    </div>

    <!-- Table -->
    <Card>
      <template #content>
        <DataTable :value="segments" size="small" :loading="loading" data-key="id">
          <template #empty><span class="text-sm text-surface-500">No segments yet.</span></template>
          <Column field="name" header="Name">
            <template #body="{ data }">
              <span class="text-sm font-semibold text-surface-900">{{ data.name }}</span>
            </template>
          </Column>
          <Column field="description" header="Description">
            <template #body="{ data }">
              <span class="text-sm text-surface-500">{{ data.description ?? "—" }}</span>
            </template>
          </Column>
          <Column field="client_count" header="Clients" style="width: 100px; text-align: right">
            <template #body="{ data }">
              <span class="text-sm text-surface-700">{{ data.client_count ?? "…" }}</span>
            </template>
          </Column>
          <Column header="" style="width: 120px; text-align: right">
            <template #body="{ data }">
              <div class="flex gap-1 justify-end">
                <Button
                  icon="pi pi-eye"
                  text
                  rounded
                  size="small"
                  title="Preview"
                  @click="openPreview(data)"
                />
                <Button
                  icon="pi pi-pencil"
                  text
                  rounded
                  size="small"
                  title="Edit"
                  :disabled="data.is_system"
                  @click="openEdit(data)"
                />
                <Button
                  icon="pi pi-trash"
                  text
                  rounded
                  size="small"
                  severity="danger"
                  title="Delete"
                  :disabled="data.is_system"
                  @click="confirmDelete(data)"
                />
              </div>
            </template>
          </Column>
        </DataTable>
      </template>
    </Card>

    <!-- Create/Edit dialog -->
    <Dialog
      v-model:visible="showDialog"
      :header="editingId ? 'Edit Segment' : 'New Segment'"
      :style="{ width: '560px' }"
      modal
    >
      <div class="flex flex-col gap-4 pt-2">
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Name</label
          >
          <InputText v-model="form.name" class="w-full" placeholder="e.g. Renewing in 90 Days" />
        </div>
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Description</label
          >
          <Textarea
            v-model="form.description"
            rows="2"
            class="w-full"
            placeholder="Optional description"
          />
        </div>

        <!-- Filter rules -->
        <div>
          <div class="flex items-center justify-between mb-2">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
              >Filter Rules</label
            >
            <Button label="Add Rule" icon="pi pi-plus" text size="small" @click="addRule" />
          </div>
          <div v-if="form.rules.length === 0" class="text-sm text-surface-400 py-2">
            No rules — all clients will match.
          </div>
          <div v-for="(rule, idx) in form.rules" :key="idx" class="flex gap-2 mb-2 items-center">
            <Select
              v-model="rule.field"
              :options="fieldOptions"
              option-label="label"
              option-value="value"
              class="flex-1"
              placeholder="Field"
              @change="rule.value = ''"
            />
            <Select
              v-model="rule.op"
              :options="opOptionsFor(rule.field)"
              option-label="label"
              option-value="value"
              class="w-28"
              placeholder="Op"
            />
            <InputText v-model="rule.value as string" class="flex-1" placeholder="Value" />
            <Button
              icon="pi pi-times"
              text
              rounded
              size="small"
              severity="danger"
              @click="removeRule(idx)"
            />
          </div>
          <div class="text-xs text-surface-400 mt-1">
            <strong>expiry_days</strong> lte 90 = policies expiring within 90 days.
            <strong>policy_status</strong> eq active. <strong>customer_type</strong> eq
            personal/commercial. <strong>is_prospect</strong> eq true/false.
            <strong>lifecycle_status</strong> eq new/contacted/quoted/won/lost/client.
            <strong>source</strong> eq referral/cold_call/web/walk_in/other. Marketing
            opt-outs (do-not-solicit) are always excluded automatically.
          </div>
        </div>
      </div>
      <template #footer>
        <Button label="Cancel" severity="secondary" @click="showDialog = false" />
        <Button label="Save" icon="pi pi-check" :loading="saving" @click="save" />
      </template>
    </Dialog>

    <!-- Preview dialog -->
    <Dialog
      v-model:visible="showPreview"
      :header="`Preview: ${previewSegmentName}`"
      :style="{ width: '700px' }"
      modal
    >
      <div class="mb-3">
        <span class="text-sm text-surface-500">
          <strong class="text-surface-900">{{ previewData?.total ?? 0 }}</strong> matching clients
          (showing first 100)
        </span>
      </div>
      <DataTable :value="previewData?.preview ?? []" size="small" :loading="previewLoading">
        <Column field="display_name" header="Name">
          <template #body="{ data }">
            <span class="text-sm font-semibold text-surface-900">{{ data.display_name }}</span>
          </template>
        </Column>
        <Column field="primary_email" header="Primary Email">
          <template #body="{ data }">
            <span class="text-sm text-surface-700">{{ data.primary_email ?? "—" }}</span>
          </template>
        </Column>
        <Column field="email_count" header="# Emails" style="width: 90px">
          <template #body="{ data }">
            <span class="text-sm text-surface-700">{{ data.email_count }}</span>
          </template>
        </Column>
      </DataTable>
      <template #footer>
        <Button label="Close" severity="secondary" @click="showPreview = false" />
      </template>
    </Dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from "vue";
import { useConfirm } from "primevue/useconfirm";
import { useToast } from "primevue/usetoast";
import Card from "primevue/card";
import Button from "primevue/button";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import Dialog from "primevue/dialog";
import InputText from "primevue/inputtext";
import Textarea from "primevue/textarea";
import Select from "primevue/select";
import {
  segmentsApi,
  type MarketingSegment,
  type SegmentRule,
  type SegmentPreview,
} from "@/services/marketingApi";

const confirm = useConfirm();
const toast = useToast();

const segments = ref<MarketingSegment[]>([]);
const loading = ref(false);
const saving = ref(false);
const showDialog = ref(false);
const editingId = ref<number | null>(null);

const form = ref<{
  name: string;
  description: string;
  rules: Array<SegmentRule & { value: string }>;
}>({
  name: "",
  description: "",
  rules: [],
});

const showPreview = ref(false);
const previewLoading = ref(false);
const previewSegmentName = ref("");
const previewData = ref<SegmentPreview | null>(null);

const fieldOptions = [
  { label: "Customer Type", value: "customer_type" },
  { label: "Province", value: "province" },
  { label: "Active", value: "active" },
  { label: "Policy Status", value: "policy_status" },
  { label: "Line of Business ID", value: "lob_id" },
  { label: "Expiry Days", value: "expiry_days" },
  { label: "Is Prospect", value: "is_prospect" },
  { label: "Lifecycle Status", value: "lifecycle_status" },
  { label: "Prospect Stage", value: "prospect_stage" },
  { label: "Source", value: "source" },
];

function opOptionsFor(field: string) {
  if (field === "expiry_days")
    return [
      { label: "≤ (within)", value: "lte" },
      { label: "≥ (at least)", value: "gte" },
      { label: "= (exact)", value: "eq" },
    ];
  if (field === "active" || field === "is_prospect") return [{ label: "=", value: "eq" }];
  return [
    { label: "=", value: "eq" },
    { label: "≠", value: "neq" },
  ];
}

async function load() {
  loading.value = true;
  try {
    segments.value = await segmentsApi.list();
  } finally {
    loading.value = false;
  }
}

function openCreate() {
  editingId.value = null;
  form.value = { name: "", description: "", rules: [] };
  showDialog.value = true;
}

function openEdit(seg: MarketingSegment) {
  editingId.value = seg.id;
  form.value = {
    name: seg.name,
    description: seg.description ?? "",
    rules: (seg.filters.rules ?? []).map((r) => ({ ...r, value: String(r.value) })) as Array<
      SegmentRule & { value: string }
    >,
  };
  showDialog.value = true;
}

function addRule() {
  form.value.rules.push({ field: "customer_type", op: "eq", value: "" });
}

function removeRule(idx: number) {
  form.value.rules.splice(idx, 1);
}

async function save() {
  if (!form.value.name.trim()) {
    toast.add({ severity: "warn", summary: "Name required", life: 3000 });
    return;
  }
  saving.value = true;
  try {
    const payload = {
      name: form.value.name.trim(),
      description: form.value.description,
      filters: { rules: form.value.rules.map((r) => ({ ...r })) },
    };
    if (editingId.value) {
      await segmentsApi.update(editingId.value, payload);
      toast.add({ severity: "success", summary: "Segment updated", life: 3000 });
    } else {
      await segmentsApi.create(payload);
      toast.add({ severity: "success", summary: "Segment created", life: 3000 });
    }
    showDialog.value = false;
    await load();
  } catch {
    toast.add({ severity: "error", summary: "Save failed", life: 4000 });
  } finally {
    saving.value = false;
  }
}

function confirmDelete(seg: MarketingSegment) {
  confirm.require({
    message: `Delete segment "${seg.name}"?`,
    header: "Confirm Delete",
    icon: "pi pi-trash",
    rejectLabel: "Cancel",
    acceptLabel: "Delete",
    acceptClass: "p-button-danger",
    accept: async () => {
      try {
        await segmentsApi.delete(seg.id);
        toast.add({ severity: "success", summary: "Segment deleted", life: 3000 });
        await load();
      } catch {
        toast.add({ severity: "error", summary: "Delete failed", life: 4000 });
      }
    },
  });
}

async function openPreview(seg: MarketingSegment) {
  previewSegmentName.value = seg.name;
  previewData.value = null;
  showPreview.value = true;
  previewLoading.value = true;
  try {
    previewData.value = await segmentsApi.preview(seg.id);
  } finally {
    previewLoading.value = false;
  }
}

onMounted(load);
</script>
