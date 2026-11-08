<script setup lang="ts">
import { computed } from "vue";
import InputNumber from "primevue/inputnumber";
import InputText from "primevue/inputtext";
import Select from "primevue/select";
import type { RewriteHomeCatalogueItem } from "../services/homeReferenceApi";

type FieldValue = string | number | boolean | null;

const props = defineProps<{
  field: RewriteHomeCatalogueItem;
  inputId: string;
  label: string;
  modelValue: FieldValue;
  booleanOptions: Array<{ value: boolean | null; label: string }>;
}>();
const emit = defineEmits<{
  "update:modelValue": [value: FieldValue];
}>();

const enumOptions = computed(() =>
  props.field.options?.map((option) => ({
    label: option
      .split("_")
      .filter(Boolean)
      .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
      .join(" "),
    value: option,
  })) ?? [],
);
const numberValue = computed(() =>
  typeof props.modelValue === "number" ? props.modelValue : null,
);
const booleanValue = computed(() =>
  typeof props.modelValue === "boolean" ? props.modelValue : null,
);
const textValue = computed(() =>
  typeof props.modelValue === "string" ? props.modelValue : "",
);

function update(value: unknown) {
  if (
    value === null ||
    typeof value === "string" ||
    typeof value === "number" ||
    typeof value === "boolean"
  ) {
    emit("update:modelValue", value);
  }
}
</script>

<template>
  <div class="flex min-w-0 flex-col gap-1">
    <label
      class="text-xs font-semibold uppercase tracking-wider text-surface-500"
      :for="inputId"
    >
      {{ label }}<span v-if="field.required" aria-hidden="true"> *</span>
      <span v-if="field.required" class="sr-only"> required</span>
    </label>
    <Select
      v-if="field.kind === 'enum'"
      :model-value="modelValue"
      :options="enumOptions"
      option-label="label"
      option-value="value"
      :input-id="inputId"
      placeholder="Select an option"
      class="w-full"
      @update:model-value="update"
    />
    <Select
      v-else-if="field.kind === 'boolean'"
      :model-value="booleanValue"
      :options="booleanOptions"
      option-label="label"
      option-value="value"
      :input-id="inputId"
      class="w-full"
      @update:model-value="update"
    />
    <InputNumber
      v-else-if="field.kind === 'year' || field.kind === 'integer' || field.kind === 'decimal'"
      :model-value="numberValue"
      :input-id="inputId"
      :use-grouping="false"
      :min="field.kind === 'year' ? 1600 : 0"
      :max="field.kind === 'year' ? 2100 : undefined"
      :max-fraction-digits="field.kind === 'decimal' ? 2 : 0"
      class="w-full"
      @update:model-value="update"
    />
    <InputText
      v-else
      :model-value="textValue"
      :type="field.kind === 'date' ? 'date' : 'text'"
      :id="inputId"
      class="w-full"
      @update:model-value="update"
    />
  </div>
</template>
