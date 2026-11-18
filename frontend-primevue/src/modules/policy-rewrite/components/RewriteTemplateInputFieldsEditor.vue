<script setup lang="ts">
import { computed } from "vue";
import Button from "primevue/button";
import Checkbox from "primevue/checkbox";
import InputText from "primevue/inputtext";
import InputNumber from "primevue/inputnumber";
import Select from "primevue/select";
import {
  REWRITE_DOCUMENT_INPUT_TYPES,
  type RewriteDocumentInputField,
  type RewriteDocumentInputType,
} from "@/services/policyRewriteDocumentsApi";
import {
  MAX_INPUT_FIELDS,
  inputFieldProblems,
  newInputField,
  suggestInputKey,
  withInputType,
} from "../services/documentTemplateEditor";

const props = defineProps<{
  modelValue: RewriteDocumentInputField[];
  disabled?: boolean;
  simple?: boolean;
  idPrefix?: string;
}>();
const emit = defineEmits<{
  "update:modelValue": [fields: RewriteDocumentInputField[]];
}>();

const problems = computed(() => inputFieldProblems(props.modelValue));
const atLimit = computed(() => props.modelValue.length >= MAX_INPUT_FIELDS);

const inputId = (index: number, part: string) =>
  `${props.idPrefix ?? "rewrite-input"}-${index}-${part}`;
const displayName = (field: RewriteDocumentInputField, index: number) =>
  field.label.trim() || `input ${index + 1}`;

function wordExample(field: RewriteDocumentInputField): string {
  return field.type === "entity" ? `{{ input.${field.key}.name }}` : `{{ input.${field.key} }}`;
}

function replace(index: number, field: RewriteDocumentInputField) {
  emit(
    "update:modelValue",
    props.modelValue.map((item, position) => (position === index ? field : item)),
  );
}

function add() {
  if (atLimit.value) return;
  emit("update:modelValue", [...props.modelValue, newInputField()]);
}

function remove(index: number) {
  emit(
    "update:modelValue",
    props.modelValue.filter((_, position) => position !== index),
  );
}

function move(index: number, offset: -1 | 1) {
  const target = index + offset;
  if (target < 0 || target >= props.modelValue.length) return;
  const fields = [...props.modelValue];
  [fields[index], fields[target]] = [fields[target], fields[index]];
  emit("update:modelValue", fields);
}

// Only an empty key is suggested, so a key that mappings already use never changes under them.
function suggestKey(index: number) {
  const field = props.modelValue[index];
  if (field.key !== "") return;
  const others = props.modelValue
    .filter((_, position) => position !== index)
    .map((item) => item.key);
  const key = suggestInputKey(field.label, others);
  if (key !== "") replace(index, { ...field, key });
}
</script>

