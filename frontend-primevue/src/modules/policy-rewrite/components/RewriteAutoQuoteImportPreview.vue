<script setup lang="ts">
import { ref } from "vue";
import Button from "primevue/button";
import Select from "primevue/select";
import Message from "primevue/message";
import {
  COVERAGE_META,
  type AppliedQuoteResult,
} from "@/modules/policy-rewrite/services/autoEditor";
import {
  formatPakItems,
  formatPakTitle,
  packageForCoverage,
} from "@/modules/policy-rewrite/services/autoEndorsementPackages";
import type { AutoQuoteImportMode } from "@/modules/policy-rewrite/services/autoEditor";

defineProps<{
  preview: AppliedQuoteResult;
  busy?: boolean;
  assetsOnly?: boolean;
  vehicleOnly?: boolean;
}>();
const emit = defineEmits<{ apply: [mode: AutoQuoteImportMode]; discard: [] }>();
const mode = ref<AutoQuoteImportMode>("replace");
const modes = [
  { label: "Replace draft vehicles and drivers", value: "replace" },
  { label: "Append vehicles and drivers to draft", value: "append" },
];
const money = (value: number | null | undefined) =>
  value == null
    ? "Not recorded"
    : new Intl.NumberFormat("en-CA", { style: "currency", currency: "CAD" }).format(value);
const coverageLabel = (code: string) =>
  code === "opcf48"
    ? "OPCF 48 — Offset tort deductibles"
    : (COVERAGE_META.find((row) => row.code === code)?.label ?? code);
function noteLines(code: string, notes: string): string[] {
  if (code !== "accident_benefits") return [notes];
  let parsed: unknown;
  try {
    parsed = JSON.parse(notes);
  } catch {
    return [`Recorded source note: ${notes}`];
  }
  if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) return [notes];
  return Object.entries(parsed).map(([field, value]) => {
    const label = field.replaceAll("_", " ");
    const values: Record<string, string> = {
      "250_50": "$250 / week + $50 per dependant",
      "15k": "$15,000",
      catastrophic_only: "Catastrophic only",
      impairment: "All impairments",
    };
    if (typeof value === "boolean") return `${label}: ${value ? "Included" : "Declined"}`;
    if (value == null) return `${label}: Not recorded`;
    const pair = typeof value === "string" ? /^(\d+)k_(\d+)k$/.exec(value) : null;
    if (pair)
      return `${label}: ${money(Number(pair[1]) * 1000)} / ${money(Number(pair[2]) * 1000)}`;
    if (field === "med_rehab_upgrade") {
      const tiers: Record<string, string> = {
        none: "Base medical/rehab benefits",
        "130k": "$130,000 non-catastrophic",
        "1m": "$1,000,000 all injuries",
      };
      return `${label}: ${tiers[String(value)] ?? String(value)}`;
    }
    return `${label}: ${values[String(value)] ?? (value === "none" ? "Declined" : String(value))}`;
  });
}
</script>

