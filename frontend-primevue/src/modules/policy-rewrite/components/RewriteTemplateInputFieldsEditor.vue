<script setup lang="ts">
import { computed, ref, useId } from "vue";
import Button from "primevue/button";
import Checkbox from "primevue/checkbox";
import InputNumber from "primevue/inputnumber";
import InputText from "primevue/inputtext";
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
  collapsible?: boolean;
  usedByMap?: Record<string, string[]>;
  idPrefix?: string;
}>();
const emit = defineEmits<{
  "update:modelValue": [fields: RewriteDocumentInputField[]];
}>();

const listId = useId();
const problems = computed(() => inputFieldProblems(props.modelValue));
const atLimit = computed(() => props.modelValue.length >= MAX_INPUT_FIELDS);
const expandedSet = ref<Set<number>>(new Set());

const existingSections = computed(() => {
  const seen = new Set<string>();
  for (const field of props.modelValue) {
    const trimmed = field.section?.trim();
    if (trimmed) seen.add(trimmed);
  }
  return [...seen];
});

const typeLabel = (type: RewriteDocumentInputType) =>
  REWRITE_DOCUMENT_INPUT_TYPES.find((item) => item.value === type)?.label ?? type;

const inputId = (index: number, part: string) =>
  `${props.idPrefix ?? "rewrite-input"}-${index}-${part}`;
const displayName = (field: RewriteDocumentInputField, index: number) =>
  field.label.trim() || `input ${index + 1}`;

function isExpanded(index: number): boolean {
  if (!props.collapsible) return true;
  if (Object.keys(problems.value[index] ?? {}).length > 0) return true;
  return expandedSet.value.has(index);
}

function toggleExpanded(index: number) {
  if (!props.collapsible) return;
  const next = new Set(expandedSet.value);
  if (next.has(index)) next.delete(index);
  else next.add(index);
  expandedSet.value = next;
}

function wordExample(field: RewriteDocumentInputField): string {
  return field.type === "entity" ? `{{ input.${field.key}.name }}` : `{{ input.${field.key} }}`;
}

function replace(index: number, field: RewriteDocumentInputField) {
  emit(
    "update:modelValue",
    props.modelValue.map((item, position) => (position === index ? field : item)),
  );
}

function add(presetType: RewriteDocumentInputType = "text") {
  if (atLimit.value) return;
  const base = withInputType(newInputField(), presetType);
  const nextIndex = props.modelValue.length;
  emit("update:modelValue", [...props.modelValue, base]);
  if (props.collapsible) {
    expandedSet.value = new Set([...expandedSet.value, nextIndex]);
  }
}

function remove(index: number) {
  emit(
    "update:modelValue",
    props.modelValue.filter((_, position) => position !== index),
  );
  if (props.collapsible) {
    const next = new Set<number>();
    for (const i of expandedSet.value) {
      if (i < index) next.add(i);
      else if (i > index) next.add(i - 1);
    }
    expandedSet.value = next;
  }
}

