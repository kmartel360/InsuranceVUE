<template>
  <Card class="detail-card">
    <template #title>
      <div class="flex w-full flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
          >Additional / Scheduled Coverages</span
        >
        <Button
          label="Add Coverage"
          icon="pi pi-plus"
          size="small"
          text
          class="w-full justify-center sm:w-auto"
          @click="addItem"
        />
      </div>
    </template>
    <template #content>
      <p class="max-w-[70ch] text-sm text-surface-500 m-0 mb-4">
        Schedule equipment, tools, installations, or any other miscellaneous/manuscript coverage
        that doesn't fit the standard categories above.
      </p>
      <div class="mb-4 flex flex-wrap gap-2">
        <Button
          label="+ Contractor's Equipment Floater"
          size="small"
          outlined
          @click="addPreset('Contractor\'s Equipment Floater (CEF)')"
        />
        <Button label="+ Tool Floater" size="small" outlined @click="addPreset('Tool Floater')" />
        <Button
          label="+ Installation Floater"
          size="small"
          outlined
          @click="addPreset('Installation Floater')"
        />
      </div>
      <div
        v-if="coverages.length === 0"
        class="rounded-lg border border-dashed border-surface-300 bg-surface-50 px-4 py-6 text-center"
      >
        <p class="text-sm font-semibold text-surface-900 m-0">No additional coverages added</p>
        <p class="text-sm text-surface-500 m-0 mt-1">
          Use a quick-add preset above, or add a custom coverage for anything the standard
          categories don't capture.
        </p>
      </div>
      <div v-else class="flex flex-col gap-3">
        <div
          v-for="(cc, idx) in coverages"
          :key="idx"
          class="rounded-lg border border-surface-200 p-4"
        >
          <div class="flex flex-col gap-4 sm:flex-row sm:items-start">
            <div class="flex items-center gap-2 sm:pt-1">
              <Checkbox v-model="cc.checked" binary :inputId="`cc_active_${idx}`" />
              <label
                :for="`cc_active_${idx}`"
                class="text-sm font-semibold text-surface-900 cursor-pointer sm:hidden"
                >Active</label
              >
            </div>
            <div class="grid flex-1 grid-cols-1 gap-3 md:grid-cols-3">
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Coverage Name</label
                >
                <InputText v-model="cc.name" placeholder="e.g. Cyber Liability" class="w-full" />
              </div>
              <CurrencyField label="Limit" v-model="cc.limit" />
              <CurrencyField label="Deductible" v-model="cc.deductible" />
            </div>
            <Button
              icon="pi pi-trash"
              text
              severity="danger"
              size="small"
              class="self-end sm:mt-1 sm:shrink-0"
              aria-label="Remove custom coverage"
              @click="removeItem(idx)"
            />
          </div>
        </div>
      </div>
    </template>
  </Card>
</template>

<script setup lang="ts">
import { computed } from "vue";
import Card from "primevue/card";
import Button from "primevue/button";
import Checkbox from "primevue/checkbox";
import InputText from "primevue/inputtext";
import CurrencyField from "./CurrencyField.vue";

interface CustomCoverageItem {
  checked: boolean;
  name: string;
  limit: number | null;
  deductible: number | null;
}

const props = defineProps<{ modelValue: Record<string, any> }>();
const emit = defineEmits<{ "update:modelValue": [value: Record<string, any>] }>();

const coverages = computed<CustomCoverageItem[]>({
  get() {
    return Array.isArray(props.modelValue?.coverages) ? props.modelValue.coverages : [];
  },
  set(v) {
    emit("update:modelValue", { ...props.modelValue, coverages: v });
  },
});

function addItem() {
  coverages.value = [
    ...coverages.value,
    { checked: true, name: "", limit: null, deductible: null },
  ];
}

function addPreset(name: string) {
  coverages.value = [...coverages.value, { checked: true, name, limit: null, deductible: null }];
}

function removeItem(idx: number) {
  coverages.value = coverages.value.filter((_, i) => i !== idx);
}
</script>
