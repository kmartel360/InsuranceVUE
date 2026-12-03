<script setup lang="ts">
import { computed, onBeforeUnmount, ref, useId, watch } from "vue";
import { getActivePinia } from "pinia";
import Button from "primevue/button";
import Dialog from "primevue/dialog";
import Message from "primevue/message";
import Select from "primevue/select";
import InputNumber from "primevue/inputnumber";
import InputText from "primevue/inputtext";
import Textarea from "primevue/textarea";
import Checkbox from "primevue/checkbox";
import {
  policyRewriteApi,
  type RewriteCorrectionContext,
  type RewriteCorrectionTransaction,
} from "@/services/policyRewriteApi";
import { notifyWorkQueueUpdated } from "@/services/workQueueApi";
import { useAuthStore } from "@/stores/auth";
import { formatDate } from "@/utils/formatters";
import { policyUiError, transactionLabels } from "../services/policyPresentation";

const props = defineProps<{
  customerCode: string;
  quoteId: number;
  version: number;
  compact?: boolean;
  hideTriggers?: boolean;
  transaction?: { ledger: "policy" | "lifecycle"; id: number };
}>();
const emit = defineEmits<{ saved: [] }>();
const uid = useId();
const authStore = getActivePinia() ? useAuthStore() : null;
const canEditPolicyNumber = computed(() => {
  if (!authStore) return true; // Isolated unit tests without Pinia
  return typeof authStore.hasPermission === "function"
    ? authStore.hasPermission("policies.edit_policy_number")
    : false;
});
const canEditTransactions = computed(() => {
  if (!authStore) return true; // Isolated unit tests without Pinia
  return typeof authStore.hasPermission === "function"
    ? authStore.hasPermission("policies.edit_transactions")
    : false;
});
const mode = ref<"number" | "transaction" | null>(null);
const context = ref<RewriteCorrectionContext | null>(null);
const loading = ref(false);
const saving = ref(false);
const error = ref("");
const conflict = ref(false);
const selectedKey = ref("");
const number = ref("");
const reason = ref("");
const premium = ref<number | null>(null);
const agreementId = ref<number | null>(null);
const month = ref("");
const clearReconciliation = ref(false);
const selectedDrafts = ref<number[]>([]);
let requestId = 0;
const keyOf = (row: { ledger: string; id: number }) => `${row.ledger}:${row.id}`;
const selected = computed(() =>
  context.value?.transactions.find((row) => keyOf(row) === selectedKey.value),
);
const transactionOptions = computed(() =>
  (context.value?.transactions ?? []).map((row) => ({
    value: keyOf(row),
    label: `${transactionLabels[row.transaction_type] ?? row.transaction_type} #${row.id} · ${formatDate(row.effective_date)} · ${row.statement_month ?? "Pending"}`,
  })),
);

function formatRatePercent(rate: string | number | null | undefined): string {
  if (rate == null || rate === "") return "—";
  return `${Number((Number(rate) * 100).toFixed(6))}%`;
}

function formatSharePercent(pct: string | number | null | undefined): string {
  if (pct == null || pct === "") return "—";
  return `${Number(Number(pct).toFixed(6))}%`;
}

const agreementOptions = computed(() => {
  const saved = selected.value?.agreement_snapshot.company;
  const rows = context.value?.insurer_agreements ?? [];
  const options = rows.map((row) => {
    const title = row.label?.trim() || row.insurance_company_name || `Agreement #${row.id}`;
    const rate = formatRatePercent(row.commission_rate);
    const meta = row.transaction_types ? ` · ${row.transaction_types}` : "";
    return {
      value: row.id,
      label: `${title} — ${rate}${meta}`,
      rate: row.commission_rate,
    };
  });
  if (saved && !options.some((opt) => opt.value === saved.id)) {
    const title = saved.label?.trim() || saved.name || `Agreement #${saved.id}`;
    options.unshift({
      value: saved.id,
      label: `${title} — ${formatRatePercent(saved.rate)} (Current)`,
      rate: saved.rate,
    });
  }
  return options;
});

const effectiveInsurerRate = computed(() => {
  const picked = agreementOptions.value.find((opt) => opt.value === agreementId.value);
  return picked?.rate ?? selected.value?.agreement_snapshot.company.rate ?? null;
});

