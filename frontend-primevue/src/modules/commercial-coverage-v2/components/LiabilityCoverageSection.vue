<template>
  <Card class="detail-card">
    <template #title
      ><span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
        >Liability Coverage</span
      ></template
    >
    <template #content>
      <div class="grid grid-cols-12 gap-4 pt-1">
        <!-- Core limits (legacy minimal set) -->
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

        <!-- Bundled-item toggles -->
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

        <!-- CGL -->
        <div class="col-span-12 mt-2">
          <Divider />
          <p class="text-sm font-semibold text-surface-800 mb-1">
            Commercial General Liability (Occurrence Form)
          </p>
          <p class="text-sm text-surface-500 mb-3">
            Covers negligence causing bodily injury or property damage to third parties.
          </p>
        </div>
        <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
          <Checkbox inputId="cgl_occurrence_form" v-model="local.cgl_occurrence_form" binary />
          <label for="cgl_occurrence_form" class="text-sm text-surface-700 cursor-pointer"
            >CGL Occurrence Form</label
          >
        </div>
        <div class="col-span-12 sm:col-span-3 flex items-center gap-2">
          <Checkbox inputId="property_damage_only" v-model="local.property_damage_only" binary />
          <label for="property_damage_only" class="text-sm text-surface-700 cursor-pointer"
            >Property Damage Only</label
          >
        </div>
        <div class="col-span-12 sm:col-span-3 flex items-center gap-2">
          <Checkbox inputId="combined_pd_bi" v-model="local.combined_pd_bi" binary />
          <label for="combined_pd_bi" class="text-sm text-surface-700 cursor-pointer"
            >Combined PD &amp; BI</label
          >
        </div>
        <div class="col-span-12 sm:col-span-4">
          <CurrencyField label="CGL Deductible" v-model="local.cgl_deductible" />
        </div>
        <div class="col-span-12 sm:col-span-4">
          <CurrencyField label="CGL Limit" v-model="local.cgl_limit" />
        </div>

        <!-- Tenant's Legal Liability -->
        <div class="col-span-12 mt-2">
          <Divider />
          <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
            Tenant's Legal Liability
          </p>
        </div>
        <div class="col-span-12 sm:col-span-4">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Square Footage Occupied</label
          >
          <InputNumber
            v-model="local.tenants_legal_sq_footage"
            class="w-full"
            inputClass="w-full"
            suffix=" sq ft"
            :useGrouping="true"
            :minFractionDigits="0"
            :maxFractionDigits="0"
          />
        </div>
        <div class="col-span-12 sm:col-span-4">
          <CurrencyField label="Tenant's Legal Deductible" v-model="local.tenants_legal_deductible" />
        </div>
        <div class="col-span-12 sm:col-span-4">
          <CurrencyField label="Tenant's Legal Limit" v-model="local.tenants_legal_limit" />
        </div>

        <!-- Extensions to request -->
        <div class="col-span-12 mt-2">
          <Divider />
          <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
            Extensions to Request
          </p>
        </div>
        <div class="col-span-12 sm:col-span-4 flex items-center gap-2">
          <Checkbox inputId="notice_30_days" v-model="local.notice_30_days" binary />
          <label for="notice_30_days" class="text-sm text-surface-700 cursor-pointer"
            >30 Days Notice of Cancellation</label
          >
        </div>
        <div class="col-span-12 sm:col-span-4 flex items-center gap-2">
          <Checkbox inputId="notice_60_days" v-model="local.notice_60_days" binary />
          <label for="notice_60_days" class="text-sm text-surface-700 cursor-pointer"
            >60 Days Notice of Cancellation</label
          >
        </div>
        <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
          <Checkbox inputId="hold_harmless_clause" v-model="local.hold_harmless_clause" binary />
          <label for="hold_harmless_clause" class="text-sm text-surface-700 cursor-pointer"
            >Hold Harmless Clause — In favour of</label
          >
        </div>
        <div class="col-span-12 sm:col-span-6">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Entity Name</label
          >
          <InputText v-model="local.hold_harmless_in_favour_of" class="w-full" />
        </div>
        <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
          <Checkbox inputId="waiver_of_subrogation" v-model="local.waiver_of_subrogation" binary />
          <label for="waiver_of_subrogation" class="text-sm text-surface-700 cursor-pointer"
            >Waiver of Subrogation — In favour of</label
          >
        </div>
        <div class="col-span-12 sm:col-span-6">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Entity Name</label
          >
          <InputText v-model="local.waiver_subrogation_in_favour_of" class="w-full" />
        </div>
        <div class="col-span-12 sm:col-span-4 flex items-center gap-2">
          <Checkbox inputId="employers_bodily_injury" v-model="local.employers_bodily_injury" binary />
          <label for="employers_bodily_injury" class="text-sm text-surface-700 cursor-pointer"
            >Employers' Bodily Injury</label
          >
        </div>
        <div class="col-span-12 sm:col-span-4 flex items-center gap-2">
          <Checkbox
            inputId="voluntary_compensation"
            v-model="local.voluntary_compensation"
            binary
          />
          <label for="voluntary_compensation" class="text-sm text-surface-700 cursor-pointer"
            >Voluntary Compensation for Employees</label
          >
        </div>
        <div class="col-span-12 sm:col-span-4 flex items-center gap-2">
          <Checkbox inputId="employee_benefits_eo" v-model="local.employee_benefits_eo" binary />
          <label for="employee_benefits_eo" class="text-sm text-surface-700 cursor-pointer"
            >Employee Benefits E&amp;O</label
          >
        </div>

        <!-- Crane -->
        <div class="col-span-12 mt-2">
          <Divider />
          <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
            Crane/Hoist Operators Liability (Rigger's/Hook Liability)
          </p>
        </div>
        <div class="col-span-12 flex items-center gap-2">
          <Checkbox inputId="crane_hoist_liability" v-model="local.crane_hoist_liability" binary />
          <label for="crane_hoist_liability" class="text-sm text-surface-700 cursor-pointer"
            >Include Crane/Hoist Operators Liability</label
          >
        </div>
        <template v-if="local.crane_hoist_liability">
          <div class="col-span-12 sm:col-span-3">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Expected Jobs / Year</label
            >
            <InputNumber
              v-model="local.crane_expected_jobs"
              class="w-full"
              inputClass="w-full"
              :useGrouping="false"
              :minFractionDigits="0"
            />
          </div>
          <div class="col-span-12 sm:col-span-3">
            <CurrencyField label="Average Lift" v-model="local.crane_average_lift" />
          </div>
          <div class="col-span-12 sm:col-span-3">
            <CurrencyField label="Maximum Lift" v-model="local.crane_maximum_lift" />
          </div>
          <div class="col-span-12 sm:col-span-3">
            <CurrencyField label="Required Limit" v-model="local.crane_required_limit" />
          </div>
        </template>

        <!-- Additional extensions -->
        <div class="col-span-12 mt-2">
          <Divider />
          <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
            Additional Extensions
          </p>
        </div>
        <div class="col-span-12 sm:col-span-4 flex items-center gap-2">
          <Checkbox inputId="xcu_removal" v-model="local.xcu_removal" binary />
          <label for="xcu_removal" class="text-sm text-surface-700 cursor-pointer"
            >XCU Removal (Explosion, Collapse, Underground)</label
          >
        </div>
        <div class="col-span-12 sm:col-span-4">
          <CurrencyField label="XCU Deductible" v-model="local.xcu_removal_deductible" />
        </div>
        <div class="col-span-12 sm:col-span-4">
          <CurrencyField label="XCU Limit" v-model="local.xcu_removal_limit" />
        </div>
        <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
          <Checkbox inputId="rip_and_tear" v-model="local.rip_and_tear" binary />
          <label for="rip_and_tear" class="text-sm text-surface-700 cursor-pointer"
            >Rip &amp; Tear</label
          >
        </div>
        <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
          <Checkbox
            inputId="broad_form_completed_ops"
            v-model="local.broad_form_completed_ops"
            binary
          />
          <label for="broad_form_completed_ops" class="text-sm text-surface-700 cursor-pointer"
            >Broad Form Completed Operations</label
          >
        </div>
        <div class="col-span-12 flex items-center gap-2">
          <Checkbox inputId="limited_pollution" v-model="local.limited_pollution" binary />
          <label for="limited_pollution" class="text-sm text-surface-700 cursor-pointer"
            >Limited Pollution Liability / Sudden &amp; Accidental</label
          >
        </div>

        <!-- Non-Owned Auto -->
        <div class="col-span-12 mt-2">
          <Divider />
          <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
            Non-Owned Automobile (SPF 6)
          </p>
        </div>
        <div class="col-span-12 sm:col-span-4 flex items-center gap-2">
          <Checkbox inputId="non_owned_auto" v-model="local.non_owned_auto" binary />
          <label for="non_owned_auto" class="text-sm text-surface-700 cursor-pointer"
            >Non-Owned Automobile Liability</label
          >
        </div>
        <div class="col-span-12 sm:col-span-4">
          <CurrencyField label="NOA Deductible" v-model="local.noa_deductible" />
        </div>
        <div class="col-span-12 sm:col-span-4">
          <CurrencyField label="NOA Limit" v-model="local.noa_limit" />
        </div>
        <div class="col-span-12 sm:col-span-4 flex items-center gap-2">
          <Checkbox inputId="sef94" v-model="local.sef94" binary />
          <label for="sef94" class="text-sm text-surface-700 cursor-pointer"
            >SEF #94 — Hired Autos (All Perils)</label
          >
        </div>
        <div class="col-span-12 sm:col-span-4">
          <CurrencyField label="SEF94 Deductible" v-model="local.sef94_deductible" />
        </div>
        <div class="col-span-12 sm:col-span-4">
          <CurrencyField label="SEF94 Limit" v-model="local.sef94_limit" />
        </div>

        <!-- Contractor's Pollution -->
        <div class="col-span-12 mt-2">
          <Divider />
          <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
            Contractor's Pollution Liability (CPL)
          </p>
        </div>
        <div class="col-span-12 sm:col-span-4 flex items-center gap-2">
          <Checkbox inputId="contractors_pollution" v-model="local.contractors_pollution" binary />
          <label for="contractors_pollution" class="text-sm text-surface-700 cursor-pointer"
            >Contractor's Pollution Liability (Separate Application)</label
          >
        </div>
        <div class="col-span-12 sm:col-span-4">
          <CurrencyField label="CPL Deductible" v-model="local.cpl_deductible" />
        </div>
        <div class="col-span-12 sm:col-span-4">
          <CurrencyField label="CPL Limit" v-model="local.cpl_limit" />
        </div>

        <!-- Umbrella -->
        <div class="col-span-12 mt-2">
          <Divider />
          <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
            Umbrella Liability
          </p>
        </div>
        <div class="col-span-12 sm:col-span-4 flex items-center gap-2">
          <Checkbox inputId="umbrella_liability" v-model="local.umbrella_liability" binary />
          <label for="umbrella_liability" class="text-sm text-surface-700 cursor-pointer"
            >Umbrella Liability (Separate Application)</label
          >
        </div>
        <div class="col-span-12 sm:col-span-4">
          <CurrencyField label="SIR (Self-Insured Retention)" v-model="local.umbrella_sir" />
        </div>
        <div class="col-span-12 sm:col-span-4">
          <CurrencyField label="Umbrella Limit" v-model="local.umbrella_limit" />
        </div>
        <template v-if="local.umbrella_liability">
          <div class="col-span-12">
            <p class="text-xs text-surface-500 mb-1">Underlying policy limits:</p>
          </div>
          <div class="col-span-12 sm:col-span-4">
            <CurrencyField label="CGL Limit" v-model="local.umbrella_underlying_cgl" />
          </div>
          <div class="col-span-12 sm:col-span-4">
            <CurrencyField label="NOA Limit" v-model="local.umbrella_underlying_noa" />
          </div>
          <div class="col-span-12 sm:col-span-4">
            <CurrencyField label="Owned Auto TPL Limit" v-model="local.umbrella_underlying_auto" />
          </div>
        </template>
      </div>
    </template>
  </Card>
</template>

<script setup lang="ts">
import Card from "primevue/card";
import Checkbox from "primevue/checkbox";
import InputText from "primevue/inputtext";
import InputNumber from "primevue/inputnumber";
import Divider from "primevue/divider";
import CurrencyField from "./CurrencyField.vue";
import { useCategorySync } from "../composables/useCategorySync";

const props = defineProps<{ modelValue: Record<string, any> }>();
const emit = defineEmits<{ "update:modelValue": [value: Record<string, any>] }>();

const DEFAULTS: Record<string, any> = {
  // Core/legacy limits
  general_aggregate: null,
  each_occurrence: null,
  products_and_completed_operations_aggregate: null,
  medical_payments: null,
  tenants_legal_liability: null,
  // Bundled-item flags + their limits
  personal_advertising_injury_included: true,
  personal_and_advertising_injury_liability: null,
  pollution_liability_included: true,
  pollution_liability: null,
  non_owned_automobile_included: true,
  non_owned_automobiles: null,
  hired_automobile_included: true,
  hired_automobiles: null,
  // CGL
  cgl_occurrence_form: false,
  property_damage_only: false,
  combined_pd_bi: false,
  cgl_deductible: null,
  cgl_limit: null,
  tenants_legal_sq_footage: null,
  tenants_legal_deductible: null,
  tenants_legal_limit: null,
  notice_30_days: false,
  notice_60_days: false,
  hold_harmless_clause: false,
  hold_harmless_in_favour_of: "",
  waiver_of_subrogation: false,
  waiver_subrogation_in_favour_of: "",
  employers_bodily_injury: false,
  voluntary_compensation: false,
  employee_benefits_eo: false,
  crane_hoist_liability: false,
  crane_expected_jobs: null,
  crane_average_lift: null,
  crane_maximum_lift: null,
  crane_required_limit: null,
  xcu_removal: false,
  xcu_removal_deductible: null,
  xcu_removal_limit: null,
  rip_and_tear: false,
  broad_form_completed_ops: false,
  limited_pollution: false,
  non_owned_auto: false,
  noa_deductible: null,
  noa_limit: null,
  sef94: false,
  sef94_deductible: null,
  sef94_limit: null,
  contractors_pollution: false,
  cpl_deductible: null,
  cpl_limit: null,
  umbrella_liability: false,
  umbrella_sir: null,
  umbrella_limit: null,
  umbrella_underlying_cgl: null,
  umbrella_underlying_noa: null,
  umbrella_underlying_auto: null,
};

const local = useCategorySync(props, emit, DEFAULTS);
</script>
