<template>
  <div class="space-y-5">
    <!-- Header -->
    <div class="flex flex-wrap items-center justify-between gap-3">
      <div class="flex items-center gap-3">
        <Button icon="pi pi-arrow-left" text rounded severity="secondary" @click="router.back()" />
        <div>
          <h2 class="m-0 text-xl font-semibold tracking-tight text-surface-900">
            {{ month ? fmtMonth(month) : "Transactions" }}
          </h2>
          <p class="m-0 mt-0.5 text-xs text-surface-500">Earnings detail &mdash; payment month</p>
        </div>
      </div>
      <Button
        v-if="detail"
        label="Download Statement PDF"
        icon="pi pi-file-pdf"
        severity="secondary"
        outlined
        size="small"
        :loading="downloadingPdf"
        @click="downloadStatementPdf"
      />
    </div>

    <!-- Loading -->
    <div v-if="loading" class="space-y-3">
      <div class="grid grid-cols-3 gap-4">
        <Skeleton v-for="i in 3" :key="i" height="5rem" class="rounded-xl" />
      </div>
      <Skeleton height="22rem" class="rounded-xl" />
    </div>

    <!-- Error -->
    <div v-else-if="error" class="flex flex-col items-center gap-3 py-16 text-surface-500">
      <i class="pi pi-exclamation-circle text-4xl text-red-500" />
      <p class="m-0 text-sm">{{ error }}</p>
      <Button label="Retry" size="small" severity="secondary" @click="load" />
    </div>

    <template v-else-if="detail">
      <!-- KPI row -->
      <div class="grid grid-cols-2 lg:grid-cols-4 gap-3.5">
        <div class="rounded-xl border border-surface-200 bg-surface-0 p-4">
          <p class="m-0 mb-1 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Adjusted Commission
          </p>
          <p class="m-0 text-2xl font-bold tabular-nums text-surface-900">
            {{ fmt(detail.total_commission) }}
          </p>
          <p class="m-0 mt-1 text-xs tabular-nums text-surface-500">
            Transactions {{ fmt(detail.transaction_commission) }} + adjustments
            {{ fmt(detail.adjustment) }}
          </p>
        </div>
        <div class="rounded-xl border border-surface-200 bg-surface-0 p-4">
          <p class="m-0 mb-1 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Premium
          </p>
          <p class="m-0 text-2xl font-bold tabular-nums text-surface-900">
            {{ fmt(totals.premium) }}
          </p>
        </div>
        <div class="rounded-xl border border-surface-200 bg-surface-0 p-4">
          <p class="m-0 mb-1 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Transactions
          </p>
          <p class="m-0 text-2xl font-bold tabular-nums text-surface-900">
            {{ detail.transactions.length }}
          </p>
        </div>
        <div class="rounded-xl border border-surface-200 bg-surface-0 p-4">
          <p class="m-0 mb-1 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Reconciled
          </p>
          <p
            class="m-0 text-2xl font-bold tabular-nums"
            :class="
              reconciledCount === detail.transactions.length && detail.transactions.length > 0
                ? 'text-emerald-700'
                : 'text-surface-900'
            "
          >
            {{ reconciledCount }} / {{ detail.transactions.length }}
          </p>
        </div>
      </div>

      <Card>
        <template #title>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">
            Manual Adjustments
          </span>
        </template>
        <template #content>
          <p class="text-sm text-surface-500 mt-0">
            Applied to this payment month only, not to individual policies or transaction
            reconciliation.
          </p>
          <DataTable :value="detail.adjustments" size="small">
            <template #empty>No manual adjustments for this payment month.</template>
            <Column header="Description">
              <template #body="{ data }">
                <span class="text-sm text-surface-700">{{ data.description ?? "—" }}</span>
              </template>
            </Column>
            <Column header="Amount">
              <template #body="{ data }">
                <span class="text-sm font-semibold text-primary">{{ fmt(data.amount) }}</span>
              </template>
            </Column>
          </DataTable>
        </template>
      </Card>

      <!-- Transactions table -->
      <Card>
        <template #title>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
            >Transactions</span
          >
          <span class="text-xs text-surface-400 font-normal ml-2"
            >sorted by last name, first name (entity name for commercial)</span
          >
        </template>
        <template #content>
          <DataTable
            :value="sortedTransactions"
            size="small"
            striped-rows
            paginator
            :rows="50"
            :rows-per-page-options="[25, 50, 100]"
            sort-field="sort_label"
            :sort-order="1"
            :data-key="rowKey"
          >
            <template #empty>No transactions for this month.</template>

            <Column field="sort_label" header="Client" sortable>
              <template #body="{ data: tx }">
                <RouterLink
                  v-if="tx.client_customer_code"
                  :to="`/accounts/${tx.client_customer_code}`"
                  class="text-primary hover:underline text-sm font-semibold"
                  >{{ tx.sort_label }}</RouterLink
                >
                <span v-else class="text-sm font-semibold text-surface-900">{{
                  tx.sort_label
                }}</span>
              </template>
            </Column>

            <Column field="policy_number" header="Policy #" sortable style="width: 140px">
              <template #body="{ data: tx }: { data: EarningsTransaction }">
                <RouterLink
                  v-if="tx.client_customer_code"
                  :to="`/accounts/${tx.client_customer_code}`"
                  class="text-primary hover:underline text-sm font-semibold"
                  >{{ tx.policy_number }}</RouterLink
                >
                <span v-else class="text-sm font-semibold text-surface-900">{{
                  tx.policy_number
                }}</span>
              </template>
            </Column>

            <Column field="company_name" header="Company" sortable style="width: 160px">
              <template #body="{ data: tx }: { data: EarningsTransaction }">
                <span class="text-sm text-surface-700">{{ tx.company_name }}</span>
              </template>
            </Column>

            <Column field="lob_name" header="Line of Business" sortable style="width: 160px">
              <template #body="{ data: tx }: { data: EarningsTransaction }">
                <span class="text-sm text-surface-500">{{ tx.lob_name }}</span>
              </template>
            </Column>

            <Column field="transaction_type" header="Type" sortable style="width: 80px">
              <template #body="{ data: tx }: { data: EarningsTransaction }">
                <Tag
                  :value="tx.transaction_type"
                  :severity="txSeverity(tx.transaction_type)"
                  class="text-xs"
                />
              </template>
            </Column>

            <Column field="commission_rate" header="Insurer Rate" sortable style="width: 110px">
              <template #body="{ data: tx }: { data: EarningsTransaction }">
                <span class="text-sm text-surface-500">{{ fmtRate(tx.commission_rate) }}</span>
              </template>
            </Column>

            <Column field="premium" header="Premium" sortable style="width: 120px">
              <template #body="{ data: tx }: { data: EarningsTransaction }">
                <span class="text-sm font-semibold text-surface-900">{{ fmt(tx.premium) }}</span>
              </template>
            </Column>

            <Column field="commission" header="Commission" sortable style="width: 120px">
              <template #body="{ data: tx }: { data: EarningsTransaction }">
                <span class="text-sm font-semibold text-primary">{{ fmt(tx.commission) }}</span>
              </template>
            </Column>

            <Column field="reconciled" header="Reconciled" sortable style="width: 100px">
              <template #body="{ data: tx }: { data: EarningsTransaction }">
                <Checkbox
                  :model-value="tx.reconciled"
                  binary
                  :disabled="reconcilingKeys.has(rowKey(tx))"
                  :aria-label="`Reconciled ${tx.policy_number ?? ''} ${tx.transaction_type}`"
                  v-tooltip.top="
                    tx.reconciled && tx.reconciled_by
                      ? `Reconciled by ${tx.reconciled_by}`
                      : undefined
                  "
                  @update:model-value="(val: boolean) => toggleReconciled(tx, val)"
                />
              </template>
            </Column>
          </DataTable>
        </template>
      </Card>
    </template>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from "vue";
