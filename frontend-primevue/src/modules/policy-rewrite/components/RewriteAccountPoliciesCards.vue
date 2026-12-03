<script setup lang="ts">
import { computed, nextTick, ref, watch } from "vue";
import { useRouter } from "vue-router";
import Button from "primevue/button";
import Message from "primevue/message";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import Tag from "primevue/tag";
import Menu from "primevue/menu";
import Skeleton from "primevue/skeleton";
import { useToast } from "primevue/usetoast";
import type { MenuItem } from "primevue/menuitem";
import {
  policyRewriteApi,
  type PolicyRewriteLineQuote,
  type RewriteCancellationHistory,
} from "@/services/policyRewriteApi";
import { useTabStore } from "@/stores/tabs";
import { useAuthStore } from "@/stores/auth";
import { formatCurrency, formatDate } from "@/utils/formatters";
import { todayAppDateIso } from "@/utils/datetime";
import { rewritePolicyRoute } from "../services/navigation";
import { canRenewPolicy } from "../services/renewalEligibility";
import {
  transactionLabels,
  buildTransactionRows,
  policyUiError,
  type TransactionRow,
} from "../services/policyPresentation";
import RewritePolicyActionDialog from "./RewritePolicyActionDialog.vue";
import RewriteDocumentActions from "./RewriteDocumentActions.vue";
import RewritePolicyServicing from "./RewritePolicyServicing.vue";
import ShortRateCalculatorDialog from "@/components/insurance/ShortRateCalculatorDialog.vue";
import { documentContextForQuote } from "../services/documentGeneration";

const props = defineProps<{
  policies: PolicyRewriteLineQuote[];
  customerCode: string;
  accountOwnerId?: number | null;
  loading: boolean;
  error: string;
  focusPolicyId?: number | null;
}>();

const emit = defineEmits<{ reload: []; "new-quote": [] }>();
const router = useRouter();
const tabs = useTabStore();
const authStore = useAuthStore();

let toast: ReturnType<typeof useToast> | null = null;
try {
  toast = useToast();
} catch {
  toast = null;
}

const copiedPolicyNumber = ref<string | null>(null);
let copiedTimer: ReturnType<typeof setTimeout> | null = null;

async function copyPolicyNumber(policyNumber: string) {
  try {
    await navigator.clipboard?.writeText(policyNumber);
    copiedPolicyNumber.value = policyNumber;
    if (copiedTimer) clearTimeout(copiedTimer);
    copiedTimer = setTimeout(() => {
      if (copiedPolicyNumber.value === policyNumber) copiedPolicyNumber.value = null;
    }, 1500);
    toast?.add({
      severity: "success",
      summary: "Copied policy number",
      detail: policyNumber,
      life: 2000,
    });
  } catch {
    // Clipboard unavailable
  }
}

const OWNER_AWARE_POLICY_PERMISSIONS = new Set([
  "policies.confirm_financials",
  "policies.edit_transactions",
  "policies.edit_policy_number",
]);

function hasStrictPermission(key: string): boolean {
  return typeof authStore.hasPermission === "function" ? authStore.hasPermission(key) : true;
}

function canForPolicy(key: string, policy: PolicyRewriteLineQuote): boolean {
  if (OWNER_AWARE_POLICY_PERMISSIONS.has(key)) {
    if (typeof authStore.canManageOwned === "function") {
      return authStore.canManageOwned(key, policy.writing_user_id ?? null);
    }
    if (policy.writing_user_id != null && authStore.user?.id === policy.writing_user_id) {
      return true;
    }
  }
  return hasStrictPermission(key);
}

const canWriteAccountPolicies = computed(() => hasStrictPermission("policies.write"));

const expanded = ref<Record<number, boolean>>({});
const historical = ref(false);

function dateSortValue(value: string | null | undefined): number {
  if (!value) return -Infinity;
  const parsed = Date.parse(value);
  return Number.isNaN(parsed) ? -Infinity : parsed;
}

