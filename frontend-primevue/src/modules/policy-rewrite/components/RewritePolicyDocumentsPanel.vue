<script setup lang="ts">
import { computed, onActivated, ref, useId, watch } from "vue";
import { getActivePinia } from "pinia";
import Button from "primevue/button";
import Column from "primevue/column";
import DataTable from "primevue/datatable";
import Message from "primevue/message";
import Skeleton from "primevue/skeleton";
import { useConfirm } from "primevue/useconfirm";
import { useToast } from "primevue/usetoast";
import {
  policyRewriteDocumentsApi,
  rewriteDocumentDisplayName,
  type RewriteDocumentContractType,
  type RewriteGeneratedDocument,
} from "@/services/policyRewriteDocumentsApi";
import { useAuthStore } from "@/stores/auth";
import { downloadNative, viewNative } from "@/utils/native";
import { formatDate } from "@/utils/formatters";
import { accountsApi } from "@/services/accountsApi";
import { isEmailFilename } from "@/services/emailIntakeApi";
import EmailComposerDialog from "@/components/email/EmailComposerDialog.vue";
import ImportDocumentsDialog from "@/components/documents/ImportDocumentsDialog.vue";
import MergeDocumentsDialog from "@/components/documents/MergeDocumentsDialog.vue";
import UploadDocumentDialog from "@/components/documents/UploadDocumentDialog.vue";
import { documentErrorMessage, documentFileIcon } from "../services/documentGeneration";
import RewriteGenerateDocumentDialog from "./RewriteGenerateDocumentDialog.vue";
import RewritePolicyChangeLetterDialog from "./RewritePolicyChangeLetterDialog.vue";

const props = defineProps<{
  customerCode: string;
  quoteId: number;
  contractType?: RewriteDocumentContractType;
  lineOfBusinessId?: number;
  formId?: number | null;
  formVersion?: number | null;
  refreshKey?: number;
  accountOwnerId?: number | null;
}>();

const toast = useToast();
let confirm: ReturnType<typeof useConfirm> | null = null;
try {
  confirm = useConfirm();
} catch {
  confirm = null;
}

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

const headingId = useId();
const canUploadDocuments = computed(() => canDoc("documents.upload"));
const canGenerateDocuments = computed(() => canDoc("documents.generate"));
const canEmailDocuments = computed(() => canDoc("clients.write"));
const canDeleteDocuments = computed(() => canDoc("documents.delete"));

const generationContext = computed(() =>
  props.contractType &&
  props.lineOfBusinessId &&
  (props.contractType !== "form" || (props.formId && props.formVersion))
    ? {
        contractType: props.contractType,
        lineOfBusinessId: props.lineOfBusinessId,
        ...(props.contractType === "form"
          ? { formId: props.formId, formVersion: props.formVersion }
          : {}),
      }
    : null,
);
const canGenerate = computed(() => generationContext.value !== null);
// null until the first response, so a failed first load is not mistaken for "no documents".
const documents = ref<RewriteGeneratedDocument[] | null>(null);
const loading = ref(false);
const loadError = ref("");
const showDialog = ref(false);
const showChangeLetterDialog = ref(false);
const showUploadDialog = ref(false);
const showImportDialog = ref(false);
const showMergeDialog = ref(false);
const showDocEmailDialog = ref(false);
const emailDocTarget = ref<{ id: number; filename: string } | null>(null);
const emailDocRecipient = ref("");
const emailDocClientName = ref("");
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

const busyDocId = ref<number | null>(null);
let emailDocSeq = 0;

async function openEmailDocument(document: RewriteGeneratedDocument) {
  const seq = ++emailDocSeq;
  const targetCode = props.customerCode;
  emailDocTarget.value = { id: document.id, filename: displayName(document) };
  emailDocRecipient.value = "";
  emailDocClientName.value = `Account ${targetCode}`;
  try {
    const account = await accountsApi.get(targetCode);
    if (seq !== emailDocSeq || targetCode !== props.customerCode) return;
    emailDocRecipient.value = account.primary_email ?? account.emails?.[0]?.email ?? "";
    emailDocClientName.value = account.name || `Account ${targetCode}`;
  } catch {
    if (seq !== emailDocSeq || targetCode !== props.customerCode) return;
  }
  showDocEmailDialog.value = true;
}

let latestRequest = 0;
async function load() {
  const request = ++latestRequest;
  loadError.value = "";
  loading.value = true;
  try {
    const rows = await policyRewriteDocumentsApi.listPolicyDocuments(
      props.customerCode,
      props.quoteId,
    );
    if (request === latestRequest) documents.value = rows;
  } catch (cause: unknown) {
    if (request === latestRequest) {
      loadError.value = documentErrorMessage(cause, "Could not load the documents.");
    }
  } finally {
    if (request === latestRequest) loading.value = false;
  }
}

watch(
  () => [props.customerCode, props.quoteId, props.refreshKey] as const,
  () => {
    emailDocSeq += 1;
    documents.value = null;
    void load();
  },
  { immediate: true },
);

