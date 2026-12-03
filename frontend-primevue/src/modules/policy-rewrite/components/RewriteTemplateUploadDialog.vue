<script setup lang="ts">
import { computed, ref, useId, watch } from "vue";
import Button from "primevue/button";
import Dialog from "primevue/dialog";
import InputText from "primevue/inputtext";
import Message from "primevue/message";
import Select from "primevue/select";
import Skeleton from "primevue/skeleton";
import Textarea from "primevue/textarea";
import { getAllCategories, type DocumentCategory } from "@/services/documentCategoriesApi";
import { lobApi } from "@/services/organizationsApi";
import { formsApi, type FormSummary } from "@/modules/coverage-builder-rewrite/services/formsApi";
import {
  policyRewriteDocumentsApi,
  REWRITE_DOCUMENT_PURPOSES,
  type RewriteDocumentPurpose,
  type RewriteDocumentTemplate,
  type RewriteDocumentTemplateSettings,
  type RewriteDocumentSelectionType,
} from "@/services/policyRewriteDocumentsApi";
import { documentErrorMessage, documentFileIcon } from "../services/documentGeneration";
import {
  scopeFromValue,
  scopeHelp,
  scopeOptions,
  scopeValue,
  selectionOptions,
  type ScopeLine,
  type TemplateScope,
} from "../services/documentTemplateEditor";

const props = defineProps<{ modelValue: boolean }>();
const emit = defineEmits<{
  "update:modelValue": [value: boolean];
  created: [template: RewriteDocumentTemplate];
}>();

const idPrefix = useId();
const NAME_MAX_LENGTH = 200;
const DESCRIPTION_MAX_LENGTH = 2000;
const TEMPLATE_FILE = /\.(docx|pdf)$/i;
const purposeOptions = [...REWRITE_DOCUMENT_PURPOSES];

const categories = ref<DocumentCategory[]>([]);
const lines = ref<ScopeLine[]>([]);
const forms = ref<FormSummary[]>([]);
const builtins = ref<RewriteDocumentTemplate[]>([]);
const loading = ref(false);
const loadError = ref("");

const fileInput = ref<HTMLInputElement | null>(null);
const file = ref<File | null>(null);
const fileProblem = ref("");
const dragging = ref(false);
let dragDepth = 0;
const name = ref("");
// The last name taken from a file name, so a later file can replace it but never a typed name.
const suggestedName = ref("");
const description = ref("");
const purpose = ref<RewriteDocumentPurpose | null>(null);
const scope = ref("all");
const selectionType = ref<RewriteDocumentSelectionType>("policy");
const printOptions = computed(() => selectionOptions(scopeFromValue(scope.value).contract_type));
watch(scope, () => {
  if (!printOptions.value.some((option) => option.value === selectionType.value))
    selectionType.value = "policy";
});
const categoryId = ref<number | null>(null);
const replacesId = ref<number | null>(null);
const submitting = ref(false);
const error = ref("");

const categoryOptions = computed(() =>
  categories.value
    .filter((item) => item.is_active && item.category_type === "client_document")
    .map((item) => ({ label: item.name, value: item.id })),
);
const replacing = computed(
  () => builtins.value.find((item) => item.id === replacesId.value) ?? null,
);
const replaceOptions = computed(() =>
  builtins.value.map((item) => ({ label: item.name, value: item.id })),
);
const scopeGroups = computed(() =>
  scopeOptions(
    lines.value,
    replacing.value
      ? { scope: builtinScope(replacing.value), lineName: replacing.value.line_of_business_name }
      : undefined,
    forms.value,
  ),
);
const scopeHelpText = computed(() => scopeHelp(scope.value));
const ready = computed(
  () =>
    !loading.value &&
    loadError.value === "" &&
    !submitting.value &&
    file.value !== null &&
    name.value.trim() !== "" &&
    purpose.value !== null &&
    categoryId.value !== null,
);

