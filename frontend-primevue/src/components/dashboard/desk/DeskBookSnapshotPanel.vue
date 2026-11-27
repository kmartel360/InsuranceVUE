<template>
  <section class="im-panel @container flex flex-col overflow-hidden">
    <div class="im-panel-header">
      <div class="flex items-center gap-2 min-w-0">
        <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Book of Business
        </h3>
        <span class="text-xs text-surface-400 truncate">&middot; In-force snapshot</span>
      </div>
      <RouterLink
        to="/rewrite-book-of-business"
        class="text-xs font-semibold text-surface-700 hover:text-surface-900 hover:underline no-underline shrink-0"
      >
        Full Book &rarr;
      </RouterLink>
    </div>

    <div
      class="flex-1 min-h-0 overflow-y-auto flex flex-col justify-between"
      :class="compact ? 'p-3.5 gap-2.5' : 'p-4 gap-3.5'"
    >
      <div v-if="loading && !snapshot" class="space-y-3">
        <Skeleton height="4.25rem" />
        <Skeleton height="2.25rem" />
      </div>

      <div
        v-else-if="!snapshot || snapshot.active_policies === 0"
        class="flex-1 flex items-center justify-center py-6 text-center text-xs text-surface-500"
      >
        No active in-force policies recorded yet.
      </div>

      <template v-else>
        <!-- 4-Cell Hairline Snapshot Strip -->
        <div class="im-kpi-strip grid-cols-2 @md:grid-cols-4">
          <div class="im-kpi-cell px-3! py-2.5!">
            <p class="m-0 text-[10px] font-semibold uppercase tracking-wider text-surface-500">
              In-Force Prem.
            </p>
            <p class="m-0 mt-0.5 text-base font-bold text-surface-900 tabular-nums">
              {{ fmtCompact(snapshot.total_premium) }}
            </p>
            <p class="m-0 mt-0.5 text-[11px] text-surface-400 tabular-nums">
              {{ fmtCurrency(snapshot.avg_premium_per_policy) }} avg
            </p>
          </div>

          <div class="im-kpi-cell px-3! py-2.5!">
            <p class="m-0 text-[10px] font-semibold uppercase tracking-wider text-surface-500">
              Active Policies
            </p>
            <p class="m-0 mt-0.5 text-base font-bold text-surface-900 tabular-nums">
              {{ snapshot.active_policies }}
            </p>
            <p class="m-0 mt-0.5 text-[11px] text-surface-400 tabular-nums">
              {{ snapshot.company_count }}
              {{ snapshot.company_count === 1 ? "carrier" : "carriers" }}
            </p>
          </div>

          <div class="im-kpi-cell px-3! py-2.5!">
            <p class="m-0 text-[10px] font-semibold uppercase tracking-wider text-surface-500">
              Active Clients
            </p>
            <p class="m-0 mt-0.5 text-base font-bold text-surface-900 tabular-nums">
              {{ snapshot.active_clients }}
            </p>
            <p class="m-0 mt-0.5 text-[11px] text-surface-400 tabular-nums">
              {{ snapshot.personal.unique_accounts }} Pers &middot;
              {{ snapshot.commercial.unique_accounts }} Comm
            </p>
          </div>

          <div class="im-kpi-cell px-3! py-2.5!">
            <p class="m-0 text-[10px] font-semibold uppercase tracking-wider text-surface-500">
              Policies / Client
            </p>
            <p class="m-0 mt-0.5 text-base font-bold text-surface-900 tabular-nums">
              {{ snapshot.policies_per_client.toFixed(2) }}&times;
            </p>
            <p
              class="m-0 mt-0.5 text-[11px] font-semibold"
              :class="
                snapshot.policies_per_client >= 1.5
                  ? 'text-emerald-700 dark:text-emerald-400'
                  : 'text-surface-500'
              "
            >
              {{ snapshot.policies_per_client >= 1.5 ? "Strong retention" : "Growth room" }}
            </p>
          </div>
        </div>

        <!-- Personal vs Commercial Split Bar -->
        <div class="space-y-1.5">
          <div class="flex flex-wrap items-center justify-between gap-2 text-xs">
            <span class="font-semibold text-surface-800">Personal vs. Commercial Split</span>
            <span class="text-surface-500 tabular-nums">
              Net Comm:
              <strong class="text-surface-900">{{ fmtCurrency(snapshot.total_commission) }}</strong>
            </span>
          </div>

          <div class="flex h-2 w-full overflow-hidden rounded-[2px] bg-surface-100">
            <div
              v-if="snapshot.personal.premium_pct > 0"
              class="h-full bg-navy-700 transition-all"
              :style="{ width: `${snapshot.personal.premium_pct}%` }"
              :title="`Personal: ${fmtCurrency(snapshot.personal.premium)} (${snapshot.personal.premium_pct}%)`"
            />
            <div
              v-if="snapshot.commercial.premium_pct > 0"
              class="h-full bg-emerald-600 transition-all"
              :style="{ width: `${snapshot.commercial.premium_pct}%` }"
              :title="`Commercial: ${fmtCurrency(snapshot.commercial.premium)} (${snapshot.commercial.premium_pct}%)`"
            />
          </div>

          <div class="flex flex-wrap items-center justify-between gap-2 text-xs">
            <span class="inline-flex items-center gap-1.5 text-surface-700 tabular-nums">
              <span class="h-1.5 w-1.5 shrink-0 rounded-none bg-navy-700" />
              Personal:
              <strong class="text-surface-900">{{ fmtCompact(snapshot.personal.premium) }}</strong>
              <span class="text-surface-400">
                ({{ snapshot.personal.premium_pct }}% &middot; {{ snapshot.personal.count }} pol)
              </span>
            </span>
            <span class="inline-flex items-center gap-1.5 text-surface-700 tabular-nums">
              <span class="h-1.5 w-1.5 shrink-0 rounded-none bg-emerald-600" />
              Commercial:
              <strong class="text-surface-900">{{
                fmtCompact(snapshot.commercial.premium)
              }}</strong>
              <span class="text-surface-400">
                ({{ snapshot.commercial.premium_pct }}% &middot;
                {{ snapshot.commercial.count }} pol)
              </span>
            </span>
          </div>
        </div>
      </template>
    </div>
  </section>
</template>

<script setup lang="ts">
import Skeleton from "primevue/skeleton";
import type { DeskBookSnapshot } from "@/services/dashboardDeskApi";

defineProps<{
  snapshot: DeskBookSnapshot | null;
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

function fmtCompact(val: number): string {
  if (val >= 1_000_000) return `$${(val / 1_000_000).toFixed(2)}M`;
  if (val >= 10_000) return `$${(val / 1_000).toFixed(0)}K`;
  if (val >= 1_000) return `$${(val / 1_000).toFixed(1)}K`;
  return fmtCurrency(val);
}
</script>
