<script setup lang="ts">
import { computed } from "vue";
import {
  defaultCommercialNonLocationCoverages,
  defaultCommercialBusinessInterruption,
  defaultCommercialEquipmentBreakdown,
  type RewriteCommercialContract,
  type RewriteCommercialNonLocationCoverages,
} from "@/services/policyRewriteApi";
import RewriteCommercialAmountCoverageTable from "./RewriteCommercialAmountCoverageTable.vue";
import RewriteCommercialBusinessInterruption from "./RewriteCommercialBusinessInterruption.vue";
import RewriteCommercialEquipmentBreakdown from "./RewriteCommercialEquipmentBreakdown.vue";

const props = defineProps<{ modelValue: RewriteCommercialContract; readonly?: boolean }>();
const emit = defineEmits<{ "update:modelValue": [value: RewriteCommercialContract] }>();
const coverages = computed(
  () => props.modelValue.non_location_coverages ?? defaultCommercialNonLocationCoverages(),
);
const multiPerilGroups = [
  {
    title: "Contractors Equipment Floater",
    rows: [
      { kind: "coverage", key: "contractors_equipment", label: "Contractor's Equipment Floater" },
      {
        kind: "coverage",
        key: "equipment_replacement_cost",
        label: "RC",
        deductible: false,
        limit: false,
      },
      {
        kind: "coverage",
        key: "rented_borrowed_equipment",
        label: "Rented/Borrowed Equipment Extension $",
        deductible: false,
      },
      {
        kind: "coverage",
        key: "rental_charge_reimbursement",
        label: "Rental Charge Re-Imbursement for Substitutes $",
        deductible: false,
      },
      {
        kind: "coverage",
        key: "contractors_loss_of_income",
        label: "Contractors Loss of Income $",
        deductible: false,
      },
      {
        kind: "coverage",
        key: "permission_to_rent",
        label: "Permission to Rent/Loan Insured's Equipment to Other Contractors",
        deductible: false,
        limit: false,
      },
    ],
  },
  {
    title: "Tool Floater",
    rows: [
      {
        kind: "coverage",
        key: "tool_floater",
        label: "Tool Floater",
        deductible: false,
        limit: false,
      },
      {
        kind: "coverage",
        key: "tools_up_to_1000",
        label: "Tools & Equipment - Not Exceeding $1,000 Any One Item",
      },
      {
        kind: "coverage",
        key: "tools_over_1000",
        label: "Tools & Equipment Exceeding $1,000 Any One Item",
      },
      {
        kind: "coverage",
        key: "tools_replacement_cost",
        label: "Replacement Cost",
        deductible: false,
        limit: false,
      },
    ],
  },
  {
    title: "Installation Floater",
    rows: [
      { kind: "coverage", key: "installation_floater", label: "Installation Floater" },
      { kind: "coverage", key: "project_site", label: "Any One Project Site" },
      { kind: "coverage", key: "transit", label: "Transit" },
      { kind: "coverage", key: "other_location", label: "Any Other Location" },
    ],
  },
] as const;
const crimeRows = [
  {
    kind: "coverage",
    key: "comprehensive_3d",
    label: "Comprehensive 3D - Includes:",
    deductible: false,
    limit: false,
  },
  { kind: "coverage", key: "employee_dishonesty", label: "Section #1 - Employee Dishonesty" },
  { kind: "coverage", key: "form_a", label: "Form A", deductible: false, limit: false },
  { kind: "coverage", key: "form_b", label: "Form B", deductible: false, limit: false },
  { kind: "coverage", key: "third_party_extension", label: "Third Party/Client Extension" },
  { kind: "spacer" },
  { kind: "coverage", key: "inside_premises", label: "Section #2 - Loss Inside the Premises" },
  { kind: "coverage", key: "outside_premises", label: "Section #3 - Loss Outside the Premises" },
  {
    kind: "coverage",
    key: "money_orders_counterfeit",
    label: "Section #4 - Money Orders & Counterfeit Paper Currency",
  },
  { kind: "coverage", key: "depositors_forgery", label: "Section #5 - Depositor's Forgery" },
  { kind: "spacer" },
  { kind: "coverage", key: "social_engineering", label: "Social Engineering Fraud" },
] as const;

function update<K extends keyof RewriteCommercialNonLocationCoverages>(
  key: K,
  value: RewriteCommercialNonLocationCoverages[K],
) {
  if (!props.readonly)
    emit("update:modelValue", {
      ...props.modelValue,
      non_location_coverages: { ...coverages.value, [key]: value },
    });
}
</script>

<template>
  <div class="space-y-4">
    <details open class="multi-peril-section">
      <summary class="multi-peril-toggle">
        <h3 class="m-0 text-sm font-semibold text-surface-900">Multi-Peril Coverage</h3>
        <i class="pi pi-chevron-down" aria-hidden="true"></i>
      </summary>
      <div class="space-y-4 pt-4">
        <RewriteCommercialAmountCoverageTable
          v-for="group in multiPerilGroups"
          :key="group.title"
          :title="group.title"
          :rows="group.rows"
          :model-value="coverages.multi_peril"
          :readonly="readonly"
          @update:model-value="update('multi_peril', $event)"
        />
      </div>
    </details>
    <RewriteCommercialAmountCoverageTable
      title="Crime Coverage"
      tone="neutral"
      collapsible
      :rows="crimeRows"
      :model-value="coverages.crime"
      :readonly="readonly"
      @update:model-value="update('crime', $event)"
    />
    <RewriteCommercialBusinessInterruption
      collapsible
      :model-value="coverages.business_interruption ?? defaultCommercialBusinessInterruption()"
      :readonly="readonly"
      @update:model-value="update('business_interruption', $event)"
    />
    <RewriteCommercialEquipmentBreakdown
      collapsible
      :model-value="coverages.equipment_breakdown ?? defaultCommercialEquipmentBreakdown()"
      :readonly="readonly"
      @update:model-value="update('equipment_breakdown', $event)"
    />
  </div>
</template>

<style scoped>
.multi-peril-toggle {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
  min-height: 2.75rem;
  padding: 0.5rem 0.85rem;
  border: 1px solid var(--p-content-border-color);
  border-radius: 2px;
  color: var(--p-text-color);
  background: var(--p-content-hover-background);
  cursor: pointer;
  list-style: none;
}
.multi-peril-toggle::-webkit-details-marker {
  display: none;
}
.multi-peril-toggle:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: -2px;
}
.multi-peril-section:not([open]) > summary .pi {
  transform: rotate(-90deg);
}
</style>
