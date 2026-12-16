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
const numberValue = computed(() => {
  if (typeof props.modelValue === "number") {
    return Number.isFinite(props.modelValue) ? props.modelValue : null;
  }
  if (typeof props.modelValue === "string" && props.modelValue.trim() !== "") {
    const parsed = Number(props.modelValue);
    return Number.isFinite(parsed) ? parsed : null;
  }
  return null;
});
const booleanValue = computed(() =>
  typeof props.modelValue === "boolean" ? props.modelValue : null,
);
const textValue = computed(() =>
  typeof props.modelValue === "string" ? props.modelValue : "",
);

function update(value: unknown) {
  if (props.field.kind === "date" && typeof value === "string" && !value.trim()) {
    emit("update:modelValue", null);
    return;
  }
  if (
    value === null ||
    typeof value === "string" ||
    typeof value === "number" ||
    typeof value === "boolean"
  ) {
    emit("update:modelValue", value);
  }
}

const maxLength = computed(() => {
  if (props.field.key === "risk_province") return 2;
  if (props.field.key === "risk_postal_code") return 10;
  if (props.field.key === "risk_address") return 256;
  return 100;
});

const maxNumber = computed(() => {
  if (props.field.kind === "year") return 2100;
  if (props.field.key === "finished_basement_percent") return 100;
  return undefined;
});
</script>

<template>
  <div class="home-property-field-row">
    <label
      :for="inputId"
    >
      {{ label }}<span v-if="field.required" aria-hidden="true"> *</span>
      <span v-if="field.required" class="sr-only"> required</span>
    </label>
    <div class="home-property-field-control">
      <Select
        v-if="field.kind === 'enum'"
        :model-value="modelValue"
        :options="enumOptions"
        option-label="label"
        option-value="value"
        :input-id="inputId"
        placeholder="Select an option"
        show-clear
        fluid
        @update:model-value="update"
      />
      <Select
        v-else-if="field.kind === 'boolean'"
        :model-value="booleanValue"
        :options="booleanOptions"
        option-label="label"
        option-value="value"
        :input-id="inputId"
        fluid
        @update:model-value="update"
      />
      <InputNumber
        v-else-if="field.kind === 'year' || field.kind === 'integer' || field.kind === 'decimal'"
        :model-value="numberValue"
        :input-id="inputId"
        :use-grouping="false"
        :min="field.kind === 'year' ? 1600 : 0"
        :max="maxNumber"
        :max-fraction-digits="field.kind === 'decimal' ? 2 : 0"
        fluid
        @update:model-value="update"
      />
      <InputText
        v-else
        :model-value="textValue"
        :type="field.kind === 'date' ? 'date' : 'text'"
        :maxlength="field.kind === 'date' ? undefined : maxLength"
        :id="inputId"
        fluid
        @update:model-value="update"
      />
    </div>
  </div>
</template>

<style scoped>
.home-property-field-row {
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
  padding: 0.4rem 0.65rem;
  min-height: 38px;
  border-bottom: 1px solid var(--p-content-border-color);
}

.home-property-field-row:last-child {
  border-bottom: 0;
}

.home-property-field-row > label {
  flex: 1;
  font-size: 0.8rem;
  font-weight: 400;
  color: var(--p-text-color);
}

.home-property-field-control {
  flex: 0 1 58%;
  min-width: 0;
}

.home-property-field-control :deep(.p-inputtext),
.home-property-field-control :deep(.p-select-label),
.home-property-field-control :deep(.p-inputnumber-input) {
  padding: 0.3rem 0.45rem;
  font-size: 0.8rem;
  min-width: 0;
}

.home-property-field-control :deep(.p-select-dropdown) {
  width: 1.8rem;
}
</style>
