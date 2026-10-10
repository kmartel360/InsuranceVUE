<template>
  <Card class="detail-card">
    <template #title
      ><span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
        >Business Interruption</span
      ></template
    >
    <template #content>
      <div class="grid grid-cols-12 gap-4 pt-1">
        <!-- ALS -->
        <div class="col-span-12">
          <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
            Actual Loss Sustained (ALS)
          </p>
          <p class="text-sm text-surface-500 mb-3">
            No predetermined limit; insurer pays actual financial loss for specified period.
          </p>
        </div>
        <div class="col-span-12 sm:col-span-4 flex items-center gap-2">
          <Checkbox inputId="als_profits" v-model="local.als_profits" binary />
          <label for="als_profits" class="text-sm text-surface-700 cursor-pointer"
            >ALS — Gross Profits</label
          >
        </div>
        <template v-if="local.als_profits">
          <div class="col-span-12 sm:col-span-8 flex gap-6">
            <div v-for="m in ['12', '18', '24']" :key="m" class="flex items-center gap-2">
              <RadioButton :inputId="`als_${m}`" v-model="alsMonths" :value="m" />
              <label :for="`als_${m}`" class="text-sm text-surface-700 cursor-pointer"
                >{{ m }} Months</label
              >
            </div>
          </div>
          <div class="col-span-12 flex items-center gap-2">
            <Checkbox
              inputId="als_include_ordinary_payroll"
              v-model="local.als_include_ordinary_payroll"
              binary
            />
            <label for="als_include_ordinary_payroll" class="text-sm text-surface-700 cursor-pointer"
              >Include Ordinary Payroll</label
            >
          </div>
          <div v-if="!local.als_include_ordinary_payroll" class="col-span-12 flex gap-4">
            <div class="flex items-center gap-2">
              <Checkbox inputId="als_payroll_90_days" v-model="local.als_payroll_90_days" binary />
              <label for="als_payroll_90_days" class="text-sm text-surface-700 cursor-pointer"
                >90 Days Payroll</label
              >
            </div>
            <div class="flex items-center gap-2">
              <Checkbox
                inputId="als_payroll_180_days"
                v-model="local.als_payroll_180_days"
                binary
              />
              <label for="als_payroll_180_days" class="text-sm text-surface-700 cursor-pointer"
                >180 Days Payroll</label
              >
            </div>
          </div>
          <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
            <Checkbox
              inputId="als_off_premises_utilities"
              v-model="local.als_off_premises_utilities"
              binary
            />
            <label for="als_off_premises_utilities" class="text-sm text-surface-700 cursor-pointer"
              >Off-Premises Utilities</label
            >
          </div>
          <div class="col-span-12 sm:col-span-6">
            <CurrencyField
              label="Off-Premises Utilities Limit"
              v-model="local.als_off_premises_utilities_limit"
            />
          </div>
          <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
            <Checkbox
              inputId="als_contingent_recipient"
              v-model="local.als_contingent_recipient"
              binary
            />
            <label for="als_contingent_recipient" class="text-sm text-surface-700 cursor-pointer"
              >Contingent BI — Recipient</label
            >
          </div>
          <div class="col-span-12 sm:col-span-6">
            <CurrencyField
              label="Contingent Recipient Limit"
              v-model="local.als_contingent_recipient_limit"
            />
          </div>
          <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
            <Checkbox
              inputId="als_contingent_contributing"
              v-model="local.als_contingent_contributing"
              binary
            />
            <label for="als_contingent_contributing" class="text-sm text-surface-700 cursor-pointer"
              >Contingent BI — Contributing</label
            >
          </div>
          <div class="col-span-12 sm:col-span-6">
            <CurrencyField
              label="Contingent Contributing Limit"
              v-model="local.als_contingent_contributing_limit"
            />
          </div>
        </template>

        <!-- Specified Limit -->
        <div class="col-span-12 mt-2">
          <Divider />
          <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
            Specified Limit
          </p>
          <p class="text-sm text-surface-500 mb-3">
            A predetermined maximum amount is set at policy inception.
          </p>
        </div>
        <div class="col-span-12 sm:col-span-4 flex items-center gap-2">
          <Checkbox inputId="specified_profits" v-model="local.specified_profits" binary />
          <label for="specified_profits" class="text-sm text-surface-700 cursor-pointer"
            >Specified — Gross Profits</label
          >
        </div>
        <template v-if="local.specified_profits">
          <div class="col-span-12 sm:col-span-8 flex gap-6">
            <div v-for="m in ['12', '18', '24']" :key="m" class="flex items-center gap-2">
              <RadioButton :inputId="`specified_${m}`" v-model="specifiedMonths" :value="m" />
              <label :for="`specified_${m}`" class="text-sm text-surface-700 cursor-pointer"
                >{{ m }} Months</label
              >
            </div>
          </div>
          <div class="col-span-12 sm:col-span-4">
            <CurrencyField label="Specified Limit" v-model="local.specified_limit" />
          </div>
          <div class="col-span-12 flex items-center gap-2">
            <Checkbox
              inputId="specified_include_ordinary_payroll"
              v-model="local.specified_include_ordinary_payroll"
              binary
            />
            <label
              for="specified_include_ordinary_payroll"
              class="text-sm text-surface-700 cursor-pointer"
              >Include Ordinary Payroll</label
            >
          </div>
          <div
            v-if="!local.specified_include_ordinary_payroll"
            class="col-span-12 grid grid-cols-12 gap-4"
          >
            <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
              <Checkbox
                inputId="specified_payroll_90_days"
                v-model="local.specified_payroll_90_days"
                binary
              />
              <label for="specified_payroll_90_days" class="text-sm text-surface-700 cursor-pointer"
                >90 Days Payroll</label
              >
            </div>
            <div class="col-span-12 sm:col-span-6">
              <CurrencyField
                label="90-Day Payroll Limit"
                v-model="local.specified_payroll_90_days_limit"
              />
            </div>
            <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
              <Checkbox
                inputId="specified_payroll_180_days"
                v-model="local.specified_payroll_180_days"
                binary
              />
              <label
                for="specified_payroll_180_days"
                class="text-sm text-surface-700 cursor-pointer"
                >180 Days Payroll</label
              >
            </div>
            <div class="col-span-12 sm:col-span-6">
              <CurrencyField
                label="180-Day Payroll Limit"
                v-model="local.specified_payroll_180_days_limit"
              />
            </div>
          </div>
          <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
            <Checkbox
              inputId="specified_off_premises_utilities"
              v-model="local.specified_off_premises_utilities"
              binary
            />
            <label
              for="specified_off_premises_utilities"
              class="text-sm text-surface-700 cursor-pointer"
              >Off-Premises Utilities</label
            >
          </div>
          <div class="col-span-12 sm:col-span-6">
            <CurrencyField
              label="Off-Premises Utilities Limit"
              v-model="local.specified_off_premises_utilities_limit"
            />
          </div>
          <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
            <Checkbox
              inputId="specified_contingent_contributing"
              v-model="local.specified_contingent_contributing"
              binary
            />
            <label
              for="specified_contingent_contributing"
              class="text-sm text-surface-700 cursor-pointer"
              >Contingent Contributing</label
            >
          </div>
          <div class="col-span-12 sm:col-span-6">
            <CurrencyField
              label="Contingent Contributing Limit"
              v-model="local.specified_contingent_contributing_limit"
            />
          </div>
          <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
            <Checkbox inputId="specified_gross_rent" v-model="local.specified_gross_rent" binary />
            <label for="specified_gross_rent" class="text-sm text-surface-700 cursor-pointer"
              >Gross Rent</label
            >
          </div>
          <div class="col-span-12 sm:col-span-6">
            <CurrencyField label="Gross Rent Limit" v-model="local.specified_gross_rent_limit" />
          </div>
          <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
            <Checkbox
              inputId="specified_extra_expense"
              v-model="local.specified_extra_expense"
              binary
            />
            <label for="specified_extra_expense" class="text-sm text-surface-700 cursor-pointer"
              >Extra Expense</label
            >
          </div>
          <div class="col-span-12 sm:col-span-6">
            <CurrencyField
              label="Extra Expense Limit"
              v-model="local.specified_extra_expense_limit"
            />
          </div>
        </template>
      </div>
    </template>
  </Card>
