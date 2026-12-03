<script setup lang="ts">
import { computed, onActivated, ref, useId, watch } from "vue";
import { getActivePinia } from "pinia";
import Button from "primevue/button";
import Checkbox from "primevue/checkbox";
import Dialog from "primevue/dialog";
import InputText from "primevue/inputtext";
import Message from "primevue/message";
import Select from "primevue/select";
import Skeleton from "primevue/skeleton";
import Tag from "primevue/tag";
import Textarea from "primevue/textarea";
import { useToast } from "primevue/usetoast";
import {
  policyRewriteDocumentsApi,
  rewriteDocumentDisplayName,
  type RewriteCertificate,
  type RewriteCertificateDeliveryMethod,
  type RewriteCertificateStatus,
} from "@/services/policyRewriteDocumentsApi";
import { useAuthStore } from "@/stores/auth";
import { formatDate } from "@/utils/formatters";
import { downloadNative, viewNative } from "@/utils/native";
import { documentErrorMessage } from "../services/documentGeneration";
import RewriteCommercialLiabilityCertDialog from "./RewriteCommercialLiabilityCertDialog.vue";

const props = defineProps<{
  customerCode: string;
  quoteId: number;
  quoteVersion?: number | null | undefined;
  policyNumber?: string | null | undefined;
  policyStartDate?: string | null | undefined;
  policyExpiryDate?: string | null | undefined;
  policyStatus?: string | null | undefined;
  accountOwnerId?: number | null | undefined;
  refreshKey?: number | undefined;
}>();

const emit = defineEmits<{
  changed: [];
}>();

const idPrefix = useId();
const authStore = getActivePinia() ? useAuthStore() : null;
function canCert(permissionKey: string): boolean {
  if (!authStore) return true;
  if (typeof authStore.canManageOwned === "function") {
    return authStore.canManageOwned(permissionKey, props.accountOwnerId);
  }
  return typeof authStore.hasPermission === "function"
    ? authStore.hasPermission(permissionKey)
    : true;
}
const canGenerateDocuments = computed(() => canCert("documents.generate"));

const policyStatusWarning = computed(() => {
  const s = (props.policyStatus ?? "").toLowerCase();
  if (s === "cancelled") {
    return "This policy is cancelled. You can still review or generate certificates if needed for historical proof, but verify coverage status before issuing new COIs.";
  }
  if (s === "expired") {
    return "This policy term has expired. Verify whether a renewal policy should be used before issuing new Certificates of Insurance.";
  }
  return "";
});

let toast: ReturnType<typeof useToast> | null = null;
try {
  toast = useToast();
} catch {
  toast = null;
}

const loading = ref(true);
const error = ref("");
const certificates = ref<RewriteCertificate[]>([]);
const priorTermCertificates = ref<RewriteCertificate[]>([]);
const smtpConfigured = ref(false);

const searchQuery = ref("");
const statusFilter = ref<"all" | RewriteCertificateStatus>("all");

const showIssueDialog = ref(false);
const reissueSource = ref<RewriteCertificate | null>(null);

// Batch renewal carryover modal state
interface BatchDraftRow {
  cert: RewriteCertificate;
  selected: boolean;
  descriptionLine1: string;
  deliveryEmail: string;
}
const showBatchDialog = ref(false);
const batchRows = ref<BatchDraftRow[]>([]);
const batchSubmitting = ref(false);
const batchError = ref("");

// Deliver / email modal state
const showDeliverDialog = ref(false);
const deliverTarget = ref<RewriteCertificate | null>(null);
const deliverTo = ref("");
const deliverCc = ref("");
const deliverSubject = ref("");
const deliverBody = ref("");
const deliverMethodBusy = ref<RewriteCertificateDeliveryMethod | null>(null);
const deliverSubmitting = computed(() => deliverMethodBusy.value !== null);
const deliverError = ref("");

const busyCertId = ref<number | null>(null);

const statusFilterOptions: Array<{ label: string; value: "all" | RewriteCertificateStatus }> = [
  { label: "All statuses", value: "all" },
  { label: "Active", value: "active" },
  { label: "Inactive (Job Done)", value: "inactive" },
  { label: "Superseded", value: "superseded" },
  { label: "Cancelled", value: "cancelled" },
];

