<script setup lang="ts">
import { ref, onMounted } from "vue";
import { isAxiosError } from "axios";
import { accountsApi, type AccountFinancials } from "@/services/accountsApi";
import PageLoadState from "@/components/ui/PageLoadState.vue";
import { formatDate, formatCurrency } from "@/utils/formatters";

const props = defineProps<{ customerCode: string }>();

const financials = ref<AccountFinancials | null>(null);
const loading = ref(false);
const loaded = ref(false);
const error = ref<string | null>(null);

async function load() {
  if (loaded.value) return;
  loading.value = true;
  error.value = null;
  try {
    financials.value = await accountsApi.getFinancials(props.customerCode);
    loaded.value = true;
  } catch (err) {
    financials.value = null;
    error.value = isAxiosError<{ message?: string }>(err)
      ? err.response?.data?.message ?? "Failed to load financial history."
      : "Failed to load financial history.";
  } finally {
    loading.value = false;
  }
}

onMounted(load);
</script>

<template>
  <PageLoadState :loading="loading" :error="error" :on-retry="load">
    <template v-if="financials">
      <p class="text-sm text-surface-500 m-0 mb-4">
        Recorded agent commission on issued policies and confirmed or paid financial transactions.
        Quotes, pending transactions and insurer gross estimates are excluded. Annual totals use
        transaction dates, not payment dates; amounts are not confirmation of payment.
      </p>
      <!-- KPI row -->
      <div class="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
        <div class="bg-surface-50 rounded-lg p-4">
          <p class="text-xs uppercase tracking-wide text-surface-400 m-0 mb-1">
            Lifetime Agent Commission
          </p>
          <p class="text-2xl font-bold text-primary m-0">
            {{ formatCurrency(financials.lifetime_commission) }}
          </p>
        </div>
        <div class="bg-surface-50 rounded-lg p-4">
          <p class="text-xs uppercase tracking-wide text-surface-400 m-0 mb-1">Lifetime Premium</p>
          <p class="text-2xl font-bold text-surface-700 m-0">
            {{ formatCurrency(financials.lifetime_premium) }}
          </p>
        </div>
        <div class="bg-surface-50 rounded-lg p-4">
          <p class="text-xs uppercase tracking-wide text-surface-400 m-0 mb-1">Policies</p>
          <p class="text-2xl font-bold text-surface-700 m-0">
            {{ financials.policy_summary.length }}
          </p>
        </div>
        <div class="bg-surface-50 rounded-lg p-4">
          <p class="text-xs uppercase tracking-wide text-surface-400 m-0 mb-1">Transactions</p>
          <p class="text-2xl font-bold text-surface-700 m-0">
            {{ financials.transactions.length }}
          </p>
        </div>
      </div>

      <!-- Annual Summary -->
      <div class="mb-6">
        <h3 class="text-sm font-semibold text-surface-500 uppercase tracking-wider m-0 mb-3">
          Annual Summary
        </h3>
        <DataTable :value="financials.yearly_summary" size="small" striped-rows>
          <template #empty
            ><div class="text-center py-6 text-sm text-surface-400">No data.</div></template
          >
          <Column header="Year" style="width: 80px">
            <template #body="{ data: d }"
              ><span class="text-sm font-semibold text-surface-900">{{ d.year }}</span></template
            >
          </Column>
          <Column header="New Business">
            <template #body="{ data: d }"
              ><span class="text-sm font-semibold text-emerald-700">{{
                formatCurrency(d.new_biz_commission)
              }}</span></template
            >
          </Column>
          <Column header="Renewals">
            <template #body="{ data: d }"
              ><span class="text-sm font-semibold text-blue-700">{{
                formatCurrency(d.renewal_commission)
              }}</span></template
            >
          </Column>
          <Column header="Total Commission">
            <template #body="{ data: d }"
              ><span class="text-sm font-semibold text-primary">{{
                formatCurrency(d.total_commission)
              }}</span></template
            >
          </Column>
          <Column header="Total Premium">
            <template #body="{ data: d }"
              ><span class="text-sm font-semibold text-surface-900">{{
                formatCurrency(d.total_premium)
              }}</span></template
            >
          </Column>
        </DataTable>
      </div>

      <!-- By Policy -->
      <div class="mb-6">
        <h3 class="text-sm font-semibold text-surface-500 uppercase tracking-wider m-0 mb-3">
          By Policy
        </h3>
        <DataTable :value="financials.policy_summary" size="small" striped-rows>
          <template #empty
            ><div class="text-center py-6 text-sm text-surface-400">No data.</div></template
          >
          <Column header="Policy #" style="min-width: 130px">
            <template #body="{ data: d }"
              ><span class="text-sm font-semibold text-surface-900">{{
                d.policy_number || "—"
              }}</span></template
            >
          </Column>
          <Column header="LOB">
            <template #body="{ data: d }"
              ><span class="text-sm text-surface-700">{{
                d.line_of_business ?? "—"
              }}</span></template
            >
          </Column>
          <Column header="Insurer">
            <template #body="{ data: d }"
              ><span class="text-sm text-surface-700">{{
                d.insurance_company ?? "—"
              }}</span></template
            >
          </Column>
          <Column header="Premium">
            <template #body="{ data: d }"
              ><span class="text-sm font-semibold text-surface-900">{{
                formatCurrency(d.total_premium)
              }}</span></template
            >
          </Column>
          <Column header="Commission">
            <template #body="{ data: d }"
              ><span class="text-sm font-semibold text-primary">{{
                formatCurrency(d.total_commission)
              }}</span></template
            >
          </Column>
          <Column header="First Txn" style="width: 110px">
            <template #body="{ data: d }"
              ><span class="text-sm text-surface-500">{{
                d.first_date ? formatDate(d.first_date) : "—"
              }}</span></template
            >
          </Column>
          <Column header="Last Txn" style="width: 110px">
            <template #body="{ data: d }"
              ><span class="text-sm text-surface-500">{{
                d.last_date ? formatDate(d.last_date) : "—"
              }}</span></template
            >
          </Column>
        </DataTable>
      </div>

      <!-- Transaction History -->
      <div>
        <h3 class="text-sm font-semibold text-surface-500 uppercase tracking-wider m-0 mb-3">
          Transaction History
        </h3>
        <DataTable
          :value="financials.transactions"
          size="small"
          striped-rows
          paginator
          :rows="50"
          :rows-per-page-options="[25, 50, 100]"
        >
          <template #empty
            ><div class="text-center py-6 text-sm text-surface-400">No transactions.</div></template
          >
          <Column header="Date" style="width: 110px">
            <template #body="{ data: d }"
              ><span class="text-sm text-surface-700">{{
                d.date ? formatDate(d.date) : "—"
              }}</span></template
            >
          </Column>
          <Column header="Policy #" style="min-width: 130px">
            <template #body="{ data: d }"
              ><span class="text-sm font-semibold text-surface-900">{{
                d.policy_number ?? "—"
              }}</span></template
            >
          </Column>
          <Column header="Type" style="width: 70px">
            <template #body="{ data: d }"
              ><span class="text-sm text-surface-500">{{ d.type ?? "—" }}</span></template
            >
          </Column>
          <Column header="LOB">
            <template #body="{ data: d }"
              ><span class="text-sm text-surface-700">{{ d.lob ?? "—" }}</span></template
            >
          </Column>
          <Column header="Insurer">
            <template #body="{ data: d }"
              ><span class="text-sm text-surface-700">{{ d.insurer ?? "—" }}</span></template
            >
          </Column>
          <Column header="Statement" style="width: 100px">
            <template #body="{ data: d }"
              ><span class="text-sm text-surface-500">{{
                d.statement_month ?? "—"
              }}</span></template
            >
          </Column>
          <Column header="Premium" style="width: 110px">
            <template #body="{ data: d }"
              ><span class="text-sm font-semibold text-surface-900">{{
                formatCurrency(d.premium)
              }}</span></template
            >
          </Column>
          <Column header="Commission" style="width: 120px">
            <template #body="{ data: d }"
              ><span class="text-sm font-semibold text-primary">{{
                formatCurrency(d.commission)
              }}</span></template
            >
          </Column>
        </DataTable>
      </div>
    </template>

    <div v-else class="text-center py-10 text-surface-400 text-sm">
      <i class="pi pi-chart-bar text-4xl mb-3 block opacity-30" />
      <p class="m-0">No financial data available.</p>
    </div>
  </PageLoadState>
</template>
