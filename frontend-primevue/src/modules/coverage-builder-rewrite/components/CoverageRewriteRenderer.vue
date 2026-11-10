<script setup lang="ts">
import { computed } from "vue";
import InputText from "primevue/inputtext";
import Textarea from "primevue/textarea";
import InputNumber from "primevue/inputnumber";
import Checkbox from "primevue/checkbox";
import Select from "primevue/select";
import Message from "primevue/message";
import type {
  Answer,
  Answers,
  CoverageDefinition,
  CoverageField,
} from "../services/coverageBuilderApi";
import { activeFields, answerErrors } from "../services/definition";

const props = withDefaults(
  defineProps<{
    definition: CoverageDefinition;
    modelValue: Answers;
    design?: boolean;
    selectedId?: string;
    readonly?: boolean;
    validate?: boolean;
  }>(),
  { design: false, readonly: false, validate: false },
);
const emit = defineEmits<{ "update:modelValue": [Answers]; select: [string] }>();
const evaluation = computed(() => {
  try {
    return {
      fields: props.design
        ? props.definition.sections.flatMap((s) => s.groups.flatMap((g) => g.fields))
        : activeFields(props.definition, props.modelValue),
      errors: props.validate ? answerErrors(props.definition, props.modelValue) : {},
      error: "",
    };
  } catch (error) {
    return {
      fields: [],
      errors: {},
      error: error instanceof Error ? error.message : "Invalid form rules.",
    };
  }
});
const visibleIds = computed(() => new Set(evaluation.value.fields.map((field) => field.id)));
function update(field: CoverageField, value: Answer) {
  emit("update:modelValue", { ...props.modelValue, [field.id]: value });
}
const text = (field: CoverageField) =>
  typeof props.modelValue[field.id] === "string" ? String(props.modelValue[field.id]) : "";
const number = (field: CoverageField) =>
  typeof props.modelValue[field.id] === "number" ? (props.modelValue[field.id] as number) : null;
