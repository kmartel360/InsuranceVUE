<template>
  <Card>
    <template #title>
      <div class="flex items-center justify-between">
        <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">
          Vehicle {{ index + 1 }}
          <span v-if="vehicle.year && vehicle.make && vehicle.model" class="text-xs text-surface-400 font-normal ml-2">
            {{ vehicle.year }} {{ vehicle.make }} {{ vehicle.model }}
          </span>
        </span>
        <Button icon="pi pi-trash" text rounded severity="danger" size="small" v-tooltip="'Remove vehicle'" @click="emit('remove')" />
      </div>
    </template>
    <template #content>

      <!-- Identity -->
      <div class="grid grid-cols-2 gap-x-4 gap-y-3 md:grid-cols-4 mb-4">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Year *</label>
          <InputNumber :model-value="vehicle.year" :use-grouping="false" :min="1900" :max="2100" placeholder="2024" fluid @update:model-value="update('year', $event)" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Make *</label>
          <InputText :model-value="vehicle.make" placeholder="Honda" fluid @update:model-value="update('make', $event as string)" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Model *</label>
          <InputText :model-value="vehicle.model" placeholder="Civic" fluid @update:model-value="update('model', $event as string)" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Trim</label>
          <InputText :model-value="vehicle.trim ?? ''" placeholder="EX-L" fluid @update:model-value="update('trim', $event || null)" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">VIN</label>
          <InputText :model-value="vehicle.vin ?? ''" placeholder="1HGBH41JXMN109186" fluid @update:model-value="update('vin', $event || null)" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Plate</label>
          <InputText :model-value="vehicle.plate ?? ''" placeholder="ABCD 123" fluid @update:model-value="update('plate', $event || null)" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Ownership</label>
          <Select :model-value="vehicle.ownership" :options="OWNERSHIP_OPTIONS" option-label="label" option-value="value" placeholder="Select" fluid @update:model-value="onOwnershipChange" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Purchase Price</label>
          <InputNumber :model-value="vehicle.purchase_price" mode="currency" currency="CAD" locale="en-CA" placeholder="$0.00" fluid @update:model-value="update('purchase_price', $event)" />
        </div>
      </div>

      <!-- Use -->
      <div class="grid grid-cols-2 gap-x-4 gap-y-3 md:grid-cols-4 mb-4">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Vehicle Use</label>
          <Select :model-value="vehicle.use_code" :options="USE_CODES" option-label="label" option-value="value" placeholder="Select" fluid @update:model-value="update('use_code', $event)" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Annual KM</label>
          <InputNumber :model-value="vehicle.annual_km" :use-grouping="true" placeholder="20 000" fluid @update:model-value="update('annual_km', $event)" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">KM One-Way to Work</label>
          <InputNumber :model-value="vehicle.km_one_way" :use-grouping="true" placeholder="25" fluid @update:model-value="update('km_one_way', $event)" />
        </div>
        <div class="flex items-center gap-2 pt-5">
          <Checkbox :input-id="`comm-${uid}`" :model-value="vehicle.is_commercial ?? false" binary @update:model-value="update('is_commercial', $event)" />
          <label :for="`comm-${uid}`" class="text-sm text-surface-700 cursor-pointer select-none">Commercial Vehicle</label>
        </div>
      </div>

      <!-- Commercial details -->
      <div v-if="vehicle.is_commercial" class="mb-4 p-3 bg-amber-50 rounded-lg border border-amber-200">
        <p class="text-xs font-semibold text-amber-700 uppercase tracking-wider mb-3">Commercial Details</p>
        <div class="grid grid-cols-2 gap-x-4 gap-y-3 md:grid-cols-3">
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Use / Class</label>
            <Select :model-value="vehicle.use_class" :options="USE_CLASS_OPTIONS" option-label="label" option-value="value" placeholder="Select" fluid @update:model-value="update('use_class', $event)" />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Pleasure Use %</label>
            <InputNumber :model-value="vehicle.pleasure_pct" :min="0" :max="100" suffix="%" fluid @update:model-value="update('pleasure_pct', $event)" />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Business Use %</label>
            <InputNumber :model-value="vehicle.business_pct" :min="0" :max="100" suffix="%" fluid @update:model-value="update('business_pct', $event)" />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Normal Radius (km)</label>
            <InputNumber :model-value="vehicle.normal_radius" :use-grouping="false" placeholder="50" fluid @update:model-value="update('normal_radius', $event)" />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Max Radius (km)</label>
            <InputNumber :model-value="vehicle.max_radius" :use-grouping="false" placeholder="200" fluid @update:model-value="update('max_radius', $event)" />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">GVW (kg)</label>
            <InputNumber :model-value="vehicle.gvw" :use-grouping="true" placeholder="3 500" fluid @update:model-value="update('gvw', $event)" />
          </div>
        </div>
      </div>

      <!-- Lienholder -->
      <div class="mt-1">
        <button
          v-if="vehicle.ownership === 'owned'"
          type="button"
          class="flex items-center gap-1 text-xs text-primary hover:underline mb-2"
          @click="showLienholder = !showLienholder"
        >
          <i :class="showLienholder ? 'pi pi-chevron-down' : 'pi pi-chevron-right'" class="text-xs" />
          Lienholder / Financing
        </button>
        <p v-else class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
          {{ vehicle.ownership === 'leased' ? 'Lessor' : 'Lender' }} Details
        </p>
        <div v-if="showLienholder || vehicle.ownership !== 'owned'" class="grid grid-cols-1 gap-3 md:grid-cols-3 pl-4 border-l-2 border-surface-200">
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Name</label>
            <InputText :model-value="vehicle.lienholder_name ?? ''" placeholder="TD Auto Finance" fluid @update:model-value="update('lienholder_name', $event || null)" />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Address</label>
            <InputText :model-value="vehicle.lienholder_address ?? ''" placeholder="123 Main St, Toronto ON" fluid @update:model-value="update('lienholder_address', $event || null)" />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Postal Code</label>
            <InputText :model-value="vehicle.lienholder_postal ?? ''" placeholder="M5V 1A1" fluid @update:model-value="update('lienholder_postal', $event || null)" />
          </div>
        </div>
      </div>

    </template>
  </Card>
