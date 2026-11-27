<script setup lang="ts">
import { computed, ref, useId, watch } from "vue";
import Button from "primevue/button";
import Checkbox from "primevue/checkbox";
import Dialog from "primevue/dialog";
import Message from "primevue/message";
import Select from "primevue/select";
import Skeleton from "primevue/skeleton";
import { policyRewriteApi } from "@/services/policyRewriteApi";
import {
  policyRewriteDocumentsApi,
  rewriteDocumentDisplayName,
  type RewriteGeneratedDocument,
} from "@/services/policyRewriteDocumentsApi";
import { viewNative } from "@/utils/native";
import {
  documentErrorMessage,
  documentSources,
  savedQuoteSource,
  type DocumentSource,
} from "../services/documentGeneration";

const props = defineProps<{
  modelValue: boolean;
  customerCode: string;
  quoteId: number;
  initialSourceKey?: string | undefined;
}>();
const emit = defineEmits<{
  "update:modelValue": [value: boolean];
  generated: [document: RewriteGeneratedDocument];
}>();

const id = useId();
const sources = ref<DocumentSource[]>([]);
const sourceKey = ref<string | null>(null);
const locations = ref<{ key: string; label: string }[]>([]);
const selection = ref<string[]>([]);
const quoteVersion = ref<number | null>(null);
const loading = ref(false);
const loadingLocations = ref(false);
const loadError = ref("");
const locationsError = ref("");
const error = ref("");
const submitting = ref(false);
const opening = ref(false);
const saved = ref<RewriteGeneratedDocument | null>(null);

const source = computed(() => sources.value.find((entry) => entry.key === sourceKey.value));
const ready = computed(
  () =>
    !loading.value &&
    !loadingLocations.value &&
    !loadError.value &&
    !locationsError.value &&
    !submitting.value &&
    !saved.value &&
    source.value &&
    (source.value.kind !== "quote" || quoteVersion.value !== null) &&
    selection.value.length > 0 &&
    selection.value.every((key) => locations.value.some((location) => location.key === key)),
);

watch(
  () => [props.modelValue, props.customerCode, props.quoteId] as const,
  async ([visible, customerCode, quoteId], _previous, onCleanup) => {
    let active = true;
    onCleanup(() => {
      active = false;
    });
    sources.value = [];
    sourceKey.value = null;
    saved.value = null;
    loadError.value = "";
    error.value = "";
    if (!visible) return;
    loading.value = true;
    try {
      const detail = await policyRewriteApi.getRevisions(customerCode, quoteId);
      if (!active) return;
      sources.value = [
        savedQuoteSource(quoteId, detail.status),
        ...documentSources(detail.revisions, []),
      ];
      sourceKey.value =
        sources.value.find((entry) => entry.key === props.initialSourceKey)?.key ?? "quote";
    } catch (cause) {
      if (active) {
        loadError.value = documentErrorMessage(
          cause,
          "Could not load the saved document sources. Close and reopen to try again.",
        );
      }
    } finally {
      if (active) loading.value = false;
    }
  },
  { immediate: true },
);

watch(
  () => [props.modelValue, props.customerCode, props.quoteId, sourceKey.value] as const,
  async ([visible, customerCode, quoteId], _previous, onCleanup) => {
    let active = true;
    onCleanup(() => {
      active = false;
    });
    locations.value = [];
    selection.value = [];
    quoteVersion.value = null;
    locationsError.value = "";
    error.value = "";
    loadingLocations.value = false;
    const chosen = source.value;
    if (!visible || !chosen) return;
    loadingLocations.value = true;
    try {
      const result = await policyRewriteDocumentsApi.getSourceAssets(
        customerCode,
        quoteId,
        chosen.kind === "quote" ? { saved_quote: true } : { revision_id: chosen.id },
      );
      if (!active) return;
      if (!Number.isSafeInteger(result.quote_version) || result.quote_version < 1) {
        throw new Error("The saved source has no valid version. Close and reopen to reload.");
      }
      const rows = result.assets.locations;
      if (
        rows.some((location) => !location.key) ||
        new Set(rows.map((location) => location.key)).size !== rows.length
      ) {
        throw new Error(
          "The saved location identities are invalid. Correct the saved source before generating a binder.",
        );
      }
      locations.value = rows;
      quoteVersion.value = result.quote_version;
      if (rows.length === 1 && rows[0]) {
        selection.value = [rows[0].key];
      }
    } catch (cause) {
      if (active) {
        locationsError.value = documentErrorMessage(cause, "Could not load the saved locations.");
      }
    } finally {
      if (active) loadingLocations.value = false;
    }
  },
);

function close(visible: boolean) {
  if (!submitting.value && !opening.value) emit("update:modelValue", visible);
}

async function openPdf() {
  if (!saved.value || opening.value) return;
  opening.value = true;
  error.value = "";
  try {
    const document = saved.value;
    await viewNative(
      rewriteDocumentDisplayName(document.filename),
      await policyRewriteDocumentsApi.viewDocument(document.id),
    );
    emit("update:modelValue", false);
  } catch (cause) {
    error.value =
      documentErrorMessage(cause, "Could not open the PDF.") +
      " The document was saved. Use Open PDF to retry without generating another copy.";
  } finally {
    opening.value = false;
  }
}

