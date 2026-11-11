<script setup lang="ts">
import { computed } from "vue";
import InputText from "primevue/inputtext";
import InputNumber from "primevue/inputnumber";
import Checkbox from "primevue/checkbox";
import Select from "primevue/select";
import type {
  CoverageTable,
  RowInput,
  TableColumn,
  TableRow,
} from "../services/coverageBuilderApi";
import {
  cellKey,
  effectiveOptions,
  includedKey,
  isNotApplicable,
  rowHasIncluded,
  rowIncluded,
} from "../services/definition";
import { display, useRenderer } from "./rendererContext";

const props = defineProps<{ table: CoverageTable; title: string }>();
const state = useRenderer();
const includedLabel = computed(() => props.table.included_label || "Included");
const hasIncluded = computed(() =>
  props.table.rows.some((row) => state.rows.has(row.id) && rowHasIncluded(props.table, row)),
);
const includedLeft = computed(() => hasIncluded.value && props.table.included_position === "left");
const includedRight = computed(() => hasIncluded.value && props.table.included_position !== "left");
const hasInputs = computed(() => props.table.rows.some((row) => row.inputs?.length));
// Rows with extra inputs need a wider coverage track; left checkboxes live inside it.
const tracks = computed(() =>
  [
    hasInputs.value ? "minmax(13rem, 2.4fr)" : "minmax(8rem, 1.6fr)",
    ...props.table.columns.map(() => "minmax(0, 1fr)"),
    ...(includedRight.value ? ["4.75rem"] : []),
  ].join(" "),
);
const textAt = (key: string) =>
  typeof state.answers[key] === "string" ? String(state.answers[key]) : "";
const numberAt = (key: string) =>
  typeof state.answers[key] === "number" ? (state.answers[key] as number) : null;
const declined = (row: TableRow) => !state.design && !rowIncluded(props.table, row, state.raw);
const rowName = (row: TableRow) => row.label || "Untitled row";
const cellLabel = (row: TableRow, column: TableColumn) =>
  `${rowName(row)} ${column.label || "column"}`;
const includedId = (row: TableRow) => `${state.uid}-${row.id}-included`;
const inputId = (input: RowInput) => `rewrite-${input.id}`;
const inputLabel = (row: TableRow, input: RowInput) =>
  `${rowName(row)} ${input.label || "input"}${input.unit ? `, in ${input.unit}` : ""}`;
