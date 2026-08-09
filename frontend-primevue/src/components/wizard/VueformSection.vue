<template>
  <Vueform
    :schema="vfSchema"
    :model-value="sectionData"
    sync
    @update:model-value="handleUpdate"
  />
</template>

<script setup lang="ts">
import { computed } from "vue";

const props = defineProps<{
  /** Full builder object: { schema, form, theme } or just { schema } */
  fieldSchema: Record<string, any>;
  modelValue: Record<string, any>;
}>();

const emit = defineEmits<{
  "update:modelValue": [value: Record<string, any>];
}>();

const vfSchema = computed(() => props.fieldSchema?.schema ?? props.fieldSchema ?? {});

// Extract only the keys this schema owns so we don't stomp on sibling sections
const sectionData = computed(() => {
  const keys = Object.keys(vfSchema.value);
  return Object.fromEntries(keys.map((k) => [k, props.modelValue[k]]));
});

function handleUpdate(val: Record<string, any>) {
  emit("update:modelValue", { ...props.modelValue, ...val });
}
</script>
