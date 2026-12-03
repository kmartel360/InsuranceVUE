<template>
  <section class="im-panel flex flex-col overflow-hidden">
    <div class="im-panel-header">
      <div class="flex items-center gap-2 min-w-0">
        <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          4-Month Renewal Wave
        </h3>
        <span class="text-xs text-surface-400 truncate">&middot; Expiring workload</span>
      </div>
      <RouterLink
        to="/rewrite-renewals"
        class="text-xs font-semibold text-surface-700 hover:text-surface-900 hover:underline no-underline shrink-0"
      >
        Renewals &rarr;
      </RouterLink>
    </div>

    <div
      class="flex-1 min-h-0 overflow-y-auto flex flex-col justify-between"
      :class="compact ? 'p-3 gap-2' : 'p-4 gap-3'"
    >
      <div v-if="loading && !wave" class="space-y-2.5">
        <Skeleton v-for="n in 4" :key="n" height="2rem" border-radius="2px" />
      </div>

      <div
        v-else-if="!wave || wave.total_count === 0"
        class="flex-1 flex items-center justify-center py-6 text-center text-xs text-surface-500"
      >
        No renewals scheduled across the next 4 months.
      </div>

      <template v-else>
        <div class="flex-1 flex flex-col justify-between" :class="compact ? 'gap-1.5' : 'gap-2.5'">
          <RouterLink
            v-for="m in wave.months"
            :key="m.month"
            :to="`/rewrite-renewals?month=${m.month}`"
            class="block no-underline group"
            :class="compact ? 'space-y-0.5' : 'space-y-1'"
          >
            <div class="flex items-baseline justify-between gap-2 text-xs">
              <div class="flex items-center gap-1.5">
                <span class="font-semibold text-surface-900 group-hover:underline">
                  {{ m.label }}
                </span>
                <span
                  v-if="m.is_peak"
                  class="rounded-[2px] border border-amber-200 bg-amber-50 px-1.5 py-0.5 text-[10px] font-semibold text-amber-800 dark:border-amber-800/60 dark:bg-amber-950/50 dark:text-amber-300"
                >
                  Peak
                </span>
              </div>
              <span class="tabular-nums text-surface-500">
                <strong class="text-surface-900">{{ m.count }} pol</strong>
                &middot; {{ fmtCompact(m.total_premium) }} prem &middot;
                {{ fmtCompact(m.at_risk_commission) }} comm
              </span>
            </div>
            <div class="h-1.5 w-full overflow-hidden rounded-[2px] bg-surface-100">
              <div
                class="h-full transition-all"
                :class="m.is_peak ? 'bg-amber-500' : 'bg-navy-700'"
                :style="{ width: `${m.count > 0 ? Math.max(4, (m.count / maxCount) * 100) : 0}%` }"
              />
            </div>
          </RouterLink>
        </div>

        <div
          class="flex flex-wrap items-center justify-between gap-2 rounded-[2px] border border-surface-200 bg-surface-50 text-xs"
          :class="compact ? 'px-2.5 py-1.5' : 'px-3 py-2'"
        >
          <span class="text-surface-600">4-month expiring total</span>
          <span class="font-semibold text-surface-900 tabular-nums">
            {{ wave.total_count }} policies &middot; {{ fmtCompact(wave.total_premium) }} prem
            &middot; {{ fmtCompact(wave.total_commission) }} comm
          </span>
        </div>
      </template>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed } from "vue";
import Skeleton from "primevue/skeleton";
import type { DeskRenewalWave } from "@/services/dashboardDeskApi";

const props = defineProps<{
  wave: DeskRenewalWave | null;
  loading: boolean;
  compact?: boolean;
}>();

const maxCount = computed(() =>
  Math.max(1, ...(props.wave?.months.map((m) => m.count) ?? [1])),
);

function fmtCompact(val: number): string {
  const sign = val < 0 ? "-" : "";
  const abs = Math.abs(val);
  if (abs >= 1_000_000) return `${sign}$${(abs / 1_000_000).toFixed(2)}M`;
  if (abs >= 10_000) return `${sign}$${(abs / 1_000).toFixed(0)}K`;
  if (abs >= 1_000) return `${sign}$${(abs / 1_000).toFixed(1)}K`;
  return `${sign}$${Math.round(abs)}`;
}
</script>
