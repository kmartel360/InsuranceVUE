<template>
  <div class="space-y-4" :class="{ 'benefits-editor-compact': compact }">
    <!-- Medical, Rehab & Attendant Care -->
    <div class="rounded-[2px] border border-surface-200 bg-surface-50 p-3">
      <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider m-0 mb-0.5">
        Medical, Rehab &amp; Attendant Care
      </p>
      <p class="text-xs text-surface-400 m-0 mb-3">
        Base $65,000 non-catastrophic / $1,000,000 catastrophic always included. Select optional
        upgrade:
      </p>
      <div class="flex flex-wrap gap-x-6 gap-y-2 mb-3">
        <div v-for="opt in medRehabOpts" :key="opt.value" class="flex items-center gap-2">
          <RadioButton
            :input-id="`mr-${uid}-${opt.value}`"
            :value="opt.value"
            :model-value="fieldValue('med_rehab_upgrade')"
            @update:model-value="changeField('med_rehab_upgrade', $event)"
          />
          <label :for="`mr-${uid}-${opt.value}`" class="text-sm text-surface-700 cursor-pointer">{{
            opt.label
          }}</label>
        </div>
      </div>
      <div class="flex items-center gap-2">
        <Checkbox
          :input-id="`mr-cat-${uid}`"
          :model-value="fieldValue('med_rehab_catastrophic')"
          :indeterminate="!hasField('med_rehab_catastrophic')"
          @update:model-value="changeField('med_rehab_catastrophic', $event)"
          :binary="true"
        />
        <label :for="`mr-cat-${uid}`" class="text-sm text-surface-700 cursor-pointer">
          Additional Catastrophic Impairment – Medical, Rehab &amp; Attendant Care (increased)
        </label>
      </div>
    </div>

    <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
      <div class="space-y-1.5">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
          Income Replacement <span class="font-normal normal-case text-surface-400">(weekly)</span>
        </label>
        <Select
          :model-value="fieldValue('income_replacement')"
          placeholder="Not recorded"
          @update:model-value="changeField('income_replacement', $event)"
          :options="
            benefitOptions('income_replacement', incomeReplacementOpts, local.income_replacement)
          "
          option-label="label"
          option-value="value"
          class="w-full"
        />
      </div>
      <div class="space-y-1.5">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
          Non-Earner Benefit <span class="font-normal normal-case text-surface-400">(weekly)</span>
        </label>
        <Select
          :model-value="fieldValue('non_earner')"
          placeholder="Not recorded"
          @update:model-value="changeField('non_earner', $event)"
          :options="benefitOptions('non_earner', nonEarnerOpts, local.non_earner)"
          option-label="label"
          option-value="value"
          class="w-full"
        />
      </div>
      <div class="space-y-1.5">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
          Caregiver <span class="font-normal normal-case text-surface-400">(weekly)</span>
        </label>
        <Select
          :model-value="fieldValue('caregiver')"
          placeholder="Not recorded"
          @update:model-value="changeField('caregiver', $event)"
          :options="benefitOptions('caregiver', caregiverOpts, local.caregiver)"
          option-label="label"
          option-value="value"
          class="w-full"
        />
        <Select
          v-if="local.caregiver !== 'none'"
          :model-value="fieldValue('caregiver_condition')"
          @update:model-value="changeField('caregiver_condition', $event)"
          :options="conditionOpts"
          option-label="label"
          option-value="value"
          placeholder="Select condition…"
          class="w-full"
        />
      </div>
      <div class="space-y-1.5">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
          >Lost Education Expense</label
        >
        <Select
          :model-value="fieldValue('lost_education')"
          placeholder="Not recorded"
          @update:model-value="changeField('lost_education', $event)"
          :options="benefitOptions('lost_education', lostEducationOpts, local.lost_education)"
          option-label="label"
          option-value="value"
          class="w-full"
        />
      </div>
      <div class="space-y-1.5">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
          Housekeeping &amp; Home Maint.
          <span class="font-normal normal-case text-surface-400">(weekly)</span>
        </label>
        <Select
          :model-value="fieldValue('housekeeping')"
          placeholder="Not recorded"
          @update:model-value="changeField('housekeeping', $event)"
          :options="benefitOptions('housekeeping', housekeepingOpts, local.housekeeping)"
          option-label="label"
          option-value="value"
          class="w-full"
        />
        <Select
          v-if="local.housekeeping !== 'none'"
          :model-value="fieldValue('housekeeping_condition')"
          @update:model-value="changeField('housekeeping_condition', $event)"
          :options="conditionOpts"
          option-label="label"
          option-value="value"
          placeholder="Select condition…"
          class="w-full"
        />
      </div>
      <div class="space-y-1.5">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
          >Death Benefit</label
        >
        <Select
          :model-value="fieldValue('death_benefit')"
          placeholder="Not recorded"
          @update:model-value="changeField('death_benefit', $event)"
          :options="benefitOptions('death', deathBenefitOpts, local.death_benefit)"
          option-label="label"
          option-value="value"
          class="w-full"
        />
      </div>
      <div class="space-y-1.5">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
          >Funeral Expense</label
        >
        <Select
          :model-value="fieldValue('funeral')"
          placeholder="Not recorded"
          @update:model-value="changeField('funeral', $event)"
          :options="benefitOptions('funeral', funeralOpts, local.funeral)"
          option-label="label"
          option-value="value"
          class="w-full"
        />
      </div>
      <div class="space-y-1.5">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
          Dependant Care <span class="font-normal normal-case text-surface-400">(weekly)</span>
        </label>
        <Select
          :model-value="fieldValue('dependant_care')"
          placeholder="Not recorded"
          @update:model-value="changeField('dependant_care', $event)"
          :options="benefitOptions('dependant_care', dependantCareOpts, local.dependant_care)"
          option-label="label"
          option-value="value"
          class="w-full"
        />
      </div>
    </div>

    <div class="flex flex-wrap gap-x-8 gap-y-2.5 pt-2 border-t border-surface-100">
      <div class="flex items-center gap-2">
        <Checkbox
          :input-id="`vis-${uid}`"
          :model-value="fieldValue('visitors_expenses')"
          :indeterminate="!hasField('visitors_expenses')"
          @update:model-value="changeField('visitors_expenses', $event)"
          :disabled="isRequired('visitors_expenses') && local.visitors_expenses"
          :binary="true"
        />
        <label :for="`vis-${uid}`" class="text-sm text-surface-700 cursor-pointer"
          >Expense of Visitors</label
        >
      </div>
      <div class="flex items-center gap-2">
        <Checkbox
          :input-id="`items-${uid}`"
          :model-value="fieldValue('personal_items')"
          :indeterminate="!hasField('personal_items')"
          @update:model-value="changeField('personal_items', $event)"
          :disabled="isRequired('personal_items') && local.personal_items"
          :binary="true"
        />
        <label :for="`items-${uid}`" class="text-sm text-surface-700 cursor-pointer"
          >Damage to Personal Items</label
        >
      </div>
      <div class="flex items-center gap-2">
        <Checkbox
          :input-id="`idx-${uid}`"
          :model-value="fieldValue('indexation')"
          :indeterminate="!hasField('indexation')"
          @update:model-value="changeField('indexation', $event)"
          :binary="true"
        />
        <label :for="`idx-${uid}`" class="text-sm text-surface-700 cursor-pointer"
          >Indexation Benefits</label
        >
      </div>
      <div v-if="(!catalogue || legacyOpcf48) && !standaloneOpcf48" class="flex items-center gap-2">
        <Checkbox
          :input-id="`o48-${uid}`"
          :model-value="fieldValue('opcf48')"
          @update:model-value="changeField('opcf48', $event)"
          :binary="true"
        />
        <label :for="`o48-${uid}`" class="text-sm text-surface-700 cursor-pointer"
          >OPCF 48 — Offset Tort Deductibles</label
        >
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { reactive, watch } from "vue";
import RadioButton from "primevue/radiobutton";
import Checkbox from "primevue/checkbox";
import Select from "primevue/select";
import { type AccidentBenefitsOptions } from "@/modules/policy-rewrite/services/autoEditor";
import type {
  AutoCoverageCatalogue,
  AutoBenefitCode,
} from "@/modules/policy-rewrite/services/autoCoverageCatalogueApi";

