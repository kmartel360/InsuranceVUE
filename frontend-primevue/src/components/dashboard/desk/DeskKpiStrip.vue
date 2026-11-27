<template>
  <section
    aria-label="Desk key metrics"
    class="im-kpi-strip grid-cols-2 md:grid-cols-3 xl:grid-cols-5"
  >
    <template v-if="loading && !kpis">
      <div v-for="n in 5" :key="n" class="im-kpi-cell">
        <Skeleton height="0.75rem" width="5rem" />
        <Skeleton height="1.5rem" width="4rem" class="mt-2" />
      </div>
    </template>
    <template v-else-if="kpis">
      <RouterLink
        v-for="tile in tiles"
        :key="tile.label"
        :to="tile.to"
        class="im-kpi-cell group flex flex-col justify-between no-underline transition-colors hover:bg-surface-50"
      >
        <div class="flex items-center justify-between gap-2">
          <span class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            {{ tile.label }}
          </span>
          <span
            v-if="tile.dotClass"
            class="h-1.5 w-1.5 shrink-0 rounded-none"
            :class="tile.dotClass"
          />
          <i v-else :class="['pi text-xs', tile.icon, tile.iconClass]" />
        </div>
        <div class="mt-2 flex items-baseline justify-between gap-2">
          <span class="text-2xl font-bold leading-none tracking-tight text-surface-900 tabular-nums">
            {{ tile.value }}
          </span>
          <span v-if="tile.sub" class="text-xs truncate tabular-nums" :class="tile.subClass">
            {{ tile.sub }}
          </span>
        </div>
      </RouterLink>
    </template>
  </section>
</template>

<script setup lang="ts">
import { computed } from "vue";
import Skeleton from "primevue/skeleton";
import type { DeskCurrentMonthEarnings, DeskKpis } from "@/services/dashboardDeskApi";

const props = defineProps<{
  kpis: DeskKpis | null;
  currentMonth: DeskCurrentMonthEarnings | null;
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

function fmtCompact(val: number): string {
  if (val >= 1_000_000) return `$${(val / 1_000_000).toFixed(2)}M`;
  if (val >= 1_000) return `$${(val / 1_000).toFixed(0)}K`;
  return fmtCurrency(val);
}

const tiles = computed(() => {
  const k = props.kpis;
  const cm = props.currentMonth;
  if (!k) return [];

  return [
    {
      label: "Needs Attention",
      value: String(k.needs_attention),
      sub: k.needs_attention > 0 ? "Overdue / urgent" : "All caught up",
      subClass: k.needs_attention > 0 ? "text-red-600 dark:text-red-400 font-semibold" : "text-emerald-700 dark:text-emerald-400",
      icon: "pi-exclamation-triangle",
      iconClass: k.needs_attention > 0 ? "text-red-600" : "text-emerald-600",
      dotClass: k.needs_attention > 0 ? "bg-red-600" : "bg-emerald-600",
      to: "/activities?view=queue&kind=overdue",
    },
    {
      label: "Pending Financials",
      value: String(k.pending_financials),
      sub: k.pending_financials > 0 ? "Awaiting confirm" : "None pending",
      subClass: k.pending_financials > 0 ? "text-amber-800 dark:text-amber-400 font-semibold" : "text-surface-400",
      icon: "pi-dollar",
      iconClass: k.pending_financials > 0 ? "text-amber-500" : "text-surface-400",
      dotClass: k.pending_financials > 0 ? "bg-amber-500" : "",
      to: "/activities?view=queue&kind=pending_financial",
    },
    {
      label: "Renewals (20d)",
      value: String(k.renewals_20d),
      sub: k.x_dates > 0 ? `${k.x_dates} X-dates` : "Upcoming",
      subClass: "text-surface-500",
      icon: "pi-refresh",
      iconClass: "text-surface-400",
      dotClass: "",
      to: "/rewrite-renewals?window=30",
    },
    {
      label: "This Month Comm.",
      value: fmtCurrency(cm?.adjusted_commission ?? 0),
      sub: cm ? `${fmtCompact(cm.total_premium)} prem` : "",
      subClass: "text-surface-500",
      icon: "pi-chart-line",
      iconClass: "text-surface-400",
      dotClass: "",
      to: "/rewrite-earnings",
    },
    {
      label: "In-Force Book",
      value: fmtCompact(k.active_premium),
      sub: `${k.active_policies} active`,
      subClass: "text-surface-500",
      icon: "pi-briefcase",
      iconClass: "text-surface-400",
      dotClass: "",
      to: "/rewrite-book-of-business",
    },
  ];
});
</script>
