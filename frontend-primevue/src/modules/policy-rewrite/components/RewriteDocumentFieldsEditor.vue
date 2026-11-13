<script setup lang="ts">
import { computed, ref, useId } from "vue";
import Button from "primevue/button";
import Select from "primevue/select";
import InputText from "primevue/inputtext";
import Message from "primevue/message";
import type {
  RewriteDocumentCatalogueField,
  RewriteDocumentFileType,
  RewriteDocumentInputField,
  RewriteDocumentPurpose,
  RewritePdfField,
} from "@/services/policyRewriteDocumentsApi";
import {
  assignDocumentField,
  documentFieldKind,
  MAX_INPUT_FIELDS,
  withSource,
  type DocumentFieldKind,
  type MappingRow,
} from "../services/documentTemplateEditor";
import RewriteTemplateMappingEditor from "./RewriteTemplateMappingEditor.vue";
import RewriteTemplateInputFieldsEditor from "./RewriteTemplateInputFieldsEditor.vue";
import RewriteDocumentInputs from "./RewriteDocumentInputs.vue";

const props = defineProps<{
  mode: "data" | "input";
  rows: MappingRow[];
  inputFields: RewriteDocumentInputField[];
  blankFields: string[];
  fileType: RewriteDocumentFileType;
  purpose: RewriteDocumentPurpose;
  catalogue: RewriteDocumentCatalogueField[];
  pdfFields: RewritePdfField[];
  disabled?: boolean;
  loading?: boolean;
  error?: string | null;
}>();
const emit = defineEmits<{
  change: [
    value: { rows: MappingRow[]; inputs: RewriteDocumentInputField[]; blankFields: string[] },
  ];
}>();
const search = ref("");
const id = useId();
const assignmentId = (row: MappingRow) => `${id}-assign-${props.rows.indexOf(row)}`;
const showPreview = ref(false);
const kind = (row: MappingRow): DocumentFieldKind => documentFieldKind(row, props.blankFields);
const unassigned = computed(() =>
  props.rows.filter((row) => !row.unused && kind(row) === "unassigned"),
);
const dataRows = computed(() => props.rows.filter((row) => !row.unused && kind(row) === "data"));
const visible = computed(() =>
  props.rows.filter(
    (row) => !row.unused && row.target.toLowerCase().includes(search.value.trim().toLowerCase()),
  ),
);
const kinds = computed(() => [
  { label: "Not assigned", value: "unassigned" },
  { label: "Saved data", value: "data" },
  { label: "Ask user", value: "input", disabled: props.inputFields.length >= MAX_INPUT_FIELDS },
  ...(props.fileType === "pdf_form" ? [{ label: "Leave blank", value: "blank" }] : []),
]);
function assign(row: MappingRow, value: DocumentFieldKind) {
  if (value === kind(row)) return;
  const result = assignDocumentField(
    row,
    value,
    props.inputFields,
    props.pdfFields.find((field) => field.name === row.target),
  );
  const rows = props.rows.map((item) => (item.target === row.target ? result.row : item));
  const previousKey = row.source?.startsWith("input.") ? row.source.split(".")[1] : null;
  const inputs = result.inputs.filter(
    (field) =>
      props.fileType !== "pdf_form" ||
      field.key !== previousKey ||
      rows.some(
        (item) =>
          item.source === `input.${field.key}` || item.source?.startsWith(`input.${field.key}.`),
      ),
  );
  emit("change", {
    rows,
    inputs,
    blankFields: [
      ...props.blankFields.filter((target) => target !== row.target),
      ...(value === "blank" ? [row.target] : []),
    ],
  });
}
function setRows(updates: MappingRow[]) {
  const byTarget = new Map(updates.map((row) => [row.target, row]));
  const rows = props.rows.map((row) => byTarget.get(row.target) ?? row);
  emit("change", {
    rows,
    inputs: props.inputFields,
    blankFields: props.blankFields.filter(
      (target) => !rows.some((row) => row.target === target && row.source !== null),
    ),
  });
}
function setInputs(inputs: RewriteDocumentInputField[]) {
  const removed = new Set(
    props.inputFields
      .filter((field) => !inputs.some((next) => next.key === field.key))
      .map((field) => field.key),
  );
  emit("change", {
    rows: props.rows.map((row) => {
      if (!row.source?.startsWith("input.")) return row;
      const key = row.source.split(".")[1]!;
      if (removed.has(key)) return withSource(row, null);
      const before = props.inputFields.find((field) => field.key === key);
      const after = inputs.find((field) => field.key === key);
      if (before?.type !== after?.type)
        return withSource(row, `input.${key}${after?.type === "entity" ? ".name" : ""}`);
      return row;
    }),
    inputs,
    blankFields: props.blankFields,
  });
}
</script>