<template>
  <section
    class="border border-surface-200 rounded-lg p-4 mb-4 space-y-3"
    aria-label="PDF import preview"
  >
    <h3 class="text-sm font-semibold text-surface-900 m-0">PDF import preview</h3>
    <p class="text-sm text-surface-700 m-0">
      {{ preview.insured_name || "Applicant not identified" }} ·
      {{ preview.carrier || "Carrier not identified" }} ·
      {{ preview.effective_date || "Effective date not recorded" }} · {{ money(preview.premium) }}
    </p>
    <Message
      v-for="warning in preview.warnings ?? []"
      :key="warning"
      severity="warn"
      :closable="false"
    >
      {{ warning }}
    </Message>
    <details
      v-for="(vehicle, index) in preview.vehicles"
      :key="index"
      class="border-b border-surface-200 pb-2 text-sm text-surface-700"
    >
      <summary class="cursor-pointer font-semibold text-surface-900">
        {{ index + 1 }}. {{ vehicle.year }} {{ vehicle.make }} {{ vehicle.model }} —
        {{ money(vehicle.vehicle_premium) }}
      </summary>
      <p class="my-2">
        {{
          vehicle.source === "carrier_detail" ? "Rated carrier values" : "Entered values — review"
        }}
        · Class {{ vehicle.class_rating ?? "not recorded" }} / {{ vehicle.liability_star ?? "—" }} /
        {{ vehicle.collision_star ?? "—" }} · Annual km {{ vehicle.annual_km ?? "not recorded" }} ·
        One-way commute {{ vehicle.km_one_way ?? "not recorded" }} · Annual business km
        {{ vehicle.business_km ?? 0 }}
      </p>
      <p v-for="assignment in vehicle.driver_roles" :key="assignment.name" class="my-1">
        {{ assignment.name }} — {{ assignment.role }}
      </p>
      <ul class="m-0 pl-4 space-y-1">
        <li v-for="coverage in vehicle.coverages" :key="coverage.coverage_code">
          {{ coverageLabel(coverage.coverage_code) }}:
          {{
            coverage.is_unrecorded ? "Not recorded" : coverage.is_waived ? "Declined" : "Included"
          }}
          <template v-if="coverage.limit_amount != null">
            · Limit {{ money(coverage.limit_amount) }}</template
          >
          <template v-if="coverage.deductible != null && !coverage.is_waived">
            · Deductible {{ money(coverage.deductible) }}</template
          >
          <template v-if="coverage.quoted_premium != null && !coverage.is_waived">
            · Cost {{ money(coverage.quoted_premium) }}</template
          >
          <template
            v-else-if="
              !coverage.is_waived &&
              packageForCoverage(vehicle.endorsement_packages, coverage.coverage_code)
            "
          >
            · Bundled in
            {{ packageForCoverage(vehicle.endorsement_packages, coverage.coverage_code)!.code }}
          </template>
          <ul v-if="coverage.notes" class="pl-4 mt-1 space-y-1">
            <li
              v-for="line in noteLines(coverage.coverage_code, coverage.notes)"
              :key="line"
              class="break-words"
            >
              {{ line }}
            </li>
          </ul>
        </li>
      </ul>
      <div v-if="vehicle.endorsement_packages?.length" class="my-2 space-y-1">
        <p
          v-for="pack in vehicle.endorsement_packages"
          :key="pack.code"
          class="m-0 text-sm text-surface-700"
        >
          Endorsement package: <strong>{{ formatPakTitle(pack) }}</strong>
          <template v-if="pack.items?.length"> · {{ formatPakItems(pack.items) }}</template>
          <template v-if="pack.quoted_premium != null">
            · Cost {{ money(pack.quoted_premium) }}</template
          >
        </p>
      </div>
      <template v-else>
        <p v-for="pack in vehicle.packages ?? []" :key="pack" class="my-2">
          Carrier package: {{ pack }}
        </p>
      </template>
    </details>
    <details
      v-for="(driver, index) in preview.drivers"
      :key="index"
      class="border-b border-surface-200 pb-2 text-sm text-surface-700"
    >
      <summary class="cursor-pointer font-semibold text-surface-900">
        {{ driver.first_name }} {{ driver.last_name }} · {{ driver.claims?.length ?? 0 }} claims ·
        {{ driver.convictions?.length ?? 0 }} convictions ·
        {{ driver.suspensions?.length ?? 0 }} suspensions
      </summary>
      <p>
        Licence class {{ driver.licence_class ?? "not recorded" }} · Role
        {{ driver.role ?? "not recorded" }}
      </p>
      <ul class="m-0 pl-4 space-y-1">
        <li v-for="(claim, claimIndex) in driver.claims ?? []" :key="`claim-${claimIndex}`">
          {{ claim.date }} · {{ claim.description }} ·
          {{
            claim.at_fault == null
              ? "Fault not recorded"
              : claim.at_fault
                ? "At fault"
                : "Not at fault"
          }}
          <span v-for="(payment, kind) in claim.payments ?? {}" :key="kind">
            · {{ kind }} {{ money(payment) }}</span
          >
        </li>
        <li
          v-for="(conviction, convictionIndex) in driver.convictions ?? []"
          :key="`conviction-${convictionIndex}`"
        >
          {{ conviction.date }} · {{ conviction.conviction_type }} · {{ conviction.severity }}
          <template v-if="conviction.speed_kmh != null">
            · {{ conviction.speed_kmh }} km/h (source field)</template
          >
        </li>
        <li
          v-for="(suspension, suspensionIndex) in driver.suspensions ?? []"
          :key="`suspension-${suspensionIndex}`"
        >
          Suspension: {{ suspension.description }} · {{ suspension.date }} →
          {{ suspension.reinstate_date }}
        </li>
      </ul>
    </details>
    <slot name="vehicle-selection" />
    <label v-if="!vehicleOnly" class="flex flex-col gap-1 text-sm text-surface-700 max-w-md">
      Apply to this unsaved draft
      <Select
        v-model="mode"
        :options="modes"
        option-label="label"
        option-value="value"
        :disabled="busy"
      />
    </label>
    <p class="text-sm text-surface-700 m-0">
      No policy or member is saved by applying. Missing fields remain unrecorded.
      {{
        vehicleOnly
          ? "Only the selected vehicle's coverages, ratings and quoted premium change; vehicle identity, policy information and drivers are unchanged."
          : assetsOnly
            ? "Policy information and premium are unchanged on this screen."
            : "Append leaves existing policy information, premium and named insureds unchanged."
      }}
      Review vehicle assignments in the driver editor. A driver may be principal on multiple
      vehicles; each vehicle can have at most one principal.
    </p>
    <div class="flex flex-wrap gap-2">
      <Button
        label="Apply PDF import"
        icon="pi pi-check"
        size="small"
        :disabled="busy"
        @click="emit('apply', mode)"
      />
      <Button
        label="Discard import"
        severity="secondary"
        size="small"
        :disabled="busy"
        @click="emit('discard')"
      />
    </div>
  </section>
</template>