</script>
<template>
  <div class="rewrite-form" :class="`rewrite-form--${definition.layout}`">
    <Message v-if="evaluation.error" severity="error" :closable="false">{{
      evaluation.error
    }}</Message>
    <p v-if="!definition.sections.length" class="text-sm text-surface-500">
      Add a section to begin.
    </p>
    <section v-for="section in definition.sections" :key="section.id" class="rewrite-section">
      <h3 v-if="section.title" class="text-base font-semibold text-surface-900 m-0 mb-3">
        {{ section.title }}
      </h3>
      <div class="rewrite-columns" :class="{ 'rewrite-columns--two': section.columns === 2 }">
        <div v-for="column in section.columns" :key="column" class="rewrite-column">
          <template
            v-for="group in section.groups.filter((item) => item.column === column)"
            :key="group.id"
          >
            <section
              v-if="design || group.fields.some((field) => visibleIds.has(field.id))"
              class="rewrite-group"
            >
              <h4
                v-if="group.title"
                class="text-sm font-semibold text-surface-700 m-0 p-3 border-b border-surface-200"
              >
                {{ group.title }}
              </h4>
              <p v-if="design && !group.fields.length" class="text-sm text-surface-500 p-3 m-0">
                No fields yet.
              </p>
              <template v-for="field in group.fields" :key="field.id">
                <div
                  v-if="visibleIds.has(field.id)"
                  class="rewrite-field"
                  :class="{ 'rewrite-field--selected': design && selectedId === field.id }"
                >
                  <button
                    v-if="design && !readonly"
                    type="button"
                    class="rewrite-select-field"
                    :aria-label="`Edit ${field.label || 'untitled field'}`"
                    :aria-pressed="selectedId === field.id"
                    @click="emit('select', field.id)"
                  />
                  <div
                    class="rewrite-field-row"
                    :class="{
                      'rewrite-field-row--checkbox': field.type === 'checkbox',
                      'rewrite-field-row--right':
                        field.type === 'checkbox' && field.checkbox_label_position === 'right',
                    }"
                  >
                    <label
                      :for="readonly ? undefined : `rewrite-${field.id}`"
                      class="text-sm text-surface-700"
                      >{{ field.label || "Untitled field"
                      }}<span v-if="field.required" class="text-red-600 ml-1">*</span></label
                    >
                    <span v-if="readonly" class="text-sm font-semibold text-surface-900">{{
                      modelValue[field.id] ?? "—"
                    }}</span>
                    <Checkbox
                      v-else-if="field.type === 'checkbox'"
                      :input-id="`rewrite-${field.id}`"
                      :model-value="modelValue[field.id] === true"
                      binary
                      :disabled="design"
                      :invalid="!!evaluation.errors[field.id]"
                      @update:model-value="update(field, $event)"
                    />
                    <Select
                      v-else-if="field.type === 'select'"
                      :input-id="`rewrite-${field.id}`"
                      :model-value="modelValue[field.id]"
                      :options="field.options"
                      option-label="label"
                      option-value="value"
                      size="small"
                      class="w-full"
                      :disabled="design"
                      :invalid="!!evaluation.errors[field.id]"
                      show-clear
                      @update:model-value="update(field, $event)"
                    />
                    <InputNumber
                      v-else-if="field.type === 'number' || field.type === 'currency'"
                      :input-id="`rewrite-${field.id}`"
                      :model-value="number(field)"
                      :mode="field.type === 'currency' ? 'currency' : 'decimal'"
                      currency="CAD"
                      locale="en-CA"
                      :max-fraction-digits="field.type === 'currency' ? 2 : 6"
                      size="small"
                      class="w-full"
                      :disabled="design"
                      :invalid="!!evaluation.errors[field.id]"
                      @update:model-value="update(field, $event)"
                    />
                    <Textarea
                      v-else-if="field.type === 'textarea'"
                      :id="`rewrite-${field.id}`"
                      :model-value="text(field)"
                      rows="3"
                      class="w-full"
                      :disabled="design"
                      :invalid="!!evaluation.errors[field.id]"
                      @update:model-value="update(field, $event ?? '')"
                    />
                    <InputText
                      v-else
                      :id="`rewrite-${field.id}`"
                      :type="field.type === 'date' ? 'date' : 'text'"
                      :model-value="text(field)"
                      size="small"
                      class="w-full"
                      :disabled="design"
                      :invalid="!!evaluation.errors[field.id]"
                      @update:model-value="update(field, $event ?? '')"
                    />
                  </div>
                  <small
                    v-if="evaluation.errors[field.id]"
                    :id="`error-${field.id}`"
                    class="block text-red-600 mt-1"
                    role="alert"
                    >{{ evaluation.errors[field.id] }}</small
                  >
                  <small v-if="design && field.show_when" class="block text-surface-500 mt-1"
                    >Conditional</small
                  >
                </div>
              </template>
            </section>
          </template>
        </div>
      </div>
    </section>
  </div>
</template>
<style scoped>
.rewrite-form {
  container-type: inline-size;
}
.rewrite-section + .rewrite-section {
  margin-top: 1.5rem;
}
.rewrite-columns,
.rewrite-column {
  display: grid;
  gap: 1rem;
  align-items: start;
  min-width: 0;
}
.rewrite-group {
  border: 1px solid var(--p-surface-200);
  border-radius: 0.5rem;
  overflow-wrap: anywhere;
  min-width: 0;
  background: var(--p-surface-0);
}
.rewrite-field {
  position: relative;
  padding: 0.65rem 0.85rem;
}
.rewrite-field + .rewrite-field {
  border-top: 1px solid var(--p-surface-200);
}
.rewrite-field--selected {
  outline: 2px solid var(--p-primary-color);
  outline-offset: -2px;
}
.rewrite-field-row {
  display: grid;
  gap: 0.5rem;
  align-items: center;
}
.rewrite-form--compact .rewrite-field-row,
.rewrite-field-row--checkbox {
  grid-template-columns: minmax(0, 42fr) minmax(0, 58fr);
}
.rewrite-field-row--right {
  grid-template-columns: auto minmax(0, 1fr) !important;
}
.rewrite-field-row--right label {
  grid-column: 2;
  grid-row: 1;
}
.rewrite-field-row--right > :nth-child(2) {
  grid-column: 1;
  grid-row: 1;
}
.rewrite-select-field {
  position: absolute;
  inset: 0;
  z-index: 1;
  width: 100%;
  border: 0;
  background: transparent;
  cursor: pointer;
  border-radius: 0.25rem;
}
.rewrite-select-field:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: -3px;
}
.rewrite-field :deep(.p-inputnumber-input) {
  width: 100%;
  min-width: 0;
}
@container (min-width: 52rem) {
  .rewrite-columns--two {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
