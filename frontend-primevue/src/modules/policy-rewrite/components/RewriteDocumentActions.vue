<script setup lang="ts">
import { computed, onUnmounted, ref, watch } from "vue";
import { getActivePinia } from "pinia";
import Button from "primevue/button";
import Menu from "primevue/menu";
import type { MenuItem } from "primevue/menuitem";
import { useToast } from "primevue/usetoast";
import {
  policyRewriteApi,
  type RewriteAutoQuoteProposalSource,
} from "@/services/policyRewriteApi";
import {
  policyRewriteDocumentsApi,
  rewriteDocumentDisplayName,
  type RewriteGeneratedDocument,
} from "@/services/policyRewriteDocumentsApi";
import { useAuthStore } from "@/stores/auth";
import { downloadNative } from "@/utils/native";
import type { RewriteDocumentContext } from "../services/documentGeneration";
import RewriteGenerateDocumentDialog from "./RewriteGenerateDocumentDialog.vue";
import RewriteLiabilitySlipsDialog from "./RewriteLiabilitySlipsDialog.vue";
import RewriteAutoBinderDialog from "./RewriteAutoBinderDialog.vue";
import RewriteHomeBinderDialog from "./RewriteHomeBinderDialog.vue";
import RewriteCommercialLiabilityCertDialog from "./RewriteCommercialLiabilityCertDialog.vue";
import RewritePolicyChangeLetterDialog from "./RewritePolicyChangeLetterDialog.vue";
import RewriteAutoQuoteEmailDialog from "./RewriteAutoQuoteEmailDialog.vue";

const props = defineProps<{
  customerCode: string;
  quoteId: number;
  context: RewriteDocumentContext | null;
  compact?: boolean;
  menuMode?: boolean;
  liabilitySlips?: boolean;
  autoBinder?: boolean;
  homeBinder?: boolean;
  commercialLiabilityCert?: boolean;
  commercialVehicleSupplement?: boolean;
  policyChangeLetter?: boolean;
  quoteProposal?: boolean;
  quoteVersion?: number | null;
  initialSourceKey?: string;
  accountOwnerId?: number | null;
  disabled?: boolean;
}>();
const emit = defineEmits<{ generated: [document: RewriteGeneratedDocument] }>();
const authStore = getActivePinia() ? useAuthStore() : null;
function canAction(permissionKey: string): boolean {
  if (!authStore) return true;
  if (typeof authStore.canManageOwned === "function") {
    return authStore.canManageOwned(permissionKey, props.accountOwnerId);
  }
  return typeof authStore.hasPermission === "function"
    ? authStore.hasPermission(permissionKey)
    : true;
}
const canReadDocuments = computed(() => canAction("documents.read"));
const canGenerateDocuments = computed(() => canAction("documents.generate"));
const canEmailProposal = computed(() => canAction("clients.write"));

let disposed = false;
onUnmounted(() => {
  disposed = true;
});
const showDocument = ref(false);
const showSlips = ref(false);
const showBinder = ref(false);
const showHomeBinderDialog = ref(false);
const showCommercialCert = ref(false);
const showChangeLetterDialog = ref(false);
const showQuoteEmail = ref(false);
const downloadingProposal = ref(false);
const generatingCvs = ref(false);
const docsMenuRef = ref();

let toast: ReturnType<typeof useToast> | null = null;
try {
  toast = useToast();
} catch {
  toast = null;
}

const proposalContractType = computed<"auto" | "home" | null>(() => {
  if (!props.quoteProposal) return null;
  if (props.context?.contractType === "auto" || props.context?.contractType === "home") {
    return props.context.contractType;
  }
  return null;
});
const showQuoteProposal = computed(() => proposalContractType.value !== null);
const showAutoBinder = computed(
  () => Boolean(props.autoBinder) && props.context?.contractType === "auto",
);
const showHomeBinder = computed(
  () => Boolean(props.homeBinder) && props.context?.contractType === "home",
);
const showCommercialLiabilityCert = computed(
  () => Boolean(props.commercialLiabilityCert) && props.context?.contractType === "commercial",
);
const showCommercialVehicleSupplement = computed(
  () => Boolean(props.commercialVehicleSupplement) && props.context?.contractType === "auto",
);
const cvsSourceAvailable = computed(() => {
  const key = props.initialSourceKey ?? "";
  if (key.startsWith("revision:")) {
    const revId = Number(key.slice("revision:".length));
    return Number.isSafeInteger(revId) && revId > 0;
  }
  return Boolean(props.quoteVersion);
});

