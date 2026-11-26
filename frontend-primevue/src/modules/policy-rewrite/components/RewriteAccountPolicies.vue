<script setup lang="ts">
// DEPRECATED(modernization): Used only by the deprecated Classic Account Detail layout.
// Replaced by RewriteAccountPoliciesCards.vue in AccountDetailRedesigned.vue; remove once Classic is retired.
import { rewritePolicyRoute } from "../services/navigation";
import { computed, ref, watch } from "vue";
import { useRouter } from "vue-router";
import Button from "primevue/button";
import Message from "primevue/message";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import Tag from "primevue/tag";
import Menu from "primevue/menu";
import Skeleton from "primevue/skeleton";
import type { MenuItem } from "primevue/menuitem";
import {
  policyRewriteApi,
  type PolicyRewriteLineQuote,
  type RewriteCancellationHistory,
} from "@/services/policyRewriteApi";
import { useTabStore } from "@/stores/tabs";
import { formatCurrency, formatDate } from "@/utils/formatters";
import {
  transactionLabels,
  buildTransactionRows,
  policyUiError,
  type TransactionRow,
} from "../services/policyPresentation";
import RewritePolicyActionDialog from "./RewritePolicyActionDialog.vue";
import RewriteDocumentActions from "./RewriteDocumentActions.vue";
import RewritePolicyServicing from "./RewritePolicyServicing.vue";
import { documentContextForQuote } from "../services/documentGeneration";

const props = defineProps<{
  policies: PolicyRewriteLineQuote[];
  customerCode: string;
  loading: boolean;
  error: string;
}>();
const emit = defineEmits<{ reload: [] }>();
const router = useRouter();
const tabs = useTabStore();
const expanded = ref<Record<string, boolean>>({});
const historical = ref(false);
const expiredCount = computed(
  () => props.policies.filter((p) => p.term_state === "expired").length,
);
const displayed = computed(() =>
  historical.value || expiredCount.value === props.policies.length
    ? props.policies
    : props.policies.filter((p) => p.term_state !== "expired"),
);
interface HistoryState {
  loading: boolean;
  error: string;
  rows: TransactionRow[];
  cancellations?: RewriteCancellationHistory;
}
const history = ref<Record<number, HistoryState>>({});
const requests = new Map<number, number>();
let requestId = 0;
const menu = ref<InstanceType<typeof Menu>>();
const menuItems = ref<MenuItem[]>([]);
const action = ref<"renew" | "cancel" | "renewal-cancel" | "restore" | "finance" | "adjust" | null>(
  null,
);
const actionPolicy = ref<PolicyRewriteLineQuote | null>(null);
const target = ref<TransactionRow>();

