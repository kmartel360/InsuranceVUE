<template>
  <section class="rounded-xl border border-surface-200 bg-surface-0 p-4 space-y-3">
    <div class="flex flex-wrap items-center justify-between gap-2">
      <div class="flex items-center gap-2.5 flex-wrap">
        <div>
          <h3 class="m-0 text-sm font-semibold uppercase tracking-wider text-surface-700">
            Renewal Pulse
          </h3>
          <p class="m-0 text-xs text-surface-400">{{ monthLabel }} expiring book</p>
        </div>
        <span
          v-if="pulse?.retention_90d.rate != null"
          class="rounded-full bg-emerald-50 px-2 py-0.5 text-[11px] font-semibold text-emerald-700"
          :title="`Last 90 days: ${pulse.retention_90d.renewed} renewed, ${pulse.retention_90d.lost} lost, ${pulse.retention_90d.non_renewed} non-renewed`"
        >
          {{ pulse.retention_90d.rate }}% 90d retention
        </span>
      </div>
      <RouterLink to="/rewrite-renewals" class="text-xs font-medium text-primary hover:underline">
        Pipeline →
      </RouterLink>
    </div>

    <div v-if="loading && !pulse" class="space-y-2">
      <Skeleton height="1rem" />
      <Skeleton height="2.25rem" />
    </div>

    <div v-else-if="!pulse || pulse.total_count === 0" class="py-3 text-sm text-surface-500">
      No renewals expiring in {{ monthLabel }}.
    </div>

    <template v-else>
      <div class="flex flex-wrap items-baseline justify-between gap-2 text-xs">
        <span class="text-surface-700">
          <strong class="text-surface-900">{{ workedCount }}</strong> of
          <strong class="text-surface-900">{{ pulse.total_count }}</strong> worked
        </span>
        <span class="text-surface-500">
          {{ fmtCurrency(pulse.total_premium) }} premium ·
          <span class="font-semibold text-surface-800">
            {{ fmtCurrency(pulse.at_risk_commission) }}
          </span>
          at-risk comm.
        </span>
      </div>

      <!-- Segmented progress bar -->
      <div class="flex h-2.5 w-full overflow-hidden rounded-full bg-surface-100">
        <div
          v-for="seg in segments"
          :key="seg.status"
          :style="{ width: `${seg.pct}%` }"
          :class="['h-full transition-all', seg.barClass]"
          :title="`${seg.label}: ${seg.count} (${fmtCurrency(seg.total_premium)})`"
        />
      </div>

      <!-- Legend pills -->
      <div class="flex flex-wrap gap-x-4 gap-y-1.5 text-xs">
        <div
          v-for="seg in segments"
          :key="seg.status"
          class="flex items-center gap-1.5"
        >
          <span :class="['h-2 w-2 rounded-full', seg.dotClass]" />
          <span class="text-surface-600">{{ seg.label }}</span>
          <span class="font-semibold text-surface-900">{{ seg.count }}</span>
        </div>
      </div>

      <!-- Next month look-ahead -->
      <RouterLink
        v-if="pulse.next_month"
        :to="`/rewrite-renewals?month=${pulse.next_month.month}`"
        class="flex items-center justify-between gap-2 rounded-lg border border-surface-200 bg-surface-50 px-3 py-2 text-xs transition-colors hover:border-surface-300"
      >
        <span class="text-surface-600">
          Next month (<strong class="text-surface-800">{{ pulse.next_month.label }}</strong>)
        </span>
        <span class="font-medium text-surface-800 tabular-nums">
          {{ pulse.next_month.count }} expiring · {{ fmtCurrency(pulse.next_month.total_premium) }}
        </span>
      </RouterLink>
    </template>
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
}>();

const STATUS_META: Record<string, { label: string; barClass: string; dotClass: string }> = {
  renewed: { label: "Renewed", barClass: "bg-emerald-500", dotClass: "bg-emerald-500" },
  quoted: { label: "Quoted", barClass: "bg-amber-400", dotClass: "bg-amber-400" },
  contacted: { label: "Contacted", barClass: "bg-sky-500", dotClass: "bg-sky-500" },
  pending: { label: "Pending", barClass: "bg-surface-300", dotClass: "bg-surface-300" },
  lost: { label: "Lost", barClass: "bg-red-400", dotClass: "bg-red-400" },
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
