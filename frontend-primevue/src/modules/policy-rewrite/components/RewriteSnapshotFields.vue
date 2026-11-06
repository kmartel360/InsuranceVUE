<script setup lang="ts">
import { computed } from "vue";
import { formatCurrency } from "@/utils/formatters";

const props = defineProps<{ value: Record<string, unknown> }>();
const entries = computed(() => Object.entries(props.value));
const labels: Record<string, string> = {
  rate: "Commission rate (%)",
  percentage: "Share (%)",
  vin: "VIN",
  dob: "Date of birth",
  date_of_birth: "Date of birth",
  annual_km: "Annual kilometres",
  business_km: "Business kilometres",
  km_one_way: "One-way commute (km)",
  km_at_purchase: "Kilometres at purchase",
  gvw: "Gross vehicle weight",
  g1_date: "G1 date",
  g2_date: "G2 date",
  g_date: "G date",
  med_rehab_upgrade: "Medical, rehabilitation and attendant care",
  income_replacement: "Income replacement",
  tp_bi: "Third-party bodily injury",
  tp_pd: "Third-party property damage",
  ab: "Accident benefits",
  other_pd: "Other property damage",
  pleasure_pct: "Pleasure use (%)",
  business_pct: "Business use (%)",
};
function label(key: string) {
  return labels[key] ?? key.replaceAll("_", " ").replace(/^\w/, (letter) => letter.toUpperCase());
}
function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}
function display(key: string, value: unknown): string {
  if (key === "business_km" && value == null) return "0";
  if (value == null || value === "") return "Not recorded";
  if (typeof value === "boolean") return value ? "Yes" : "No";
  if (
    [
      "purchase_price",
      "quoted_premium",
      "premium",
      "deductible",
      "limit_amount",
      "gross_commission",
      "brokerage_amount",
      "branch_amount",
      "agent_amount",
    ].includes(key)
  )
    return formatCurrency(String(value));
  return String(value);
}
</script>

<template>
  <dl class="m-0 grid gap-x-6 gap-y-3 sm:grid-cols-2 lg:grid-cols-3">
    <div
      v-for="[key, value] in entries"
      :key="key"
      :class="Array.isArray(value) || isRecord(value) ? 'col-span-full' : ''"
      class="min-w-0"
    >
      <dt class="text-sm text-surface-500">{{ label(key) }}</dt>
      <dd class="m-0 mt-0.5 break-words text-sm text-surface-700">
        <RewriteSnapshotFields v-if="isRecord(value)" :value="value" class="mt-2" />
        <template v-else-if="Array.isArray(value)">
          <span v-if="!value.length">None recorded</span>
          <ol v-else class="m-0 space-y-3 pl-5">
            <li v-for="(item, index) in value" :key="index">
              <RewriteSnapshotFields v-if="isRecord(item)" :value="item" />
              <span v-else>{{ display(key, item) }}</span>
            </li>
          </ol>
        </template>
        <span v-else>{{ display(key, value) }}</span>
      </dd>
    </div>
  </dl>
</template>
