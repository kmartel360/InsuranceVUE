<template>
  <Dialog
    v-model:visible="visible"
    header="Import Documents from Folder"
    :style="{ width: '820px', maxWidth: '96vw' }"
    modal
    @show="onOpen"
    @hide="reset"
  >
    <!-- Scanning state -->
    <div v-if="scanning" class="flex flex-col items-center justify-center py-12 gap-3">
      <i class="pi pi-spin pi-spinner text-3xl text-surface-400" />
      <p class="text-sm text-surface-500 m-0">Scanning document folder…</p>
    </div>

    <!-- Scan error -->
    <div v-else-if="scanError" class="py-8 text-center">
      <p class="text-sm text-red-500 m-0">{{ scanError }}</p>
      <Button label="Retry" size="small" severity="secondary" class="mt-3" @click="scan" />
    </div>

    <!-- No untracked files -->
    <div v-else-if="files.length === 0" class="py-10 text-center">
      <i class="pi pi-check-circle text-4xl text-emerald-400 block mb-3" />
      <p class="text-sm font-semibold text-surface-700 m-0">No untracked files found</p>
      <p class="text-xs text-surface-400 m-0 mt-1">
        {{
          isPolicyScope
            ? "All documents in this policy's folder are already registered."
            : "All documents in this client's folder are already registered."
        }}
      </p>
      <p v-if="scanDirectory" class="text-xs text-surface-400 font-mono m-0 mt-2">
        Folder: {{ scanDirectory }}
      </p>
    </div>

    <!-- File list -->
    <div v-else class="space-y-3">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <p class="text-sm text-surface-500 m-0">
          Found <strong>{{ files.length }}</strong> unregistered file{{
            files.length !== 1 ? "s" : ""
          }}. Select files to import and assign a category to each.
        </p>
        <span v-if="scanDirectory" class="text-xs text-surface-400 font-mono">
          {{ scanDirectory }}
        </span>
      </div>

      <DataTable
        v-model:selection="selected"
        :value="files"
        size="small"
        data-key="file_path"
        class="text-xs"
      >
        <Column selection-mode="multiple" style="width: 40px" />

        <Column header="Filename" style="min-width: 200px">
          <template #body="{ data: f }">
            <div class="flex items-center gap-2">
              <i :class="fileIcon(f.filename)" class="text-base text-surface-400 shrink-0" />
              <span class="font-semibold text-surface-900">{{ f.filename }}</span>
            </div>
            <div class="text-surface-400 mt-0.5 pl-6">{{ formatSize(f.file_size) }}</div>
          </template>
        </Column>

        <Column v-if="!isPolicyScope && policies.length" header="Suggested Policy" style="width: 160px">
          <template #body="{ data: f }">
            <span class="text-surface-500">
              {{ policyLabel(f.policy_id) }}
            </span>
          </template>
        </Column>

        <Column header="Category *" style="width: 200px">
          <template #body="{ data: f }">
            <Select
              v-model="assignments[f.file_path].category_id"
              :options="categories"
              option-label="name"
              option-value="id"
              placeholder="Select…"
              class="w-full"
              size="small"
              :loading="loadingCategories"
            />
          </template>
        </Column>

        <Column v-if="!isPolicyScope && policies.length" header="Policy" style="width: 180px">
          <template #body="{ data: f }">
            <Select
              v-model="assignments[f.file_path].policy_id"
              :options="policyOptions"
              option-label="label"
              option-value="value"
              placeholder="General"
              class="w-full"
              size="small"
              show-clear
            />
          </template>
        </Column>
      </DataTable>

      <!-- Bulk assign bar -->
      <div class="flex items-center gap-2 pt-1 flex-wrap">
        <span class="text-xs text-surface-500">Apply to all selected:</span>
        <Select
          v-model="bulkCategory"
          :options="categories"
          option-label="name"
          option-value="id"
          placeholder="Category…"
          size="small"
          class="w-44"
          :loading="loadingCategories"
          show-clear
        />
        <Select
          v-if="!isPolicyScope && policies.length"
          v-model="bulkPolicy"
          :options="policyOptions"
          option-label="label"
          option-value="value"
          placeholder="Policy…"
          size="small"
          class="w-48"
          show-clear
        />
        <Button label="Apply" size="small" severity="secondary" outlined @click="applyBulk" />
      </div>
    </div>

    <template #footer>
      <Button label="Cancel" severity="secondary" size="small" text @click="visible = false" />
      <Button
        :label="`Import ${selected.length > 0 ? selected.length + ' ' : ''}Selected`"
        icon="pi pi-download"
        size="small"
        :loading="importing"
        :disabled="selected.length === 0 || importing || !allSelectedHaveCategory"
        @click="doImport"
      />
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { ref, computed } from "vue";
import Dialog from "primevue/dialog";
import Button from "primevue/button";
import Select from "primevue/select";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import { useToast } from "primevue/usetoast";
import { getClientDocumentCategories } from "@/services/documentCategoriesApi";
import { documentsApi, type UntrackedFile } from "@/services/documentsApi";
import { policyRewriteDocumentsApi } from "@/services/policyRewriteDocumentsApi";
import type { Policy } from "@/services/accountsApi";

