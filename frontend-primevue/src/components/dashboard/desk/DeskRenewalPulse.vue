<template>
  <section class="im-panel flex flex-col overflow-hidden">
    <div class="im-panel-header">
      <div class="flex items-center gap-2 flex-wrap">
        <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Renewal Pulse
        </h3>
        <span class="text-xs text-surface-400">&middot; {{ monthLabel }} expiring book</span>
        <span
          v-if="pulse?.retention_90d.rate != null"
          class="rounded-[2px] border border-emerald-200 bg-emerald-50 px-1.5 py-0.5 text-[11px] font-semibold tabular-nums text-emerald-700 dark:border-emerald-800/60 dark:bg-emerald-950/50 dark:text-emerald-300"
          :title="`Last 90 days: ${pulse.retention_90d.renewed} renewed, ${pulse.retention_90d.lost} lost, ${pulse.retention_90d.non_renewed} non-renewed`"
        >
          {{ pulse.retention_90d.rate }}% 90d retention
        </span>
      </div>
      <RouterLink
        to="/rewrite-renewals"
        class="text-xs font-semibold text-surface-700 hover:text-surface-900 hover:underline no-underline"
      >
        Pipeline &rarr;
      </RouterLink>
    </div>

    <div
      class="flex-1 min-h-0 overflow-y-auto flex flex-col justify-between"
      :class="compact ? 'p-3.5 gap-2.5' : 'p-4 gap-3.5'"
    >
      <div v-if="loading && !pulse" class="space-y-2">
        <Skeleton height="1rem" />
        <Skeleton height="2.25rem" />
      </div>

      <template v-else>
        <div
          v-if="!pulse || pulse.total_count === 0"
          class="flex-1 flex items-center justify-center py-3 text-sm text-surface-500"
        >
          No renewals expiring in {{ monthLabel }}.
        </div>

        <div v-else class="space-y-3">
          <div class="flex flex-wrap items-baseline justify-between gap-2 text-xs">
            <span class="text-surface-700 tabular-nums">
              <strong class="text-surface-900">{{ workedCount }}</strong> of
              <strong class="text-surface-900">{{ pulse.total_count }}</strong> worked
            </span>
            <span class="text-surface-500 tabular-nums">
              {{ fmtCurrency(pulse.total_premium) }} premium &middot;
              <span class="font-semibold text-surface-900">
                {{ fmtCurrency(pulse.at_risk_commission) }}
              </span>
              at-risk comm.
            </span>
          </div>

          <!-- Architectural segmented progress bar -->
          <div class="flex h-2 w-full overflow-hidden rounded-[2px] bg-surface-100">
            <div
              v-for="seg in segments"
              :key="seg.status"
              :style="{ width: `${seg.pct}%` }"
              :class="['h-full transition-all', seg.barClass]"
              :title="`${seg.label}: ${seg.count} (${fmtCurrency(seg.total_premium)})`"
            />
          </div>

          <!-- Legend with 0px square micro-marks -->
          <div class="flex flex-wrap gap-x-4 gap-y-1.5 text-xs">
            <div
              v-for="seg in segments"
              :key="seg.status"
              class="flex items-center gap-1.5"
            >
              <span :class="['h-1.5 w-1.5 rounded-none shrink-0', seg.dotClass]" />
              <span class="text-surface-600">{{ seg.label }}</span>
              <span class="font-semibold tabular-nums text-surface-900">{{ seg.count }}</span>
            </div>
          </div>
        </div>

        <!-- Next month look-ahead -->
        <RouterLink
          v-if="pulse?.next_month"
          :to="`/rewrite-renewals?month=${pulse.next_month.month}`"
          class="flex items-center justify-between gap-2 rounded-[2px] border border-surface-200 bg-surface-50 px-3 py-2 text-xs no-underline transition-colors hover:border-surface-300"
        >
          <span class="text-surface-600">
            Next month (<strong class="text-surface-900">{{ pulse.next_month.label }}</strong>)
          </span>
          <span class="font-semibold text-surface-900 tabular-nums">
            {{ pulse.next_month.count }} expiring &middot; {{ fmtCurrency(pulse.next_month.total_premium) }}
          </span>
        </RouterLink>
      </template>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed } from "vue";
import Skeleton from "primevue/skeleton";
import type { DeskRenewalPulse } from "@/services/dashboardDeskApi";

const props = defineProps<{
  pulse: DeskRenewalPulse | null;
  monthLabel: string;
  loading: boolean;
  compact?: boolean;
}>();

const STATUS_META: Record<string, { label: string; barClass: string; dotClass: string }> = {
  renewed: { label: "Renewed", barClass: "bg-emerald-600", dotClass: "bg-emerald-600" },
  quoted: { label: "Quoted", barClass: "bg-amber-500", dotClass: "bg-amber-500" },
  contacted: { label: "Contacted", barClass: "bg-navy-600", dotClass: "bg-navy-600" },
  pending: { label: "Pending", barClass: "bg-surface-300", dotClass: "bg-surface-300" },
  lost: { label: "Lost", barClass: "bg-red-600", dotClass: "bg-red-600" },
  non_renewed: { label: "Non-Renewed", barClass: "bg-surface-500", dotClass: "bg-surface-500" },
};

const ORDER = ["renewed", "quoted", "contacted", "pending", "lost", "non_renewed"];

function fmtCurrency(val: number): string {
  return new Intl.NumberFormat("en-CA", {
    style: "currency",
    currency: "CAD",
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  }).format(val);
}

const workedCount = computed(() => {
  if (!props.pulse) return 0;
  const pending = props.pulse.statuses.find((s) => s.status === "pending")?.count ?? 0;
  return props.pulse.total_count - pending;
});

const segments = computed(() => {
  if (!props.pulse || props.pulse.total_count === 0) return [];
  const byStatus = new Map(props.pulse.statuses.map((s) => [s.status, s]));
  return ORDER.map((status) => {
    const row = byStatus.get(status as DeskRenewalPulse["statuses"][number]["status"]);
    const count = row?.count ?? 0;
    const meta = STATUS_META[status] ?? {
      label: status,
      barClass: "bg-surface-300",
      dotClass: "bg-surface-300",
    };
    return {
      status,
      label: meta.label,
      barClass: meta.barClass,
      dotClass: meta.dotClass,
      count,
      total_premium: row?.total_premium ?? 0,
      pct: (count / props.pulse!.total_count) * 100,
    };
  }).filter((seg) => seg.count > 0);
});
</script>
