<template>
  <section class="im-panel flex flex-col overflow-hidden">
    <div class="im-panel-header">
      <div class="flex items-center gap-2 min-w-0">
        <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Book Hygiene &amp; Servicing
        </h3>
        <span
          v-if="hygiene"
          class="rounded-[2px] border px-1.5 py-0.5 text-[11px] font-semibold tabular-nums shrink-0"
          :class="
            hygiene.categories_needing_review > 0
              ? 'border-amber-200 bg-amber-50 text-amber-800 dark:border-amber-800/60 dark:bg-amber-950/50 dark:text-amber-300'
              : 'border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-800/60 dark:bg-emerald-950/50 dark:text-emerald-300'
          "
        >
          {{
            hygiene.categories_needing_review > 0
              ? `${hygiene.categories_needing_review} ${hygiene.categories_needing_review === 1 ? "area" : "areas"} to review`
              : "All clean"
          }}
        </span>
      </div>
      <RouterLink
        to="/activities?view=queue"
        class="text-xs font-semibold text-surface-700 hover:text-surface-900 hover:underline no-underline shrink-0"
      >
        Work Queue &rarr;
      </RouterLink>
    </div>

    <div class="flex-1 min-h-0 overflow-y-auto flex flex-col" :class="compact ? 'p-3' : 'p-4'">
      <div v-if="loading && !hygiene" class="space-y-2">
        <Skeleton v-for="n in 4" :key="n" height="2.4rem" border-radius="2px" />
      </div>

      <div v-else-if="hygiene" class="flex-1 flex flex-col justify-between divide-y divide-surface-100">
        <RouterLink
          v-for="row in rows"
          :key="row.label"
          :to="row.to"
          class="flex items-center justify-between gap-3 first:pt-0 last:pb-0 no-underline group"
          :class="compact ? 'py-1.5' : 'py-2.5'"
        >
          <div class="flex items-start gap-2.5 min-w-0">
            <span class="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-none" :class="row.dotClass" />
            <div class="min-w-0">
              <p class="m-0 text-xs font-semibold text-surface-900 group-hover:underline truncate">
                {{ row.label }}
              </p>
              <p v-if="!compact" class="m-0 mt-0.5 text-[11px] text-surface-500 truncate">
                {{ row.desc }}
              </p>
            </div>
          </div>
          <span
            class="shrink-0 rounded-[2px] border px-1.5 py-0.5 text-[11px] font-semibold tabular-nums"
            :class="row.badgeClass"
          >
            {{ row.count > 0 ? `${row.count} →` : "0 ✓" }}
          </span>
        </RouterLink>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed } from "vue";
import Skeleton from "primevue/skeleton";
import type { DeskBookHygiene } from "@/services/dashboardDeskApi";

const props = defineProps<{
  hygiene: DeskBookHygiene | null;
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

const rows = computed(() => {
  const h = props.hygiene;
  if (!h) return [];

  const okBadge =
    "border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-800/60 dark:bg-emerald-950/50 dark:text-emerald-300";
  const warnBadge =
    "border-amber-200 bg-amber-50 text-amber-800 dark:border-amber-800/60 dark:bg-amber-950/50 dark:text-amber-300";
  const dangerBadge =
    "border-red-200 bg-red-50 text-red-600 dark:border-red-800/60 dark:bg-red-950/50 dark:text-red-300";

  return [
    {
      label: "Pending financials > 14 days",
      desc: "Policies or endorsements missing confirmed statement month",
      count: h.pending_financials_14d,
      dotClass: h.pending_financials_14d > 0 ? "bg-red-600" : "bg-emerald-600",
      badgeClass: h.pending_financials_14d > 0 ? dangerBadge : okBadge,
      to: "/activities?view=queue&kind=pending_financial",
    },
    {
      label: "Unreconciled prior statement entries",
      desc:
        h.unreconciled_prior_count > 0 && h.latest_payment_label
          ? `${h.latest_payment_label} pay (${fmtCurrency(h.unreconciled_prior_commission)} pending check-off)`
          : "Latest statement month fully reconciled",
      count: h.unreconciled_prior_count,
      dotClass: h.unreconciled_prior_count > 0 ? "bg-amber-500" : "bg-emerald-600",
      badgeClass: h.unreconciled_prior_count > 0 ? warnBadge : okBadge,
      to: h.latest_payment_month
        ? `/rewrite-earnings/${h.latest_payment_month}`
        : "/rewrite-earnings",
    },
    {
      label: 'Renewals < 30d still "Pending"',
      desc: "Expiring terms with no client outreach logged yet",
      count: h.uncontacted_renewals_30d,
      dotClass: h.uncontacted_renewals_30d > 0 ? "bg-amber-500" : "bg-emerald-600",
      badgeClass: h.uncontacted_renewals_30d > 0 ? warnBadge : okBadge,
      to: "/rewrite-renewals?window=30",
    },
    {
      label: "Opening premium unrecorded",
      desc:
        h.opening_premium_unrecorded > 0
          ? "Active policies missing opening term premium"
          : "All active policies have complete term premium",
      count: h.opening_premium_unrecorded,
      dotClass: h.opening_premium_unrecorded > 0 ? "bg-amber-500" : "bg-emerald-600",
      badgeClass: h.opening_premium_unrecorded > 0 ? warnBadge : okBadge,
      to: "/rewrite-book-of-business",
    },
  ];
});
</script>
