<script setup lang="ts">
import { computed, nextTick } from "vue";
import InputText from "primevue/inputtext";
import Textarea from "primevue/textarea";
import InputNumber from "primevue/inputnumber";
import Checkbox from "primevue/checkbox";
import RadioButton from "primevue/radiobutton";
import Select from "primevue/select";
import type { Answer, CoverageField, CoverageOption } from "../services/coverageBuilderApi";
import {
  addressKey,
  addressLines,
  addressPartLabels,
  addressParts,
  addressValue,
  formatPostalCode,
  isLocked,
  memberOptions,
  provinces,
  sourceCaption,
  type AddressPart,
} from "../services/definition";
import { useRenderer } from "./rendererContext";

const props = withDefaults(
  defineProps<{
    /** A definition field, or a repeating item's copy with item-scoped IDs. */
    field: CoverageField;
    /** "cell" renders only the control, for repeating items listed one per line. */
    variant?: "row" | "cell";
  }>(),
  { variant: "row" },
);
const state = useRenderer();
const field = computed(() => props.field);
const labelDisplay = computed(() =>
  props.variant === "cell" ? "hidden_full_width" : (field.value.label_display ?? "visible"),
);
const labelId = computed(() => `${state.uid}-label-${field.value.id}`);
const optionId = (option: CoverageOption) => `${state.uid}-${field.value.id}-${option.id}`;
const error = computed(() => state.errors[field.value.id]);
const errorId = computed(() => `error-${field.value.id}`);
const locked = computed(() => isLocked(field.value));
const isNumber = computed(() => field.value.type === "number" || field.value.type === "currency");
const unit = computed(() => (field.value.type === "number" ? field.value.unit?.trim() : ""));

function update(value: Answer) {
  state.setAnswer(field.value.id, value);
}
const answered = computed(() => {
  const value = state.answers[field.value.id];
  return value !== undefined && value !== null && value !== "";
});
const clearable = computed(
  () => !field.value.required && !state.design && !state.readOnly && answered.value,
);
async function clearChoice() {
  update(null);
  await nextTick();
  const first = field.value.options[0];
  // The Clear button unmounts once the answer is gone, so return focus to the group.
  if (first) document.getElementById(optionId(first))?.focus();
}
const textAt = (key: string) =>
  typeof state.answers[key] === "string" ? String(state.answers[key]) : "";
