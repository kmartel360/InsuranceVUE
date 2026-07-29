<script setup lang="ts">
import { computed, ref } from "vue";
import { useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import { api } from "@/services/api";
import { clientsApi, type ImportedQuotePreview, type Policy } from "@/services/clientsApi";
import EditQuoteDialog from "@/components/policies/EditQuoteDialog.vue";
import IssueQuoteDialog from "@/components/policies/IssueQuoteDialog.vue";
import GenerateDocumentDialog from "@/components/documents/GenerateDocumentDialog.vue";
import { useTabStore } from "@/stores/tabs";
import { formatDate, formatCurrency } from "@/utils/formatters";

const props = defineProps<{ quotes: Policy[]; customerCode: string }>();
const emit = defineEmits<{ reload: [switchTo?: string] }>();
const toast = useToast();
const router = useRouter();
const tabStore = useTabStore();

const showEditQuoteDialog = ref(false);
const editingQuote = ref<Policy | null>(null);
const showIssueDialog = ref(false);
const issuingQuote = ref<Policy | null>(null);
const showDeleteConfirm = ref(false);
const deletingQuote = ref<Policy | null>(null);
const deleteLoading = ref(false);
const showGenerateDialog = ref(false);
const generateDocPolicyId = ref<number | null>(null);
const quoteFileInput = ref<HTMLInputElement | null>(null);
const quoteImportLoading = ref(false);
const showImportDialog = ref(false);
const quoteImportType = ref<'auto' | 'home'>('auto');
const importPreview = ref<ImportedQuotePreview | null>(null);
const importError = ref<string | null>(null);
const creatingImportedQuote = ref(false);

const quoteTypeOptions = computed(() => [
  { label: 'Auto', value: 'auto' },
  { label: 'Home', value: 'home' },
]);

function openCoverageTab(route: Parameters<typeof router.push>[0]) {
  tabStore.pendingNewTab = true;
  router.push(route);
}

function onCoverage(q: Policy) {
  const lob = (q.line_of_business ?? "").toLowerCase();
  const isAuto = lob.includes("auto") || lob.includes("automobile") || lob.includes("fleet");
  if (isAuto) {
    openCoverageTab({ name: "auto-coverage", params: { policyId: q.id } });
    return;
  }
  const isHome =
    lob.includes("home") ||
    lob.includes("tenant") ||
    lob.includes("condo") ||
    lob.includes("dwelling") ||
    lob.includes("property");
  if (isHome) {
    openCoverageTab({ name: "home-coverage", params: { policyId: q.id } });
    return;
  }
  openCoverageTab({ name: "commercial-coverage", params: { policyId: q.id } });
}

function onEditQuote(q: Policy) {
  editingQuote.value = q;
  showEditQuoteDialog.value = true;
}

function onGenerateDoc(q: Policy) {
  generateDocPolicyId.value = q.id;
  showGenerateDialog.value = true;
}

function onEditQuoteSuccess() {
  showEditQuoteDialog.value = false;
  toast.add({
    severity: "success",
    summary: "Quote Updated",
    detail: "Quote details saved.",
    life: 3000,
  });
  emit("reload");
}

function onEditQuoteError(msg: string) {
  toast.add({ severity: "error", summary: "Update Failed", detail: msg, life: 5000 });
}

function onOpenIssueDialog(q: Policy) {
  issuingQuote.value = q;
  showIssueDialog.value = true;
}

function onIssueSuccess() {
  showIssueDialog.value = false;
  toast.add({
    severity: "success",
    summary: "Policy Issued",
    detail: "Policy has been issued and New Business transaction recorded.",
    life: 4000,
  });
  emit("reload", "policies");
}

function onIssueError(msg: string) {
  toast.add({ severity: "error", summary: "Issue Failed", detail: msg, life: 5000 });
}

function onOpenDeleteConfirm(q: Policy) {
  deletingQuote.value = q;
  showDeleteConfirm.value = true;
}

async function onDeleteQuote() {
  if (!deletingQuote.value) return;
  deleteLoading.value = true;
  try {
    await api.delete(`/policies/${deletingQuote.value.id}`);
    showDeleteConfirm.value = false;
    toast.add({ severity: "success", summary: "Deleted", detail: "Quote deleted.", life: 3000 });
    emit("reload");
  } catch (err: unknown) {
    const resp = (err as { response?: { data?: { error?: string; message?: string } } })?.response
      ?.data;
    toast.add({
      severity: "error",
      summary: "Delete Failed",
      detail: resp?.error ?? resp?.message ?? "Failed to delete quote.",
      life: 5000,
    });
  } finally {
    deleteLoading.value = false;
  }
}

function onQuoteImportSelected(event: Event) {
  const input = event.target as HTMLInputElement;
  const file = input.files?.[0];
  if (!file) return;

  void importQuoteFile(file);
  if (quoteFileInput.value) quoteFileInput.value.value = "";
}

async function importQuoteFile(file: File) {
  quoteImportLoading.value = true;
  importError.value = null;
  try {
    const preview = await clientsApi.importQuotePreview(props.customerCode, file, quoteImportType.value);
    importPreview.value = preview;
    showImportDialog.value = true;
  } catch (err: unknown) {
    const resp = (err as { response?: { data?: { error?: string; message?: string } } })?.response?.data;
    importError.value = resp?.error ?? resp?.message ?? "Unable to import this quote PDF.";
  } finally {
    quoteImportLoading.value = false;
  }
}

async function confirmQuoteImport() {
  if (!importPreview.value) return;
  creatingImportedQuote.value = true;
  try {
    await clientsApi.createImportedQuote(props.customerCode, {
      quote_type: importPreview.value.quote_type,
      extracted: importPreview.value.extracted,
      policy_number: importPreview.value.policy_number,
    });
    showImportDialog.value = false;
    toast.add({ severity: "success", summary: "Quote Imported", detail: "The imported quote is now available in Quotes.", life: 4000 });
    emit("reload");
  } catch (err: unknown) {
    const resp = (err as { response?: { data?: { error?: string; message?: string } } })?.response?.data;
    toast.add({ severity: "error", summary: "Import Failed", detail: resp?.error ?? resp?.message ?? "Unable to create the imported quote.", life: 5000 });
  } finally {
    creatingImportedQuote.value = false;
  }
}
</script>

<template>
  <div>
    <div class="flex items-center justify-between gap-3 mb-3">
      <div class="text-sm text-surface-500">Imported quotes appear here as pending policies.</div>
      <div class="flex items-center gap-2">
        <Select
          v-model="quoteImportType"
          :options="quoteTypeOptions"
          option-label="label"
          option-value="value"
          class="w-32"
          size="small"
        />
        <input ref="quoteFileInput" type="file" accept=".pdf" class="hidden" @change="onQuoteImportSelected" />
        <Button label="Import Quote" icon="pi pi-upload" size="small" :loading="quoteImportLoading" @click="quoteFileInput?.click()" />
      </div>
    </div>

    <DataTable :value="quotes" data-key="id" size="small" striped-rows>
      <template #empty>
        <div class="text-center py-8 text-surface-400 text-sm">
          No quotes found. Use Actions → New Policy to create one.
        </div>
      </template>
      <Column field="policy_number" header="Policy #" style="min-width: 130px">
        <template #body="{ data: q }">
          <span class="text-sm font-semibold text-surface-900">{{ q.policy_number }}</span>
        </template>
      </Column>
      <Column field="insurance_company" header="Insurer" style="min-width: 140px">
        <template #body="{ data: q }">
          <span class="text-sm text-surface-700">{{ q.insurance_company ?? "—" }}</span>
        </template>
      </Column>
      <Column field="line_of_business" header="LOB" style="min-width: 120px">
        <template #body="{ data: q }">
          <span class="text-sm text-surface-700">{{ q.line_of_business ?? "—" }}</span>
        </template>
      </Column>
      <Column header="Term" style="min-width: 210px">
        <template #body="{ data: q }">
          <span class="text-sm text-surface-700"
            >{{ formatDate(q.start_date) }} &ndash; {{ formatDate(q.expiry_date) }}</span
          >
        </template>
      </Column>
      <Column header="Premium" style="width: 120px">
        <template #body="{ data: q }">
          <span class="text-sm font-semibold text-surface-900">{{
            formatCurrency(q.premium)
          }}</span>
        </template>
      </Column>
      <Column header="Actions" style="width: 240px">
        <template #body="{ data: q }">
          <div class="flex items-center gap-0.5">
            <Button
              icon="pi pi-shield"
              size="small"
              text
              severity="secondary"
              v-tooltip.top="'Coverage'"
              @click.stop="onCoverage(q)"
            />
            <Button
              icon="pi pi-pencil"
              size="small"
              text
              severity="secondary"
              v-tooltip.top="'Edit Quote'"
              @click.stop="onEditQuote(q)"
            />
            <Button
              icon="pi pi-file-export"
              size="small"
              text
              severity="secondary"
              v-tooltip.top="'Generate Document'"
              @click.stop="onGenerateDoc(q)"
            />
            <Button
              icon="pi pi-check-circle"
              size="small"
              text
              severity="success"
              v-tooltip.top="'Issue Policy'"
              @click.stop="onOpenIssueDialog(q)"
            />
            <Button
              icon="pi pi-trash"
              size="small"
              text
              severity="danger"
              v-tooltip.top="'Delete Quote'"
              @click.stop="onOpenDeleteConfirm(q)"
            />
          </div>
        </template>
      </Column>
    </DataTable>

    <EditQuoteDialog
      v-if="editingQuote"
      v-model="showEditQuoteDialog"
      :quote="editingQuote"
      @success="onEditQuoteSuccess"
      @error="onEditQuoteError"
    />
    <IssueQuoteDialog
      v-if="issuingQuote"
      v-model="showIssueDialog"
      :quote="issuingQuote"
      :client-customer-code="customerCode"
      @success="onIssueSuccess"
      @error="onIssueError"
    />
    <GenerateDocumentDialog
      v-model="showGenerateDialog"
      :client-code="customerCode"
      :policies="quotes"
      :preselected-policy-id="generateDocPolicyId"
    />
    <Dialog
      v-model:visible="showImportDialog"
      header="Review Imported Quote"
      :style="{ width: 'min(640px, calc(100vw - 2rem))' }"
      modal
      :closable="!creatingImportedQuote"
    >
      <div v-if="importPreview" class="space-y-4">
        <div class="rounded-lg border border-surface-200 bg-surface-50 p-4">
          <p class="text-xs font-semibold uppercase tracking-[0.14em] text-surface-500 m-0">Quote preview</p>
          <div class="mt-3 grid gap-3 sm:grid-cols-2">
            <div>
              <p class="text-xs text-surface-400 m-0">Type</p>
              <p class="text-sm font-semibold text-surface-900 m-0">{{ importPreview.quote_type === 'home' ? 'Home' : 'Auto' }}</p>
            </div>
            <div>
              <p class="text-xs text-surface-400 m-0">Premium</p>
              <p class="text-sm font-semibold text-surface-900 m-0">{{ importPreview.premium != null ? formatCurrency(importPreview.premium) : '—' }}</p>
            </div>
            <div>
              <p class="text-xs text-surface-400 m-0">Policy #</p>
              <p class="text-sm font-semibold text-surface-900 m-0">{{ importPreview.policy_number }}</p>
            </div>
            <div>
              <p class="text-xs text-surface-400 m-0">Summary</p>
              <p class="text-sm text-surface-700 m-0">{{ importPreview.summary?.insured_name || importPreview.summary?.carrier || 'Imported quote data ready to save.' }}</p>
            </div>
          </div>
        </div>
        <div v-if="importPreview.quote_type === 'auto'" class="rounded-lg border border-surface-200 p-4">
          <p class="text-xs font-semibold uppercase tracking-[0.14em] text-surface-500 m-0">Auto import details</p>
          <p class="text-sm text-surface-700 mt-2 m-0">
            {{ importPreview.summary?.vehicles ?? 0 }} vehicle(s) and {{ importPreview.summary?.drivers ?? 0 }} driver(s) detected from the PDF.
          </p>
        </div>
        <div v-else class="rounded-lg border border-surface-200 p-4">
          <p class="text-xs font-semibold uppercase tracking-[0.14em] text-surface-500 m-0">Home import details</p>
          <p class="text-sm text-surface-700 mt-2 m-0">
            {{ importPreview.summary?.insured_name || 'Home quote' }} at {{ importPreview.summary?.location || 'unknown location' }}.
          </p>
        </div>
      </div>
      <div v-else class="text-sm text-surface-500">Select a PDF to inspect an imported quote.</div>
      <div v-if="importError" class="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{{ importError }}</div>
      <template #footer>
        <Button label="Cancel" severity="secondary" size="small" :disabled="creatingImportedQuote" @click="showImportDialog = false" />
        <Button label="Import Quote" icon="pi pi-check" size="small" :loading="creatingImportedQuote" :disabled="!importPreview" @click="confirmQuoteImport" />
      </template>
    </Dialog>

    <Dialog
      v-model:visible="showDeleteConfirm"
      header="Delete Quote"
      :style="{ width: '420px' }"
      modal
      :closable="!deleteLoading"
    >
      <p class="text-sm text-surface-700 m-0 pt-1">
        Delete quote <strong>{{ deletingQuote?.policy_number }}</strong
        >? This cannot be undone.
      </p>
      <template #footer>
        <Button
          label="Cancel"
          severity="secondary"
          size="small"
          :disabled="deleteLoading"
          @click="showDeleteConfirm = false"
        />
        <Button
          label="Delete"
          icon="pi pi-trash"
          severity="danger"
          size="small"
          :loading="deleteLoading"
          @click="onDeleteQuote"
        />
      </template>
    </Dialog>
  </div>
</template>
