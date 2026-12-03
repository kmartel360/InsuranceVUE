<script setup lang="ts">
import { computed, onUnmounted, ref, shallowRef, useId, watch } from "vue";
import Button from "primevue/button";
import Dialog from "primevue/dialog";
import InputText from "primevue/inputtext";
import Message from "primevue/message";
import Select from "primevue/select";
import Skeleton from "primevue/skeleton";
import {
  policyRewriteDocumentsApi,
  type RewriteDocumentContractType,
  type RewriteDocumentInputField,
  type RewriteDocumentMapping,
  type RewriteDocumentPurpose,
  type RewriteDocumentSelectionType,
  type RewriteTemplateTestSource,
} from "@/services/policyRewriteDocumentsApi";
import { downloadNative } from "@/utils/native";
import {
  buildInputValues,
  documentErrorMessage,
  initialInputDrafts,
  invalidInputMessages,
  missingRequiredInputs,
  type InputDrafts,
} from "../services/documentGeneration";
import RewriteDocumentInputs from "./RewriteDocumentInputs.vue";
import RewriteTemplatePdfPreview from "./RewriteTemplatePdfPreview.vue";

const props = defineProps<{
  modelValue: boolean;
  templateId: number;
  templateName: string;
  purpose: RewriteDocumentPurpose;
  selectionType: RewriteDocumentSelectionType;
  contractType: RewriteDocumentContractType | null;
  lineOfBusinessId: number | null;
  formId?: number | null;
  formVersion?: number | null;
  fieldMappings: Record<string, RewriteDocumentMapping>;
  inputFields: RewriteDocumentInputField[];
  blankFields: string[];
  hasDraftChanges: boolean;
}>();

const emit = defineEmits<{
  "update:modelValue": [visible: boolean];
}>();

const idPrefix = useId();
const search = ref("");
const sources = ref<RewriteTemplateTestSource[]>([]);
const sourcesLoading = ref(false);
const sourcesError = ref("");
const selectedQuoteId = ref<number | null>(null);
const snapshotChoice = ref<string>("quote");
const assets = ref<{ key: string; label: string }[]>([]);
const assetsLoading = ref(false);
const assetsError = ref("");
const selectionKey = ref<string | null>(null);
const drafts = ref<InputDrafts>({});

const rendering = ref(false);
const renderError = ref("");
const previewBlob = shallowRef<Blob | null>(null);

const selectedSource = computed(
  () => sources.value.find((item) => item.quote_id === selectedQuoteId.value) ?? null,
);

const sourceOptions = computed(() =>
  sources.value.map((item) => {
    const idLabel = item.policy_number ? `#${item.policy_number}` : `Quote #${item.quote_id}`;
    return {
      value: item.quote_id,
      label: `${item.account_name} · ${idLabel} · ${item.line_of_business_name} (${item.status})`,
    };
  }),
);

const snapshotOptions = computed(() => {
  const src = selectedSource.value;
  if (!src) return [];
  const opts: { value: string; label: string }[] = [
    { value: "quote", label: "Current saved policy / quote values" },
  ];
  if (props.purpose === "change_letter" && src.latest_change_revision_id != null) {
    opts.unshift({
      value: `revision:${src.latest_change_revision_id}`,
      label: `Latest issued policy change (Revision #${src.latest_change_revision_id})`,
    });
  }
  if (props.purpose === "cancellation_letter" && src.active_cancellation_id != null) {
    opts.unshift({
      value: `cancellation:${src.active_cancellation_id}`,
      label: `Active cancellation (#${src.active_cancellation_id})`,
    });
  }
  return opts;
});

const missingInputs = computed(() => missingRequiredInputs(props.inputFields, drafts.value));
const invalidInputs = computed(() => invalidInputMessages(props.inputFields, drafts.value));

const canGenerate = computed(
  () =>
    !rendering.value &&
    !sourcesLoading.value &&
    selectedSource.value !== null &&
    (props.selectionType === "policy" ||
      (!assetsLoading.value &&
        !assetsError.value &&
        selectionKey.value !== null &&
        assets.value.some((asset) => asset.key === selectionKey.value))) &&
    missingInputs.value.length === 0 &&
    invalidInputs.value.length === 0,
);

function clearPreview() {
  previewBlob.value = null;
}