const amountsChanged = computed(() => {
  const row = selected.value;
  return (
    !!row &&
    (premium.value !== (row.premium === null ? null : Number(row.premium)) ||
      (agreementId.value !== null && agreementId.value !== row.agreement_snapshot.company.id))
  );
});
const affected = computed(() => {
  const rows: RewriteCorrectionTransaction[] = selected.value ? [selected.value] : [];
  if (amountsChanged.value) {
    for (const source of rows) {
      for (const row of context.value?.transactions ?? []) {
        if (row.source && keyOf(row.source) === keyOf(source) && !rows.includes(row))
          rows.push(row);
      }
    }
  }
  return rows;
});
const reconciledCount = computed(() => affected.value.filter((row) => row.reconciled).length);
const valid = computed(() => {
  if (!context.value || loading.value || saving.value || conflict.value || !reason.value.trim())
    return false;
  if (mode.value === "number")
    return !!number.value.trim() && number.value.trim() !== context.value.policy_number;
  const row = selected.value;
  return (
    !!row &&
    (amountsChanged.value || month.value !== (row.statement_month ?? "")) &&
    (row.status !== "confirmed" ||
      (premium.value !== null && /^\d{4}-(0[1-9]|1[0-2])$/.test(month.value))) &&
    (!["NBS", "RWL"].includes(row.transaction_type) ||
      (premium.value !== null && premium.value >= 0)) &&
    (!reconciledCount.value || clearReconciliation.value)
  );
});
watch(selected, (row) => {
  premium.value = row?.premium == null ? null : Number(row.premium);
  agreementId.value = row?.agreement_snapshot.company.id ?? null;
  month.value = row?.statement_month ?? "";
  reason.value = "";
  clearReconciliation.value = false;
});
watch(reconciledCount, () => {
  clearReconciliation.value = false;
});
watch(
  () => [props.customerCode, props.quoteId, props.version],
  () => {
    if (mode.value) {
      conflict.value = true;
      error.value = "The policy changed. Close and reopen this editor to load the latest values.";
    }
  },
);
onBeforeUnmount(() => {
  requestId++;
});

async function open(next: "number" | "transaction") {
  if (next === "number" && !canEditPolicyNumber.value) return;
  if (next === "transaction" && !canEditTransactions.value) return;
  mode.value = next;
  context.value = null;
  selectedKey.value = "";
  reason.value = "";
  selectedDrafts.value = [];
  error.value = "";
  conflict.value = false;
  loading.value = true;
  const id = ++requestId;
  try {
    const loaded = await policyRewriteApi.correctionContext(props.customerCode, props.quoteId);
    if (id !== requestId) return;
    if (loaded.version !== props.version) {
      conflict.value = true;
      throw new Error("The policy changed. Close and reload the policy before editing.");
    }
    const candidateKey = props.transaction
      ? keyOf(props.transaction)
      : loaded.transactions[0]
        ? keyOf(loaded.transactions[0])
        : "";
    if (
      next === "transaction" &&
      !loaded.transactions.some((row) => keyOf(row) === candidateKey)
    ) {
      throw new Error("The selected transaction is no longer available. Reload the policy.");
    }
    context.value = loaded;
    number.value = loaded.policy_number ?? "";
    selectedKey.value = candidateKey;
  } catch (cause) {
    if (id === requestId) error.value = policyUiError(cause);
  } finally {
    if (id === requestId) loading.value = false;
  }
}
function close() {
  if (saving.value) return;
  requestId++;
  mode.value = null;
}
async function save() {
  if (!valid.value || !context.value) return;
  saving.value = true;
  error.value = "";
  try {
    if (mode.value === "number") {
      await policyRewriteApi.editPolicyNumber(props.customerCode, props.quoteId, {
        version: context.value.version,
        policy_number: number.value.trim(),
        reason: reason.value.trim(),
        draft_renewals: context.value.draft_renewals
          .filter((row) => selectedDrafts.value.includes(row.id))
          .map(({ id, version }) => ({ id, version })),
      });
    } else {
      const row = selected.value!;
      await policyRewriteApi.editTransaction(
        props.customerCode,
        props.quoteId,
        row.ledger,
        row.id,
        {
          version: context.value.version,
          premium: premium.value,
          statement_month: row.status === "confirmed" ? month.value : null,
          commission_agreement_id: agreementId.value,
          reason: reason.value.trim(),
          clear_reconciliation: clearReconciliation.value,
        },
      );
    }
    mode.value = null;
    notifyWorkQueueUpdated();
    emit("saved");
  } catch (cause) {
    error.value = policyUiError(cause);
    conflict.value = (cause as { response?: { status?: number } }).response?.status === 409;
  } finally {
    saving.value = false;
  }
}