const props = defineProps<{
  modelValue: AccidentBenefitsOptions;
  catalogue?: AutoCoverageCatalogue | null | undefined;
  legacyOpcf48?: boolean;
  standaloneOpcf48?: boolean;
  recordedFields?: string[] | undefined;
  compact?: boolean;
}>();
const emits = defineEmits<{
  "update:modelValue": [AccidentBenefitsOptions];
  patch: [Partial<AccidentBenefitsOptions>];
}>();

const uid = Math.random().toString(36).slice(2, 8);
const local = reactive<AccidentBenefitsOptions>({ ...props.modelValue });
let syncing = false;
function hasField(key: keyof AccidentBenefitsOptions) {
  return !props.recordedFields || props.recordedFields.includes(key);
}
function fieldValue<K extends keyof AccidentBenefitsOptions>(key: K) {
  return hasField(key) ? local[key] : undefined;
}
function changeField<K extends keyof AccidentBenefitsOptions>(
  key: K,
  value: AccidentBenefitsOptions[K],
) {
  local[key] = value;
  if (!props.catalogue) return;
  const patch: Partial<AccidentBenefitsOptions> = { [key]: value };
  if (key === "caregiver")
    patch.caregiver_condition =
      value === "none" ? null : (local.caregiver_condition ?? "catastrophic_only");
  if (key === "housekeeping")
    patch.housekeeping_condition =
      value === "none" ? null : (local.housekeeping_condition ?? "catastrophic_only");
  emits("patch", patch);
}
function isRequired(code: AutoBenefitCode) {
  return props.catalogue?.benefits.find((benefit) => benefit.code === code)?.required ?? false;
}
function benefitOptions(
  code: AutoBenefitCode,
  legacy: Array<{ label: string; value: string }>,
  current: string,
) {
  if (!props.catalogue) return legacy;
  const benefit = props.catalogue.benefits.find((entry) => entry.code === code);
  let options = legacy.filter((option) => option.value !== "none" || !benefit?.required);
  if (code === "death") {
    options = [
      ...(!benefit?.required ? [{ label: "None", value: "none" }] : []),
      ...(benefit?.options.map((option) => ({ label: option.label, value: option.code })) ?? []),
    ];
  }
  if (code === "dependant_care")
    options = options.map((option) =>
      option.value === "150"
        ? { ...option, label: "$75 first + $25 additional dependant (up to $150/week)" }
        : option,
    );
  const field = code === "death" ? "death_benefit" : code;
  const recorded = !props.recordedFields || props.recordedFields.includes(field);
  if (recorded && !options.some((option) => option.value === current))
    options.push({
      label: `${legacy.find((option) => option.value === current)?.label ?? current} (recorded value — review)`,
      value: current,
    });
  return options;
}

