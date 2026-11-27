<template>
  <section class="im-panel flex flex-col overflow-hidden">
    <div class="im-panel-header">
      <div class="flex items-center gap-2 min-w-0">
        <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Yearly Earnings
        </h3>
        <span class="text-xs text-surface-400 truncate">
          &middot; {{ ytd?.months_label || "YTD" }} payment YTD
        </span>
      </div>
      <RouterLink
        to="/rewrite-earnings"
        class="text-xs font-semibold text-surface-700 hover:text-surface-900 hover:underline no-underline shrink-0"
      >
        Earnings &rarr;
      </RouterLink>
    </div>

    <div
      class="flex-1 min-h-0 overflow-y-auto flex flex-col justify-between"
      :class="compact ? 'p-3 gap-2' : 'p-4 gap-3'"
    >
      <div v-if="loading && !ytd" class="space-y-3">
        <Skeleton height="3.25rem" border-radius="2px" />
        <Skeleton height="3rem" border-radius="2px" />
      </div>

      <template v-else-if="ytd">
        <!-- YTD Headline + YoY Delta -->
        <div class="flex items-baseline justify-between gap-3">
          <div>
            <p
              class="m-0 font-bold tracking-tight text-surface-900 tabular-nums"
              :class="compact ? 'text-xl' : 'text-2xl'"
            >
              {{ fmtCurrency(ytd.total_commission) }}
            </p>
            <p class="m-0 mt-0.5 text-xs text-surface-500 tabular-nums">
              vs {{ fmtCurrency(ytd.prev_total_commission) }} prior year
            </p>
          </div>
          <span
            class="rounded-[2px] border px-1.5 py-0.5 text-[11px] font-semibold tabular-nums shrink-0"
            :class="deltaBadgeClass"
          >
            {{ deltaLabel }}
          </span>
        </div>

        <!-- 6-month trend sparkline -->
        <div v-if="trend.length > 1" class="-mx-1">
          <ApexChart
            type="line"
            :height="compact ? 32 : 54"
            :options="sparklineOptions"
            :series="sparklineSeries"
          />
        </div>

        <!-- YTD New Business vs Renewals hairline breakdown -->
        <div class="im-kpi-strip grid-cols-2">
          <div class="im-kpi-cell" :class="compact ? 'px-2.5! py-1.5!' : 'px-3! py-2!'">
            <p class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              YTD New Business
            </p>
            <p class="m-0 mt-0.5 text-sm font-bold text-surface-900 tabular-nums">
              {{ fmtCurrency(ytd.new_business_commission) }}
            </p>
            <p v-if="!compact" class="m-0 text-[11px] text-surface-400 tabular-nums">
              {{ fmtCurrency(ytd.new_business_premium) }} prem
            </p>
          </div>
          <div class="im-kpi-cell" :class="compact ? 'px-2.5! py-1.5!' : 'px-3! py-2!'">
            <p class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              YTD Renewals
            </p>
            <p class="m-0 mt-0.5 text-sm font-bold text-surface-900 tabular-nums">
              {{ fmtCurrency(ytd.renewal_commission) }}
            </p>
            <p v-if="!compact" class="m-0 text-[11px] text-surface-400 tabular-nums">
              {{ fmtCurrency(ytd.renewal_premium) }} prem
            </p>
          </div>
        </div>

        <!-- YTD Premium & Adjustments summary row -->
        <div
          class="border-t border-surface-100 text-xs"
          :class="compact ? 'space-y-1 pt-1.5' : 'space-y-1.5 pt-2.5'"
        >
          <div
            v-if="ytd.adjustment !== 0"
            class="flex items-center justify-between text-surface-500"
          >
            <span>YTD adjustments</span>
            <span class="font-semibold text-surface-900 tabular-nums">
              {{ fmtSignedCurrency(ytd.adjustment) }}
            </span>
          </div>
          <div class="flex items-center justify-between text-surface-500">
            <span>Total YTD premium</span>
            <span class="font-semibold text-surface-900 tabular-nums">
              {{ fmtCurrency(ytd.total_premium) }}
              <span class="font-normal text-surface-400">
                (vs {{ fmtCurrency(ytd.prev_total_premium) }})
              </span>
            </span>
          </div>
        </div>
      </template>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed } from "vue";
import type { ApexOptions } from "apexcharts";
import ApexChart from "vue3-apexcharts";
import Skeleton from "primevue/skeleton";
import type { CommissionTrendPoint } from "@/services/dashboardDeskApi";
import type { DeskYtdEarnings } from "@/services/dashboardDeskApi";

const props = withDefaults(
  defineProps<{
    ytd: DeskYtdEarnings | null;
    trend?: CommissionTrendPoint[];
    loading: boolean;
    compact?: boolean;
  }>(),
  {
    trend: () => [],
    compact: false,
  },
);

function fmtCurrency(val: number): string {
  return new Intl.NumberFormat("en-CA", {
    style: "currency",
    currency: "CAD",
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  }).format(val);
}

function fmtSignedCurrency(val: number): string {
  const formatted = fmtCurrency(Math.abs(val));
  return val < 0 ? `-${formatted}` : `+${formatted}`;
}

const deltaLabel = computed(() => {
  const y = props.ytd;
  if (!y) return "—";
  if (!y.prev_total_commission) return y.total_commission > 0 ? "New YoY" : "—";
  const pct = ((y.total_commission - y.prev_total_commission) / y.prev_total_commission) * 100;
  return `${pct >= 0 ? "+" : ""}${pct.toFixed(0)}% YoY`;
});

const deltaBadgeClass = computed(() => {
  const y = props.ytd;
  if (!y || !y.prev_total_commission) {
    return "border-surface-200 bg-surface-50 text-surface-500";
  }
  return y.total_commission >= y.prev_total_commission
    ? "border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-800/60 dark:bg-emerald-950/50 dark:text-emerald-300"
    : "border-red-200 bg-red-50 text-red-600 dark:border-red-800/60 dark:bg-red-950/50 dark:text-red-300";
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
    data: props.trend.map((p) => Math.round(p.commission)),
  },
]);
</script>
