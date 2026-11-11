<script setup lang="ts">
import { computed } from "vue";
import Select from "primevue/select";
import InputText from "primevue/inputtext";
import InputNumber from "primevue/inputnumber";
import type { CoverageField, VisibilityRule } from "../services/coverageBuilderApi";
import {
  comparesValue,
  initialCondition,
  isOptionType,
  operatorChoices,
  provinces,
  withOperator,
  type RuleOperator,
} from "../services/definition";

const props = defineProps<{ rule: VisibilityRule | undefined; fields: CoverageField[] }>();
const emit = defineEmits<{ change: [VisibilityRule | null] }>();
const choices = computed(() =>
  props.fields.map((field) => ({
    label: field.label || field.key || "Untitled field",
    value: field.id,
  })),
);
const controller = computed(() => props.fields.find((field) => field.id === props.rule?.field_id));
const operators = computed(() => operatorChoices(controller.value));
function setController(id: string | null) {
  if (!id) {
    emit("change", null);
    return;
  }
  const source = props.fields.find((field) => field.id === id);
  emit("change", { field_id: id, ...initialCondition(source) });
}
function setOperator(operator: RuleOperator) {
  if (props.rule) emit("change", withOperator(props.rule, operator, controller.value));
}
function patch(change: Partial<VisibilityRule>) {
  if (props.rule) emit("change", { ...props.rule, ...change });
}
</script>
<template>
  <div>
    <h4 class="text-sm font-semibold text-surface-700 mt-4 mb-2">Visibility</h4>
    <label for="rule-field" class="builder-label">Show when</label
    ><Select
      input-id="rule-field"
      :model-value="rule?.field_id"
      :options="choices"
      option-label="label"
      option-value="value"
      show-clear
      placeholder="Always visible"
      class="w-full"
      @update:model-value="setController"
    />
    <template v-if="rule">
      <Select
        :model-value="rule.operator"
        :options="operators"
        option-label="label"
        option-value="value"
        aria-label="Condition operator"
        class="w-full mt-2"
        @update:model-value="setOperator"
      />
      <template v-if="comparesValue(rule.operator)">
        <Select
          v-if="controller?.type === 'address'"
          :model-value="rule.value"
          :options="provinces"
          option-label="label"
          option-value="value"
          aria-label="Condition value"
          class="w-full mt-2"
          @update:model-value="patch({ value: $event ?? 'ON' })"
        />
        <Select
          v-else-if="controller?.type === 'checkbox'"
          :model-value="rule.value"
          :options="[
            { label: 'Checked', value: true },
            { label: 'Unchecked', value: false },
          ]"
          option-label="label"
          option-value="value"
          aria-label="Condition value"
          class="w-full mt-2"
          @update:model-value="patch({ value: $event })"
        />
        <Select
          v-else-if="controller && isOptionType(controller.type)"
          :model-value="rule.value"
          :options="controller.options"
          :option-label="(option) => option.label || option.value"
          option-value="value"
          placeholder="Choose an option"
          aria-label="Condition value"
          class="w-full mt-2"
          @update:model-value="patch({ value: $event ?? '' })"
        />
        <InputNumber
          v-else-if="controller?.type === 'number' || controller?.type === 'currency'"
          :model-value="typeof rule.value === 'number' ? rule.value : null"
          :use-grouping="controller?.type !== 'number' || controller.use_grouping === true"
          aria-label="Condition value"
          class="w-full mt-2"
          @update:model-value="patch({ value: $event ?? 0 })"
        />
        <InputText
          v-else
          :model-value="String(rule.value ?? '')"
          aria-label="Condition value"
          class="w-full mt-2"
          @update:model-value="patch({ value: $event ?? '' })"
        />
      </template>
      <p class="text-sm text-surface-500">
        Hidden answers are retained in the draft, but excluded from active output and validation.
      </p>
    </template>
  </div>
</template>
<style scoped>
.builder-label {
  display: block;
  font-size: 0.75rem;
  font-weight: 600;
  color: var(--p-text-muted-color);
  text-transform: uppercase;
  letter-spacing: 0.05em;
  margin-bottom: 0.25rem;
}
</style>
