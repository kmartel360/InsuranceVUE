<template>
  <Card class="detail-card">
    <template #title
      ><span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
        >Multi-Peril Coverage</span
      ></template
    >
    <template #content>
      <div class="grid grid-cols-12 gap-4 pt-1">
        <!-- Contractor's Equipment Floater -->
        <div class="col-span-12">
          <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
            Contractor's Equipment Floater (CEF)
          </p>
        </div>
        <div class="col-span-12 sm:col-span-6 flex items-center gap-2 mt-1">
          <Checkbox inputId="cef_coverage" v-model="local.cef_coverage" binary />
          <label for="cef_coverage" class="text-sm text-surface-700 cursor-pointer"
            >Include CEF Coverage</label
          >
        </div>
        <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
          <Checkbox inputId="cef_rc" v-model="local.cef_rc" binary />
          <label for="cef_rc" class="text-sm text-surface-700 cursor-pointer"
            >Replacement Cost (RC)</label
          >
        </div>
        <div class="col-span-12 sm:col-span-4">
          <CurrencyField label="CEF Deductible" v-model="local.cef_deductible" />
        </div>
        <div class="col-span-12 sm:col-span-4">
          <CurrencyField label="CEF Limit" v-model="local.cef_limit" />
        </div>
        <div class="col-span-12 sm:col-span-4"></div>
        <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
          <Checkbox
            inputId="rented_borrowed_equipment"
            v-model="local.rented_borrowed_equipment"
            binary
          />
          <label for="rented_borrowed_equipment" class="text-sm text-surface-700 cursor-pointer"
            >Rented/Borrowed Equipment</label
          >
        </div>
        <div class="col-span-12 sm:col-span-6">
          <CurrencyField
            label="Rented/Borrowed Equipment Limit"
            v-model="local.rented_borrowed_equipment_limit"
          />
        </div>
        <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
          <Checkbox
            inputId="rental_charge_reimbursement"
            v-model="local.rental_charge_reimbursement"
            binary
          />
          <label for="rental_charge_reimbursement" class="text-sm text-surface-700 cursor-pointer"
            >Rental Charge Reimbursement</label
          >
        </div>
        <div class="col-span-12 sm:col-span-6">
          <CurrencyField
            label="Rental Charge Reimbursement Limit"
            v-model="local.rental_charge_reimbursement_limit"
          />
        </div>
        <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
          <Checkbox
            inputId="contractors_loss_income"
            v-model="local.contractors_loss_income"
            binary
          />
          <label for="contractors_loss_income" class="text-sm text-surface-700 cursor-pointer"
            >Contractor's Loss of Income</label
          >
        </div>
        <div class="col-span-12 sm:col-span-6">
          <CurrencyField
            label="Contractor's Loss of Income Limit"
            v-model="local.contractors_loss_income_limit"
          />
        </div>
        <div class="col-span-12 flex items-center gap-2">
          <Checkbox inputId="permission_rent_loan" v-model="local.permission_rent_loan" binary />
          <label for="permission_rent_loan" class="text-sm text-surface-700 cursor-pointer"
            >Permission to Rent or Loan Equipment</label
          >
        </div>

        <!-- Tool Floater -->
        <div class="col-span-12 mt-2">
          <Divider />
          <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
            Tool Floater
          </p>
        </div>
        <div class="col-span-12 sm:col-span-4 flex items-center gap-2 mt-1">
          <Checkbox inputId="tool_floater" v-model="local.tool_floater" binary />
          <label for="tool_floater" class="text-sm text-surface-700 cursor-pointer"
            >Include Tool Floater</label
          >
        </div>
        <template v-if="local.tool_floater">
          <div class="col-span-12 sm:col-span-3">
            <CurrencyField label="Under $1,500 Deductible" v-model="local.tf_under_deductible" />
          </div>
          <div class="col-span-12 sm:col-span-3">
            <CurrencyField label="Under $1,500 Limit" v-model="local.tf_under_limit" />
          </div>
          <div class="col-span-12 sm:col-span-3">
            <CurrencyField label="Over $1,500 Deductible" v-model="local.tf_over_deductible" />
          </div>
          <div class="col-span-12 sm:col-span-3">
            <CurrencyField label="Over $1,500 Limit" v-model="local.tf_over_limit" />
          </div>
        </template>

        <!-- Installation Floater -->
        <div class="col-span-12 mt-2">
          <Divider />
          <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
            Installation Floater
          </p>
        </div>
        <div class="col-span-12 sm:col-span-4 flex items-center gap-2 mt-1">
          <Checkbox inputId="installation_floater" v-model="local.installation_floater" binary />
          <label for="installation_floater" class="text-sm text-surface-700 cursor-pointer"
            >Include Installation Floater</label
          >
        </div>
        <template v-if="local.installation_floater">
          <div class="col-span-12 sm:col-span-3">
            <CurrencyField
              label="Project Deductible"
              v-model="local.installation_project_deductible"
            />
          </div>
          <div class="col-span-12 sm:col-span-3">
            <CurrencyField label="Project Limit" v-model="local.installation_project_limit" />
          </div>
          <div class="col-span-12 sm:col-span-3">
            <CurrencyField label="Transit Limit" v-model="local.installation_transit_limit" />
          </div>
          <div class="col-span-12 sm:col-span-3">
            <CurrencyField label="Other Limit" v-model="local.installation_other_limit" />
          </div>
        </template>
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
  cef_coverage: false,
  cef_rc: false,
  cef_deductible: null,
  cef_limit: null,
  rented_borrowed_equipment: false,
  rented_borrowed_equipment_limit: null,
  rental_charge_reimbursement: false,
  rental_charge_reimbursement_limit: null,
  contractors_loss_income: false,
  contractors_loss_income_limit: null,
  permission_rent_loan: false,
  tool_floater: false,
  tf_under_deductible: null,
  tf_under_limit: null,
  tf_over_deductible: null,
  tf_over_limit: null,
  installation_floater: false,
  installation_project_deductible: null,
  installation_project_limit: null,
  installation_transit_limit: null,
  installation_other_limit: null,
};

const local = useCategorySync(props, emit, DEFAULTS);
</script>
