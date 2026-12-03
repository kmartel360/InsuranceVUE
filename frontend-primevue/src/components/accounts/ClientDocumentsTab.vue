<script setup lang="ts">
import { computed, ref, onMounted, onUnmounted, watch } from "vue";
import { getActivePinia } from "pinia";
import { useToast } from "primevue/usetoast";
import { useConfirm } from "primevue/useconfirm";
import { documentsApi, type ClientDocument } from "@/services/documentsApi";
import { isEmailFilename } from "@/services/emailIntakeApi";
import { useAuthStore } from "@/stores/auth";
import { viewNative, downloadNative } from "@/utils/native";
import UploadDocumentDialog from "@/components/documents/UploadDocumentDialog.vue";
import ImportDocumentsDialog from "@/components/documents/ImportDocumentsDialog.vue";
import MergeDocumentsDialog from "@/components/documents/MergeDocumentsDialog.vue";
import { formatDate } from "@/utils/formatters";

const props = defineProps<{ customerCode: string; accountOwnerId?: number | null }>();
const toast = useToast();
const confirm = useConfirm();
const authStore = getActivePinia() ? useAuthStore() : null;

function canDoc(permissionKey: string): boolean {
  if (!authStore) return true;
  if (typeof authStore.canManageOwned === "function") {
    return authStore.canManageOwned(permissionKey, props.accountOwnerId);
  }
  return typeof authStore.hasPermission === "function"
    ? authStore.hasPermission(permissionKey)
    : true;
}

const canUploadDocuments = computed(() => canDoc("documents.upload"));
const canDeleteDocuments = computed(() => canDoc("documents.delete"));

// ClientDocument is imported from documentsApi

const documents = ref<ClientDocument[]>([]);
const loading = ref(false);
const showUploadDialog = ref(false);
const showImportDialog = ref(false);
const showMergeDialog = ref(false);
const droppedFiles = ref<File[]>([]);
const isDraggingFiles = ref(false);
const dragDepth = ref(0);

watch(showUploadDialog, (open) => {
  if (!open) droppedFiles.value = [];
});

function hasFiles(event: DragEvent): boolean {
  const types = event.dataTransfer?.types;
  return !!types && Array.from(types).includes("Files");
}

function onDragEnter(event: DragEvent) {
  if (!canUploadDocuments.value || !hasFiles(event)) return;
  event.preventDefault();
  dragDepth.value += 1;
  isDraggingFiles.value = true;
}

function onDragOver(event: DragEvent) {
  if (!canUploadDocuments.value || !hasFiles(event)) return;
  event.preventDefault();
  if (event.dataTransfer) event.dataTransfer.dropEffect = "copy";
  isDraggingFiles.value = true;
}

function onDragLeave(event: DragEvent) {
  if (!isDraggingFiles.value) return;
  event.preventDefault();
  dragDepth.value = Math.max(0, dragDepth.value - 1);
  if (dragDepth.value === 0) isDraggingFiles.value = false;
}

function onDropFiles(event: DragEvent) {
  dragDepth.value = 0;
  isDraggingFiles.value = false;
  if (!canUploadDocuments.value) return;
  const files = Array.from(event.dataTransfer?.files ?? []);
  if (files.length === 0) return;
  const emailFile = files.find((f) => isEmailFilename(f.name));
  if (emailFile && files.length === 1) {
    window.dispatchEvent(new CustomEvent("insure:open-email-intake", { detail: { file: emailFile } }));
    return;
  }
  const nonEmailFiles = files.filter((f) => !isEmailFilename(f.name));
  if (emailFile) {
    window.dispatchEvent(new CustomEvent("insure:open-email-intake", { detail: { file: emailFile } }));
  }
  if (nonEmailFiles.length === 0) return;
  droppedFiles.value = nonEmailFiles;
  showUploadDialog.value = true;
}

function onEmailIngested(event: Event) {
  const detail = (event as CustomEvent<{ customerCode?: string; savedDocs?: number }>).detail;
  if (detail?.customerCode === props.customerCode && (detail.savedDocs ?? 0) > 0) {
    void load();
  }
}

async function load() {
  if (!props.customerCode) return;
  loading.value = true;
  try {
    documents.value = await documentsApi.list(props.customerCode);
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
    const blob = await documentsApi.view(d.id);
    await viewNative(d.filename, blob);
  } catch {
    toast.add({ severity: "error", summary: "Error", detail: "Could not open file", life: 3000 });
  }
}

async function downloadDocument(d: ClientDocument) {
  try {
    const blob = await documentsApi.download(d.id);
    const savedMsg = await downloadNative(d.filename, blob);
    if (savedMsg) {
      toast.add({ severity: "success", summary: "Saved", detail: savedMsg, life: 4000 });
    }
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Could not download file",
      life: 3000,
    });
  }
}

function deleteDocument(d: ClientDocument) {
  confirm.require({
    message: `Permanently delete "${d.filename}"? This cannot be undone.`,
    header: "Delete Document",
    icon: "pi pi-trash",
    rejectProps: { label: "Cancel", severity: "secondary", outlined: true },
    acceptProps: { label: "Delete", severity: "danger" },
    accept: async () => {
      try {
        await documentsApi.delete(d.id);
        toast.add({
          severity: "success",
          summary: "Deleted",
          detail: "Document deleted",
          life: 3000,
        });
        await load();
      } catch {
        toast.add({ severity: "error", summary: "Error", detail: "Delete failed", life: 3000 });
      }
    },
  });
}

// Exposed for parent actions menu
function openUpload() {
  showUploadDialog.value = true;
}