interface Assignment {
  category_id: number | null;
  policy_id: number | null;
}

interface Props {
  clientCode: string;
  /** When provided, scans and imports strictly within this policy's folder. */
  quoteId?: number | null;
  policies?: Policy[];
}

const props = withDefaults(defineProps<Props>(), { quoteId: null, policies: () => [] });

const emit = defineEmits<{
  (e: "imported"): void;
}>();

const visible = defineModel<boolean>({ default: false });
const toast = useToast();

const isPolicyScope = computed(() => props.quoteId != null);
const scanning = ref(false);
const scanError = ref("");
const scanDirectory = ref("");
const files = ref<UntrackedFile[]>([]);
const assignments = ref<Record<string, Assignment>>({});
const selected = ref<UntrackedFile[]>([]);
const importing = ref(false);

const categories = ref<Array<{ id: number; name: string }>>([]);
const loadingCategories = ref(false);

const bulkCategory = ref<number | null>(null);
const bulkPolicy = ref<number | null>(null);

// ─── Computed ─────────────────────────────────────────────────────────────────

const policyOptions = computed(() => [
  { value: null, label: "General (no policy)" },
  ...props.policies.map((p) => ({
    value: p.id,
    label: `${p.policy_number}${p.insurance_company ? " — " + p.insurance_company : ""}`,
  })),
]);

const allSelectedHaveCategory = computed(() =>
  selected.value.every((f) => assignments.value[f.file_path]?.category_id != null),
);

// ─── Lifecycle ────────────────────────────────────────────────────────────────

async function onOpen() {
  await Promise.all([loadCategories(), scan()]);
}

async function loadCategories() {
  if (categories.value.length > 0) return;
  loadingCategories.value = true;
  try {
    const all = await getClientDocumentCategories();
    categories.value = all.filter((c) => c.is_active);
  } catch {
    // non-fatal
  } finally {
    loadingCategories.value = false;
  }
}

