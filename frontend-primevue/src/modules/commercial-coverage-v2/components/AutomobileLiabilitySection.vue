<template>
  <Card class="detail-card">
    <template #title
      ><span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
        >Automobile Liability</span
      ></template
    >
    <template #content>
      <div class="mb-5 grid gap-3 md:grid-cols-2 xl:grid-cols-3">
        <div class="flex items-center gap-2">
          <Checkbox
            v-model="local.chk_described_automobiles"
            binary
            inputId="chk_described_autos"
          />
          <label for="chk_described_autos" class="text-sm text-surface-700 cursor-pointer"
            >Described Automobiles</label
          >
        </div>
        <div class="flex items-center gap-2">
          <Checkbox
            v-model="local.chk_all_owned_automobiles"
            binary
            inputId="chk_all_owned_autos"
          />
          <label for="chk_all_owned_autos" class="text-sm text-surface-700 cursor-pointer"
            >All Owned Automobiles</label
          >
        </div>
        <div class="flex items-center gap-2">
          <Checkbox v-model="local.chk_leased_automobiles" binary inputId="chk_leased_autos" />
          <label for="chk_leased_autos" class="text-sm text-surface-700 cursor-pointer"
            >Leased Automobiles</label
          >
        </div>
      </div>

      <div class="mb-5 grid grid-cols-1 gap-4 md:grid-cols-2">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Insurance Company</label
          >
          <InputText v-model="local.insurance_company" placeholder="e.g. Intact" class="w-full" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Policy Number</label
          >
          <InputText v-model="local.policy_number" placeholder="e.g. AUTO-123456" class="w-full" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Effective Date</label
          >
          <InputText v-model="local.effective_date" placeholder="YYYY-MM-DD" class="w-full" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Expiry Date</label
          >
          <InputText v-model="local.expiry_date" placeholder="YYYY-MM-DD" class="w-full" />
        </div>
      </div>

      <div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <CurrencyField
          label="Bodily Injury &amp; Property Damage — Deductible"
          v-model="local.bi_pd_deductible"
        />
        <CurrencyField
          label="Bodily Injury &amp; Property Damage — Limit"
          v-model="local.bi_pd_limit"
        />
      </div>
    </template>
  </Card>
</template>

<script setup lang="ts">
import Card from "primevue/card";
import Checkbox from "primevue/checkbox";
import InputText from "primevue/inputtext";
import CurrencyField from "./CurrencyField.vue";
import { useCategorySync } from "../composables/useCategorySync";

const props = defineProps<{ modelValue: Record<string, any> }>();
const emit = defineEmits<{ "update:modelValue": [value: Record<string, any>] }>();

const DEFAULTS: Record<string, any> = {
  chk_described_automobiles: false,
  chk_all_owned_automobiles: false,
  chk_leased_automobiles: false,
  insurance_company: "",
  policy_number: "",
  effective_date: "",
  expiry_date: "",
  bi_pd_deductible: null,
  bi_pd_limit: null,
};

const local = useCategorySync(props, emit, DEFAULTS);
</script>
