<script setup lang="ts">
import { ref, watch } from "vue";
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
import { withInputType, type InputFieldProblems } from "../services/documentTemplateEditor";

const props = defineProps<{
  field: RewriteDocumentInputField;
  index: number;
  problem: InputFieldProblems;
  sectionDraft: string;
  sectionListId: string;
  disabled?: boolean | undefined;
  simple?: boolean | undefined;
  idPrefix?: string | undefined;
}>();

const emit = defineEmits<{
  replace: [field: RewriteDocumentInputField];
  renameKey: [nextKey: string];
  suggestKey: [];
  sectionDraftChange: [value: string];
  commitSection: [];
  clearSection: [];
}>();

const keyDraft = ref(props.field.key);
watch(
  () => props.field.key,
  (next) => {
    keyDraft.value = next;
  },
);

function commitKeyDraft() {
  const trimmed = keyDraft.value.trim();
  if (trimmed !== props.field.key) {
    emit("renameKey", trimmed);
  }
}

const inputId = (part: string) => `${props.idPrefix ?? "rewrite-input"}-${props.index}-${part}`;
const wordExample = (field: RewriteDocumentInputField): string =>
  field.type === "entity" ? `{{ input.${field.key}.name }}` : `{{ input.${field.key} }}`;
</script>

<template>
  <div class="p-4">
    <div class="grid gap-3 md:grid-cols-2">
      <div>
        <label
          :for="inputId('label')"
          class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
        >
          Question label
        </label>
        <InputText
          :id="inputId('label')"
          :model-value="field.label"
          :maxlength="160"
          :invalid="Boolean(problem.label)"
          :aria-invalid="problem.label ? 'true' : undefined"
          :aria-describedby="problem.label ? inputId('label-error') : undefined"
          :disabled="disabled"
          autocomplete="off"
          size="small"
          class="w-full"
          @update:model-value="emit('replace', { ...field, label: $event ?? '' })"
          @blur="emit('suggestKey')"
        />
        <small
          v-if="problem.label"
          :id="inputId('label-error')"
          class="mt-1 block text-xs text-red-600"
        >
          {{ problem.label }}
        </small>
      </div>

      <div>
        <label
          :for="inputId('type')"
          :id="inputId('type-label')"
          class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
        >
          Answer type
        </label>
        <Select
          :model-value="field.type"
          :options="REWRITE_DOCUMENT_INPUT_TYPES"
          option-label="label"
          option-value="value"
          :input-id="inputId('type')"
          :aria-labelledby="inputId('type-label')"
          :disabled="disabled"
          size="small"
          class="w-full"
          @update:model-value="
            (value: RewriteDocumentInputType) => emit('replace', withInputType(field, value))
          "
        />
      </div>

      <div>
        <div class="mb-1 flex items-center justify-between gap-2">
          <label
            :for="inputId('section')"
            class="block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
          >
            Section heading (optional)
          </label>
          <button
            v-if="field.section?.trim()"
            type="button"
            class="cursor-pointer border-0 bg-transparent p-0 text-[11px] font-medium text-surface-500 underline-offset-2 hover:text-primary hover:underline disabled:opacity-50"
            :disabled="disabled"
            @click="emit('clearSection')"
          >
            Make standalone
          </button>
        </div>
        <InputText
          :id="inputId('section')"
          :model-value="sectionDraft"
          :list="sectionListId"
          :maxlength="100"
          placeholder="Leave blank for standalone field"
          :disabled="disabled"
          size="small"
          class="w-full"
          @update:model-value="emit('sectionDraftChange', $event ?? '')"
          @blur="emit('commitSection')"
          @keyup.enter="emit('commitSection')"
        />
      </div>

      <div>
        <label
          :for="inputId('width')"
          :id="inputId('width-label')"
          class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
        >
          Row width
        </label>
        <Select
          :input-id="inputId('width')"
          :aria-labelledby="inputId('width-label')"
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
          @update:model-value="emit('replace', { ...field, width: $event })"
        />
      </div>

      <div class="md:col-span-2">
        <label
          :for="inputId('help')"
          class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
        >
          Help text (optional)
        </label>
        <InputText
          :id="inputId('help')"
          :model-value="field.help_text ?? ''"
          :maxlength="500"
          placeholder="Short guidance shown beneath this field when generating"
          :disabled="disabled"
          size="small"
          class="w-full"
          @update:model-value="emit('replace', { ...field, help_text: $event ?? '' })"
        />
      </div>

      <div v-if="field.type === 'choice'" class="space-y-2 md:col-span-2">
        <p class="m-0 text-xs text-surface-600">
          <strong>Choices</strong> — the left label is shown to staff; the right value must match
          the PDF's stored option value.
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
              emit('replace', {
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
              emit('replace', {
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
              emit('replace', {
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
            emit('replace', {
              ...field,
              options: [...(field.options ?? []), { label: '', value: '' }],
            })
          "
        />
      </div>

      <div v-if="field.type === 'number'" class="grid gap-3 md:col-span-2 md:grid-cols-3">
        <div v-for="limit in ['min', 'max'] as const" :key="limit">
          <label
            :for="inputId(limit)"
            class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
          >
            {{ limit === "min" ? "Minimum" : "Maximum" }}
          </label>
          <InputNumber
            :input-id="inputId(limit)"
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
                emit('replace', next);
              }
            "
          />
        </div>
        <div class="flex items-center gap-2 md:pt-5">
          <Checkbox
            :input-id="inputId('integer')"
            :model-value="field.integer ?? false"
            binary
            :disabled="disabled"
            @update:model-value="emit('replace', { ...field, integer: $event })"
          />
          <label :for="inputId('integer')" class="text-xs text-surface-700">
            Whole numbers only
          </label>
        </div>
      </div>

      <p
        v-if="problem.configuration"
        role="alert"
        class="m-0 text-xs text-red-600 md:col-span-2"
      >
        {{ problem.configuration }}
      </p>

      <div class="flex flex-wrap items-center gap-x-6 gap-y-2 md:col-span-2">
        <div class="flex items-center gap-2">
          <Checkbox
            :model-value="field.required"
            binary
            :input-id="inputId('required')"
            :disabled="disabled"
            @update:model-value="(value: boolean) => emit('replace', { ...field, required: value })"
          />
          <label :for="inputId('required')" class="text-xs text-surface-700">Required</label>
        </div>
        <div v-if="field.type === 'text'" class="flex items-center gap-2">
          <Checkbox
            :model-value="field.sensitive"
            binary
            :input-id="inputId('sensitive')"
            :disabled="disabled"
            @update:model-value="
              (value: boolean) => emit('replace', { ...field, sensitive: value })
            "
          />
          <label :for="inputId('sensitive')" class="text-xs text-surface-700">
            Hide while typing
          </label>
        </div>
      </div>

      <div v-if="!simple" class="border-t border-surface-100 pt-3 md:col-span-2">
        <label
          :for="inputId('key')"
          class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
        >
          Internal key
        </label>
        <InputText
          :id="inputId('key')"
          :model-value="keyDraft"
          :maxlength="64"
          :invalid="Boolean(problem.key)"
          :aria-invalid="problem.key ? 'true' : undefined"
          :aria-describedby="problem.key ? inputId('key-error') : undefined"
          :disabled="disabled"
          autocomplete="off"
          spellcheck="false"
          size="small"
          class="w-full max-w-sm"
          @update:model-value="keyDraft = $event ?? ''"
          @blur="commitKeyDraft"
          @keyup.enter="commitKeyDraft"
        />
        <small
          v-if="problem.key"
          :id="inputId('key-error')"
          class="mt-1 block text-xs text-red-600"
        >
          {{ problem.key }}
        </small>
      </div>
    </div>

    <p v-if="field.type === 'entity'" class="m-0 mt-3 text-xs text-surface-500">
      Staff pick an existing contact or add a new one when generating. On the Field Mappings tab,
      you can map multiple PDF boxes (Name, Address 1, City/Province, Postal Code) to this single
      contact picker.
    </p>
    <p v-if="!simple && !problem.key" class="m-0 mt-3 text-xs text-surface-500">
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
</template>