const inputText = (input: RowInput) => {
  const value = display(state.raw[input.id]);
  return value !== "—" && input.unit ? `${value} ${input.unit}` : value;
};
</script>
<template>
  <div
    class="rewrite-table"
    :class="{
      'rewrite-table--medium': table.columns.length >= 3,
      'rewrite-table--wide': table.columns.length >= 5,
      'rewrite-table--untitled': !title,
    }"
    role="table"
    :aria-label="title || 'Coverage table'"
    :style="{ '--rewrite-table-tracks': tracks }"
  >
    <div class="rewrite-table-row rewrite-table-head" role="row">
      <span role="columnheader" class="rewrite-table-heading">{{
        table.row_header || "Coverage"
      }}</span>
      <span
        v-for="column in table.columns"
        :key="column.id"
        role="columnheader"
        class="rewrite-table-heading"
      >
        <button
          v-if="state.design && !state.readOnly"
          type="button"
          class="rewrite-column-button"
          :class="{ 'rewrite-column-button--selected': state.selectedId === column.id }"
          :aria-label="`Edit column ${column.label || 'untitled column'}`"
          :aria-pressed="state.selectedId === column.id"
          @click="state.select(column.id)"
        >
          {{ column.label || "Untitled" }}
        </button>
        <template v-else>{{ column.label }}</template>
      </span>
      <span
        v-if="includedRight"
        role="columnheader"
        class="rewrite-table-heading rewrite-table-heading--center"
        >{{ includedLabel }}</span
      >
    </div>
    <p v-if="state.design && !table.rows.length" class="rewrite-table-empty text-sm p-3 m-0">
      No rows yet.
    </p>
    <template v-for="row in table.rows" :key="row.id">
      <div
        v-if="row.type === 'spacer'"
        class="rewrite-table-row rewrite-table-row--spacer"
        :class="{ 'rewrite-table-row--selected': state.design && state.selectedId === row.id }"
        :role="state.design && !state.readOnly ? 'row' : undefined"
        :aria-hidden="!state.design || state.readOnly ? true : undefined"
      >
        <span
          class="rewrite-table-spacer-cell"
          :role="state.design && !state.readOnly ? 'cell' : undefined"
          :aria-colspan="
            state.design && !state.readOnly
              ? table.columns.length + 1 + Number(includedRight)
              : undefined
          "
        >
          <template v-if="state.design && !state.readOnly">
            <button
              type="button"
              class="rewrite-select-field"
              aria-label="Edit blank row"
              :aria-pressed="state.selectedId === row.id"
              @click="state.select(row.id)"
            />
            <span class="text-sm text-surface-500">Blank row</span>
          </template>
        </span>
      </div>
      <div
        v-else-if="state.rows.has(row.id)"
        role="row"
        class="rewrite-table-row"
        :class="{
          'rewrite-table-row--declined': declined(row),
          'rewrite-table-row--selected': state.design && state.selectedId === row.id,
        }"
      >
        <span role="rowheader" class="rewrite-row-label text-sm text-surface-700"
          ><!-- The overlay is positioned against the row; it sits here because ARIA rows only own cells. -->
          <button
            v-if="state.design && !state.readOnly"
            type="button"
            class="rewrite-select-field"
            :aria-label="`Edit row ${row.label || 'untitled row'}`"
            :aria-pressed="state.selectedId === row.id"
            @click="state.select(row.id)"
          />
          <Checkbox
            v-if="includedLeft && rowHasIncluded(table, row)"
            :input-id="includedId(row)"
            :model-value="state.raw[includedKey(row.id)] === true"
            binary
            class="rewrite-row-included"
            :aria-label="`${rowName(row)} ${includedLabel}`"
            :disabled="state.design"
            :readonly="state.readOnly"
            @update:model-value="state.setAnswer(includedKey(row.id), $event)"
          />
          <span
            v-else-if="includedLeft"
            class="rewrite-row-included-placeholder"
            aria-hidden="true"
          />
          <component
            :is="includedLeft && rowHasIncluded(table, row) && !state.readOnly ? 'label' : 'span'"
            :for="
              includedLeft && rowHasIncluded(table, row) && !state.readOnly
                ? includedId(row)
                : undefined
            "
            class="rewrite-row-name"
            >{{ rowName(row) }}<span v-if="row.required" class="text-red-600 ml-1">*</span
            ><small v-if="state.design && row.show_when" class="block text-surface-500"
              >Conditional</small
            ></component
          >
          <span
            v-for="input in row.inputs"
            :key="input.id"
            class="rewrite-row-input"
            :class="`rewrite-row-input--${input.type}`"
          >
            <span v-if="state.readOnly" class="rewrite-row-input-control">
              <span v-if="!input.unit" class="rewrite-row-input-label">{{ input.label }}</span>
              <span class="font-semibold text-surface-900">{{ inputText(input) }}</span>
            </span>
            <span v-else class="rewrite-row-input-control">
              <label v-if="!input.unit" :for="inputId(input)" class="rewrite-row-input-label">{{
                input.label || "Untitled input"
              }}</label>
              <InputText
                v-if="input.type === 'text'"
                :id="inputId(input)"
                :model-value="textAt(input.id)"
                size="small"
                :placeholder="input.unit ? input.label : undefined"
                :aria-label="input.unit ? inputLabel(row, input) : undefined"
                :disabled="state.design || declined(row)"
                :invalid="!!state.errors[input.id]"
                @update:model-value="state.setAnswer(input.id, $event ?? '')"
              />
              <InputNumber
                v-else
                :input-id="inputId(input)"
                :model-value="numberAt(input.id)"
                :mode="input.type === 'currency' ? 'currency' : 'decimal'"
                currency="CAD"
                locale="en-CA"
                :use-grouping="input.type === 'currency' || input.use_grouping === true"
                :max-fraction-digits="input.type === 'currency' ? 2 : 6"
                size="small"
                :placeholder="input.unit ? input.label : undefined"
                :aria-label="input.unit ? inputLabel(row, input) : undefined"
                :disabled="state.design || declined(row)"
                :invalid="!!state.errors[input.id]"
                @update:model-value="state.setAnswer(input.id, $event)"
              />
              <span v-if="input.unit" class="rewrite-unit" aria-hidden="true">{{
                input.unit
              }}</span>
            </span>
            <small v-if="state.errors[input.id]" class="block text-red-600" role="alert">{{
              state.errors[input.id]
            }}</small>
          </span></span
        >
        <div
          v-for="column in table.columns"
          :key="column.id"
          role="cell"
          class="rewrite-table-cell"
        >
          <span class="rewrite-cell-label" aria-hidden="true">{{ column.label }}</span>
          <span v-if="isNotApplicable(row, column)" class="rewrite-cell-static"
            ><span class="text-sm text-surface-300" aria-hidden="true">—</span
            ><span class="sr-only">Not applicable</span></span
          >
          <span
            v-else-if="state.readOnly"
            class="rewrite-cell-static text-sm font-semibold text-surface-900"
            >{{ display(state.raw[cellKey(row.id, column.id)]) }}</span
          >
          <Select
            v-else-if="column.type === 'select'"
            :model-value="state.raw[cellKey(row.id, column.id)]"
            :options="effectiveOptions(row, column)"
            option-label="label"
            option-value="value"
            size="small"
            class="w-full"
            show-clear
            :aria-label="cellLabel(row, column)"
            :disabled="state.design || declined(row)"
            :invalid="!!state.errors[cellKey(row.id, column.id)]"
            @update:model-value="state.setAnswer(cellKey(row.id, column.id), $event)"
          />
          <InputNumber
            v-else-if="column.type === 'number' || column.type === 'currency'"
            :model-value="numberAt(cellKey(row.id, column.id))"
            :mode="column.type === 'currency' ? 'currency' : 'decimal'"
            currency="CAD"
            locale="en-CA"
            :use-grouping="column.type === 'currency' || column.use_grouping === true"
            :max-fraction-digits="column.type === 'currency' ? 2 : 6"
            size="small"
            class="w-full"
            :aria-label="cellLabel(row, column)"
            :disabled="state.design || declined(row)"
            :invalid="!!state.errors[cellKey(row.id, column.id)]"
            @update:model-value="state.setAnswer(cellKey(row.id, column.id), $event)"
          />
          <InputText
            v-else
            :model-value="textAt(cellKey(row.id, column.id))"
            size="small"
            class="w-full"
            :aria-label="cellLabel(row, column)"
            :disabled="state.design || declined(row)"
            :invalid="!!state.errors[cellKey(row.id, column.id)]"
            @update:model-value="state.setAnswer(cellKey(row.id, column.id), $event ?? '')"
          />
          <small
            v-if="state.errors[cellKey(row.id, column.id)]"
            class="block text-red-600 mt-1"
            role="alert"
            >{{ state.errors[cellKey(row.id, column.id)] }}</small
          >
        </div>
        <div
          v-if="includedRight"
          role="cell"
          class="rewrite-table-cell rewrite-table-included"
          :class="{ 'rewrite-table-included--empty': !rowHasIncluded(table, row) }"
        >
          <template v-if="rowHasIncluded(table, row)">
            <span class="rewrite-cell-label" aria-hidden="true">{{ includedLabel }}</span>
            <span v-if="state.readOnly" class="text-sm font-semibold text-surface-900">{{
              display(state.raw[includedKey(row.id)])
            }}</span>
            <Checkbox
              v-else
              :model-value="state.raw[includedKey(row.id)] === true"
              binary
              :aria-label="`${rowName(row)} ${includedLabel}`"
              :disabled="state.design"
              @update:model-value="state.setAnswer(includedKey(row.id), $event)"
            />
          </template>
        </div>
      </div>
    </template>
  </div>