async function generateCvsPdf() {
  if (generatingCvs.value || props.disabled || !canGenerateDocuments.value) return;
  const targetCustomerCode = props.customerCode;
  const targetQuoteId = props.quoteId;
  const key = props.initialSourceKey ?? "";
  let payload: { revision_id?: number; saved_quote?: boolean; version?: number };
  if (key.startsWith("revision:")) {
    const revId = Number(key.slice("revision:".length));
    if (!Number.isSafeInteger(revId) || revId <= 0) return;
    payload = { revision_id: revId };
  } else {
    if (!props.quoteVersion) return;
    payload = { saved_quote: true, version: props.quoteVersion };
  }
  generatingCvs.value = true;
  try {
    const result = await policyRewriteDocumentsApi.generateCommercialVehicleSupplement(
      targetCustomerCode,
      targetQuoteId,
      payload,
    );
    if (disposed || targetCustomerCode !== props.customerCode || targetQuoteId !== props.quoteId) {
      return;
    }
    emit("generated", result.document);
    const blob = await policyRewriteDocumentsApi.downloadDocument(result.document.id);
    if (disposed || targetCustomerCode !== props.customerCode || targetQuoteId !== props.quoteId) {
      return;
    }
    const savedMessage = await downloadNative(
      rewriteDocumentDisplayName(result.document.filename),
      blob,
    );
    toast?.add({
      severity: "success",
      summary: "CSIO CVS generated",
      detail: savedMessage || "Commercial Vehicle Supplement saved to policy documents.",
      life: 5000,
    });
  } catch (cause: unknown) {
    if (disposed || targetCustomerCode !== props.customerCode || targetQuoteId !== props.quoteId) {
      return;
    }
    const response = cause as { response?: { data?: { message?: string } } };
    const message =
      response.response?.data?.message ??
      (cause instanceof Error
        ? cause.message
        : "Could not generate the Commercial Vehicle Supplement PDF.");
    toast?.add({
      severity: "error",
      summary: "CVS generation failed",
      detail: message,
      life: 6000,
    });
  } finally {
    generatingCvs.value = false;
  }
}

function proposalSource(): RewriteAutoQuoteProposalSource {
  const key = props.initialSourceKey ?? "";
  if (key.startsWith("revision:")) {
    const revId = Number(key.slice("revision:".length));
    if (Number.isSafeInteger(revId) && revId > 0) {
      return { revision_id: revId };
    }
  }
  return { saved_quote: true };
}

async function downloadProposal() {
  const contractType = proposalContractType.value;
  if (downloadingProposal.value || props.disabled || !contractType || !canReadDocuments.value) return;
  const targetCustomerCode = props.customerCode;
  const targetQuoteId = props.quoteId;
  downloadingProposal.value = true;
  try {
    const { blob, filename } =
      contractType === "home"
        ? await policyRewriteApi.downloadHomeQuoteProposal(
            targetCustomerCode,
            targetQuoteId,
            proposalSource(),
          )
        : await policyRewriteApi.downloadAutoQuoteProposal(
            targetCustomerCode,
            targetQuoteId,
            proposalSource(),
          );
    if (disposed || targetCustomerCode !== props.customerCode || targetQuoteId !== props.quoteId) {
      return;
    }
    const savedMessage = await downloadNative(filename, blob);
    if (savedMessage && toast) {
      toast.add({
        severity: "success",
        summary: "Quote proposal downloaded",
        detail: savedMessage,
        life: 5000,
      });
    }
  } catch (cause: unknown) {
    if (disposed || targetCustomerCode !== props.customerCode || targetQuoteId !== props.quoteId) {
      return;
    }
    const response = cause as { response?: { data?: { message?: string } } };
    const message =
      response.response?.data?.message ??
      (cause instanceof Error
        ? cause.message
        : `Could not generate the ${contractType === "home" ? "Home" : "Auto"} quote proposal PDF.`);
    toast?.add({
      severity: "error",
      summary: "Quote proposal failed",
      detail: message,
      life: 6000,
    });
  } finally {
    downloadingProposal.value = false;
  }
}

