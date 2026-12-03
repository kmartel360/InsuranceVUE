<script setup lang="ts">
import { computed, ref, useId, watch } from "vue";
import Dialog from "primevue/dialog";
import Button from "primevue/button";
import Message from "primevue/message";
import Skeleton from "primevue/skeleton";
import RadioButton from "primevue/radiobutton";
import InputText from "primevue/inputtext";
import {
  policyRewriteApi,
  type PolicyRewriteLineQuote,
  type RewriteContractSnapshot,
} from "@/services/policyRewriteApi";
import { getActivePinia } from "pinia";
import { formatCurrency, formatDate } from "@/utils/formatters";
import { useAuthStore } from "@/stores/auth";
import RewriteSnapshotFields from "./RewriteSnapshotFields.vue";

const props = defineProps<{
  modelValue: boolean;
  customerCode: string;
  quote: PolicyRewriteLineQuote;
}>();
const emit = defineEmits<{
  "update:modelValue": [value: boolean];
  issued: [quote: PolicyRewriteLineQuote];
  reload: [];
}>();
const uid = useId();
const authStore = getActivePinia() ? useAuthStore() : null;
const canConfirmFinancials = computed(() => {
  if (!authStore) return true;
  return typeof authStore.hasPermission === "function"
    ? authStore.hasPermission("policies.confirm_financials")
    : false;
});
const canReviewQuote = computed(() => {
  if (!authStore) return true;
  return typeof authStore.hasPermission === "function"
    ? authStore.hasPermission("policies.write")
    : false;
});
const openingTxType = computed(() => (props.quote.renewal_of_id ? "RWL" : "NBS"));
const snapshot = ref<RewriteContractSnapshot<PolicyRewriteLineQuote["contract_data"]> | null>(null);
const choice = ref<"pending" | "finalize" | null>(null);
const statementMonth = ref("");
const loading = ref(false);
const submitting = ref(false);
const error = ref("");
const blocked = ref(false);
const ready = computed(() => snapshot.value !== null && !loading.value && !blocked.value);
const submitLabel = computed(() =>
  choice.value === "finalize"
    ? "Issue and finalize financials"
    : choice.value === "pending"
      ? "Issue with financials pending"
      : "Issue policy",
);

watch(
  () => [props.modelValue, props.customerCode, props.quote.id, props.quote.version] as const,
  async ([visible, customerCode, quoteId, version], _previous, onCleanup) => {
    let active = true;
    onCleanup(() => {
      active = false;
    });
    if (!visible) return;
    snapshot.value = null;
    choice.value = canConfirmFinancials.value ? null : "pending";
    statementMonth.value = "";
    error.value = "";
    blocked.value = false;
    loading.value = true;
    try {
      let detail = await policyRewriteApi.getRevisions(customerCode, quoteId);
      if (!active) return;
      if (detail.status !== "quote" || detail.version !== version) {
        blocked.value = true;
        error.value = "This quote changed or was already issued. Reload the quotes before issuing.";
        return;
      }
      let review = detail.revisions.find(
        (row) => row.revision_type === "review" && row.quote_version === version,
      );
      if (!review) {
        if (!canReviewQuote.value) {
          blocked.value = true;
          error.value =
            "This quote must be reviewed by a user with policy write permission before it can be issued.";
          return;
        }
        await policyRewriteApi.reviewQuote(customerCode, quoteId, version);
        if (!active) return;
        detail = await policyRewriteApi.getRevisions(customerCode, quoteId);
        if (!active) return;
        if (detail.status !== "quote" || detail.version !== version) {
          blocked.value = true;
          error.value = "This quote changed while preparing issuance. Reload before issuing.";
          return;
        }
        review = detail.revisions.find(
          (row) => row.revision_type === "review" && row.quote_version === version,
        );
      }
      if (!review) {
        blocked.value = true;
        error.value = "The saved contract could not be prepared for issuance. Reload the quote.";
        return;
      }
      snapshot.value = review.contract_snapshot;
      statementMonth.value = review.contract_snapshot.statement_month ?? "";
      if (!snapshot.value.policy_number?.trim() || snapshot.value.premium === null) {
        blocked.value = true;
        error.value =
          "A policy number and known premium (including $0) are required. Edit and save the quote before issuing.";
      }
    } catch (cause: unknown) {
      if (!active) return;
      const response = cause as { response?: { data?: { message?: string } } };
      error.value =
        response.response?.data?.message ??
        "Could not load the reviewed contract. Close and reopen to try again.";
    } finally {
      if (active) loading.value = false;
    }
  },
  { immediate: true },
);