</template>

<script setup lang="ts">
import { ref } from "vue";
import Card from "primevue/card";
import Button from "primevue/button";
import InputText from "primevue/inputtext";
import InputNumber from "primevue/inputnumber";
import Select from "primevue/select";
import Checkbox from "primevue/checkbox";
import type { AutoVehicle } from "@/services/autoApi";
import { COVERAGE_META } from "@/services/autoApi";

const props = defineProps<{ modelValue: AutoVehicle; index: number }>();
const emit = defineEmits<{
  "update:modelValue": [v: AutoVehicle];
  remove: [];
}>();

const uid = Math.random().toString(36).slice(2, 8);
const showLienholder = ref(!!props.modelValue.lienholder_name);
const vehicle = props.modelValue;

const OWNERSHIP_OPTIONS = [
  { value: "owned",    label: "Owned" },
  { value: "leased",   label: "Leased" },
  { value: "financed", label: "Financed" },
];
const USE_CODES = [
  { value: "pleasure", label: "Pleasure" },
  { value: "commute",  label: "Commute" },
  { value: "business", label: "Business" },
  { value: "farm",     label: "Farm" },
];
const USE_CLASS_OPTIONS = [
  { value: 35, label: "Class 35" },
  { value: 36, label: "Class 36" },
  { value: 44, label: "Class 44" },
];

function update<K extends keyof AutoVehicle>(key: K, val: AutoVehicle[K]) {
  emit("update:modelValue", { ...props.modelValue, [key]: val });
}

function onOwnershipChange(val: string) {
  const updated = { ...props.modelValue, ownership: val };
  // auto-enable OPCF 5A when leased
  if (updated.coverages) {
    updated.coverages = updated.coverages.map((c) => {
      const meta = COVERAGE_META.find((m) => m.code === c.coverage_code);
      if (meta?.autoRequiredWhen === val) return { ...c, is_waived: false };
      return c;
    });
  }
  emit("update:modelValue", updated);
  if (val !== "owned") showLienholder.value = true;
}
</script>
