<template>
  <div class="space-y-5">
    <!-- Header -->
    <div class="flex items-center gap-3">
      <Button icon="pi pi-arrow-left" text rounded severity="secondary" @click="router.back()" />
      <div>
        <h2 class="text-2xl font-bold text-surface-900 m-0">
          {{ month ? fmtMonth(month) : "Transactions" }}
        </h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">
          Rewrite earnings detail &mdash; payment month
        </p>
      </div>
    </div>

    <!-- Loading -->
    <div v-if="loading" class="space-y-3">
      <div class="grid grid-cols-3 gap-4">
        <Skeleton v-for="i in 3" :key="i" height="5rem" class="rounded-xl" />
      </div>
      <Skeleton height="22rem" class="rounded-xl" />
    </div>

    <!-- Error -->
    <div v-else-if="error" class="flex flex-col items-center gap-3 py-16 text-surface-400">
      <i class="pi pi-exclamation-circle text-4xl text-red-400" />
      <p class="m-0 text-sm">{{ error }}</p>
      <Button label="Retry" size="small" severity="secondary" @click="load" />
    </div>

    <template v-else-if="detail">
      <!-- KPI row -->
      <div class="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div class="bg-surface-50 border border-surface-200 rounded-xl p-4">
          <p class="text-xs uppercase tracking-wide text-surface-400 m-0 mb-1">Commission</p>
          <p class="text-2xl font-bold text-primary m-0">{{ fmt(detail.total_commission) }}</p>
          <p class="text-sm text-surface-500 m-0 mt-1">
            Confirmed rewrite transactions
          </p>
        </div>
        <div class="bg-surface-50 border border-surface-200 rounded-xl p-4">
          <p class="text-xs uppercase tracking-wide text-surface-400 m-0 mb-1">Premium</p>
          <p class="text-2xl font-bold text-surface-700 m-0">{{ fmt(totals.premium) }}</p>
        </div>
        <div class="bg-surface-50 border border-surface-200 rounded-xl p-4">
          <p class="text-xs uppercase tracking-wide text-surface-400 m-0 mb-1">Transactions</p>
          <p class="text-2xl font-bold text-surface-700 m-0">{{ detail.transactions.length }}</p>
        </div>
      </div>

      <!-- Transactions table -->
      <Card>
        <template #title>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
            >Transactions</span
          >
          <span class="text-xs text-surface-400 font-normal ml-2">sorted by client name</span>
        </template>
        <template #content>
          <DataTable
            :value="detail.transactions"
            size="small"
            striped-rows
            paginator
            :rows="50"
            :rows-per-page-options="[25, 50, 100]"
            sort-field="client_name"
            :sort-order="1"
          >
            <template #empty>No transactions for this month.</template>

            <Column field="client_name" header="Client" sortable>
              <template #body="{ data: tx }: { data: EarningsTransaction }">
                <RouterLink
                  v-if="tx.client_customer_code"
                  :to="`/accounts/${tx.client_customer_code}`"
                  class="text-primary hover:underline text-sm font-semibold"
                  >{{ tx.client_name }}</RouterLink
                >
                <span v-else class="text-sm font-semibold text-surface-900">{{
                  tx.client_name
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
import Skeleton from "primevue/skeleton";
import Tag from "primevue/tag";
import {
  policyRewriteAnalyticsApi,
  type RewriteEarningsMonthDetail as EarningsMonthDetail,
  type RewriteEarningsTransaction as EarningsTransaction,
} from "@/services/policyRewriteAnalyticsApi";

const route = useRoute();
const router = useRouter();

const month = route.params.month as string;

// ─── Data ────────────────────────────────────────────────────────────────────

const detail = ref<EarningsMonthDetail | null>(null);
const loading = ref(false);
const error = ref<string | null>(null);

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
