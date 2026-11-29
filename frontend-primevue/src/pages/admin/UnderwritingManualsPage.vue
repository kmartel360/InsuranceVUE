<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import Button from "primevue/button";
import Checkbox from "primevue/checkbox";
import Dialog from "primevue/dialog";
import InputText from "primevue/inputtext";
import Message from "primevue/message";
import Select from "primevue/select";
import Skeleton from "primevue/skeleton";
import Tag from "primevue/tag";
import Textarea from "primevue/textarea";
import { useConfirm } from "primevue/useconfirm";
import { useToast } from "primevue/usetoast";
import {
  insuranceCompaniesApi,
  type InsuranceCompany,
} from "@/services/insuranceCompaniesApi";
import {
  UNDERWRITING_LINE_OPTIONS,
  underwritingManualsApi,
  type UnderwritingLineCategory,
  type UnderwritingManual,
  type UnderwritingManualSummary,
  type UnderwritingUntrackedFile,
} from "@/services/underwritingManualsApi";
import { formatDate } from "@/utils/formatters";
import { viewNative } from "@/utils/native";

let toast: ReturnType<typeof useToast> | null = null;
try {
  toast = useToast();
} catch {
  toast = null;
}

let confirm: ReturnType<typeof useConfirm> | null = null;
try {
  confirm = useConfirm();
} catch {
  confirm = null;
}

const loading = ref(true);
const error = ref("");
const manuals = ref<UnderwritingManual[]>([]);
const untrackedFiles = ref<UnderwritingUntrackedFile[]>([]);
const summary = ref<UnderwritingManualSummary | null>(null);
const companies = ref<InsuranceCompany[]>([]);

const scanning = ref(false);
const reindexing = ref(false);
const busyId = ref<number | null>(null);

// Filters
const searchQuery = ref("");
const carrierFilter = ref<string>("all");
const lineFilter = ref<"all" | UnderwritingLineCategory>("all");
const statusFilter = ref<"all" | "active" | "inactive">("all");

// Upload modal
const showUploadDialog = ref(false);
const uploadFile = ref<File | null>(null);
const uploadCompanyId = ref<number | null>(null);
const uploadCarrierName = ref("");
const uploadLine = ref<UnderwritingLineCategory>("personal_auto");
const uploadTitle = ref("");
const uploadEdition = ref("");
const uploadEffectiveDate = ref("");
const uploadNotes = ref("");
const uploadSubmitting = ref(false);
const uploadError = ref("");

// Edit modal
const showEditDialog = ref(false);
const editTarget = ref<UnderwritingManual | null>(null);
const editCompanyId = ref<number | null>(null);
const editCarrierName = ref("");
const editLine = ref<UnderwritingLineCategory>("personal_auto");
const editTitle = ref("");
const editEdition = ref("");
const editEffectiveDate = ref("");
const editIsActive = ref(true);
const editNotes = ref("");
const editSubmitting = ref(false);
const editError = ref("");

// Replace PDF modal
const showReplaceDialog = ref(false);
const replaceTarget = ref<UnderwritingManual | null>(null);
const replaceFile = ref<File | null>(null);
const replaceEdition = ref("");
const replaceEffectiveDate = ref("");
const replaceSubmitting = ref(false);
const replaceError = ref("");

const lineOptions = UNDERWRITING_LINE_OPTIONS.map((o) => ({ ...o }));
const lineFilterOptions: Array<{ label: string; value: "all" | UnderwritingLineCategory }> = [
  { label: "All Lines", value: "all" },
  ...lineOptions,
];
const statusFilterOptions: Array<{ label: string; value: "all" | "active" | "inactive" }> = [
  { label: "All Statuses", value: "all" },
  { label: "Active", value: "active" },
  { label: "Inactive", value: "inactive" },
];

