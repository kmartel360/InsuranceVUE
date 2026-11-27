<template>
  <section class="im-panel flex flex-col overflow-hidden">
    <div class="im-panel-header flex-wrap">
      <div class="flex items-center gap-2 min-w-0">
        <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Book Growth &amp; Policy Flow
        </h3>
        <span
          v-if="activeWindow"
          class="rounded-[2px] border px-1.5 py-0.5 text-[11px] font-semibold tabular-nums shrink-0"
          :class="
            activeWindow.net_premium_change >= 0
              ? 'border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-800/60 dark:bg-emerald-950/50 dark:text-emerald-300'
              : 'border-red-200 bg-red-50 text-red-600 dark:border-red-800/60 dark:bg-red-950/50 dark:text-red-300'
          "
        >
          {{ fmtSignedCompact(activeWindow.net_premium_change) }} net
        </span>
      </div>
      <div class="inline-flex rounded border border-surface-200 bg-surface-100 p-0.5 text-xs">
        <button
          v-for="opt in rangeOptions"
          :key="opt.value"
          type="button"
          :class="[
            'rounded-[2px] border-0 px-2 py-0.5 cursor-pointer transition-colors',
            range === opt.value
              ? 'bg-surface-0 font-semibold text-surface-900'
              : 'bg-transparent font-medium text-surface-500 hover:text-surface-900',
          ]"
          @click="range = opt.value"
        >
          {{ opt.label }}
        </button>
      </div>
    </div>

    <div
      class="flex-1 min-h-0 overflow-y-auto flex flex-col justify-between"
      :class="compact ? 'p-3 gap-2' : 'p-4 gap-3'"
    >
      <div v-if="loading && !growth" class="space-y-3">
        <Skeleton height="6rem" border-radius="2px" />
        <Skeleton height="2rem" border-radius="2px" />
      </div>

      <template v-else-if="activeWindow">
        <div class="im-kpi-strip flex-1 grid-cols-2">
          <div class="im-kpi-cell" :class="compact ? 'px-2.5! py-1.5!' : 'px-3! py-2.5!'">
            <div class="flex items-center justify-between gap-1">
              <span class="text-[10px] font-semibold uppercase tracking-wider text-surface-500">
                New Business (NBS)
              </span>
              <span class="h-1.5 w-1.5 rounded-none bg-emerald-600" />
            </div>
            <p
              class="m-0 mt-0.5 font-bold text-emerald-700 dark:text-emerald-400 tabular-nums"
              :class="compact ? 'text-sm' : 'text-base'"
            >
              {{ fmtSignedCompact(activeWindow.nbs_premium) }}
            </p>
            <p class="m-0 mt-0.5 text-[11px] text-surface-400 tabular-nums">
              {{ activeWindow.nbs_count }} {{ activeWindow.nbs_count === 1 ? "policy" : "policies" }} bound
            </p>
          </div>

          <div class="im-kpi-cell" :class="compact ? 'px-2.5! py-1.5!' : 'px-3! py-2.5!'">
            <div class="flex items-center justify-between gap-1">
              <span class="text-[10px] font-semibold uppercase tracking-wider text-surface-500">
                Cancellations (XLC)
              </span>
              <span class="h-1.5 w-1.5 rounded-none bg-red-600" />
            </div>
            <p
              class="m-0 mt-0.5 font-bold tabular-nums"
              :class="[
                compact ? 'text-sm' : 'text-base',
                activeWindow.xlc_count > 0 ? 'text-red-600 dark:text-red-400' : 'text-surface-900',
              ]"
            >
              {{ activeWindow.xlc_premium === 0 ? "$0" : fmtSignedCompact(activeWindow.xlc_premium) }}
            </p>
            <p class="m-0 mt-0.5 text-[11px] text-surface-400 tabular-nums">
              {{ activeWindow.xlc_count }} cancelled
            </p>
          </div>

          <div class="im-kpi-cell" :class="compact ? 'px-2.5! py-1.5!' : 'px-3! py-2.5!'">
            <div class="flex items-center justify-between gap-1">
              <span class="text-[10px] font-semibold uppercase tracking-wider text-surface-500">
                Renewals (RWL)
              </span>
              <span class="h-1.5 w-1.5 rounded-none bg-navy-700" />
            </div>
            <p
              class="m-0 mt-0.5 font-bold text-surface-900 tabular-nums"
              :class="compact ? 'text-sm' : 'text-base'"
            >
              {{ fmtCompact(activeWindow.rwl_premium) }}
            </p>
            <p class="m-0 mt-0.5 text-[11px] text-surface-400 tabular-nums">
              {{ activeWindow.rwl_count }} {{ activeWindow.rwl_count === 1 ? "term" : "terms" }} renewed
            </p>
          </div>

          <div class="im-kpi-cell" :class="compact ? 'px-2.5! py-1.5!' : 'px-3! py-2.5!'">
            <div class="flex items-center justify-between gap-1">
              <span class="text-[10px] font-semibold uppercase tracking-wider text-surface-500">
                Endorsements (PCH)
              </span>
              <span class="h-1.5 w-1.5 rounded-none bg-amber-500" />
            </div>
            <p
              class="m-0 mt-0.5 font-bold text-surface-900 tabular-nums"
              :class="compact ? 'text-sm' : 'text-base'"
            >
              {{ activeWindow.pch_premium === 0 ? "$0" : fmtSignedCompact(activeWindow.pch_premium) }}
            </p>
            <p class="m-0 mt-0.5 text-[11px] text-surface-400 tabular-nums">
              {{ activeWindow.pch_count }} {{ activeWindow.pch_count === 1 ? "change" : "changes" }}
            </p>
          </div>
        </div>

        <div
          class="flex items-center justify-between gap-2 rounded-[2px] border border-surface-200 bg-surface-50 text-xs"
          :class="compact ? 'px-2.5 py-1.5' : 'px-3 py-2'"
        >
          <span class="text-surface-600">Net policy &amp; premium movement ({{ activeRangeLabel }})</span>
          <span
            class="font-semibold tabular-nums shrink-0"
            :class="
              activeWindow.net_premium_change >= 0
                ? 'text-emerald-700 dark:text-emerald-400'
                : 'text-red-600 dark:text-red-400'
            "
          >
            {{ activeWindow.net_policy_change >= 0 ? "+" : "" }}{{ activeWindow.net_policy_change }}
            policies &middot; {{ fmtSignedCompact(activeWindow.net_premium_change) }}
          </span>
        </div>
      </template>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, ref } from "vue";
