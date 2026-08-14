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
        <Button
          icon="pi pi-trash"
          text
          rounded
          severity="danger"
          size="small"
          v-tooltip="'Remove vehicle'"
          @click="emit('remove')"
        />
      </div>
    </template>
    <template #content>
      <div class="grid grid-cols-2 gap-x-4 gap-y-3 md:grid-cols-4">
        <!-- Year / Make / Model / Trim -->
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Year *</label>
          <InputNumber
            :model-value="vehicle.year"
            :use-grouping="false"
            :min="1900"
            :max="2100"
            placeholder="2024"
            fluid
            @update:model-value="update('year', $event)"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Make *</label>
          <InputText
            :model-value="vehicle.make"
            placeholder="Honda"
            fluid
            @update:model-value="update('make', $event as string)"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Model *</label>
          <InputText
            :model-value="vehicle.model"
            placeholder="Civic"
            fluid
            @update:model-value="update('model', $event as string)"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Trim</label>
          <InputText
            :model-value="vehicle.trim ?? ''"
            placeholder="EX-L"
            fluid
            @update:model-value="update('trim', $event || null)"
          />
        </div>

        <!-- VIN / Plate / Use / KM -->
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">VIN</label>
          <InputText
            :model-value="vehicle.vin ?? ''"
            placeholder="1HGBH41JXMN109186"
            fluid
            @update:model-value="update('vin', $event || null)"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Plate</label>
          <InputText
            :model-value="vehicle.plate ?? ''"
            placeholder="ABCD 123"
            fluid
            @update:model-value="update('plate', $event || null)"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Vehicle Use</label>
          <Select
            :model-value="vehicle.use_code"
            :options="USE_CODES"
            option-label="label"
            option-value="value"
            placeholder="Select"
            fluid
            @update:model-value="update('use_code', $event)"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Annual KM</label>
          <InputNumber
            :model-value="vehicle.annual_km"
            :use-grouping="true"
            placeholder="20000"
            fluid
            @update:model-value="update('annual_km', $event)"
          />
        </div>

        <!-- Purchase Price -->
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Purchase Price</label>
          <InputNumber
            :model-value="vehicle.purchase_price"
            mode="currency"
            currency="CAD"
            locale="en-CA"
            placeholder="$0.00"
            fluid
            @update:model-value="update('purchase_price', $event)"
          />
        </div>
      </div>

      <!-- Lienholder section -->
      <div class="mt-4">
        <button
          type="button"
          class="flex items-center gap-1 text-xs text-primary hover:underline mb-2"
          @click="showLienholder = !showLienholder"
        >
          <i :class="showLienholder ? 'pi pi-chevron-down' : 'pi pi-chevron-right'" class="text-xs" />
          Lienholder / Financing
        </button>
        <div v-if="showLienholder" class="grid grid-cols-1 gap-3 md:grid-cols-3 pl-4 border-l-2 border-surface-200">
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Lienholder Name</label>
            <InputText
              :model-value="vehicle.lienholder_name ?? ''"
              placeholder="TD Auto Finance"
              fluid
              @update:model-value="update('lienholder_name', $event || null)"
            />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Lienholder Address</label>
            <InputText
              :model-value="vehicle.lienholder_address ?? ''"
              placeholder="123 Main St, Toronto ON"
              fluid
              @update:model-value="update('lienholder_address', $event || null)"
            />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Postal Code</label>
            <InputText
              :model-value="vehicle.lienholder_postal ?? ''"
              placeholder="M5V 1A1"
              fluid
              @update:model-value="update('lienholder_postal', $event || null)"
            />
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
import type { AutoVehicle } from "@/services/autoApi";

const props = defineProps<{
  modelValue: AutoVehicle;
  index: number;
}>();

const emit = defineEmits<{
  "update:modelValue": [v: AutoVehicle];
  remove: [];
}>();

const showLienholder = ref(!!props.modelValue.lienholder_name);

const USE_CODES = [
  { value: "pleasure", label: "Pleasure" },
  { value: "commute",  label: "Commute" },
  { value: "business", label: "Business" },
  { value: "farm",     label: "Farm" },
];

// expose vehicle as a computed alias for readability in template
const vehicle = props.modelValue;

function update<K extends keyof AutoVehicle>(key: K, val: AutoVehicle[K]) {
  emit("update:modelValue", { ...props.modelValue, [key]: val });
}
</script>
