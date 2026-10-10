<template>
  <Card class="detail-card">
    <template #title
      ><span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
        >Legal Advice &amp; Legal Expense</span
      ></template
    >
    <template #content>
      <div class="grid grid-cols-12 gap-4 pt-1">
        <div v-if="loading" class="col-span-12 text-sm text-surface-400">Loading fields…</div>
        <div v-else-if="error" class="col-span-12 text-sm text-red-500">{{ error }}</div>
        <div v-else-if="schema" class="col-span-12">
          <DynamicForm :schema="schema" v-model="local" />
        </div>
        <div class="col-span-12">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Specific Requirements or Details</label
          >
          <Textarea
            v-model="local.legal_requirements"
            rows="3"
            class="w-full"
            placeholder="Describe any specific legal coverage needs…"
          />
        </div>
      </div>
    </template>
  </Card>
</template>

<script setup lang="ts">
import Card from "primevue/card";
import Textarea from "primevue/textarea";
import DynamicForm from "@/components/wizard/DynamicForm.vue";
import { useCategorySync } from "../composables/useCategorySync";
import { useFormComponentSchema } from "../composables/useFormComponentSchema";

const props = defineProps<{ modelValue: Record<string, any> }>();
const emit = defineEmits<{ "update:modelValue": [value: Record<string, any>] }>();

const { schema, loading, error } = useFormComponentSchema(344);

const DEFAULTS: Record<string, any> = {
  legal_advice: false,
  legal_expense: false,
  legal_requirements: "",
};

const local = useCategorySync(props, emit, DEFAULTS);
</script>
