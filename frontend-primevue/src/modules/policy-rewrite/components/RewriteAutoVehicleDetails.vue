<script setup lang="ts">
import { computed } from "vue";
import { REWRITE_AUTO_COVERAGES, type RewriteAutoVehicle } from "@/services/policyRewriteApi";
import {
  formatPakItems,
  formatPakTitle,
  packageForCoverage,
} from "@/modules/policy-rewrite/services/autoEndorsementPackages";
import { formatCurrency } from "@/utils/formatters";
import RewriteSnapshotFields from "./RewriteSnapshotFields.vue";

const props = defineProps<{ vehicle: RewriteAutoVehicle }>();
const labels = new Map<string, string>(REWRITE_AUTO_COVERAGES);
const endorsementCodes = new Set([
  "loss_of_use",
  "opcf27",
  "opcf_44",
  "opcf_5a",
  "opcf_23a",
  "opcf_43",
  "opcf_28a",
  "conviction_protection",
  "accident_forgiveness",
  "opcf48",
  "opcf_19",
  "opcf_19a",
  "opcf_21a",
  "opcf_21b",
  "opcf_23b",
  "opcf_25a",
  "opcf_27b",
  "opcf_30",
  "opcf_40",
]);
const vehicleGroups = computed<
  {
    title: string;
    rows: { label: string; value: string; primary?: boolean }[];
  }[]
>(() => [
  {
    title: "Vehicle Details",
    rows: [
      {
        label: "Year / Make / Model",
        value:
          [props.vehicle.year, props.vehicle.make, props.vehicle.model].filter(Boolean).join(" ") ||
          "—",
        primary: true,
      },
      { label: "VIN", value: props.vehicle.vin || "—", primary: true },
    ],
  },
  {
    title: "Ownership",
    rows: [
      { label: "Ownership", value: props.vehicle.ownership || "—" },
      { label: "Purchase Date", value: props.vehicle.purchase_date || "—" },
      { label: "Purchased As", value: props.vehicle.purchase_condition || "—" },
      {
        label: "Purchase Price",
        value:
          props.vehicle.purchase_price == null ? "—" : formatCurrency(props.vehicle.purchase_price),
      },
      { label: "KM at Purchase", value: kilometres(props.vehicle.km_at_purchase) },
    ],
  },
  {
    title: "Usage",
    rows: [
      { label: "Vehicle Use", value: props.vehicle.use_code || "—" },
      { label: "Annual KM", value: kilometres(props.vehicle.annual_km) },
      { label: "One-way Commute", value: kilometres(props.vehicle.km_one_way) },
      { label: "Business KM (Annual)", value: kilometres(props.vehicle.business_km ?? 0) },
    ],
  },
]);
const commercialRows = computed(() =>
  [
    {
      label: "Use Class",
      value: props.vehicle.use_class == null ? null : `Class ${props.vehicle.use_class}`,
    },
    {
      label: "Pleasure Use",
      value: props.vehicle.pleasure_pct == null ? null : `${props.vehicle.pleasure_pct}%`,
    },
    {
      label: "Business Use",
      value: props.vehicle.business_pct == null ? null : `${props.vehicle.business_pct}%`,
    },
    {
      label: "Normal Radius",
      value: props.vehicle.normal_radius == null ? null : kilometres(props.vehicle.normal_radius),
    },
    {
      label: "Max Radius",
      value: props.vehicle.max_radius == null ? null : kilometres(props.vehicle.max_radius),
    },
    {
      label: "GVW",
      value: props.vehicle.gvw == null ? null : `${props.vehicle.gvw.toLocaleString()} kg`,
    },
  ].filter((row) => row.value != null),
);
const hasLienholder = computed(() =>
  [
    props.vehicle.lienholder_name,
    props.vehicle.lienholder_address,
    props.vehicle.lienholder_city,
    props.vehicle.lienholder_province,
    props.vehicle.lienholder_postal,
  ].some((value) => value?.trim()),
);
const coverages = computed(() =>
  props.vehicle.coverages.filter(
    (row) => !endorsementCodes.has(row.coverage_code) && row.coverage_code !== "accident_benefits",
  ),
);
const endorsements = computed(() =>
  props.vehicle.coverages.filter((row) => {
    if (!endorsementCodes.has(row.coverage_code)) return false;
    const unrelatedInterest =
      (row.coverage_code === "opcf_5a" || row.coverage_code === "opcf_23a") &&
      !hasLienholder.value &&
      props.vehicle.ownership !== "leased" &&
      props.vehicle.ownership !== "financed";
    return (
      !unrelatedInterest || row.state !== "excluded" || !!row.notes || !!row.endorsements?.length
    );
  }),
);
const benefits = computed(() =>
  props.vehicle.coverages.find((row) => row.coverage_code === "accident_benefits"),
);
const endorsementPackages = computed(() => props.vehicle.endorsement_packages ?? []);
function kilometres(value: number | null | undefined) {
  return value == null ? "—" : `${value.toLocaleString()} km`;
}
function structuredNotes(value: string | null | undefined): Record<string, unknown> | null {
  if (!value?.trim().startsWith("{")) return null;
  try {
    const parsed: unknown = JSON.parse(value);
    return typeof parsed === "object" && parsed !== null && !Array.isArray(parsed)
      ? Object.fromEntries(Object.entries(parsed))
      : null;
  } catch (error) {
    if (!(error instanceof SyntaxError)) throw error;
    return null;
  }
}
</script>

