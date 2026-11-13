<script setup lang="ts">
import { computed, useId } from "vue";
import Checkbox from "primevue/checkbox";
import InputText from "primevue/inputtext";
import {
  defaultCommercialLiability,
  type RewriteCommercialContract,
  type RewriteCommercialLiability,
  type RewriteCommercialLiabilityOption,
} from "@/services/policyRewriteApi";
import RewriteCommercialCoverageGroup from "./RewriteCommercialCoverageGroup.vue";
import RewriteCommercialAmountCoverageTable from "./RewriteCommercialAmountCoverageTable.vue";
import RewriteCommercialOtherLiabilityPolicies from "./RewriteCommercialOtherLiabilityPolicies.vue";

const props = defineProps<{ modelValue: RewriteCommercialContract; readonly?: boolean }>();
const emit = defineEmits<{ "update:modelValue": [value: RewriteCommercialContract] }>();
const id = useId();
const liability = computed(() => props.modelValue.liability ?? defaultCommercialLiability());
const insuranceTypes = [
  { value: "claims_made", label: "Commercial Liability (Claims Made)" },
  { value: "occurrence", label: "Commercial Liability (Occurrence)" },
] as const;
const insuranceOptions = [
  { key: "products_completed_operations", label: "Products and/or Completed Operations" },
  { key: "employers_liability", label: "Employers Liability" },
  { key: "cross_liability", label: "Cross Liability" },
  { spacer: true },
  { spacer: true },
  { key: "waiver_of_subrogation", label: "Waiver of Subrogation" },
  { key: "tenants_legal_liability", label: "Tenants Legal Liability" },
  { key: "pollution_extension", label: "Pollution Liability Extension" },
  { spacer: true },
  { spacer: true },
  { key: "non_owned_automobiles", label: "Non-Owned Automobiles" },
  { key: "hired_automobiles", label: "Hired Automobile" },
] as const;
const coverageRows = [
  { kind: "coverage", key: "general_aggregate", label: "General Aggregate", checkbox: false },
  { kind: "coverage", key: "each_occurrence", label: "Each Occurrence", checkbox: false },
  {
    kind: "coverage",
    key: "products_completed_operations",
    label: "Product and Completed Operations",
    checkbox: false,
  },
  { kind: "coverage", key: "personal_injury", label: "Personal Injury Liability" },
  {
    kind: "coverage",
    key: "personal_advertising_injury",
    label: "Personal Injury and Advertising Liability",
  },
  { kind: "coverage", key: "medical_payments", label: "Medical Payments", checkbox: false },
  {
    kind: "coverage",
    key: "tenants_legal_liability",
    label: "Tenants Legal Liability",
    checkbox: false,
  },
  {
    kind: "coverage",
    key: "pollution_extension",
    label: "Pollution Liability Extension",
    checkbox: false,
  },
  { kind: "spacer" },
  { kind: "spacer" },
  {
    kind: "coverage",
    key: "non_owned_automobiles",
    label: "Non-Owned Automobiles",
    checkbox: false,
  },
  { kind: "coverage", key: "hired_automobiles", label: "Hired Automobiles", checkbox: false },
] as const;
const extensions = [
  { kind: "checkbox", key: "notice_30_days", label: "30 Days Notice of Cancellation by Insurer" },
  { kind: "checkbox", key: "notice_60_days", label: "60 Days Notice of Cancellation by Insurer" },
  { kind: "checkbox", key: "hold_harmless", label: "Hold Harmless Clause - In favour of" },
  { kind: "checkbox", key: "waiver_in_favour", label: "Waiver of Subrogation - In favour of" },
  { kind: "checkbox", key: "employers_bodily_injury", label: "Employers' Bodily Injury" },
  {
    kind: "checkbox",
    key: "voluntary_compensation",
    label: "Voluntary Compensation for Employees",
  },
  { kind: "checkbox", key: "employee_benefits_eo", label: "Employee Benefits E&O" },
  { kind: "spacer" },
  {
    kind: "checkbox",
    key: "crane_hoist",
    label: "Crane/Hoist Operators Liability (Also referred to as Rigger's/Hook Liability)",
  },
  {
    kind: "text",
    key: "crane_jobs_per_year",
    label: "Number of Expected Jobs per Year",
    newLine: true,
  },
  { kind: "text", key: "crane_max_limit", label: "Maximum Amount of Lift $" },
  { kind: "text", key: "crane_average_amount", label: "Average Amount of Lift $" },
  { kind: "text", key: "crane_required_limit", label: "Required Limit $" },
  { kind: "checkbox", key: "rip_and_tear", label: "Rip & Tear" },
  {
    kind: "checkbox",
    key: "broad_form_completed_operations",
    label: "Broad Form Completed Operations",
  },
] as const;

function update(changes: Partial<RewriteCommercialLiability>) {
  if (!props.readonly)
    emit("update:modelValue", {
      ...props.modelValue,
      liability: { ...liability.value, ...changes },
    });
}
function updateOption(key: RewriteCommercialLiabilityOption, value: boolean) {
  update({ options: { ...liability.value.options, [key]: value } });
}
function updateInsuranceType(value: "claims_made" | "occurrence", checked: boolean) {
  const selected = liability.value.commercial_liability_type.filter((item) => item !== value);
  update({ commercial_liability_type: checked ? [...selected, value] : selected });
}
</script>

