<template>
  <section class="im-panel flex flex-col overflow-hidden">
    <div class="im-panel-header">
      <div class="min-w-0">
        <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Personal Lines Cross-Sell Opportunities
        </h3>
        <p class="m-0 text-xs text-surface-400">
          Personal mono-line Auto/Home clients prioritized by upcoming renewal
        </p>
      </div>
      <span
        v-if="crossSell && crossSell.total_count > 0"
        class="rounded-[2px] border border-surface-200 bg-surface-0 px-1.5 py-0.5 text-[11px] font-semibold tabular-nums text-surface-700 shrink-0"
      >
        {{ crossSell.total_count }} clients
      </span>
    </div>

    <div class="flex-1 min-h-0 overflow-y-auto p-4 flex flex-col">
      <div v-if="loading && !crossSell" class="space-y-2">
        <Skeleton v-for="n in 4" :key="n" height="2.4rem" />
      </div>

      <div
        v-else-if="!crossSell || crossSell.items.length === 0"
        class="flex-1 flex items-center justify-center py-6 text-center text-xs text-surface-500"
      >
        No personal mono-line Auto or Home cross-sell opportunities found.
      </div>

      <div v-else class="divide-y divide-surface-100">
        <div
          v-for="c in crossSell.items"
          :key="c.customer_code"
          class="flex items-center justify-between gap-2 py-2 first:pt-0 last:pb-0"
        >
          <div class="min-w-0 flex-1">
            <div class="flex items-center gap-1.5">
              <RouterLink
                :to="`/accounts/${c.customer_code}?tab=policies`"
                class="text-sm font-semibold text-surface-900 hover:text-primary hover:underline truncate no-underline"
              >
                {{ c.client_name }}
              </RouterLink>
              <Tag
                :value="`Pitch ${c.missing_line}`"
                severity="info"
                class="text-[10px]! py-0! shrink-0"
              />
            </div>
            <p class="m-0 text-xs text-surface-500 truncate tabular-nums">
              Holds {{ c.has_line }} ({{ c.policy_count }}
              {{ c.policy_count === 1 ? "policy" : "policies" }}) &middot;
              {{ fmtCurrency(c.total_premium) }}
            </p>
          </div>
          <div class="text-right shrink-0">
            <p
              class="m-0 text-xs font-medium tabular-nums"
              :class="
                c.days_to_renewal <= 45
                  ? 'text-amber-800 dark:text-amber-400 font-semibold'
                  : 'text-surface-600'
              "
            >
              Renews in {{ c.days_to_renewal }}d
            </p>
            <p class="m-0 text-[11px] text-surface-400 tabular-nums">
              {{ fmtDate(c.next_expiry_date) }}
            </p>
          </div>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import Skeleton from "primevue/skeleton";
import Tag from "primevue/tag";
import type { DeskCrossSell } from "@/services/dashboardDeskApi";
import { fmtDate } from "@/utils/datetime";

defineProps<{
  crossSell: DeskCrossSell | null;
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
