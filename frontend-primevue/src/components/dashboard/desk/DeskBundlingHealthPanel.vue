<template>
  <section class="im-panel flex flex-col overflow-hidden">
    <div class="im-panel-header">
      <div class="flex items-center gap-2 min-w-0">
        <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Personal Bundling Health
        </h3>
        <span
          v-if="health && health.total_personal_clients > 0"
          class="rounded-[2px] border border-emerald-200 bg-emerald-50 px-1.5 py-0.5 text-[11px] font-semibold tabular-nums text-emerald-700 dark:border-emerald-800/60 dark:bg-emerald-950/50 dark:text-emerald-300 shrink-0"
        >
          {{ health.bundled_pct }}% bundled
        </span>
      </div>
      <RouterLink
        to="/rewrite-book-of-business"
        class="text-xs font-semibold text-surface-700 hover:text-surface-900 hover:underline no-underline shrink-0"
      >
        Book &rarr;
      </RouterLink>
    </div>

    <div
      class="flex-1 min-h-0 overflow-y-auto flex flex-col justify-between"
      :class="compact ? 'p-3.5 gap-2.5' : 'p-4 gap-3.5'"
    >
      <div v-if="loading && !health" class="space-y-3">
        <Skeleton height="2.75rem" />
        <Skeleton height="2rem" />
      </div>

      <div
        v-else-if="!health || health.total_personal_clients === 0"
        class="flex-1 flex items-center justify-center py-6 text-center text-xs text-surface-500"
      >
        No active personal lines households recorded yet.
      </div>

      <template v-else>
        <div class="flex items-baseline justify-between gap-3">
          <div>
            <p class="m-0 text-xl font-bold tracking-tight text-surface-900 tabular-nums">
              {{ health.bundled_count }}
              <span class="text-xs font-medium text-surface-500">
                of {{ health.total_personal_clients }} personal clients
              </span>
            </p>
            <p class="m-0 mt-0.5 text-xs text-surface-500">
              Hold both Personal Auto &amp; Home policies
            </p>
          </div>
          <div class="text-right shrink-0">
            <p class="m-0 text-sm font-bold text-surface-900 tabular-nums">
              {{ health.policies_per_household.toFixed(2) }}&times;
            </p>
            <p class="m-0 text-[11px] text-surface-400">pol / household</p>
          </div>
        </div>

        <!-- 3-Segment Hairline Mix Bar -->
        <div class="space-y-1.5">
          <div class="flex h-2 w-full overflow-hidden rounded-[2px] bg-surface-100">
            <div
              v-if="bundledPct > 0"
              class="h-full bg-emerald-600 transition-all"
              :style="{ width: `${bundledPct}%` }"
              :title="`Bundled: ${health.bundled_count}`"
            />
            <div
              v-if="autoOnlyPct > 0"
              class="h-full bg-navy-700 transition-all"
              :style="{ width: `${autoOnlyPct}%` }"
              :title="`Auto-only: ${health.auto_only_count}`"
            />
            <div
              v-if="homeOnlyPct > 0"
              class="h-full bg-amber-500 transition-all"
              :style="{ width: `${homeOnlyPct}%` }"
              :title="`Home-only: ${health.home_only_count}`"
            />
            <div
              v-if="otherPct > 0"
              class="h-full bg-surface-300 transition-all"
              :style="{ width: `${otherPct}%` }"
              :title="`Other personal: ${health.other_count}`"
            />
          </div>

          <div class="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs">
            <span class="inline-flex items-center gap-1.5 text-surface-600 tabular-nums">
              <span class="h-1.5 w-1.5 rounded-none bg-emerald-600" />
              Bundled <strong class="text-surface-900">{{ health.bundled_count }}</strong>
            </span>
            <span class="inline-flex items-center gap-1.5 text-surface-600 tabular-nums">
              <span class="h-1.5 w-1.5 rounded-none bg-navy-700" />
              Auto-only <strong class="text-surface-900">{{ health.auto_only_count }}</strong>
            </span>
            <span class="inline-flex items-center gap-1.5 text-surface-600 tabular-nums">
              <span class="h-1.5 w-1.5 rounded-none bg-amber-500" />
              Home-only <strong class="text-surface-900">{{ health.home_only_count }}</strong>
            </span>
          </div>
        </div>

        <div
          class="flex items-center justify-between gap-2 rounded-[2px] border border-surface-200 bg-surface-50 px-3 py-2 text-xs"
        >
          <span class="text-surface-600 tabular-nums">
            {{ health.mono_line_count }} mono-line personal
            {{ health.mono_line_count === 1 ? "household" : "households" }}
          </span>
          <span
            v-if="health.est_cross_sell_premium > 0"
            class="font-semibold text-emerald-700 dark:text-emerald-400 tabular-nums shrink-0"
          >
            ~{{ fmtCompact(health.est_cross_sell_premium) }} est. cross-sell
          </span>
          <span v-else class="font-semibold text-emerald-700 dark:text-emerald-400 shrink-0">
            All bundled
          </span>
        </div>
      </template>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed } from "vue";
import Skeleton from "primevue/skeleton";
import type { DeskBundlingHealth } from "@/services/dashboardDeskApi";

const props = defineProps<{
  health: DeskBundlingHealth | null;
  loading: boolean;
  compact?: boolean;
}>();

const denom = computed(() => Math.max(1, props.health?.total_personal_clients ?? 0));
const bundledPct = computed(() => ((props.health?.bundled_count ?? 0) / denom.value) * 100);
const autoOnlyPct = computed(() => ((props.health?.auto_only_count ?? 0) / denom.value) * 100);
const homeOnlyPct = computed(() => ((props.health?.home_only_count ?? 0) / denom.value) * 100);
const otherPct = computed(() => ((props.health?.other_count ?? 0) / denom.value) * 100);

function fmtCompact(val: number): string {
  if (val >= 1_000_000) return `$${(val / 1_000_000).toFixed(2)}M`;
  if (val >= 10_000) return `$${(val / 1_000).toFixed(0)}K`;
  if (val >= 1_000) return `$${(val / 1_000).toFixed(1)}K`;
  return `$${Math.round(val)}`;
}
</script>