let firstActivation = true;
onActivated(() => {
  if (firstActivation) {
    firstActivation = false;
  } else {
    void load();
  }
});

const displayName = (document: RewriteGeneratedDocument) =>
  rewriteDocumentDisplayName(document.filename);

async function view(document: RewriteGeneratedDocument) {
  if (busyDocId.value !== null) return;
  busyDocId.value = document.id;
  try {
    const blob = await policyRewriteDocumentsApi.viewDocument(document.id);
    await viewNative(displayName(document), blob);
  } catch {
    toast.add({ severity: "error", summary: "Error", detail: "Could not open file", life: 3000 });
  } finally {
    if (busyDocId.value === document.id) busyDocId.value = null;
  }
}

async function download(document: RewriteGeneratedDocument) {
  if (busyDocId.value !== null) return;
  busyDocId.value = document.id;
  try {
    const blob = await policyRewriteDocumentsApi.downloadDocument(document.id);
    const savedMessage = await downloadNative(displayName(document), blob);
    if (savedMessage) {
      toast.add({ severity: "success", summary: "Saved", detail: savedMessage, life: 4000 });
    }
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Could not download file",
      life: 3000,
    });
  } finally {
    if (busyDocId.value === document.id) busyDocId.value = null;
  }
}

async function performDelete(document: RewriteGeneratedDocument) {
  if (busyDocId.value !== null) return;
  busyDocId.value = document.id;
  try {
    await policyRewriteDocumentsApi.deleteDocument(document.id);
    toast.add({
      severity: "success",
      summary: "Deleted",
      detail: `${displayName(document)} deleted`,
      life: 3000,
    });
    await load();
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Could not delete file",
      life: 3000,
    });
  } finally {
    if (busyDocId.value === document.id) busyDocId.value = null;
  }
}

function remove(document: RewriteGeneratedDocument) {
  const name = displayName(document);
  if (!confirm) {
    void performDelete(document);
    return;
  }
  confirm.require({
    message: `Permanently delete "${name}"? This cannot be undone.`,
    header: "Delete Document",
    icon: "pi pi-trash",
    rejectProps: { label: "Cancel", severity: "secondary", outlined: true },
    acceptProps: { label: "Delete", severity: "danger" },
    accept: () => performDelete(document),
  });
}

function generated(document: RewriteGeneratedDocument) {
  toast.add({
    severity: "success",
    summary: "Document generated",
    detail: displayName(document),
    life: 4000,
  });
  void load();
}
</script>