function move(index: number, offset: -1 | 1) {
  const target = index + offset;
  if (target < 0 || target >= props.modelValue.length) return;
  const fields = [...props.modelValue];
  [fields[index], fields[target]] = [fields[target], fields[index]];
  emit("update:modelValue", fields);
  if (props.collapsible) {
    const next = new Set(expandedSet.value);
    const hadIndex = next.has(index);
    const hadTarget = next.has(target);
    if (hadIndex) next.add(target);
    else next.delete(target);
    if (hadTarget) next.add(index);
    else next.delete(index);
    expandedSet.value = next;
  }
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
    <datalist :id="`${listId}-sections`">
      <option v-for="sec in existingSections" :key="sec" :value="sec" />
    </datalist>

    <p class="m-0 text-xs text-surface-500">
      Each question is shown to staff when generating this document. Answers are used once and never
      stored. Use <strong>Text</strong> for bank, transit, and account numbers to preserve leading
      zeros.
    </p>

    <div
      v-if="modelValue.length === 0"
      class="rounded-[2px] border border-surface-200 bg-surface-50 px-4 py-6 text-center"
    >
      <p class="m-0 text-sm font-medium text-surface-700">
        This template asks for nothing when it is generated.
      </p>
      <p class="m-0 mt-1 text-xs text-surface-500">
        Add a question (like a certificate holder contact or banking details), or assign any PDF
        field to <strong>Ask user</strong> on the Field Mappings tab.
      </p>
    </div>

    <ul v-else class="m-0 list-none space-y-2 p-0">
      <li
        v-for="(field, index) in modelValue"
        :key="index"
        class="rounded-[2px] border bg-surface-0 transition-colors"
        :class="
          Object.keys(problems[index] ?? {}).length > 0
            ? 'border-red-300'
            : 'border-surface-200'
        "
      >
        <div
          class="flex flex-wrap items-center justify-between gap-2 px-3.5 py-2.5"
          :class="[
            isExpanded(index) ? 'border-b border-surface-200 bg-surface-50' : '',
            collapsible ? 'cursor-pointer hover:bg-surface-50' : '',
          ]"
          @click="collapsible && toggleExpanded(index)"
        >
          <div class="flex min-w-0 flex-1 flex-wrap items-center gap-2">
            <i
              v-if="collapsible"
              :class="isExpanded(index) ? 'pi pi-chevron-down' : 'pi pi-chevron-right'"
              class="text-[11px] text-surface-400"
              aria-hidden="true"
            />
            <span class="truncate text-sm font-semibold text-surface-900">
              {{ field.label.trim() || `Question ${index + 1}` }}
            </span>
            <span
              class="rounded-[2px] border border-surface-200 bg-surface-100 px-1.5 py-0.5 text-[11px] font-medium text-surface-700"
            >
              {{ typeLabel(field.type) }}
            </span>
            <span
              v-if="field.section?.trim()"
              class="rounded-[2px] border border-surface-200 bg-surface-0 px-1.5 py-0.5 text-[11px] text-surface-500"
            >
              {{ field.section.trim() }}
            </span>
            <span
              v-if="field.required"
              class="rounded-[2px] border border-amber-200 bg-amber-50 px-1.5 py-0.5 text-[11px] font-semibold text-amber-800"
            >
              Required
            </span>
            <span
              v-if="field.sensitive"
              class="inline-flex items-center gap-1 text-[11px] text-surface-500"
            >
              <i class="pi pi-lock text-[10px]" aria-hidden="true" />Masked
            </span>
            <span
              v-if="usedByMap && field.key && (usedByMap[field.key]?.length ?? 0) > 0"
              class="text-[11px] text-emerald-700"
            >
              Fills {{ usedByMap[field.key]!.length }}
              {{ usedByMap[field.key]!.length === 1 ? "field" : "fields" }}:
              {{ usedByMap[field.key]!.slice(0, 3).join(", ") }}
              <template v-if="usedByMap[field.key]!.length > 3">
                +{{ usedByMap[field.key]!.length - 3 }} more
              </template>
            </span>
            <span
              v-else-if="usedByMap && field.key"
              class="text-[11px] text-amber-700"
            >
              Not linked to a document field yet
            </span>
          </div>

          <div class="flex shrink-0 items-center gap-0.5" @click.stop>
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

        <div v-if="isExpanded(index)" class="p-4">
          <div class="grid gap-3 md:grid-cols-2">
            <div>
              <label
                :for="inputId(index, 'label')"
                class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
              >
                Question label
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
                size="small"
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

            <div>
              <label
                :for="inputId(index, 'type')"
                :id="inputId(index, 'type-label')"
                class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
              >
                Answer type
              </label>
              <Select
                :model-value="field.type"
                :options="REWRITE_DOCUMENT_INPUT_TYPES"
                option-label="label"
                option-value="value"
                :input-id="inputId(index, 'type')"
                :aria-labelledby="inputId(index, 'type-label')"
                :disabled="disabled"
                size="small"
                class="w-full"
                @update:model-value="
                  (value: RewriteDocumentInputType) => replace(index, withInputType(field, value))
                "
              />
            </div>

            <div>
              <label
                :for="inputId(index, 'section')"
                class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
              >
                Section heading
              </label>
              <InputText
                :id="inputId(index, 'section')"
                :model-value="field.section ?? ''"
                :list="`${listId}-sections`"
                :maxlength="100"
                placeholder="e.g. Certificate holder, Bank account"
                :disabled="disabled"
                size="small"
                class="w-full"
                @update:model-value="replace(index, { ...field, section: $event ?? '' })"
              />
            </div>

            <div>
              <label
                :for="inputId(index, 'width')"
                :id="inputId(index, 'width-label')"
                class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
              >
                Row width
              </label>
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
                size="small"
                class="w-full"
                @update:model-value="replace(index, { ...field, width: $event })"
              />
            </div>

            <div class="md:col-span-2">
              <label
                :for="inputId(index, 'help')"
                class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
              >
                Help text (optional)
              </label>
              <InputText
                :id="inputId(index, 'help')"
                :model-value="field.help_text ?? ''"
                :maxlength="500"
                placeholder="Short guidance shown beneath this field when generating"
                :disabled="disabled"
                size="small"
                class="w-full"
                @update:model-value="replace(index, { ...field, help_text: $event ?? '' })"
              />
            </div>

            <div v-if="field.type === 'choice'" class="space-y-2 md:col-span-2">
              <p class="m-0 text-xs text-surface-600">
                <strong>Choices</strong> — the left label is shown to staff; the right value must
                match the PDF's stored option value.
              </p>
              <div
                v-for="(option, position) in field.options"
                :key="position"
                class="flex flex-wrap items-center gap-2"
              >
                <InputText
                  :model-value="option.label"
                  :aria-label="`Choice ${position + 1} label for ${field.label}`"
                  placeholder="Label shown to staff"
                  size="small"
                  class="min-w-36 flex-1"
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
                  placeholder="PDF stored value"
                  size="small"
                  class="min-w-36 flex-1"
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
                  size="small"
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

            <div v-if="field.type === 'number'" class="grid gap-3 md:col-span-2 md:grid-cols-3">
              <div v-for="limit in ['min', 'max'] as const" :key="limit">
                <label
                  :for="inputId(index, limit)"
                  class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                >
                  {{ limit === "min" ? "Minimum" : "Maximum" }}
                </label>
                <InputNumber
                  :input-id="inputId(index, limit)"
                  :model-value="field[limit] ?? null"
                  :use-grouping="false"
                  :disabled="disabled"
                  size="small"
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
              <div class="flex items-center gap-2 md:pt-5">
                <Checkbox
                  :input-id="inputId(index, 'integer')"
                  :model-value="field.integer ?? false"
                  binary
                  :disabled="disabled"
                  @update:model-value="replace(index, { ...field, integer: $event })"
                />
                <label :for="inputId(index, 'integer')" class="text-xs text-surface-700">
                  Whole numbers only
                </label>
              </div>
            </div>

            <p
              v-if="problems[index].configuration"
              role="alert"
              class="m-0 text-xs text-red-600 md:col-span-2"
            >
              {{ problems[index].configuration }}
            </p>

            <div class="flex flex-wrap items-center gap-x-6 gap-y-2 md:col-span-2">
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
                <label :for="inputId(index, 'required')" class="text-xs text-surface-700">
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
                <label :for="inputId(index, 'sensitive')" class="text-xs text-surface-700">
                  Hide while typing
                </label>
              </div>
            </div>

            <div v-if="!simple" class="border-t border-surface-100 pt-3 md:col-span-2">
              <label
                :for="inputId(index, 'key')"
                class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
              >
                Internal key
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
                size="small"
                class="w-full max-w-sm"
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
          </div>

          <p v-if="field.type === 'entity'" class="m-0 mt-3 text-xs text-surface-500">
            Staff pick an existing contact or add a new one when generating. On the Field Mappings
            tab, you can map multiple PDF boxes (Name, Address 1, City/Province, Postal Code) to
            this single contact picker.
          </p>
          <p v-if="!simple && !problems[index].key" class="m-0 mt-3 text-xs text-surface-500">
            In a Word template, write
            <code class="rounded-[2px] bg-surface-100 px-1 py-0.5 text-surface-700">{{
              wordExample(field)
            }}</code>
            <template v-if="field.type === 'entity'">
              (also address1, address2, city, province, city_province and postal_code)
            </template>
            .
          </p>
        </div>
      </li>
    </ul>

    <div class="flex flex-wrap items-center gap-2">
      <Button
        label="Add input"
        icon="pi pi-plus"
        size="small"
        severity="secondary"
        outlined
        :disabled="disabled || atLimit"
        @click="add('text')"
      />
      <Button
        label="Add contact picker"
        icon="pi pi-address-book"
        size="small"
        severity="secondary"
        outlined
        :disabled="disabled || atLimit"
        @click="add('entity')"
      />
      <span v-if="atLimit" class="text-xs text-surface-500">
        A template can have up to {{ MAX_INPUT_FIELDS }} inputs.
      </span>
    </div>
  </div>
</template>
