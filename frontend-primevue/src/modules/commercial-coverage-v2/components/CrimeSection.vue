<template>
  <Card class="detail-card">
    <template #title
      ><span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
        >Crime Coverage</span
      ></template
    >
    <template #content>
      <div class="grid grid-cols-12 gap-4 pt-1">
        <div class="col-span-12">
          <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
            Form Type
          </p>
        </div>
        <div class="col-span-12 sm:col-span-4 flex items-center gap-2">
          <Checkbox inputId="crime_comprehensive_3d" v-model="local.crime_comprehensive_3d" binary />
          <label for="crime_comprehensive_3d" class="text-sm text-surface-700 cursor-pointer"
            >Comprehensive 3D</label
          >
        </div>
        <div class="col-span-12 sm:col-span-4 flex items-center gap-2">
          <Checkbox inputId="crime_form_a" v-model="local.crime_form_a" binary />
          <label for="crime_form_a" class="text-sm text-surface-700 cursor-pointer"
            >Form A — Blanket Coverage</label
          >
        </div>
        <div class="col-span-12 sm:col-span-4 flex items-center gap-2">
          <Checkbox inputId="crime_form_b" v-model="local.crime_form_b" binary />
          <label for="crime_form_b" class="text-sm text-surface-700 cursor-pointer"
            >Form B — Scheduled Coverage</label
          >
        </div>
        <div class="col-span-12 flex items-center gap-2">
          <Checkbox
            inputId="crime_third_party_client"
            v-model="local.crime_third_party_client"
            binary
          />
          <label for="crime_third_party_client" class="text-sm text-surface-700 cursor-pointer"
            >Third Party / Client Extension</label
          >
        </div>

        <div class="col-span-12 mt-2">
          <Divider />
          <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
            Section #1 — Employee Dishonesty
          </p>
        </div>
        <div class="col-span-12 sm:col-span-4">
          <CurrencyField label="Section 1 Deductible" v-model="local.crime_section_1_deductible" />
        </div>
        <div class="col-span-12 sm:col-span-4">
          <CurrencyField
            label="Section 1 Limit (Employee Dishonesty)"
            v-model="local.crime_section_1_employee_dishonesty"
          />
        </div>
        <div class="col-span-12 sm:col-span-4">
          <CurrencyField
            label="Third Party/Client Extension"
            v-model="local.crime_third_party_client_extension"
          />
        </div>

        <div class="col-span-12 mt-2">
          <Divider />
          <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
            Section #2 — Loss Inside the Premises
          </p>
        </div>
        <div class="col-span-12 sm:col-span-4">
          <CurrencyField label="Section 2 Deductible" v-model="local.crime_section_2_deductible" />
        </div>
        <div class="col-span-12 sm:col-span-4">
          <CurrencyField label="Section 2 Limit" v-model="local.crime_section_2_loss_inside" />
        </div>

        <div class="col-span-12 mt-2">
          <Divider />
          <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
            Section #3 — Loss Outside the Premises
          </p>
        </div>
        <div class="col-span-12 sm:col-span-4">
          <CurrencyField label="Section 3 Deductible" v-model="local.crime_section_3_deductible" />
        </div>
        <div class="col-span-12 sm:col-span-4">
          <CurrencyField label="Section 3 Limit" v-model="local.crime_section_3_loss_outside" />
        </div>

        <div class="col-span-12 mt-2">
          <Divider />
          <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
            Section #4 — Money Orders &amp; Counterfeit Currency
          </p>
        </div>
        <div class="col-span-12 sm:col-span-4">
          <CurrencyField label="Section 4 Deductible" v-model="local.crime_section_4_deductible" />
        </div>
        <div class="col-span-12 sm:col-span-4">
          <CurrencyField label="Section 4 Limit" v-model="local.crime_section_4_money_orders" />
        </div>

        <div class="col-span-12 mt-2">
          <Divider />
          <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
            Section #5 — Depositor's Forgery
          </p>
        </div>
        <div class="col-span-12 sm:col-span-4">
          <CurrencyField label="Section 5 Deductible" v-model="local.crime_section_5_deductible" />
        </div>
        <div class="col-span-12 sm:col-span-4">
          <CurrencyField
            label="Section 5 Limit"
            v-model="local.crime_section_5_depositors_forgery"
          />
        </div>

        <div class="col-span-12 mt-2">
          <Divider />
          <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
            Social Engineering Fraud
          </p>
        </div>
        <div class="col-span-12 sm:col-span-4">
          <CurrencyField
            label="Social Engineering Deductible"
            v-model="local.crime_social_engineering_deductible"
          />
        </div>
        <div class="col-span-12 sm:col-span-4">
          <CurrencyField
            label="Social Engineering Limit"
            v-model="local.crime_social_engineering_fraud"
          />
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
import { useCategorySync } from "../composables/useCategorySync";

const props = defineProps<{ modelValue: Record<string, any> }>();
const emit = defineEmits<{ "update:modelValue": [value: Record<string, any>] }>();

const DEFAULTS: Record<string, any> = {
  crime_comprehensive_3d: false,
  crime_form_a: false,
  crime_form_b: false,
  crime_third_party_client: false,
  crime_section_1_deductible: null,
  crime_section_1_employee_dishonesty: null,
  crime_third_party_client_extension: null,
  crime_section_2_deductible: null,
  crime_section_2_loss_inside: null,
  crime_section_3_deductible: null,
  crime_section_3_loss_outside: null,
  crime_section_4_deductible: null,
  crime_section_4_money_orders: null,
  crime_section_5_deductible: null,
  crime_section_5_depositors_forgery: null,
  crime_social_engineering_deductible: null,
  crime_social_engineering_fraud: null,
};

const local = useCategorySync(props, emit, DEFAULTS);
</script>
