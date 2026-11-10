<script setup lang="ts">
import { computed, nextTick, useId } from "vue";
import InputText from "primevue/inputtext";
import Textarea from "primevue/textarea";
import InputNumber from "primevue/inputnumber";
import Checkbox from "primevue/checkbox";
import RadioButton from "primevue/radiobutton";
import Select from "primevue/select";
import Message from "primevue/message";
import type {
  Answer,
  Answers,
  CoverageDefinition,
  CoverageField,
  CoverageGroup,
  CoverageOption,
  CoverageTable,
  SourceContext,
  TableColumn,
  TableRow,
} from "../services/coverageBuilderApi";
import {
  activeFields,
  activeRows,
  addressKey,
  addressLines,
  addressPartLabels,
  addressParts,
  addressValue,
  answerErrors,
  cellKey,
  effectiveAnswers,
  effectiveOptions,
  fieldsOf,
  formatPostalCode,
  includedKey,
  isLocked,
  isNotApplicable,
  memberOptions,
  provinces,
  rowIncluded,
  rowsOf,
  sourceCaption,
  type AddressPart,
} from "../services/definition";

const props = withDefaults(
  defineProps<{
    definition: CoverageDefinition;
    modelValue: Answers;
    /** Account and member data for locked fields and member pickers. */
    context?: SourceContext | null;
    design?: boolean;
    selectedId?: string;
    readonly?: boolean;
    validate?: boolean;
  }>(),
  { context: null, design: false, readonly: false, validate: false },
);
const emit = defineEmits<{ "update:modelValue": [Answers]; select: [string] }>();
// Reads use effective answers (defaults and locked values); writes always go to the raw answers.
const answers = computed(() => effectiveAnswers(props.definition, props.modelValue, props.context));
const evaluation = computed(() => {
  try {
    const fields = props.design
      ? fieldsOf(props.definition)
      : activeFields(props.definition, answers.value);
    return {
      fields,
      rows: props.design
        ? new Set(rowsOf(props.definition).map((row) => row.id))
        : activeRows(props.definition, answers.value, fields),
      errors: props.validate ? answerErrors(props.definition, props.modelValue, props.context) : {},
      error: "",
    };
  } catch (error) {
    return {
      fields: [],
      rows: new Set<string>(),
      errors: {} as Record<string, string>,
      error: error instanceof Error ? error.message : "Invalid form rules.",
    };
  }
});
const visibleIds = computed(() => new Set(evaluation.value.fields.map((field) => field.id)));
const groupVisible = (group: CoverageGroup) =>
  props.design ||
  (group.kind === "table"
    ? !!group.table?.rows.some((row) => evaluation.value.rows.has(row.id))
    : group.fields.some((field) => visibleIds.value.has(field.id)));
function setAnswer(key: string, value: Answer) {
  emit("update:modelValue", { ...props.modelValue, [key]: value });
}
function update(field: CoverageField, value: Answer) {
  setAnswer(field.id, value);
}
// Scopes radio names and ids so two renderers on one page never share a native radio group.
const uid = useId();
const labelId = (field: CoverageField) => `${uid}-label-${field.id}`;
const optionId = (field: CoverageField, option: CoverageOption) =>
  `${uid}-${field.id}-${option.id}`;
const answered = (field: CoverageField) => {
  const value = answers.value[field.id];
  return value !== undefined && value !== null && value !== "";
};
const clearable = (field: CoverageField) =>
  !field.required && !props.design && !props.readonly && answered(field);
async function clearChoice(field: CoverageField) {
  update(field, null);
  await nextTick();
  const first = field.options[0];
  // The Clear button unmounts once the answer is gone, so return focus to the group.
  if (first) document.getElementById(optionId(field, first))?.focus();
}
const textAt = (key: string) =>
  typeof answers.value[key] === "string" ? String(answers.value[key]) : "";
const numberAt = (key: string) =>
  typeof answers.value[key] === "number" ? (answers.value[key] as number) : null;