function sortPoliciesByTerm(list: PolicyRewriteLineQuote[]): PolicyRewriteLineQuote[] {
  return [...list].sort((a, b) => {
    const expiryDiff = dateSortValue(b.expiry_date) - dateSortValue(a.expiry_date);
    if (expiryDiff !== 0) return expiryDiff;
    const startDiff = dateSortValue(b.start_date) - dateSortValue(a.start_date);
    if (startDiff !== 0) return startDiff;
    return b.id - a.id;
  });
}

const activePolicies = computed(() =>
  props.policies.filter((p) => !p.is_historical_stub && p.term_state !== "expired"),
);
const expiredCount = computed(
  () => props.policies.filter((p) => p.is_historical_stub || p.term_state === "expired").length,
);
const displayed = computed(() =>
  sortPoliciesByTerm(
    historical.value || activePolicies.value.length === 0 ? props.policies : activePolicies.value,
  ),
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
const servicingPolicy = ref<PolicyRewriteLineQuote | null>(null);
const servicingRef = ref<InstanceType<typeof RewritePolicyServicing>>();
const showShortRateDialog = ref(false);
const shortRatePolicy = ref<PolicyRewriteLineQuote | null>(null);

function openShortRate(policy: PolicyRewriteLineQuote) {
  menu.value?.hide();
  shortRatePolicy.value = policy;
  showShortRateDialog.value = true;
}

async function openServicing(policy: PolicyRewriteLineQuote, mode: "number" | "transaction") {
  menu.value?.hide();
  servicingPolicy.value = policy;
  await nextTick();
  void servicingRef.value?.open(mode);
}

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

function toggleExpanded(policy: PolicyRewriteLineQuote) {
  const next = !expanded.value[policy.id];
  expanded.value = { ...expanded.value, [policy.id]: next };
  if (next && !history.value[policy.id]) {
    void loadHistory(policy);
  }
}

function lobIcon(policy: PolicyRewriteLineQuote): string {
  const lob = (policy.line_of_business_name || "").toLowerCase();
  const cov = (policy.coverage_type || policy.contract_type || "").toLowerCase();
  if (
    cov === "auto" ||
    cov === "garage_auto" ||
    lob.includes("auto") ||
    lob.includes("fleet") ||
    lob.includes("garage")
  )
    return "pi pi-car";
  if (cov === "home" || lob.includes("home") || lob.includes("tenant") || lob.includes("condo"))
    return "pi pi-home";
  if (cov === "commercial" || policy.line_of_business_segment === "commercial")
    return "pi pi-building";
  return "pi pi-shield";
}

function status(policy: PolicyRewriteLineQuote): {
  label: string;
  severity: "success" | "danger" | "secondary";
} {
  if (policy.is_historical_stub) return { label: "Historical stub", severity: "secondary" };
  if (policy.recorded_status === "cancelled") return { label: "Cancelled", severity: "danger" };
  if (policy.term_state === "expired") return { label: "Expired", severity: "secondary" };
  return { label: "Issued", severity: "success" };
}

function daysUntilExpiry(policy: PolicyRewriteLineQuote): number | null {
  if (
    policy.is_historical_stub ||
    !policy.expiry_date ||
    policy.recorded_status === "cancelled" ||
    policy.term_state === "expired"
  )
    return null;
  const today = new Date(`${todayAppDateIso()}T00:00:00`);
  const expiry = new Date(`${policy.expiry_date}T00:00:00`);
  if (Number.isNaN(expiry.getTime())) return null;
  return Math.ceil((expiry.getTime() - today.getTime()) / (24 * 60 * 60 * 1000));
}

function canPolicyChange(policy: PolicyRewriteLineQuote): boolean {
  return (
    !policy.is_historical_stub &&
    policy.recorded_status !== "cancelled" &&
    (["form", "commercial", "garage_auto"].includes(policy.contract_type || "") ||
      ["auto", "home", "garage_auto"].includes(policy.coverage_type || ""))
  );
}

function canRenew(policy: PolicyRewriteLineQuote): boolean {
  return canRenewPolicy(policy, { policies: props.policies });
}

function isRenewalDue(policy: PolicyRewriteLineQuote): boolean {
  if (policy.is_historical_stub) return false;
  const days = daysUntilExpiry(policy);
  return days !== null && days >= 0 && days <= 45;
}

function pendingFinancialCount(policy: PolicyRewriteLineQuote): number {
  if (policy.is_historical_stub) return 0;
  if (policy.financial_summary) return policy.financial_summary.pending_transactions ?? 0;
  return policy.transaction?.status === "pending" ? 1 : 0;
}

function displayPremium(policy: PolicyRewriteLineQuote): string {
  if (policy.is_historical_stub) return "—";
  if (policy.opening_premium_unrecorded) return "Unrecorded";
  if (policy.financial_summary) {
    return policy.financial_summary.premium_complete
      ? formatCurrency(policy.financial_summary.net_term_premium)
      : "Pending";
  }
  return formatCurrency(policy.premium);
}

function moreActions(policy: PolicyRewriteLineQuote, event: MouseEvent) {
  if (policy.is_historical_stub) return;
  const cancelled = policy.recorded_status === "cancelled";
  const allowEditNumber = canForPolicy("policies.edit_policy_number", policy);
  const allowEditTx = canForPolicy("policies.edit_transactions", policy);
  const allowCancel = canForPolicy("policies.cancel", policy);
  const allowWrite = canForPolicy("policies.write", policy);

  const correctionItems: MenuItem[] =
    allowEditNumber || allowEditTx
      ? [
          { separator: true },
          ...(allowEditNumber
            ? [
                {
                  label: "Edit Policy Number",
                  icon: "pi pi-pencil",
                  command: () => openServicing(policy, "number"),
                },
              ]
            : []),
          ...(allowEditTx
            ? [
                {
                  label: "Edit Transactions",
                  icon: "pi pi-file-edit",
                  command: () => openServicing(policy, "transaction"),
                },
              ]
            : []),
        ]
      : [];

  const cancelItems: MenuItem[] = allowCancel
    ? [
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
      ]
    : [];

  menuItems.value = [
    {
      label: "Transactions & Financials",
      icon: "pi pi-list",
      command: () => {
        expanded.value = { ...expanded.value, [policy.id]: true };
        void loadHistory(policy);
      },
    },
    {
      label: "Calculate Short Rate",
      icon: "pi pi-calculator",
      command: () => openShortRate(policy),
    },
    ...(allowWrite && canRenew(policy) && !isRenewalDue(policy)
      ? [
          {
            label: "Renew Policy",
            icon: "pi pi-calendar-plus",
            command: () => selectAction(policy, "renew"),
          },
        ]
      : []),
    ...correctionItems,
    ...cancelItems,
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
    ) {
      throw new Error(
        "The policy changed while loading transactions. Reload policies before reviewing or confirming financials.",
      );
    }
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
  if ("reversal_of_id" in tx && tx.reversal_of_id) {
    source = rows.find(
      (other) => other.ledger === "change" && other.transaction.id === tx.reversal_of_id,
    );
  } else if ("inverse_of_id" in tx) {
    if (tx.inverse_of_id) {
      source = rows.find(
        (other) => other.ledger === "lifecycle" && other.transaction.id === tx.inverse_of_id,
      );
    } else if (tx.original_change_transaction_id) {
      source = rows.find(
        (other) =>
          other.ledger === "change" &&
          other.transaction.id === tx.original_change_transaction_id,
      );
    } else if (tx.renewal_transaction_id) {
      source = rows.find(
        (other) =>
          other.ledger === "opening" && other.transaction.id === tx.renewal_transaction_id,
      );
    }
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
  () => props.customerCode,
  () => {
    action.value = null;
    actionPolicy.value = null;
    servicingPolicy.value = null;
    showShortRateDialog.value = false;
    shortRatePolicy.value = null;
    expanded.value = {};
    historical.value = false;
  },
);

watch(
  () => props.focusPolicyId,
  (policyId) => {
    if (!policyId) return;
    const pol = props.policies.find((p) => p.id === policyId);
    if (!pol) return;
    if (pol.term_state === "expired") historical.value = true;
    expanded.value = { ...expanded.value, [pol.id]: true };
    void loadHistory(pol);
  },
);

watch(
  () => [props.customerCode, ...props.policies.map((p) => `${p.id}:${p.version}`)].join("|"),
  () => {
    requests.clear();
    history.value = {};
    for (const policy of props.policies) {
      if (expanded.value[policy.id]) void loadHistory(policy);
    }
  },
);
</script>

<template>
  <section class="space-y-3" aria-label="Issued policies">
    <div class="flex flex-wrap items-center justify-between gap-2">
      <div class="flex flex-wrap items-center gap-2">
        <div
          v-if="policies.length"
          class="inline-flex rounded-[2px] border border-surface-200 bg-surface-50 p-0.5 text-xs"
        >
          <button
            type="button"
            class="rounded-[2px] px-2.5 py-1 font-medium transition-colors cursor-pointer border-none"
            :class="
              !historical
                ? 'bg-surface-0 text-surface-900 font-semibold shadow-xs'
                : 'bg-transparent text-surface-500 hover:text-surface-900'
            "
            @click="historical = false"
          >
            Active ({{ activePolicies.length }})
          </button>
          <button
            v-if="expiredCount"
            type="button"
            class="rounded-[2px] px-2.5 py-1 font-medium transition-colors cursor-pointer border-none"
            :class="
              historical
                ? 'bg-surface-0 text-surface-900 font-semibold shadow-xs'
                : 'bg-transparent text-surface-500 hover:text-surface-900'
            "
            @click="historical = true"
          >
            All Terms ({{ policies.length }})
          </button>
        </div>
        <span v-if="policies.length" class="hidden sm:inline text-xs text-surface-500">
          Click a policy row to inspect transactions &amp; financials
        </span>
      </div>
      <Button
        v-if="canWriteAccountPolicies"
        label="New Policy Quote"
        icon="pi pi-plus"
        text
        size="small"
        @click="emit('new-quote')"
      />
    </div>

    <div v-if="error" class="space-y-2">
      <Message severity="error" :closable="false">{{ error }}</Message>
      <Button
        label="Reload policies"
        icon="pi pi-refresh"
        severity="secondary"
        size="small"
        @click="emit('reload')"
      />
    </div>

    <div v-else-if="loading" class="space-y-2.5">
      <Skeleton height="5.5rem" border-radius="2px" />
      <Skeleton height="5.5rem" border-radius="2px" />
    </div>

    <div
      v-else-if="!displayed.length"
      class="flex flex-col items-center gap-3 rounded-[2px] border border-dashed border-surface-200 py-10 text-center"
    >
      <i class="pi pi-shield text-3xl text-surface-300" />
      <div class="space-y-1">
        <p class="m-0 text-sm font-semibold text-surface-900">No issued policies yet</p>
        <p class="m-0 text-xs text-surface-500">
          Start a quote to bind coverage and track terms, endorsements, and commissions.
        </p>
      </div>
      <Button
        v-if="canWriteAccountPolicies"
        label="New Policy Quote"
        icon="pi pi-plus"
        size="small"
        @click="emit('new-quote')"
      />
    </div>

    <div v-else class="space-y-2.5">
      <div
        v-for="p in displayed"
        :key="p.id"
        class="rounded-[2px] border bg-surface-0 overflow-hidden transition-colors"
        :class="expanded[p.id] ? 'border-primary' : 'border-surface-200'"
      >
        <!-- Policy summary row -->
        <div
          class="p-3.5 hover:bg-surface-50/70 transition-colors cursor-pointer"
          @click="toggleExpanded(p)"
        >
          <div class="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
            <!-- Left identity -->
            <div class="flex items-start gap-3 min-w-0">
              <i
                class="pi mt-1.5 text-xs text-surface-400 shrink-0 transition-transform"
                :class="expanded[p.id] ? 'pi-chevron-down' : 'pi-chevron-right'"
              />
              <div
                class="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-[2px] border border-surface-200 bg-surface-50 text-surface-700"
              >
                <i :class="lobIcon(p)" class="text-sm" />
              </div>

              <div class="min-w-0 flex-1">
                <div class="flex flex-wrap items-center gap-2">
                  <div class="inline-flex items-center gap-1">
                    <button
                      type="button"
                      class="border-none bg-transparent p-0 text-left text-sm font-bold tabular-nums text-primary hover:underline cursor-pointer"
                      @click.stop="open(p)"
                    >
                      {{ p.policy_number || `${p.line_of_business_name} policy ${p.id}` }}
                    </button>
                    <button
                      v-if="p.policy_number"
                      type="button"
                      class="inline-flex h-5 w-5 shrink-0 cursor-pointer items-center justify-center rounded border-none bg-transparent p-0 text-surface-400 transition-colors hover:bg-surface-100 hover:text-surface-700"
                      title="Copy policy number"
                      :aria-label="`Copy policy number ${p.policy_number}`"
                      @click.stop="copyPolicyNumber(p.policy_number)"
                    >
                      <i
                        class="pi text-[11px]"
                        :class="
                          copiedPolicyNumber === p.policy_number
                            ? 'pi-check text-emerald-600'
                            : 'pi-copy'
                        "
                      />
                    </button>
                  </div>
                  <span class="text-xs font-semibold text-surface-700">
                    {{ p.line_of_business_name }}
                  </span>
                  <Tag :value="status(p).label" :severity="status(p).severity" class="text-xs!" />
                  <Tag
                    v-if="!p.is_historical_stub && pendingFinancialCount(p) > 0"
                    :value="
                      pendingFinancialCount(p) === 1
                        ? 'Financials pending'
                        : `${pendingFinancialCount(p)} financials pending`
                    "
                    severity="warn"
                    class="text-xs!"
                  />
                  <Tag
                    v-if="!p.is_historical_stub && p.opening_premium_unrecorded"
                    value="Premium unrecorded"
                    severity="warn"
                    class="text-xs!"
                  />
                </div>

                <div class="mt-1 flex flex-wrap items-center gap-x-2.5 gap-y-0.5 text-xs text-surface-500">
                  <span class="font-medium text-surface-700">{{ p.insurance_company_name }}</span>
                  <span class="text-surface-300">·</span>
                  <span class="tabular-nums">
                    {{ formatDate(p.start_date) }} – {{ formatDate(p.expiry_date) }}
                  </span>
                  <Tag
                    v-if="isRenewalDue(p)"
                    :value="`Renews in ${daysUntilExpiry(p)}d`"
                    severity="warn"
                    class="text-xs!"
                  />
                </div>
              </div>
            </div>

            <!-- Right premium + actions -->
            <div
              class="flex flex-wrap items-center justify-between lg:justify-end gap-3 pl-9 lg:pl-0 shrink-0"
              @click.stop
            >
              <div class="text-left lg:text-right">
                <div class="text-sm font-bold tabular-nums text-surface-900">
                  {{ displayPremium(p) }}
                </div>
                <div class="text-xs text-surface-500">
                  {{
                    p.is_historical_stub
                      ? "Prior-term stub"
                      : p.renewal_of_id || p.opening_type === "RWL"
                        ? "Renewal"
                        : "New Business"
                  }}
                </div>
              </div>

              <div class="flex items-center gap-1">
                <Button
                  v-if="p.is_historical_stub"
                  label="Transactions"
                  size="small"
                  severity="secondary"
                  outlined
                  class="h-8! px-2.5! text-xs!"
                  @click="toggleExpanded(p)"
                />
                <template v-else>
                  <Button
                    label="Coverage"
                    size="small"
                    severity="secondary"
                    outlined
                    class="h-8! px-2.5! text-xs!"
                    @click="open(p)"
                  />
                  <Button
                    v-if="canForPolicy('policies.write', p) && canPolicyChange(p)"
                    label="Change"
                    size="small"
                    severity="secondary"
                    outlined
                    class="h-8! px-2.5! text-xs!"
                    @click="open(p, true)"
                  />
                  <Button
                    v-if="canForPolicy('policies.write', p) && isRenewalDue(p) && canRenew(p)"
                    label="Renew"
                    size="small"
                    class="h-8! px-2.5! text-xs!"
                    @click="selectAction(p, 'renew')"
                  />
                  <RewriteDocumentActions
                    v-if="canForPolicy('documents.generate', p)"
                    :customer-code="customerCode"
                    :quote-id="p.id"
                    :context="documentContextForQuote(p)"
                    initial-source-key="quote"
                    compact
                  />
                  <Button
                    icon="pi pi-ellipsis-v"
                    aria-label="More actions"
                    title="More actions"
                    text
                    size="small"
                    class="h-7! w-7!"
                    severity="secondary"
                    @click="moreActions(p, $event)"
                  />
                </template>
              </div>
            </div>
          </div>
        </div>

        <!-- Expanded transaction ledger -->
        <div
          v-if="expanded[p.id]"
          class="border-t border-surface-200 bg-surface-50 px-3 py-3.5 sm:px-5"
        >
          <div class="mb-2.5 flex flex-wrap items-center justify-between gap-2">
            <span class="text-xs font-semibold uppercase tracking-wider text-surface-500">
              Transactions &amp; Financials
            </span>
            <Button
              label="Refresh"
              icon="pi pi-refresh"
              severity="secondary"
              size="small"
              text
              :disabled="history[p.id]?.loading"
              @click="loadHistory(p)"
            />
          </div>

          <p
            v-if="p.is_historical_stub"
            class="mb-2.5 mt-0 rounded-[2px] border border-surface-200 bg-surface-0 px-3 py-2 text-xs text-surface-600"
          >
            Historical stub created during legacy import to anchor prior-term endorsement
            transactions. Coverage details, renewals, policy changes, cancellations, and document
            generation do not apply.
          </p>

          <template v-if="history[p.id]?.loading">
            <Skeleton height="2rem" class="mb-2" />
            <Skeleton height="3.5rem" />
          </template>

          <div v-else-if="history[p.id]?.error" class="space-y-2">
            <Message severity="error" :closable="false">{{ history[p.id]?.error }}</Message>
            <Button
              label="Reload policies"
              icon="pi pi-refresh"
              severity="secondary"
              size="small"
              @click="emit('reload')"
            />
          </div>

          <DataTable
            v-else
            :value="history[p.id]?.rows ?? []"
            data-key="key"
            size="small"
            class="text-xs"
          >
            <template #empty>
              <p class="m-0 text-xs text-surface-500">No recorded transactions found.</p>
            </template>
            <Column header="Transaction" style="min-width: 165px">
              <template #body="{ data: row }">
                <span class="font-semibold text-surface-900">
                  {{ transactionLabels[row.transaction.transaction_type] || row.transaction.transaction_type }}
                </span>
                <span class="ml-1 text-surface-500">({{ row.transaction.transaction_type }})</span>
              </template>
            </Column>
            <Column header="Effective" style="min-width: 105px">
              <template #body="{ data: row }">
                <span class="tabular-nums text-surface-700">
                  {{ formatDate(row.transaction.effective_date) }}
                </span>
              </template>
            </Column>
            <Column header="Premium" style="min-width: 100px">
              <template #body="{ data: row }">
                <span
                  class="tabular-nums"
                  :class="
                    row.transaction.premium === null
                      ? 'text-surface-500'
                      : 'font-semibold text-surface-900'
                  "
                >
                  {{
                    row.transaction.premium === null
                      ? "Unknown"
                      : formatCurrency(row.transaction.premium)
                  }}
                </span>
              </template>
            </Column>
            <Column header="Rate" style="min-width: 72px">
              <template #body="{ data: row }">
                <span class="tabular-nums text-surface-500">
                  {{
                    Number(
                      (
                        Number(row.transaction.insurer_rate ?? p.commission_basis.company.rate) *
                        100
                      ).toFixed(4),
                    )
                  }}%
                </span>
              </template>
            </Column>
            <Column header="Commission" style="min-width: 105px">
              <template #body="{ data: row }">
                <span
                  class="tabular-nums"
                  :class="
                    row.transaction.gross_commission === null
                      ? 'text-surface-500'
                      : 'font-semibold text-primary'
                  "
                >
                  {{
                    row.transaction.gross_commission === null
                      ? "Pending"
                      : formatCurrency(row.transaction.gross_commission)
                  }}
                </span>
              </template>
            </Column>
            <Column header="Statement" style="min-width: 95px">
              <template #body="{ data: row }">
                <span class="tabular-nums text-surface-700">
                  {{ row.transaction.statement_month || "Pending" }}
                </span>
              </template>
            </Column>
            <Column header="Status" style="min-width: 95px">
              <template #body="{ data: row }">
                <Tag
                  :value="row.transaction.status === 'confirmed' ? 'Confirmed' : 'Pending'"
                  :severity="row.transaction.status === 'confirmed' ? 'success' : 'warn'"
                  class="text-xs!"
                />
              </template>
            </Column>
            <Column header="Action" style="min-width: 120px">
              <template #body="{ data: row }">
                <div
                  v-if="!(p.is_historical_stub && row.ledger === 'opening')"
                  class="flex items-center gap-1"
                >
                  <Button
                    v-if="
                      row.transaction.status === 'pending' &&
                      canForPolicy('policies.confirm_financials', p)
                    "
                    :label="sourceBlocked(p, row) ? 'Original first' : 'Confirm'"
                    icon="pi pi-check"
                    size="small"
                    text
                    :disabled="sourceBlocked(p, row)"
                    @click="selectAction(p, 'finance', row)"
                  />
                  <Button
                    v-else-if="
                      canAdjust(row) && canForPolicy('policies.edit_transactions', p)
                    "
                    label="Adjust"
                    icon="pi pi-pencil"
                    size="small"
                    text
                    @click="selectAction(p, 'adjust', row)"
                  />
                  <RewritePolicyServicing
                    v-if="canForPolicy('policies.edit_transactions', p)"
                    :customer-code="customerCode"
                    :quote-id="p.id"
                    :version="p.version"
                    :transaction="{
                      ledger: row.ledger === 'lifecycle' ? 'lifecycle' : 'policy',
                      id: row.transaction.id,
                    }"
                    @saved="emit('reload')"
                  />
                </div>
                <span v-else class="text-xs text-surface-400">Stub anchor</span>
              </template>
            </Column>
          </DataTable>
        </div>
      </div>
    </div>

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
    <RewritePolicyServicing
      v-if="servicingPolicy"
      ref="servicingRef"
      :customer-code="customerCode"
      :quote-id="servicingPolicy.id"
      :version="servicingPolicy.version"
      hide-triggers
      @saved="emit('reload')"
    />
    <ShortRateCalculatorDialog
      v-model="showShortRateDialog"
      :initial-policy="shortRatePolicy"
      @hide="shortRatePolicy = null"
    />
  </section>
</template>