let sourceLoadToken = 0;
async function loadSources() {
  const token = ++sourceLoadToken;
  sourcesLoading.value = true;
  sourcesError.value = "";
  try {
    const trimmedSearch = search.value.trim();
    const loaded = await policyRewriteDocumentsApi.listTemplateTestSources(props.templateId, {
      ...(trimmedSearch ? { q: trimmedSearch } : {}),
      contract_type: props.contractType,
      line_of_business_id: props.lineOfBusinessId,
      ...(props.contractType === "form" && props.formId != null ? { form_id: props.formId } : {}),
      ...(props.contractType === "form" && props.formVersion != null
        ? { form_version: props.formVersion }
        : {}),
      use_draft_scope: true,
      limit: 25,
    });
    if (token !== sourceLoadToken) return;
    sources.value = loaded;
    if (
      selectedQuoteId.value !== null &&
      !loaded.some((item) => item.quote_id === selectedQuoteId.value)
    ) {
      selectedQuoteId.value = loaded[0]?.quote_id ?? null;
    } else if (selectedQuoteId.value === null && loaded.length > 0) {
      selectedQuoteId.value = loaded[0]!.quote_id;
    }
  } catch (cause) {
    if (token === sourceLoadToken) {
      sources.value = [];
      sourcesError.value = documentErrorMessage(cause, "Could not load sample policies.");
    }
  } finally {
    if (token === sourceLoadToken) sourcesLoading.value = false;
  }
}

let renderToken = 0;

watch(
  () => [props.modelValue, props.templateId] as const,
  ([visible]) => {
    renderToken += 1;
    if (!visible) {
      clearPreview();
      drafts.value = {};
      search.value = "";
      selectedQuoteId.value = null;
      sources.value = [];
      renderError.value = "";
      return;
    }
    search.value = "";
    selectedQuoteId.value = null;
    drafts.value = initialInputDrafts(props.inputFields);
    renderError.value = "";
    clearPreview();
    void loadSources();
  },
);

watch(selectedSource, (src) => {
  if (!src) {
    snapshotChoice.value = "quote";
    return;
  }
  if (props.purpose === "change_letter" && src.latest_change_revision_id != null) {
    snapshotChoice.value = `revision:${src.latest_change_revision_id}`;
  } else if (props.purpose === "cancellation_letter" && src.active_cancellation_id != null) {
    snapshotChoice.value = `cancellation:${src.active_cancellation_id}`;
  } else {
    snapshotChoice.value = "quote";
  }
});

watch(
  [() => props.modelValue, selectedSource, snapshotChoice, () => props.selectionType],
  async ([visible, src, snapshot, selType], _prev, onCleanup) => {
    let active = true;
    onCleanup(() => {
      active = false;
    });
    assets.value = [];
    selectionKey.value = null;
    assetsError.value = "";
    assetsLoading.value = false;
    if (!visible || !src || selType === "policy") return;

    assetsLoading.value = true;
    try {
      const [kind, rawId] = snapshot.split(":");
      const params =
        kind === "revision"
          ? { revision_id: Number(rawId) }
          : kind === "cancellation"
            ? { cancellation_id: Number(rawId) }
            : { saved_quote: true };
      const loaded = await policyRewriteDocumentsApi.getSourceAssets(
        src.customer_code,
        src.quote_id,
        params,
      );
      if (!active) return;
      assets.value = loaded.assets[selType === "vehicle" ? "vehicles" : "locations"];
      const firstValid = assets.value.find((item) => item.key);
      if (firstValid) selectionKey.value = firstValid.key;
    } catch (cause) {
      if (active) {
        assetsError.value = documentErrorMessage(
          cause,
          "Could not load the saved vehicles or locations for this policy.",
        );
      }
    } finally {
      if (active) assetsLoading.value = false;
    }
  },
);

async function parseBlobError(cause: unknown, fallback: string): Promise<string> {
  if (typeof cause === "object" && cause !== null && "response" in cause) {
    const response = (cause as { response?: { data?: unknown } }).response;
    if (response?.data instanceof Blob) {
      try {
        const text = await response.data.text();
        const parsed = JSON.parse(text) as { message?: string };
        if (typeof parsed.message === "string" && parsed.message.trim()) {
          return parsed.message.trim();
        }
      } catch {
        // Fall back to standard message helper.
      }
    }
  }
  return documentErrorMessage(cause, fallback);
}

