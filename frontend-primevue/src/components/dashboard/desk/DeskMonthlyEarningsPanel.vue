<template>
  <section class="im-panel flex flex-col overflow-hidden">
    <div class="im-panel-header">
      <div class="flex items-center gap-2 min-w-0">
        <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Monthly Earnings
        </h3>
        <span class="text-xs text-surface-400 truncate">&middot; {{ monthLabel }} statement</span>
      </div>
      <RouterLink
        to="/rewrite-earnings"
        class="text-xs font-semibold text-surface-700 hover:text-surface-900 hover:underline no-underline shrink-0"
      >
        Earnings &rarr;
      </RouterLink>
    </div>

    <div class="flex-1 min-h-0 overflow-y-auto p-4 flex flex-col justify-between gap-3">
      <div v-if="loading && !currentMonth" class="space-y-3">
        <Skeleton height="3.25rem" />
        <Skeleton height="3rem" />
      </div>

      <template v-else-if="currentMonth">
        <div class="space-y-3.5">
          <!-- Current Statement Month Headline -->
          <div class="flex items-baseline justify-between gap-3">
            <div>
              <p class="m-0 text-2xl font-bold tracking-tight text-surface-900 tabular-nums">
                {{ fmtCurrency(currentMonth.adjusted_commission) }}
              </p>
              <p class="m-0 mt-0.5 text-xs text-surface-500 tabular-nums">
                {{ fmtCurrency(currentMonth.total_premium) }} total premium
              </p>
            </div>
            <span
              v-if="currentMonth.adjustment !== 0"
              class="rounded-[2px] border border-amber-200 bg-amber-50 px-1.5 py-0.5 text-[11px] font-semibold tabular-nums text-amber-800 dark:border-amber-800/60 dark:bg-amber-950/50 dark:text-amber-300 shrink-0"
            >
              {{ fmtSignedCurrency(currentMonth.adjustment) }} adj.
            </span>
          </div>

          <!-- Current Month New Business vs Renewals hairline breakdown -->
          <div class="im-kpi-strip grid-cols-2">
            <div class="im-kpi-cell px-3! py-2.5!">
              <p class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
                New Business
              </p>
              <p class="m-0 mt-0.5 text-sm font-bold text-surface-900 tabular-nums">
                {{ fmtCurrency(currentMonth.new_business_commission) }}
              </p>
              <p class="m-0 text-[11px] text-surface-400 tabular-nums">
                {{ fmtCurrency(currentMonth.new_business_premium) }} prem
              </p>
            </div>
            <div class="im-kpi-cell px-3! py-2.5!">
              <p class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
                Renewals
              </p>
              <p class="m-0 mt-0.5 text-sm font-bold text-surface-900 tabular-nums">
                {{ fmtCurrency(currentMonth.renewal_commission) }}
              </p>
              <p class="m-0 text-[11px] text-surface-400 tabular-nums">
                {{ fmtCurrency(currentMonth.renewal_premium) }} prem
              </p>
            </div>
          </div>
        </div>

        <div class="space-y-2">
          <!-- Next expected payment estimate -->
          <div
            v-if="ytd"
            class="flex items-center justify-between gap-2 rounded-[2px] border border-surface-200 bg-surface-50 px-3 py-2 text-xs"
          >
            <span class="text-surface-600">Est. {{ ytd.next_payment_label }} payment</span>
            <span class="font-semibold text-surface-900 tabular-nums">
              {{ fmtCurrency(ytd.next_payment_commission) }}
            </span>
          </div>

          <!-- Unreconciled prior statement callout -->
          <RouterLink
            v-if="
              commissionWatch &&
              commissionWatch.latest_unreconciled_count > 0 &&
              commissionWatch.latest_payment_month
            "
            :to="`/rewrite-earnings/${commissionWatch.latest_payment_month}`"
            class="im-alert-bar no-underline hover:opacity-95 transition-opacity"
          >
            <span>
              {{ commissionWatch.latest_payment_label }} pay:
              <strong>{{ commissionWatch.latest_unreconciled_count }}</strong> unreconciled
            </span>
            <span class="font-semibold tabular-nums shrink-0">
              {{ fmtCurrency(commissionWatch.latest_unreconciled_commission) }} &rarr;
            </span>
          </RouterLink>
        </div>
      </template>
    </div>
  </section>
</template>

<script setup lang="ts">
import Skeleton from "primevue/skeleton";
import type {
  DeskCommissionWatch,
  DeskCurrentMonthEarnings,
  DeskYtdEarnings,
} from "@/services/dashboardDeskApi";

defineProps<{
  currentMonth: DeskCurrentMonthEarnings | null;
  ytd?: DeskYtdEarnings | null;
  commissionWatch?: DeskCommissionWatch | null;
  monthLabel: string;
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

function fmtSignedCurrency(val: number): string {
  const formatted = fmtCurrency(Math.abs(val));
  return val < 0 ? `-${formatted}` : `+${formatted}`;
}
</script>
