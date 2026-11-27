<script setup lang="ts">
import { computed, ref, watch } from "vue";
import Button from "primevue/button";
import Column from "primevue/column";
import DataTable from "primevue/datatable";
import Message from "primevue/message";
import Skeleton from "primevue/skeleton";
import { useToast } from "primevue/usetoast";
import {
  policyRewriteDocumentsApi,
  rewriteDocumentDisplayName,
  type RewriteDocumentContractType,
  type RewriteGeneratedDocument,
} from "@/services/policyRewriteDocumentsApi";
import { downloadNative, viewNative } from "@/utils/native";
import { formatDate } from "@/utils/formatters";
import { documentErrorMessage, documentFileIcon } from "../services/documentGeneration";
import RewriteGenerateDocumentDialog from "./RewriteGenerateDocumentDialog.vue";

const props = defineProps<{
  customerCode: string;
  quoteId: number;
  contractType?: RewriteDocumentContractType;
  lineOfBusinessId?: number;
  formId?: number | null;
  formVersion?: number | null;
  refreshKey?: number;
}>();

const toast = useToast();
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
    documents.value = null;
    void load();
  },
  { immediate: true },
);

const displayName = (document: RewriteGeneratedDocument) =>
  rewriteDocumentDisplayName(document.filename);

async function view(document: RewriteGeneratedDocument) {
  try {
    const blob = await policyRewriteDocumentsApi.viewDocument(document.id);
    await viewNative(displayName(document), blob);
  } catch {
    toast.add({ severity: "error", summary: "Error", detail: "Could not open file", life: 3000 });
  }
}

async function download(document: RewriteGeneratedDocument) {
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
  }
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
  <section aria-labelledby="rewrite-documents-heading" class="im-panel overflow-hidden">
    <div class="im-panel-header">
      <h3 id="rewrite-documents-heading" class="m-0 text-sm font-semibold text-surface-900">
        Documents
      </h3>
      <Button
        v-if="canGenerate"
        label="Generate document"
        icon="pi pi-file-plus"
        size="small"
        @click="showDialog = true"
      />
    </div>
    <div v-if="!canGenerate" class="px-4 pt-3">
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
            Use Generate document to create one from a template.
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
      <Column header="" style="width: 90px" body-class="text-right">
        <template #body="{ data }">
          <div class="flex items-center justify-end gap-0.5">
            <Button
              icon="pi pi-eye"
              text
              size="small"
              class="h-7! w-7!"
              severity="secondary"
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
              v-tooltip.left="'Download'"
              :aria-label="`Download ${displayName(data)}`"
              @click="download(data)"
            />
          </div>
        </template>
      </Column>
    </DataTable>

    <RewriteGenerateDocumentDialog
      v-if="generationContext"
      v-model="showDialog"
      :customer-code="customerCode"
      :quote-id="quoteId"
      :contract-type="generationContext.contractType"
      :line-of-business-id="generationContext.lineOfBusinessId"
      :form-id="generationContext.formId ?? null"
      :form-version="generationContext.formVersion ?? null"
      @generated="generated"
    />
  </section>
</template>