async function generatePreview() {
  const src = selectedSource.value;
  if (!canGenerate.value || !src) return;
  const token = ++renderToken;
  rendering.value = true;
  renderError.value = "";
  clearPreview();
  try {
    const [kind, rawId] = snapshotChoice.value.split(":");
    const blob = await policyRewriteDocumentsApi.renderTemplateTestPreview(props.templateId, {
      customer_code: src.customer_code,
      quote_id: src.quote_id,
      ...(kind === "revision"
        ? { saved_quote: false, revision_id: Number(rawId) }
        : kind === "cancellation"
          ? { saved_quote: false, cancellation_id: Number(rawId) }
          : { saved_quote: true }),
      ...(props.selectionType !== "policy" && selectionKey.value
        ? { selection_key: selectionKey.value }
        : {}),
      inputs: buildInputValues(props.inputFields, drafts.value),
      purpose: props.purpose,
      selection_type: props.selectionType,
      contract_type: props.contractType,
      line_of_business_id: props.lineOfBusinessId,
      form_id: props.contractType === "form" ? (props.formId ?? null) : null,
      form_version: props.contractType === "form" ? (props.formVersion ?? null) : null,
      field_mappings: props.fieldMappings,
      input_fields: props.inputFields,
      blank_fields: props.blankFields,
    });
    if (token !== renderToken) return;
    previewBlob.value = new Blob([blob], { type: "application/pdf" });
  } catch (cause) {
    if (token !== renderToken) return;
    renderError.value = await parseBlobError(
      cause,
      "The test preview could not be generated. Check your field mappings and try again.",
    );
  } finally {
    if (token === renderToken) rendering.value = false;
  }
}

async function downloadTestPdf() {
  if (!previewBlob.value) return;
  const safeName = `${props.templateName.replace(/[^a-zA-Z0-9_-]+/g, "_") || "template"}_TEST.pdf`;
  await downloadNative(safeName, previewBlob.value);
}

function close(visible: boolean) {
  if (!rendering.value) emit("update:modelValue", visible);
}

onUnmounted(() => {
  renderToken += 1;
  drafts.value = {};
  clearPreview();
});
</script>

