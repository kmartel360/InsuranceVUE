<script setup lang="ts">
import { computed, ref, watch } from "vue";
import Dialog from "primevue/dialog";
import Button from "primevue/button";
import Message from "primevue/message";
import InputText from "primevue/inputtext";
import InputNumber from "primevue/inputnumber";
import Textarea from "primevue/textarea";
import Select from "primevue/select";
import Checkbox from "primevue/checkbox";
import {
  policyRewriteApi,
  type PolicyRewriteQuote,
  type RewriteCancellationHistory,
  type RewriteCancellationPreview,
  type RewriteRenewalOptions,
} from "@/services/policyRewriteApi";
import {
  policyUiError,
  torontoMinute,
  transactionLabels,
  type TransactionRow,
} from "../services/policyPresentation";
import { formatCurrency, formatDate } from "@/utils/formatters";
import RewriteSnapshotFields from "./RewriteSnapshotFields.vue";
import { autoTermEnd, personalAutoTerm } from "../services/autoTerms";

const props = defineProps<{
  policy: PolicyRewriteQuote;
  customerCode: string;
  action: "renew" | "cancel" | "renewal-cancel" | "restore" | "finance";
  target?: TransactionRow | undefined;
}>();
const emit = defineEmits<{ close: []; saved: [] }>();
const busy = ref(false);
const error = ref("");
const success = ref("");
const today = torontoMinute().slice(0, 10);
const effectiveAt = ref(
  today >= props.policy.expiry_date
    ? ""
    : `${today < props.policy.start_date ? props.policy.start_date : today}T00:01`,
);
const insurerIssuedAt = ref("");
const expiry = ref("");
const restrictedTerm = computed(() => personalAutoTerm(props.policy));
const termMonths = ref<6 | 12>(
  autoTermEnd(props.policy.start_date, 6) === props.policy.expiry_date ? 6 : 12,
);
const renewalExpiry = computed(() =>
  restrictedTerm.value ? autoTermEnd(props.policy.expiry_date, termMonths.value) : expiry.value,
);
const premium = ref<number | null>(null);
const reason = ref("");
const finance = ref<"pending" | "confirmed" | null>(null);
const month = ref("");
const impactConfirmed = ref(false);
const impact = ref<RewriteCancellationPreview | null>(null);
const history = ref<RewriteCancellationHistory | null>(null);
const options = ref<RewriteRenewalOptions | null>(null);
const optionsDate = ref("");
const agreementId = ref<number | null>(null);
const renewal = ref<PolicyRewriteQuote | null>(null);
const conflict = ref(false);
const activeCancellation = computed(() =>
  history.value?.cancellations.find((row) => !row.restored_at),
);
const restorationAction = computed(() =>
  activeCancellation.value && torontoMinute() < activeCancellation.value.effective_at
    ? "rescind"
    : "reinstate",
);
const title = computed(
  () =>
    ({
      renew: "Renew Policy",
      cancel: "Cancel Policy",
      "renewal-cancel": "Cancel Renewal from Start",
      restore: "Withdraw Cancellation",
      finance: "Confirm Transaction Financials",
    })[props.action],
);
const eligibleAgreements = computed(() =>
  (options.value?.agreements ?? [])
    .filter((row) => row.eligible)
    .map((row) => ({
      value: row.id,
      label: `${row.commission_basis?.company.label || `Agreement ${row.id}`} · ${Number(row.commission_basis?.company.rate) * 100}%`,
    })),
);
const canConfirmNow = computed(() => {
  if (props.action === "renewal-cancel")
    return impact.value?.opening_transaction?.status === "confirmed";
  if (props.action === "restore")
    return history.value?.transactions.some(
      (row) =>
        row.cancellation_id === activeCancellation.value?.id &&
        row.transaction_type === "XLC" &&
        row.status === "confirmed",
    );
  if (props.action === "cancel") return premium.value !== null;
  return true;
});
const validFinance = computed(
  () =>
    finance.value === "pending" ||
    (finance.value === "confirmed" &&
      canConfirmNow.value &&
      /^\d{4}-(0[1-9]|1[0-2])$/.test(month.value)),
);
const amountLocked = computed(() => {
  const target = props.target;
  if (!target) return false;
  if (target.ledger === "opening") return true;
  const row = target.transaction;
  return (
    ("reversal_of_id" in row && !!row.reversal_of_id) ||
    ("inverse_of_id" in row &&
      (!!row.inverse_of_id ||
        !!row.original_change_transaction_id ||
        !!row.renewal_transaction_id ||
        row.transaction_type === "ADJ")) ||
    (target.ledger === "lifecycle" &&
      !!history.value?.cancellations.find(
        (cancel) =>
          "cancellation_id" in row && cancel.id === row.cancellation_id && cancel.restored_at,
      ))
  );
});
const sourceReady = computed(() => {
  const row = props.target?.transaction;
  if (!row || !history.value) return true;
  if ("inverse_of_id" in row && row.inverse_of_id)
    return (
      history.value.transactions.find((source) => source.id === row.inverse_of_id)?.status ===
      "confirmed"
    );
  return true; // Other original-first chains are checked by the backend before any write.
});
async function run(work: () => Promise<void>) {
  if (busy.value || conflict.value) return;
  busy.value = true;
  error.value = "";
  try {
    await work();
  } catch (cause) {
    error.value = policyUiError(cause);
    conflict.value =
      conflict.value || (cause as { response?: { status?: number } }).response?.status === 409;
  } finally {
    busy.value = false;
  }
}
async function loadContext() {
  await run(async () => {
    const loaded = await policyRewriteApi.listAutoCancellations(
      props.customerCode,
      props.policy.id,
    );
    if (loaded.version !== props.policy.version) {
      conflict.value = true;
      throw new Error("The policy has changed. Close this dialog and reload before continuing.");
    }
    history.value = loaded;
  });
}
if (props.action === "restore" || props.action === "finance") void loadContext();
if (props.target) premium.value = props.target.transaction.premium;
watch(effectiveAt, () => {
  impact.value = null;
  impactConfirmed.value = false;
});
watch(insurerIssuedAt, () => {
  options.value = null;
  agreementId.value = null;
});
watch(canConfirmNow, (can) => {
  if (!can && finance.value === "confirmed") finance.value = null;
});
async function preview() {
  await run(async () => {
    impact.value = await policyRewriteApi.previewAutoCancellation(
      props.customerCode,
      props.policy.id,
      {
        version: props.policy.version,
        ...(props.action === "cancel" ? { effective_at: effectiveAt.value } : {}),
      },
      props.action === "renewal-cancel",
    );
    impactConfirmed.value = false;
  });
}
async function loadOptions() {
  await run(async () => {
    options.value = await policyRewriteApi.autoRenewalOptions(
      props.customerCode,
      props.policy.id,
      insurerIssuedAt.value,
    );
    optionsDate.value = insurerIssuedAt.value;
  });
}
async function prepareRenewal() {
  if (premium.value === null || !agreementId.value) return;
  await run(async () => {
    const result = await policyRewriteApi.createAutoRenewal(props.customerCode, props.policy.id, {
      version: props.policy.version,
      insurer_issued_at: optionsDate.value,
      commission_agreement_id: agreementId.value!,
      expiry_date: renewalExpiry.value,
      premium: premium.value!,
    });
    renewal.value = result.renewal;
    success.value = "Renewal draft saved. The expiring term is unchanged until issuance.";
    emit("saved");
  });
}
async function submit() {
  if (busy.value || conflict.value) return;
  await run(async () => {
    const financials = finance.value === "confirmed" ? { statement_month: month.value } : null;
    if (props.action === "renew") {
      if (!renewal.value || !validFinance.value) return;
      await policyRewriteApi.reviewAutoQuote(
        props.customerCode,
        renewal.value.id,
        renewal.value.version,
      );
      await policyRewriteApi.issueAutoQuote(
        props.customerCode,
        renewal.value.id,
        renewal.value.version,
        financials,
      );
    } else if (props.action === "restore") {
      if (!activeCancellation.value || !validFinance.value) return;
      await policyRewriteApi.restoreAutoCancellation(
        props.customerCode,
        props.policy.id,
        activeCancellation.value.id,
        {
          version: history.value!.version,
          action: restorationAction.value,
          financials,
        },
      );
    } else if (props.action === "finance") {
      if (!props.target || premium.value === null || !/^\d{4}-(0[1-9]|1[0-2])$/.test(month.value))
        return;
      const payload = {
        version: history.value!.version,
        premium: premium.value,
        statement_month: month.value,
      };
      if (props.target.ledger === "opening")
        await policyRewriteApi.finalizeAutoFinancials(props.customerCode, props.policy.id, {
          version: payload.version,
          statement_month: payload.statement_month,
        });
      else if (props.target.ledger === "change")
        await policyRewriteApi.finalizeAutoChangeTransaction(
          props.customerCode,
          props.policy.id,
          props.target.transaction.id,
          payload,
        );
      else
        await policyRewriteApi.finalizeAutoLifecycleTransaction(
          props.customerCode,
          props.policy.id,
          props.target.transaction.id,
          payload,
        );
    } else {
      if (!impact.value || !impactConfirmed.value || !validFinance.value) return;
      const payload = {
        version: impact.value.version,
        affected_change_ids: impact.value.affected_change_ids,
        financials,
        reason: reason.value || null,
      };
      await policyRewriteApi.cancelAutoPolicy(
        props.customerCode,
        props.policy.id,
        props.action === "renewal-cancel"
          ? payload
          : { ...payload, effective_at: impact.value.effective_at, premium: premium.value },
        props.action === "renewal-cancel",
      );
    }
    emit("saved");
    emit("close");
  });
}
</script>

