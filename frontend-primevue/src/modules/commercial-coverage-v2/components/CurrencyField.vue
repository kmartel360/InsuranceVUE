<template>
  <div>
    <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">{{
      label
    }}</label>
    <InputNumber
      :modelValue="modelValue ?? null"
      prefix="$"
      :useGrouping="true"
      :minFractionDigits="0"
      :maxFractionDigits="2"
      class="w-full"
      inputClass="w-full"
      @update:modelValue="$emit('update:modelValue', $event)"
    />
  </div>
</template>

<script setup lang="ts">
import InputNumber from "primevue/inputnumber";

defineProps<{ label: string; modelValue: number | null }>();
defineEmits<{ "update:modelValue": [value: number | null] }>();
</script>
