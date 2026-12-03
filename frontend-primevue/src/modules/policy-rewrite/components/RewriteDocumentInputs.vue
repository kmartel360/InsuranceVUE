<script setup lang="ts">
import { computed, useId, type InputHTMLAttributes } from "vue";
import Checkbox from "primevue/checkbox";
import DatePicker from "primevue/datepicker";
import InputNumber from "primevue/inputnumber";
import InputText from "primevue/inputtext";
import Password from "primevue/password";
import RadioButton from "primevue/radiobutton";
import ContactSelector from "@/components/contacts/ContactSelector.vue";
import type { AdditionalInterest } from "@/services/contactsApi";
import type { RewriteDocumentInputField } from "@/services/policyRewriteDocumentsApi";
import type { InputDrafts } from "../services/documentGeneration";

const props = defineProps<{
  fields: RewriteDocumentInputField[];
  modelValue: InputDrafts;
  disabled?: boolean;
  preview?: boolean;
  idPrefix?: string;
}>();
const emit = defineEmits<{ answer: [key: string, value: unknown] }>();
const id = useId();
const sensitiveInputProps = {
  autocomplete: "new-password",
  "data-lpignore": "true",
  "data-1p-ignore": "true",
  maxlength: 4000,
} as unknown as InputHTMLAttributes;
const groups = computed(() => {
  const result: { key: string; name: string; fields: RewriteDocumentInputField[] }[] = [];
  const namedSections = new Map<
    string,
    { key: string; name: string; fields: RewriteDocumentInputField[] }
  >();
  for (const field of props.fields) {
    const section = field.section?.trim() ?? "";
    if (!section) {
      const previous = result[result.length - 1];
      if (previous && previous.name === "") {
        previous.fields.push(field);
      } else {
        result.push({ key: `standalone-${result.length}`, name: "", fields: [field] });
      }
      continue;
    }
    const existing = namedSections.get(section);
    if (existing) {
      existing.fields.push(field);
    } else {
      const entry = { key: `section-${section}`, name: section, fields: [field] };
      namedSections.set(section, entry);
      result.push(entry);
    }
  }
  return result;
});
const inputId = (field: RewriteDocumentInputField) => `${props.idPrefix ?? id}-${field.key}`;
const text = (key: string) =>
  typeof props.modelValue[key] === "string" ? (props.modelValue[key] as string) : "";
const number = (key: string) =>
  typeof props.modelValue[key] === "number" ? (props.modelValue[key] as number) : null;
const date = (key: string) =>
  props.modelValue[key] instanceof Date ? (props.modelValue[key] as Date) : null;
function contact(key: string): AdditionalInterest | null {
  const value = props.modelValue[key];
  return typeof value === "object" && value !== null && "id" in value
    ? (value as AdditionalInterest)
    : null;
}
function set(key: string, value: unknown) {
  emit("answer", key, value);
}
</script>

<template>
  <div class="space-y-5">
    <fieldset
      v-for="group in groups"
      :key="group.key"
      :disabled="disabled || preview"
      class="m-0 min-w-0 border-0 p-0"
    >
      <legend v-if="group.name" class="mb-3 text-sm font-semibold text-surface-900">
        {{ group.name }}
      </legend>
      <div class="grid grid-cols-1 gap-4 md:grid-cols-6">
        <div
          v-for="field in group.fields"
          :key="field.key"
          class="min-w-0"
          :class="
            field.width === 'half'
              ? 'md:col-span-3'
              : field.width === 'third'
                ? 'md:col-span-2'
                : 'md:col-span-6'
          "
        >
          <div v-if="field.type === 'checkbox'" class="flex items-center gap-2">
            <Checkbox
              :model-value="modelValue[field.key] === true"
              binary
              :input-id="inputId(field)"
              @update:model-value="set(field.key, $event)"
            />
            <label :for="inputId(field)" class="text-sm text-surface-700">{{ field.label }}</label>
          </div>
          <template v-else>
            <label
              :id="`${inputId(field)}-label`"
              :for="['entity', 'choice'].includes(field.type) ? undefined : inputId(field)"
              class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >
              {{ field.label }}<span v-if="field.required" aria-hidden="true"> *</span>
              <span v-if="field.required" class="sr-only">(required)</span>
              <i v-if="field.sensitive" class="pi pi-lock ml-1 text-xs" aria-hidden="true" />
            </label>
            <Password
              v-if="field.type === 'text' && field.sensitive"
              :model-value="text(field.key)"
              :input-id="inputId(field)"
              :input-props="sensitiveInputProps"
              :feedback="false"
              toggle-mask
              fluid
              @update:model-value="set(field.key, $event)"
            />
            <InputText
              v-else-if="field.type === 'text'"
              :id="inputId(field)"
              :model-value="text(field.key)"
              :maxlength="4000"
              autocomplete="off"
              class="w-full"
              @update:model-value="set(field.key, $event)"
            />
            <DatePicker
              v-else-if="field.type === 'date'"
              :model-value="date(field.key)"
              :input-id="inputId(field)"
              date-format="yy-mm-dd"
              show-icon
              fluid
              @update:model-value="set(field.key, $event)"
            />
            <InputNumber
              v-else-if="field.type === 'number'"
              :model-value="number(field.key)"
              :input-id="inputId(field)"
              :min="field.min"
              :max="field.max"
              :use-grouping="false"
              :max-fraction-digits="field.integer ? 0 : 6"
              fluid
              @update:model-value="set(field.key, $event)"
            />
            <div
              v-else-if="field.type === 'choice'"
              role="radiogroup"
              :aria-labelledby="`${inputId(field)}-label`"
              class="flex flex-wrap gap-x-5 gap-y-2 pt-1"
            >
              <div
                v-for="(option, index) in field.options"
                :key="option.value"
                class="flex items-center gap-2"
              >
                <RadioButton
                  :model-value="modelValue[field.key]"
                  :value="option.value"
                  :name="inputId(field)"
                  :input-id="`${inputId(field)}-${index}`"
                  @update:model-value="set(field.key, $event)"
                />
                <label :for="`${inputId(field)}-${index}`" class="text-sm text-surface-700">{{
                  option.label
                }}</label>
              </div>
            </div>
            <div v-else role="group" :aria-labelledby="`${inputId(field)}-label`">
              <ContactSelector
                v-if="!preview"
                :model-value="contact(field.key)"
                :placeholder="`Search ${field.label.toLowerCase()}`"
                :disabled="disabled || preview"
                show-full-address
                @update:model-value="set(field.key, $event)"
              />
              <InputText v-else disabled placeholder="Contact picker" class="w-full" />
            </div>
          </template>
          <p v-if="field.help_text" class="m-0 mt-1 text-sm text-surface-500">
            {{ field.help_text }}
          </p>
        </div>
      </div>
    </fieldset>
  </div>
</template>
