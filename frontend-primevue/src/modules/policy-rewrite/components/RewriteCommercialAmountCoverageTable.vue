<script setup lang="ts" generic="K extends string">
import { useId } from "vue";
import Checkbox from "primevue/checkbox";
import InputNumber from "primevue/inputnumber";
import type { RewriteCommercialAmountCoverage } from "@/services/policyRewriteApi";
import RewriteCommercialCoverageGroup from "./RewriteCommercialCoverageGroup.vue";

const props = defineProps<{
  title: string;
  tone?: "blue" | "neutral";
  rows: ReadonlyArray<
    | {
        kind: "coverage";
        key: K;
        label: string;
        checkbox?: boolean;
        deductible?: boolean;
        limit?: boolean;
      }
    | { kind: "spacer" }
  >;
  modelValue: Partial<Record<K, RewriteCommercialAmountCoverage>>;
  readonly?: boolean;
  collapsible?: boolean;
}>();
const emit = defineEmits<{
  "update:modelValue": [value: Partial<Record<K, RewriteCommercialAmountCoverage>>];
}>();
const id = useId();
const columns = [
  { key: "deductible", label: "Deductible" },
  { key: "limit", label: "Limit" },
] as const;

function update(
  row: Extract<(typeof props.rows)[number], { kind: "coverage" }>,
  changes: Partial<RewriteCommercialAmountCoverage>,
) {
  if (props.readonly) return;
  if (
    changes.included === undefined &&
    row.checkbox !== false &&
    !props.modelValue[row.key]?.included
  )
    return;
  emit("update:modelValue", {
    ...props.modelValue,
    [row.key]: { ...props.modelValue[row.key], ...changes },
  });
}
</script>

<template>
  <RewriteCommercialCoverageGroup :title="title" :tone="tone ?? 'blue'" :collapsible="collapsible">
    <div role="table" :aria-label="title" class="amount-table">
      <div role="row" class="amount-row amount-head">
        <span role="columnheader">Coverage</span>
        <span v-for="column in columns" :key="column.key" role="columnheader">{{
          column.label
        }}</span>
      </div>
      <template v-for="(row, index) in rows" :key="index">
        <div v-if="row.kind === 'spacer'" aria-hidden="true" class="amount-row amount-spacer"></div>
        <div v-else role="row" class="amount-row">
          <span role="rowheader" class="amount-label text-sm text-surface-700">
            <Checkbox
              v-if="row.checkbox !== false"
              :input-id="`${id}-${row.key}`"
              :model-value="modelValue[row.key]?.included ?? false"
              binary
              :disabled="readonly"
              @update:model-value="update(row, { included: $event })"
            />
            <span v-else class="checkbox-placeholder" aria-hidden="true"></span>
            <label v-if="row.checkbox !== false" :for="`${id}-${row.key}`">{{ row.label }}</label>
            <span v-else>{{ row.label }}</span>
          </span>
          <div v-for="column in columns" :key="column.key" role="cell" class="amount-cell">
            <span class="cell-label" aria-hidden="true">{{ column.label }}</span>
            <InputNumber
              v-if="row[column.key] !== false"
              :model-value="modelValue[row.key]?.[column.key] ?? null"
              :aria-label="`${row.label} ${column.label.toLowerCase()}`"
              :readonly="readonly"
              :disabled="row.checkbox !== false && !modelValue[row.key]?.included"
              :min="0"
              :max-fraction-digits="2"
              mode="currency"
              currency="CAD"
              locale="en-CA"
              size="small"
              fluid
              @update:model-value="update(row, { [column.key]: $event })"
            />
            <span v-else class="amount-static">
              <span aria-hidden="true" class="text-surface-300">—</span>
              <span class="sr-only">Not applicable</span>
            </span>
          </div>
        </div>
      </template>
    </div>
  </RewriteCommercialCoverageGroup>
</template>

<style scoped>
.amount-table {
  container: commercial-amount-table / inline-size;
}
.amount-row {
  display: grid;
  grid-template-columns: minmax(0, 1.6fr) repeat(2, minmax(0, 1fr));
  gap: 0.5rem;
  align-items: start;
  padding: var(--row-pad-y) var(--row-pad-x);
}
.amount-row + .amount-row {
  border-top: 1px solid var(--group-line);
}
.amount-head {
  padding-block: var(--band-pad-y);
  font-size: 0.875rem;
  line-height: 1.25rem;
  font-weight: 600;
  color: var(--group-head-text);
}
.amount-label,
.amount-static {
  display: flex;
  align-items: center;
  min-height: var(--control-height);
}
.amount-label {
  gap: 0.5rem;
  min-width: 0;
  line-height: calc(var(--control-height) / 2);
}
.amount-label > :first-child {
  flex: none;
}
.amount-label label {
  cursor: pointer;
}
.checkbox-placeholder {
  width: var(--p-checkbox-width);
}
.amount-cell {
  min-width: 0;
}
.amount-cell :deep(.p-inputnumber-input) {
  width: 100%;
  min-width: 0;
}
.cell-label {
  display: none;
  margin-bottom: 0.15rem;
  font-size: 0.75rem;
  line-height: 1rem;
  color: color-mix(in srgb, var(--p-text-muted-color) 80%, var(--p-text-color));
}
.amount-spacer {
  min-height: calc(var(--control-height) + 2 * var(--row-pad-y));
}
@container commercial-amount-table (max-width: 28rem) {
  .amount-head {
    display: none;
  }
  .amount-row {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .amount-label {
    grid-column: 1 / -1;
    min-height: auto;
  }
  .cell-label {
    display: block;
  }
}
</style>