</template>
<style scoped>
.rewrite-table {
  container: coverage-table / inline-size;
}
.rewrite-table-row {
  position: relative;
  display: grid;
  grid-template-columns: var(--rewrite-table-tracks);
  gap: 0.5rem;
  align-items: start;
  padding: var(--rewrite-row-pad-y) var(--rewrite-row-pad-x);
}
.rewrite-table-row + .rewrite-table-row {
  border-top: 1px solid var(--group-line);
}
.rewrite-table-row--selected {
  outline: 2px solid var(--p-primary-color);
  outline-offset: -2px;
}
.rewrite-table-spacer-cell {
  grid-column: 1 / -1;
  min-height: var(--rewrite-control-height);
  display: flex;
  align-items: center;
}
/* The column headings read like the group title and take the same one-row band. */
.rewrite-table-head {
  align-items: end;
  padding-block: var(--rewrite-band-pad-y);
}
.rewrite-table--untitled .rewrite-table-head {
  background: var(--group-head-bg);
  border-radius: 0.5rem 0.5rem 0 0;
}
.rewrite-table-heading {
  min-width: 0;
  font-size: 0.875rem;
  line-height: 1.25rem;
  font-weight: 600;
  color: var(--group-head-text);
}
.rewrite-table-heading--center,
.rewrite-table-included {
  text-align: center;
  justify-self: center;
}
.rewrite-table-empty {
  color: var(--rewrite-muted);
}
.rewrite-column-button {
  max-width: 100%;
  padding: 0.15rem 0.35rem;
  /* Cancels the padding and border, so the label sits exactly where a plain heading would. */
  margin: calc(-0.15rem - 1px) 0 calc(-0.15rem - 1px) calc(-0.35rem - 1px);
  border: 1px dashed transparent;
  border-radius: 0.25rem;
  background: transparent;
  font: inherit;
  color: inherit;
  text-align: left;
  cursor: pointer;
  overflow-wrap: anywhere;
}
.rewrite-column-button:hover,
.rewrite-column-button:focus-visible {
  border-color: var(--p-text-muted-color);
  outline: none;
}
.rewrite-column-button--selected {
  border-style: solid;
  border-color: var(--p-primary-color);
  color: var(--p-primary-color);
}
.rewrite-row-label,
.rewrite-cell-static,
.rewrite-table-included {
  display: flex;
  align-items: center;
  min-height: var(--rewrite-control-height);
}
.rewrite-row-label {
  flex-wrap: wrap;
  gap: 0.375rem 0.75rem;
  min-width: 0;
}
.rewrite-row-included {
  flex: none;
}
.rewrite-row-included-placeholder {
  flex: none;
  width: var(--p-checkbox-width);
  margin-right: -0.25rem;
}
/* With the checkbox on the left, the coverage name sits right beside it. */
.rewrite-row-included + .rewrite-row-name {
  margin-left: -0.25rem;
  cursor: pointer;
}
.rewrite-row-name {
  min-width: 0;
  line-height: var(--rewrite-label-leading);
}
.rewrite-row-input {
  display: inline-flex;
  flex-direction: column;
  gap: 0.15rem;
  min-width: 0;
}
.rewrite-row-input-control {
  display: inline-flex;
  align-items: center;
  gap: 0.375rem;
}
.rewrite-row-input-label {
  font-size: 0.75rem;
  line-height: 1rem;
  font-weight: 400;
  color: var(--rewrite-muted);
  white-space: nowrap;
}
.rewrite-row-input :deep(.p-inputnumber-input) {
  width: 6.5rem;
  min-width: 0;
}
.rewrite-row-input--currency :deep(.p-inputnumber-input) {
  width: 8rem;
}
.rewrite-row-input :deep(.p-inputtext:not(.p-inputnumber-input)) {
  width: 9rem;
}
.rewrite-unit {
  font-size: 0.875rem;
  color: var(--rewrite-muted);
  white-space: nowrap;
}
.rewrite-table-cell {
  min-width: 0;
}
.rewrite-table-cell :deep(.p-inputnumber-input) {
  width: 100%;
  min-width: 0;
}
.rewrite-cell-label {
  display: none;
  margin-bottom: 0.15rem;
  font-size: 0.75rem;
  line-height: 1rem;
  color: var(--rewrite-muted);
}
.rewrite-table-included {
  display: flex;
  flex-direction: row-reverse;
  align-items: center;
  justify-content: center;
  gap: 0.5rem;
}
.rewrite-table-included .rewrite-cell-label {
  margin: 0;
}
.rewrite-table-row--declined .rewrite-row-name,
.rewrite-table-row--declined .rewrite-row-input,
.rewrite-table-row--declined .rewrite-table-cell:not(.rewrite-table-included) {
  opacity: 0.55;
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
/* Stack coverage lines before inputs get too narrow: 1-2 columns at 30rem, 3-4 at 43rem, 5-6 at 56rem. */
@container coverage-table (max-width: 30rem) {
  .rewrite-table-head {
    display: none;
  }
  .rewrite-table-row {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    row-gap: 0.4rem;
  }
  .rewrite-row-label {
    grid-column: 1 / -1;
    min-height: auto;
    font-weight: 600;
  }
  .rewrite-cell-label {
    display: block;
  }
  .rewrite-table-included {
    grid-column: 1 / -1;
    grid-row: 2;
    justify-self: start;
    min-height: auto;
  }
  .rewrite-table-included--empty {
    display: none;
  }
}
@container coverage-table (max-width: 43rem) {
  .rewrite-table--medium .rewrite-table-head {
    display: none;
  }
  .rewrite-table--medium .rewrite-table-row {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    row-gap: 0.4rem;
  }
  .rewrite-table--medium .rewrite-row-label {
    grid-column: 1 / -1;
    min-height: auto;
    font-weight: 600;
  }
  .rewrite-table--medium .rewrite-cell-label {
    display: block;
  }
  .rewrite-table--medium .rewrite-table-included {
    grid-column: 1 / -1;
    grid-row: 2;
    justify-self: start;
    min-height: auto;
  }
  .rewrite-table--medium .rewrite-table-included--empty {
    display: none;
  }
}
@container coverage-table (max-width: 56rem) {
  .rewrite-table--wide .rewrite-table-head {
    display: none;
  }
  .rewrite-table--wide .rewrite-table-row {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    row-gap: 0.4rem;
  }
  .rewrite-table--wide .rewrite-row-label {
    grid-column: 1 / -1;
    min-height: auto;
    font-weight: 600;
  }
  .rewrite-table--wide .rewrite-cell-label {
    display: block;
  }
  .rewrite-table--wide .rewrite-table-included {
    grid-column: 1 / -1;
    grid-row: 2;
    justify-self: start;
    min-height: auto;
  }
  .rewrite-table--wide .rewrite-table-included--empty {
    display: none;
  }
}
</style>
