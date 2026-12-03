<script setup lang="ts">
import { computed } from "vue";
import { formatCurrency } from "@/utils/formatters";

const props = withDefaults(
  defineProps<{
    value: Record<string, unknown>;
    context?: "benefits" | "payments" | undefined;
    compact?: boolean | undefined;
    missingValue?: string | undefined;
    vehicleNames?: Record<string, string> | undefined;
    depth?: number | undefined;
  }>(),
  { depth: 0 },
);
const MAX_DEPTH = 8;
const entries = computed(() =>
  Object.entries(props.value).map(([key, value]) =>
    key === "vehicle_key" && props.vehicleNames
      ? (["vehicle", props.vehicleNames[String(value)] ?? "Vehicle"] as [string, unknown])
      : ([key, value] as [string, unknown]),
  ),
);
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
  med_rehab_catastrophic: "Additional catastrophic impairment upgrade",
  non_earner: "Non-earner benefit",
  caregiver_condition: "Caregiver eligibility",
  housekeeping: "Housekeeping and home maintenance",
  housekeeping_condition: "Housekeeping eligibility",
  lost_education: "Lost education expense",
  funeral: "Funeral expense",
  income_replacement: "Income replacement",
  tp_bi: "Third-party bodily injury",
  tp_pd: "Third-party property damage",
  ab: "Accident benefits",
  other_pd: "Other property damage",
  pleasure_pct: "Pleasure use (%)",
  business_pct: "Business use (%)",
  endorsement_packages: "Endorsement packages",
  coverage_codes: "Included coverages",
};
// Snapshot codes are translated without applying current editor defaults.
const benefitValues: Record<string, Record<string, string>> = {
  med_rehab_upgrade: {
    none: "None",
    "130k": "$130,000 non-catastrophic",
    "1m": "$1,000,000 all injuries",
  },
  income_replacement: {
    none: "None",
    "400": "$400 / week",
    "600": "$600 / week",
    "800": "$800 / week",
    "1000": "$1,000 / week",
  },
  non_earner: { none: "None", "185": "$185 / week" },
  caregiver: { none: "None", "250_50": "$250 / week (+ $50 per dependant)" },
  caregiver_condition: { catastrophic_only: "Catastrophic only", impairment: "All impairment" },
  housekeeping: { none: "None", "100": "$100 / week" },
  housekeeping_condition: { catastrophic_only: "Catastrophic only", impairment: "All impairment" },
  dependant_care: {
    none: "None",
    "150": "$75 first + $25 additional dependant (up to $150 / week)",
  },
  death_benefit: {
    none: "None",
    "20k_10k": "$20,000 / $10,000",
    "50k_10k": "$50,000 / $10,000",
    "25k_10k": "$25,000 / $10,000",
    "50k_20k": "$50,000 / $20,000",
  },
  funeral: { none: "None", "6000": "$6,000", "8000": "$8,000" },
  lost_education: { none: "None", "15k": "$15,000" },
};
function label(key: string) {
  return labels[key] ?? key.replaceAll("_", " ").replace(/^\w/, (letter) => letter.toUpperCase());
}
function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}
function display(key: string, value: unknown): string {
  if (key === "business_km" && value == null) return "0";
  if (value == null || value === "") return props.missingValue ?? "Not recorded";
  if (typeof value === "boolean") return value ? "Yes" : "No";
  if (props.context === "benefits") return benefitValues[key]?.[String(value)] ?? String(value);
  if (key === "rate" && Number.isFinite(Number(value)))
    return `${new Intl.NumberFormat("en-CA", { maximumFractionDigits: 6 }).format(Number(value) * 100)}%`;
  if (key === "percentage" && Number.isFinite(Number(value)))
    return `${new Intl.NumberFormat("en-CA", { maximumFractionDigits: 6 }).format(Number(value))}%`;
  if (
    props.context === "payments" ||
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
  <dl
    class="m-0 grid gap-x-6 gap-y-3 sm:grid-cols-2 lg:grid-cols-3"
    :class="{ 'snapshot-fields-compact': compact }"
  >
    <div
      v-for="[key, value] in entries"
      :key="key"
      :class="Array.isArray(value) || isRecord(value) ? 'col-span-full' : ''"
      class="min-w-0"
    >
      <dt class="text-sm text-surface-500">{{ label(key) }}</dt>
      <dd class="m-0 mt-0.5 break-words text-sm text-surface-700">
        <RewriteSnapshotFields
          v-if="isRecord(value) && depth < MAX_DEPTH"
          :value="value"
          :context="
            key === 'accident_benefits' ? 'benefits' : key === 'payments' ? 'payments' : context
          "
          :compact="compact"
          :missing-value="missingValue"
          :vehicle-names="vehicleNames"
          :depth="depth + 1"
          class="mt-2"
        />
        <span v-else-if="isRecord(value)">{{ JSON.stringify(value) }}</span>
        <template v-else-if="Array.isArray(value)">
          <span v-if="!value.length">{{
            missingValue !== undefined ? "None" : "None recorded"
          }}</span>
          <ol v-else class="m-0 space-y-3 pl-5">
            <li v-for="(item, index) in value" :key="index">
              <RewriteSnapshotFields
                v-if="isRecord(item) && depth < MAX_DEPTH"
                :value="item"
                :context="context"
                :compact="compact"
                :missing-value="missingValue"
                :vehicle-names="vehicleNames"
                :depth="depth + 1"
              />
              <span v-else-if="isRecord(item)">{{ JSON.stringify(item) }}</span>
              <span v-else>{{ display(key, item) }}</span>
            </li>
          </ol>
        </template>

        <span v-else>{{ display(key, value) }}</span>
      </dd>
    </div>
  </dl>
</template>

<style scoped>
.snapshot-fields-compact {
  display: flex;
  flex-direction: column;
  gap: 0;
  min-width: 0;
}
.snapshot-fields-compact > div {
  display: grid;
  grid-template-columns: minmax(0, 40%) minmax(0, 1fr);
  gap: 0.75rem;
  padding: 0.4rem 0.65rem;
  border-bottom: 1px solid var(--p-content-border-color);
}
.snapshot-fields-compact > div:last-child {
  border-bottom: 0;
}
.snapshot-fields-compact > div.col-span-full {
  display: block;
}
.snapshot-fields-compact > div > dt,
.snapshot-fields-compact > div > dd {
  font-size: 0.8rem;
}
</style>