import { useRoute, useRouter, RouterLink } from "vue-router";
import Button from "primevue/button";
import Card from "primevue/card";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import Checkbox from "primevue/checkbox";
import { useToast } from "primevue/usetoast";
import Skeleton from "primevue/skeleton";
import Tag from "primevue/tag";
import {
  policyRewriteAnalyticsApi,
  type RewriteEarningsMonthDetail as EarningsMonthDetail,
  type RewriteEarningsTransaction as EarningsTransaction,
} from "@/services/policyRewriteAnalyticsApi";
import { downloadNative } from "@/utils/native";

const route = useRoute();
const router = useRouter();
const toast = useToast();

const month = route.params.month as string;

// ─── Data ────────────────────────────────────────────────────────────────────

const detail = ref<EarningsMonthDetail | null>(null);
const loading = ref(false);
const downloadingPdf = ref(false);
const error = ref<string | null>(null);

async function downloadStatementPdf() {
  if (!month || downloadingPdf.value) return;
  downloadingPdf.value = true;
  try {
    const { blob, filename } = await policyRewriteAnalyticsApi.downloadEarningsStatementPdf(month);
    const savedMsg = await downloadNative(filename, blob);
    if (savedMsg) {
      toast.add({
        severity: "success",
        summary: "Statement Saved",
        detail: savedMsg,
        life: 4000,
      });
    }
  } catch {
    toast.add({
      severity: "error",
      summary: "Statement Failed",
      detail: "Could not generate the monthly commission statement PDF.",
      life: 4000,
    });
  } finally {
    downloadingPdf.value = false;
  }
}

