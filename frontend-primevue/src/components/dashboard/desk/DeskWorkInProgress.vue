<template>
  <section class="im-panel flex flex-col overflow-hidden">
    <div class="im-panel-header flex-wrap">
      <div class="min-w-0">
        <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Work in Progress
        </h3>
        <p class="m-0 text-xs text-surface-400">
          Open draft quotes &amp; unbound policy changes
        </p>
      </div>
      <div class="inline-flex rounded border border-surface-200 bg-surface-100 p-0.5 text-xs">
        <button
          type="button"
          :class="[
            'rounded-[2px] px-2 py-0.5 border-0 cursor-pointer transition-colors tabular-nums',
            tab === 'quotes'
              ? 'bg-surface-0 font-semibold text-surface-900'
              : 'bg-transparent font-medium text-surface-500 hover:text-surface-900',
          ]"
          @click="tab = 'quotes'"
        >
          Quotes ({{ wip?.total_quotes ?? 0 }})
        </button>
        <button
          type="button"
          :class="[
            'rounded-[2px] px-2 py-0.5 border-0 cursor-pointer transition-colors tabular-nums',
            tab === 'changes'
              ? 'bg-surface-0 font-semibold text-surface-900'
              : 'bg-transparent font-medium text-surface-500 hover:text-surface-900',
          ]"
          @click="tab = 'changes'"
        >
          Draft Changes ({{ wip?.total_draft_changes ?? 0 }})
        </button>
      </div>
    </div>

    <div class="flex-1 min-h-0 flex flex-col p-4 gap-3">
      <div v-if="loading && !wip" class="space-y-2">
        <Skeleton v-for="n in 3" :key="n" height="2.6rem" />
      </div>

      <!-- Open Quotes -->
      <template v-else-if="tab === 'quotes'">
        <div
          v-if="!wip || wip.quotes.length === 0"
          class="flex-1 flex items-center justify-center py-6 text-center text-xs text-surface-500"
        >
          No open draft quotes right now.
        </div>
        <template v-else>
          <div class="shrink-0 flex items-center justify-between text-xs text-surface-500 border border-surface-200 bg-surface-50 rounded-[2px] px-3 py-1.5">
            <span class="tabular-nums">{{ wip.total_quotes }} open quote{{ wip.total_quotes === 1 ? "" : "s" }}</span>
            <span class="font-semibold text-surface-900 tabular-nums">
              {{ fmtCurrency(wip.total_quoted_premium) }} quoted
            </span>
          </div>
          <div class="flex-1 min-h-0 overflow-y-auto divide-y divide-surface-100">
            <div
              v-for="q in wip.quotes"
              :key="q.id"
              class="flex items-center justify-between gap-2 py-2 first:pt-0 last:pb-0"
            >
              <div class="min-w-0 flex-1">
                <div class="flex items-center gap-1.5">
                  <RouterLink
                    :to="quoteEditRoute(q)"
                    class="text-sm font-semibold text-surface-900 hover:text-primary hover:underline truncate no-underline"
                  >
                    {{ q.client_name }}
                  </RouterLink>
                  <Tag
                    v-if="q.is_prospect"
                    value="Prospect"
                    severity="secondary"
                    class="text-[10px]! py-0!"
                  />
                </div>
                <p class="m-0 text-xs text-surface-500 truncate">
                  {{ q.line_of_business || "—" }}
                  <span v-if="q.insurance_company"> &middot; {{ q.insurance_company }}</span>
                  <span v-if="q.start_date" class="tabular-nums"> &middot; Eff. {{ fmtDate(q.start_date) }}</span>
                </p>
              </div>
              <div class="text-right shrink-0">
                <p class="m-0 text-xs font-semibold text-surface-900 tabular-nums">
                  {{ q.premium != null ? fmtCurrency(q.premium) : "—" }}
                </p>
                <p class="m-0 text-[11px] text-surface-400 tabular-nums">
                  {{ q.days_open === 0 ? "Today" : `${q.days_open}d open` }}
                </p>
              </div>
            </div>
          </div>
        </template>
      </template>

      <!-- Draft Policy Changes -->
      <template v-else>
        <div
          v-if="!wip || wip.draft_changes.length === 0"
          class="flex-1 flex items-center justify-center py-6 text-center text-xs text-surface-500"
        >
          No unbound draft policy changes.
        </div>
        <div v-else class="flex-1 min-h-0 overflow-y-auto divide-y divide-surface-100">
          <div
            v-for="c in wip.draft_changes"
            :key="c.id"
            class="flex items-center justify-between gap-2 py-2 first:pt-0 last:pb-0"
          >
            <div class="min-w-0 flex-1">
              <RouterLink
                :to="draftChangeRoute(c)"
                class="text-sm font-semibold text-surface-900 hover:text-primary hover:underline truncate block no-underline"
              >
                {{ c.client_name }}
              </RouterLink>
              <p class="m-0 text-xs text-surface-500 truncate">
                {{ c.policy_number || `Policy #${c.quote_id}` }}
                <span v-if="c.line_of_business"> &middot; {{ c.line_of_business }}</span>
                <span v-if="c.effective_date" class="tabular-nums"> &middot; Eff. {{ fmtDate(c.effective_date) }}</span>
              </p>
            </div>
            <div class="text-right shrink-0">
              <p class="m-0 text-xs font-semibold text-amber-800 dark:text-amber-400">Draft</p>
              <p class="m-0 text-[11px] text-surface-400 tabular-nums">
                {{ c.days_open === 0 ? "Today" : `${c.days_open}d open` }}
              </p>
            </div>
          </div>
        </div>
      </template>
    </div>
  </section>
</template>

<script setup lang="ts">
import { ref } from "vue";
import Skeleton from "primevue/skeleton";
import Tag from "primevue/tag";
import { rewritePolicyRoute } from "@/modules/policy-rewrite/services/navigation";
import type {
  DeskWorkInProgress,
  DeskWipDraftChange,
  DeskWipQuote,
} from "@/services/dashboardDeskApi";
import { fmtDate } from "@/utils/datetime";

defineProps<{
  wip: DeskWorkInProgress | null;
  loading: boolean;
}>();

const tab = ref<"quotes" | "changes">("quotes");

type RewriteContract = "auto" | "home" | "form" | "commercial" | "garage_auto";
const VALID_CONTRACTS: RewriteContract[] = ["auto", "home", "form", "commercial", "garage_auto"];

function routePolicyTarget(row: { contract_type: string | null; coverage_type: string | null }) {
  const contractType = VALID_CONTRACTS.find((c) => c === row.contract_type);
  return {
    coverage_type: row.coverage_type ?? "auto",
    ...(contractType ? { contract_type: contractType } : {}),
  };
}

function quoteEditRoute(q: DeskWipQuote) {
  return {
    name: rewritePolicyRoute(routePolicyTarget(q), "quote-edit"),
    params: { customerCode: q.customer_code, quoteId: q.id },
  };
}

function draftChangeRoute(c: DeskWipDraftChange) {
  return {
    name: rewritePolicyRoute(routePolicyTarget(c), "changes"),
    params: { customerCode: c.customer_code, quoteId: c.quote_id },
    query: { change: String(c.id) },
  };
}

function fmtCurrency(val: number): string {
  return new Intl.NumberFormat("en-CA", {
    style: "currency",
    currency: "CAD",
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  }).format(val);
}
</script>