<template>
  <section
    :aria-labelledby="headingId"
    class="im-panel relative overflow-hidden"
    data-testid="policy-documents-dropzone"
    @dragenter="onDragEnter"
    @dragover="onDragOver"
    @dragleave="onDragLeave"
    @drop.prevent="onDropFiles"
  >
    <div
      v-if="isDraggingFiles"
      data-testid="policy-documents-drop-overlay"
      class="pointer-events-none absolute inset-0 z-20 flex items-center justify-center border-2 border-dashed border-primary bg-primary/[0.06] backdrop-blur-[1px]"
    >
      <div class="rounded bg-surface-0/95 px-6 py-4 text-center shadow-sm border border-primary/20">
        <i class="pi pi-cloud-upload text-3xl text-primary block mb-2" aria-hidden="true" />
        <p class="m-0 text-sm font-semibold text-surface-900">
          Drop files to upload to this policy
        </p>
        <p class="m-0 mt-0.5 text-xs text-surface-500">
          Files will be saved directly to this policy's folder
        </p>
      </div>
    </div>

    <div class="im-panel-header flex-wrap gap-2">
      <h3 :id="headingId" class="m-0 text-sm font-semibold text-surface-900">
        Documents
      </h3>
      <div class="flex flex-wrap items-center gap-2">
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
        <Button
          v-if="canGenerate && canGenerateDocuments"
          label="Change Letter"
          icon="pi pi-file-pdf"
          size="small"
          severity="secondary"
          outlined
          @click="showChangeLetterDialog = true"
        />
        <Button
          v-if="canGenerate && canGenerateDocuments"
          label="Generate document"
          icon="pi pi-file-plus"
          size="small"
          @click="showDialog = true"
        />
      </div>
    </div>
    <div v-if="canGenerateDocuments && !canGenerate" class="px-4 pt-3">
      <Message severity="info" :closable="false">
        The policy's document source could not be resolved. Existing documents can still be viewed or
        downloaded here.
      </Message>
    </div>

    <div
      v-if="loading && documents === null"
      role="status"
      aria-label="Loading documents"
      class="space-y-2 p-4"
    >
      <Skeleton height="2rem" border-radius="2px" />
      <Skeleton height="2rem" border-radius="2px" />
      <Skeleton height="2rem" border-radius="2px" />
    </div>
    <div v-if="loadError" class="px-4 pt-3">
      <Message severity="error" :closable="false">
        <div class="flex flex-wrap items-center gap-3">
          <span>{{ loadError }}</span>
          <Button
            label="Try again"
            size="small"
            severity="secondary"
            :loading="loading"
            @click="load"
          />
        </div>
      </Message>
    </div>

    <DataTable
      v-if="documents"
      :value="documents"
      data-key="id"
      size="small"
      striped-rows
      paginator
      :rows="25"
      :always-show-paginator="false"
    >
      <template #empty>
        <div class="py-10 text-center text-sm text-surface-500">
          <i class="pi pi-file mb-3 block text-4xl opacity-30" aria-hidden="true" />
          <p class="m-0 font-semibold">No documents have been generated for this policy yet.</p>
          <p class="m-0 mt-1 text-xs text-surface-400">
            Drag and drop files here, use Upload or Import, or click Generate document to create one
            from a template.
          </p>
        </div>
      </template>
      <Column header="Document" style="min-width: 240px">
        <template #body="{ data }">
          <div class="flex items-center gap-2">
            <i
              :class="documentFileIcon(data.filename)"
              class="shrink-0 text-base text-surface-400"
              aria-hidden="true"
            />
            <span class="text-sm font-semibold text-surface-900">{{ displayName(data) }}</span>
          </div>
        </template>
      </Column>
      <Column header="Category" style="width: 180px">
        <template #body="{ data }">
          <span v-if="data.category_name" class="text-sm text-surface-500">{{
            data.category_name
          }}</span>
          <span v-else class="text-surface-300">—</span>
        </template>
      </Column>
      <Column header="Created" style="width: 130px">
        <template #body="{ data }">
          <span v-if="data.uploaded_at" class="text-sm tabular-nums text-surface-700">{{
            formatDate(data.uploaded_at)
          }}</span>
          <span v-else class="text-surface-300">—</span>
        </template>
      </Column>
      <Column header="By" style="min-width: 160px">
        <template #body="{ data }">
          <span v-if="data.uploaded_by" class="text-sm text-surface-500">{{
            data.uploaded_by
          }}</span>
          <span v-else class="text-surface-300">—</span>
        </template>
      </Column>
      <Column header="" style="width: 145px" body-class="text-right">
        <template #body="{ data }">
          <div class="flex items-center justify-end gap-0.5">
            <Button
              icon="pi pi-eye"
              text
              size="small"
              class="h-7! w-7!"
              severity="secondary"
              :disabled="busyDocId === data.id"
              v-tooltip.left="'View'"
              :aria-label="`View ${displayName(data)}`"
              @click="view(data)"
            />
            <Button
              icon="pi pi-download"
              text
              size="small"
              class="h-7! w-7!"
              severity="secondary"
              :disabled="busyDocId === data.id"
              v-tooltip.left="'Download'"
              :aria-label="`Download ${displayName(data)}`"
              @click="download(data)"
            />
            <Button
              v-if="canEmailDocuments"
              icon="pi pi-envelope"
              text
              size="small"
              class="h-7! w-7!"
              severity="secondary"
              v-tooltip.left="'Email document'"
              :aria-label="`Email ${displayName(data)}`"
              @click="openEmailDocument(data)"
            />
            <Button
              v-if="canDeleteDocuments"
              icon="pi pi-trash"
              text
              size="small"
              class="h-7! w-7!"
              severity="danger"
              :disabled="busyDocId === data.id"
              v-tooltip.left="'Delete'"
              :aria-label="`Delete ${displayName(data)}`"
              @click="remove(data)"
            />
          </div>
        </template>
      </Column>
    </DataTable>

    <RewriteGenerateDocumentDialog
      v-if="generationContext && canGenerateDocuments"
      v-model="showDialog"
      :customer-code="customerCode"
      :quote-id="quoteId"
      :contract-type="generationContext.contractType"
      :line-of-business-id="generationContext.lineOfBusinessId"
      :form-id="generationContext.formId ?? null"
      :form-version="generationContext.formVersion ?? null"
      @generated="generated"
    />
    <RewritePolicyChangeLetterDialog
      v-if="showChangeLetterDialog"
      v-model:visible="showChangeLetterDialog"
      :customer-code="customerCode"
      :quote-id="quoteId"
      @generated="generated"
    />
    <UploadDocumentDialog
      v-model="showUploadDialog"
      :client-code="customerCode"
      :fixed-policy-id="quoteId"
      :initial-files="droppedFiles"
      @uploaded="load"
    />
    <ImportDocumentsDialog
      v-model="showImportDialog"
      :client-code="customerCode"
      :quote-id="quoteId"
      @imported="load"
    />
    <MergeDocumentsDialog
      v-model="showMergeDialog"
      :client-code="customerCode"
      :quote-id="quoteId"
      @merged="load"
    />
    <EmailComposerDialog
      v-if="showDocEmailDialog && emailDocTarget"
      v-model:visible="showDocEmailDialog"
      :customer-code="customerCode"
      :client-name="emailDocClientName"
      :initial-to="emailDocRecipient"
      :policy-id="quoteId"
      :initial-document="emailDocTarget"
      default-category="policy_servicing"
      initial-template-key="policy_documents"
      :header-title="`Email Document — ${emailDocTarget.filename}`"
    />
  </section>
</template>