defineExpose({ open });
</script>

<template>
  <div v-if="!hideTriggers && (canEditPolicyNumber || canEditTransactions)" class="inline-flex flex-wrap gap-2">
    <Button
      v-if="!transaction && canEditPolicyNumber"
      :label="compact ? undefined : 'Edit policy number'"
      aria-label="Edit policy number"
      title="Edit policy number"
      icon="pi pi-pencil"
      severity="secondary"
      outlined
      size="small"
      @click="open('number')"
    />
    <Button
      v-if="canEditTransactions"
      :label="compact ? undefined : transaction ? 'Edit' : 'Edit transactions'"
      :aria-label="transaction ? 'Edit transaction' : 'Edit transactions'"
      :title="transaction ? 'Edit transaction' : 'Edit transactions'"
      icon="pi pi-file-edit"
      severity="secondary"
      :text="!!transaction"
      :outlined="!transaction"
      size="small"
      @click="open('transaction')"
    />
  </div>
  <Dialog
    v-if="mode !== null"
    :visible="mode !== null"
    :header="mode === 'number' ? 'Edit policy number' : 'Edit transaction'"
    modal
    :closable="!saving"
    :close-on-escape="!saving"
    :style="{ width: '38rem', maxWidth: '95vw' }"
    @update:visible="!$event && close()"
  >
    <div v-if="loading" role="status" class="text-sm text-surface-700">Loading saved values…</div>
    <Message v-if="error" severity="error" :closable="false" class="mb-3">{{ error }}</Message>
    <form
      v-if="context && !loading"
      :id="`${uid}-correction`"
      class="space-y-4"
      @submit.prevent="save"
    >
      <template v-if="mode === 'number'">
        <p class="m-0 text-sm text-surface-700">
          Update this term's current number, including replacing a binder number. Historical
          snapshots and existing documents stay unchanged. New documents use the corrected number.
        </p>
        <div>
          <label :for="`${uid}-policy-number`" class="field-label">Policy number</label>
          <InputText
            :id="`${uid}-policy-number`"
            v-model="number"
            maxlength="64"
            class="w-full"
            :disabled="saving"
          />
        </div>
        <fieldset
          v-if="context.draft_renewals.length"
          class="rounded border border-surface-200 p-3"
        >
          <legend class="px-1 text-sm font-semibold text-surface-900">
            Also update draft renewals
          </legend>
          <label
            v-for="draft in context.draft_renewals"
            :key="draft.id"
            class="mb-2 flex items-center gap-2 text-sm text-surface-700"
          >
            <Checkbox v-model="selectedDrafts" :value="draft.id" :disabled="saving" />
            Draft #{{ draft.id }} · {{ formatDate(draft.start_date) }} ·
            {{ draft.policy_number || "No number" }}
          </label>
          <p class="m-0 text-sm text-surface-500">
            Unselected drafts keep their number and must be corrected before issue.
          </p>
        </fieldset>
      </template>
      <template v-else>
        <div>
          <label :for="`${uid}-transaction`" class="field-label">Transaction</label>
          <Select
            :input-id="`${uid}-transaction`"
            v-model="selectedKey"
            :options="transactionOptions"
            option-label="label"
            option-value="value"
            class="w-full"
            :disabled="saving"
          />
        </div>
        <template v-if="selected">
          <p class="m-0 text-sm text-surface-700">
            Effective date and transaction type stay unchanged. Amounts are replacement values, not
            incremental adjustments.
          </p>
          <Message v-if="selected.source" severity="info" :closable="false">
            Premium and insurer agreement follow the original transaction.
            <Button
              label="Edit original"
              text
              size="small"
              :disabled="saving"
              @click="selectedKey = keyOf(selected.source)"
            />
            This transaction's statement month can be changed independently.
          </Message>
          <div class="grid grid-cols-1 gap-3 rounded border border-surface-200 p-3 sm:grid-cols-2">
            <div>
              <label :for="`${uid}-premium`" class="field-label">Signed premium</label>
              <InputNumber
                :input-id="`${uid}-premium`"
                v-model="premium"
                mode="currency"
                currency="CAD"
                locale="en-CA"
                :max-fraction-digits="2"
                :disabled="saving || !!selected.source"
                fluid
                size="small"
              />
            </div>
            <div>
              <label :for="`${uid}-agreement`" class="field-label">Insurer agreement</label>
              <Select
                :input-id="`${uid}-agreement`"
                v-model="agreementId"
                :options="agreementOptions"
                option-label="label"
                option-value="value"
                class="w-full"
                size="small"
                :disabled="saving || !!selected.source || agreementOptions.length <= 1"
              />
            </div>
            <div
              class="rounded-[2px] border border-surface-200 bg-surface-50 p-3 sm:col-span-2 space-y-2"
            >
              <div class="grid grid-cols-2 gap-2 sm:grid-cols-4 text-xs">
                <div>
                  <span class="block text-surface-500 uppercase tracking-wider font-semibold"
                    >Insurer Rate</span
                  >
                  <span class="mt-0.5 block font-semibold tabular-nums text-surface-900">{{
                    formatRatePercent(effectiveInsurerRate)
                  }}</span>
                </div>
                <div>
                  <span class="block text-surface-500 uppercase tracking-wider font-semibold"
                    >Brokerage</span
                  >
                  <span class="mt-0.5 block font-semibold tabular-nums text-surface-900">{{
                    formatSharePercent(selected.agreement_snapshot.brokerage.percentage)
                  }}</span>
                </div>
                <div>
                  <span class="block text-surface-500 uppercase tracking-wider font-semibold"
                    >Branch</span
                  >
                  <span class="mt-0.5 block font-semibold tabular-nums text-surface-900">{{
                    formatSharePercent(selected.agreement_snapshot.branch.percentage)
                  }}</span>
                </div>
                <div>
                  <span class="block text-surface-500 uppercase tracking-wider font-semibold"
                    >Producer</span
                  >
                  <span class="mt-0.5 block font-semibold tabular-nums text-surface-900">{{
                    formatSharePercent(selected.agreement_snapshot.agent.percentage)
                  }}</span>
                </div>
              </div>
              <p class="m-0 text-xs text-surface-500">
                Commission splits are set by the brokerage, branch, and producer agreements on file
                and cannot be overridden freehand.
              </p>
            </div>
          </div>
          <div v-if="selected.status === 'confirmed'">
            <label :for="`${uid}-month`" class="field-label">Statement month</label>
            <InputText
              :id="`${uid}-month`"
              v-model="month"
              type="month"
              class="w-full"
              :disabled="saving"
            />
          </div>
          <Message v-else severity="info" :closable="false"
            >Financials remain pending. Save any corrections, then use Confirm financials to record
            the statement month.</Message
          >
          <Message v-if="affected.length > 1" severity="warn" :closable="false">
            {{ affected.length - 1 }} linked inverse transaction(s) will receive exact opposite
            amounts and matching rates. Their statement months stay unchanged.
          </Message>
          <label
            v-if="reconciledCount"
            class="flex items-start gap-2 rounded border border-surface-200 p-3 text-sm text-surface-700"
          >
            <Checkbox v-model="clearReconciliation" binary :disabled="saving" />
            I understand this edit clears reconciliation on {{ reconciledCount }} transaction(s).
            They must be checked against the insurer statement again.
          </label>
        </template>
      </template>
      <div>
        <label :for="`${uid}-reason`" class="field-label">Reason for correction</label>
        <Textarea
          :id="`${uid}-reason`"
          v-model="reason"
          rows="2"
          maxlength="2000"
          class="w-full"
          :disabled="saving"
        />
        <p class="m-0 mt-1 text-sm text-surface-500">
          Required. Original values, new values, operator and time are retained in the audit
          history.
        </p>
      </div>
    </form>
    <template #footer>
      <Button label="Cancel" severity="secondary" :disabled="saving" @click="close" />
      <Button
        label="Save correction"
        icon="pi pi-check"
        type="submit"
        :form="`${uid}-correction`"
        :loading="saving"
        :disabled="!valid"
      />
    </template>
  </Dialog>
</template>

<style scoped>
@reference "../../../assets/main.css";
.field-label {
  @apply mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500;
}
</style>
