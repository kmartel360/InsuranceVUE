<template>
  <section class="im-panel flex flex-col overflow-hidden">
    <div class="im-panel-header">
      <div class="min-w-0">
        <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Book Breakdown
        </h3>
        <p class="m-0 text-xs text-surface-400">
          Active rewrite policies by line of business and insurer
        </p>
      </div>
      <RouterLink
        to="/rewrite-book-of-business"
        class="text-xs font-semibold text-surface-700 hover:text-surface-900 hover:underline no-underline shrink-0"
      >
        Book of Business &rarr;
      </RouterLink>
    </div>

    <div class="flex-1 min-h-0 overflow-y-auto p-4">
      <div v-if="loading && !breakdown" class="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Skeleton height="8rem" />
        <Skeleton height="8rem" />
      </div>

      <div v-else-if="breakdown" class="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <!-- By Line of Business -->
        <div class="space-y-2">
          <p class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Line of Business
          </p>
          <p v-if="breakdown.by_lob.length === 0" class="m-0 text-xs text-surface-400 py-2">
            No active policies recorded.
          </p>
          <div v-else class="space-y-2">
            <div v-for="row in breakdown.by_lob" :key="row.name" class="space-y-1">
              <div class="flex items-baseline justify-between gap-2 text-xs">
                <span class="font-medium text-surface-800 truncate">{{ row.name }}</span>
                <span class="shrink-0 text-surface-500 tabular-nums">
                  <strong class="text-surface-900">{{ row.policy_count }}</strong> &middot;
                  {{ fmtCompact(row.total_premium) }}
                </span>
              </div>
              <div class="h-1.5 w-full rounded-[2px] bg-surface-100 overflow-hidden">
                <div
                  class="h-full bg-navy-600"
                  :style="{ width: `${Math.max(4, (row.policy_count / maxLobCount) * 100)}%` }"
                />
              </div>
            </div>
          </div>
        </div>

        <!-- By Insurer -->
        <div class="space-y-2">
          <p class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Top Insurers
          </p>
          <p v-if="breakdown.by_insurer.length === 0" class="m-0 text-xs text-surface-400 py-2">
            No active insurers recorded.
          </p>
          <div v-else class="space-y-2">
            <div v-for="row in breakdown.by_insurer" :key="row.name" class="space-y-1">
              <div class="flex items-baseline justify-between gap-2 text-xs">
                <span class="font-medium text-surface-800 truncate">{{ row.name }}</span>
                <span class="shrink-0 text-surface-500 tabular-nums">
                  <strong class="text-surface-900">{{ row.policy_count }}</strong> &middot;
                  {{ fmtCompact(row.total_premium) }}
                </span>
              </div>
              <div class="h-1.5 w-full rounded-[2px] bg-surface-100 overflow-hidden">
                <div
                  class="h-full bg-navy-400"
                  :style="{ width: `${Math.max(4, (row.policy_count / maxInsurerCount) * 100)}%` }"
                />
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed } from "vue";
import Skeleton from "primevue/skeleton";
import type { DeskDashboardSummary } from "@/services/dashboardDeskApi";

const props = defineProps<{
  breakdown: DeskDashboardSummary["book_breakdown"] | null;
  loading: boolean;
}>();

const maxLobCount = computed(() =>
  Math.max(1, ...(props.breakdown?.by_lob.map((r) => r.policy_count) ?? [1])),
);
const maxInsurerCount = computed(() =>
  Math.max(1, ...(props.breakdown?.by_insurer.map((r) => r.policy_count) ?? [1])),
);

function fmtCompact(val: number): string {
  if (val >= 1_000_000) return `$${(val / 1_000_000).toFixed(1)}M`;
  if (val >= 1_000) return `$${(val / 1_000).toFixed(0)}K`;
  return `$${Math.round(val)}`;
}
</script>