<template>
  <div class="commercial-liability">
    <RewriteCommercialCoverageGroup title="Operation">
      <div class="field-row">
        <label :for="`${id}-operations`" class="text-sm text-surface-700"
          >Description of Operations</label
        >
        <InputText
          :id="`${id}-operations`"
          :model-value="liability.description_of_operations"
          :readonly="readonly"
          size="small"
          class="w-full"
          @update:model-value="update({ description_of_operations: $event || null })"
        />
      </div>
    </RewriteCommercialCoverageGroup>
    <div class="liability-columns">
      <RewriteCommercialCoverageGroup title="Type of Insurance">
        <div class="insurance-types">
          <label
            v-for="option in insuranceTypes"
            :key="option.value"
            class="flex items-center gap-2 text-sm text-surface-700"
          >
            <Checkbox
              :model-value="liability.commercial_liability_type.includes(option.value)"
              binary
              :disabled="readonly"
              @update:model-value="updateInsuranceType(option.value, $event)"
            />
            {{ option.label }}
          </label>
        </div>
        <template v-for="(option, index) in insuranceOptions" :key="index">
          <div v-if="'spacer' in option" class="field-row field-spacer" aria-hidden="true"></div>
          <div v-else class="field-row checkbox-row">
            <Checkbox
              :input-id="`${id}-${option.key}`"
              :model-value="liability.options[option.key] ?? false"
              binary
              :disabled="readonly"
              @update:model-value="updateOption(option.key, $event)"
            />
            <label :for="`${id}-${option.key}`" class="text-sm text-surface-700">{{
              option.label
            }}</label>
          </div>
        </template>
      </RewriteCommercialCoverageGroup>
      <RewriteCommercialAmountCoverageTable
        title="Coverages"
        :rows="coverageRows"
        :model-value="liability.coverages"
        :readonly="readonly"
        @update:model-value="update({ coverages: $event })"
      />
    </div>
    <RewriteCommercialCoverageGroup title="Coverage Extensions">
      <div class="extension-grid">
        <template v-for="(field, index) in extensions" :key="index">
          <div
            v-if="field.kind === 'spacer'"
            class="field-row field-spacer"
            aria-hidden="true"
          ></div>
          <div
            v-else
            class="field-row"
            :class="{
              'checkbox-row': field.kind === 'checkbox',
              'new-line': 'newLine' in field && field.newLine,
            }"
          >
            <Checkbox
              v-if="field.kind === 'checkbox'"
              :input-id="`${id}-${field.key}`"
              :model-value="liability.options[field.key] ?? false"
              binary
              :disabled="readonly"
              @update:model-value="updateOption(field.key, $event)"
            />
            <label :for="`${id}-${field.key}`" class="text-sm text-surface-700">{{
              field.label
            }}</label>
            <InputText
              v-if="field.kind === 'text'"
              :id="`${id}-${field.key}`"
              :model-value="liability[field.key]"
              :readonly="readonly"
              size="small"
              class="w-full"
              @update:model-value="update({ [field.key]: $event || null })"
            />
          </div>
        </template>
      </div>
    </RewriteCommercialCoverageGroup>
    <RewriteCommercialOtherLiabilityPolicies
      :model-value="liability"
      :readonly="readonly"
      @update:model-value="update($event)"
    />
  </div>
</template>

<style scoped>
.commercial-liability {
  display: grid;
  gap: 1rem;
  min-width: 0;
  container: commercial-liability / inline-size;
}
.liability-columns,
.extension-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  align-items: start;
}
.liability-columns {
  gap: 1rem;
}
.field-row {
  display: grid;
  grid-template-columns: minmax(0, 42fr) minmax(0, 58fr);
  gap: 0.5rem;
  align-items: center;
  padding: var(--row-pad-y) var(--row-pad-x);
  min-height: calc(var(--control-height) + 2 * var(--row-pad-y));
}
.field-row + .field-row,
.extension-grid > .field-row {
  border-top: 1px solid var(--group-line);
}
.extension-grid > .field-row:nth-child(-n + 2) {
  border-top: 0;
}
.checkbox-row {
  grid-template-columns: auto minmax(0, 1fr);
}
.insurance-types {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem 1rem;
  padding: var(--row-pad-y) var(--row-pad-x);
  min-height: calc(var(--control-height) + 2 * var(--row-pad-y));
}
.new-line {
  grid-column-start: 1;
}
@container commercial-liability (max-width: 58rem) {
  .liability-columns,
  .extension-grid {
    grid-template-columns: minmax(0, 1fr);
  }
  .extension-grid > .field-row:nth-child(2) {
    border-top: 1px solid var(--group-line);
  }
}
@container commercial-liability (max-width: 26rem) {
  .field-row:not(.checkbox-row):not(.field-spacer) {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
