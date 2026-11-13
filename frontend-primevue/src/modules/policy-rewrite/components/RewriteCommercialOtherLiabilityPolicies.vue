<script setup lang="ts">
import { computed, useId } from "vue";
import Checkbox from "primevue/checkbox";
import InputText from "primevue/inputtext";
import {
  defaultCommercialAutoInsurance,
  defaultCommercialOtherLiabilityPolicy,
  type RewriteCommercialAutoInsuranceCoverageKey,
  type RewriteCommercialAutoInsuranceOption,
  type RewriteCommercialLiability,
  type RewriteCommercialOtherLiabilityPolicy,
} from "@/services/policyRewriteApi";
import RewriteCommercialCoverageGroup from "./RewriteCommercialCoverageGroup.vue";
import RewriteCommercialAmountCoverageTable from "./RewriteCommercialAmountCoverageTable.vue";

const props = defineProps<{ modelValue: RewriteCommercialLiability; readonly?: boolean }>();
const emit = defineEmits<{ "update:modelValue": [value: RewriteCommercialLiability] }>();
const id = useId();
type PolicyKey = "auto_insurance" | "excess_insurance";
type CoverageKey = RewriteCommercialAutoInsuranceCoverageKey | "each_occurrence" | "aggregate";
const auto = computed(() => props.modelValue.auto_insurance ?? defaultCommercialAutoInsurance());
const excess = computed(
  () =>
    props.modelValue.excess_insurance ??
    defaultCommercialOtherLiabilityPolicy<"each_occurrence" | "aggregate">(),
);
const policies = computed(() => [
  {
    key: "auto_insurance" as const,
    label: "Auto Insurance",
    value: auto.value,
    rows: [
      {
        kind: "coverage",
        key: "combined_liability",
        label: "Bodily Injury and Property Damage Combined",
        checkbox: false,
      },
      {
        kind: "coverage",
        key: "bodily_injury_per_person",
        label: "Bodily Injury (Per Person)",
        checkbox: false,
      },
      {
        kind: "coverage",
        key: "bodily_injury_per_accident",
        label: "Bodily Injury (Per Accident)",
        checkbox: false,
      },
      { kind: "coverage", key: "property_damage", label: "Property Damage", checkbox: false },
    ] as const,
  },
  {
    key: "excess_insurance" as const,
    label: "Excess Insurance",
    value: excess.value,
    rows: [
      { kind: "coverage", key: "each_occurrence", label: "Each Occurrence", checkbox: false },
      { kind: "coverage", key: "aggregate", label: "Aggregate", checkbox: false },
    ] as const,
  },
]);
const metadata = [
  { key: "insurer", label: "Insurance Company", type: "text" },
  { key: "policy_number", label: "Policy Number", type: "text" },
  { key: "effective_date", label: "Effective Date", type: "date" },
  { key: "expiry_date", label: "Expiry Date", type: "date" },
] as const;
const autoOptions = [
  { key: "described_automobiles", label: "Described Automobiles" },
  { key: "all_owned_automobiles", label: "All Owned Automobiles" },
  { key: "leased_automobiles", label: "Leased Automobiles" },
] as const;
function updatePolicy(
  key: PolicyKey,
  changes: Partial<RewriteCommercialOtherLiabilityPolicy<CoverageKey>>,
) {
  if (props.readonly) return;
  const current = key === "auto_insurance" ? auto.value : excess.value;
  emit("update:modelValue", { ...props.modelValue, [key]: { ...current, ...changes } });
}
function updateAutoOption(key: RewriteCommercialAutoInsuranceOption, value: boolean) {
  if (props.readonly) return;
  emit("update:modelValue", {
    ...props.modelValue,
    auto_insurance: { ...auto.value, options: { ...auto.value.options, [key]: value } },
  });
}
</script>

<template>
  <div class="other-liability-policies">
    <p class="m-0 text-sm text-surface-500">
      Other policies held by the insured. These are manually recorded details, not linked policies,
      and do not change this policy's premium or commissions.
    </p>
    <div v-for="policy in policies" :key="policy.key" class="policy-columns">
      <RewriteCommercialCoverageGroup :title="`Other Policies - ${policy.label}`">
        <div class="policy-option">
          <Checkbox
            :input-id="`${id}-${policy.key}-included`"
            :model-value="policy.value.included"
            binary
            :disabled="readonly"
            @update:model-value="updatePolicy(policy.key, { included: $event })"
          />
          <label :for="`${id}-${policy.key}-included`" class="text-sm text-surface-700">
            Include {{ policy.label }} on Certificates
          </label>
        </div>
        <div v-for="field in metadata" :key="field.key" class="policy-field">
          <label :for="`${id}-${policy.key}-${field.key}`" class="text-sm text-surface-700">{{
            field.label
          }}</label>
          <InputText
            :id="`${id}-${policy.key}-${field.key}`"
            :aria-label="`${policy.label} ${field.label}`"
            :model-value="policy.value[field.key]"
            :type="field.type"
            :readonly="readonly"
            :maxlength="
              field.key === 'insurer' ? 256 : field.key === 'policy_number' ? 128 : undefined
            "
            class="w-full min-w-0"
            size="small"
            @update:model-value="updatePolicy(policy.key, { [field.key]: $event || null })"
          />
        </div>
        <template v-if="policy.key === 'auto_insurance'">
          <div v-for="option in autoOptions" :key="option.key" class="policy-option">
            <Checkbox
              :input-id="`${id}-${option.key}`"
              :model-value="auto.options[option.key] ?? false"
              binary
              :disabled="readonly"
              @update:model-value="updateAutoOption(option.key, $event)"
            />
            <label :for="`${id}-${option.key}`" class="text-sm text-surface-700">{{
              option.label
            }}</label>
          </div>
          <p class="m-0 p-3 text-sm text-surface-500">
            Leased automobiles: leased for more than 30 days where the insured is required to
            provide insurance.
          </p>
        </template>
      </RewriteCommercialCoverageGroup>
      <!-- @vue-generic {CoverageKey} -->
      <RewriteCommercialAmountCoverageTable
        :title="`${policy.label} Limits`"
        :rows="policy.rows"
        :model-value="policy.value.coverages"
        :readonly="readonly"
        @update:model-value="updatePolicy(policy.key, { coverages: $event })"
      />
    </div>
  </div>
</template>

<style scoped>
.other-liability-policies {
  display: grid;
  gap: 1rem;
  min-width: 0;
  container: other-liability / inline-size;
}
.policy-columns {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  align-items: start;
  gap: 1rem;
}
.policy-field {
  display: grid;
  grid-template-columns: minmax(0, 42fr) minmax(0, 58fr);
  gap: 0.5rem;
  align-items: center;
  padding: var(--row-pad-y) var(--row-pad-x);
  border-top: 1px solid var(--group-line);
}
.policy-option {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  padding: var(--row-pad-y) var(--row-pad-x);
}
@container other-liability (max-width: 58rem) {
  .policy-columns {
    grid-template-columns: minmax(0, 1fr);
  }
}
@container other-liability (max-width: 26rem) {
  .policy-field {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