watch(
  () => props.modelValue,
  (val) => {
    syncing = true;
    for (const key of Object.keys(local))
      if (!Object.hasOwn(val, key)) Reflect.deleteProperty(local, key);
    Object.assign(local, val);
    syncing = false;
  },
  { flush: "sync" },
);
watch(
  () => local.caregiver,
  (val) => {
    if (!syncing && val === "none") local.caregiver_condition = null;
  },
  { flush: "sync" },
);
watch(
  () => local.housekeeping,
  (val) => {
    if (!syncing && val === "none") local.housekeeping_condition = null;
  },
  { flush: "sync" },
);
watch(
  local,
  (val) => {
    if (!syncing && !props.catalogue && JSON.stringify(val) !== JSON.stringify(props.modelValue))
      emits("update:modelValue", { ...val });
  },
  { deep: true, flush: "sync" },
);

const medRehabOpts = [
  { label: "None (no increase)", value: "none" },
  { label: "$130,000 Non-Catastrophic", value: "130k" },
  { label: "$1,000,000 All-Injuries", value: "1m" },
];
const incomeReplacementOpts = [
  { label: "None", value: "none" },
  { label: "$400 / week", value: "400" },
  { label: "$600 / week", value: "600" },
  { label: "$800 / week", value: "800" },
  { label: "$1,000 / week", value: "1000" },
];
const nonEarnerOpts = [
  { label: "None", value: "none" },
  { label: "$185 / week", value: "185" },
];
const caregiverOpts = [
  { label: "None", value: "none" },
  { label: "$250 / week (+ $50 per dependant)", value: "250_50" },
];
const conditionOpts = [
  { label: "Catastrophic Only", value: "catastrophic_only" },
  { label: "All Impairment", value: "impairment" },
];
const lostEducationOpts = [
  { label: "None", value: "none" },
  { label: "$15,000", value: "15k" },
];
const housekeepingOpts = [
  { label: "None", value: "none" },
  { label: "$100 / week", value: "100" },
];
const deathBenefitOpts = [
  { label: "None", value: "none" },
  { label: "$20,000 / $10,000", value: "20k_10k" },
  { label: "$50,000 / $10,000", value: "50k_10k" },
];
const funeralOpts = [
  { label: "None", value: "none" },
  { label: "$6,000", value: "6000" },
  { label: "$8,000", value: "8000" },
];
const dependantCareOpts = [
  { label: "None", value: "none" },
  { label: "$150 / week", value: "150" },
];
</script>

<style scoped>
.benefits-editor-compact {
  border: 1px solid var(--p-surface-200);
  border-radius: 2px;
  padding: 0.65rem;
  background: var(--p-content-background);
}
.benefits-editor-compact > .grid {
  display: flex;
  flex-direction: column;
  gap: 0;
}
.benefits-editor-compact > .grid > div {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  gap: 0.35rem 0.75rem;
  align-items: center;
  padding: 0.45rem 0;
  border-bottom: 1px solid var(--p-surface-100);
}
.benefits-editor-compact > .grid > div > label {
  font-weight: 400;
  text-transform: none;
  letter-spacing: 0;
}
.benefits-editor-compact > .grid > div > .p-select {
  grid-column: 2;
  margin: 0;
}
.benefits-editor-compact :deep(.p-select-label) {
  font-size: 0.8rem;
  padding: 0.3rem 0.4rem;
}
</style>