const numberValue = computed(() => {
  const value = state.answers[field.value.id];
  return typeof value === "number" ? value : null;
});
const ticked = computed(() => {
  const value = state.answers[field.value.id];
  return Array.isArray(value) ? value : [];
});
/** Checkbox group answers keep option order, whatever order they were ticked in. */
function toggle(value: string, checked: boolean) {
  const next = new Set(ticked.value);
  if (checked) next.add(value);
  else next.delete(value);
  update(field.value.options.map((option) => option.value).filter((item) => next.has(item)));
}
// Groups (radio, checkbox group, address) and locked values have no single control for a <label for>.
const labelTag = computed(() =>
  ["radio", "checkbox_group", "address"].includes(field.value.type) ? "span" : "label",
);
const labelFor = computed(() =>
  state.readOnly || labelTag.value === "span" ? undefined : `rewrite-${field.value.id}`,
);
const partsOf = computed(() =>
  addressParts.filter((part) => part !== "address2" || field.value.address_line2 || locked.value),
);
const sourceId = computed(() => `${state.uid}-${field.value.id}-source`);
const sourceText = computed(() => sourceCaption(field.value, state.definition));
const sourcePlaceholder = computed(() =>
  state.design ? sourceText.value : state.context ? "Not on file" : "Load an account",
);
const partId = (part: AddressPart) => `${state.uid}-${field.value.id}-${part}`;
const partError = (part: AddressPart) => state.errors[addressKey(field.value.id, part)];
const partRequired = (part: AddressPart) => field.value.required && part !== "address2";
function formatPostal() {
  const key = addressKey(field.value.id, "postal_code");
  const value = textAt(key);
  const formatted = formatPostalCode(value);
  if (formatted !== value) state.setAnswer(key, formatted);
}
const members = computed(() => memberOptions(state.context));
const addressText = computed(() =>
  addressLines(addressValue(field.value, state.answers)).join("\n"),
);
const lockedText = computed(() => {
  if (field.value.type === "address") return addressText.value;
  const value = state.answers[field.value.id];
  return typeof value === "string" ? value : "";
});
const readonlyText = computed(() => {
  const value = state.answers[field.value.id];
  if (field.value.type === "address") return addressText.value || "—";
  if (field.value.type === "member")
    return members.value.find((member) => member.value === value)?.label ?? "—";
  if (field.value.type === "checkbox_group")
    return (
      field.value.options
        .filter((option) => ticked.value.includes(option.value))
        .map((option) => option.label || option.value)
        .join(", ") || "—"
    );
  if (value === undefined || value === null || value === "") return "—";
  return unit.value ? `${value} ${unit.value}` : String(value);
});
const label = computed(() => field.value.label || "Untitled field");
</script>
<template>
  <div
    class="rewrite-field"
    :class="{
      'rewrite-field--selected': state.design && state.selectedId === field.id,
      'rewrite-field--cell': variant === 'cell',
      'rewrite-field--spacer': field.type === 'spacer',
    }"
  >
    <button
      v-if="state.design && !state.readOnly"
      type="button"
      class="rewrite-select-field"
      :aria-label="`Edit ${field.type === 'spacer' ? 'blank row' : field.label || 'untitled field'}`"
      :aria-pressed="state.selectedId === field.id"
      @click="state.select(field.id)"
    />
    <div v-if="field.type === 'spacer'" class="rewrite-spacer">
      <span v-if="state.design" class="rewrite-spacer-caption text-xs">Blank row</span>
    </div>
    <p v-else-if="field.type === 'label'" class="rewrite-static-label text-sm text-surface-700 m-0">
      {{ field.label || (state.design ? "Label text" : "") }}
    </p>
    <template v-else>
      <div
        class="rewrite-field-row"
        :class="{
          'rewrite-field-row--checkbox': field.type === 'checkbox',
          'rewrite-field-row--radio': field.type === 'radio' || field.type === 'checkbox_group',
          'rewrite-field-row--right':
            field.type === 'checkbox' && field.checkbox_label_position === 'right',
          'rewrite-field-row--address': field.type === 'address' && !state.readOnly,
          'rewrite-field-row--top': (locked && state.readOnly) || field.type === 'address',
          'rewrite-field-row--full': labelDisplay === 'hidden_full_width',
        }"
      >
        <component
          :is="labelTag"
          :id="labelId"
          :for="labelFor"
          class="rewrite-field-label text-sm text-surface-700"
          :class="{ 'sr-only': labelDisplay === 'hidden_full_width' }"
          ><span :class="{ 'sr-only': labelDisplay === 'hidden' }"
            >{{ label }}<span v-if="unit" class="sr-only">, in {{ unit }}</span
            ><span v-if="field.required" class="text-red-600 ml-1">*</span></span
          ><span
            v-if="locked && !state.readOnly && labelDisplay === 'visible'"
            :id="sourceId"
            class="rewrite-locked-source"
            >{{ sourceText }}</span
          ></component
        >
        <div
          v-if="locked && state.readOnly"
          class="rewrite-locked"
          role="group"
          :aria-labelledby="labelId"
          :aria-describedby="error ? errorId : undefined"
        >
          <span
            class="rewrite-locked-value text-sm"
            :class="{ 'rewrite-locked-value--empty': !lockedText }"
            >{{ lockedText || (state.context ? "Not on file" : "—") }}</span
          >
          <span class="rewrite-locked-source">
            <i class="pi pi-lock" aria-hidden="true" />{{ sourceCaption(field, state.definition) }}
          </span>
        </div>
        <div v-else-if="locked && field.type !== 'address'" class="rewrite-source-input">
          <InputText
            :id="`rewrite-${field.id}`"
            :type="field.type === 'date' ? 'date' : 'text'"
            :model-value="textAt(field.id)"
            :placeholder="sourcePlaceholder"
            :aria-describedby="`${sourceId}${error ? ` ${errorId}` : ''}`"
            readonly
            size="small"
            class="w-full rewrite-sourced-control"
            :invalid="!!error"
          />
          <i class="pi pi-lock rewrite-input-lock" aria-hidden="true" />
        </div>
        <span
          v-else-if="state.readOnly"
          class="rewrite-readonly text-sm font-semibold text-surface-900"
          :aria-label="variant === 'cell' ? `${label}: ${readonlyText}` : undefined"
          >{{ readonlyText }}</span
        >
        <Checkbox
          v-else-if="field.type === 'checkbox'"
          :input-id="`rewrite-${field.id}`"
          :model-value="state.raw[field.id] === true"
          binary
          :disabled="state.design"
          :invalid="!!error"
          @update:model-value="update($event)"
        />
        <div
          v-else-if="field.type === 'radio' || field.type === 'checkbox_group'"
          class="rewrite-radio"
          :class="`rewrite-radio--${field.radio_layout}`"
        >
          <div
            v-if="field.options.length"
            :role="field.type === 'radio' ? 'radiogroup' : 'group'"
            class="rewrite-radio-options"
            :aria-labelledby="labelId"
            :aria-required="(field.type === 'radio' && field.required) || undefined"
            :aria-invalid="(field.type === 'radio' && !!error) || undefined"
            :aria-describedby="error ? errorId : undefined"
          >
            <span v-for="option in field.options" :key="option.id" class="rewrite-radio-option">
              <RadioButton
                v-if="field.type === 'radio'"
                :input-id="optionId(option)"
                :name="`${state.uid}-${field.id}`"
                :value="option.value"
                :model-value="state.raw[field.id]"
                size="small"
                :disabled="state.design"
                :invalid="!!error"
                @update:model-value="update($event)"
              />
              <Checkbox
                v-else
                :input-id="optionId(option)"
                :model-value="ticked.includes(option.value)"
                binary
                size="small"
                :disabled="state.design"
                :invalid="!!error"
                @update:model-value="toggle(option.value, $event)"
              />
              <label :for="optionId(option)" class="text-sm text-surface-700">{{
                option.label || option.value || "Untitled option"
              }}</label>
            </span>
          </div>
          <span v-else class="rewrite-radio-empty text-sm">No options yet.</span>
          <button
            v-if="field.type === 'radio' && clearable"
            type="button"
            class="rewrite-radio-clear text-sm"
            :aria-label="`Clear ${field.label || 'selection'}`"
            @click="clearChoice"
          >
            Clear
          </button>
        </div>
        <Select
          v-else-if="field.type === 'select'"
          :input-id="`rewrite-${field.id}`"
          :model-value="state.raw[field.id]"
          :options="field.options"
          option-label="label"
          option-value="value"
          size="small"
          class="w-full"
          :disabled="state.design"
          :invalid="!!error"
          show-clear
          @update:model-value="update($event)"
        />
        <Select
          v-else-if="field.type === 'member'"
          :input-id="`rewrite-${field.id}`"
          :aria-labelledby="labelId"
          :model-value="state.answers[field.id]"
          :options="members"
          option-label="label"
          option-value="value"
          size="small"
          class="w-full"
          :disabled="state.design || !state.context"
          :invalid="!!error"
          :placeholder="state.context ? 'Choose a member' : 'Load an account first'"
          empty-message="No members on this account."
          :show-clear="!field.required"
          @update:model-value="update($event ?? null)"
        >
          <template #option="{ option }">
            <span class="rewrite-option">
              <span>{{ option.label }}</span>
              <span v-if="option.detail" class="rewrite-option-detail">{{ option.detail }}</span>
            </span>
          </template>
        </Select>
        <div
          v-else-if="field.type === 'address'"
          class="rewrite-address"
          role="group"
          :aria-labelledby="labelId"
          :aria-describedby="error ? errorId : undefined"
        >
          <div class="rewrite-address-grid">
            <div
              v-for="part in partsOf"
              :key="part"
              class="rewrite-address-part"
              :class="`rewrite-address-part--${part}`"
            >
              <label :id="`${partId(part)}-label`" :for="partId(part)" class="rewrite-address-label"
                >{{ addressPartLabels[part]
                }}<span v-if="partRequired(part)" class="text-red-600 ml-0.5" aria-hidden="true"
                  >*</span
                ></label
              >
              <Select
                v-if="part === 'province' && !locked"
                :input-id="partId(part)"
                :aria-labelledby="`${partId(part)}-label`"
                :model-value="state.answers[addressKey(field.id, part)]"
                :options="provinces"
                option-label="label"
                option-value="value"
                size="small"
                class="w-full"
                :disabled="state.design"
                :invalid="!!partError(part)"
                :show-clear="!field.required"
                @update:model-value="state.setAnswer(addressKey(field.id, part), $event ?? null)"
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
                :id="partId(part)"
                :model-value="textAt(addressKey(field.id, part))"
                size="small"
                class="w-full"
                :class="{ 'rewrite-postal': part === 'postal_code' }"
                :disabled="state.design && !locked"
                :readonly="locked"
                :placeholder="locked ? sourcePlaceholder : undefined"
                :invalid="!!partError(part)"
                :aria-required="partRequired(part) || undefined"
                :aria-describedby="
                  [locked ? sourceId : '', partError(part) ? `${partId(part)}-error` : '']
                    .filter(Boolean)
                    .join(' ') || undefined
                "
                @update:model-value="
                  !locked && state.setAnswer(addressKey(field.id, part), $event ?? '')
                "
                @blur="!locked && part === 'postal_code' && formatPostal()"
              />
              <i v-if="locked" class="pi pi-lock rewrite-address-lock" aria-hidden="true" />
              <small
                v-if="partError(part)"
                :id="`${partId(part)}-error`"
                class="block text-red-600"
                role="alert"
                >{{ partError(part) }}</small
              >
            </div>
            <span
              v-if="locked && !state.readOnly && labelDisplay !== 'visible'"
              :id="sourceId"
              class="rewrite-locked-source mt-1"
              >{{ sourceText }}</span
            >
          </div>
        </div>
        <span v-else-if="isNumber" class="rewrite-number">
          <InputNumber
            :input-id="`rewrite-${field.id}`"
            :model-value="numberValue"
            :mode="field.type === 'currency' ? 'currency' : 'decimal'"
            currency="CAD"
            locale="en-CA"
            :use-grouping="field.type === 'currency' || field.use_grouping === true"
            :max-fraction-digits="field.type === 'currency' ? 2 : 6"
            size="small"
            class="rewrite-number-input"
            :disabled="state.design"
            :invalid="!!error"
            @update:model-value="update($event)"
          />
          <span v-if="unit" class="rewrite-unit text-sm" aria-hidden="true">{{ unit }}</span>
        </span>
        <Textarea
          v-else-if="field.type === 'textarea'"
          :id="`rewrite-${field.id}`"
          :model-value="textAt(field.id)"
          rows="3"
          class="w-full"
          :disabled="state.design"
          :invalid="!!error"
          @update:model-value="update($event ?? '')"
        />
        <InputText
          v-else
          :id="`rewrite-${field.id}`"
          :type="field.type === 'date' ? 'date' : 'text'"
          :model-value="textAt(field.id)"
          size="small"
          class="w-full"
          :disabled="state.design"
          :invalid="!!error"
          @update:model-value="update($event ?? '')"
        />
      </div>
      <small v-if="error" :id="errorId" class="block text-red-600 mt-1" role="alert">{{
        error
      }}</small>
    </template>
    <small v-if="state.design && field.show_when" class="block text-surface-500 mt-1"
      >Conditional</small
    >
  </div>
