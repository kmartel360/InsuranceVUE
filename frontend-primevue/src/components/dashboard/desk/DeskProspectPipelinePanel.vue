<template>
  <section class="im-panel flex flex-col overflow-hidden">
    <div class="im-panel-header">
      <div class="flex items-center gap-2 min-w-0">
        <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Prospects &amp; X-Date Pipeline
        </h3>
        <span
          v-if="pipeline"
          class="rounded-[2px] border border-surface-200 bg-surface-0 px-1.5 py-0.5 text-[11px] font-semibold tabular-nums text-surface-700 shrink-0"
        >
          {{ pipeline.total_active }} active
        </span>
      </div>
      <RouterLink
        to="/prospects"
        class="text-xs font-semibold text-surface-700 hover:text-surface-900 hover:underline no-underline shrink-0"
      >
        Prospects &rarr;
      </RouterLink>
    </div>

    <div class="flex-1 min-h-0 flex flex-col p-4 gap-3">
      <div v-if="loading && !pipeline" class="space-y-3">
        <Skeleton height="4rem" />
        <Skeleton height="4rem" />
      </div>

      <template v-else-if="pipeline">
        <!-- 3-Cell Stage Summary Strip -->
        <div class="shrink-0 im-kpi-strip grid-cols-3">
          <div class="im-kpi-cell px-3! py-2!">
            <p class="m-0 text-[10px] font-semibold uppercase tracking-wider text-surface-500">
              New / Contacted
            </p>
            <p class="m-0 mt-0.5 text-base font-bold text-surface-900 tabular-nums">
              {{ pipeline.new_contacted_count }}
            </p>
            <p class="m-0 text-[11px] text-surface-400 tabular-nums">
              {{ fmtCompact(pipeline.new_contacted_premium) }} est.
            </p>
          </div>
          <div class="im-kpi-cell px-3! py-2!">
            <p class="m-0 text-[10px] font-semibold uppercase tracking-wider text-surface-500">
              Quoted
            </p>
            <p class="m-0 mt-0.5 text-base font-bold text-surface-900 tabular-nums">
              {{ pipeline.quoted_count }}
            </p>
            <p class="m-0 text-[11px] text-surface-400 tabular-nums">
              {{ fmtCompact(pipeline.quoted_premium) }} est.
            </p>
          </div>
          <div class="im-kpi-cell px-3! py-2!">
            <p class="m-0 text-[10px] font-semibold uppercase tracking-wider text-surface-500">
              X-Dates (45d)
            </p>
            <p
              class="m-0 mt-0.5 text-base font-bold tabular-nums"
              :class="
                pipeline.x_dates_overdue_count > 0
                  ? 'text-red-600 dark:text-red-400'
                  : pipeline.x_dates_45d_count > 0
                    ? 'text-amber-800 dark:text-amber-400'
                    : 'text-surface-900'
              "
            >
              {{ pipeline.x_dates_45d_count }}
            </p>
            <p class="m-0 text-[11px] text-surface-400 tabular-nums">
              {{
                pipeline.x_dates_overdue_count > 0
                  ? `${pipeline.x_dates_overdue_count} overdue`
                  : "On track"
              }}
            </p>
          </div>
        </div>

        <!-- Upcoming X-Dates List -->
        <div class="flex-1 min-h-0 flex flex-col">
          <p class="shrink-0 m-0 mb-2 text-[10px] font-semibold uppercase tracking-wider text-surface-400">
            Next X-Dates Coming Up
          </p>
          <div
            v-if="pipeline.upcoming_x_dates.length === 0"
            class="flex-1 flex items-center justify-center py-3 text-center text-xs text-surface-500"
          >
            No prospect X-dates due within 45 days.
          </div>
          <div v-else class="flex-1 min-h-0 overflow-y-auto divide-y divide-surface-100">
            <div
              v-for="x in pipeline.upcoming_x_dates"
              :key="x.quote_id"
              class="flex items-center justify-between gap-2 py-2 first:pt-0 last:pb-0"
            >
              <div class="min-w-0 flex-1">
                <RouterLink
                  :to="`/accounts/${x.customer_code}`"
                  class="text-sm font-semibold text-surface-900 hover:text-primary hover:underline truncate block no-underline"
                >
                  {{ x.client_name }}
                </RouterLink>
                <p class="m-0 text-xs text-surface-500 truncate tabular-nums">
                  {{ x.line_of_business || "Quote" }}
                  <span v-if="x.insurance_company"> &middot; {{ x.insurance_company }}</span>
                  <span v-if="x.premium != null"> &middot; {{ fmtCurrency(x.premium) }} est.</span>
                </p>
              </div>
              <span
                class="shrink-0 rounded-[2px] border px-1.5 py-0.5 text-[11px] font-semibold tabular-nums"
                :class="
                  x.overdue
                    ? 'border-red-200 bg-red-50 text-red-600 dark:border-red-800/60 dark:bg-red-950/50 dark:text-red-300'
                    : x.days_remaining <= 14
                      ? 'border-amber-200 bg-amber-50 text-amber-800 dark:border-amber-800/60 dark:bg-amber-950/50 dark:text-amber-300'
                      : 'border-surface-200 bg-surface-50 text-surface-600'
                "
              >
                {{
                  x.overdue
                    ? `${Math.abs(x.days_remaining)}d overdue`
                    : x.days_remaining === 0
                      ? "Today"
                      : `In ${x.days_remaining}d`
                }}
              </span>
            </div>
          </div>
        </div>
      </template>
    </div>
  </section>
</template>

<script setup lang="ts">
import Skeleton from "primevue/skeleton";
import type { DeskProspectPipeline } from "@/services/dashboardDeskApi";

defineProps<{
  pipeline: DeskProspectPipeline | null;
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
  if (val >= 10_000) return `$${(val / 1_000).toFixed(0)}K`;
  if (val >= 1_000) return `$${(val / 1_000).toFixed(1)}K`;
  return fmtCurrency(val);
}
</script>
