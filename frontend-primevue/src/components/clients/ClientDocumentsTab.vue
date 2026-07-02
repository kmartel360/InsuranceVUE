<script setup lang="ts">
import { ref, onMounted } from "vue";
import { useToast } from "primevue/usetoast";
import { api } from "@/services/api";
import type { Policy } from "@/services/clientsApi";
import { isTauri, openFile as tauriOpenFile } from "@/utils/tauri";
import GenerateDocumentDialog from "@/components/documents/GenerateDocumentDialog.vue";
import UploadDocumentDialog from "@/components/documents/UploadDocumentDialog.vue";
import ImportDocumentsDialog from "@/components/documents/ImportDocumentsDialog.vue";
import MergeDocumentsDialog from "@/components/documents/MergeDocumentsDialog.vue";
import { formatDate } from "@/utils/formatters";

const props = defineProps<{ customerCode: string; policies: Policy[] }>();
const toast = useToast();

interface ClientDocument {
  id: number;
  filename: string;
  file_path: string | null;
  uploaded_at: string | null;
  created_at: string | null;
  notes: string | null;
  policy_id: number | null;
  category?: { name: string } | null;
  document_category?: { name: string } | null;
  policy?: { policy_number: string } | null;
}

const documents = ref<ClientDocument[]>([]);
const loading = ref(false);
const showGenerateDialog = ref(false);
const showUploadDialog = ref(false);
const showImportDialog = ref(false);
const showMergeDialog = ref(false);

async function load() {
  if (!props.customerCode) return;
  loading.value = true;
  try {
    const { data } = await api.get(`/clients/${props.customerCode}/documents`);
    documents.value = data.data ?? [];
  } catch {
    documents.value = [];
  } finally {
    loading.value = false;
  }
}

function fileIcon(filename: string): string {
  const ext = (filename ?? "").split(".").pop()?.toLowerCase() ?? "";
  if (ext === "pdf") return "pi pi-file-pdf";
  if (["doc", "docx"].includes(ext)) return "pi pi-file-word";
  if (["xls", "xlsx"].includes(ext)) return "pi pi-file-excel";
  if (["jpg", "jpeg", "png", "gif", "bmp", "webp"].includes(ext)) return "pi pi-image";
  return "pi pi-file";
}

async function viewDocument(d: ClientDocument) {
  try {
    const response = await api.get(`/documents/${d.id}/view`, { responseType: "blob" });
    const blob = response.data as Blob;
    if (isTauri()) {
      // In the Tauri desktop app window.open() doesn't trigger OS viewers.
      // Write the file to a temp path and open it with the OS default app.
      await tauriOpenFile(d.filename, blob);
    } else {
      const url = URL.createObjectURL(blob);
      window.open(url, "_blank");
      setTimeout(() => URL.revokeObjectURL(url), 10000);
    }
  } catch {
    toast.add({ severity: "error", summary: "Error", detail: "Could not open file", life: 3000 });
  }
}

/** Resolve a human-readable policy label from the document or the policies prop. */
function policyLabel(doc: ClientDocument): string {
  if (doc.policy?.policy_number) return doc.policy.policy_number;
  if (doc.policy_id != null) {
    const match = props.policies.find((p) => p.id === doc.policy_id);
    if (match) return match.policy_number;
    return String(doc.policy_id);
  }
  return "—";
}

async function downloadDocument(d: ClientDocument) {
  try {
    const response = await api.get(`/documents/${d.id}/download`, { responseType: "blob" });
    const url = URL.createObjectURL(response.data as Blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = d.filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Could not download file",
      life: 3000,
    });
  }
}

// Exposed for parent actions menu
function openGenerate() {
  showGenerateDialog.value = true;
}
function openUpload() {
  showUploadDialog.value = true;
}

onMounted(load);
defineExpose({ openGenerate, openUpload });

const emit = defineEmits<{
  (e: "send-email", doc: { id: number; filename: string }): void;
}>();
</script>