function close(visible: boolean) {
  if (!submitting.value) emit("update:modelValue", visible);
}
async function submit() {
  if (submitting.value || !ready.value) return;
  error.value = "";
  if (!choice.value) {
    error.value = "Choose whether to finalize financials now or leave them pending.";
    return;
  }
  if (choice.value === "finalize" && !/^[0-9]{4}-(0[1-9]|1[0-2])$/.test(statementMonth.value)) {
    error.value = "Enter a statement month in YYYY-MM format.";
    return;
  }
  submitting.value = true;
  try {
    const issued = await policyRewriteApi.issueQuote(
      props.customerCode,
      props.quote.id,
      props.quote.version,
      choice.value === "finalize" ? { statement_month: statementMonth.value } : null,
    );
    emit("update:modelValue", false);
    emit("issued", issued);
  } catch (cause: unknown) {
    const response = cause as { response?: { status?: number; data?: { message?: string } } };
    blocked.value = response.response?.status === 409;
    error.value =
      response.response?.data?.message ??
      "Could not confirm issuance. Your choices are retained. Reload the quotes to check the policy status before retrying.";
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <Dialog
    :visible="modelValue"
    header="Issue policy"
    modal
    :style="{ width: '640px', maxWidth: 'calc(100vw - 2rem)' }"
    :closable="!submitting"
    :close-on-escape="!submitting"
    @update:visible="close"
  >
    <div v-if="loading" role="status" aria-label="Loading reviewed contract" class="space-y-3">
      <Skeleton height="8rem" />
      <Skeleton height="4rem" />
    </div>
    <form v-else :id="`${uid}-issue-form`" class="space-y-5" @submit.prevent="submit">
      <Message v-if="error" severity="error" :closable="false">{{ error }}</Message>
      <template v-if="snapshot">
        <p class="m-0 text-sm text-surface-700">Choose how to handle this policy's financials.</p>
        <dl
          class="m-0 grid grid-cols-1 gap-3 rounded-[2px] border border-surface-200 p-4 sm:grid-cols-2"
        >
          <div>
            <dt class="text-sm text-surface-500">Policy number</dt>
            <dd class="m-0 break-words text-sm font-semibold text-surface-900">
              {{ snapshot.policy_number }}
            </dd>
          </div>
          <div>
            <dt class="text-sm text-surface-500">Insurer</dt>
            <dd class="m-0 text-sm text-surface-700">
              {{ snapshot.commission_basis.company.name }}
            </dd>
          </div>
          <div>
            <dt class="text-sm text-surface-500">Term</dt>
            <dd class="m-0 text-sm text-surface-700">
              {{ formatDate(snapshot.start_date) }} – {{ formatDate(snapshot.expiry_date) }}
            </dd>
          </div>
          <div>
            <dt class="text-sm text-surface-500">Premium</dt>
            <dd class="m-0 text-sm font-semibold text-surface-900">
              {{ formatCurrency(snapshot.premium) }}
            </dd>
          </div>
        </dl>
        <p class="m-0 text-sm text-surface-500">
          These values cannot be changed here. If incorrect, cancel and edit the quote.
        </p>
        <fieldset :disabled="submitting || blocked" class="m-0 min-w-0 space-y-3 border-0 p-0">
          <legend class="mb-3 text-sm font-semibold text-surface-900">Are financials ready?</legend>
          <div class="flex items-start gap-3">
            <RadioButton
              v-model="choice"
              :input-id="`${uid}-finance-pending`"
              :name="`${uid}-financial-choice`"
              value="pending"
            />
            <label :for="`${uid}-finance-pending`" class="text-sm text-surface-700">
              <span class="block font-semibold">Leave financials pending</span>
              Issue the policy now. Add the statement month and finalize commissions later.
            </label>
          </div>
          <div v-if="canConfirmFinancials" class="flex items-start gap-3">
            <RadioButton
              v-model="choice"
              :input-id="`${uid}-finance-finalize`"
              :name="`${uid}-financial-choice`"
              value="finalize"
            />
            <label :for="`${uid}-finance-finalize`" class="text-sm text-surface-700">
              <span class="block font-semibold">Finalize financials now</span>
              Confirm the statement month and use the saved premium and agreements.
            </label>
          </div>
          <div
            v-if="canConfirmFinancials && choice === 'finalize'"
            class="space-y-4 rounded-[2px] bg-surface-50 p-4"
          >
            <div>
              <label
                :for="`${uid}-statement-month`"
                class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500"
                >Statement month</label
              >
              <InputText
                :id="`${uid}-statement-month`"
                v-model="statementMonth"
                type="month"
                class="w-full"
                :disabled="submitting || blocked"
                :aria-describedby="`${uid}-finance-help`"
              />
            </div>
            <RewriteSnapshotFields
              :value="{
                rate: snapshot.commission_basis.company.rate,
                brokerage: { percentage: snapshot.commission_basis.brokerage.percentage },
                branch: { percentage: snapshot.commission_basis.branch.percentage },
                agent: { percentage: snapshot.commission_basis.agent.percentage },
              }"
            />
            <p :id="`${uid}-finance-help`" class="m-0 text-sm text-surface-700">
              Commissions are calculated from these saved terms. Issuance and finalization save
              together: if validation fails, neither is saved. Finalized financials are read-only.
            </p>
          </div>
          <Message v-else-if="choice === 'pending'" severity="info" :closable="false">
            The {{ openingTxType }} transaction will have no statement month or commission amounts
            until financials are finalized.
          </Message>
        </fieldset>
      </template>
    </form>
    <template #footer>
      <Button label="Cancel" severity="secondary" :disabled="submitting" @click="close(false)" />
      <Button
        v-if="blocked"
        label="Reload quotes"
        icon="pi pi-refresh"
        severity="secondary"
        @click="emit('reload')"
      />
      <Button
        :label="submitLabel"
        icon="pi pi-check"
        type="submit"
        :form="`${uid}-issue-form`"
        :loading="submitting"
        :disabled="!ready || !choice"
      />
    </template>
  </Dialog>
</template>