<template>
  <Dialog
    :visible="true"
    modal
    :header="title"
    :style="{ width: '640px', maxWidth: '95vw' }"
    :closable="!busy"
    :close-on-escape="!busy"
    @update:visible="!busy && emit('close')"
  >
    <div class="space-y-4">
      <p class="m-0 text-sm text-surface-700">
        <strong>{{ policy.policy_number }}</strong> · {{ formatDate(policy.start_date) }} –
        {{ formatDate(policy.expiry_date) }}
      </p>
      <Message v-if="error" severity="error" :closable="false">{{ error }}</Message>
      <Message v-if="success" severity="success" :closable="false">{{ success }}</Message>
      <template v-if="action === 'renew' && !renewal">
        <p class="text-sm text-surface-700">
          Same insurer and policy number. New term starts {{ formatDate(policy.expiry_date) }} at
          Toronto 00:01. No coverage is extended until this renewal is issued.
        </p>
        <label
          class="block text-xs font-semibold text-surface-500 uppercase tracking-wider"
          for="renew-issued"
          >Insurer renewal issued at</label
        >
        <InputText
          id="renew-issued"
          v-model="insurerIssuedAt"
          type="datetime-local"
          class="w-full"
          :disabled="busy"
        />
        <Button
          label="Load renewal agreements"
          icon="pi pi-refresh"
          severity="secondary"
          :disabled="busy || !insurerIssuedAt || conflict"
          @click="loadOptions"
        />
        <template v-if="options">
          <label
            for="renew-agreement"
            class="block text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Insurer agreement</label
          >
          <Select
            input-id="renew-agreement"
            aria-label="Insurer agreement"
            v-model="agreementId"
            :options="eligibleAgreements"
            option-label="label"
            option-value="value"
            class="w-full"
            :disabled="busy"
          />
          <Message v-if="!eligibleAgreements.length" severity="warn" :closable="false"
            >No eligible RWL agreement chain. Correct the issuance date or agreements before
            preparing.</Message
          >
          <details
            v-if="options.agreements.some((row) => !row.eligible)"
            class="text-sm text-surface-700"
          >
            <summary>Ineligible agreements</summary>
            <p v-for="row in options.agreements.filter((row) => !row.eligible)" :key="row.id">
              Agreement {{ row.id }}: {{ row.eligibility_error }}
            </p>
          </details>
        </template>
        <label
          v-if="restrictedTerm"
          for="renew-term"
          class="block text-xs font-semibold text-surface-500 uppercase tracking-wider"
          >Auto term</label
        >
        <Select
          v-if="restrictedTerm"
          input-id="renew-term"
          v-model="termMonths"
          :options="[
            { label: '6 months', value: 6 },
            { label: '1 year', value: 12 },
          ]"
          option-label="label"
          option-value="value"
          class="w-full"
          :disabled="busy"
        />
        <label
          v-if="!restrictedTerm"
          for="renew-expiry"
          class="block text-xs font-semibold text-surface-500 uppercase tracking-wider"
          >Term end date</label
        >
        <InputText
          v-if="!restrictedTerm"
          id="renew-expiry"
          v-model="expiry"
          type="date"
          class="w-full"
          :disabled="busy"
          :min="policy.expiry_date"
        />
        <label
          for="renew-premium"
          class="block text-xs font-semibold text-surface-500 uppercase tracking-wider"
          >Renewal premium (including $0)</label
        >
        <InputNumber
          input-id="renew-premium"
          v-model="premium"
          mode="currency"
          currency="CAD"
          locale="en-CA"
          :min="0"
          class="w-full"
          :disabled="busy"
        />
      </template>
      <template v-else-if="action === 'renew' && renewal">
        <p class="text-sm text-surface-700">
          Renewal {{ formatDate(renewal.start_date) }} – {{ formatDate(renewal.expiry_date) }} ·
          {{ formatCurrency(renewal.premium) }}
        </p>
        <details class="text-sm text-surface-700" open>
          <summary>Renewal contract details</summary>
          <RewriteSnapshotFields
            :value="{
              named_insureds: renewal.named_insureds,
              auto_contract: renewal.auto_contract,
              policy_information: renewal.policy_information,
              commission_basis: renewal.commission_basis,
            }"
            compact
          />
        </details>
      </template>
      <template v-else-if="action === 'cancel' || action === 'renewal-cancel'">
        <template v-if="action === 'cancel'">
          <label
            for="cancel-effective"
            class="block text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Cancellation effective (Toronto)</label
          >
          <InputText
            id="cancel-effective"
            v-model="effectiveAt"
            type="datetime-local"
            class="w-full"
            :disabled="busy"
          />
          <label
            for="cancel-premium"
            class="block text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Signed cancellation amount</label
          >
          <InputNumber
            input-id="cancel-premium"
            v-model="premium"
            mode="currency"
            currency="CAD"
            locale="en-CA"
            class="w-full"
            :disabled="busy"
          />
          <p class="text-sm text-surface-500">
            Refunds are negative. Leave blank if unknown; $0 is an explicit known amount.
          </p>
        </template>
        <p v-else class="text-sm text-surface-700">
          Full cancellation from renewal start, Toronto 00:01. Its opening premium and recorded
          commissions are exactly reversed; dates and refund cannot be overridden.
        </p>
        <label
          for="cancel-reason"
          class="block text-xs font-semibold text-surface-500 uppercase tracking-wider"
          >Reason (optional)</label
        >
        <Textarea
          id="cancel-reason"
          v-model="reason"
          rows="2"
          class="w-full"
          :disabled="busy"
          :maxlength="4000"
        />
        <Button
          label="Preview cancellation impact"
          icon="pi pi-search"
          severity="secondary"
          :disabled="busy || conflict || (action === 'cancel' && !effectiveAt)"
          @click="preview"
        />
        <div v-if="impact" class="space-y-2 rounded border border-surface-200 p-3">
          <p class="text-sm text-surface-700 m-0">
            Effective: {{ impact.effective_at.replace("T", " ") }} Toronto
          </p>
          <p v-if="action === 'renewal-cancel'" class="text-sm font-semibold text-surface-900 m-0">
            Full refund: {{ formatCurrency(impact.premium) }}
          </p>
          <p v-if="impact.opening_transaction" class="text-sm text-surface-700 m-0">
            Commission reversal:
            {{
              impact.opening_transaction.status === "confirmed" &&
              impact.opening_transaction.gross_commission !== null
                ? formatCurrency(-impact.opening_transaction.gross_commission)
                : "Pending — confirm original RWL first"
            }}
          </p>
          <p class="text-sm text-surface-700 m-0">
            {{ impact.affected_change_ids.length }} later change(s) will be separately voided.
          </p>
          <p
            v-for="row in impact.financial_impacts"
            :key="row.change_id"
            class="text-sm text-surface-700 m-0"
          >
            Change #{{ row.change_id }} · {{ formatDate(row.transaction.effective_date) }} ·
            {{
              row.transaction.premium === null
                ? "Unknown — original first"
                : formatCurrency(-row.transaction.premium)
            }}
            ·
            {{
              row.transaction.status === "confirmed"
                ? "Original confirmed"
                : "Original financials pending"
            }}
          </p>
          <p v-if="impact.affected_change_ids.length" class="text-sm text-surface-700">
            This financial choice applies to the cancellation only. Separate change-void financials
            remain pending.
          </p>
          <p class="text-sm text-surface-700">
            All policy-change actions stop immediately. Existing drafts become permanently invalid;
            financial servicing remains available.
          </p>
          <label class="flex items-center gap-2 text-sm text-surface-700"
            ><Checkbox
              v-model="impactConfirmed"
              binary
              :disabled="busy"
              input-id="cancel-impact"
            />I confirm this effective date and ordered change impact.</label
          >
        </div>
      </template>
      <template v-else-if="action === 'restore' && activeCancellation">
        <p class="text-sm text-surface-700">
          Cancellation effective {{ activeCancellation.effective_at.replace("T", " ") }} Toronto.
        </p>
        <Message severity="info" :closable="false"
          >{{
            restorationAction === "rescind"
              ? "Rescind before effective time"
              : "Reinstate at/after effective time"
          }}: restores this same term and its later changes. Expiry is not extended; invalidated
          drafts stay invalid.</Message
        >
        <p class="text-sm text-surface-700">
          Unknown ordinary cancellation refund becomes explicit $0, still pending. Later evidence
          requires a separate adjustment.
        </p>
      </template>
      <template v-else-if="action === 'finance' && target">
        <p class="text-sm text-surface-700">
          {{ transactionLabels[target.transaction.transaction_type] }} #{{
            target.transaction.id
          }}
          · {{ formatDate(target.transaction.effective_date) }}
        </p>
        <label
          for="finance-premium"
          class="block text-xs font-semibold text-surface-500 uppercase tracking-wider"
          >Signed premium</label
        >
        <InputNumber
          input-id="finance-premium"
          v-model="premium"
          mode="currency"
          currency="CAD"
          locale="en-CA"
          class="w-full"
          :disabled="busy || amountLocked"
        />
        <p class="text-sm text-surface-700">
          {{
            amountLocked
              ? "Exact recorded amount. Linked inverses require the original transaction to be confirmed first."
              : "Enter the insurer-confirmed amount; $0 is allowed."
          }}
        </p>
        <Message v-if="!sourceReady" severity="warn" :closable="false"
          >Confirm the original transaction first.</Message
        >
      </template>
      <template v-if="action !== 'finance' && (action !== 'renew' || renewal)">
        <label
          for="action-finance"
          class="block text-xs font-semibold text-surface-500 uppercase tracking-wider"
          >Financial readiness (required)</label
        >
        <Select
          input-id="action-finance"
          aria-label="Financial readiness"
          v-model="finance"
          :options="[
            { label: 'Leave pending', value: 'pending' },
            { label: 'Confirm now', value: 'confirmed', disabled: !canConfirmNow },
          ]"
          option-label="label"
          option-value="value"
          option-disabled="disabled"
          placeholder="Choose explicitly"
          class="w-full"
          :disabled="busy"
        />
        <p v-if="!canConfirmNow" class="text-sm text-surface-700">
          Confirm now is unavailable until the original financials/amount are known and confirmed.
        </p>
        <p v-if="action === 'restore'" class="text-sm text-surface-700">
          This choice applies to the cancellation withdrawal only; later change restorations are
          confirmed separately.
        </p>
      </template>
      <template v-if="action === 'finance' || finance === 'confirmed'">
        <label
          for="action-month"
          class="block text-xs font-semibold text-surface-500 uppercase tracking-wider"
          >Statement month</label
        >
        <InputText id="action-month" v-model="month" type="month" class="w-full" :disabled="busy" />
      </template>
    </div>
    <template #footer>
      <Button label="Close" severity="secondary" :disabled="busy" @click="emit('close')" />
      <Button
        v-if="action === 'renew' && !renewal"
        label="Prepare Renewal Draft"
        icon="pi pi-calendar-plus"
        :loading="busy"
        :disabled="
          busy ||
          conflict ||
          !options ||
          optionsDate !== insurerIssuedAt ||
          !agreementId ||
          !renewalExpiry ||
          premium === null
        "
        @click="prepareRenewal"
      />
      <Button
        v-else
        :label="
          action === 'finance'
            ? 'Confirm Financials'
            : action === 'renew'
              ? 'Issue Renewal'
              : action === 'restore'
                ? 'Withdraw Cancellation'
                : 'Confirm Cancellation'
        "
        :severity="action === 'cancel' || action === 'renewal-cancel' ? 'danger' : undefined"
        :loading="busy"
        :disabled="
          busy ||
          conflict ||
          (action === 'finance'
            ? !history || !sourceReady || premium === null || !/^\d{4}-(0[1-9]|1[0-2])$/.test(month)
            : !validFinance ||
              (action === 'renew'
                ? !renewal
                : action === 'restore'
                  ? !activeCancellation
                  : !impact || !impactConfirmed))
        "
        @click="submit"
      />
    </template>
  </Dialog>
</template>