<template>
  <div>
    <div class="flex items-center justify-between mb-4">
      <p class="m-0 text-sm text-surface-500">
        {{ documents.length }} document{{ documents.length !== 1 ? "s" : "" }} on file
      </p>
      <div class="flex gap-2">
        <Button
          label="Upload"
          icon="pi pi-upload"
          size="small"
          severity="secondary"
          outlined
          @click="showUploadDialog = true"
        />
        <Button
          label="Import"
          icon="pi pi-folder-open"
          size="small"
          severity="secondary"
          outlined
          @click="showImportDialog = true"
        />
        <Button
          label="Merge"
          icon="pi pi-clone"
          size="small"
          severity="secondary"
          outlined
          @click="showMergeDialog = true"
        />
        <Button
          label="Generate"
          icon="pi pi-file-export"
          size="small"
          @click="showGenerateDialog = true"
        />
      </div>
    </div>

    <div v-if="loading" class="flex justify-center py-10">
      <i class="pi pi-spin pi-spinner text-2xl text-surface-400" />
    </div>
    <DataTable v-else :value="documents" size="small" striped-rows>
      <template #empty>
        <div class="text-center py-10 text-surface-500 text-sm">
          <i class="pi pi-folder-open text-4xl mb-3 block opacity-30" />
          <p class="m-0 font-medium">No documents on file</p>
          <p class="m-0 text-xs text-surface-400 mt-1">
            Upload a file or generate one from a template.
          </p>
        </div>
      </template>
      <Column header="Filename" style="min-width: 220px">
        <template #body="{ data: d }">
          <div class="flex items-center gap-2">
            <i :class="fileIcon(d.filename)" class="text-base text-surface-400 shrink-0" />
            <span class="text-sm font-semibold text-surface-900">{{ d.filename }}</span>
          </div>
        </template>
      </Column>
      <Column header="Category" style="width: 160px">
        <template #body="{ data: d }">
          <span class="text-sm text-surface-500">{{
            d.category?.name ?? d.document_category?.name ?? "—"
          }}</span>
        </template>
      </Column>
      <Column header="Policy" style="width: 140px">
        <template #body="{ data: d }">
          <span class="text-sm text-surface-700">{{ policyLabel(d) }}</span>
        </template>
      </Column>
      <Column header="Date" style="width: 120px">
        <template #body="{ data: d }">
          <span class="text-sm text-surface-700">{{
            formatDate(d.uploaded_at ?? d.created_at)
          }}</span>
        </template>
      </Column>
      <Column header="Notes" style="min-width: 160px">
        <template #body="{ data: d }">
          <span class="text-xs text-surface-500">{{ d.notes ?? "—" }}</span>
        </template>
      </Column>
      <Column header="" style="width: 110px" body-class="text-right">
        <template #body="{ data: d }">
          <div class="flex items-center justify-end gap-0.5">
            <Button
              icon="pi pi-eye"
              text
              rounded
              size="small"
              severity="secondary"
              v-tooltip.left="'View'"
              @click="viewDocument(d)"
            />
            <Button
              icon="pi pi-download"
              text
              rounded
              size="small"
              severity="secondary"
              v-tooltip.left="'Download'"
              @click="downloadDocument(d)"
            />
            <Button
              icon="pi pi-envelope"
              text
              rounded
              size="small"
              severity="secondary"
              v-tooltip.left="'Send Email'"
              @click="emit('send-email', { id: d.id, filename: d.filename })"
            />
          </div>
        </template>
      </Column>
    </DataTable>

    <GenerateDocumentDialog
      v-model="showGenerateDialog"
      :client-code="customerCode"
      :policies="policies"
      @generated="load"
      @send-email="emit('send-email', $event)"
    />
    <UploadDocumentDialog
      v-model="showUploadDialog"
      :client-code="customerCode"
      :policies="policies"
      @uploaded="load"
    />
    <ImportDocumentsDialog
      v-model="showImportDialog"
      :client-code="customerCode"
      :policies="policies"
      @imported="load"
    />
    <MergeDocumentsDialog
      v-model="showMergeDialog"
      :client-code="customerCode"
      :policies="policies"
      @merged="load"
    />
  </div>
</template>
