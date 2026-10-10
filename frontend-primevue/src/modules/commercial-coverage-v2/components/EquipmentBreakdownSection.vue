<template>
  <Card class="detail-card">
    <template #title
      ><span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
        >Equipment Breakdown</span
      ></template
    >
    <template #content>
      <div class="grid grid-cols-12 gap-4 pt-1">
        <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
          <Checkbox
            inputId="eb_quote_broadest"
            v-model="local.equipment_breakdown_quote_broadest"
            binary
          />
          <label for="eb_quote_broadest" class="text-sm text-surface-700 cursor-pointer"
            >Quote Broadest Form Available</label
          >
        </div>
        <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
          <Checkbox
            inputId="eb_production_machinery"
            v-model="local.equipment_breakdown_production_machinery"
            binary
          />
          <label for="eb_production_machinery" class="text-sm text-surface-700 cursor-pointer"
            >Include Production Machinery</label
          >
        </div>
        <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
          <Checkbox
            inputId="eb_bi_follow_forms"
            v-model="local.equipment_breakdown_bi_follow_forms"
            binary
          />
          <label for="eb_bi_follow_forms" class="text-sm text-surface-700 cursor-pointer"
            >BI — Follow Property Form</label
          >
        </div>
        <div class="col-span-12 sm:col-span-4">
          <CurrencyField
            label="Equipment Breakdown Deductible"
            v-model="local.equipment_breakdown_deductible"
          />
        </div>
        <div class="col-span-12 sm:col-span-4">
          <CurrencyField label="Equipment Breakdown Limit" v-model="local.equipment_breakdown_limit" />
        </div>
      </div>
    </template>
  </Card>
</template>

<script setup lang="ts">
import Card from "primevue/card";
import Checkbox from "primevue/checkbox";
import CurrencyField from "./CurrencyField.vue";
import { useCategorySync } from "../composables/useCategorySync";

const props = defineProps<{ modelValue: Record<string, any> }>();
const emit = defineEmits<{ "update:modelValue": [value: Record<string, any>] }>();

const DEFAULTS: Record<string, any> = {
  equipment_breakdown_quote_broadest: false,
  equipment_breakdown_production_machinery: false,
  equipment_breakdown_bi_follow_forms: false,
  equipment_breakdown_deductible: null,
  equipment_breakdown_limit: null,
};

const local = useCategorySync(props, emit, DEFAULTS);
</script>
