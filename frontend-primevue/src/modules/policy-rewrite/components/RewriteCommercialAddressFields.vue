<script setup lang="ts">
import { useId } from "vue";
import InputText from "primevue/inputtext";
import type { RewriteCommercialAddress } from "@/services/policyRewriteApi";
const props = defineProps<{ modelValue: RewriteCommercialAddress; readonly?: boolean }>();
const emit = defineEmits<{ "update:modelValue": [value: RewriteCommercialAddress] }>();
const id = useId();
const fields: Array<{ key: keyof RewriteCommercialAddress; label: string; full?: boolean }> = [
  { key: "address1", label: "Address line 1", full: true },
  { key: "address2", label: "Address line 2", full: true },
  { key: "city", label: "City" },
  { key: "province", label: "Province" },
  { key: "postal_code", label: "Postal Code" },
];
function update(key: keyof RewriteCommercialAddress, value: string | undefined) {
  if (!props.readonly) emit("update:modelValue", { ...props.modelValue, [key]: value || null });
}
</script>

<template>
  <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
    <div
      v-for="field in fields"
      :key="field.key"
      class="flex flex-col gap-1"
      :class="{ 'sm:col-span-2': field.full }"
    >
      <label
        :for="`${id}-${field.key}`"
        class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
        >{{ field.label }}</label
      >
      <InputText
        :id="`${id}-${field.key}`"
        :model-value="modelValue[field.key]"
        :readonly="readonly"
        class="w-full"
        @update:model-value="update(field.key, $event)"
      />
    </div>
  </div>
</template>