import Skeleton from "primevue/skeleton";
import type { DeskBookGrowth } from "@/services/dashboardDeskApi";

const props = defineProps<{
  growth: DeskBookGrowth | null;
  loading: boolean;
  compact?: boolean;
}>();

type RangeKey = "d30" | "d90" | "ytd";
const range = ref<RangeKey>("d30");
const rangeOptions: Array<{ value: RangeKey; label: string }> = [
  { value: "d30", label: "30d" },
  { value: "d90", label: "90d" },
  { value: "ytd", label: "YTD" },
];

const activeWindow = computed(() => props.growth?.[range.value] ?? null);
const activeRangeLabel = computed(
  () => rangeOptions.find((o) => o.value === range.value)?.label ?? "30d",
);

function fmtCompact(val: number): string {
  const abs = Math.abs(val);
  if (abs >= 1_000_000) return `$${(abs / 1_000_000).toFixed(2)}M`;
  if (abs >= 10_000) return `$${(abs / 1_000).toFixed(0)}K`;
  if (abs >= 1_000) return `$${(abs / 1_000).toFixed(1)}K`;
  return `$${Math.round(abs)}`;
}

function fmtSignedCompact(val: number): string {
  if (val === 0) return "$0";
  return `${val > 0 ? "+" : "-"}${fmtCompact(val)}`;
}
</script>
