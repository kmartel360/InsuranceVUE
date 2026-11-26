<template>
  <section class="rounded-xl border border-surface-200 bg-surface-0 p-4 space-y-4">
    <div class="flex items-center justify-between gap-2">
      <div>
        <h3 class="m-0 text-sm font-semibold uppercase tracking-wider text-surface-700">
          Earnings Snapshot
        </h3>
        <p class="m-0 text-xs text-surface-400">
          {{ earnings?.ytd.months_label || monthLabel }} payment YTD
        </p>
      </div>
      <RouterLink to="/rewrite-earnings" class="text-xs font-medium text-primary hover:underline">
        Earnings →
      </RouterLink>
    </div>

    <div v-if="loading && !earnings" class="space-y-3">
      <Skeleton height="3.5rem" />
      <Skeleton height="3rem" />
    </div>

    <template v-else-if="earnings">
      <!-- YTD Headline + YoY Delta -->
      <div class="flex items-baseline justify-between gap-3">
        <div>
          <p class="m-0 text-2xl font-bold text-surface-900 tabular-nums">
            {{ fmtCurrency(earnings.ytd.total_commission) }}
          </p>
          <p class="m-0 mt-0.5 text-xs text-surface-500">
            vs {{ fmtCurrency(earnings.ytd.prev_total_commission) }} prior year
          </p>
        </div>
        <span class="text-xs font-semibold" :class="deltaClass">
          {{ deltaLabel }}
        </span>
      </div>

      <!-- 6-month trend sparkline -->
      <div v-if="earnings.trend.length > 1" class="-mx-1">
        <ApexChart
          type="line"
          height="54"
          :options="sparklineOptions"
          :series="sparklineSeries"
        />
      </div>

      <!-- Current month breakdown (NBS vs RWL) -->
      <div class="space-y-2 border-t border-surface-100 pt-3 text-xs">
        <div class="flex items-center justify-between">
          <span class="font-semibold text-surface-500 uppercase tracking-wider">
            {{ monthLabel }} Statement
          </span>
          <span class="font-semibold text-surface-900 tabular-nums">
            {{ fmtCurrency(earnings.current_month.adjusted_commission) }}
          </span>
        </div>
        <div class="grid grid-cols-2 gap-2">
          <div class="rounded-lg bg-surface-50 px-2.5 py-2">
            <p class="m-0 text-[11px] text-surface-500">New Business</p>
            <p class="m-0 mt-0.5 text-sm font-semibold text-surface-900 tabular-nums">
              {{ fmtCurrency(earnings.current_month.new_business_commission) }}
            </p>
            <p class="m-0 text-[11px] text-surface-400 tabular-nums">
              {{ fmtCurrency(earnings.current_month.new_business_premium) }} prem
            </p>
          </div>
          <div class="rounded-lg bg-surface-50 px-2.5 py-2">
            <p class="m-0 text-[11px] text-surface-500">Renewals</p>
            <p class="m-0 mt-0.5 text-sm font-semibold text-surface-900 tabular-nums">
              {{ fmtCurrency(earnings.current_month.renewal_commission) }}
            </p>
            <p class="m-0 text-[11px] text-surface-400 tabular-nums">
              {{ fmtCurrency(earnings.current_month.renewal_premium) }} prem
            </p>
          </div>
        </div>
      </div>

      <!-- Next payment estimate -->
      <div class="flex items-center justify-between rounded-lg border border-surface-200 bg-surface-50 px-3 py-2 text-xs">
        <span class="text-surface-600">Est. {{ earnings.ytd.next_payment_label }} payment</span>
        <span class="font-semibold text-surface-900 tabular-nums">
          {{ fmtCurrency(earnings.ytd.next_payment_commission) }}
        </span>
      </div>

      <!-- Unreconciled statement callout (latest prior statement month) -->
      <RouterLink
        v-if="commissionWatch && commissionWatch.latest_unreconciled_count > 0 && commissionWatch.latest_payment_month"
        :to="`/rewrite-earnings/${commissionWatch.latest_payment_month}`"
        class="flex items-center justify-between gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800 hover:bg-amber-100/70 transition-colors"
      >
        <span>
          {{ commissionWatch.latest_payment_label }} pay:
          <strong>{{ commissionWatch.latest_unreconciled_count }}</strong> unreconciled
        </span>
        <span class="font-semibold tabular-nums shrink-0">
          {{ fmtCurrency(commissionWatch.latest_unreconciled_commission) }} →
        </span>
      </RouterLink>
    </template>
  </section>
</template>

<script setup lang="ts">
import { computed } from "vue";
import type { ApexOptions } from "apexcharts";
import ApexChart from "vue3-apexcharts";
import Skeleton from "primevue/skeleton";
import type { DeskCommissionWatch, DeskDashboardSummary } from "@/services/dashboardDeskApi";

const props = defineProps<{
  earnings: DeskDashboardSummary["earnings"] | null;
  commissionWatch?: DeskCommissionWatch | null;
  monthLabel: string;
  loading: boolean;
}>();

function fmtCurrency(val: number): string {
  return new Intl.NumberFormat("en-CA", {
    style: "currency",
    currency: "CAD",
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  }).format(val);
}

const deltaLabel = computed(() => {
  const y = props.earnings?.ytd;
  if (!y) return "—";
  if (!y.prev_total_commission) return y.total_commission > 0 ? "New YoY" : "—";
  const pct = ((y.total_commission - y.prev_total_commission) / y.prev_total_commission) * 100;
  return `${pct >= 0 ? "+" : ""}${pct.toFixed(0)}% YoY`;
});

const deltaClass = computed(() => {
  const y = props.earnings?.ytd;
  if (!y || !y.prev_total_commission) return "text-surface-400";
  return y.total_commission >= y.prev_total_commission ? "text-emerald-600" : "text-red-500";
});

const sparklineOptions = computed<ApexOptions>(() => ({
  chart: {
    type: "line",
    sparkline: { enabled: true },
    animations: { enabled: false },
  },
  stroke: { curve: "smooth", width: 2 },
  colors: ["#6b7280"],
  tooltip: {
    fixed: { enabled: false },
    x: { show: false },
    y: {
      formatter: (val: number) =>
        val >= 1000 ? `$${(val / 1000).toFixed(1)}k` : `$${val.toFixed(0)}`,
    },
    marker: { show: false },
  },
}));

const sparklineSeries = computed(() => [
  {
    name: "Commission",
    data: (props.earnings?.trend ?? []).map((p) => Math.round(p.commission)),
  },
]);
</script>
