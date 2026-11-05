<template>
  <div class="space-y-4">
    <!-- Medical, Rehab & Attendant Care -->
    <div class="rounded-lg border border-surface-200 bg-surface-50 p-3">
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
            v-model="local.med_rehab_upgrade"
          />
          <label :for="`mr-${uid}-${opt.value}`" class="text-sm text-surface-700 cursor-pointer">{{
            opt.label
          }}</label>
        </div>
      </div>
      <div class="flex items-center gap-2">
        <Checkbox
          :input-id="`mr-cat-${uid}`"
          v-model="local.med_rehab_catastrophic"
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
          v-model="local.income_replacement"
          :options="incomeReplacementOpts"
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
          v-model="local.non_earner"
          :options="nonEarnerOpts"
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
          v-model="local.caregiver"
          :options="caregiverOpts"
          option-label="label"
          option-value="value"
          class="w-full"
        />
        <Select
          v-if="local.caregiver !== 'none'"
          v-model="local.caregiver_condition"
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
          v-model="local.lost_education"
          :options="lostEducationOpts"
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
          v-model="local.housekeeping"
          :options="housekeepingOpts"
          option-label="label"
          option-value="value"
          class="w-full"
        />
        <Select
          v-if="local.housekeeping !== 'none'"
          v-model="local.housekeeping_condition"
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
          v-model="local.death_benefit"
          :options="deathBenefitOpts"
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
          v-model="local.funeral"
          :options="funeralOpts"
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
          v-model="local.dependant_care"
          :options="dependantCareOpts"
          option-label="label"
          option-value="value"
          class="w-full"
        />
      </div>
    </div>

    <div class="flex flex-wrap gap-x-8 gap-y-2.5 pt-2 border-t border-surface-100">
      <div class="flex items-center gap-2">
        <Checkbox :input-id="`vis-${uid}`" v-model="local.visitors_expenses" :binary="true" />
        <label :for="`vis-${uid}`" class="text-sm text-surface-700 cursor-pointer"
          >Expense of Visitors</label
        >
      </div>
      <div class="flex items-center gap-2">
        <Checkbox :input-id="`items-${uid}`" v-model="local.personal_items" :binary="true" />
        <label :for="`items-${uid}`" class="text-sm text-surface-700 cursor-pointer"
          >Damage to Personal Items</label
        >
      </div>
      <div class="flex items-center gap-2">
        <Checkbox :input-id="`idx-${uid}`" v-model="local.indexation" :binary="true" />
        <label :for="`idx-${uid}`" class="text-sm text-surface-700 cursor-pointer"
          >Indexation Benefits</label
        >
      </div>
      <div class="flex items-center gap-2">
        <Checkbox :input-id="`o48-${uid}`" v-model="local.opcf48" :binary="true" />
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
import { type AccidentBenefitsOptions } from "@/services/autoPolicyApi";

const props = defineProps<{ modelValue: AccidentBenefitsOptions }>();
const emits = defineEmits<{ "update:modelValue": [AccidentBenefitsOptions] }>();

const uid = Math.random().toString(36).slice(2, 8);
const local = reactive<AccidentBenefitsOptions>({ ...props.modelValue });

watch(
  () => props.modelValue,
  (val) => {
    if (JSON.stringify(local) !== JSON.stringify(val)) Object.assign(local, val);
  },
);
watch(
  () => local.caregiver,
  (val) => {
    if (val === "none") local.caregiver_condition = null;
  },
);
watch(
  () => local.housekeeping,
  (val) => {
    if (val === "none") local.housekeeping_condition = null;
  },
);
watch(
  local,
  (val) => {
    if (JSON.stringify(val) !== JSON.stringify(props.modelValue))
      emits("update:modelValue", { ...val });
  },
  { deep: true },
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