</template>
<style scoped>
.rewrite-field {
  position: relative;
  padding: var(--rewrite-row-pad-y) var(--rewrite-row-pad-x);
}
.rewrite-field + .rewrite-field {
  border-top: 1px solid var(--group-line);
}
.rewrite-field--cell {
  padding: 0;
}
.rewrite-field--selected {
  outline: 2px solid var(--p-primary-color);
  outline-offset: -2px;
}
.rewrite-field--cell.rewrite-field--selected {
  outline-offset: 2px;
}
/* A blank row is as tall as a control row, so fields beside it stay aligned. */
.rewrite-spacer {
  display: flex;
  align-items: center;
  min-height: var(--rewrite-control-height);
}
.rewrite-spacer-caption {
  color: var(--rewrite-muted);
}
.rewrite-static-label {
  display: flex;
  align-items: center;
  min-height: var(--rewrite-control-height);
  white-space: pre-wrap;
}
/* Every row is at least one control tall, so checkbox rows match input rows and table lines. */
.rewrite-field-row {
  display: grid;
  gap: 0.5rem;
  align-items: center;
  min-height: var(--rewrite-control-height);
}
.rewrite-field-label {
  line-height: var(--rewrite-label-leading);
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
/* The hidden label leaves the grid, so the control takes the whole row. */
.rewrite-field-row.rewrite-field-row--full {
  grid-template-columns: minmax(0, 1fr);
}
.rewrite-field-row--radio,
.rewrite-field-row--top {
  align-items: start;
}
/* Option lists start at the top, with the label and first option centred in the first row. */
.rewrite-field-row--radio > .rewrite-field-label {
  padding-block: calc((var(--rewrite-control-height) - var(--rewrite-label-leading)) / 2);
}
.rewrite-field-row--radio > .rewrite-radio {
  padding-block: calc((var(--rewrite-control-height) - 1.25rem) / 2);
}
/* Locked and read-only values open with a text-sm line; the label is centred on that line. */
.rewrite-field-row--top > .rewrite-field-label {
  padding-top: calc((1.25rem - var(--rewrite-label-leading)) / 2);
}
/* Compact address labels sit beside the street input, not beside its small caption. */
.rewrite-form--compact .rewrite-field-row--address > .rewrite-field-label {
  padding-top: calc(1.2rem + (var(--rewrite-control-height) - var(--rewrite-label-leading)) / 2);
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
  position: relative;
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
  display: flex;
  align-items: center;
  gap: 0.35rem;
  font-size: 0.75rem;
  line-height: 1rem;
  color: var(--rewrite-muted);
  font-weight: 400;
}
.rewrite-source-input {
  position: relative;
  min-width: 0;
}
.rewrite-input-lock,
.rewrite-address-lock {
  position: absolute;
  right: 0.6rem;
  bottom: calc((var(--rewrite-control-height) - 0.75rem) / 2);
  font-size: 0.75rem;
  color: var(--rewrite-muted);
  pointer-events: none;
}
.rewrite-address-lock {
  bottom: auto;
  top: calc(1.2rem + (var(--rewrite-control-height) - 0.75rem) / 2);
}
.rewrite-source-input :deep(input),
.rewrite-address-part :deep(input[readonly]) {
  padding-right: 1.8rem;
}
.rewrite-source-input :deep(input::placeholder),
.rewrite-address-part :deep(input[readonly]::placeholder) {
  color: var(--rewrite-muted);
  opacity: 1;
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
/* Centre the control on the first text-sm line (1.25rem) so wrapped option labels hang beside it. */
.rewrite-radio-option :deep(.p-radiobutton) {
  flex: none;
  margin-top: calc((1.25rem - var(--p-radiobutton-sm-height, 1rem)) / 2);
}
.rewrite-radio-option :deep(.p-checkbox) {
  flex: none;
  margin-top: calc((1.25rem - var(--p-checkbox-sm-height, 1rem)) / 2);
}
.rewrite-radio-option label {
  cursor: pointer;
}
.rewrite-radio-empty {
  color: var(--rewrite-muted);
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
.rewrite-number {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  min-width: 0;
}
.rewrite-number-input {
  flex: 1 1 auto;
  min-width: 0;
}
.rewrite-number :deep(.p-inputnumber-input) {
  width: 100%;
  min-width: 0;
}
.rewrite-unit {
  flex: none;
  color: var(--rewrite-muted);
  white-space: nowrap;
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
/* Narrow compact forms give addresses the full width, with the label above. */
@container rewrite-form (max-width: 30rem) {
  .rewrite-form--compact .rewrite-field-row--address {
    grid-template-columns: minmax(0, 1fr);
  }
  .rewrite-form--compact .rewrite-field-row--address > .rewrite-field-label {
    padding-top: 0;
  }
}
</style>