function open(policy: PolicyRewriteLineQuote, changes = false) {
  tabs.pendingNewTab = true;
  return router.push({
    name: rewritePolicyRoute(policy, changes ? "changes" : "detail"),
    params: { customerCode: props.customerCode, quoteId: policy.id },
    ...(changes ? { query: { action: "new" } } : {}),
  });
}
function selectAction(
  policy: PolicyRewriteLineQuote,
  selected: NonNullable<typeof action.value>,
  row?: TransactionRow,
) {
  menu.value?.hide();
  actionPolicy.value = policy;
  action.value = selected;
  target.value = row;
}
watch(
  () => props.customerCode,
  () => {
    action.value = null;
    actionPolicy.value = null;
    expanded.value = {};
    historical.value = false;
  },
);
function status(policy: PolicyRewriteLineQuote): {
  label: string;
  severity: "success" | "danger" | "secondary";
} {
  if (policy.recorded_status === "cancelled") return { label: "Cancelled", severity: "danger" };
  if (policy.term_state === "expired") return { label: "Expired", severity: "secondary" };
  return { label: "Issued", severity: "success" };
}
function moreActions(policy: PolicyRewriteLineQuote, event: MouseEvent) {
  const cancelled = policy.recorded_status === "cancelled";
  menuItems.value = [
    {
      label: "Transactions & Financials",
      icon: "pi pi-list",
      command: () => {
        expanded.value = { ...expanded.value, [policy.id]: true };
        void loadHistory(policy);
      },
    },
    { separator: true },
    {
      label: "Cancel Policy",
      icon: "pi pi-times-circle",
      disabled: cancelled,
      command: () => selectAction(policy, "cancel"),
    },
    ...(policy.renewal_of_id || policy.opening_type === "RWL"
      ? [
          {
            label: "Cancel Renewal from Start",
            icon: "pi pi-ban",
            disabled: cancelled,
            command: () => selectAction(policy, "renewal-cancel"),
          },
        ]
      : []),
    ...(cancelled
      ? [
          {
            label: "Withdraw Cancellation",
            icon: "pi pi-undo",
            command: () => selectAction(policy, "restore"),
          },
        ]
      : []),
  ];
  menu.value?.show(event);
}
async function loadHistory(policy: PolicyRewriteLineQuote) {
  const id = ++requestId;
  const customerCode = props.customerCode;
  requests.set(policy.id, id);
  history.value[policy.id] = { loading: true, error: "", rows: [] };
  try {
    const [changes, cancellations, quote] = await Promise.all([
      policyRewriteApi.listChanges<Record<string, unknown>>(customerCode, policy.id),
      policyRewriteApi.listAutoCancellations(customerCode, policy.id),
      policyRewriteApi.getQuote<Record<string, unknown>>(customerCode, policy.id),
    ]);
    if (requests.get(policy.id) !== id || customerCode !== props.customerCode) return;
    if (
      changes.version !== cancellations.version ||
      quote.version !== changes.version ||
      quote.version !== policy.version
    )
      throw new Error(
        "The policy changed while loading transactions. Reload policies before reviewing or confirming financials.",
      );
    const rows = buildTransactionRows(quote, changes.changes, cancellations);
    history.value[policy.id] = {
      loading: false,
      error: "",
      rows,
      cancellations,
    };
  } catch (cause) {
    if (requests.get(policy.id) !== id || customerCode !== props.customerCode) return;
    history.value[policy.id] = {
      loading: false,
      error: policyUiError(cause),
      rows: [],
    };
  }
}
function sourceBlocked(policy: PolicyRewriteLineQuote, row: TransactionRow): boolean {
  const rows = history.value[policy.id]?.rows ?? [];
  const tx = row.transaction;
  let source: TransactionRow | undefined;
  if ("reversal_of_id" in tx && tx.reversal_of_id)
    source = rows.find(
      (other) => other.ledger === "change" && other.transaction.id === tx.reversal_of_id,
    );
  else if ("inverse_of_id" in tx) {
    if (tx.inverse_of_id)
      source = rows.find(
        (other) => other.ledger === "lifecycle" && other.transaction.id === tx.inverse_of_id,
      );
    else if (tx.original_change_transaction_id)
      source = rows.find(
        (other) =>
          other.ledger === "change" && other.transaction.id === tx.original_change_transaction_id,
      );
    else if (tx.renewal_transaction_id)
      source = rows.find(
        (other) => other.ledger === "opening" && other.transaction.id === tx.renewal_transaction_id,
      );
  }
  return !!source && source.transaction.status !== "confirmed";
}
function canAdjust(row: TransactionRow): boolean {
  return (
    row.ledger === "lifecycle" &&
    row.transaction.status === "confirmed" &&
    (row.transaction.transaction_type === "XLC" || row.transaction.transaction_type === "XLC_REV")
  );
}
watch(
  () => [props.customerCode, ...props.policies.map((p) => `${p.id}:${p.version}`)].join("|"),
  () => {
    requests.clear();
    history.value = {};
    for (const policy of props.policies) if (expanded.value[policy.id]) void loadHistory(policy);
  },
);
</script>

