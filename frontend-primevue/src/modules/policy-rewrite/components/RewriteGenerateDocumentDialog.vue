<script setup lang="ts">
import { computed, ref, watch } from "vue";
import Button from "primevue/button";
import Checkbox from "primevue/checkbox";
import DatePicker from "primevue/datepicker";
import Dialog from "primevue/dialog";
import InputNumber from "primevue/inputnumber";
import InputText from "primevue/inputtext";
import Message from "primevue/message";
import Password from "primevue/password";
import Select from "primevue/select";
import Skeleton from "primevue/skeleton";
import ContactSelector from "@/components/contacts/ContactSelector.vue";
import type { AdditionalInterest } from "@/services/contactsApi";
import { policyRewriteApi } from "@/services/policyRewriteApi";
import {
  policyRewriteDocumentsApi,
  type RewriteDocumentContractType,
  type RewriteDocumentInputField,
  type RewriteDocumentTemplate,
  type RewriteGeneratedDocument,
} from "@/services/policyRewriteDocumentsApi";
import {
  buildInputValues,
  defaultSource,
  documentErrorMessage,
  documentSources,
  groupTemplatesByPurpose,
  initialInputDrafts,
  missingRequiredInputs,
  missingSourceMessage,
  sourcesForPurpose,
  type DocumentSource,
  type InputDrafts,
} from "../services/documentGeneration";

const props = defineProps<{
  modelValue: boolean;
  customerCode: string;
  quoteId: number;
  contractType: RewriteDocumentContractType;
  lineOfBusinessId: number;
  formId?: number | null;
  formVersion?: number | null;
}>();
const emit = defineEmits<{
  "update:modelValue": [value: boolean];
  generated: [document: RewriteGeneratedDocument];
}>();

const templates = ref<RewriteDocumentTemplate[]>([]);
const sources = ref<DocumentSource[]>([]);
const cancellationsUnavailable = ref(false);
const loading = ref(false);
const loadError = ref("");
const submitting = ref(false);
const error = ref("");
const templateId = ref<number | null>(null);
const sourceKey = ref<string | null>(null);
// One-off values (banking details, certificate fields). They exist only while the
// dialog is open: never stored, never logged, dropped on close and after generating.
const drafts = ref<InputDrafts>({});

const selectedTemplate = computed(
  () => templates.value.find((template) => template.id === templateId.value) ?? null,
);
const fields = computed(() => selectedTemplate.value?.input_fields ?? []);
const eligibleSources = computed(() =>
  selectedTemplate.value ? sourcesForPurpose(sources.value, selectedTemplate.value.purpose) : [],
);
const selectedSource = computed(
  () => eligibleSources.value.find((source) => source.key === sourceKey.value) ?? null,
);
const missingInputs = computed(() => missingRequiredInputs(fields.value, drafts.value));
const templateOptions = computed(() => groupTemplatesByPurpose(templates.value));
const ready = computed(
  () =>
    !loading.value &&
    !submitting.value &&
    !loadError.value &&
    selectedTemplate.value !== null &&
    selectedSource.value !== null &&
    missingInputs.value.length === 0,
);

watch(
  () =>
    [
      props.modelValue,
      props.customerCode,
      props.quoteId,
      props.contractType,
      props.lineOfBusinessId,
      props.formId,
      props.formVersion,
    ] as const,
  async (
    [visible, customerCode, quoteId, contractType, lineOfBusinessId, formId, formVersion],
    _previous,
    onCleanup,
  ) => {
    let active = true;
    onCleanup(() => {
      active = false;
    });
    drafts.value = {};
    if (!visible) return;
    templates.value = [];
    sources.value = [];
    templateId.value = null;
    sourceKey.value = null;
    cancellationsUnavailable.value = false;
    loadError.value = "";
    error.value = "";
    loading.value = true;
    try {
      const [loadedTemplates, detail, cancellations] = await Promise.all([
        policyRewriteDocumentsApi.listTemplates({
          contract_type: contractType,
          line_of_business_id: lineOfBusinessId,
          ...(contractType === "form" && formId != null && formVersion != null
            ? { form_id: formId, form_version: formVersion }
            : {}),
        }),
        policyRewriteApi.getRevisions(customerCode, quoteId),
        // Only cancellation letters need these, so a failure must not block other documents.
        policyRewriteApi
          .listAutoCancellations(customerCode, quoteId)
          .then((history) => history.cancellations)
          .catch(() => null),
      ]);
      if (!active) return;
      templates.value = loadedTemplates;
      cancellationsUnavailable.value = cancellations === null;
      sources.value = documentSources(detail.revisions, cancellations ?? []);
      const [only] = loadedTemplates;
      if (loadedTemplates.length === 1 && only) templateId.value = only.id;
    } catch (cause: unknown) {
      if (!active) return;
      loadError.value = documentErrorMessage(
        cause,
        "Could not load the document templates. Close and reopen to try again.",
      );
    } finally {
      if (active) loading.value = false;
    }
  },
  { immediate: true },
);