function builtinScope(builtin: RewriteDocumentTemplate): TemplateScope {
  return {
    contract_type: builtin.contract_type,
    line_of_business_id: builtin.line_of_business_id,
    ...(builtin.contract_type === "form"
      ? {
          form_id: builtin.form_id,
          form_version: builtin.form_version,
          form_name: builtin.form_name,
        }
      : {}),
  };
}

function resetForm() {
  file.value = null;
  fileProblem.value = "";
  dragging.value = false;
  dragDepth = 0;
  name.value = "";
  suggestedName.value = "";
  description.value = "";
  purpose.value = null;
  scope.value = "all";
  selectionType.value = "policy";
  categoryId.value = null;
  replacesId.value = null;
  submitting.value = false;
  error.value = "";
}

// A list that arrives after the dialog was reopened must not replace the current one.
let loadToken = 0;
async function loadOptions() {
  const token = ++loadToken;
  loading.value = true;
  loadError.value = "";
  try {
    const [loadedCategories, loadedLines, loadedTemplates, loadedForms] = await Promise.all([
      getAllCategories(),
      lobApi.list(),
      policyRewriteDocumentsApi.listTemplates(),
      formsApi.list(),
    ]);
    if (token !== loadToken) return;
    categories.value = loadedCategories;
    lines.value = [...loadedLines].sort((a, b) => a.name.localeCompare(b.name));
    builtins.value = loadedTemplates.filter((item) => item.is_builtin && item.is_active);
    forms.value = loadedForms;
  } catch (cause: unknown) {
    if (token === loadToken) {
      loadError.value = documentErrorMessage(cause, "Could not load the upload options.");
    }
  } finally {
    if (token === loadToken) loading.value = false;
  }
}

watch(
  () => props.modelValue,
  (visible) => {
    if (!visible) return;
    resetForm();
    void loadOptions();
  },
  { immediate: true },
);

function browse() {
  fileInput.value?.click();
}

function acceptPickedFile(picked: File | null) {
  if (picked === null) return;
  if (!TEMPLATE_FILE.test(picked.name)) {
    file.value = null;
    fileProblem.value = "Choose a Word (.docx) or PDF (.pdf) file.";
    return;
  }
  file.value = picked;
  fileProblem.value = "";
  const suggestion = picked.name.replace(TEMPLATE_FILE, "").slice(0, NAME_MAX_LENGTH);
  if (name.value.trim() === "" || name.value === suggestedName.value) name.value = suggestion;
  suggestedName.value = suggestion;
}

function pickFile(event: Event) {
  const input = event.target as HTMLInputElement;
  const picked = input.files?.[0] ?? null;
  input.value = "";
  acceptPickedFile(picked);
}

function handleDragEnter() {
  dragDepth += 1;
  dragging.value = true;
}

function handleDragLeave() {
  dragDepth = Math.max(0, dragDepth - 1);
  if (dragDepth === 0) dragging.value = false;
}

function handleDrop(event: DragEvent) {
  dragDepth = 0;
  dragging.value = false;
  if (submitting.value) return;
  acceptPickedFile(event.dataTransfer?.files?.[0] ?? null);
}

function chooseReplacement(id: number | null) {
  replacesId.value = id;
  const builtin = builtins.value.find((item) => item.id === id);
  if (!builtin) return;
  purpose.value = builtin.purpose;
  scope.value = scopeValue(builtinScope(builtin));
  selectionType.value = builtin.selection_type ?? "policy";
}

function close(visible: boolean) {
  if (!submitting.value) emit("update:modelValue", visible);
}

