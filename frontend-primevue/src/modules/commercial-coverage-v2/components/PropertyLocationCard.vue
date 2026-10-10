<template>
  <Card class="detail-card">
    <template #title>
      <div class="flex w-full items-center justify-between gap-2">
        <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
          >Location {{ index + 1 }}</span
        >
        <Button
          icon="pi pi-trash"
          text
          rounded
          severity="danger"
          size="small"
          aria-label="Remove location"
          @click="$emit('remove')"
        />
      </div>
    </template>
    <template #content>
      <div class="grid grid-cols-12 gap-4 pt-1">
        <!-- Address -->
        <div class="col-span-12 sm:col-span-6">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Address</label
          >
          <InputText v-model="local.address_line1" class="w-full" />
        </div>
        <div class="col-span-12 sm:col-span-3">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >City</label
          >
          <InputText v-model="local.city" class="w-full" />
        </div>
        <div class="col-span-6 sm:col-span-2">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Province</label
          >
          <InputText v-model="local.province" class="w-full" />
        </div>
        <div class="col-span-6 sm:col-span-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Postal Code</label
          >
          <InputText v-model="local.postal_code" class="w-full" />
        </div>

        <!-- Coverage options -->
        <div class="col-span-12 mt-2">
          <Divider />
          <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
            Coverage Options
          </p>
        </div>
        <div
          v-for="opt in propertyOptions"
          :key="opt.key"
          class="col-span-12 sm:col-span-6 md:col-span-4"
        >
          <div class="flex items-center gap-2">
            <Checkbox :inputId="`${opt.key}_${index}`" v-model="local[opt.key]" binary />
            <label :for="`${opt.key}_${index}`" class="text-sm text-surface-700 cursor-pointer">{{
              opt.label
            }}</label>
          </div>
        </div>

        <!-- Building -->
        <div class="col-span-12 mt-2">
          <Divider />
          <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
            Building
          </p>
        </div>
        <div class="col-span-12 sm:col-span-4 flex items-center gap-2 mt-1">
          <Checkbox :inputId="`building_coverage_${index}`" v-model="local.building_coverage" binary />
          <label :for="`building_coverage_${index}`" class="text-sm text-surface-700 cursor-pointer"
            >Include Building Coverage</label
          >
        </div>
        <div class="col-span-12 sm:col-span-4">
          <CurrencyField label="Building Deductible" v-model="local.building_deductible" />
        </div>
        <div class="col-span-12 sm:col-span-4">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Co-insurance %</label
          >
          <InputText v-model="local.building_coinsurance" class="w-full" placeholder="e.g. 80%" />
        </div>
        <div class="col-span-12 sm:col-span-4">
          <CurrencyField label="Building Limit" v-model="local.building_limit" />
        </div>

        <!-- Contents -->
        <div class="col-span-12 mt-2">
          <Divider />
          <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
            Contents
          </p>
        </div>
        <div class="col-span-12 sm:col-span-4 flex items-center gap-2 mt-1">
          <Checkbox :inputId="`contents_coverage_${index}`" v-model="local.contents_coverage" binary />
          <label :for="`contents_coverage_${index}`" class="text-sm text-surface-700 cursor-pointer"
            >Include Contents Coverage</label
          >
        </div>
        <div class="col-span-12 sm:col-span-4">
          <CurrencyField label="Contents Deductible" v-model="local.contents_deductible" />
        </div>
        <div class="col-span-12 sm:col-span-4">
          <CurrencyField label="Equipment Limit" v-model="local.equipment_limit" />
        </div>
        <div class="col-span-12 sm:col-span-4">
          <CurrencyField
            label="Tenant's Improvements Limit"
            v-model="local.tenants_improvements_limit"
          />
        </div>
        <div class="col-span-12 sm:col-span-4">
          <CurrencyField label="Stock ACV Limit" v-model="local.stock_acv_limit" />
        </div>
        <div class="col-span-12 sm:col-span-4">
          <CurrencyField label="Customer's Goods Limit" v-model="local.customers_goods_limit" />
        </div>
        <div class="col-span-12 sm:col-span-4">
          <CurrencyField label="Contents Total" v-model="local.contents_total" />
        </div>

        <!-- Condo -->
        <div class="col-span-12 mt-2">
          <Divider />
          <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
            Condo Coverage
          </p>
        </div>
        <div class="col-span-12 sm:col-span-4 flex items-center gap-2 mt-1">
          <Checkbox :inputId="`condo_coverage_${index}`" v-model="local.condo_coverage" binary />
          <label :for="`condo_coverage_${index}`" class="text-sm text-surface-700 cursor-pointer"
            >Include Condo Coverage</label
          >
        </div>
        <template v-if="local.condo_coverage">
          <div class="col-span-12 sm:col-span-3">
            <CurrencyField label="Unit A Deductible" v-model="local.condo_a_deductible" />
          </div>
          <div class="col-span-12 sm:col-span-3">
            <CurrencyField label="Unit A Limit" v-model="local.condo_a_limit" />
          </div>
          <div class="col-span-12 sm:col-span-3">
            <CurrencyField label="Unit B Deductible" v-model="local.condo_b_deductible" />
          </div>
          <div class="col-span-12 sm:col-span-3">
            <CurrencyField label="Unit B Limit" v-model="local.condo_b_limit" />
          </div>
          <div class="col-span-12 sm:col-span-3">
            <CurrencyField label="Unit C Deductible" v-model="local.condo_c_deductible" />
          </div>
          <div class="col-span-12 sm:col-span-3">
            <CurrencyField label="Unit C Limit" v-model="local.condo_c_limit" />
          </div>
        </template>

        <!-- EDP -->
        <div class="col-span-12 mt-2">
          <Divider />
          <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
            Electronic Data Processing (EDP)
          </p>
        </div>
        <div class="col-span-12 sm:col-span-4 flex items-center gap-2 mt-1">
          <Checkbox :inputId="`edp_coverage_${index}`" v-model="local.edp_coverage" binary />
          <label :for="`edp_coverage_${index}`" class="text-sm text-surface-700 cursor-pointer"
            >Include EDP Coverage</label
          >
        </div>
        <template v-if="local.edp_coverage">
          <div class="col-span-12 sm:col-span-4">
            <CurrencyField label="EDP Deductible" v-model="local.edp_deductible" />
          </div>
          <div class="col-span-12 sm:col-span-4">
            <CurrencyField label="EDP Limit" v-model="local.edp_limit" />
          </div>
          <div class="col-span-12 flex items-center gap-2">
            <Checkbox
              :inputId="`off_premises_laptops_${index}`"
              v-model="local.off_premises_laptops"
              binary
            />
            <label
              :for="`off_premises_laptops_${index}`"
              class="text-sm text-surface-700 cursor-pointer"
              >Off-Premises Laptops</label
            >
          </div>
          <template v-if="local.off_premises_laptops">
            <div class="col-span-12 sm:col-span-4">
              <label
                class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                >Number of Laptops</label
              >
              <InputNumber
                v-model="local.number_of_laptops"
                class="w-full"
                inputClass="w-full"
                :min="0"
                :useGrouping="false"
              />
            </div>
            <div class="col-span-12 sm:col-span-4">
              <CurrencyField label="Laptop Value" v-model="local.laptop_value" />
            </div>
          </template>
        </template>

        <!-- Sign Floater -->
        <div class="col-span-12 mt-2">
          <Divider />
          <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
            Sign Floater
          </p>
        </div>
        <div class="col-span-12 sm:col-span-4 flex items-center gap-2 mt-1">
          <Checkbox :inputId="`sign_floater_${index}`" v-model="local.sign_floater" binary />
          <label :for="`sign_floater_${index}`" class="text-sm text-surface-700 cursor-pointer"
            >Include Sign Floater</label
          >
        </div>
        <template v-if="local.sign_floater">
          <div class="col-span-12 sm:col-span-4">
            <CurrencyField label="Sign Floater Deductible" v-model="local.sign_floater_deductible" />
          </div>
          <div class="col-span-12 sm:col-span-4">
            <CurrencyField label="Sign Floater Limit" v-model="local.sign_floater_limit" />
          </div>
        </template>
      </div>
    </template>
  </Card>
