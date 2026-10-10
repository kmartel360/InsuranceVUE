<template>
  <Card class="detail-card">
    <template #title
      ><span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
        >Legal Advice &amp; Legal Expense</span
      ></template
    >
    <template #content>
      <div class="grid grid-cols-12 gap-4 pt-1">
        <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
          <Checkbox inputId="legal_legal_advice" v-model="local.legal_legal_advice" binary />
          <label for="legal_legal_advice" class="text-sm text-surface-700 cursor-pointer">
            Legal Advice
            <span class="text-surface-400 text-xs"
              >(Free access to lawyer for business inquiries)</span
            >
          </label>
        </div>
        <div class="col-span-12 sm:col-span-6 flex items-center gap-2">
          <Checkbox inputId="legal_legal_expense" v-model="local.legal_legal_expense" binary />
          <label for="legal_legal_expense" class="text-sm text-surface-700 cursor-pointer">
            Legal Expense
            <span class="text-surface-400 text-xs">(Coverage for legal expenses)</span>
          </label>
        </div>
        <div v-if="local.legal_legal_advice || local.legal_legal_expense" class="col-span-12">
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
import Checkbox from "primevue/checkbox";
import Textarea from "primevue/textarea";
import { useCategorySync } from "../composables/useCategorySync";

const props = defineProps<{ modelValue: Record<string, any> }>();
const emit = defineEmits<{ "update:modelValue": [value: Record<string, any>] }>();

const DEFAULTS: Record<string, any> = {
  legal_legal_advice: false,
  legal_legal_expense: false,
  legal_requirements: "",
};

const local = useCategorySync(props, emit, DEFAULTS);
</script>