<template>
  <div class="space-y-4">
    <p class="m-0 text-sm text-surface-500">
      Each input becomes a question when someone generates this document. Answers are used once to
      fill the document and are never stored. Arrange questions in the same order and sections as
      the document. Use text for bank, transit and account numbers to keep leading zeros.
    </p>

    <p v-if="modelValue.length === 0" class="m-0 text-sm text-surface-700">
      This template asks for nothing when it is generated.
      <template v-if="simple"
        >Choose “Ask user” for a document field above to create a question.</template
      >
      <template v-else
        >Add an input to collect a one-off value, such as banking details or a certificate
        holder.</template
      >
    </p>

    <ul v-else class="m-0 list-none space-y-3 p-0">
      <li
        v-for="(field, index) in modelValue"
        :key="index"
        class="rounded-lg border border-surface-200 p-4"
      >
        <div class="mb-3 flex items-center justify-between gap-2">
          <span class="text-sm font-semibold text-surface-900">{{
            simple ? field.label : `Input ${index + 1}`
          }}</span>
          <div class="flex items-center gap-1">
            <Button
              icon="pi pi-arrow-up"
              text
              rounded
              size="small"
              severity="secondary"
              v-tooltip.top="'Move up'"
              :aria-label="`Move ${displayName(field, index)} up`"
              :disabled="disabled || index === 0"
              @click="move(index, -1)"
            />
            <Button
              icon="pi pi-arrow-down"
              text
              rounded
              size="small"
              severity="secondary"
              v-tooltip.top="'Move down'"
              :aria-label="`Move ${displayName(field, index)} down`"
              :disabled="disabled || index === modelValue.length - 1"
              @click="move(index, 1)"
            />
            <Button
              icon="pi pi-trash"
              text
              rounded
              size="small"
              severity="danger"
              v-tooltip.top="'Remove'"
              :aria-label="`Remove ${displayName(field, index)}`"
              :disabled="disabled"
              @click="remove(index)"
            />
          </div>
        </div>

        <div class="grid gap-3 md:grid-cols-2">
          <div>
            <label
              :for="inputId(index, 'label')"
              class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500"
            >
              Label
            </label>
            <InputText
              :id="inputId(index, 'label')"
              :model-value="field.label"
              :maxlength="160"
              :invalid="Boolean(problems[index].label)"
              :aria-invalid="problems[index].label ? 'true' : undefined"
              :aria-describedby="problems[index].label ? inputId(index, 'label-error') : undefined"
              :disabled="disabled"
              autocomplete="off"
              class="w-full"
              @update:model-value="replace(index, { ...field, label: $event ?? '' })"
              @blur="suggestKey(index)"
            />
            <small
              v-if="problems[index].label"
              :id="inputId(index, 'label-error')"
              class="mt-1 block text-xs text-red-600"
            >
              {{ problems[index].label }}
            </small>
          </div>

          <div v-if="!simple">
            <label
              :for="inputId(index, 'key')"
              class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500"
            >
              Key
            </label>
            <InputText
              :id="inputId(index, 'key')"
              :model-value="field.key"
              :maxlength="64"
              :invalid="Boolean(problems[index].key)"
              :aria-invalid="problems[index].key ? 'true' : undefined"
              :aria-describedby="problems[index].key ? inputId(index, 'key-error') : undefined"
              :disabled="disabled"
              autocomplete="off"
              spellcheck="false"
              class="w-full"
              @update:model-value="replace(index, { ...field, key: $event ?? '' })"
            />
            <small
              v-if="problems[index].key"
              :id="inputId(index, 'key-error')"
              class="mt-1 block text-xs text-red-600"
            >
              {{ problems[index].key }}
            </small>
          </div>

          <div>
            <label
              :for="inputId(index, 'section')"
              class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500"
              >Section</label
            >
            <InputText
              :id="inputId(index, 'section')"
              :model-value="field.section ?? ''"
              :maxlength="100"
              placeholder="e.g. Bank account"
              :disabled="disabled"
              class="w-full"
              @update:model-value="replace(index, { ...field, section: $event ?? '' })"
            />
          </div>
          <div>
            <label
              :for="inputId(index, 'width')"
              :id="inputId(index, 'width-label')"
              class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500"
              >Row width</label
            >
            <Select
              :input-id="inputId(index, 'width')"
              :aria-labelledby="inputId(index, 'width-label')"
              :model-value="field.width ?? 'full'"
              :options="[
                { label: 'Full row', value: 'full' },
                { label: 'Half row', value: 'half' },
                { label: 'Third of row', value: 'third' },
              ]"
              option-label="label"
              option-value="value"
              :disabled="disabled"
              class="w-full"
              @update:model-value="replace(index, { ...field, width: $event })"
            />
          </div>
          <div class="md:col-span-2">
            <label
              :for="inputId(index, 'help')"
              class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500"
              >Help text (optional)</label
            >
            <InputText
              :id="inputId(index, 'help')"
              :model-value="field.help_text ?? ''"
              :maxlength="500"
              :disabled="disabled"
              class="w-full"
              @update:model-value="replace(index, { ...field, help_text: $event ?? '' })"
            />
          </div>
          <div>
            <label
              :for="inputId(index, 'type')"
              :id="inputId(index, 'type-label')"
              class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500"
            >
              Type
            </label>
            <Select
              :model-value="field.type"
              :options="REWRITE_DOCUMENT_INPUT_TYPES"
              option-label="label"
              option-value="value"
              :input-id="inputId(index, 'type')"
              :aria-labelledby="inputId(index, 'type-label')"
              :disabled="disabled"
              class="w-full"
              @update:model-value="
                (value: RewriteDocumentInputType) => replace(index, withInputType(field, value))
              "
            />
          </div>

          <div v-if="field.type === 'choice'" class="mt-4 space-y-2">
            <p class="m-0 text-sm text-surface-700">
              Choices — labels appear in the dialog; PDF values select the matching option.
            </p>
            <div
              v-for="(option, position) in field.options"
              :key="position"
              class="flex flex-wrap gap-2"
            >
              <InputText
                :model-value="option.label"
                :aria-label="`Choice ${position + 1} label for ${field.label}`"
                placeholder="Label"
                :disabled="disabled"
                @update:model-value="
                  replace(index, {
                    ...field,
                    options: (field.options ?? []).map((item, i) =>
                      i === position ? { ...item, label: $event ?? '' } : item,
                    ),
                  })
                "
              />
              <InputText
                :model-value="option.value"
                :aria-label="`Choice ${position + 1} PDF value for ${field.label}`"
                placeholder="PDF value"
                :disabled="disabled"
                @update:model-value="
                  replace(index, {
                    ...field,
                    options: (field.options ?? []).map((item, i) =>
                      i === position ? { ...item, value: $event ?? '' } : item,
                    ),
                  })
                "
              />
              <Button
                icon="pi pi-times"
                :aria-label="`Remove choice ${position + 1} from ${field.label}`"
                text
                severity="secondary"
                :disabled="disabled"
                @click="
                  replace(index, {
                    ...field,
                    options: (field.options ?? []).filter((_, i) => i !== position),
                  })
                "
              />
            </div>
            <Button
              label="Add choice"
              icon="pi pi-plus"
              text
              size="small"
              :disabled="disabled"
              @click="
                replace(index, {
                  ...field,
                  options: [...(field.options ?? []), { label: '', value: '' }],
                })
              "
            />
          </div>
          <div v-if="field.type === 'number'" class="mt-4 grid gap-3 md:grid-cols-3">
            <div v-for="limit in ['min', 'max'] as const" :key="limit">
              <label
                :for="inputId(index, limit)"
                class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500"
                >{{ limit === "min" ? "Minimum" : "Maximum" }}</label
              >
              <InputNumber
                :input-id="inputId(index, limit)"
                :model-value="field[limit] ?? null"
                :use-grouping="false"
                :disabled="disabled"
                fluid
                @update:model-value="
                  (value) => {
                    const next = { ...field };
                    if (value == null) delete next[limit];
                    else next[limit] = value;
                    replace(index, next);
                  }
                "
              />
            </div>
            <div class="flex items-center gap-2">
              <Checkbox
                :input-id="inputId(index, 'integer')"
                :model-value="field.integer ?? false"
                binary
                :disabled="disabled"
                @update:model-value="replace(index, { ...field, integer: $event })"
              />
              <label :for="inputId(index, 'integer')" class="text-sm text-surface-700"
                >Whole numbers only</label
              >
            </div>
          </div>
          <p v-if="problems[index].configuration" role="alert" class="mt-2 text-sm text-red-600">
            {{ problems[index].configuration }}
          </p>
          <div class="flex flex-wrap items-center gap-x-6 gap-y-2 md:pt-6">
            <div class="flex items-center gap-2">
              <Checkbox
                :model-value="field.required"
                binary
                :input-id="inputId(index, 'required')"
                :disabled="disabled"
                @update:model-value="
                  (value: boolean) => replace(index, { ...field, required: value })
                "
              />
              <label :for="inputId(index, 'required')" class="text-sm text-surface-700">
                Required
              </label>
            </div>
            <div v-if="field.type === 'text'" class="flex items-center gap-2">
              <Checkbox
                :model-value="field.sensitive"
                binary
                :input-id="inputId(index, 'sensitive')"
                :disabled="disabled"
                @update:model-value="
                  (value: boolean) => replace(index, { ...field, sensitive: value })
                "
              />
              <label :for="inputId(index, 'sensitive')" class="text-sm text-surface-700">
                Hide while typing
              </label>
            </div>
          </div>
        </div>

        <p v-if="field.type === 'entity'" class="m-0 mt-3 text-sm text-surface-500">
          The person generating the document picks a contact, or adds a new one on the spot.
        </p>
        <p v-if="!simple && !problems[index].key" class="m-0 mt-3 text-sm text-surface-500">
          In a Word template, write
          <code class="rounded bg-surface-100 px-1 py-0.5 text-surface-700">{{
            wordExample(field)
          }}</code>
          <template v-if="field.type === 'entity'">
            (also address1, address2, city, province, city_province and postal_code)
          </template>
          .
        </p>
      </li>
    </ul>

    <div class="flex items-center gap-3">
      <Button
        v-if="!simple"
        label="Add input"
        icon="pi pi-plus"
        size="small"
        severity="secondary"
        :disabled="disabled || atLimit"
        @click="add"
      />
      <span v-if="atLimit" class="text-sm text-surface-500">
        A template can have up to {{ MAX_INPUT_FIELDS }} inputs.
      </span>
    </div>
  </div>
</template>