const text = (field: CoverageField) => textAt(field.id);
const number = (field: CoverageField) => numberAt(field.id);
// Groups (radio, address) and locked values have no single control for a <label for>.
const labelTag = (field: CoverageField) =>
  field.type === "radio" || field.type === "address" || isLocked(field) ? "span" : "label";
const labelFor = (field: CoverageField) =>
  props.readonly || labelTag(field) === "span" ? undefined : `rewrite-${field.id}`;
const partsOf = (field: CoverageField) =>
  addressParts.filter((part) => part !== "address2" || field.address_line2);
const partId = (field: CoverageField, part: AddressPart) => `${uid}-${field.id}-${part}`;
const partError = (field: CoverageField, part: AddressPart) =>
  evaluation.value.errors[addressKey(field.id, part)];
const partRequired = (field: CoverageField, part: AddressPart) =>
  field.required && part !== "address2";
function formatPostal(field: CoverageField) {
  const key = addressKey(field.id, "postal_code");
  const value = textAt(key);
  const formatted = formatPostalCode(value);
  if (formatted !== value) setAnswer(key, formatted);
}
const members = computed(() => memberOptions(props.context));
const addressText = (field: CoverageField) =>
  addressLines(addressValue(field, answers.value)).join("\n");
function lockedText(field: CoverageField) {
  if (field.type === "address") return addressText(field);
  const value = answers.value[field.id];
  return typeof value === "string" ? value : "";
}
function readonlyText(field: CoverageField) {
  if (field.type === "address") return addressText(field) || "—";
  if (field.type === "member")
    return members.value.find((member) => member.value === answers.value[field.id])?.label ?? "—";
  return answers.value[field.id] ?? "—";
}
const display = (value: Answer | undefined) =>
  value === true
    ? "Yes"
    : value === false
      ? "No"
      : value === null || value === undefined || value === ""
        ? "—"
        : value;
const tableTracks = (table: CoverageTable) =>
  [
    "minmax(8rem, 1.6fr)",
    ...table.columns.map(() => "minmax(0, 1fr)"),
    ...(table.included_column ? ["4.75rem"] : []),
  ].join(" ");
const declined = (table: CoverageTable, row: TableRow) =>
  !props.design && !rowIncluded(table, row, props.modelValue);
