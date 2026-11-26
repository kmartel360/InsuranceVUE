<template>
  <section class="rounded-xl border border-surface-200 bg-surface-0 p-4 space-y-3">
    <div class="flex items-center justify-between gap-2">
      <div>
        <h3 class="m-0 text-sm font-semibold uppercase tracking-wider text-surface-700">
          Recent Book Activity
        </h3>
        <p class="m-0 text-xs text-surface-400">Issued policies, changes &amp; cancellations (last 30 days)</p>
      </div>
      <RouterLink
        to="/rewrite-book-of-business"
        class="text-xs font-medium text-primary hover:underline"
      >
        Book →
      </RouterLink>
    </div>

    <div v-if="loading && items === null" class="space-y-2">
      <Skeleton v-for="n in 4" :key="n" height="2.4rem" />
    </div>

    <div v-else-if="!items || items.length === 0" class="py-6 text-center text-xs text-surface-500">
      No policy transactions recorded in the last 30 days.
    </div>

    <div v-else class="divide-y divide-surface-100">
      <div
        v-for="row in items"
        :key="row.id"
        class="flex items-center justify-between gap-2 py-2 first:pt-0 last:pb-0"
      >
        <div class="flex items-start gap-2 min-w-0 flex-1">
          <Tag
            :value="row.transaction_type"
            :severity="txSeverity(row.transaction_type)"
            class="shrink-0 mt-0.5 text-[10px]! py-0!"
          />
          <div class="min-w-0 flex-1">
            <RouterLink
              :to="targetRoute(row)"
              class="text-sm font-semibold text-surface-900 hover:text-primary hover:underline truncate block"
            >
              {{ row.client_name }}
            </RouterLink>
            <p class="m-0 text-xs text-surface-500 truncate">
              {{ row.policy_number || `Policy #${row.quote_id}` }}
              <span v-if="row.line_of_business"> · {{ row.line_of_business }}</span>
              <span> · {{ fmtDate(row.effective_date) }}</span>
            </p>
          </div>
        </div>
        <div class="text-right shrink-0">
          <p class="m-0 text-xs font-semibold text-surface-900 tabular-nums">
            {{ row.premium != null ? fmtSignedCurrency(row.premium) : "Pending" }}
          </p>
          <p
            class="m-0 text-[11px] tabular-nums"
            :class="row.status === 'pending' ? 'text-amber-700 font-medium' : 'text-surface-400'"
          >
            {{
              row.status === "pending"
                ? "Financials pending"
                : row.agent_commission != null
                  ? `${fmtSignedCurrency(row.agent_commission)} comm`
                  : "Confirmed"
            }}
          </p>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import Skeleton from "primevue/skeleton";
import Tag from "primevue/tag";
import { rewritePolicyRoute } from "@/modules/policy-rewrite/services/navigation";
import type { DeskRecentActivityItem } from "@/services/dashboardDeskApi";
import { fmtDate } from "@/utils/datetime";

defineProps<{
  items: DeskRecentActivityItem[] | null;
  loading: boolean;
}>();

type RewriteContract = "auto" | "home" | "template" | "form" | "commercial";
const VALID_CONTRACTS: RewriteContract[] = ["auto", "home", "template", "form", "commercial"];

function targetRoute(row: DeskRecentActivityItem) {
  const contractType = VALID_CONTRACTS.find((c) => c === row.contract_type);
  const policy = {
    coverage_type: row.coverage_type ?? "auto",
    ...(contractType ? { contract_type: contractType } : {}),
  };
  if (row.change_id != null) {
    return {
      name: rewritePolicyRoute(policy, "changes"),
      params: { customerCode: row.customer_code, quoteId: row.quote_id },
      query: { change: String(row.change_id) },
    };
  }
  return {
    name: rewritePolicyRoute(policy, "detail"),
    params: { customerCode: row.customer_code, quoteId: row.quote_id },
  };
}

function txSeverity(type: string): "success" | "info" | "warn" | "danger" | "secondary" {
  switch (type) {
    case "NBS":
      return "success";
    case "RWL":
      return "info";
    case "PCH":
    case "PCH_REV":
      return "secondary";
    case "XLC":
      return "danger";
    default:
      return "warn";
  }
}

function fmtSignedCurrency(val: number): string {
  const abs = new Intl.NumberFormat("en-CA", {
    style: "currency",
    currency: "CAD",
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  }).format(Math.abs(val));
  return val < 0 ? `-${abs}` : abs;
}
</script>
