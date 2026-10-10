<template>
  <div class="flex flex-col gap-6">
    <!-- Coverage Form Basis -->
    <div>
      <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
        Coverage Form Basis
      </p>
      <div class="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
        <div v-for="opt in formBasisOptions" :key="opt.key" class="flex items-center gap-2">
          <Checkbox :inputId="opt.key" v-model="(model as any)[opt.key]" binary />
          <label :for="opt.key" class="text-sm text-surface-700 cursor-pointer">{{ opt.label }}</label>
        </div>
      </div>
    </div>

    <Divider />

    <!-- Building -->
    <div>
      <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">Building</p>
      <div class="mb-3 flex items-center gap-2">
        <Checkbox inputId="building_coverage" v-model="model.building_coverage" binary />
        <label for="building_coverage" class="text-sm text-surface-700 cursor-pointer"
          >Include Building Coverage</label
        >
      </div>
      <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Building Limit</label
          >
          <InputText v-model="model.building_limit" placeholder="e.g. $500,000" class="w-full" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Building Deductible</label
          >
          <InputText v-model="model.building_deductible" placeholder="e.g. $5,000" class="w-full" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Co-insurance %</label
          >
          <InputText v-model="model.building_coinsurance" placeholder="e.g. 80%" class="w-full" />
        </div>
      </div>
    </div>

    <Divider />

    <!-- Contents -->
    <div>
      <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">Contents</p>
      <div class="mb-3 flex items-center gap-2">
        <Checkbox inputId="contents_coverage" v-model="model.contents_coverage" binary />
        <label for="contents_coverage" class="text-sm text-surface-700 cursor-pointer"
          >Include Contents Coverage</label
        >
      </div>
      <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Business Personal Property</label
          >
          <InputText
            v-model="model.business_personal_property"
            placeholder="e.g. $100,000"
            class="w-full"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >BPP Deductible</label
          >
          <InputText v-model="model.bpp_deductible" placeholder="e.g. $1,000" class="w-full" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Co-insurance %</label
          >
          <InputText v-model="model.contents_coinsurance" placeholder="e.g. 80%" class="w-full" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Equipment Limit</label
          >
          <InputText v-model="model.contents_equipment" placeholder="e.g. $50,000" class="w-full" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Tenant's Improvements Limit</label
          >
          <InputText
            v-model="model.contents_tenants_improvements"
            placeholder="e.g. $25,000"
            class="w-full"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Stock ACV Limit</label
          >
          <InputText v-model="model.contents_stock_acv" placeholder="e.g. $25,000" class="w-full" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Customer's Goods / Bailees Limit</label
          >
          <InputText
            v-model="model.contents_customers_goods_bailees"
            placeholder="e.g. $10,000"
            class="w-full"
          />
        </div>
      </div>
    </div>

    <Divider />

    <!-- Condo -->
    <div>
      <div class="mb-3 flex items-center gap-2">
        <Checkbox inputId="condo_coverage" v-model="model.condo_coverage" binary />
        <label for="condo_coverage" class="text-sm font-semibold text-surface-700 cursor-pointer uppercase tracking-wider"
          >Condo Coverage</label
        >
      </div>
      <div v-if="model.condo_coverage" class="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Unit A Deductible</label
          >
          <InputText v-model="model.condo_a_deductible" class="w-full" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Unit A Limit</label
          >
          <InputText v-model="model.condo_a_limit" class="w-full" />
        </div>
        <div />
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Unit B Deductible</label
          >
          <InputText v-model="model.condo_b_deductible" class="w-full" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Unit B Limit</label
          >
          <InputText v-model="model.condo_b_limit" class="w-full" />
        </div>
        <div />
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Unit C Deductible</label
          >
          <InputText v-model="model.condo_c_deductible" class="w-full" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Unit C Limit</label
          >
          <InputText v-model="model.condo_c_limit" class="w-full" />
        </div>
      </div>
    </div>

    <Divider />

    <!-- EDP -->
    <div>
      <div class="mb-3 flex items-center gap-2">
        <Checkbox inputId="edp_coverage" v-model="model.edp_coverage" binary />
        <label for="edp_coverage" class="text-sm font-semibold text-surface-700 cursor-pointer uppercase tracking-wider"
          >Electronic Data Processing (EDP)</label
        >
      </div>
      <div v-if="model.edp_coverage" class="flex flex-col gap-4">
        <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
              >EDP Deductible</label
            >
            <InputText v-model="model.edp_deductible" class="w-full" />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
              >EDP Limit</label
            >
            <InputText v-model="model.edp_limit" class="w-full" />
          </div>
        </div>
        <div class="flex items-center gap-2">
          <Checkbox inputId="off_premises_laptops" v-model="model.off_premises_laptops" binary />
          <label for="off_premises_laptops" class="text-sm text-surface-700 cursor-pointer"
            >Off-Premises Laptops</label
          >
        </div>
        <div v-if="model.off_premises_laptops" class="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
              >Number of Laptops</label
            >
            <InputNumber
              v-model="model.number_of_laptops"
              class="w-full"
              inputClass="w-full"
              :min="0"
              :useGrouping="false"
            />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
              >Laptop Value</label
            >
            <InputText v-model="model.value_of_laptops" class="w-full" />
          </div>
        </div>
      </div>
    </div>

    <Divider />

    <!-- Sign Floater -->
    <div>
      <div class="mb-3 flex items-center gap-2">
        <Checkbox inputId="sign_floater" v-model="model.sign_floater" binary />
        <label for="sign_floater" class="text-sm font-semibold text-surface-700 cursor-pointer uppercase tracking-wider"
          >Sign Floater</label
        >
      </div>
      <div v-if="model.sign_floater" class="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Sign Floater Deductible</label
          >
          <InputText v-model="model.sign_floater_deductible" class="w-full" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Sign Floater Limit</label
          >
          <InputText v-model="model.sign_floater_limit" class="w-full" />
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import Checkbox from "primevue/checkbox";
import InputText from "primevue/inputtext";
import InputNumber from "primevue/inputnumber";
import Divider from "primevue/divider";
import type { PropertyData } from "@/services/coverageApi";

const model = defineModel<PropertyData>({ required: true });

const formBasisOptions: { key: keyof PropertyData; label: string }[] = [
  { key: "building_broad_form_all_risk", label: "Building, Equipment & Stock — Broad Form (All Risk)" },
  { key: "building_named_perils", label: "Building, Equipment & Stock — Named Perils (Fire & EC)" },
  { key: "actual_cash_value", label: "Actual Cash Value" },
  { key: "replacement_cost", label: "Replacement Cost (Excluding Stock)" },
  { key: "delete_same_site_clause", label: "Delete Same Site Clause" },
  { key: "sewer_backup", label: "Sewer Backup" },
  { key: "flood", label: "Flood" },
  { key: "earthquake", label: "Earthquake" },
  { key: "blanket_coverage", label: "Blanket Coverage" },
  { key: "stated_amount_waiver", label: "Stated Amount / Coinsurance Waiver" },
  { key: "bylaws_coverage", label: "By-Laws Coverage" },
  { key: "broadest_extensions", label: "Broadest Extensions" },
];
</script>
