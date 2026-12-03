<script setup lang="ts">
import { computed, onActivated, onBeforeUnmount, ref, watch } from "vue";
import { useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import Button from "primevue/button";
import {
  policyRewriteApi,
  type PolicyRewriteLineQuote,
  type RewriteAutoContract,
} from "@/services/policyRewriteApi";
import { notifyWorkQueueUpdated } from "@/services/workQueueApi";
import { useAuthStore } from "@/stores/auth";
import RewritePolicyActionDialog from "./RewritePolicyActionDialog.vue";
import { rewritePolicyRoute } from "../services/navigation";
import { policyUiError } from "../services/policyPresentation";
import { canInitiateRenewal, canRenewPolicy } from "../services/renewalEligibility";

const props = withDefaults(
  defineProps<{
    customerCode: string;
    quoteId: number;
    policy?: PolicyRewriteLineQuote | null;
    cancelled?: boolean;
    label?: string;
    outlined?: boolean;
    size?: "small" | "large";
    navigateOnRenew?: boolean;
    hideTrigger?: boolean;
  }>(),
  {
    policy: null,
    cancelled: false,
    label: "Renew Policy",
    outlined: true,
    navigateOnRenew: true,
    hideTrigger: false,
  },
);

const emit = defineEmits<{
  saved: [];
  renewed: [renewal: PolicyRewriteLineQuote];
}>();

const router = useRouter();
const auth = useAuthStore();

let toast: ReturnType<typeof useToast> | null = null;
try {
  toast = useToast();
} catch {
  toast = null;
}

const loading = ref(false);
const checkingRenewal = ref(false);
const showDialog = ref(false);
const dialogPolicy = ref<PolicyRewriteLineQuote | null>(null);
const issuedRenewal = ref<PolicyRewriteLineQuote | null>(null);
let checkRequest = 0;
let openRequest = 0;
let mounted = true;
let justRenewed = false;

const canWrite = computed(() => canInitiateRenewal(auth));

const eligible = computed(() => {
  if (issuedRenewal.value) return false;
  if (checkingRenewal.value && !props.policy) return false;
  if (props.cancelled) return false;
  if (props.policy) {
    return canRenewPolicy(props.policy, { cancelled: props.cancelled });
  }
  return true;
});

async function checkExistingRenewal() {
  const id = ++checkRequest;
  issuedRenewal.value = null;
  if (
    !props.customerCode ||
    !Number.isSafeInteger(props.quoteId) ||
    props.quoteId < 1 ||
    typeof policyRewriteApi.listRenewals !== "function"
  ) {
    checkingRenewal.value = false;
    return;
  }
  checkingRenewal.value = true;
  try {
    const result = await policyRewriteApi.listRenewals(props.customerCode, props.quoteId);
    if (id !== checkRequest || !mounted) return;
    issuedRenewal.value = result.renewals.find((row) => row.status === "issued") ?? null;
  } catch {
    // Non-critical lookup: backend enforces duplicate-renewal checks when opening/submitting.
  } finally {
    if (id === checkRequest && mounted) checkingRenewal.value = false;
  }
}

watch(
  () => [props.customerCode, props.quoteId] as const,
  () => {
    openRequest++;
    showDialog.value = false;
    dialogPolicy.value = null;
    void checkExistingRenewal();
  },
  { immediate: true },
);

let firstActivation = true;
onActivated(() => {
  if (firstActivation) {
    firstActivation = false;
  } else {
    void checkExistingRenewal();
  }
});

onBeforeUnmount(() => {
  mounted = false;
  checkRequest++;
  openRequest++;
});

async function openRenewDialog() {
  if (loading.value || !eligible.value) return;
  const reqId = ++openRequest;
  loading.value = true;
  try {
    const loaded =
      typeof policyRewriteApi.getQuote === "function"
        ? await policyRewriteApi.getQuote<RewriteAutoContract | Record<string, unknown>>(
            props.customerCode,
            props.quoteId,
          )
        : props.policy;
    if (reqId !== openRequest || !mounted) return;
    if (!loaded) {
      throw new Error("Could not load this policy for renewal.");
    }
    if (!canRenewPolicy(loaded, { hasIssuedRenewal: Boolean(issuedRenewal.value) })) {
      toast?.add({
        severity: "warn",
        summary: "Cannot renew policy",
        detail:
          loaded.recorded_status === "cancelled"
            ? "Restore the cancellation before renewing this policy."
            : "This policy cannot be renewed in its current state.",
        life: 4000,
      });
      return;
    }
    dialogPolicy.value = loaded;
    showDialog.value = true;
  } catch (cause: unknown) {
    if (reqId !== openRequest || !mounted) return;
    toast?.add({
      severity: "error",
      summary: "Could not load policy",
      detail: policyUiError(cause),
      life: 5000,
    });
  } finally {
    if (reqId === openRequest && mounted) loading.value = false;
  }
}

function closeDialog() {
  showDialog.value = false;
  dialogPolicy.value = null;
}

function openIssuedRenewal() {
  if (!issuedRenewal.value) return;
  void router.push({
    name: rewritePolicyRoute(issuedRenewal.value, "detail"),
    params: { customerCode: props.customerCode, quoteId: issuedRenewal.value.id },
  });
}

function onSaved() {
  if (justRenewed) {
    justRenewed = false;
  } else {
    notifyWorkQueueUpdated();
  }
  emit("saved");
}

function onRenewed(renewal: PolicyRewriteLineQuote) {
  justRenewed = true;
  issuedRenewal.value = renewal;
  notifyWorkQueueUpdated();
  toast?.add({
    severity: "success",
    summary: "Policy renewed",
    detail: renewal.policy_number
      ? `${renewal.policy_number} renewal term issued.`
      : "Renewal term issued.",
    life: 3500,
  });
  emit("renewed", renewal);
  if (props.navigateOnRenew) {
    void router.push({
      name: rewritePolicyRoute(renewal, "detail"),
      params: { customerCode: props.customerCode, quoteId: renewal.id },
    });
  }
}
defineExpose({
  openRenew: openRenewDialog,
  openIssuedRenewal,
  refresh: checkExistingRenewal,
  issuedRenewal,
  eligible,
  canWrite,
  loading,
});
</script>

<template>
  <template v-if="!hideTrigger">
    <Button
      v-if="issuedRenewal"
      label="View Renewal"
      icon="pi pi-arrow-right"
      icon-pos="right"
      severity="info"
      :outlined="outlined"
      :size="size"
      @click="openIssuedRenewal"
    />
    <Button
      v-else-if="canWrite && eligible"
      :label="label"
      icon="pi pi-refresh"
      severity="secondary"
      :outlined="outlined"
      :size="size"
      :loading="loading"
      @click="openRenewDialog"
    />
  </template>
  <RewritePolicyActionDialog
    v-if="showDialog && dialogPolicy"
    :policy="dialogPolicy"
    :customer-code="customerCode"
    action="renew"
    @renewed="onRenewed"
    @saved="onSaved"
    @close="closeDialog"
  />
</template>