onMounted(() => {
  void load();
  window.addEventListener("insure:email-ingested", onEmailIngested);
});
onUnmounted(() => {
  window.removeEventListener("insure:email-ingested", onEmailIngested);
});
defineExpose({ openUpload });

const emit = defineEmits<{
  (e: "send-email", doc: { id: number; filename: string }): void;
}>();
</script>

<template>
  <div
    class="relative"
    data-testid="account-documents-dropzone"
    @dragenter="onDragEnter"
    @dragover="onDragOver"
    @dragleave="onDragLeave"
    @drop.prevent="onDropFiles"
  >
    <div
      v-if="isDraggingFiles"
      data-testid="account-documents-drop-overlay"
      class="pointer-events-none absolute inset-0 z-20 flex items-center justify-center rounded-[2px] border-2 border-dashed border-primary bg-primary/[0.06] backdrop-blur-[1px]"
    >
      <div class="rounded bg-surface-0/95 px-6 py-4 text-center shadow-sm border border-primary/20">
        <i class="pi pi-cloud-upload text-3xl text-primary block mb-2" aria-hidden="true" />
        <p class="m-0 text-sm font-semibold text-surface-900">
          Drop files to upload to this account
        </p>
        <p class="m-0 mt-0.5 text-xs text-surface-500">
          PDF, Word, Excel, CSV, text, or images
        </p>
      </div>
    </div>

    <div class="flex items-center justify-between mb-4">
      <p class="m-0 text-sm text-surface-500">
        {{ documents.length }} document{{ documents.length !== 1 ? "s" : "" }} on file
      </p>
      <div class="flex gap-2">
        <Button
          v-if="canUploadDocuments"
          label="Upload"
          icon="pi pi-upload"
          size="small"
          severity="secondary"
          outlined
          @click="showUploadDialog = true"
        />
        <Button
          v-if="canUploadDocuments"
          label="Import"
          icon="pi pi-folder-open"
          size="small"
          severity="secondary"
          outlined
          @click="showImportDialog = true"
        />
        <Button
          v-if="canUploadDocuments"
          label="Merge"
          icon="pi pi-clone"
          size="small"
          severity="secondary"
          outlined
          @click="showMergeDialog = true"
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
            Drag and drop files here, or upload / import a client document.
          </p>
        </div>
      </template>
      <Column header="Filename">
        <template #body="{ data: d }">
          <div class="flex items-start gap-2 min-w-0">
            <i :class="fileIcon(d.filename)" class="mt-0.5 text-base text-surface-400 shrink-0" />
            <div class="min-w-0 flex-1">
              <span class="block text-sm font-semibold text-surface-900 break-words">{{
                d.filename
              }}</span>
              <div class="md:hidden mt-0.5 flex flex-wrap items-center gap-x-2 text-[11px] text-surface-500 tabular-nums">
                <span v-if="d.category?.name ?? d.document_category?.name">{{
                  d.category?.name ?? d.document_category?.name
                }}</span>
                <span class="sm:hidden">{{ formatDate(d.uploaded_at ?? d.created_at) }}</span>
              </div>
              <p v-if="d.notes" class="lg:hidden m-0 mt-0.5 text-xs text-surface-500 line-clamp-1">
                {{ d.notes }}
              </p>
            </div>
          </div>
        </template>
      </Column>
      <Column
        header="Category"
        header-class="hidden md:table-cell"
        body-class="hidden md:table-cell"
        style="width: 160px"
      >
        <template #body="{ data: d }">
          <span class="text-sm text-surface-500">{{
            d.category?.name ?? d.document_category?.name ?? "—"
          }}</span>
        </template>
      </Column>
      <Column
        header="Date"
        header-class="hidden sm:table-cell"
        body-class="hidden sm:table-cell"
        style="width: 120px"
      >
        <template #body="{ data: d }">
          <span class="text-sm text-surface-700 tabular-nums">{{
            formatDate(d.uploaded_at ?? d.created_at)
          }}</span>
        </template>
      </Column>
      <Column
        header="Notes"
        header-class="hidden lg:table-cell"
        body-class="hidden lg:table-cell"
        style="min-width: 160px"
      >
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
              size="small"
              severity="secondary"
              class="h-7! w-7!"
              aria-label="View document"
              v-tooltip.left="'View'"
              @click="viewDocument(d)"
            />
            <Button
              icon="pi pi-download"
              text
              size="small"
              severity="secondary"
              class="h-7! w-7!"
              aria-label="Download document"
              v-tooltip.left="'Download'"
              @click="downloadDocument(d)"
            />
            <Button
              icon="pi pi-envelope"
              text
              size="small"
              severity="secondary"
              class="h-7! w-7!"
              aria-label="Email document"
              v-tooltip.left="'Send Email'"
              @click="emit('send-email', { id: d.id, filename: d.filename })"
            />
            <Button
              v-if="canDeleteDocuments"
              icon="pi pi-trash"
              text
              size="small"
              severity="danger"
              class="h-7! w-7!"
              aria-label="Delete document"
              v-tooltip.left="'Delete'"
              @click="deleteDocument(d)"
            />
          </div>
        </template>
      </Column>
    </DataTable>

    <UploadDocumentDialog
      v-model="showUploadDialog"
      :client-code="customerCode"
      :initial-files="droppedFiles"
      @uploaded="load"
    />
    <ImportDocumentsDialog
      v-model="showImportDialog"
      :client-code="customerCode"
      @imported="load"
    />
    <MergeDocumentsDialog v-model="showMergeDialog" :client-code="customerCode" @merged="load" />
  </div>
</template>