watch(templateId, () => {
  drafts.value = initialInputDrafts(fields.value);
  sourceKey.value = defaultSource(eligibleSources.value)?.key ?? null;
  error.value = "";
});

function clearDrafts() {
  drafts.value = {};
}
function close(visible: boolean) {
  if (!submitting.value) emit("update:modelValue", visible);
}
function setDraft(key: string, value: unknown) {
  drafts.value[key] = value;
}
function textDraft(key: string): string {
  const value = drafts.value[key];
  return typeof value === "string" ? value : "";
}
function dateDraft(key: string): Date | null {
  const value = drafts.value[key];
  return value instanceof Date ? value : null;
}
function numberDraft(key: string): number | null {
  const value = drafts.value[key];
  return typeof value === "number" ? value : null;
}
function contactDraft(key: string): AdditionalInterest | null {
  const value = drafts.value[key];
  return typeof value === "object" && value !== null ? (value as AdditionalInterest) : null;
}
const inputId = (field: RewriteDocumentInputField) => `rewrite-doc-input-${field.key}`;
const labelId = (field: RewriteDocumentInputField) => `rewrite-doc-label-${field.key}`;

async function generate() {
  const template = selectedTemplate.value;
  const source = selectedSource.value;
  if (!ready.value || !template || !source) return;
  error.value = "";
  submitting.value = true;
  try {
    const payload = {
      template_id: template.id,
      inputs: buildInputValues(template.input_fields, drafts.value),
    };
    const result =
      source.kind === "cancellation"
        ? await policyRewriteDocumentsApi.generateFromCancellation(
            props.customerCode,
            props.quoteId,
            source.id,
            payload,
          )
        : await policyRewriteDocumentsApi.generateFromRevision(
            props.customerCode,
            props.quoteId,
            source.id,
            payload,
          );
    drafts.value = {};
    emit("generated", result.document);
    emit("update:modelValue", false);
  } catch (cause: unknown) {
    error.value = documentErrorMessage(
      cause,
      "Could not generate the document. Your entries are kept; check them and try again.",
    );
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <Dialog
    :visible="modelValue"
    header="Generate document"
    modal
    :style="{ width: '640px', maxWidth: 'calc(100vw - 2rem)' }"
    :closable="!submitting"
    :close-on-escape="!submitting"
    @update:visible="close"
    @hide="clearDrafts"
  >
    <div v-if="loading" role="status" aria-label="Loading document templates" class="space-y-3">
      <Skeleton height="2.5rem" />
      <Skeleton height="2.5rem" />
    </div>
    <div v-else class="space-y-5">
      <Message v-if="loadError" severity="error" :closable="false">{{ loadError }}</Message>
      <Message v-else-if="templates.length === 0" severity="info" :closable="false">
        No document templates are available for this policy's line of business. Ask an administrator
        to add one.
      </Message>
      <template v-else>
        <div>
          <label
            for="rewrite-doc-template"
            class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500"
            >Document</label
          >
          <Select
            :model-value="templateId"
            :options="templateOptions"
            option-group-label="label"
            option-group-children="items"
            option-label="label"
            option-value="value"
            input-id="rewrite-doc-template"
            placeholder="Choose a document"
            fluid
            :disabled="submitting"
            @update:model-value="templateId = $event"
          />
          <p v-if="selectedTemplate?.description" class="m-0 mt-1 text-sm text-surface-500">
            {{ selectedTemplate.description }}
          </p>
        </div>

        <template v-if="selectedTemplate">
          <Message
            v-if="cancellationsUnavailable && selectedTemplate.purpose === 'cancellation_letter'"
            severity="warn"
            :closable="false"
          >
            Cancellations could not be loaded, so a cancellation letter cannot be generated right
            now. Close and reopen to try again.
          </Message>
          <Message v-else-if="eligibleSources.length === 0" severity="warn" :closable="false">
            {{ missingSourceMessage(selectedTemplate.purpose) }}
          </Message>
          <div v-else>
            <label
              for="rewrite-doc-source"
              class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500"
              >Based on</label
            >
            <Select
              :model-value="sourceKey"
              :options="eligibleSources"
              option-label="label"
              option-value="key"
              input-id="rewrite-doc-source"
              fluid
              :disabled="submitting"
              @update:model-value="sourceKey = $event"
            />
          </div>

          <fieldset
            v-if="fields.length > 0"
            :disabled="submitting"
            class="m-0 min-w-0 space-y-4 border-0 p-0"
          >
            <legend class="mb-3 text-sm font-semibold text-surface-900">
              Details for this document
            </legend>
            <div v-for="field in fields" :key="field.key">
              <div v-if="field.type === 'checkbox'" class="flex items-center gap-2">
                <Checkbox
                  :model-value="drafts[field.key] === true"
                  binary
                  :input-id="inputId(field)"
                  @update:model-value="setDraft(field.key, $event)"
                />
                <label :for="inputId(field)" class="text-sm text-surface-700">{{
                  field.label
                }}</label>
              </div>
              <template v-else>
                <label
                  :id="labelId(field)"
                  :for="field.type === 'entity' ? undefined : inputId(field)"
                  class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500"
                >
                  {{ field.label }}
                  <span v-if="field.required" aria-hidden="true">*</span>
                  <span v-if="field.required" class="sr-only">(required)</span>
                  <i v-if="field.sensitive" class="pi pi-lock ml-1 text-xs" aria-hidden="true" />
                </label>
                <Password
                  v-if="field.type === 'text' && field.sensitive"
                  :model-value="textDraft(field.key)"
                  :input-id="inputId(field)"
                  :input-props="{ autocomplete: 'off', maxlength: 4000 }"
                  :feedback="false"
                  toggle-mask
                  fluid
                  @update:model-value="setDraft(field.key, $event)"
                />
                <InputText
                  v-else-if="field.type === 'text'"
                  :id="inputId(field)"
                  :model-value="textDraft(field.key)"
                  :maxlength="4000"
                  autocomplete="off"
                  class="w-full"
                  @update:model-value="setDraft(field.key, $event)"
                />
                <DatePicker
                  v-else-if="field.type === 'date'"
                  :model-value="dateDraft(field.key)"
                  :input-id="inputId(field)"
                  date-format="yy-mm-dd"
                  show-icon
                  fluid
                  @update:model-value="setDraft(field.key, $event)"
                />
                <InputNumber
                  v-else-if="field.type === 'number'"
                  :model-value="numberDraft(field.key)"
                  :input-id="inputId(field)"
                  :use-grouping="false"
                  :max-fraction-digits="6"
                  fluid
                  @update:model-value="setDraft(field.key, $event)"
                />
                <div v-else role="group" :aria-labelledby="labelId(field)">
                  <ContactSelector
                    :model-value="contactDraft(field.key)"
                    :placeholder="`Search ${field.label.toLowerCase()}`"
                    @update:model-value="setDraft(field.key, $event)"
                  />
                </div>
              </template>
            </div>
            <p class="m-0 text-sm text-surface-500">
              <i class="pi pi-lock mr-1 text-xs" aria-hidden="true" />Values entered here are used
              only to fill this document and are not saved.
            </p>
            <p v-if="missingInputs.length > 0" class="m-0 text-sm text-surface-500">
              Required: {{ missingInputs.join(", ") }}
            </p>
          </fieldset>
        </template>
      </template>
      <Message v-if="error" severity="error" :closable="false">{{ error }}</Message>
    </div>
    <template #footer>
      <Button label="Cancel" severity="secondary" :disabled="submitting" @click="close(false)" />
      <Button
        label="Generate"
        icon="pi pi-file-plus"
        :loading="submitting"
        :disabled="!ready"
        @click="generate"
      />
    </template>
  </Dialog>
</template>
