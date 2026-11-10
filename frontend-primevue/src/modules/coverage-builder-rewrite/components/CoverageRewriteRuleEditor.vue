<script setup lang="ts">
import { computed } from "vue";
import Select from "primevue/select";
import InputText from "primevue/inputtext";
import InputNumber from "primevue/inputnumber";
import type { CoverageField, VisibilityRule } from "../services/coverageBuilderApi";
import { isChoiceType, provinces } from "../services/definition";

const props = defineProps<{ rule: VisibilityRule | undefined; fields: CoverageField[] }>();
const emit = defineEmits<{ change: [VisibilityRule | null] }>();
const choices = computed(() =>
  props.fields.map((field) => ({
    label: field.label || field.key || "Untitled field",
    value: field.id,
  })),
);
const controller = computed(() => props.fields.find((field) => field.id === props.rule?.field_id));
const operators = ["equals", "not_equals", "truthy", "falsy"] as const;
type Operator = VisibilityRule["operator"];
/** Member pickers only say whether someone is chosen; addresses compare their province. */
const operatorChoices = computed((): { label: string; value: Operator }[] =>
  controller.value?.type === "member"
    ? [
        { label: "Member chosen", value: "truthy" },
        { label: "No member chosen", value: "falsy" },
      ]
    : controller.value?.type === "address"
      ? [
          { label: "Province is", value: "equals" },
          { label: "Province is not", value: "not_equals" },
          { label: "Address entered", value: "truthy" },
          { label: "Address empty", value: "falsy" },
        ]
      : operators.map((operator) => ({ label: operator, value: operator })),
);
const compares = (operator: Operator) => operator === "equals" || operator === "not_equals";
function comparisonValue(source: CoverageField | undefined) {
  if (source?.type === "checkbox") return true;
  if (source?.type === "number" || source?.type === "currency") return 0;
  if (source?.type === "address") return source.default_province ?? "ON";
  if (source && isChoiceType(source.type)) return source.options[0]?.value ?? "";
  return "";
}
function setController(id: string | null) {
  if (!id) {
    emit("change", null);
    return;
  }
  const source = props.fields.find((field) => field.id === id);
  emit(
    "change",
    source?.type === "member"
      ? { field_id: id, operator: "truthy" }
      : { field_id: id, operator: "equals", value: comparisonValue(source) },
  );
}
// Truthy and falsy rules must not carry a comparison value, so it's dropped or restored with the operator.
function setOperator(operator: Operator) {
  if (!props.rule) return;
  const { value, ...rule } = props.rule;
  emit(
    "change",
    compares(operator)
      ? {
          ...rule,
          operator,
          value: value !== undefined ? value : comparisonValue(controller.value),
        }
      : { ...rule, operator },
  );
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
        :options="operatorChoices"
        option-label="label"
        option-value="value"
        aria-label="Condition operator"
        class="w-full mt-2"
        @update:model-value="setOperator"
      />
      <template v-if="compares(rule.operator)">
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
          v-else-if="controller && isChoiceType(controller.type)"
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
