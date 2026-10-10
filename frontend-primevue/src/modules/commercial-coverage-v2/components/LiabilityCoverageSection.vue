<template>
  <Card class="detail-card">
    <template #title
      ><span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
        >Liability Coverage</span
      ></template
    >
    <template #content>
      <div class="grid grid-cols-12 gap-4 pt-1">
        <!-- Core limits + bundled-item confirmations — not asked on the application,
             carriers bundle these silently; staff confirm/uncheck here. No matching
             FormComponent field, kept hard-coded. -->
        <div class="col-span-12">
          <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
            Core Limits
          </p>
        </div>
        <div class="col-span-12 sm:col-span-4">
          <CurrencyField label="General Aggregate" v-model="local.general_aggregate" />
        </div>
        <div class="col-span-12 sm:col-span-4">
          <CurrencyField label="Each Occurrence" v-model="local.each_occurrence" />
        </div>
        <div class="col-span-12 sm:col-span-4">
          <CurrencyField
            label="Products &amp; Completed Operations Aggregate"
            v-model="local.products_and_completed_operations_aggregate"
          />
        </div>
        <div class="col-span-12 sm:col-span-4">
          <CurrencyField label="Medical Payments" v-model="local.medical_payments" />
        </div>
        <div class="col-span-12 sm:col-span-4">
          <CurrencyField label="Tenants Legal Liability" v-model="local.tenants_legal_liability" />
        </div>

        <div class="col-span-12 mt-2">
          <Divider />
          <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
            Bundled Items
          </p>
        </div>
        <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
          <Checkbox
            inputId="personal_advertising_injury_included"
            v-model="local.personal_advertising_injury_included"
            binary
          />
          <label
            for="personal_advertising_injury_included"
            class="text-sm text-surface-700 cursor-pointer"
            >Personal &amp; Advertising Injury Included</label
          >
        </div>
        <div class="col-span-12 sm:col-span-6">
          <CurrencyField
            label="Personal &amp; Advertising Injury Liability"
            v-model="local.personal_and_advertising_injury_liability"
          />
        </div>
        <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
          <Checkbox
            inputId="pollution_liability_included"
            v-model="local.pollution_liability_included"
            binary
          />
          <label for="pollution_liability_included" class="text-sm text-surface-700 cursor-pointer"
            >Pollution Liability Included</label
          >
        </div>
        <div class="col-span-12 sm:col-span-6">
          <CurrencyField label="Pollution Liability" v-model="local.pollution_liability" />
        </div>
        <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
          <Checkbox
            inputId="non_owned_automobile_included"
            v-model="local.non_owned_automobile_included"
            binary
          />
          <label for="non_owned_automobile_included" class="text-sm text-surface-700 cursor-pointer"
            >Non-Owned Automobile Included</label
          >
        </div>
        <div class="col-span-12 sm:col-span-6">
          <CurrencyField label="Non-Owned Automobiles" v-model="local.non_owned_automobiles" />
        </div>
        <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
          <Checkbox
            inputId="hired_automobile_included"
            v-model="local.hired_automobile_included"
            binary
          />
          <label for="hired_automobile_included" class="text-sm text-surface-700 cursor-pointer"
            >Hired Automobile Included</label
          >
        </div>
        <div class="col-span-12 sm:col-span-6">
          <CurrencyField label="Hired Automobiles" v-model="local.hired_automobiles" />
        </div>

        <!-- Schema-driven fields — mirrors FormComponent 358 (commercial_liability_coverage),
             live-fetched so admin edits in Component Editor propagate automatically. -->
        <div class="col-span-12 mt-2">
          <Divider />
        </div>
        <div v-if="loading" class="col-span-12 text-sm text-surface-400">Loading fields…</div>
        <div v-else-if="error" class="col-span-12 text-sm text-red-500">{{ error }}</div>
        <div v-else-if="schema" class="col-span-12">
          <DynamicForm :schema="schema" v-model="local" />
        </div>
      </div>
    </template>
  </Card>
</template>

<script setup lang="ts">
import Card from "primevue/card";
import Checkbox from "primevue/checkbox";
import Divider from "primevue/divider";
import CurrencyField from "./CurrencyField.vue";
import DynamicForm from "@/components/wizard/DynamicForm.vue";
import { useCategorySync } from "../composables/useCategorySync";
import { useFormComponentSchema } from "../composables/useFormComponentSchema";

const props = defineProps<{ modelValue: Record<string, any> }>();
const emit = defineEmits<{ "update:modelValue": [value: Record<string, any>] }>();

const { schema, loading, error } = useFormComponentSchema(358);

const DEFAULTS: Record<string, any> = {
  general_aggregate: null,
  each_occurrence: null,
  products_and_completed_operations_aggregate: null,
  medical_payments: null,
  tenants_legal_liability: null,
  personal_advertising_injury_included: true,
  personal_and_advertising_injury_liability: null,
  pollution_liability_included: true,
  pollution_liability: null,
  non_owned_automobile_included: true,
  non_owned_automobiles: null,
  hired_automobile_included: true,
  hired_automobiles: null,
};

const local = useCategorySync(props, emit, DEFAULTS);
</script>
