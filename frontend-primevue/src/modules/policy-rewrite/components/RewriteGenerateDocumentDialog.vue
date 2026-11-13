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
import { viewNative } from "@/utils/native";
import { policyRewriteApi } from "@/services/policyRewriteApi";
import {
  policyRewriteDocumentsApi,
  rewriteDocumentDisplayName,
  type RewriteDocumentContractType,
  type RewriteDocumentInputField,
  type RewriteDocumentTemplate,
  type RewriteGeneratedDocument,
} from "@/services/policyRewriteDocumentsApi";
import {
  buildInputValues,
  defaultSource,
  documentErrorMessage,
  documentRowOverflow,
  documentSources,
  groupTemplatesByPurpose,
  initialInputDrafts,
  missingRequiredInputs,
  missingSourceMessage,
  sourcesForPurpose,
  type DocumentSource,
  type InputDrafts,
  type DocumentRowOverflow,
} from "../services/documentGeneration";

const props = defineProps<{
  modelValue: boolean;
  customerCode: string;
  quoteId: number;
  contractType: RewriteDocumentContractType;
  lineOfBusinessId: number;
  formId?: number | null;
  formVersion?: number | null;
  previewOnSuccess?: boolean;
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
const overflow = ref<DocumentRowOverflow | null>(null);
const overflowConfirmed = ref(false);
const generatedDocument = ref<RewriteGeneratedDocument | null>(null);
const opening = ref(false);
const templateId = ref<number | null>(null);
const sourceKey = ref<string | null>(null);
const selectionKey = ref<string | null>(null);
const assets = ref<{ key: string; label: string }[]>([]);
const assetsLoading = ref(false);
const assetsError = ref("");
// One-off values (banking details, certificate fields). They exist only while the
// dialog is open: never stored, never logged, dropped on close and after generating.
const drafts = ref<InputDrafts>({});

const selectedTemplate = computed(
  () => templates.value.find((template) => template.id === templateId.value) ?? null,
);
const fields = computed(() => selectedTemplate.value?.input_fields ?? []);
const selectionType = computed(() => selectedTemplate.value?.selection_type ?? "policy");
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
    generatedDocument.value === null &&
    !loadError.value &&
    selectedTemplate.value !== null &&
    selectedSource.value !== null &&
    (selectionType.value === "policy" ||
      (!assetsLoading.value &&
        !assetsError.value &&
        selectionKey.value !== null &&
        assets.value.some((asset) => asset.key === selectionKey.value))) &&
    missingInputs.value.length === 0,
);
const canGenerate = computed(() => ready.value && (!overflow.value || overflowConfirmed.value));
watch([templateId, sourceKey, selectionKey, () => props.modelValue], () => {
  overflow.value = null;
  overflowConfirmed.value = false;
});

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
    generatedDocument.value = null;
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
      sources.value.push({
        key: "quote",
        kind: "quote",
        id: quoteId,
        label: detail.status === "issued" ? "Current saved policy details" : "Current saved quote",
        changeIssue: false,
        reversed: false,
      });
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

watch(
  () =>
    [
      props.modelValue,
      props.customerCode,
      props.quoteId,
      sourceKey.value,
      selectionType.value,
    ] as const,
  async ([visible, customerCode, quoteId], _previous, onCleanup) => {
    let active = true;
    onCleanup(() => {
      active = false;
    });
    selectionKey.value = null;
    assets.value = [];
    assetsError.value = "";
    assetsLoading.value = false;
    const source = selectedSource.value;
    if (!visible || !source || selectionType.value === "policy") return;
    assetsLoading.value = true;
    try {
      const loaded = await policyRewriteDocumentsApi.getSourceAssets(
        customerCode,
        quoteId,
        source.kind === "quote"
          ? { saved_quote: true }
          : source.kind === "revision"
            ? { revision_id: source.id }
            : { cancellation_id: source.id },
      );
      if (active)
        assets.value = loaded.assets[selectionType.value === "vehicle" ? "vehicles" : "locations"];
    } catch (cause) {
      if (active)
        assetsError.value = documentErrorMessage(
          cause,
          "Could not load the saved vehicles or locations.",
        );
    } finally {
      if (active) assetsLoading.value = false;
    }
  },
);

function clearDrafts() {
  drafts.value = {};
  overflow.value = null;
  overflowConfirmed.value = false;
}
function close(visible: boolean) {
  if (!submitting.value && !opening.value) emit("update:modelValue", visible);
}