<template>
  <section
    v-if="policies.length || loading || error"
    class="mb-6 space-y-3"
    aria-label="Issued rewrite policies"
  >
    <div class="flex flex-wrap items-center justify-between gap-2">
      <div>
        <h3 class="m-0 text-base font-semibold text-surface-900">Policy-rewrite policies</h3>
        <p class="m-0 mt-0.5 text-sm text-surface-500">
          Expand a term for recorded transactions and pending financial work.
        </p>
      </div>
      <Button
        v-if="expiredCount"
        :label="historical ? 'Hide historical terms' : `Show historical terms (${expiredCount})`"
        :aria-pressed="historical"
        severity="secondary"
        text
        size="small"
        @click="historical = !historical"
      />
    </div>
    <div v-if="error" class="space-y-2">
      <Message severity="error" :closable="false">{{ error }}</Message>
      <Button
        label="Reload rewrite policies"
        icon="pi pi-refresh"
        severity="secondary"
        size="small"
        @click="emit('reload')"
      />
    </div>
    <DataTable
      v-model:expanded-rows="expanded"
      :value="displayed"
      data-key="id"
      size="small"
      striped-rows
      row-hover
      :loading="loading"
      @row-expand="loadHistory($event.data)"
    >
      <template #empty
        ><span class="text-sm text-surface-700">{{
          error ? "Rewrite policies could not be loaded." : "No issued rewrite policies."
        }}</span></template
      >
      <Column expander style="width: 3rem" />
      <Column header="Policy #" style="min-width: 130px">
        <template #body="{ data }"
          ><button
            type="button"
            class="text-sm font-semibold text-primary hover:underline"
            @click="open(data)"
          >
            {{ data.policy_number || `${data.line_of_business_name} policy ${data.id}` }}
          </button></template
        >
      </Column>
      <Column header="Type" style="min-width: 110px">
        <template #body="{ data }"
          ><span class="text-sm text-surface-500">{{
            data.renewal_of_id || data.opening_type === "RWL" ? "Renewal" : "New Business"
          }}</span></template
        >
      </Column>
      <Column header="LOB" style="min-width: 120px"
        ><template #body="{ data }"
          ><span class="text-sm text-surface-700">{{ data.line_of_business_name }}</span></template
        ></Column
      >
      <Column header="Insurer" style="min-width: 140px"
        ><template #body="{ data }"
          ><span class="text-sm text-surface-700">{{ data.insurance_company_name }}</span></template
        ></Column
      >
      <Column header="Status" style="min-width: 155px">
        <template #body="{ data }">
          <div class="flex flex-col items-start gap-1">
            <Tag :value="status(data).label" :severity="status(data).severity" />
            <Tag
              v-if="data.opening_premium_unrecorded"
              value="Premium unrecorded"
              severity="warn"
            />
            <Tag v-if="data.assets_unrecorded" value="Assets unrecorded" severity="warn" />
            <Tag v-if="data.is_historical_stub" value="Historical stub" severity="secondary" />
          </div>
        </template>
      </Column>
      <Column header="Term" style="min-width: 210px"
        ><template #body="{ data }"
          ><span class="text-sm text-surface-700"
            >{{ formatDate(data.start_date) }} – {{ formatDate(data.expiry_date) }}</span
          ></template
        ></Column
      >
      <Column header="Premium" style="min-width: 140px">
        <template #body="{ data }"
          ><span class="text-sm font-semibold text-surface-900">{{
            data.opening_premium_unrecorded
              ? "Opening premium unrecorded"
              : data.financial_summary
                ? data.financial_summary.premium_complete
                  ? formatCurrency(data.financial_summary.net_term_premium)
                  : "Incomplete — premium pending"
                : formatCurrency(data.premium)
          }}</span></template
        >
      </Column>
      <Column header="Actions" style="min-width: 200px">
        <template #body="{ data }">
          <div class="flex items-center justify-end gap-0.5">
            <Button
              icon="pi pi-shield"
              aria-label="View issued rewrite policy"
              title="Coverage"
              text
              rounded
              size="small"
              severity="secondary"
              @click.stop="open(data)"
            />
            <Button
              icon="pi pi-pencil"
              aria-label="Policy Change"
              text
              rounded
              size="small"
              severity="secondary"
              :disabled="
                data.recorded_status === 'cancelled' ||
                (!['form', 'commercial'].includes(data.contract_type || '') &&
                  !['auto', 'home'].includes(data.coverage_type || ''))
              "
              :title="
                ['form', 'commercial'].includes(data.contract_type || '') ||
                ['auto', 'home'].includes(data.coverage_type || '')
                  ? undefined
                  : 'Policy changes are not available for this contract type'
              "
              @click.stop="open(data, true)"
            />
            <Button
              icon="pi pi-calendar-plus"
              aria-label="Renew Policy"
              text
              rounded
              size="small"
              severity="secondary"
              :disabled="
                data.recorded_status === 'cancelled' ||
                policies.some((p) => p.renewal_of_id === data.id)
              "
              :title="
                data.coverage_type === 'home'
                  ? 'Home renewals are not available in this workspace yet'
                  : undefined
              "
              @click.stop="selectAction(data, 'renew')"
            />
            <RewriteDocumentActions
              :customer-code="customerCode"
              :quote-id="data.id"
              :context="documentContextForQuote(data)"
              initial-source-key="quote"
              compact
            />
            <RewritePolicyServicing
              :customer-code="customerCode"
              :quote-id="data.id"
              :version="data.version"
              compact
              @saved="emit('reload')"
            />
            <Button
              icon="pi pi-ellipsis-v"
              aria-label="More actions"
              title="More actions"
              text
              rounded
              size="small"
              severity="secondary"
              @click.stop="moreActions(data, $event)"
            />
          </div>
        </template>
      </Column>
      <template #expansion="{ data: policy }">
        <div class="bg-surface-50 px-3 py-4 sm:px-6">
          <div class="mb-3 flex flex-wrap items-center justify-between gap-2">
            <h4 class="m-0 text-sm font-semibold text-surface-900">Transactions</h4>
            <Button
              label="Refresh transactions"
              icon="pi pi-refresh"
              severity="secondary"
              size="small"
              text
              :disabled="history[policy.id]?.loading"
              @click="loadHistory(policy)"
            />
          </div>
          <template v-if="history[policy.id]?.loading"
            ><Skeleton height="2rem" class="mb-2" /><Skeleton height="4rem"
          /></template>
          <div v-else-if="history[policy.id]?.error" class="space-y-2">
            <Message severity="error" :closable="false">{{ history[policy.id]?.error }}</Message>
            <Button
              label="Reload policies"
              icon="pi pi-refresh"
              severity="secondary"
              size="small"
              @click="emit('reload')"
            />
          </div>
          <template v-else>
            <DataTable
              :value="history[policy.id]?.rows ?? []"
              data-key="key"
              size="small"
              class="text-xs"
            >
              <template #empty
                ><p class="text-surface-700">No recorded transactions found.</p></template
              >
              <Column header="Type" style="min-width: 180px"
                ><template #body="{ data: row }"
                  ><span class="font-semibold text-surface-900">{{
                    transactionLabels[row.transaction.transaction_type] ||
                    row.transaction.transaction_type
                  }}</span
                  ><span class="ml-1 text-surface-500"
                    >({{ row.transaction.transaction_type }})</span
                  ></template
                ></Column
              >
              <Column header="Effective" style="min-width: 110px"
                ><template #body="{ data: row }"
                  ><span class="text-surface-700">{{
                    formatDate(row.transaction.effective_date)
                  }}</span></template
                ></Column
              >
              <Column header="Period" style="min-width: 190px"
                ><template #body
                  ><span class="text-surface-700"
                    >{{ formatDate(policy.start_date) }} –
                    {{ formatDate(policy.expiry_date) }}</span
                  ></template
                ></Column
              >
              <Column header="Premium" style="min-width: 110px"
                ><template #body="{ data: row }"
                  ><span
                    :class="
                      row.transaction.premium === null
                        ? 'text-surface-500'
                        : 'font-semibold text-surface-900'
                    "
                    >{{
                      row.transaction.premium === null
                        ? "Unknown"
                        : formatCurrency(row.transaction.premium)
                    }}</span
                  ></template
                ></Column
              >
              <Column header="Rate" style="min-width: 80px"
                ><template #body="{ data: row }"
                  ><span class="text-surface-500"
                    >{{
                      Number(row.transaction.insurer_rate ?? policy.commission_basis.company.rate) *
                      100
                    }}%</span
                  ></template
                ></Column
              >
              <Column header="Commission" style="min-width: 115px"
                ><template #body="{ data: row }"
                  ><span
                    :class="
                      row.transaction.gross_commission === null
                        ? 'text-surface-500'
                        : 'font-semibold text-primary'
                    "
                    >{{
                      row.transaction.gross_commission === null
                        ? "Pending"
                        : formatCurrency(row.transaction.gross_commission)
                    }}</span
                  ></template
                ></Column
              >
              <Column header="Statement" style="min-width: 100px"
                ><template #body="{ data: row }"
                  ><span class="text-surface-700">{{
                    row.transaction.statement_month || "Pending"
                  }}</span></template
                ></Column
              >
              <Column header="Financials" style="min-width: 110px"
                ><template #body="{ data: row }"
                  ><Tag
                    :value="row.transaction.status === 'confirmed' ? 'Confirmed' : 'Pending'"
                    :severity="
                      row.transaction.status === 'confirmed' ? 'success' : 'warn'
                    " /></template
              ></Column>
              <Column header="Notes" style="min-width: 120px"
                ><template #body="{ data: row }"
                  ><span class="text-surface-500">{{ row.notes || "—" }}</span></template
                ></Column
              >
              <Column header="Actions" style="min-width: 130px"
                ><template #body="{ data: row }">
                  <Button
                    v-if="row.transaction.status === 'pending'"
                    :label="sourceBlocked(policy, row) ? 'Original first' : 'Confirm'"
                    icon="pi pi-check"
                    size="small"
                    text
                    :disabled="sourceBlocked(policy, row)"
                    @click="selectAction(policy, 'finance', row)"
                  />
                  <Button
                    v-else-if="canAdjust(row)"
                    label="Adjust"
                    icon="pi pi-pencil"
                    size="small"
                    text
                    @click="selectAction(policy, 'adjust', row)"
                  />
                  <RewritePolicyServicing
                    :customer-code="customerCode"
                    :quote-id="policy.id"
                    :version="policy.version"
                    :transaction="{
                      ledger: row.ledger === 'lifecycle' ? 'lifecycle' : 'policy',
                      id: row.transaction.id,
                    }"
                    @saved="emit('reload')"
                  /> </template
              ></Column>
            </DataTable>
          </template>
        </div>
      </template>
    </DataTable>
    <Menu ref="menu" :model="menuItems" popup />
    <RewritePolicyActionDialog
      v-if="action && actionPolicy"
      :policy="actionPolicy"
      :customer-code="customerCode"
      :action="action"
      :target="target"
      @close="action = null"
      @saved="emit('reload')"
    />
  </section>
</template>