const carrierFilterOptions = computed<Array<{ label: string; value: string }>>(() => {
  const names = Array.from(new Set(manuals.value.map((m) => m.carrier_name))).sort((a, b) =>
    a.localeCompare(b),
  );
  return [{ label: "All Carriers", value: "all" }, ...names.map((n) => ({ label: n, value: n }))];
});

const companySelectOptions = computed<Array<{ label: string; value: number }>>(() =>
  companies.value.map((c) => ({ label: c.name, value: c.id })),
);

const filteredManuals = computed(() => {
  const q = searchQuery.value.trim().toLowerCase();
  return manuals.value.filter((row) => {
    if (carrierFilter.value !== "all" && row.carrier_name !== carrierFilter.value) return false;
    if (lineFilter.value !== "all" && row.line_category !== lineFilter.value) return false;
    if (statusFilter.value === "active" && !row.is_active) return false;
    if (statusFilter.value === "inactive" && row.is_active) return false;
    if (!q) return true;
    return [
      row.carrier_name,
      row.insurance_company_name,
      row.line_category_label,
      row.title,
      row.edition,
      row.original_filename,
      row.notes,
    ]
      .filter(Boolean)
      .join(" ")
      .toLowerCase()
      .includes(q);
  });
});

function lineSeverity(line: UnderwritingLineCategory): "info" | "success" | "warn" | "contrast" | "secondary" {
  if (line === "personal_auto") return "info";
  if (line === "property") return "success";
  if (line === "commercial_auto") return "warn";
  if (line === "commercial_property") return "contrast";
  return "secondary";
}