async function scan() {
  scanning.value = true;
  scanError.value = "";
  scanDirectory.value = "";
  files.value = [];
  selected.value = [];
  assignments.value = {};
  try {
    let found: UntrackedFile[];
    if (props.quoteId != null) {
      const result = await policyRewriteDocumentsApi.scanPolicyDocuments(
        props.clientCode,
        props.quoteId,
      );
      scanDirectory.value = result.directory;
      found = result.files.map((f) => ({
        ...f,
        policy_id: props.quoteId ?? null,
        suggested_category: null,
      }));
    } else {
      const res = await documentsApi.scan(props.clientCode);
      found = res.files;
    }
    files.value = found;
    // Pre-populate assignments from scan suggestions
    for (const f of found) {
      assignments.value[f.file_path] = {
        category_id: null,
        policy_id:
          props.quoteId != null
            ? props.quoteId
            : props.policies.some((policy) => policy.id === f.policy_id)
              ? (f.policy_id ?? null)
              : null,
      };
    }
    // Auto-select all
    selected.value = [...found];
  } catch (err: unknown) {
    const resp = err as { response?: { data?: { message?: string; error?: string } } };
    scanError.value =
      resp?.response?.data?.message ??
      resp?.response?.data?.error ??
      "Failed to scan documents folder.";
  } finally {
    scanning.value = false;
  }
}

// ─── Methods ─────────────────────────────────────────────────────────────────

function applyBulk() {
  for (const f of selected.value) {
    if (bulkCategory.value != null) {
      assignments.value[f.file_path].category_id = bulkCategory.value;
    }
    if (!isPolicyScope.value && bulkPolicy.value !== undefined) {
      assignments.value[f.file_path].policy_id = bulkPolicy.value;
    }
  }
}

async function doImport() {
  if (selected.value.length === 0) return;

  importing.value = true;
  try {
    let count: number;
    if (props.quoteId != null) {
      const policyFiles = selected.value.map((f) => ({
        file_path: f.file_path,
        filename: f.filename,
        mime_type: f.mime_type,
        document_category_id: assignments.value[f.file_path]!.category_id!,
        notes: "Imported from policy folder",
      }));
      const res = await policyRewriteDocumentsApi.importPolicyDocuments(
        props.clientCode,
        props.quoteId,
        policyFiles,
      );
      count = res.imported_count ?? policyFiles.length;
    } else {
      const filesToImport = selected.value.map((f) => ({
        file_path: f.file_path,
        filename: f.filename,
        mime_type: f.mime_type,
        document_category_id: assignments.value[f.file_path]?.category_id,
        policy_id: assignments.value[f.file_path]?.policy_id ?? null,
        notes: "Imported from filesystem",
      }));
      const { imported_count } = await documentsApi.import(props.clientCode, filesToImport);
      count = imported_count ?? filesToImport.length;
    }
    toast.add({
      severity: "success",
      summary: "Import Complete",
      detail: `${count} document${count !== 1 ? "s" : ""} imported successfully.`,
      life: 4000,
    });
    visible.value = false;
    emit("imported");
  } catch (err: unknown) {
    const resp = err as { response?: { data?: { message?: string; error?: string } } };
    toast.add({
      severity: "error",
      summary: "Import Failed",
      detail: resp?.response?.data?.message ?? resp?.response?.data?.error ?? "Import failed.",
      life: 4000,
    });
  } finally {
    importing.value = false;
  }
}

function reset() {
  files.value = [];
  selected.value = [];
  assignments.value = {};
  scanError.value = "";
  scanDirectory.value = "";
  bulkCategory.value = null;
  bulkPolicy.value = null;
}

function policyLabel(policyId: number | null): string {
  if (!policyId) return "General";
  const p = props.policies.find((p) => p.id === policyId);
  return p ? p.policy_number : `Policy #${policyId}`;
}

function formatSize(bytes: number): string {
  if (bytes < 1024) return bytes + " B";
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + " KB";
  return (bytes / (1024 * 1024)).toFixed(1) + " MB";
}

function fileIcon(filename: string): string {
  const ext = (filename ?? "").split(".").pop()?.toLowerCase() ?? "";
  if (ext === "pdf") return "pi pi-file-pdf";
  if (["doc", "docx"].includes(ext)) return "pi pi-file-word";
  if (["xls", "xlsx"].includes(ext)) return "pi pi-file-excel";
  if (["jpg", "jpeg", "png", "gif", "bmp", "webp"].includes(ext)) return "pi pi-image";
  return "pi pi-file";
}
</script>
