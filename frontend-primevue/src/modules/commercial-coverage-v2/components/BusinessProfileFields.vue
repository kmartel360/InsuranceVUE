<template>
  <div class="grid grid-cols-12 gap-4">
    <div class="col-span-12">
      <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
        >Description of Operations</label
      >
      <Textarea v-model="local.description_of_operations" rows="3" class="w-full" />
    </div>
    <div class="col-span-12 sm:col-span-4">
      <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
        >Construction Type</label
      >
      <InputText v-model="local.construction_type" class="w-full" />
    </div>
    <div class="col-span-12 sm:col-span-4">
      <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
        >Year Built</label
      >
      <InputNumber
        v-model="local.year_built"
        class="w-full"
        inputClass="w-full"
        :useGrouping="false"
      />
    </div>
    <div class="col-span-12 sm:col-span-4">
      <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
        >Square Footage</label
      >
      <InputNumber v-model="local.square_footage" class="w-full" inputClass="w-full" />
    </div>
    <div class="col-span-12 sm:col-span-4">
      <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
        >Number of Employees</label
      >
      <InputNumber
        v-model="local.number_of_employees"
        class="w-full"
        inputClass="w-full"
        :useGrouping="false"
      />
    </div>
    <div class="col-span-12 sm:col-span-4">
      <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
        >Occupancy Type</label
      >
      <InputText v-model="local.occupancy_type" class="w-full" />
    </div>
    <div class="col-span-12 sm:col-span-4 mt-5 flex items-center gap-2">
      <Checkbox v-model="local.sprinklered" binary inputId="sprinklered" />
      <label for="sprinklered" class="text-sm text-surface-700 cursor-pointer">Sprinklered</label>
    </div>
  </div>
</template>

<script setup lang="ts">
import Textarea from "primevue/textarea";
import InputText from "primevue/inputtext";
import InputNumber from "primevue/inputnumber";
import Checkbox from "primevue/checkbox";
import { useCategorySync } from "../composables/useCategorySync";

const props = defineProps<{ modelValue: Record<string, any> }>();
const emit = defineEmits<{ "update:modelValue": [value: Record<string, any>] }>();

const DEFAULTS: Record<string, any> = {
  description_of_operations: "",
  construction_type: "",
  year_built: null,
  square_footage: null,
  number_of_employees: null,
  occupancy_type: "",
  sprinklered: false,
};

const local = useCategorySync(props, emit, DEFAULTS);
</script>