function formatBytes(bytes: number | null): string {
  if (!bytes || bytes <= 0) return "—";
  if (bytes >= 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  return `${Math.round(bytes / 1024)} KB`;
}

function extractApiError(cause: unknown, fallback: string): string {
  const resp = cause as { response?: { data?: { message?: string; error?: string } } };
  return resp.response?.data?.message ?? resp.response?.data?.error ?? fallback;
}

async function load() {
  loading.value = true;
  error.value = "";
  try {
    const [data, companyRows] = await Promise.all([
      underwritingManualsApi.list(),
      insuranceCompaniesApi.list().catch(() => [] as InsuranceCompany[]),
    ]);
    manuals.value = data.manuals;
    untrackedFiles.value = data.untracked_files;
    summary.value = data.summary;
    companies.value = companyRows;
  } catch (cause) {
    error.value = extractApiError(cause, "Could not load underwriting manuals.");
  } finally {
    loading.value = false;
  }
}

onMounted(() => {
  void load();
});

async function handleScanFolder() {
  if (scanning.value) return;
  scanning.value = true;
  try {
    const res = await underwritingManualsApi.scan();
    toast?.add({
      severity: "success",
      summary: "Folder imported",
      detail: `Registered ${res.imported_count} manual${res.imported_count === 1 ? "" : "s"} and refreshed the AI search index.`,
      life: 5000,
    });
    await load();
  } catch (cause) {
    toast?.add({
      severity: "error",
      summary: "Scan failed",
      detail: extractApiError(cause, "Could not import untracked PDFs."),
      life: 6000,
    });
  } finally {
    scanning.value = false;
  }
}

async function handleReindex() {
  if (reindexing.value) return;
  reindexing.value = true;
  try {
    const stats = await underwritingManualsApi.reindex();
    toast?.add({
      severity: "success",
      summary: "Index rebuilt",
      detail: `Indexed ${stats.active_manuals ?? 0} active manuals (${stats.total_pages ?? 0} pages, ${stats.total_chunks ?? 0} chunks).`,
      life: 5000,
    });
    await load();
  } catch (cause) {
    toast?.add({
      severity: "error",
      summary: "Rebuild failed",
      detail: extractApiError(cause, "Could not rebuild search index."),
      life: 6000,
    });
  } finally {
    reindexing.value = false;
  }
}

function openUploadDialog() {
  uploadFile.value = null;
  uploadCompanyId.value = null;
  uploadCarrierName.value = "";
  uploadLine.value = "personal_auto";
  uploadTitle.value = "";
  uploadEdition.value = "";
  uploadEffectiveDate.value = "";
  uploadNotes.value = "";
  uploadError.value = "";
  showUploadDialog.value = true;
}

function onUploadFileSelect(event: Event) {
  const input = event.target as HTMLInputElement;
  const picked = input.files?.[0] ?? null;
  uploadFile.value = picked;
  if (picked && !uploadTitle.value.trim()) {
    uploadTitle.value = picked.name.replace(/\.pdf$/i, "").replace(/[_\-]+/g, " ").trim();
  }
}

function onUploadCompanyChange(companyId: number | null) {
  uploadCompanyId.value = companyId;
  if (companyId !== null) {
    const found = companies.value.find((c) => c.id === companyId);
    if (found && !uploadCarrierName.value.trim()) {
      uploadCarrierName.value = found.name;
    }
  }
}

async function submitUpload() {
  if (!uploadFile.value) {
    uploadError.value = "Choose a PDF manual to upload.";
    return;
  }
  if (!uploadCompanyId.value && !uploadCarrierName.value.trim()) {
    uploadError.value = "Select an insurance company or enter a carrier name.";
    return;
  }
  uploadSubmitting.value = true;
  uploadError.value = "";
  try {
    await underwritingManualsApi.upload(uploadFile.value, {
      insurance_company_id: uploadCompanyId.value,
      carrier_name: uploadCarrierName.value.trim() || null,
      line_category: uploadLine.value,
      title: uploadTitle.value.trim() || null,
      edition: uploadEdition.value.trim() || null,
      effective_date: uploadEffectiveDate.value.trim() || null,
      is_active: true,
      notes: uploadNotes.value.trim() || null,
    });
    showUploadDialog.value = false;
    toast?.add({
      severity: "success",
      summary: "Manual uploaded",
      detail: "Underwriting manual uploaded and indexed for the AI Assistant.",
      life: 5000,
    });
    await load();
  } catch (cause) {
    uploadError.value = extractApiError(cause, "Could not upload underwriting manual.");
  } finally {
    uploadSubmitting.value = false;
  }
}

function openEditDialog(row: UnderwritingManual) {
  editTarget.value = row;
  editCompanyId.value = row.insurance_company_id;
  editCarrierName.value = row.carrier_name;
  editLine.value = row.line_category;
  editTitle.value = row.title;
  editEdition.value = row.edition ?? "";
  editEffectiveDate.value = row.effective_date ?? "";
  editIsActive.value = row.is_active;
  editNotes.value = row.notes ?? "";
  editError.value = "";
  showEditDialog.value = true;
}

async function submitEdit() {
  const target = editTarget.value;
  if (!target || editSubmitting.value) return;
  if (!editTitle.value.trim() || !editCarrierName.value.trim()) {
    editError.value = "Carrier name and title are required.";
    return;
  }
  editSubmitting.value = true;
  editError.value = "";
  try {
    await underwritingManualsApi.update(target.id, {
      insurance_company_id: editCompanyId.value,
      carrier_name: editCarrierName.value.trim(),
      line_category: editLine.value,
      title: editTitle.value.trim(),
      edition: editEdition.value.trim() || null,
      effective_date: editEffectiveDate.value.trim() || null,
      is_active: editIsActive.value,
      notes: editNotes.value.trim() || null,
    });
    showEditDialog.value = false;
    toast?.add({
      severity: "success",
      summary: "Manual updated",
      detail: "Metadata saved and AI Assistant index updated.",
      life: 4000,
    });
    await load();
  } catch (cause) {
    editError.value = extractApiError(cause, "Could not update manual metadata.");
  } finally {
    editSubmitting.value = false;
  }
}

function openReplaceDialog(row: UnderwritingManual) {
  replaceTarget.value = row;
  replaceFile.value = null;
  replaceEdition.value = row.edition ?? "";
  replaceEffectiveDate.value = row.effective_date ?? "";
  replaceError.value = "";
  showReplaceDialog.value = true;
}

function onReplaceFileSelect(event: Event) {
  const input = event.target as HTMLInputElement;
  replaceFile.value = input.files?.[0] ?? null;
}

async function submitReplace() {
  const target = replaceTarget.value;
  if (!target || !replaceFile.value || replaceSubmitting.value) {
    replaceError.value = "Choose a replacement PDF file.";
    return;
  }
  replaceSubmitting.value = true;
  replaceError.value = "";
  try {
    await underwritingManualsApi.replaceFile(target.id, replaceFile.value, {
      edition: replaceEdition.value.trim() || null,
      effective_date: replaceEffectiveDate.value.trim() || null,
    });
    showReplaceDialog.value = false;
    toast?.add({
      severity: "success",
      summary: "PDF replaced",
      detail: "New edition saved and reindexed for the AI Assistant.",
      life: 5000,
    });
    await load();
  } catch (cause) {
    replaceError.value = extractApiError(cause, "Could not replace PDF file.");
  } finally {
    replaceSubmitting.value = false;
  }
}

async function toggleActive(row: UnderwritingManual) {
  if (busyId.value !== null) return;
  busyId.value = row.id;
  try {
    await underwritingManualsApi.update(row.id, { is_active: !row.is_active });
    await load();
  } catch (cause) {
    toast?.add({
      severity: "error",
      summary: "Update failed",
      detail: extractApiError(cause, "Could not change manual status."),
      life: 5000,
    });
  } finally {
    busyId.value = null;
  }
}

async function openPdf(row: UnderwritingManual) {
  if (busyId.value !== null) return;
  busyId.value = row.id;
  try {
    const blob = await underwritingManualsApi.fetchPdfBlob(row.id, false);
    await viewNative(row.original_filename || `${row.title}.pdf`, blob);
  } catch (cause) {
    toast?.add({
      severity: "error",
      summary: "Could not open PDF",
      detail: extractApiError(cause, "The manual PDF could not be opened."),
      life: 5000,
    });
  } finally {
    busyId.value = null;
  }
}

function confirmDelete(row: UnderwritingManual) {
  const doDelete = async () => {
    busyId.value = row.id;
    try {
      await underwritingManualsApi.delete(row.id);
      toast?.add({
        severity: "success",
        summary: "Manual deleted",
        detail: `${row.title} removed from storage and search index.`,
        life: 4000,
      });
      await load();
    } catch (cause) {
      toast?.add({
        severity: "error",
        summary: "Delete failed",
        detail: extractApiError(cause, "Could not delete underwriting manual."),
        life: 5000,
      });
    } finally {
      busyId.value = null;
    }
  };

  if (confirm) {
    confirm.require({
      header: "Delete Underwriting Manual",
      message: `Remove "${row.title}" (${row.carrier_name} · ${row.line_category_label}) and delete its PDF file?`,
      icon: "pi pi-exclamation-triangle",
      acceptProps: { label: "Delete", severity: "danger" },
      rejectProps: { label: "Cancel", severity: "secondary", outlined: true },
      accept: () => {
        void doDelete();
      },
    });
  } else {
    void doDelete();
  }
}
</script>

<template>
  <div class="space-y-4" data-testid="underwriting-manuals-page">
    <!-- Page Header -->
    <header class="flex flex-wrap items-center justify-between gap-3">
      <div class="min-w-0">
        <h2 class="m-0 text-xl font-semibold tracking-tight text-surface-900">
          Underwriting Manuals
        </h2>
        <p class="m-0 mt-0.5 text-sm text-surface-500">
          Manage carrier Auto, Property, and Commercial underwriting manuals indexed by the Broker
          AI Assistant.
        </p>
      </div>
      <div class="flex flex-wrap items-center gap-2">
        <Button
          label="Rebuild Index"
          icon="pi pi-refresh"
          severity="secondary"
          outlined
          size="small"
          :loading="reindexing"
          data-testid="uw-reindex-btn"
          @click="handleReindex"
        />
        <Button
          label="Upload Manual"
          icon="pi pi-upload"
          size="small"
          data-testid="uw-upload-btn"
          @click="openUploadDialog"
        />
      </div>
    </header>

    <!-- Summary KPI Strip -->
    <div
      v-if="summary"
      class="grid grid-cols-2 gap-3 lg:grid-cols-4"
      data-testid="uw-summary-strip"
    >
      <div class="im-panel p-3.5">
        <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Active Manuals
        </div>
        <div class="mt-1 text-xl font-bold tabular-nums text-surface-900">
          {{ summary.active_manuals }}
          <span class="text-xs font-normal text-surface-500">/ {{ summary.total_manuals }}</span>
        </div>
      </div>
      <div class="im-panel p-3.5">
        <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Indexed Pages
        </div>
        <div class="mt-1 text-xl font-bold tabular-nums text-surface-900">
          {{ summary.total_pages.toLocaleString() }}
        </div>
      </div>
      <div class="im-panel p-3.5">
        <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Search Chunks
        </div>
        <div class="mt-1 text-xl font-bold tabular-nums text-surface-900">
          {{ summary.total_chunks.toLocaleString() }}
        </div>
      </div>
      <div class="im-panel p-3.5">
        <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Untracked in Folder
        </div>
        <div class="mt-1 text-xl font-bold tabular-nums text-surface-900">
          {{ summary.untracked_count }}
        </div>
      </div>
    </div>

    <!-- Untracked Folder Import Banner -->
    <Message
      v-if="untrackedFiles.length > 0"
      severity="info"
      :closable="false"
      data-testid="uw-untracked-banner"
    >
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div class="space-y-0.5 text-xs">
          <div class="font-semibold">
            {{ untrackedFiles.length }} PDF
            {{ untrackedFiles.length === 1 ? "manual" : "manuals" }} found in
            <code>docs/uw/</code> not yet registered in the dashboard
          </div>
          <div>
            Click Import to register them with auto-detected carriers and lines so you can edit,
            categorize, and manage them here.
          </div>
        </div>
        <Button
          :label="`Import ${untrackedFiles.length} PDF${untrackedFiles.length === 1 ? '' : 's'}`"
          icon="pi pi-folder-open"
          size="small"
          severity="info"
          :loading="scanning"
          data-testid="uw-scan-btn"
          @click="handleScanFolder"
        />
      </div>
    </Message>

    <Message v-if="error" severity="error" :closable="false">{{ error }}</Message>

    <!-- Filters Bar -->
    <div class="im-panel p-3 flex flex-wrap items-center gap-2">
      <InputText
        v-model="searchQuery"
        placeholder="Search carrier, title, edition, or filename..."
        size="small"
        class="w-64"
        data-testid="uw-search-input"
      />
      <Select
        v-model="carrierFilter"
        :options="carrierFilterOptions"
        option-label="label"
        option-value="value"
        size="small"
        class="w-44"
        data-testid="uw-carrier-filter"
      />
      <Select
        v-model="lineFilter"
        :options="lineFilterOptions"
        option-label="label"
        option-value="value"
        size="small"
        class="w-52"
        data-testid="uw-line-filter"
      />
      <Select
        v-model="statusFilter"
        :options="statusFilterOptions"
        option-label="label"
        option-value="value"
        size="small"
        class="w-36"
      />
    </div>

    <!-- Loading / Empty / List -->
    <div v-if="loading" class="space-y-2">
      <Skeleton height="4.5rem" />
      <Skeleton height="4.5rem" />
    </div>

    <div
      v-else-if="filteredManuals.length === 0"
      class="im-panel p-8 text-center"
      data-testid="uw-empty-state"
    >
      <i class="pi pi-book text-2xl text-surface-400 mb-2 block" aria-hidden="true" />
      <p class="m-0 text-sm font-medium text-surface-700">
        {{
          manuals.length === 0
            ? "No underwriting manuals registered yet."
            : "No manuals match your current filters."
        }}
      </p>
      <p v-if="manuals.length === 0" class="m-0 mt-1 text-xs text-surface-500">
        Upload a carrier Auto, Property, or Commercial manual PDF above, or click Import if you
        already placed PDFs in <code>docs/uw/</code>.
      </p>
    </div>

    <div v-else class="space-y-2" data-testid="uw-manual-list">
      <div
        v-for="row in filteredManuals"
        :key="row.id"
        class="im-panel p-3.5 transition-colors hover:border-surface-300"
        :class="{ 'opacity-65': !row.is_active }"
        data-testid="uw-manual-card"
      >
        <div class="flex flex-wrap items-start justify-between gap-3">
          <div class="min-w-0 flex-1 space-y-1">
            <div class="flex flex-wrap items-center gap-2">
              <span class="text-sm font-semibold text-surface-900">{{ row.carrier_name }}</span>
              <Tag :value="row.line_category_label" :severity="lineSeverity(row.line_category)" />
              <Tag
                :value="row.is_active ? 'Active' : 'Inactive'"
                :severity="row.is_active ? 'success' : 'secondary'"
              />
              <Tag v-if="row.edition" :value="row.edition" severity="secondary" />
              <Tag v-if="!row.file_exists" value="File missing" severity="danger" />
            </div>

            <div class="text-sm text-surface-800 font-medium">{{ row.title }}</div>

            <div class="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-surface-500">
              <span>{{ row.original_filename }}</span>
              <span class="tabular-nums">{{ row.page_count }} pages</span>
              <span class="tabular-nums">{{ row.chunk_count }} chunks</span>
              <span class="tabular-nums">{{ formatBytes(row.file_size) }}</span>
              <span v-if="row.effective_date">Effective {{ formatDate(row.effective_date) }}</span>
              <span v-if="row.uploaded_by">By {{ row.uploaded_by }}</span>
            </div>

            <p v-if="row.notes" class="m-0 pt-0.5 text-xs text-surface-600">{{ row.notes }}</p>
          </div>

          <div class="flex flex-wrap items-center gap-1.5 shrink-0">
            <Button
              v-if="row.file_exists"
              label="PDF"
              icon="pi pi-file-pdf"
              severity="secondary"
              outlined
              size="small"
              :loading="busyId === row.id"
              @click="openPdf(row)"
            />
            <Button
              label="Edit"
              icon="pi pi-pencil"
              severity="secondary"
              outlined
              size="small"
              data-testid="uw-edit-btn"
              @click="openEditDialog(row)"
            />
            <Button
              label="Replace PDF"
              icon="pi pi-sync"
              severity="secondary"
              outlined
              size="small"
              data-testid="uw-replace-btn"
              @click="openReplaceDialog(row)"
            />
            <Button
              :label="row.is_active ? 'Deactivate' : 'Activate'"
              severity="secondary"
              text
              size="small"
              :loading="busyId === row.id"
              data-testid="uw-toggle-btn"
              @click="toggleActive(row)"
            />
            <Button
              icon="pi pi-trash"
              severity="danger"
              text
              size="small"
              aria-label="Delete manual"
              :loading="busyId === row.id"
              data-testid="uw-delete-btn"
              @click="confirmDelete(row)"
            />
          </div>
        </div>
      </div>
    </div>

    <!-- Upload Manual Dialog -->
    <Dialog
      v-model:visible="showUploadDialog"
      header="Upload Underwriting Manual (PDF)"
      modal
      :style="{ width: '620px', maxWidth: 'calc(100vw - 2rem)' }"
      :closable="!uploadSubmitting"
      data-testid="uw-upload-dialog"
    >
      <div class="space-y-3">
        <Message v-if="uploadError" severity="error" :closable="false">{{ uploadError }}</Message>

        <div>
          <label class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500">
            PDF File *
          </label>
          <input
            type="file"
            accept=".pdf,application/pdf"
            class="block w-full text-xs text-surface-700 file:mr-3 file:rounded file:border file:border-surface-300 file:bg-surface-100 file:px-3 file:py-1.5 file:text-xs file:font-semibold"
            :disabled="uploadSubmitting"
            @change="onUploadFileSelect"
          />
        </div>

        <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div>
            <label class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500">
              Insurance Company (Catalog)
            </label>
            <Select
              :model-value="uploadCompanyId"
              :options="companySelectOptions"
              option-label="label"
              option-value="value"
              filter
              show-clear
              placeholder="Link insurer (optional)"
              size="small"
              class="w-full"
              :disabled="uploadSubmitting"
              @update:model-value="onUploadCompanyChange"
            />
          </div>
          <div>
            <label class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500">
              Carrier Label *
            </label>
            <InputText
              v-model="uploadCarrierName"
              placeholder="e.g. Aviva, CAA, Pembridge"
              size="small"
              class="w-full"
              :disabled="uploadSubmitting"
            />
          </div>
        </div>

        <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div>
            <label class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500">
              Line / Category *
            </label>
            <Select
              v-model="uploadLine"
              :options="lineOptions"
              option-label="label"
              option-value="value"
              size="small"
              class="w-full"
              :disabled="uploadSubmitting"
            />
          </div>
          <div>
            <label class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500">
              Edition / Version (Optional)
            </label>
            <InputText
              v-model="uploadEdition"
              placeholder="e.g. 2026-01 or Jan 2026"
              size="small"
              class="w-full"
              :disabled="uploadSubmitting"
            />
          </div>
        </div>

        <div class="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <div class="sm:col-span-2">
            <label class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500">
              Title
            </label>
            <InputText
              v-model="uploadTitle"
              placeholder="e.g. Aviva ON Habitational Underwriting Manual"
              size="small"
              class="w-full"
              :disabled="uploadSubmitting"
            />
          </div>
          <div>
            <label class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500">
              Effective Date
            </label>
            <InputText
              v-model="uploadEffectiveDate"
              type="date"
              size="small"
              class="w-full"
              :disabled="uploadSubmitting"
            />
          </div>
        </div>

        <div>
          <label class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500">
            Notes (Optional)
          </label>
          <Textarea
            v-model="uploadNotes"
            rows="2"
            class="w-full text-sm"
            placeholder="Optional broker notes about this edition..."
            :disabled="uploadSubmitting"
          />
        </div>
      </div>

      <template #footer>
        <Button
          label="Cancel"
          severity="secondary"
          text
          :disabled="uploadSubmitting"
          @click="showUploadDialog = false"
        />
        <Button
          label="Upload &amp; Index"
          icon="pi pi-upload"
          :loading="uploadSubmitting"
          @click="submitUpload"
        />
      </template>
    </Dialog>

    <!-- Edit Metadata Dialog -->
    <Dialog
      v-model:visible="showEditDialog"
      header="Edit Underwriting Manual"
      modal
      :style="{ width: '600px', maxWidth: 'calc(100vw - 2rem)' }"
      :closable="!editSubmitting"
    >
      <div class="space-y-3">
        <Message v-if="editError" severity="error" :closable="false">{{ editError }}</Message>

        <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div>
            <label class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500">
              Insurance Company
            </label>
            <Select
              v-model="editCompanyId"
              :options="companySelectOptions"
              option-label="label"
              option-value="value"
              filter
              show-clear
              size="small"
              class="w-full"
              :disabled="editSubmitting"
            />
          </div>
          <div>
            <label class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500">
              Carrier Label *
            </label>
            <InputText
              v-model="editCarrierName"
              size="small"
              class="w-full"
              :disabled="editSubmitting"
            />
          </div>
        </div>

        <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div>
            <label class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500">
              Line / Category *
            </label>
            <Select
              v-model="editLine"
              :options="lineOptions"
              option-label="label"
              option-value="value"
              size="small"
              class="w-full"
              :disabled="editSubmitting"
            />
          </div>
          <div>
            <label class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500">
              Edition
            </label>
            <InputText
              v-model="editEdition"
              size="small"
              class="w-full"
              :disabled="editSubmitting"
            />
          </div>
        </div>

        <div class="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <div class="sm:col-span-2">
            <label class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500">
              Title *
            </label>
            <InputText
              v-model="editTitle"
              size="small"
              class="w-full"
              :disabled="editSubmitting"
            />
          </div>
          <div>
            <label class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500">
              Effective Date
            </label>
            <InputText
              v-model="editEffectiveDate"
              type="date"
              size="small"
              class="w-full"
              :disabled="editSubmitting"
            />
          </div>
        </div>

        <div class="flex items-center gap-2">
          <Checkbox
            v-model="editIsActive"
            binary
            input-id="uw-edit-active"
            :disabled="editSubmitting"
          />
          <label for="uw-edit-active" class="text-xs text-surface-700">
            Active (included in Broker AI Assistant search and broker PDF view)
          </label>
        </div>

        <div>
          <label class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500">
            Notes
          </label>
          <Textarea v-model="editNotes" rows="2" class="w-full text-sm" :disabled="editSubmitting" />
        </div>
      </div>

      <template #footer>
        <Button
          label="Cancel"
          severity="secondary"
          text
          :disabled="editSubmitting"
          @click="showEditDialog = false"
        />
        <Button
          label="Save Changes"
          icon="pi pi-check"
          :loading="editSubmitting"
          @click="submitEdit"
        />
      </template>
    </Dialog>

    <!-- Replace PDF Dialog -->
    <Dialog
      v-model:visible="showReplaceDialog"
      :header="`Replace PDF — ${replaceTarget?.title ?? ''}`"
      modal
      :style="{ width: '520px', maxWidth: 'calc(100vw - 2rem)' }"
      :closable="!replaceSubmitting"
    >
      <div class="space-y-3">
        <Message v-if="replaceError" severity="error" :closable="false">{{ replaceError }}</Message>

        <div>
          <label class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500">
            New PDF Edition *
          </label>
          <input
            type="file"
            accept=".pdf,application/pdf"
            class="block w-full text-xs text-surface-700 file:mr-3 file:rounded file:border file:border-surface-300 file:bg-surface-100 file:px-3 file:py-1.5 file:text-xs file:font-semibold"
            :disabled="replaceSubmitting"
            @change="onReplaceFileSelect"
          />
        </div>

        <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div>
            <label class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500">
              Edition
            </label>
            <InputText
              v-model="replaceEdition"
              placeholder="e.g. 2026-06"
              size="small"
              class="w-full"
              :disabled="replaceSubmitting"
            />
          </div>
          <div>
            <label class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500">
              Effective Date
            </label>
            <InputText
              v-model="replaceEffectiveDate"
              type="date"
              size="small"
              class="w-full"
              :disabled="replaceSubmitting"
            />
          </div>
        </div>
      </div>

      <template #footer>
        <Button
          label="Cancel"
          severity="secondary"
          text
          :disabled="replaceSubmitting"
          @click="showReplaceDialog = false"
        />
        <Button
          label="Replace &amp; Reindex"
          icon="pi pi-sync"
          :loading="replaceSubmitting"
          @click="submitReplace"
        />
      </template>
    </Dialog>
  </div>
</template>