async function load() {
  loading.value = true;
  error.value = null;
  try {
    detail.value = await policyRewriteAnalyticsApi.getEarningsMonthDetail(month);
  } catch {
    error.value = "Failed to load transactions.";
  } finally {
    loading.value = false;
  }
}

onMounted(load);

// ─── Totals ───────────────────────────────────────────────────────────────────

const totals = computed(() => {
  if (!detail.value) return { commission: 0, premium: 0 };
  return detail.value.transactions.reduce(
    (acc: { commission: number; premium: number }, tx: EarningsTransaction) => ({
      commission: acc.commission + tx.commission,
      premium: acc.premium + tx.premium,
    }),
    { commission: 0, premium: 0 },
  );
});

const reconciledCount = computed(() => {
  if (!detail.value) return 0;
  return detail.value.transactions.filter((tx: EarningsTransaction) => tx.reconciled).length;
});

const sortedTransactions = computed(() => {
  if (!detail.value) return [];
  return detail.value.transactions.map((tx: EarningsTransaction) => ({
    ...tx,
    sort_label: tx.client_sort_name || tx.client_name || "",
  }));
});

// ─── Reconciliation ───────────────────────────────────────────────────────────

// Policy and lifecycle ledgers have independent ids.
const rowKey = (tx: EarningsTransaction) => `${tx.ledger}:${tx.id}`;
const reconcilingKeys = ref<Set<string>>(new Set());

async function toggleReconciled(tx: EarningsTransaction, value: boolean) {
  const key = rowKey(tx);
  reconcilingKeys.value.add(key);
  const sourceTx = detail.value?.transactions.find((row) => rowKey(row) === key) ?? tx;
  const previous = sourceTx.reconciled;
  sourceTx.reconciled = value;
  try {
    const result = await policyRewriteAnalyticsApi.setTransactionReconciled(
      sourceTx.ledger,
      sourceTx.id,
      value,
    );
    sourceTx.reconciled = result.reconciled;
    sourceTx.reconciled_at = result.reconciled_at;
    sourceTx.reconciled_by = result.reconciled_by;
  } catch {
    sourceTx.reconciled = previous;
    toast.add({ severity: "error", summary: "Could not update reconciliation", life: 4000 });
  } finally {
    reconcilingKeys.value.delete(key);
  }
}

// ─── Helpers ─────────────────────────────────────────────────────────────────

function fmt(v: number | null | undefined): string {
  if (v == null) return "—";
  return new Intl.NumberFormat("en-CA", {
    style: "currency",
    currency: "CAD",
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(v);
}

function fmtRate(rate: number | null | undefined): string {
  return rate == null ? "—" : `${(rate * 100).toFixed(2)}%`;
}

function fmtMonth(ym: string): string {
  const [y, m] = ym.split("-").map(Number);
  return new Date(y, m - 1, 1).toLocaleDateString("en-CA", { month: "long", year: "numeric" });
}

function txSeverity(type: string): "success" | "info" | "warn" | "danger" | "secondary" {
  if (type === "NBS") return "success";
  if (type === "RWL") return "info";
  if (type === "XLC" || type === "PCH_REV" || type === "PCH_VOID") return "danger";
  if (type === "PCH" || type === "ADJ") return "warn";
  if (type === "XLC_REV" || type === "PCH_RESTORE") return "info";
  return "secondary";
}
</script>