async function previewGenerated() {
  const document = generatedDocument.value;
  if (!document || opening.value) return;
  opening.value = true;
  error.value = "";
  try {
    const blob = await policyRewriteDocumentsApi.viewDocument(document.id);
    await viewNative(rewriteDocumentDisplayName(document.filename), blob);
    emit("update:modelValue", false);
  } catch (cause) {
    error.value =
      documentErrorMessage(cause, "Could not open the PDF.") +
      " The document was saved. Use Open PDF to retry without generating another copy.";
  } finally {
    opening.value = false;
  }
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
  if (!canGenerate.value || !template || !source) return;
  error.value = "";
  submitting.value = true;
  try {
    const payload = {
      template_id: template.id,
      inputs: buildInputValues(template.input_fields, drafts.value),
      ...(overflow.value && overflowConfirmed.value
        ? { overflow_confirmation: overflow.value.confirmation_token }
        : {}),
      ...(selectionType.value !== "policy" && selectionKey.value
        ? { selection_key: selectionKey.value }
        : {}),
    };
    const result =
      source.kind === "quote"
        ? await policyRewriteDocumentsApi.generateFromQuote(
            props.customerCode,
            props.quoteId,
            payload,
          )
        : source.kind === "cancellation"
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
    if (props.previewOnSuccess) {
      generatedDocument.value = result.document;
      await previewGenerated();
    } else {
      emit("update:modelValue", false);
    }
  } catch (cause: unknown) {
    const warning = documentRowOverflow(cause);
    if (warning) {
      overflow.value = warning;
      overflowConfirmed.value = false;
    } else {
      error.value = documentErrorMessage(
        cause,
        "Could not generate the document. Your entries are kept; check them and try again.",
      );
    }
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
    :closable="!submitting && !opening"
    :close-on-escape="!submitting && !opening"
    @update:visible="close"
    @hide="clearDrafts"
  >
    <div v-if="loading" role="status" aria-label="Loading document templates" class="space-y-3">
      <Skeleton height="2.5rem" />
      <Skeleton height="2.5rem" />
    </div>
    <div v-else class="space-y-5">
      <Message v-if="loadError" severity="error" :closable="false">{{ loadError }}</Message>
      <Message v-else-if="generatedDocument" severity="success" :closable="false">
        Your document has been saved.
      </Message>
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
            Cancellation history could not be loaded. Saved quote values remain available, but
            cancellation-specific fields require a saved cancellation source. Close and reopen to
            retry.
          </Message>
          <Message v-if="eligibleSources.length === 0" severity="warn" :closable="false">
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

          <Message v-if="selectedSource?.kind === 'quote'" severity="info" :closable="false">
            Uses saved values only. Save any edits first; generating a document does not save or
            issue the quote.
          </Message>

          <div v-if="selectionType !== 'policy' && selectedSource">
            <label
              for="rewrite-doc-asset"
              class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500"
            >
              {{ selectionType === "vehicle" ? "Vehicle" : "Location" }}
            </label>
            <Select
              v-model="selectionKey"
              input-id="rewrite-doc-asset"
              :aria-label="selectionType === 'vehicle' ? 'Vehicle' : 'Location'"
              :options="assets"
              option-label="label"
              option-value="key"
              :option-disabled="(asset: { key: string }) => !asset.key"
              :placeholder="selectionType === 'vehicle' ? 'Choose a vehicle' : 'Choose a location'"
              :loading="assetsLoading"
              :disabled="submitting || assetsLoading"
              :overlay-style="{ maxWidth: 'calc(100vw - 2rem)' }"
              :pt="{ optionLabel: { style: { whiteSpace: 'normal', overflowWrap: 'anywhere' } } }"
              filter
              fluid
            />
            <p class="m-0 mt-1 text-sm text-surface-500">
              Options come from the selected saved source, not unsaved edits.
            </p>
            <Message v-if="assetsError" severity="error" :closable="false">{{
              assetsError
            }}</Message>
            <Message
              v-else-if="!assetsLoading && assets.length === 0"
              severity="warn"
              :closable="false"
            >
              No {{ selectionType === "vehicle" ? "vehicles" : "locations" }} exist in this saved
              source.
            </Message>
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
      <Message v-if="overflow" severity="warn" :closable="false">
        <p class="m-0">This PDF cannot hold all saved rows. No continuation pages will be added.</p>
        <ul class="my-2 pl-5">
          <li v-for="row in overflow.rows" :key="row.source">
            {{ row.source }}: {{ row.saved_rows }} saved; {{ row.pdf_slots }} available slots.
          </li>
        </ul>
        <label class="flex items-start gap-2">
          <Checkbox v-model="overflowConfirmed" binary :disabled="submitting" />
          <span>I understand that rows beyond these slots will not be printed.</span>
        </label>
      </Message>
      <Message v-if="error" severity="error" :closable="false">{{ error }}</Message>
    </div>
    <template #footer>
      <Button
        :label="generatedDocument ? 'Close' : 'Cancel'"
        severity="secondary"
        :disabled="submitting || opening"
        @click="close(false)"
      />
      <Button
        v-if="generatedDocument"
        label="Open PDF"
        icon="pi pi-eye"
        :loading="opening"
        :disabled="opening"
        @click="previewGenerated"
      />
      <Button
        v-else
        label="Generate"
        icon="pi pi-file-plus"
        :loading="submitting"
        :disabled="!canGenerate"
        @click="generate"
      />
    </template>
  </Dialog>
</template>
