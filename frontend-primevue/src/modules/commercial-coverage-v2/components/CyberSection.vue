<template>
  <Card class="detail-card">
    <template #title
      ><span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
        >Cyber / Privacy Breach</span
      ></template
    >
    <template #content>
      <div class="grid grid-cols-12 gap-4 pt-1">
        <div class="col-span-12">
          <div
            class="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800 mb-3"
          >
            <strong>Digital Privacy Act (Bill S-4) &amp; PIPEDA:</strong> Mandatory reporting of data
            breaches since Nov 1/18. Coverage for loss, theft, unauthorized access, or accidental
            release of personal information.
          </div>
        </div>
        <div class="col-span-12 flex items-center gap-2">
          <Checkbox inputId="cyber_quote_requested" v-model="local.cyber_quote_requested" binary />
          <label for="cyber_quote_requested" class="text-sm text-surface-700 cursor-pointer">
            Quote Cyber/Privacy Breach Coverage
          </label>
        </div>
        <div v-if="local.cyber_quote_requested" class="col-span-12">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Specific Requirements or Details</label
          >
          <Textarea
            v-model="local.cyber_requirements"
            rows="3"
            class="w-full"
            placeholder="Describe any specific cyber/privacy coverage needs…"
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
  cyber_quote_requested: false,
  cyber_requirements: "",
};

const local = useCategorySync(props, emit, DEFAULTS);
</script>