const activeCount = computed(
  () => certificates.value.filter((row) => row.status === "active").length,
);

const filteredCertificates = computed(() => {
  const q = searchQuery.value.trim().toLowerCase();
  return certificates.value.filter((row) => {
    if (statusFilter.value !== "all" && row.status !== statusFilter.value) return false;
    if (!q) return true;
    const haystack = [
      row.certificate_holder?.name,
      row.certificate_holder?.city,
      row.additional_insured?.name,
      row.description_line1,
      row.description_line2,
      row.delivery_email,
      row.notes,
    ]
      .filter(Boolean)
      .join(" ")
      .toLowerCase();
    return haystack.includes(q);
  });
});

const selectedBatchCount = computed(
  () => batchRows.value.filter((row) => row.selected).length,
);

function holderDisplayName(cert: RewriteCertificate): string {
  return cert.certificate_holder?.name?.trim() || "General Proof (No Holder Named)";
}

function holderLocation(cert: RewriteCertificate): string {
  const h = cert.certificate_holder;
  if (!h) return "";
  return [h.address1, h.city, h.province].filter(Boolean).join(", ");
}

function statusSeverity(status: RewriteCertificateStatus): "success" | "secondary" | "info" | "danger" {
  if (status === "active") return "success";
  if (status === "superseded") return "info";
  if (status === "cancelled") return "danger";
  return "secondary";
}

function statusLabel(status: RewriteCertificateStatus): string {
  if (status === "active") return "Active";
  if (status === "inactive") return "Inactive";
  if (status === "superseded") return "Superseded";
  return "Cancelled";
}

function deliveryMethodLabel(method: string | null): string {
  if (method === "smtp") return "Email";
  if (method === "outlook_eml") return "Outlook Draft";
  if (method === "external") return "Logged";
  return "Delivered";
}

async function parseErrorMessage(cause: unknown, fallback: string): Promise<string> {
  const blob = (cause as { response?: { data?: unknown } })?.response?.data;
  if (blob instanceof Blob) {
    try {
      const text = await blob.text();
      const parsed = JSON.parse(text) as { message?: unknown };
      if (typeof parsed.message === "string" && parsed.message.trim()) {
        return parsed.message;
      }
    } catch {
      // Fall through to generic message extraction
    }
  }
  return documentErrorMessage(cause, fallback);
}

let latestRequest = 0;
async function load() {
  const request = ++latestRequest;
  loading.value = true;
  error.value = "";
  try {
    const res = await policyRewriteDocumentsApi.listQuoteCertificates(
      props.customerCode,
      props.quoteId,
    );
    if (request !== latestRequest) return;
    certificates.value = res.certificates;
    priorTermCertificates.value = res.prior_term_certificates;
    smtpConfigured.value = res.smtp_configured;
  } catch (cause: unknown) {
    if (request !== latestRequest) return;
    error.value = documentErrorMessage(cause, "Could not load tracked certificates.");
  } finally {
    if (request === latestRequest) loading.value = false;
  }
}

watch(
  () => [props.customerCode, props.quoteId] as const,
  () => {
    certificates.value = [];
    priorTermCertificates.value = [];
    error.value = "";
    showIssueDialog.value = false;
    showBatchDialog.value = false;
    showDeliverDialog.value = false;
  },
);

