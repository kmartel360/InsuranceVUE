<template>
  <Card>
    <template #title>
      <div class="flex items-center justify-between">
        <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">
          Driver {{ index + 1 }}
          <span v-if="driver.first_name || driver.last_name" class="text-xs text-surface-400 font-normal ml-2">
            {{ driver.first_name }} {{ driver.last_name }}
          </span>
        </span>
        <Button
          icon="pi pi-trash"
          text
          rounded
          severity="danger"
          size="small"
          v-tooltip="'Remove driver'"
          @click="emit('remove')"
        />
      </div>
    </template>
    <template #content>
      <!-- Identity row -->
      <div class="grid grid-cols-2 gap-x-4 gap-y-3 md:grid-cols-4">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">First Name *</label>
          <InputText
            :model-value="driver.first_name"
            placeholder="Jane"
            fluid
            @update:model-value="update('first_name', $event as string)"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Last Name *</label>
          <InputText
            :model-value="driver.last_name"
            placeholder="Smith"
            fluid
            @update:model-value="update('last_name', $event as string)"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Date of Birth</label>
          <DatePicker
            :model-value="driver.date_of_birth ? new Date(driver.date_of_birth) : null"
            date-format="yy-mm-dd"
            placeholder="YYYY-MM-DD"
            fluid
            @update:model-value="update('date_of_birth', $event ? toIso($event as Date) : null)"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Gender</label>
          <Select
            :model-value="driver.gender"
            :options="GENDERS"
            option-label="label"
            option-value="value"
            placeholder="Select"
            fluid
            @update:model-value="update('gender', $event)"
          />
        </div>

        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Marital Status</label>
          <Select
            :model-value="driver.marital_status"
            :options="MARITAL"
            option-label="label"
            option-value="value"
            placeholder="Select"
            fluid
            @update:model-value="update('marital_status', $event)"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Role</label>
          <Select
            :model-value="driver.role"
            :options="ROLES"
            option-label="label"
            option-value="value"
            placeholder="Select"
            fluid
            @update:model-value="update('role', $event)"
          />
        </div>
        <div class="flex flex-col gap-1 md:col-span-2">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Principal Vehicle</label>
          <Select
            :model-value="driver.principal_vehicle_id"
            :options="vehicleOptions"
            option-label="label"
            option-value="value"
            placeholder="Not assigned"
            fluid
            show-clear
            @update:model-value="update('principal_vehicle_id', $event)"
          />
        </div>
      </div>

      <!-- Licence section -->
      <div class="mt-4">
        <button
          type="button"
          class="flex items-center gap-1 text-xs text-primary hover:underline mb-2"
          @click="showLicence = !showLicence"
        >
          <i :class="showLicence ? 'pi pi-chevron-down' : 'pi pi-chevron-right'" class="text-xs" />
          Licence Details
        </button>
        <div v-if="showLicence" class="grid grid-cols-2 gap-x-4 gap-y-3 md:grid-cols-4 pl-4 border-l-2 border-surface-200">
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Licence #</label>
            <InputText
              :model-value="driver.licence_number ?? ''"
              placeholder="A1234-56789-01234"
              fluid
              @update:model-value="update('licence_number', $event as string || null)"
            />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Province</label>
            <InputText
              :model-value="driver.licence_province ?? 'ON'"
              placeholder="ON"
              fluid
              @update:model-value="update('licence_province', $event as string || null)"
            />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Class</label>
            <Select
              :model-value="driver.licence_class"
              :options="CLASSES"
              option-label="label"
              option-value="value"
              placeholder="G"
              fluid
              @update:model-value="update('licence_class', $event)"
            />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Years Licensed</label>
            <InputNumber
              :model-value="driver.years_licensed"
              :min="0"
              :max="80"
              placeholder="5"
              fluid
              @update:model-value="update('years_licensed', $event)"
            />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">G1 Date</label>
            <DatePicker
              :model-value="driver.g1_date ? new Date(driver.g1_date) : null"
              date-format="yy-mm-dd"
              placeholder="YYYY-MM-DD"
              fluid
              @update:model-value="update('g1_date', $event ? toIso($event as Date) : null)"
            />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">G2 Date</label>
            <DatePicker
              :model-value="driver.g2_date ? new Date(driver.g2_date) : null"
              date-format="yy-mm-dd"
              placeholder="YYYY-MM-DD"
              fluid
              @update:model-value="update('g2_date', $event ? toIso($event as Date) : null)"
            />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">G Date</label>
            <DatePicker
              :model-value="driver.g_date ? new Date(driver.g_date) : null"
              date-format="yy-mm-dd"
              placeholder="YYYY-MM-DD"
              fluid
              @update:model-value="update('g_date', $event ? toIso($event as Date) : null)"
            />
          </div>
          <div class="flex items-center gap-2 pt-5">
            <Checkbox
              input-id="dt-training"
              :model-value="driver.drivers_training ?? false"
              :binary="true"
              @update:model-value="update('drivers_training', $event as boolean)"
            />
            <label for="dt-training" class="text-sm text-surface-700 cursor-pointer">Driver's Training</label>
          </div>
        </div>
      </div>
    </template>
  </Card>
</template>

<script setup lang="ts">
import { ref, computed } from "vue";
import Card from "primevue/card";
import Button from "primevue/button";
import InputText from "primevue/inputtext";
import InputNumber from "primevue/inputnumber";
import Select from "primevue/select";
import DatePicker from "primevue/datepicker";
import Checkbox from "primevue/checkbox";
import type { AutoDriver, AutoVehicle } from "@/services/autoApi";

const props = defineProps<{
  modelValue: AutoDriver;
  index: number;
  vehicles: AutoVehicle[];
}>();

const emit = defineEmits<{
  "update:modelValue": [d: AutoDriver];
  remove: [];
}>();

const showLicence = ref(false);

// alias for template readability
const driver = props.modelValue;

const vehicleOptions = computed(() =>
  props.vehicles
    .map((v, i) => ({
      value: i,
      label: v.year && v.make ? `${v.year} ${v.make} ${v.model}` : `Vehicle ${i + 1}`,
    }))
    .filter((o) => o.label),
);

const GENDERS = [
  { value: "M", label: "Male" },
  { value: "F", label: "Female" },
  { value: "X", label: "Non-binary / Other" },
];

const MARITAL = [
  { value: "single",    label: "Single" },
  { value: "married",   label: "Married" },
  { value: "common_law",label: "Common-Law" },
  { value: "divorced",  label: "Divorced" },
  { value: "widowed",   label: "Widowed" },
];

const ROLES = [
  { value: "principal",  label: "Principal" },
  { value: "occasional", label: "Occasional" },
  { value: "excluded",   label: "Excluded" },
];

const CLASSES = [
  { value: "G",  label: "G (Full)" },
  { value: "G2", label: "G2" },
  { value: "G1", label: "G1" },
  { value: "M",  label: "M (Motorcycle)" },
];

function toIso(d: Date): string {
  return d.toISOString().slice(0, 10);
}

function update<K extends keyof AutoDriver>(key: K, val: AutoDriver[K]) {
  emit("update:modelValue", { ...props.modelValue, [key]: val });
}
</script>