async function generate() {
  const chosen = source.value;
  const version = quoteVersion.value;
  if (!ready.value || !chosen || version === null) return;
  submitting.value = true;
  error.value = "";
  try {
    const selected = new Set(selection.value);
    const location_keys = locations.value
      .filter((location) => selected.has(location.key))
      .map((location) => location.key);
    const result = await policyRewriteDocumentsApi.generateHomeBinder(
      props.customerCode,
      props.quoteId,
      chosen.kind === "quote"
        ? { location_keys, saved_quote: true, version }
        : { location_keys, revision_id: chosen.id },
    );
    saved.value = result.document;
    emit("generated", result.document);
    await openPdf();
  } catch (cause) {
    error.value = documentErrorMessage(
      cause,
      "Could not generate the home binder. Your selection is kept; check it and try again.",
    );
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <Dialog
    :visible="modelValue"
    header="Home binder"
    modal
    :style="{ width: '680px', maxWidth: 'calc(100vw - 2rem)' }"
    :closable="!submitting && !opening"
    :close-on-escape="!submitting && !opening"
    @update:visible="close"
  >
    <div v-if="loading" role="status" aria-label="Loading saved sources" class="space-y-3">
      <Skeleton height="2.5rem" /><Skeleton height="8rem" />
    </div>
    <div v-else class="space-y-4">
      <Message v-if="loadError" severity="error" :closable="false">{{ loadError }}</Message>
      <Message v-else-if="saved" severity="success" :closable="false">
        Your home binder has been saved in Documents.
      </Message>
      <template v-else-if="sources.length">
        <p class="m-0 text-sm text-surface-700">
          Select one or more saved locations to generate an Executive Certificate Confirmation of
          Property Insurance (1 page per location).
        </p>
        <div>
          <label
            :for="`${id}-source`"
            class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500"
          >
            Saved source
          </label>
          <Select
            v-model="sourceKey"
            :input-id="`${id}-source`"
            :options="sources"
            option-label="label"
            option-value="key"
            fluid
            :disabled="submitting"
          />
          <p class="m-0 mt-1 text-sm text-surface-500">
            Unsaved edits are not included. Generating a binder does not issue or change a policy.
          </p>
          <Message v-if="source?.reversed" severity="warn" :closable="false" class="mt-2">
            This issued change was reversed. The binder will use that historical snapshot.
          </Message>
        </div>
        <div v-if="loadingLocations" role="status" aria-label="Loading saved locations">
          <Skeleton height="8rem" />
        </div>
        <Message v-else-if="locationsError" severity="error" :closable="false">{{
          locationsError
        }}</Message>
        <Message v-else-if="!locations.length" severity="info" :closable="false">
          This saved source has no insured locations. Save a location on the quote or choose another
          source.
        </Message>
        <fieldset
          v-else
          class="m-0 min-w-0 rounded-[2px] border border-surface-200 p-0"
          :disabled="submitting"
        >
          <legend class="ml-3 px-1 text-sm font-semibold text-surface-900">Locations</legend>
          <div class="flex flex-wrap items-center justify-between gap-2 px-3 pb-2">
            <span class="text-sm text-surface-700"
              >{{ selection.length }} of {{ locations.length }} selected</span
            >
            <div class="flex gap-1">
              <Button
                label="Select all"
                text
                size="small"
                :disabled="submitting"
                @click="selection = locations.map((location) => location.key)"
              />
              <Button
                label="Clear"
                text
                severity="secondary"
                size="small"
                :disabled="submitting || !selection.length"
                @click="selection = []"
              />
            </div>
          </div>
          <div class="max-h-72 overflow-y-auto divide-y divide-surface-100">
            <label
              v-for="(location, index) in locations"
              :key="location.key"
              :for="`${id}-location-${index}`"
              class="flex cursor-pointer items-start gap-3 px-3 py-3 hover:bg-surface-50"
            >
              <Checkbox
                v-model="selection"
                :input-id="`${id}-location-${index}`"
                :value="location.key"
                :disabled="submitting"
              />
              <span class="min-w-0 break-words text-sm text-surface-700">{{ location.label }}</span>
            </label>
          </div>
        </fieldset>
        <p v-if="selection.length" role="status" class="m-0 text-sm text-surface-700">
          {{ selection.length }} binder page{{ selection.length === 1 ? "" : "s" }} (1 Letter page
          per selected location).
        </p>
      </template>
      <Message v-if="error" severity="error" :closable="false">{{ error }}</Message>
    </div>
    <template #footer>
      <Button
        label="Close"
        severity="secondary"
        :disabled="submitting || opening"
        @click="close(false)"
      />
      <Button
        v-if="saved"
        label="Open PDF"
        icon="pi pi-external-link"
        :loading="opening"
        @click="openPdf"
      />
      <Button
        v-else
        label="Generate binder"
        icon="pi pi-file-check"
        :disabled="!ready"
        :loading="submitting"
        @click="generate"
      />
    </template>
  </Dialog>
</template>