watch(
  () => [props.customerCode, props.quoteId, props.refreshKey] as const,
  () => {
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

function openNewCertificate() {
  reissueSource.value = null;
  showIssueDialog.value = true;
}

function openReissueCertificate(cert: RewriteCertificate) {
  reissueSource.value = cert;
  showIssueDialog.value = true;
}

function onCertificateGenerated() {
  emit("changed");
  void load();
}

function openBatchCarryover() {
  batchError.value = "";
  batchRows.value = priorTermCertificates.value.map((cert) => ({
    cert,
    selected: true,
    descriptionLine1: cert.description_line1 ?? "",
    deliveryEmail: cert.delivery_email ?? "",
  }));
  showBatchDialog.value = true;
}

async function submitBatchReissue() {
  const chosen = batchRows.value.filter((row) => row.selected);
  if (chosen.length === 0 || batchSubmitting.value) return;
  batchSubmitting.value = true;
  batchError.value = "";
  try {
    const res = await policyRewriteDocumentsApi.batchReissueCertificates(
      props.customerCode,
      props.quoteId,
      {
        saved_quote: true,
        ...(props.quoteVersion != null ? { version: props.quoteVersion } : {}),
        items: chosen.map((row) => ({
          source_certificate_id: row.cert.id,
          description_line1: row.descriptionLine1.trim() || null,
          delivery_email: row.deliveryEmail.trim() || null,
          supersede_previous: true,
        })),
      },
    );
    showBatchDialog.value = false;
    toast?.add({
      severity: "success",
      summary: "Certificates reissued",
      detail: `${res.count} renewal COI${res.count === 1 ? "" : "s"} generated and saved to Documents.`,
      life: 5000,
    });
    emit("changed");
    await load();
  } catch (cause: unknown) {
    batchError.value = documentErrorMessage(
      cause,
      "Could not reissue the selected certificates.",
    );
  } finally {
    batchSubmitting.value = false;
  }
}

async function openPdf(cert: RewriteCertificate) {
  if (!cert.document_id || busyCertId.value !== null) return;
  busyCertId.value = cert.id;
  try {
    const blob = await policyRewriteDocumentsApi.viewDocument(cert.document_id);
    await viewNative(
      rewriteDocumentDisplayName(cert.document_filename || `Certificate_${cert.id}.pdf`),
      blob,
    );
  } catch {
    toast?.add({
      severity: "error",
      summary: "Could not open PDF",
      detail: "The generated certificate PDF could not be opened.",
      life: 5000,
    });
  } finally {
    busyCertId.value = null;
  }
}

async function toggleActiveStatus(cert: RewriteCertificate) {
  if (busyCertId.value !== null) return;
  const nextStatus: "active" | "inactive" = cert.status === "active" ? "inactive" : "active";
  busyCertId.value = cert.id;
  try {
    await policyRewriteDocumentsApi.updateCertificate(
      props.customerCode,
      props.quoteId,
      cert.id,
      { status: nextStatus },
    );
    toast?.add({
      severity: "success",
      summary: nextStatus === "inactive" ? "Marked inactive" : "Reactivated",
      detail:
        nextStatus === "inactive"
          ? "This certificate will no longer be carried over at renewal."
          : "Certificate marked active.",
      life: 4000,
    });
    await load();
  } catch (cause: unknown) {
    toast?.add({
      severity: "error",
      summary: "Update failed",
      detail: documentErrorMessage(cause, "Could not update certificate status."),
      life: 5000,
    });
  } finally {
    busyCertId.value = null;
  }
}

function openDeliverDialog(cert: RewriteCertificate) {
  deliverTarget.value = cert;
  deliverTo.value = cert.delivery_email ?? "";
  deliverCc.value = "";
  const policyLabel = props.policyNumber || cert.policy_number || `Policy #${props.quoteId}`;
  const holder = cert.certificate_holder?.name?.trim();
  deliverSubject.value = holder
    ? `Certificate of Insurance — ${holder} (${policyLabel})`
    : `Certificate of Insurance (${policyLabel})`;
  const termRange =
    props.policyStartDate && props.policyExpiryDate
      ? ` (${props.policyStartDate} to ${props.policyExpiryDate})`
      : "";
  deliverBody.value =
    `Hello,\n\nPlease find attached the Certificate of Insurance for policy ${policyLabel}${termRange}.\n\n` +
    "Please let us know if you require any wording updates or additional copies.\n\nBest regards,";
  deliverError.value = "";
  showDeliverDialog.value = true;
}

async function submitDeliver(method: RewriteCertificateDeliveryMethod) {
  const target = deliverTarget.value;
  if (!target || deliverSubmitting.value) return;
  const to = deliverTo.value.trim();
  if (!to) {
    deliverError.value = "Enter a recipient email address.";
    return;
  }
  const ccList = deliverCc.value
    .split(/[;,]/)
    .map((v) => v.trim())
    .filter(Boolean);

  deliverMethodBusy.value = method;
  deliverError.value = "";
  try {
    if (method === "outlook_eml") {
      const { blob, filename } = await policyRewriteDocumentsApi.exportCertificateEml(
        props.customerCode,
        props.quoteId,
        target.id,
        {
          to_email: to,
          cc_emails: ccList,
          subject: deliverSubject.value.trim() || null,
          body: deliverBody.value.trim() || null,
          use_branded_html: true,
        },
      );
      await downloadNative(filename, blob);
      toast?.add({
        severity: "success",
        summary: "Outlook draft downloaded",
        detail: `Saved ${filename} with the COI PDF attached and logged delivery.`,
        life: 5000,
      });
    } else {
      await policyRewriteDocumentsApi.deliverCertificate(
        props.customerCode,
        props.quoteId,
        target.id,
        {
          method,
          to_email: to,
          cc_emails: ccList,
          subject: deliverSubject.value.trim() || null,
          body: deliverBody.value.trim() || null,
          use_branded_html: true,
        },
      );
      toast?.add({
        severity: "success",
        summary: method === "smtp" ? "Certificate emailed" : "Delivery logged",
        detail:
          method === "smtp"
            ? `Sent Certificate of Insurance to ${to}.`
            : `Logged delivery to ${to} on this certificate.`,
        life: 5000,
      });
    }
    showDeliverDialog.value = false;
    await load();
  } catch (cause: unknown) {
    deliverError.value = await parseErrorMessage(
      cause,
      "Could not deliver this certificate right now.",
    );
  } finally {
    deliverMethodBusy.value = null;
  }
}
</script>

<template>
  <div class="space-y-4" data-testid="rewrite-certificates-panel">
    <Message v-if="policyStatusWarning" severity="warn" :closable="false" data-testid="coi-policy-status-warning">
      {{ policyStatusWarning }}
    </Message>

    <!-- Top Controls -->
    <div class="flex flex-wrap items-center justify-between gap-3">
      <div class="flex flex-wrap items-center gap-2">
        <InputText
          v-model="searchQuery"
          placeholder="Search holder, wording, or email..."
          aria-label="Search certificates"
          size="small"
          class="w-64"
          data-testid="coi-search-input"
        />
        <Select
          v-model="statusFilter"
          :options="statusFilterOptions"
          option-label="label"
          option-value="value"
          aria-label="Filter certificates by status"
          size="small"
          class="w-44"
          data-testid="coi-status-filter"
        />
        <span class="text-xs text-surface-500 tabular-nums">
          {{ activeCount }} active · {{ certificates.length }} total
        </span>
      </div>

      <div v-if="canGenerateDocuments" class="flex items-center gap-2">
        <Button
          v-if="priorTermCertificates.length > 0"
          :label="`Carry Over Prior COIs (${priorTermCertificates.length})`"
          icon="pi pi-history"
          severity="info"
          outlined
          size="small"
          data-testid="coi-carryover-btn"
          @click="openBatchCarryover"
        />
        <Button
          label="New Certificate (COI)"
          icon="pi pi-plus"
          size="small"
          data-testid="coi-new-btn"
          @click="openNewCertificate"
        />
      </div>
    </div>

    <!-- Renewal Carryover Prompt Banner -->
    <Message
      v-if="canGenerateDocuments && priorTermCertificates.length > 0"
      severity="info"
      :closable="false"
      data-testid="coi-renewal-banner"
    >
      <div class="flex flex-wrap items-center justify-between gap-3">
        <span>
          <strong>{{ priorTermCertificates.length }}</strong> active
          {{ priorTermCertificates.length === 1 ? "certificate" : "certificates" }} from the prior
          policy term can be reissued onto this renewal with all holder details and wording
          pre-filled.
        </span>
        <Button
          label="Review &amp; Reissue"
          icon="pi pi-refresh"
          size="small"
          severity="info"
          @click="openBatchCarryover"
        />
      </div>
    </Message>

    <Message v-if="error" severity="error" :closable="false">{{ error }}</Message>

    <div v-if="loading" class="space-y-2">
      <Skeleton height="4.5rem" />
      <Skeleton height="4.5rem" />
    </div>

    <div
      v-else-if="filteredCertificates.length === 0"
      class="rounded-[2px] border border-dashed border-surface-300 bg-surface-50/60 px-6 py-8 text-center"
      data-testid="coi-empty-state"
    >
      <i class="pi pi-verified text-2xl text-surface-400 mb-2 block" aria-hidden="true" />
      <p class="m-0 text-sm font-medium text-surface-700">
        {{
          certificates.length === 0
            ? "No Certificates of Insurance issued for this policy term yet."
            : "No certificates match your current filter."
        }}
      </p>
      <p v-if="certificates.length === 0" class="m-0 mt-1 text-xs text-surface-500">
        Every Commercial Liability COI you generate is automatically tracked here for one-click
        emailing, reissuing, renewal carryover, and cancellation notice alerts.
      </p>
    </div>

    <!-- Certificate Register List -->
    <div v-else class="space-y-2.5" data-testid="coi-list">
      <div
        v-for="cert in filteredCertificates"
        :key="cert.id"
        class="rounded-[2px] border border-surface-200 bg-surface-0 p-3.5 transition-colors hover:border-surface-300"
        data-testid="coi-card"
      >
        <div class="flex flex-wrap items-start justify-between gap-3">
          <div class="min-w-0 flex-1 space-y-1">
            <div class="flex flex-wrap items-center gap-2">
              <span class="text-sm font-semibold text-surface-900">
                {{ holderDisplayName(cert) }}
              </span>
              <Tag :value="statusLabel(cert.status)" :severity="statusSeverity(cert.status)" />
              <Tag
                v-if="cert.cancellation_notice_days"
                :value="`${cert.cancellation_notice_days}-day cancel notice`"
                severity="warn"
              />
              <span
                v-if="cert.reissued_from_id"
                class="text-[11px] font-medium text-surface-500"
              >
                Reissued from #{{ cert.reissued_from_id }}
              </span>
            </div>

            <div v-if="holderLocation(cert)" class="text-xs text-surface-500">
              {{ holderLocation(cert) }}
            </div>

            <div v-if="cert.additional_insured?.name" class="text-xs text-surface-700">
              <span class="font-semibold text-surface-600">Additional Insured:</span>
              {{ cert.additional_insured.name }}
              <span v-if="cert.additional_insured_same_as_holder" class="text-surface-400">
                (Same as holder)
              </span>
            </div>

            <div
              v-if="cert.description_line1 || cert.description_line2"
              class="text-xs text-surface-700"
            >
              <span class="font-semibold text-surface-600">Wording:</span>
              {{ [cert.description_line1, cert.description_line2].filter(Boolean).join(" — ") }}
            </div>

            <div class="flex flex-wrap items-center gap-x-4 gap-y-1 pt-1 text-[11px] text-surface-500">
              <span>
                Issued {{ cert.issued_at ? formatDate(cert.issued_at) : "—" }}
                <template v-if="cert.issued_by_email"> by {{ cert.issued_by_email }}</template>
              </span>
              <span
                v-if="cert.sent_at"
                class="inline-flex items-center gap-1 font-medium text-green-700 dark:text-green-400"
              >
                <i class="pi pi-check-circle text-[10px]" aria-hidden="true" />
                {{ deliveryMethodLabel(cert.delivery_method) }} to {{ cert.delivery_email }} ·
                {{ formatDate(cert.sent_at) }}
              </span>
              <span v-else-if="cert.delivery_email" class="text-surface-500">
                Not sent yet · {{ cert.delivery_email }}
              </span>
              <span v-else class="text-surface-400">Not emailed yet</span>
            </div>
          </div>

          <!-- Row Actions -->
          <div class="flex flex-wrap items-center gap-1.5 shrink-0">
            <Button
              v-if="cert.document_id"
              label="PDF"
              icon="pi pi-file-pdf"
              severity="secondary"
              outlined
              size="small"
              :loading="busyCertId === cert.id"
              data-testid="coi-open-pdf-btn"
              @click="openPdf(cert)"
            />
            <Button
              v-if="cert.document_id && canGenerateDocuments"
              :label="cert.sent_at ? 'Resend' : 'Email COI'"
              icon="pi pi-envelope"
              severity="secondary"
              outlined
              size="small"
              data-testid="coi-deliver-btn"
              @click="openDeliverDialog(cert)"
            />
            <Button
              v-if="canGenerateDocuments"
              label="Reissue"
              icon="pi pi-refresh"
              severity="secondary"
              outlined
              size="small"
              data-testid="coi-reissue-btn"
              @click="openReissueCertificate(cert)"
            />
            <Button
              v-if="canGenerateDocuments && (cert.status === 'active' || cert.status === 'inactive')"
              :label="cert.status === 'active' ? 'Mark Job Done' : 'Reactivate'"
              :icon="cert.status === 'active' ? 'pi pi-check' : 'pi pi-replay'"
              severity="secondary"
              text
              size="small"
              :loading="busyCertId === cert.id"
              data-testid="coi-toggle-status-btn"
              @click="toggleActiveStatus(cert)"
            />
          </div>
        </div>
      </div>
    </div>

    <!-- Single Issue / Reissue COI Dialog -->
    <RewriteCommercialLiabilityCertDialog
      v-model="showIssueDialog"
      :customer-code="customerCode"
      :quote-id="quoteId"
      :reissue-source="reissueSource"
      initial-source-key="quote"
      @generated="onCertificateGenerated"
    />

    <!-- Batch Renewal Carryover Dialog -->
    <Dialog
      v-model:visible="showBatchDialog"
      header="Carry Over &amp; Reissue Prior-Term COIs"
      modal
      :style="{ width: '780px', maxWidth: 'calc(100vw - 2rem)' }"
      :closable="!batchSubmitting"
      :close-on-escape="!batchSubmitting"
      data-testid="coi-batch-dialog"
    >
      <div class="space-y-3">
        <p class="m-0 text-sm text-surface-700">
          Select which active certificate holders from the prior term should receive updated
          Certificates of Insurance for this renewal term. Uncheck completed projects so they aren't
          reissued.
        </p>

        <Message v-if="batchError" severity="error" :closable="false">{{ batchError }}</Message>

        <div class="max-h-[55vh] space-y-2.5 overflow-y-auto pr-1">
          <div
            v-for="row in batchRows"
            :key="row.cert.id"
            class="rounded-[2px] border p-3 transition-colors"
            :class="
              row.selected
                ? 'border-primary/40 bg-primary/5'
                : 'border-surface-200 bg-surface-50 opacity-70'
            "
          >
            <div class="flex items-start gap-2.5">
              <Checkbox
                v-model="row.selected"
                binary
                :input-id="`${idPrefix}-batch-coi-${row.cert.id}`"
                :disabled="batchSubmitting"
                class="mt-0.5"
              />
              <div class="min-w-0 flex-1 space-y-2">
                <div class="flex flex-wrap items-center gap-2">
                  <label
                    :for="`${idPrefix}-batch-coi-${row.cert.id}`"
                    class="text-sm font-semibold text-surface-900 cursor-pointer"
                  >
                    {{ holderDisplayName(row.cert) }}
                  </label>
                  <Tag
                    v-if="row.cert.cancellation_notice_days"
                    :value="`${row.cert.cancellation_notice_days}d notice`"
                    severity="warn"
                  />
                  <span
                    v-if="row.cert.additional_insured?.name"
                    class="text-xs text-surface-500"
                  >
                    AI: {{ row.cert.additional_insured.name }}
                  </span>
                </div>

                <div v-if="row.selected" class="grid grid-cols-1 gap-2 sm:grid-cols-2">
                  <div>
                    <label
                      :for="`${idPrefix}-batch-wording-${row.cert.id}`"
                      class="mb-0.5 block text-[11px] font-medium text-surface-500"
                    >
                      Job / Certificate Wording (Line 2)
                    </label>
                    <InputText
                      :id="`${idPrefix}-batch-wording-${row.cert.id}`"
                      v-model="row.descriptionLine1"
                      size="small"
                      class="w-full"
                      placeholder="Optional job / contract reference"
                      :disabled="batchSubmitting"
                    />
                  </div>
                  <div>
                    <label
                      :for="`${idPrefix}-batch-email-${row.cert.id}`"
                      class="mb-0.5 block text-[11px] font-medium text-surface-500"
                    >
                      Delivery Email
                    </label>
                    <InputText
                      :id="`${idPrefix}-batch-email-${row.cert.id}`"
                      v-model="row.deliveryEmail"
                      type="email"
                      size="small"
                      class="w-full"
                      placeholder="certificates@holder.com"
                      :disabled="batchSubmitting"
                    />
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      <template #footer>
        <Button
          label="Cancel"
          severity="secondary"
          text
          :disabled="batchSubmitting"
          @click="showBatchDialog = false"
        />
        <Button
          :label="`Reissue Selected (${selectedBatchCount})`"
          icon="pi pi-refresh"
          :loading="batchSubmitting"
          :disabled="selectedBatchCount === 0 || batchSubmitting"
          data-testid="coi-batch-submit-btn"
          @click="submitBatchReissue"
        />
      </template>
    </Dialog>

    <!-- Deliver / Email COI Dialog -->
    <Dialog
      v-model:visible="showDeliverDialog"
      header="Email / Deliver Certificate of Insurance"
      modal
      :style="{ width: '620px', maxWidth: 'calc(100vw - 2rem)' }"
      :closable="!deliverSubmitting"
      :close-on-escape="!deliverSubmitting"
      data-testid="coi-deliver-dialog"
    >
      <div class="space-y-3">
        <Message v-if="deliverError" severity="error" :closable="false">{{ deliverError }}</Message>

        <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div>
            <label
              :for="`${idPrefix}-deliver-to`"
              class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500"
            >
              Recipient Email *
            </label>
            <InputText
              :id="`${idPrefix}-deliver-to`"
              v-model="deliverTo"
              type="email"
              size="small"
              class="w-full"
              placeholder="certificates@holder.com"
              :disabled="deliverSubmitting"
              data-testid="coi-deliver-to"
            />
          </div>
          <div>
            <label
              :for="`${idPrefix}-deliver-cc`"
              class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500"
            >
              CC (Optional)
            </label>
            <InputText
              :id="`${idPrefix}-deliver-cc`"
              v-model="deliverCc"
              size="small"
              class="w-full"
              placeholder="client@company.com"
              :disabled="deliverSubmitting"
            />
          </div>
        </div>

        <div>
          <label
            :for="`${idPrefix}-deliver-subject`"
            class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500"
          >
            Subject
          </label>
          <InputText
            :id="`${idPrefix}-deliver-subject`"
            v-model="deliverSubject"
            size="small"
            class="w-full"
            :disabled="deliverSubmitting"
          />
        </div>

        <div>
          <label
            :for="`${idPrefix}-deliver-body`"
            class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500"
          >
            Message
          </label>
          <Textarea
            :id="`${idPrefix}-deliver-body`"
            v-model="deliverBody"
            rows="5"
            class="w-full text-sm"
            :disabled="deliverSubmitting"
          />
        </div>

        <p class="m-0 text-xs text-surface-500">
          The generated COI PDF will be attached automatically and delivery will be recorded on this
          certificate and the account's activity timeline.
        </p>
      </div>

      <template #footer>
        <div class="flex flex-wrap items-center justify-end gap-2">
          <Button
            label="Cancel"
            severity="secondary"
            text
            :disabled="deliverSubmitting"
            @click="showDeliverDialog = false"
          />
          <Button
            label="Log Manual Send"
            icon="pi pi-check"
            severity="secondary"
            outlined
            size="small"
            :loading="deliverMethodBusy === 'external'"
            :disabled="deliverSubmitting"
            data-testid="coi-deliver-external-btn"
            @click="submitDeliver('external')"
          />
          <Button
            label="Outlook Draft (.eml)"
            icon="pi pi-download"
            severity="secondary"
            size="small"
            :loading="deliverMethodBusy === 'outlook_eml'"
            :disabled="deliverSubmitting"
            data-testid="coi-deliver-eml-btn"
            @click="submitDeliver('outlook_eml')"
          />
          <Button
            v-if="smtpConfigured"
            label="Send Email Now"
            icon="pi pi-send"
            size="small"
            :loading="deliverMethodBusy === 'smtp'"
            :disabled="deliverSubmitting"
            data-testid="coi-deliver-smtp-btn"
            @click="submitDeliver('smtp')"
          />
        </div>
      </template>
    </Dialog>
  </div>
</template>
