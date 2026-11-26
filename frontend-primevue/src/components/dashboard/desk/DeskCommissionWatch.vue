<template>
  <section class="rounded-xl border border-surface-200 bg-surface-0 p-4 space-y-3">
    <div class="flex items-center justify-between gap-2">
      <div>
        <h3 class="m-0 text-sm font-semibold uppercase tracking-wider text-surface-700">
          Commission &amp; Statement Watch
        </h3>
        <p class="m-0 text-xs text-surface-400">
          Reconciliation status for the last 3 prior statement months
        </p>
      </div>
      <RouterLink to="/rewrite-earnings" class="text-xs font-medium text-primary hover:underline">
        Earnings →
      </RouterLink>
    </div>

    <div v-if="loading && !watchData" class="space-y-2.5">
      <Skeleton v-for="n in 3" :key="n" height="3rem" />
    </div>

    <div
      v-else-if="!watchData || watchData.months.every((m) => m.total_count === 0)"
      class="py-6 text-center text-xs text-surface-500"
    >
      No confirmed prior-month statement transactions to reconcile.
    </div>

    <div v-else class="space-y-2.5">
      <RouterLink
        v-for="m in watchData.months"
        :key="m.statement_month"
        :to="`/rewrite-earnings/${m.payment_month}`"
        class="block rounded-lg border border-surface-200 px-3 py-2.5 transition-colors hover:border-surface-300 hover:bg-surface-50/70"
      >
        <div class="flex items-baseline justify-between gap-2">
          <div class="min-w-0">
            <span class="text-sm font-semibold text-surface-900">{{ m.payment_label }} pay</span>
            <span class="text-xs text-surface-400 ml-1.5">({{ m.statement_label }} stmt)</span>
          </div>
          <span
            v-if="m.unreconciled_count > 0"
            class="text-xs font-semibold text-amber-700 tabular-nums shrink-0"
          >
            {{ fmtCurrency(m.unreconciled_commission) }} unreconciled
          </span>
          <span
            v-else-if="m.total_count > 0"
            class="inline-flex items-center gap-1 text-xs font-semibold text-emerald-600 shrink-0"
          >
            <i class="pi pi-check-circle text-[11px]" /> Reconciled
          </span>
          <span v-else class="text-xs text-surface-400 shrink-0">No entries</span>
        </div>

        <div v-if="m.total_count > 0" class="mt-2 space-y-1">
          <div class="h-1.5 w-full overflow-hidden rounded-full bg-surface-100">
            <div
              class="h-full rounded-full transition-all"
              :class="m.unreconciled_count === 0 ? 'bg-emerald-500' : 'bg-amber-400'"
              :style="{ width: `${Math.round((m.reconciled_count / m.total_count) * 100)}%` }"
            />
          </div>
          <div class="flex items-center justify-between text-[11px] text-surface-500">
            <span>{{ m.reconciled_count }} of {{ m.total_count }} checked off</span>
            <span class="tabular-nums">{{ fmtCurrency(m.total_commission) }} total</span>
          </div>
        </div>
      </RouterLink>
    </div>
  </section>
</template>

<script setup lang="ts">
import Skeleton from "primevue/skeleton";
import type { DeskCommissionWatch } from "@/services/dashboardDeskApi";

defineProps<{
  watchData: DeskCommissionWatch | null;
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
</script>