const docsMenuItems = computed<MenuItem[]>(() => {
  const groups: MenuItem[] = [];
  if (canGenerateDocuments.value) {
    const policyDocItems: MenuItem[] = [];
    if (showAutoBinder.value) {
      policyDocItems.push({
        label: "Auto Binder",
        icon: "pi pi-file-check",
        disabled: Boolean(props.disabled),
        command: () => {
          showBinder.value = true;
        },
      });
    }
    if (showHomeBinder.value) {
      policyDocItems.push({
        label: "Home Binder",
        icon: "pi pi-file-check",
        disabled: Boolean(props.disabled),
        command: () => {
          showHomeBinderDialog.value = true;
        },
      });
    }
    if (showCommercialLiabilityCert.value) {
      policyDocItems.push({
        label: "Certificate of Liability",
        icon: "pi pi-verified",
        disabled: Boolean(props.disabled),
        command: () => {
          showCommercialCert.value = true;
        },
      });
    }
    if (props.liabilitySlips) {
      policyDocItems.push({
        label: "Pink Slips / Liability Slips",
        icon: "pi pi-id-card",
        disabled: Boolean(props.disabled),
        command: () => {
          showSlips.value = true;
        },
      });
    }
    if (showCommercialVehicleSupplement.value) {
      policyDocItems.push({
        label: "CSIO Commercial Vehicle Supplement (CVS)",
        icon: "pi pi-file-pdf",
        disabled: Boolean(props.disabled || generatingCvs.value || !cvsSourceAvailable.value),
        command: () => {
          void generateCvsPdf();
        },
      });
    }
    if (props.policyChangeLetter) {
      policyDocItems.push({
        label: "Policy Change Letter",
        icon: "pi pi-file-pdf",
        disabled: Boolean(props.disabled),
        command: () => {
          showChangeLetterDialog.value = true;
        },
      });
    }
    policyDocItems.push({
      label: "Generate Document",
      icon: "pi pi-file-plus",
      disabled: Boolean(props.disabled || !props.context),
      command: () => {
        showDocument.value = true;
      },
    });
    groups.push({ label: "Policy Documents", items: policyDocItems });
  }

  if (showQuoteProposal.value) {
    const proposalItems: MenuItem[] = [];
    if (canReadDocuments.value) {
      proposalItems.push({
        label: "Quote Proposal PDF",
        icon: "pi pi-file-pdf",
        disabled: Boolean(props.disabled || downloadingProposal.value),
        command: () => {
          void downloadProposal();
        },
      });
    }
    if (canEmailProposal.value) {
      proposalItems.push({
        label: "Email Quote Proposal",
        icon: "pi pi-envelope",
        disabled: Boolean(props.disabled),
        command: () => {
          showQuoteEmail.value = true;
        },
      });
    }
    if (proposalItems.length > 0) {
      if (groups.length > 0) groups.push({ separator: true });
      groups.push({ label: "Proposals", items: proposalItems });
    }
  }
  return groups;
});

function toggleDocsMenu(event: Event) {
  docsMenuRef.value?.toggle(event);
}

watch(
  () => [props.customerCode, props.quoteId],
  () => {
    showDocument.value = false;
    showSlips.value = false;
    showBinder.value = false;
    showHomeBinderDialog.value = false;
    showCommercialCert.value = false;
    showChangeLetterDialog.value = false;
    showQuoteEmail.value = false;
  },
);
</script>

