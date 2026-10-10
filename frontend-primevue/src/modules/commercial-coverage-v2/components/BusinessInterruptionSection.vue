<template>
  <Card class="detail-card">
    <template #title
      ><span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
        >Business Interruption</span
      ></template
    >
    <template #content>
      <div v-if="loading" class="text-sm text-surface-400 pt-1">Loading fields…</div>
      <div v-else-if="error" class="text-sm text-red-500 pt-1">{{ error }}</div>
      <DynamicForm v-else-if="schema" :schema="schema" v-model="local" />
    </template>
  </Card>
</template>

<script setup lang="ts">
import Card from "primevue/card";
import DynamicForm from "@/components/wizard/DynamicForm.vue";
import { useCategorySync } from "../composables/useCategorySync";
import { useFormComponentSchema } from "../composables/useFormComponentSchema";

const props = defineProps<{ modelValue: Record<string, any> }>();
const emit = defineEmits<{ "update:modelValue": [value: Record<string, any>] }>();

const { schema, loading, error } = useFormComponentSchema(339);

const local = useCategorySync(props, emit, {});
</script>
