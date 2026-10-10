<template>
  <Card class="detail-card">
    <template #title>
      <div class="flex w-full items-center justify-between gap-2">
        <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
          >Location {{ index + 1 }}</span
        >
        <Button
          icon="pi pi-trash"
          text
          rounded
          severity="danger"
          size="small"
          aria-label="Remove location"
          @click="$emit('remove')"
        />
      </div>
    </template>
    <template #content>
      <div class="grid grid-cols-12 gap-4 pt-1">
        <!-- Address — location metadata, not part of the coverage field schema -->
        <div class="col-span-12 sm:col-span-6">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Address</label
          >
          <InputText v-model="local.address_line1" class="w-full" />
        </div>
        <div class="col-span-12 sm:col-span-3">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >City</label
          >
          <InputText v-model="local.city" class="w-full" />
        </div>
        <div class="col-span-6 sm:col-span-2">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Province</label
          >
          <InputText v-model="local.province" class="w-full" />
        </div>
        <div class="col-span-6 sm:col-span-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Postal Code</label
          >
          <InputText v-model="local.postal_code" class="w-full" />
        </div>

        <!-- Schema-driven fields — mirrors FormComponent 337 (coverage_property), which is a
             1:1 field-name match with CommercialPolicyCoverageLocation's typed columns. -->
        <div class="col-span-12 mt-2">
          <Divider />
        </div>
        <div v-if="loading" class="col-span-12 text-sm text-surface-400">Loading fields…</div>
        <div v-else-if="error" class="col-span-12 text-sm text-red-500">{{ error }}</div>
        <div v-else-if="schema" class="col-span-12">
          <DynamicForm :schema="schema" v-model="local" />
        </div>
      </div>
    </template>
  </Card>
</template>

<script setup lang="ts">
import Card from "primevue/card";
import Button from "primevue/button";
import InputText from "primevue/inputtext";
import Divider from "primevue/divider";
import DynamicForm from "@/components/wizard/DynamicForm.vue";
import { useCategorySync } from "../composables/useCategorySync";
import { useFormComponentSchema } from "../composables/useFormComponentSchema";

const props = defineProps<{ modelValue: Record<string, any>; index: number }>();
const emit = defineEmits<{
  "update:modelValue": [value: Record<string, any>];
  remove: [];
}>();

const { schema, loading, error } = useFormComponentSchema(337);

const DEFAULTS: Record<string, any> = {
  address_line1: "",
  city: "",
  province: "",
  postal_code: "",
};

const local = useCategorySync(props, emit, DEFAULTS);
</script>