const cellLabel = (row: TableRow, column: TableColumn) =>
  `${row.label || "Untitled row"} ${column.label || "column"}`;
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
              v-if="groupVisible(group)"
              class="rewrite-group"
              :class="[
                `rewrite-group--${group.tone ?? 'neutral'}`,
                { 'rewrite-group--toned': group.tone && group.tone !== 'neutral' },
              ]"
            >
              <h4 v-if="group.title" class="rewrite-group-title text-sm font-semibold m-0 p-3">
                {{ group.title }}
              </h4>
              <div
                v-if="group.kind === 'table' && group.table"
                class="rewrite-table"
                :class="{
                  'rewrite-table--medium': group.table.columns.length >= 3,
                  'rewrite-table--wide': group.table.columns.length >= 5,
                }"
                role="table"
                :aria-label="group.title || 'Coverage table'"
                :style="{ '--rewrite-table-tracks': tableTracks(group.table) }"
              >
                <div class="rewrite-table-row rewrite-table-head" role="row">
                  <span role="columnheader" class="rewrite-table-heading">{{
                    group.table.row_header || "Coverage"
                  }}</span>
                  <span
                    v-for="column in group.table.columns"
                    :key="column.id"
                    role="columnheader"
                    class="rewrite-table-heading"
                  >
                    <button
                      v-if="design && !readonly"
                      type="button"
                      class="rewrite-column-button"
                      :class="{ 'rewrite-column-button--selected': selectedId === column.id }"
                      :aria-label="`Edit column ${column.label || 'untitled column'}`"
                      :aria-pressed="selectedId === column.id"
                      @click="emit('select', column.id)"
                    >
                      {{ column.label || "Untitled" }}
                    </button>
                    <template v-else>{{ column.label }}</template>
                  </span>
                  <span
                    v-if="group.table.included_column"
                    role="columnheader"
                    class="rewrite-table-heading rewrite-table-heading--center"
                    >{{ group.table.included_label || "Included" }}</span
                  >
                </div>
                <p
                  v-if="design && !group.table.rows.length"
                  class="text-sm text-surface-500 p-3 m-0"
                >
                  No rows yet.
                </p>
                <template v-for="row in group.table.rows" :key="row.id">
                  <div
                    v-if="evaluation.rows.has(row.id)"
                    role="row"
                    class="rewrite-table-row"
                    :class="{
                      'rewrite-table-row--declined': declined(group.table, row),
                      'rewrite-field--selected': design && selectedId === row.id,
                    }"
                  >
                    <span role="rowheader" class="rewrite-row-label text-sm text-surface-700"
                      ><!-- The overlay is positioned against the row; it sits here because ARIA rows only own cells. -->
                      <button
                        v-if="design && !readonly"
                        type="button"
                        class="rewrite-select-field"
                        :aria-label="`Edit row ${row.label || 'untitled row'}`"
                        :aria-pressed="selectedId === row.id"
                        @click="emit('select', row.id)"
                      /><span
                        >{{ row.label || "Untitled row"
                        }}<span v-if="row.required" class="text-red-600 ml-1">*</span
                        ><small v-if="design && row.show_when" class="block text-surface-500"
                          >Conditional</small
                        ></span
                      ></span
                    >
                    <div
                      v-for="column in group.table.columns"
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
                        v-else-if="readonly"
                        class="rewrite-cell-static text-sm font-semibold text-surface-900"
                        >{{ display(modelValue[cellKey(row.id, column.id)]) }}</span
                      >
                      <Select
                        v-else-if="column.type === 'select'"
                        :model-value="modelValue[cellKey(row.id, column.id)]"
                        :options="effectiveOptions(row, column)"
                        option-label="label"
                        option-value="value"
                        size="small"
                        class="w-full"
                        show-clear
                        :aria-label="cellLabel(row, column)"
                        :disabled="design || declined(group.table, row)"
                        :invalid="!!evaluation.errors[cellKey(row.id, column.id)]"
                        @update:model-value="setAnswer(cellKey(row.id, column.id), $event)"
                      />
                      <InputNumber
                        v-else-if="column.type === 'number' || column.type === 'currency'"
                        :model-value="numberAt(cellKey(row.id, column.id))"
                        :mode="column.type === 'currency' ? 'currency' : 'decimal'"
                        currency="CAD"
                        locale="en-CA"
                        :max-fraction-digits="column.type === 'currency' ? 2 : 6"
                        size="small"
                        class="w-full"
                        :aria-label="cellLabel(row, column)"
                        :disabled="design || declined(group.table, row)"
                        :invalid="!!evaluation.errors[cellKey(row.id, column.id)]"
                        @update:model-value="setAnswer(cellKey(row.id, column.id), $event)"
                      />
                      <InputText
                        v-else
                        :model-value="textAt(cellKey(row.id, column.id))"
                        size="small"
                        class="w-full"
                        :aria-label="cellLabel(row, column)"
                        :disabled="design || declined(group.table, row)"
                        :invalid="!!evaluation.errors[cellKey(row.id, column.id)]"
                        @update:model-value="setAnswer(cellKey(row.id, column.id), $event ?? '')"
                      />
                      <small
                        v-if="evaluation.errors[cellKey(row.id, column.id)]"
                        class="block text-red-600 mt-1"
                        role="alert"
                        >{{ evaluation.errors[cellKey(row.id, column.id)] }}</small
                      >
                    </div>
                    <div
                      v-if="group.table.included_column"
                      role="cell"
                      class="rewrite-table-cell rewrite-table-included"
                    >
                      <span class="rewrite-cell-label" aria-hidden="true">{{
                        group.table.included_label || "Included"
                      }}</span>
                      <span v-if="readonly" class="text-sm font-semibold text-surface-900">{{
                        display(modelValue[includedKey(row.id)])
                      }}</span>
                      <Checkbox
                        v-else
                        :model-value="modelValue[includedKey(row.id)] === true"
                        binary
                        :aria-label="`${row.label || 'Untitled row'} ${group.table.included_label || 'Included'}`"
                        :disabled="design"
                        @update:model-value="setAnswer(includedKey(row.id), $event)"
                      />
                    </div>
                  </div>
                </template>
              </div>
              <p
                v-else-if="design && !group.fields.length"
                class="text-sm text-surface-500 p-3 m-0"
              >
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
                      'rewrite-field-row--radio': field.type === 'radio',
                      'rewrite-field-row--right':
                        field.type === 'checkbox' && field.checkbox_label_position === 'right',
                      'rewrite-field-row--address':
                        field.type === 'address' && !readonly && !isLocked(field),
                      'rewrite-field-row--top': isLocked(field) || field.type === 'address',
                    }"
                  >
                    <component
                      :is="labelTag(field)"
                      :id="labelId(field)"
                      :for="labelFor(field)"
                      class="rewrite-field-label text-sm text-surface-700"
                      >{{ field.label || "Untitled field"
                      }}<span v-if="field.required" class="text-red-600 ml-1">*</span></component
                    >
                    <div
                      v-if="isLocked(field)"
                      class="rewrite-locked"
                      role="group"
                      :aria-labelledby="labelId(field)"
                      :aria-describedby="
                        evaluation.errors[field.id] ? `error-${field.id}` : undefined
                      "
                    >
                      <span
                        class="rewrite-locked-value text-sm"
                        :class="{ 'rewrite-locked-value--empty': !lockedText(field) }"
                        >{{ lockedText(field) || (context ? "Not on file" : "—") }}</span
                      >
                      <span class="rewrite-locked-source">
                        <i class="pi pi-lock" aria-hidden="true" />{{
                          sourceCaption(field, definition)
                        }}
                      </span>
                    </div>
                    <span
                      v-else-if="readonly"
                      class="rewrite-readonly text-sm font-semibold text-surface-900"
                      >{{ readonlyText(field) }}</span
                    >
                    <Checkbox
                      v-else-if="field.type === 'checkbox'"
                      :input-id="`rewrite-${field.id}`"
                      :model-value="modelValue[field.id] === true"
                      binary
                      :disabled="design"
                      :invalid="!!evaluation.errors[field.id]"
                      @update:model-value="update(field, $event)"
                    />
                    <div
                      v-else-if="field.type === 'radio'"
                      class="rewrite-radio"
                      :class="`rewrite-radio--${field.radio_layout}`"
                    >
                      <div
                        v-if="field.options.length"
                        role="radiogroup"
                        class="rewrite-radio-options"
                        :aria-labelledby="labelId(field)"
                        :aria-required="field.required || undefined"
                        :aria-invalid="!!evaluation.errors[field.id] || undefined"
                        :aria-describedby="
                          evaluation.errors[field.id] ? `error-${field.id}` : undefined
                        "
                      >
                        <span
                          v-for="option in field.options"
                          :key="option.id"
                          class="rewrite-radio-option"
                        >
                          <RadioButton
                            :input-id="optionId(field, option)"
                            :name="`${uid}-${field.id}`"
                            :value="option.value"
                            :model-value="modelValue[field.id]"
                            size="small"
                            :disabled="design"
                            :invalid="!!evaluation.errors[field.id]"
                            @update:model-value="update(field, $event)"
                          />
                          <label :for="optionId(field, option)" class="text-sm text-surface-700">{{
                            option.label || option.value || "Untitled option"
                          }}</label>
                        </span>
                      </div>
                      <span v-else class="rewrite-radio-empty text-sm">No options yet.</span>
                      <button
                        v-if="clearable(field)"
                        type="button"
                        class="rewrite-radio-clear text-sm"
                        :aria-label="`Clear ${field.label || 'selection'}`"
                        @click="clearChoice(field)"
                      >
                        Clear
                      </button>
                    </div>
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
                    <Select
                      v-else-if="field.type === 'member'"
                      :input-id="`rewrite-${field.id}`"
                      :aria-labelledby="labelId(field)"
                      :model-value="answers[field.id]"
                      :options="members"
                      option-label="label"
                      option-value="value"
                      size="small"
                      class="w-full"
                      :disabled="design || !context"
                      :invalid="!!evaluation.errors[field.id]"
                      :placeholder="context ? 'Choose a member' : 'Load an account first'"
                      empty-message="No members on this account."
                      :show-clear="!field.required"
                      @update:model-value="update(field, $event ?? null)"
                    >
                      <template #option="{ option }">
                        <span class="rewrite-option">
                          <span>{{ option.label }}</span>
                          <span v-if="option.detail" class="rewrite-option-detail">{{
                            option.detail
                          }}</span>
                        </span>
                      </template>
                    </Select>
                    <div
                      v-else-if="field.type === 'address'"
                      class="rewrite-address"
                      role="group"
                      :aria-labelledby="labelId(field)"
                    >
                      <div class="rewrite-address-grid">
                        <div
                          v-for="part in partsOf(field)"
                          :key="part"
                          class="rewrite-address-part"
                          :class="`rewrite-address-part--${part}`"
                        >
                          <label
                            :id="`${partId(field, part)}-label`"
                            :for="partId(field, part)"
                            class="rewrite-address-label"
                            >{{ addressPartLabels[part]
                            }}<span
                              v-if="partRequired(field, part)"
                              class="text-red-600 ml-0.5"
                              aria-hidden="true"
                              >*</span
                            ></label
                          >
                          <Select
                            v-if="part === 'province'"
                            :input-id="partId(field, part)"
                            :aria-labelledby="`${partId(field, part)}-label`"
                            :model-value="answers[addressKey(field.id, part)]"
                            :options="provinces"
                            option-label="label"
                            option-value="value"
                            size="small"
                            class="w-full"
                            :disabled="design"
                            :invalid="!!partError(field, part)"
                            :show-clear="!field.required"
                            @update:model-value="
                              setAnswer(addressKey(field.id, part), $event ?? null)
                            "
                          >
                            <template #value="{ value }">{{ value || "\u00a0" }}</template>
                            <template #option="{ option }">
                              <span class="rewrite-option rewrite-option--inline">
                                <span>{{ option.label }}</span>
                                <span class="rewrite-option-detail">{{ option.value }}</span>
                              </span>
                            </template>
                          </Select>
                          <InputText
                            v-else
                            :id="partId(field, part)"
                            :model-value="textAt(addressKey(field.id, part))"
                            size="small"
                            class="w-full"
                            :class="{ 'rewrite-postal': part === 'postal_code' }"
                            :disabled="design"
                            :invalid="!!partError(field, part)"
                            :aria-required="partRequired(field, part) || undefined"
                            :aria-describedby="
                              partError(field, part) ? `${partId(field, part)}-error` : undefined
                            "
                            @update:model-value="
                              setAnswer(addressKey(field.id, part), $event ?? '')
                            "
                            @blur="part === 'postal_code' && formatPostal(field)"
                          />
                          <small
                            v-if="partError(field, part)"
                            :id="`${partId(field, part)}-error`"
                            class="block text-red-600"
                            role="alert"
                            >{{ partError(field, part) }}</small
                          >
                        </div>
                      </div>
                    </div>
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
  /* Height of a size="small" control, so text-only cells and labels line up with inputs. */
  --rewrite-control-height: calc(
    var(--p-form-field-sm-font-size) * 1.5 + var(--p-form-field-sm-padding-y) * 2 + 2px
  );
  /* Plain muted text dips under 4.5:1 on tinted groups. */
  --rewrite-muted: color-mix(in srgb, var(--p-text-muted-color) 80%, var(--p-text-color));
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
  --group-bg: var(--p-content-background);
  --group-line: var(--p-content-border-color);
  --group-head-bg: transparent;
  --group-head-text: var(--p-text-color);
  border: 1px solid var(--group-line);
  border-radius: 0.5rem;
  overflow-wrap: anywhere;
  min-width: 0;
  background: var(--group-bg);
}
/* Surface tokens flip under .app-dark, so mixing against them adapts tones to both themes. */
.rewrite-group--toned {
  --group-bg: color-mix(in srgb, var(--tone) 6%, var(--p-content-background));
  --group-line: color-mix(in srgb, var(--tone) 30%, var(--p-content-background));
  --group-head-bg: color-mix(in srgb, var(--tone) 13%, var(--p-content-background));
  --group-head-text: color-mix(in srgb, var(--tone) 50%, var(--p-text-hover-color));
}
.rewrite-group--blue {
  --tone: var(--p-blue-500);
}
.rewrite-group--green {
  --tone: var(--p-green-500);
}
.rewrite-group--amber {
  --tone: var(--p-amber-500);
}
.rewrite-group--rose {
  --tone: var(--p-rose-500);
}
.rewrite-group--violet {
  --tone: var(--p-violet-500);
}
.rewrite-group-title {
  color: var(--group-head-text);
  background: var(--group-head-bg);
  border-bottom: 1px solid var(--group-line);
  border-radius: 0.5rem 0.5rem 0 0;
}
.rewrite-field {
  position: relative;
  padding: 0.65rem 0.85rem;
}
.rewrite-field + .rewrite-field {
  border-top: 1px solid var(--group-line);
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
.rewrite-field-row--radio,
.rewrite-field-row--top {
  align-items: start;
}
/* Compact address labels sit beside the street input, not beside its small caption. */
.rewrite-form--compact .rewrite-field-row--address > .rewrite-field-label {
  padding-top: calc(1.2rem + (var(--rewrite-control-height) - 1.25rem) / 2);
}
.rewrite-address {
  container: rewrite-address / inline-size;
  min-width: 0;
}
.rewrite-address-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0.5rem 0.625rem;
}
.rewrite-address-part {
  display: flex;
  flex-direction: column;
  gap: 0.2rem;
  min-width: 0;
}
.rewrite-address-part--address1,
.rewrite-address-part--address2,
.rewrite-address-part--city {
  grid-column: 1 / -1;
}
/* City, province and postal code share one line once there's room for all three. */
@container rewrite-address (min-width: 26rem) {
  .rewrite-address-grid {
    grid-template-columns: minmax(0, 1fr) minmax(5.5rem, 8rem) minmax(6.5rem, 7.5rem);
  }
  .rewrite-address-part--city {
    grid-column: auto;
  }
}
.rewrite-address-label {
  font-size: 0.75rem;
  line-height: 1rem;
  color: var(--rewrite-muted);
}
.rewrite-postal {
  text-transform: uppercase;
}
.rewrite-locked {
  display: flex;
  flex-direction: column;
  gap: 0.125rem;
  min-width: 0;
}
.rewrite-locked-value {
  font-weight: 600;
  line-height: 1.25rem;
  color: var(--p-text-color);
  white-space: pre-line;
}
.rewrite-locked-value--empty {
  font-weight: 400;
  color: var(--rewrite-muted);
}
.rewrite-locked-source {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  font-size: 0.75rem;
  line-height: 1rem;
  color: var(--rewrite-muted);
}
.rewrite-locked-source .pi {
  font-size: 0.65rem;
}
.rewrite-readonly {
  white-space: pre-line;
}
.rewrite-option {
  display: flex;
  flex-direction: column;
  min-width: 0;
}
.rewrite-option--inline {
  flex-direction: row;
  align-items: baseline;
  justify-content: space-between;
  gap: 1rem;
  width: 100%;
}
.rewrite-option-detail {
  font-size: 0.75rem;
  color: var(--p-text-muted-color);
}
.rewrite-radio,
.rewrite-radio-options {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  min-width: 0;
}
.rewrite-radio {
  gap: 0.375rem 1rem;
}
.rewrite-radio-options {
  gap: 0.375rem 1.25rem;
}
.rewrite-radio--vertical,
.rewrite-radio--vertical .rewrite-radio-options {
  flex-direction: column;
  align-items: flex-start;
}
.rewrite-radio-option {
  display: inline-flex;
  align-items: flex-start;
  gap: 0.5rem;
  min-width: 0;
}
/* Centre the radio on the first text-sm line (1.25rem) so wrapped option labels hang beside it. */
.rewrite-radio-option :deep(.p-radiobutton) {
  flex: none;
  margin-top: calc((1.25rem - var(--p-radiobutton-sm-height, 1rem)) / 2);
}
.rewrite-radio-option label {
  cursor: pointer;
}
.rewrite-radio-empty {
  /* Plain muted text dips under 4.5:1 on tinted groups. */
  color: color-mix(in srgb, var(--p-text-muted-color) 80%, var(--p-text-color));
}
.rewrite-radio-clear {
  /* Padding enlarges the hit area; the matching negative margin keeps it aligned with the options. */
  padding: 0.125rem 0.375rem;
  margin: -0.125rem -0.375rem;
  border: 0;
  border-radius: 0.25rem;
  background: transparent;
  /* Mixing toward body ink keeps the link above 4.5:1 on every group tone in both themes. */
  color: color-mix(in srgb, var(--p-primary-color) 65%, var(--p-text-color));
  text-decoration: underline;
  text-decoration-color: color-mix(in srgb, currentColor 35%, transparent);
  text-underline-offset: 0.2em;
  cursor: pointer;
}
.rewrite-radio-clear:hover {
  text-decoration-color: currentColor;
}
.rewrite-radio-clear:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: 0;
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
.rewrite-table {
  container: coverage-table / inline-size;
}
.rewrite-table-row {
  position: relative;
  display: grid;
  grid-template-columns: var(--rewrite-table-tracks);
  gap: 0.5rem;
  align-items: start;
  padding: 0.5rem 0.85rem;
}
.rewrite-table-head {
  align-items: end;
}
.rewrite-row-label,
.rewrite-cell-static,
.rewrite-table-included {
  display: flex;
  align-items: center;
  min-height: var(--rewrite-control-height);
}
.rewrite-table-row + .rewrite-table-row {
  border-top: 1px solid var(--group-line);
}
.rewrite-table-head {
  padding-block: 0.4rem;
}
.rewrite-table-heading {
  min-width: 0;
  font-size: 0.75rem;
  font-weight: 600;
  letter-spacing: 0.05em;
  text-transform: uppercase;
  color: var(--p-text-muted-color);
}
.rewrite-group--toned .rewrite-table-heading {
  color: var(--group-head-text);
}
.rewrite-table-heading--center,
.rewrite-table-included {
  text-align: center;
  justify-self: center;
}
.rewrite-column-button {
  max-width: 100%;
  padding: 0.15rem 0.35rem;
  margin-left: -0.35rem;
  border: 1px dashed transparent;
  border-radius: 0.25rem;
  background: transparent;
  font: inherit;
  letter-spacing: inherit;
  text-transform: inherit;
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
  font-weight: 600;
  letter-spacing: 0.05em;
  text-transform: uppercase;
  color: var(--p-text-muted-color);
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
.rewrite-table-row--declined .rewrite-row-label,
.rewrite-table-row--declined .rewrite-table-cell:not(.rewrite-table-included) {
  opacity: 0.55;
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
}
@container (min-width: 52rem) {
  .rewrite-columns--two {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
/* Narrow compact forms give addresses the full width, with the label above. */
@container (max-width: 30rem) {
  .rewrite-form--compact .rewrite-field-row--address {
    grid-template-columns: minmax(0, 1fr);
  }
  .rewrite-form--compact .rewrite-field-row--address > .rewrite-field-label {
    padding-top: 0;
  }
}
</style>
