<template>
  <section class="im-panel flex flex-col overflow-hidden">
    <div class="im-panel-header">
      <div class="min-w-0">
        <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Commission &amp; Statement Watch
        </h3>
        <p v-if="!compact" class="m-0 text-xs text-surface-400">
          Reconciliation status for the last 3 prior statement months
        </p>
      </div>
      <RouterLink
        to="/rewrite-earnings"
        class="text-xs font-semibold text-surface-700 hover:text-surface-900 hover:underline no-underline shrink-0"
      >
        Earnings &rarr;
      </RouterLink>
    </div>

    <div class="flex-1 min-h-0 overflow-y-auto flex flex-col" :class="compact ? 'p-2.5' : 'p-4'">
      <div v-if="loading && !watchData" class="space-y-2.5">
        <Skeleton v-for="n in 3" :key="n" height="3rem" border-radius="2px" />
      </div>

      <div
        v-else-if="!watchData || watchData.months.every((m) => m.total_count === 0)"
        class="flex-1 flex items-center justify-center py-6 text-center text-xs text-surface-500"
      >
        No confirmed prior-month statement transactions to reconcile.
      </div>

      <div
        v-else
        class="flex-1 flex flex-col justify-between"
        :class="compact ? 'gap-1.5' : 'gap-2.5'"
      >
        <RouterLink
          v-for="m in watchData.months"
          :key="m.statement_month"
          :to="`/rewrite-earnings/${m.payment_month}`"
          class="block rounded-[2px] border border-surface-200 no-underline transition-colors hover:border-surface-300 hover:bg-surface-50"
          :class="compact ? 'px-2.5 py-1.5' : 'px-3 py-2.5'"
        >
          <div class="flex items-baseline justify-between gap-2">
            <div class="min-w-0">
              <span
                class="font-semibold text-surface-900"
                :class="compact ? 'text-xs' : 'text-sm'"
                >{{ m.payment_label }} pay</span
              >
              <span class="text-xs text-surface-400 ml-1.5">({{ m.statement_label }} stmt)</span>
            </div>
            <span
              v-if="m.unreconciled_count > 0"
              class="text-xs font-semibold text-amber-800 dark:text-amber-400 tabular-nums shrink-0"
            >
              {{ fmtCurrency(m.unreconciled_commission) }} unreconciled
            </span>
            <span
              v-else-if="m.total_count > 0"
              class="inline-flex items-center gap-1.5 text-xs font-semibold text-emerald-700 dark:text-emerald-400 shrink-0"
            >
              <span class="h-1.5 w-1.5 rounded-none bg-emerald-600" /> Reconciled
            </span>
            <span v-else class="text-xs text-surface-400 shrink-0">No entries</span>
          </div>

          <div
            v-if="m.total_count > 0"
            :class="compact ? 'mt-1 space-y-0.5' : 'mt-2 space-y-1'"
          >
            <div class="h-1.5 w-full overflow-hidden rounded-[2px] bg-surface-100">
              <div
                class="h-full transition-all"
                :class="m.unreconciled_count === 0 ? 'bg-emerald-600' : 'bg-amber-500'"
                :style="{ width: `${Math.round((m.reconciled_count / m.total_count) * 100)}%` }"
              />
            </div>
            <div class="flex items-center justify-between text-[11px] text-surface-500 tabular-nums">
              <span>{{ m.reconciled_count }} of {{ m.total_count }} checked off</span>
              <span>{{ fmtCurrency(m.total_commission) }} total</span>
            </div>
          </div>
        </RouterLink>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import Skeleton from "primevue/skeleton";
import type { DeskCommissionWatch } from "@/services/dashboardDeskApi";

defineProps<{
  watchData: DeskCommissionWatch | null;
  loading: boolean;
  compact?: boolean;
}>();

function fmtCurrency(val: number): string {
  return new Intl.NumberFormat("en-CA", {
    style: "currency",
    currency: "CAD",
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  }).format(val);
}
</script>