<template>
  <div class="px-4 py-4 bg-surface-50 sm:px-6 sm:py-5">
    <div class="grid gap-6 xl:grid-cols-2">
      <div class="flex flex-col gap-5 min-w-0">
        <section v-for="group in vehicleGroups" :key="group.title" :aria-label="group.title">
          <p class="text-[11px] font-semibold text-surface-500 uppercase tracking-wider mb-2">
            {{ group.title }}
          </p>
          <div
            class="divide-y divide-surface-100 rounded-[2px] border border-surface-200 overflow-hidden"
          >
            <div
              v-for="row in group.rows"
              :key="row.label"
              class="flex items-center justify-between gap-4 px-4 py-2 bg-surface-0"
            >
              <span class="text-surface-700">{{ row.label }}</span>
              <span
                class="min-w-0 break-words text-right tabular-nums"
                :class="row.primary ? 'font-semibold text-surface-900' : 'text-surface-700'"
                >{{ row.value }}</span
              >
            </div>
          </div>
        </section>
        <section
          v-if="vehicle.is_commercial && commercialRows.length"
          aria-label="Commercial Details"
        >
          <p class="text-[11px] font-semibold text-surface-500 uppercase tracking-wider mb-2">
            Commercial Details
          </p>
          <div
            class="divide-y divide-surface-100 rounded-[2px] border border-surface-200 overflow-hidden"
          >
            <div
              v-for="row in commercialRows"
              :key="row.label"
              class="flex items-center justify-between gap-4 px-4 py-2 bg-surface-0"
            >
              <span class="text-surface-700">{{ row.label }}</span>
              <span class="tabular-nums text-surface-700">{{ row.value }}</span>
            </div>
          </div>
        </section>
        <section v-if="hasLienholder" aria-label="Saved lienholder">
          <p class="text-[11px] font-semibold text-surface-500 uppercase tracking-wider mb-2">
            {{ vehicle.ownership === "leased" ? "Lessor" : "Additional Interest / Lienholder" }}
          </p>
          <div
            class="rounded-[2px] border border-surface-200 bg-surface-0 px-4 py-3 flex flex-col gap-0.5 break-words"
          >
            <p v-if="vehicle.lienholder_name" class="font-semibold text-surface-900 m-0">
              {{ vehicle.lienholder_name }}
            </p>
            <p v-if="vehicle.lienholder_address" class="text-surface-700 m-0">
              {{ vehicle.lienholder_address }}
            </p>
            <p
              v-if="
                vehicle.lienholder_city || vehicle.lienholder_province || vehicle.lienholder_postal
              "
              class="text-surface-700 m-0"
            >
              {{
                [vehicle.lienholder_city, vehicle.lienholder_province, vehicle.lienholder_postal]
                  .filter(Boolean)
                  .join(", ")
              }}
            </p>
          </div>
        </section>
        <section v-if="vehicle.quoted_premium != null" aria-label="Quoted Premium">
          <p class="text-[11px] font-semibold text-surface-500 uppercase tracking-wider mb-2">
            Quoted Premium
          </p>
          <div
            class="rounded-[2px] border border-surface-200 bg-surface-0 px-4 py-3 font-semibold tabular-nums text-surface-900"
          >
            {{ formatCurrency(vehicle.quoted_premium) }}
          </div>
        </section>
      </div>
      <div class="flex flex-col gap-5 min-w-0">
        <section
          v-for="group in [
            { title: 'Coverages', rows: coverages },
            { title: 'Endorsements', rows: endorsements },
          ]"
          :key="group.title"
        >
          <template v-if="group.rows.length">
            <p class="text-[11px] font-semibold text-surface-500 uppercase tracking-wider mb-2">
              {{ group.title }}
            </p>
            <div
              class="divide-y divide-surface-100 rounded-[2px] border border-surface-200 overflow-hidden"
            >
              <div
                v-for="coverage in group.rows"
                :key="coverage.coverage_code"
                class="bg-surface-0"
              >
                <div class="flex items-center justify-between gap-4 px-4 py-2">
                  <span class="text-surface-700">{{
                    labels.get(coverage.coverage_code) ?? coverage.coverage_code
                  }}</span>
                  <span
                    v-if="coverage.state === 'included'"
                    class="font-semibold tabular-nums text-emerald-700 dark:text-emerald-400 text-right"
                  >
                    Included
                    <template
                      v-if="coverage.coverage_code === 'opcf_43' && coverage.limit_amount != null"
                    >
                      · {{ coverage.limit_amount }} months</template
                    >
                    <template v-else-if="coverage.limit_amount != null">
                      · {{ formatCurrency(coverage.limit_amount) }} limit</template
                    >
                    <template v-if="coverage.deductible != null">
                      · {{ formatCurrency(coverage.deductible) }} deductible</template
                    >
                    <template v-if="coverage.quoted_premium != null">
                      · {{ formatCurrency(coverage.quoted_premium) }}</template
                    >
                    <template
                      v-else-if="packageForCoverage(endorsementPackages, coverage.coverage_code)"
                    >
                      · Bundled in
                      {{ packageForCoverage(endorsementPackages, coverage.coverage_code)!.code }}
                    </template>
                  </span>
                  <span v-else-if="coverage.state === 'excluded'" class="text-surface-500 italic"
                    >Not included</span
                  >
                  <span v-else class="text-surface-500 italic">Not recorded</span>
                </div>
                <div
                  v-if="coverage.notes || coverage.endorsements?.length"
                  class="px-4 pb-3 text-surface-700"
                >
                  <p v-if="coverage.notes" class="m-0 whitespace-pre-wrap break-words">
                    {{ coverage.notes }}
                  </p>
                  <RewriteSnapshotFields
                    v-if="coverage.endorsements?.length"
                    :value="{ endorsements: coverage.endorsements }"
                    compact
                  />
                </div>
              </div>
            </div>
          </template>
        </section>
        <section v-if="endorsementPackages.length" aria-label="Endorsement Packages">
          <p class="text-[11px] font-semibold text-surface-500 uppercase tracking-wider mb-2">
            Endorsement Packages
          </p>
          <div
            class="divide-y divide-surface-100 rounded-[2px] border border-surface-200 overflow-hidden"
          >
            <div
              v-for="pack in endorsementPackages"
              :key="pack.code"
              class="flex items-start justify-between gap-4 px-4 py-2 bg-surface-0"
            >
              <div class="min-w-0">
                <div class="text-surface-900 font-medium">{{ formatPakTitle(pack) }}</div>
                <div v-if="pack.items?.length" class="text-xs text-surface-500">
                  {{ formatPakItems(pack.items) }}
                </div>
              </div>
              <span
                class="font-semibold tabular-nums text-emerald-700 dark:text-emerald-400 text-right shrink-0"
              >
                Included
                <template v-if="pack.quoted_premium != null">
                  · {{ formatCurrency(pack.quoted_premium) }}</template
                >
              </span>
            </div>
          </div>
        </section>
        <section v-if="benefits" aria-label="Accident Benefits">
          <p class="text-[11px] font-semibold text-surface-500 uppercase tracking-wider mb-2">
            Accident Benefits
          </p>
          <div
            class="rounded-[2px] border border-surface-200 bg-surface-0 px-4 py-3 text-surface-700"
          >
            <p class="m-0 mb-2 tabular-nums">
              {{
                benefits.state === "included"
                  ? "Included"
                  : benefits.state === "excluded"
                    ? "Not included"
                    : "Not recorded"
              }}
              <template v-if="benefits.state === 'included' && benefits.quoted_premium != null">
                · {{ formatCurrency(benefits.quoted_premium) }}
              </template>
            </p>
            <RewriteSnapshotFields
              v-if="structuredNotes(benefits.notes)"
              :value="structuredNotes(benefits.notes)!"
              context="benefits"
              compact
            />
            <p v-else-if="benefits.notes" class="m-0 whitespace-pre-wrap break-words">
              {{ benefits.notes }}
            </p>
            <RewriteSnapshotFields
              v-if="benefits.endorsements?.length"
              :value="{ endorsements: benefits.endorsements }"
              compact
            />
          </div>
        </section>
        <p v-if="!vehicle.coverages.length" class="text-surface-700">
          No coverages recorded in this snapshot.
        </p>
      </div>
    </div>
  </div>
</template>