</template>

<script setup lang="ts">
import { computed } from "vue";
import Card from "primevue/card";
import Checkbox from "primevue/checkbox";
import RadioButton from "primevue/radiobutton";
import Divider from "primevue/divider";
import CurrencyField from "./CurrencyField.vue";
import { useCategorySync } from "../composables/useCategorySync";

const props = defineProps<{ modelValue: Record<string, any> }>();
const emit = defineEmits<{ "update:modelValue": [value: Record<string, any>] }>();

const DEFAULTS: Record<string, any> = {
  als_profits: false,
  als_12_months: true,
  als_18_months: false,
  als_24_months: false,
  als_include_ordinary_payroll: true,
  als_payroll_90_days: false,
  als_payroll_180_days: false,
  als_off_premises_utilities: false,
  als_off_premises_utilities_limit: null,
  als_contingent_recipient: false,
  als_contingent_recipient_limit: null,
  als_contingent_contributing: false,
  als_contingent_contributing_limit: null,
  specified_profits: false,
  specified_12_months: true,
  specified_18_months: false,
  specified_24_months: false,
  specified_limit: null,
  specified_include_ordinary_payroll: true,
  specified_payroll_90_days: false,
  specified_payroll_90_days_limit: null,
  specified_payroll_180_days: false,
  specified_payroll_180_days_limit: null,
  specified_off_premises_utilities: false,
  specified_off_premises_utilities_limit: null,
  specified_contingent_contributing: false,
  specified_contingent_contributing_limit: null,
  specified_gross_rent: false,
  specified_gross_rent_limit: null,
  specified_extra_expense: false,
  specified_extra_expense_limit: null,
};

const local = useCategorySync(props, emit, DEFAULTS);

const alsMonths = computed<string>({
  get() {
    if (local.value.als_24_months) return "24";
    if (local.value.als_18_months) return "18";
    if (local.value.als_12_months) return "12";
    return "12";
  },
  set(v) {
    local.value.als_12_months = v === "12";
    local.value.als_18_months = v === "18";
    local.value.als_24_months = v === "24";
  },
});

const specifiedMonths = computed<string>({
  get() {
    if (local.value.specified_24_months) return "24";
    if (local.value.specified_18_months) return "18";
    if (local.value.specified_12_months) return "12";
    return "12";
  },
  set(v) {
    local.value.specified_12_months = v === "12";
    local.value.specified_18_months = v === "18";
    local.value.specified_24_months = v === "24";
  },
});
</script>