async function submit() {
  const chosenFile = file.value;
  const chosenPurpose = purpose.value;
  const chosenCategory = categoryId.value;
  if (!ready.value || !chosenFile || !chosenPurpose || chosenCategory === null) return;
  // A replacement must repeat the built-in's exact scope; the select only holds a summary of it.
  const target = replacing.value ? builtinScope(replacing.value) : scopeFromValue(scope.value);
  const { form_name: _formName, ...targetSettings } = target;
  const settings: RewriteDocumentTemplateSettings = {
    name: name.value.trim(),
    description: description.value.trim() || null,
    purpose: chosenPurpose,
    ...((replacing.value?.selection_type ?? selectionType.value) !== "policy"
      ? { selection_type: replacing.value?.selection_type ?? selectionType.value }
      : {}),
    ...targetSettings,
    document_category_id: chosenCategory,
    ...(replacing.value ? { replaces_template_id: replacing.value.id } : {}),
  };
  submitting.value = true;
  error.value = "";
  try {
    const template = await policyRewriteDocumentsApi.createTemplate(chosenFile, settings);
    emit("created", template);
    emit("update:modelValue", false);
  } catch (cause: unknown) {
    error.value = documentErrorMessage(cause, "Could not upload the template.");
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <Dialog
    :visible="modelValue"
    header="Upload document template"
    modal
    :style="{ width: '640px', maxWidth: 'calc(100vw - 2rem)' }"
    :closable="!submitting"
    :close-on-escape="!submitting"
    @update:visible="close"
  >
    <div v-if="loading" role="status" aria-label="Loading upload options" class="space-y-3">
      <Skeleton height="2.5rem" border-radius="2px" />
      <Skeleton height="2.5rem" border-radius="2px" />
      <Skeleton height="2.5rem" border-radius="2px" />
    </div>
    <Message v-else-if="loadError" severity="error" :closable="false">
      <div class="flex flex-wrap items-center gap-3">
        <span>{{ loadError }}</span>
        <Button label="Try again" size="small" severity="secondary" @click="loadOptions" />
      </div>
    </Message>
    <div v-else class="space-y-4">
      <div>
        <span
          class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
        >
          Template file
        </span>
        <input
          ref="fileInput"
          type="file"
          accept=".docx,.pdf"
          class="hidden"
          aria-label="Template file"
          :disabled="submitting"
          @change="pickFile"
        />
        <div
          class="rounded-[2px] border border-dashed p-4 transition-colors"
          :class="
            dragging
              ? 'border-primary bg-surface-100'
              : 'border-surface-300 bg-surface-50 hover:border-surface-400'
          "
          @dragenter.prevent="handleDragEnter"
          @dragover.prevent="dragging = true"
          @dragleave.prevent="handleDragLeave"
          @drop.prevent="handleDrop"
        >
          <div class="flex flex-wrap items-center justify-between gap-3">
            <div class="flex min-w-0 items-center gap-2.5">
              <i
                :class="file ? documentFileIcon(file.name) : 'pi pi-upload'"
                class="text-lg text-surface-500"
                aria-hidden="true"
              />
              <div class="min-w-0">
                <p v-if="file" class="m-0 truncate text-sm font-semibold text-surface-900">
                  {{ file.name }}
                </p>
                <p v-else class="m-0 text-sm text-surface-700">
                  No file chosen — drop a Word (.docx) or fillable PDF (.pdf) here
                </p>
                <p class="m-0 text-xs text-surface-500">
                  You will map its fields interactively on the next screen.
                </p>
              </div>
            </div>
            <Button
              :label="file ? 'Change file' : 'Choose file'"
              icon="pi pi-upload"
              severity="secondary"
              outlined
              size="small"
              :disabled="submitting"
              @click="browse"
            />
          </div>
        </div>
        <p v-if="fileProblem" role="alert" class="m-0 mt-1 text-xs text-red-600">
          {{ fileProblem }}
        </p>
      </div>

      <div>
        <label
          :for="`${idPrefix}-name`"
          class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
        >
          Name
        </label>
        <InputText
          :id="`${idPrefix}-name`"
          v-model="name"
          size="small"
          class="w-full"
          :maxlength="NAME_MAX_LENGTH"
          :disabled="submitting"
        />
      </div>

      <div>
        <label
          :for="`${idPrefix}-description`"
          class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
        >
          Description
          <span class="font-normal normal-case tracking-normal text-surface-400">(optional)</span>
        </label>
        <Textarea
          :id="`${idPrefix}-description`"
          v-model="description"
          rows="2"
          class="w-full"
          :maxlength="DESCRIPTION_MAX_LENGTH"
          :disabled="submitting"
        />
      </div>

      <div class="grid gap-4 sm:grid-cols-2">
        <div>
          <label
            :for="`${idPrefix}-purpose`"
            class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
          >
            Purpose
          </label>
          <Select
            v-model="purpose"
            :input-id="`${idPrefix}-purpose`"
            :options="purposeOptions"
            option-label="label"
            option-value="value"
            placeholder="Select a purpose"
            size="small"
            class="w-full"
            :disabled="submitting || replacing !== null"
          />
        </div>
        <div>
          <label
            :for="`${idPrefix}-category`"
            class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
          >
            Category
          </label>
          <Select
            v-model="categoryId"
            :input-id="`${idPrefix}-category`"
            :options="categoryOptions"
            option-label="label"
            option-value="value"
            placeholder="Select a category"
            size="small"
            class="w-full"
            :disabled="submitting"
          />
        </div>
      </div>

      <div>
        <label
          :for="`${idPrefix}-scope`"
          class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
        >
          Source
        </label>
        <Select
          v-model="scope"
          :input-id="`${idPrefix}-scope`"
          aria-label="Source"
          :options="scopeGroups"
          :overlay-style="{ maxWidth: 'calc(100vw - 2rem)' }"
          :pt="{ optionLabel: { style: { whiteSpace: 'normal', overflowWrap: 'anywhere' } } }"
          option-group-label="label"
          option-group-children="items"
          option-label="label"
          option-value="value"
          size="small"
          class="w-full"
          :disabled="submitting || replacing !== null"
        />
        <p class="m-0 mt-1 text-xs text-surface-500">{{ scopeHelpText }}</p>
      </div>

      <div v-if="printOptions.length > 1 || selectionType !== 'policy'">
        <label
          :for="`${idPrefix}-print-for`"
          class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
        >
          Print for
        </label>
        <Select
          v-model="selectionType"
          :input-id="`${idPrefix}-print-for`"
          aria-label="Print for"
          :options="printOptions"
          option-label="label"
          option-value="value"
          size="small"
          class="w-full"
          :disabled="submitting || replacing !== null"
        />
        <p class="m-0 mt-1 text-xs text-surface-500">
          Select a vehicle or location at generation time, not in the field mappings.
        </p>
      </div>

      <div v-if="replaceOptions.length > 0">
        <label
          :for="`${idPrefix}-replaces`"
          class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
        >
          Replaces built-in template
          <span class="font-normal normal-case tracking-normal text-surface-400">(optional)</span>
        </label>
        <Select
          :model-value="replacesId"
          :input-id="`${idPrefix}-replaces`"
          :options="replaceOptions"
          option-label="label"
          option-value="value"
          placeholder="None"
          show-clear
          size="small"
          class="w-full"
          :disabled="submitting"
          @update:model-value="chooseReplacement"
        />
        <p class="m-0 mt-1 text-xs text-surface-500">
          {{
            replacing
              ? "The purpose and scope follow the built-in template and cannot be changed."
              : "Use this file in place of a built-in template."
          }}
        </p>
      </div>

      <Message v-if="error" severity="error" :closable="false">{{ error }}</Message>
    </div>

    <template #footer>
      <Button label="Cancel" severity="secondary" size="small" :disabled="submitting" @click="close(false)" />
      <Button
        label="Upload"
        icon="pi pi-upload"
        size="small"
        :loading="submitting"
        :disabled="!ready"
        @click="submit"
      />
    </template>
  </Dialog>
</template>