<template>
  <Dialog
    :visible="modelValue"
    header="Test template with a sample policy"
    modal
    :style="{ width: '1120px', maxWidth: 'calc(100vw - 2rem)' }"
    :closable="!rendering"
    :close-on-escape="!rendering"
    @update:visible="close"
  >
    <div class="grid gap-5 lg:grid-cols-[minmax(0,24rem)_minmax(0,1fr)]">
      <!-- Left: Test configuration -->
      <div class="space-y-4">
        <div v-if="hasDraftChanges" class="im-alert-bar justify-start!">
          <span class="h-1.5 w-1.5 shrink-0 bg-amber-500" />
          <span>
            Testing your <strong>unsaved edits</strong>. No document or audit entry is saved to the
            client record.
          </span>
        </div>
        <p v-else class="m-0 text-xs text-surface-500">
          Preview how this template fills using real policy data. Nothing is stored on the policy or
          client account.
        </p>

        <div class="space-y-2">
          <label
            :for="`${idPrefix}-policy-search`"
            class="block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
          >
            Find a compatible policy or quote
          </label>
          <div class="flex gap-1.5">
            <InputText
              :id="`${idPrefix}-policy-search`"
              v-model="search"
              placeholder="Search client name, code, or policy #..."
              size="small"
              class="flex-1"
              :disabled="rendering"
              @keyup.enter="loadSources"
            />
            <Button
              icon="pi pi-search"
              aria-label="Search sample policies"
              size="small"
              severity="secondary"
              outlined
              :loading="sourcesLoading"
              @click="loadSources"
            />
          </div>

          <Message v-if="sourcesError" severity="error" :closable="false">
            {{ sourcesError }}
          </Message>
          <div v-else-if="sourcesLoading" class="space-y-2">
            <Skeleton height="2.25rem" border-radius="2px" />
          </div>
          <Message v-else-if="sources.length === 0" severity="warn" :closable="false">
            No saved policies or quotes match this template's source. Try a different search or
            check the template's Source in Settings.
          </Message>
          <Select
            v-else
            v-model="selectedQuoteId"
            :options="sourceOptions"
            option-label="label"
            option-value="value"
            aria-label="Sample policy or quote"
            placeholder="Choose a sample policy..."
            size="small"
            class="w-full"
            :disabled="rendering"
          />
        </div>

        <div v-if="snapshotOptions.length > 1" class="space-y-1">
          <label
            :for="`${idPrefix}-snapshot-choice`"
            class="block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
          >
            Source snapshot
          </label>
          <Select
            v-model="snapshotChoice"
            :input-id="`${idPrefix}-snapshot-choice`"
            :options="snapshotOptions"
            option-label="label"
            option-value="value"
            size="small"
            class="w-full"
            :disabled="rendering"
          />
        </div>

        <div v-if="selectionType !== 'policy' && selectedSource" class="space-y-1">
          <label
            :for="`${idPrefix}-asset-choice`"
            class="block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
          >
            {{ selectionType === "vehicle" ? "Vehicle" : "Location" }}
          </label>
          <Select
            v-model="selectionKey"
            :input-id="`${idPrefix}-asset-choice`"
            :options="assets"
            option-label="label"
            option-value="key"
            :loading="assetsLoading"
            :disabled="rendering || assetsLoading"
            :placeholder="selectionType === 'vehicle' ? 'Choose a vehicle' : 'Choose a location'"
            size="small"
            class="w-full"
          />
          <Message v-if="assetsError" severity="error" :closable="false">{{ assetsError }}</Message>
          <Message
            v-else-if="!assetsLoading && assets.length === 0"
            severity="warn"
            :closable="false"
          >
            This policy has no saved {{ selectionType === "vehicle" ? "vehicles" : "locations" }}.
          </Message>
        </div>

        <div
          v-if="inputFields.length > 0"
          class="space-y-3 border-t border-surface-200 pt-3"
        >
          <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Generation form answers
          </div>
          <RewriteDocumentInputs
            :fields="inputFields"
            :model-value="drafts"
            :disabled="rendering"
            :id-prefix="`${idPrefix}-input`"
            @answer="(key, value) => (drafts[key] = value)"
          />
          <p v-if="missingInputs.length > 0" class="m-0 text-xs text-surface-500">
            Required: {{ missingInputs.join(", ") }}
          </p>
          <p v-for="problem in invalidInputs" :key="problem" class="m-0 text-xs text-red-600">
            {{ problem }}
          </p>
        </div>

        <Message v-if="renderError" severity="error" :closable="false">{{ renderError }}</Message>

        <div class="flex flex-wrap items-center gap-2 pt-1">
          <Button
            label="Generate test preview"
            icon="pi pi-play"
            size="small"
            :loading="rendering"
            :disabled="!canGenerate"
            @click="generatePreview"
          />
          <Button
            v-if="previewBlob"
            label="Download test PDF"
            icon="pi pi-download"
            size="small"
            severity="secondary"
            outlined
            @click="downloadTestPdf"
          />
        </div>
      </div>

      <!-- Right: Rendered PDF preview -->
      <div class="min-w-0">
        <div
          v-if="rendering"
          class="flex h-96 flex-col items-center justify-center gap-2 rounded-[2px] border border-surface-200 bg-surface-50"
        >
          <i class="pi pi-spin pi-spinner text-2xl text-surface-400" aria-hidden="true" />
          <p class="m-0 text-xs text-surface-500">Rendering test preview...</p>
        </div>
        <RewriteTemplatePdfPreview
          v-else-if="previewBlob"
          :src="previewBlob"
          :interactive="false"
        />
        <div
          v-else
          class="flex h-96 flex-col items-center justify-center gap-2 rounded-[2px] border border-dashed border-surface-300 bg-surface-50 px-6 text-center"
        >
          <i class="pi pi-file-pdf text-3xl text-surface-300" aria-hidden="true" />
          <p class="m-0 text-sm font-medium text-surface-700">No preview generated yet</p>
          <p class="m-0 max-w-xs text-xs text-surface-500">
            Choose a policy on the left and click <strong>Generate test preview</strong> to see
            every mapped field filled in live.
          </p>
        </div>
      </div>
    </div>

    <template #footer>
      <Button label="Close" severity="secondary" size="small" :disabled="rendering" @click="close(false)" />
    </template>
  </Dialog>
</template>
