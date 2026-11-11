<script setup lang="ts">
import { computed } from "vue";
import Button from "primevue/button";
import InputNumber from "primevue/inputnumber";
import InputText from "primevue/inputtext";
import Message from "primevue/message";
import Select from "primevue/select";
import {
  comparesValue,
  initialCondition,
  isOptionType,
  operatorChoices,
  provinces,
  withOperator,
  type RuleOperator,
} from "../services/definition";
import { formRuleSourceKey, type FormRuleSource } from "../services/formDefinition";
import type { FormVisibilityRule } from "../services/formsApi";

const props = defineProps<{
  id: string;
  showWhen: FormVisibilityRule | undefined;
  sources: FormRuleSource[];
  loading: boolean;
  sourceError: string;
  previousPageCount: number;
}>();
const emit = defineEmits<{
  change: [FormVisibilityRule | null];
  retry: [];
}>();

const sourceKey = (rule: FormVisibilityRule | undefined) =>
  rule
    ? formRuleSourceKey(rule.page_placement_id, rule.component_placement_id, rule.field_id)
    : null;
const selected = computed(() =>
  props.sources.find((source) => source.key === sourceKey(props.showWhen)),
);
const operators = computed(() => operatorChoices(selected.value?.field));
function setSource(key: string | null) {
  const source = props.sources.find((candidate) => candidate.key === key);
  if (!source) {
    emit("change", null);
    return;
  }
  emit("change", {
    page_placement_id: source.page_placement_id,
    component_placement_id: source.component_placement_id,
    field_id: source.field.id,
    ...initialCondition(source.field),
  });
}
function setOperator(operator: RuleOperator) {
  if (props.showWhen) emit("change", withOperator(props.showWhen, operator, selected.value?.field));
}
function setValue(value: string | number | boolean) {
  if (props.showWhen) emit("change", { ...props.showWhen, value });
}
</script>
<template>
  <div
    :id="`page-rule-editor-${id}`"
    class="mt-3 rounded-md border border-surface-200 dark:border-surface-700 p-3"
  >
    <h4 class="text-sm font-semibold text-surface-900 m-0 mb-2">Page visibility</h4>
    <p class="text-xs text-surface-500 m-0 mb-2">
      This page is always shown unless an earlier page's answer matches.
    </p>
    <Message v-if="previousPageCount === 0" severity="info" size="small" :closable="false">
      Add an earlier regular page before setting a visibility rule.
    </Message>
    <Message v-else-if="sourceError" severity="error" size="small" :closable="false">
      {{ sourceError }}
      <Button label="Retry" text size="small" @click="emit('retry')" />
    </Message>
    <p v-else-if="loading" role="status" class="text-sm text-surface-500 m-0">
      Loading earlier page fields…
    </p>
    <template v-else>
      <label :for="`page-rule-source-${id}`" class="builder-label">Show when</label>
      <Select
        :input-id="`page-rule-source-${id}`"
        :model-value="sourceKey(showWhen)"
        :options="sources"
        option-label="label"
        option-value="key"
        show-clear
        placeholder="Always visible"
        class="w-full"
        @update:model-value="setSource($event)"
      />
      <template v-if="showWhen && selected">
        <Select
          :input-id="`page-rule-operator-${id}`"
          :model-value="showWhen.operator"
          :options="operators"
          option-label="label"
          option-value="value"
          :aria-label="`Visibility condition operator for ${id}`"
          class="w-full mt-2"
          @update:model-value="setOperator($event)"
        />
        <Select
          v-if="comparesValue(showWhen.operator) && selected.field.type === 'address'"
          :input-id="`page-rule-value-${id}`"
          :model-value="showWhen.value"
          :options="provinces"
          option-label="label"
          option-value="value"
          aria-label="Visibility condition value"
          class="w-full mt-2"
          @update:model-value="setValue($event ?? 'ON')"
        />
        <Select
          v-else-if="comparesValue(showWhen.operator) && selected.field.type === 'checkbox'"
          :input-id="`page-rule-value-${id}`"
          :model-value="showWhen.value"
          :options="[
            { label: 'Checked', value: true },
            { label: 'Unchecked', value: false },
          ]"
          option-label="label"
          option-value="value"
          aria-label="Visibility condition value"
          class="w-full mt-2"
          @update:model-value="setValue($event)"
        />
        <Select
          v-else-if="comparesValue(showWhen.operator) && isOptionType(selected.field.type)"
          :input-id="`page-rule-value-${id}`"
          :model-value="showWhen.value"
          :options="selected.field.options"
          :option-label="(option) => option.label || option.value"
          option-value="value"
          placeholder="Choose an option"
          aria-label="Visibility condition value"
          class="w-full mt-2"
          @update:model-value="setValue($event ?? '')"
        />
        <InputNumber
          v-else-if="
            comparesValue(showWhen.operator) &&
            (selected.field.type === 'number' || selected.field.type === 'currency')
          "
          :input-id="`page-rule-value-${id}`"
          :model-value="typeof showWhen.value === 'number' ? showWhen.value : null"
          aria-label="Visibility condition value"
          class="w-full mt-2"
          @update:model-value="setValue($event ?? 0)"
        />
        <InputText
          v-else-if="comparesValue(showWhen.operator)"
          :id="`page-rule-value-${id}`"
          :type="selected.field.type === 'date' ? 'date' : 'text'"
          :model-value="String(showWhen.value ?? '')"
          aria-label="Visibility condition value"
          class="w-full mt-2"
          @update:model-value="setValue($event ?? '')"
        />
        <p class="text-xs text-surface-500 m-0 mt-2">
          A hidden controller cannot show this page. Its test answers are retained.
        </p>
      </template>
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