</template>

<script setup lang="ts">
import Card from "primevue/card";
import Button from "primevue/button";
import Checkbox from "primevue/checkbox";
import InputText from "primevue/inputtext";
import InputNumber from "primevue/inputnumber";
import Divider from "primevue/divider";
import CurrencyField from "./CurrencyField.vue";
import { useCategorySync } from "../composables/useCategorySync";

const props = defineProps<{ modelValue: Record<string, any>; index: number }>();
const emit = defineEmits<{
  "update:modelValue": [value: Record<string, any>];
  remove: [];
}>();

const propertyOptions = [
  { key: "broad_form_all_risk", label: "Broad Form / All Risk" },
  { key: "named_perils", label: "Named Perils" },
  { key: "actual_cash_value", label: "Actual Cash Value (ACV)" },
  { key: "replacement_cost", label: "Replacement Cost (RC)" },
  { key: "delete_same_site_clause", label: "Delete Same Site Clause" },
  { key: "sewer_backup", label: "Sewer Backup" },
  { key: "flood", label: "Flood" },
  { key: "earthquake", label: "Earthquake" },
  { key: "blanket_coverage", label: "Blanket Coverage" },
  { key: "stated_amount_waiver", label: "Stated Amount Waiver of Co-insurance" },
  { key: "bylaws", label: "Bylaws" },
  { key: "extension_endorsement", label: "Extension Endorsement" },
];

const DEFAULTS: Record<string, any> = {
  address_line1: "",
  city: "",
  province: "",
  postal_code: "",
  broad_form_all_risk: false,
  named_perils: false,
  actual_cash_value: false,
  replacement_cost: false,
  delete_same_site_clause: false,
  sewer_backup: false,
  flood: false,
  earthquake: false,
  blanket_coverage: false,
  stated_amount_waiver: false,
  bylaws: false,
  extension_endorsement: false,
  building_coverage: false,
  building_deductible: null,
  building_coinsurance: "",
  building_limit: null,
  contents_coverage: false,
  contents_deductible: null,
  equipment_limit: null,
  tenants_improvements_limit: null,
  stock_acv_limit: null,
  customers_goods_limit: null,
  contents_total: null,
  condo_coverage: false,
  condo_a_deductible: null,
  condo_a_limit: null,
  condo_b_deductible: null,
  condo_b_limit: null,
  condo_c_deductible: null,
  condo_c_limit: null,
  edp_coverage: false,
  edp_deductible: null,
  edp_limit: null,
  off_premises_laptops: false,
  number_of_laptops: null,
  laptop_value: null,
  sign_floater: false,
  sign_floater_deductible: null,
  sign_floater_limit: null,
};

const local = useCategorySync(props, emit, DEFAULTS);
</script>