<template>
  <div class="inline-flex flex-wrap items-center gap-1">
    <template v-if="menuMode">
      <template v-if="docsMenuItems.length > 0">
        <Button
          label="Documents"
          icon="pi pi-chevron-down"
          icon-pos="right"
          severity="secondary"
          outlined
          size="small"
          :loading="downloadingProposal || generatingCvs"
          :disabled="disabled"
          aria-label="Documents menu"
          @click.stop="toggleDocsMenu"
        />
        <Menu ref="docsMenuRef" :model="docsMenuItems" popup />
      </template>
    </template>
    <template v-else>
      <Button
        v-if="showQuoteProposal && canReadDocuments"
        :label="compact ? undefined : 'Quote proposal'"
        icon="pi pi-file-pdf"
        aria-label="Quote proposal"
        title="Download quote proposal PDF"
        severity="secondary"
        :loading="downloadingProposal"
        :disabled="disabled || downloadingProposal"
        :text="compact"
        :outlined="!compact"
        :size="compact ? 'small' : undefined"
        @click.stop="downloadProposal"
      />
      <Button
        v-if="showQuoteProposal && canEmailProposal"
        :label="compact ? undefined : 'Email proposal'"
        icon="pi pi-envelope"
        aria-label="Email quote proposal"
        title="Email quote proposal"
        severity="secondary"
        :disabled="disabled"
        :text="compact"
        :outlined="!compact"
        :size="compact ? 'small' : undefined"
        @click.stop="showQuoteEmail = true"
      />
      <Button
        v-if="showAutoBinder && canGenerateDocuments"
        :label="compact ? undefined : 'Auto binder'"
        icon="pi pi-file-check"
        aria-label="Auto binder"
        title="Generate auto insurance binder"
        severity="secondary"
        :disabled="disabled"
        :text="compact"
        :outlined="!compact"
        :size="compact ? 'small' : undefined"
        @click.stop="showBinder = true"
      />
      <Button
        v-if="showHomeBinder && canGenerateDocuments"
        :label="compact ? undefined : 'Home binder'"
        icon="pi pi-file-check"
        aria-label="Home binder"
        title="Generate home insurance binder"
        severity="secondary"
        :disabled="disabled"
        :text="compact"
        :outlined="!compact"
        :size="compact ? 'small' : undefined"
        @click.stop="showHomeBinderDialog = true"
      />
      <Button
        v-if="showCommercialLiabilityCert && canGenerateDocuments"
        :label="compact ? undefined : 'Certificate of liability'"
        icon="pi pi-verified"
        aria-label="Certificate of liability"
        title="Generate certificate of liability insurance"
        severity="secondary"
        :disabled="disabled"
        :text="compact"
        :outlined="!compact"
        :size="compact ? 'small' : undefined"
        @click.stop="showCommercialCert = true"
      />
      <Button
        v-if="liabilitySlips && canGenerateDocuments"
        :label="compact ? undefined : 'Liability slips'"
        icon="pi pi-id-card"
        aria-label="Liability slips"
        title="Liability slips"
        severity="secondary"
        :disabled="disabled"
        :text="compact"
        :outlined="!compact"
        :size="compact ? 'small' : undefined"
        @click.stop="showSlips = true"
      />
      <Button
        v-if="showCommercialVehicleSupplement && canGenerateDocuments"
        :label="compact ? undefined : 'CSIO CVS'"
        icon="pi pi-file-pdf"
        aria-label="CSIO Commercial Vehicle Supplement"
        title="Generate CSIO Commercial Vehicle Supplement PDF"
        severity="secondary"
        :loading="generatingCvs"
        :disabled="disabled || generatingCvs || !cvsSourceAvailable"
        :text="compact"
        :outlined="!compact"
        :size="compact ? 'small' : undefined"
        @click.stop="generateCvsPdf"
      />
      <Button
        v-if="policyChangeLetter && canGenerateDocuments"
        :label="compact ? undefined : 'Change letter'"
        icon="pi pi-file-pdf"
        aria-label="Policy Change Letter"
        title="Generate Policy Change Letter PDF"
        severity="secondary"
        :disabled="disabled"
        :text="compact"
        :outlined="!compact"
        :size="compact ? 'small' : undefined"
        @click.stop="showChangeLetterDialog = true"
      />
      <Button
        v-if="canGenerateDocuments"
        :label="compact ? undefined : 'Generate document'"
        icon="pi pi-file-plus"
        aria-label="Generate document"
        :title="context ? 'Generate document' : 'The saved document source is unavailable'"
        severity="secondary"
        :disabled="disabled || !context"
        :text="compact"
        :outlined="!compact"
        :size="compact ? 'small' : undefined"
        @click.stop="showDocument = true"
      />
    </template>
    <RewriteGenerateDocumentDialog
      v-if="context && showDocument"
      v-model="showDocument"
      v-bind="context"
      :customer-code="customerCode"
      :quote-id="quoteId"
      :initial-source-key="initialSourceKey"
      preview-on-success
      @generated="emit('generated', $event)"
    />
    <RewriteLiabilitySlipsDialog
      v-if="showSlips"
      v-model="showSlips"
      :customer-code="customerCode"
      :quote-id="quoteId"
      :initial-source-key="initialSourceKey"
      @generated="emit('generated', $event)"
    />
    <RewriteAutoBinderDialog
      v-if="showBinder"
      v-model="showBinder"
      :customer-code="customerCode"
      :quote-id="quoteId"
      :initial-source-key="initialSourceKey"
      @generated="emit('generated', $event)"
    />
    <RewriteHomeBinderDialog
      v-if="showHomeBinderDialog"
      v-model="showHomeBinderDialog"
      :customer-code="customerCode"
      :quote-id="quoteId"
      :initial-source-key="initialSourceKey"
      @generated="emit('generated', $event)"
    />
    <RewriteCommercialLiabilityCertDialog
      v-if="showCommercialCert"
      v-model="showCommercialCert"
      :customer-code="customerCode"
      :quote-id="quoteId"
      :initial-source-key="initialSourceKey"
      @generated="emit('generated', $event)"
    />
    <RewritePolicyChangeLetterDialog
      v-if="showChangeLetterDialog"
      v-model:visible="showChangeLetterDialog"
      :customer-code="customerCode"
      :quote-id="quoteId"
      @generated="emit('generated', $event)"
    />
    <RewriteAutoQuoteEmailDialog
      v-if="showQuoteEmail && proposalContractType"
      v-model="showQuoteEmail"
      :customer-code="customerCode"
      :quote-id="quoteId"
      :contract-type="proposalContractType"
      :initial-source-key="initialSourceKey"
    />
  </div>
</template>