<template>
  <div class="space-y-5">
    <details :open="unassigned.length > 0" class="rounded-lg border border-surface-200 p-3">
      <summary class="cursor-pointer text-sm font-semibold text-surface-900">
        Assign document fields · {{ unassigned.length }} not assigned
      </summary>
      <p class="text-sm text-surface-700">
        For each field, choose saved data, ask the person generating the document, or leave it
        blank. Nothing is guessed automatically.
      </p>
      <InputText
        v-model="search"
        aria-label="Find document field"
        placeholder="Find a document field"
        class="mb-3 w-full"
      />
      <ul class="m-0 max-h-80 list-none overflow-y-auto p-0 divide-y divide-surface-100">
        <li
          v-for="row in visible"
          :key="row.target"
          class="flex flex-wrap items-center justify-between gap-2 py-2"
        >
          <label
            :for="assignmentId(row)"
            class="min-w-0 flex-1 break-words text-sm font-semibold text-surface-900"
            >{{ row.target }}</label
          >
          <Select
            :input-id="assignmentId(row)"
            :aria-label="`How to fill ${row.target}`"
            :model-value="kind(row)"
            :options="
              pdfFields.find((field) => field.name === row.target)?.type === 'Signature'
                ? kinds.filter((option) => ['blank', 'unassigned'].includes(option.value))
                : kinds
            "
            option-label="label"
            option-value="value"
            option-disabled="disabled"
            :disabled="disabled"
            class="w-40"
            @update:model-value="assign(row, $event)"
          />
        </li>
      </ul>
      <p v-if="fileType === 'pdf_form'" class="mb-0 text-sm text-surface-500">
        Only detected fillable fields are listed. Printed labels without a PDF field must be added
        to the source PDF first.
      </p>
      <p v-else class="mb-0 text-sm text-surface-500">
        Detected Word variables are listed. Direct input placeholders can also be configured under
        Advanced input bindings.
      </p>
      <p v-if="inputFields.length >= MAX_INPUT_FIELDS" class="mb-0 text-sm text-surface-700">
        A template can have up to {{ MAX_INPUT_FIELDS }} user inputs. Remove an existing question
        before assigning another field to “Ask user”.
      </p>
    </details>

    <template v-if="mode === 'data'">
      <p class="m-0 text-sm text-surface-700">
        These fields are filled automatically from the selected saved policy or quote.
      </p>
      <RewriteTemplateMappingEditor
        v-if="dataRows.length"
        :rows="dataRows"
        :input-fields="[]"
        :file-type="fileType"
        :purpose="purpose"
        :catalogue="catalogue"
        :pdf-fields="pdfFields"
        :loading="loading"
        :error="error ?? null"
        :disabled="disabled"
        simple
        :id-prefix="`${id}-data`"
        @update:rows="setRows"
      />
      <Message v-else severity="info" :closable="false"
        >Choose “Saved data” for a document field above to connect it to policy
        information.</Message
      >
      <details class="text-sm text-surface-700">
        <summary class="cursor-pointer">Advanced mapping tools and JSON import</summary>
        <div class="mt-3">
          <RewriteTemplateMappingEditor
            :rows="rows"
            :input-fields="inputFields"
            :id-prefix="`${id}-advanced-data`"
            :file-type="fileType"
            :purpose="purpose"
            :catalogue="catalogue"
            :pdf-fields="pdfFields"
            :disabled="disabled"
            :loading="loading"
            :error="error ?? null"
            @update:rows="setRows"
          />
        </div>
      </details>
    </template>
    <template v-else>
      <div class="flex flex-wrap items-center justify-between gap-2">
        <p class="m-0 text-sm text-surface-700">Questions shown when generating this document.</p>
        <Button
          :label="showPreview ? 'Edit questions' : 'Preview generation form'"
          :icon="showPreview ? 'pi pi-pencil' : 'pi pi-eye'"
          severity="secondary"
          outlined
          size="small"
          :disabled="!inputFields.length"
          @click="showPreview = !showPreview"
        />
      </div>
      <div v-if="showPreview" class="rounded-lg border border-surface-200 p-4">
        <p class="mt-0 text-sm text-surface-500">
          Layout preview only. No answers are entered or saved here.
        </p>
        <RewriteDocumentInputs :fields="inputFields" :model-value="{}" preview />
      </div>
      <RewriteTemplateInputFieldsEditor
        v-else
        :model-value="inputFields"
        :disabled="disabled"
        simple
        :id-prefix="`${id}-questions`"
        @update:model-value="setInputs"
      />
      <details class="text-sm text-surface-700">
        <summary class="cursor-pointer">
          Advanced input bindings and existing Word/contact inputs
        </summary>
        <div class="mt-3 space-y-4">
          <RewriteTemplateInputFieldsEditor
            :model-value="inputFields"
            :disabled="disabled"
            :id-prefix="`${id}-advanced-questions`"
            @update:model-value="setInputs"
          />
          <RewriteTemplateMappingEditor
            :rows="rows.filter((row) => row.source?.startsWith('input.'))"
            :input-fields="inputFields"
            :file-type="fileType"
            :purpose="purpose"
            :catalogue="catalogue"
            :pdf-fields="pdfFields"
            :disabled="disabled"
            :id-prefix="`${id}-advanced-bindings`"
            @update:rows="setRows"
          />
        </div>
      </details>
    </template>
  </div>
</template>
