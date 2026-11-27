<template>
  <section class="im-panel flex flex-col overflow-hidden">
    <div class="im-panel-header flex-wrap">
      <div class="flex items-center gap-2 min-w-0">
        <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Top Keystone Accounts
        </h3>
        <span class="text-xs text-surface-400 truncate">&middot; By in-force premium</span>
      </div>
      <div class="inline-flex rounded border border-surface-200 bg-surface-100 p-0.5 text-xs">
        <button
          v-for="opt in segmentOptions"
          :key="opt.value"
          type="button"
          :class="[
            'rounded-[2px] border-0 px-2 py-0.5 cursor-pointer transition-colors',
            segment === opt.value
              ? 'bg-surface-0 font-semibold text-surface-900'
              : 'bg-transparent font-medium text-surface-500 hover:text-surface-900',
          ]"
          @click="segment = opt.value"
        >
          {{ opt.label }}
        </button>
      </div>
    </div>

    <div class="flex-1 min-h-0 overflow-y-auto p-4 flex flex-col">
      <div v-if="loading && !accounts" class="space-y-2">
        <Skeleton v-for="n in 4" :key="n" height="2.4rem" />
      </div>

      <div
        v-else-if="rows.length === 0"
        class="flex-1 flex items-center justify-center py-6 text-center text-xs text-surface-500"
      >
        No active {{ segment === "all" ? "" : `${segment} ` }}accounts with in-force policies.
      </div>

      <div v-else class="divide-y divide-surface-100">
        <div
          v-for="acct in rows"
          :key="acct.customer_code"
          class="flex items-center justify-between gap-2 py-2 first:pt-0 last:pb-0"
        >
          <div class="min-w-0 flex-1">
            <div class="flex items-center gap-1.5 min-w-0">
              <RouterLink
                :to="`/accounts/${acct.customer_code}`"
                class="text-sm font-semibold text-surface-900 hover:text-primary hover:underline truncate no-underline"
              >
                {{ acct.client_name }}
              </RouterLink>
              <span
                class="shrink-0 rounded-[2px] border border-surface-200 bg-surface-50 px-1.5 py-0.5 text-[10px] font-semibold text-surface-600"
              >
                {{ acct.segment === "commercial" ? "Commercial" : "Personal" }}
              </span>
            </div>
            <p class="m-0 text-xs text-surface-500 tabular-nums">
              {{ acct.policy_count }} {{ acct.policy_count === 1 ? "active policy" : "active policies" }}
            </p>
          </div>
          <div class="text-right shrink-0">
            <p class="m-0 text-xs font-bold text-surface-900 tabular-nums">
              {{ fmtCurrency(acct.total_premium) }}
            </p>
            <p
              class="m-0 text-[11px] tabular-nums"
              :class="
                acct.days_to_renewal <= 45
                  ? 'text-amber-800 dark:text-amber-400 font-semibold'
                  : 'text-surface-400'
              "
            >
              Renews {{ acct.days_to_renewal }}d
            </p>
          </div>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, ref } from "vue";
import Skeleton from "primevue/skeleton";
import type { DeskTopAccounts } from "@/services/dashboardDeskApi";

const props = defineProps<{
  accounts: DeskTopAccounts | null;
  loading: boolean;
}>();

type SegmentFilter = "all" | "personal" | "commercial";
const segment = ref<SegmentFilter>("all");
const segmentOptions: Array<{ value: SegmentFilter; label: string }> = [
  { value: "all", label: "All" },
  { value: "personal", label: "Personal" },
  { value: "commercial", label: "Commercial" },
];

const rows = computed(() => {
  if (!props.accounts) return [];
  return props.accounts[segment.value] ?? [];
});

function fmtCurrency(val: number): string {
  return new Intl.NumberFormat("en-CA", {
    style: "currency",
    currency: "CAD",
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  }).format(val);
}
</script>
