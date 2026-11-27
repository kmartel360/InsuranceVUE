<script setup lang="ts">
import { computed, ref } from "vue";
import Button from "primevue/button";
import InputNumber from "primevue/inputnumber";
import InputText from "primevue/inputtext";
import Message from "primevue/message";
import Select from "primevue/select";
import Skeleton from "primevue/skeleton";
import type {
  RewriteDocumentCatalogueField,
  RewriteDocumentFileType,
  RewriteDocumentInputField,
  RewriteDocumentPurpose,
  RewritePdfField,
} from "@/services/policyRewriteDocumentsApi";
import {
  allowedSources,
  indexLabels,
  importReviewedMappings,
  mappingOptionGroups,
  mappingSuggestions,
  rowStatus,
  withItem,
  withSource,
  type MappingRow,
  type RowStatus,
} from "../services/documentTemplateEditor";
import RewritePdfMappingRules from "./RewritePdfMappingRules.vue";

const props = defineProps<{
  fileType: RewriteDocumentFileType;
  purpose: RewriteDocumentPurpose;
  catalogue: RewriteDocumentCatalogueField[];
  inputFields: RewriteDocumentInputField[];
  rows: MappingRow[];
  pdfFields?: RewritePdfField[];
  loading?: boolean;
  error?: string | null;
  disabled?: boolean;
  simple?: boolean;
  idPrefix?: string;
}>();
const emit = defineEmits<{
  "update:rows": [rows: MappingRow[]];
}>();

// Past this many rows a name filter is worth its space.
const SEARCH_FROM_ROWS = 9;
const WORD_EXAMPLE = "{{ policy.policy_number }}";
const LIST_RULE =
  "For a repeated list such as drivers, choose the item number; generating fails when that item does not exist.";

const search = ref("");
const prefix = computed(() => props.idPrefix ?? "rewrite-map");
const statusFilter = ref("all");
const importMessage = ref("");
const importError = ref("");
const importing = ref(false);
const statusOptions = [
  { value: "all", label: "All fields" },
  { value: "unmapped", label: "Unmapped" },
  { value: "ok", label: "Mapped" },
  { value: "attention", label: "Needs attention" },
];
async function importFile(event: Event) {
  const input = event.target;
  if (!(input instanceof HTMLInputElement)) return;
  const file = input.files?.[0];
  if (!file) return;
  importing.value = true;
  importMessage.value = "";
  importError.value = "";
  try {
    const raw: unknown = JSON.parse(await file.text());
    const result = importReviewedMappings(raw, props.rows, allowed.value);
    emit("update:rows", result.rows);
    importMessage.value = `${result.added} mappings imported; ${result.skipped} skipped (already mapped, unavailable source or field not in this PDF). Review and Save to apply.`;
  } catch (cause) {
    importError.value =
      cause instanceof Error ? cause.message : "The mapping file could not be read.";
  } finally {
    importing.value = false;
    input.value = "";
  }
}

const groups = computed(() =>
  mappingOptionGroups(
    props.catalogue,
    props.purpose,
    props.inputFields,
    props.fileType === "pdf_form",
  ),
);
const pdfMetadata = computed(
  () => new Map(props.pdfFields?.map((field) => [field.name, field]) ?? []),
);
const sourceTypes = computed(
  () => new Map(props.catalogue.map((field) => [field.path, field.type])),
);
const hasAutoBinderHelpers = computed(() =>
  props.catalogue.some((field) => field.path === "selected_vehicle.liability_limit"),
);
const targetNames = computed(() => props.rows.map((row) => row.target).join("\n"));
const suggestions = computed(
  () =>
    new Map(
      targetNames.value
        .split("\n")
        .map((target) => [target, mappingSuggestions(target, groups.value)]),
    ),
);
const allowed = computed(() => allowedSources(groups.value));
const optionNames = computed(() => {
  const names = new Map<string, string>();
  for (const group of groups.value) {
    for (const item of group.items) names.set(item.path, `${group.label} › ${item.label}`);
  }
  return names;
});

const entries = computed(() =>
  props.rows.map((row, index) => ({ row, index, status: rowStatus(row, allowed.value) })),
);
const searchable = computed(() => props.rows.length >= SEARCH_FROM_ROWS);
const visible = computed(() => {
  const needle = search.value.trim().toLowerCase();
  return entries.value.filter(
    ({ row, status }) =>
      (!needle || row.target.toLowerCase().includes(needle)) &&
      (statusFilter.value === "all" ||
        statusFilter.value === status ||
        (statusFilter.value === "attention" &&
          ["incomplete", "unavailable", "unused"].includes(status))),
  );
});

const activeCount = computed(() => props.rows.filter((row) => !row.unused).length);
const summary = computed(() => {
  const mapped = entries.value.filter(({ status }) => status === "ok").length;
  return `${mapped} of ${activeCount.value} ${activeCount.value === 1 ? "field" : "fields"} mapped`;
});

const help = computed(() =>
  props.fileType === "docx"
    ? `Word templates can read policy, contract and the other groups directly, for example ${WORD_EXAMPLE}. Any other variable needs a field here. ${LIST_RULE}`
    : `Each PDF form field is filled from the field you choose. Fields left unmapped stay blank. ${LIST_RULE}`,
);
const emptyText = computed(() =>
  props.fileType === "docx"
    ? "This Word file has no variables that need a field."
    : "This PDF has no fillable fields.",
);

const levels = (row: MappingRow): string[] => (row.source === null ? [] : indexLabels(row.source));
const validItem = (value: number | null | undefined): boolean =>
  value != null && Number.isInteger(value) && value >= 1;

function incompleteText(row: MappingRow): string {
  if (row.source === null) return "Choose the saved data field to use.";
  const labels = levels(row);
  const missing = labels.filter((_, position) => !validItem(row.items[position]));
  const names = missing.length > 0 ? missing : labels;
  const list = new Intl.ListFormat("en", { type: "conjunction" }).format(names);
  return names.length === 1 ? `Enter the ${list} number.` : `Enter the ${list} numbers.`;
}

type Tone = "warn" | "error" | "muted";
const TONE_CLASS: Record<Tone, string> = {
  warn: "text-amber-700",
  error: "text-red-600",
  muted: "text-surface-500",
};

function hint(row: MappingRow, status: RowStatus): { text: string; tone: Tone } | null {
  switch (status) {
    case "unmapped":
      return props.fileType === "docx"
        ? { text: "Needs a field. Generating fails while this variable is unmapped.", tone: "warn" }
        : { text: "Left blank in the generated PDF.", tone: "muted" };
    case "incomplete":
      return { text: incompleteText(row), tone: "error" };
    case "unavailable":
      return {
        text: `${row.source} is not available for this template. Choose another field.`,
        tone: "error",
      };
    case "unused":
      return {
        text: "No longer in the file. This mapping is removed when you save.",
        tone: "muted",
      };
    default:
      return null;
  }
}

function replaceRow(index: number, next: MappingRow) {
  emit(
    "update:rows",
    props.rows.map((row, position) => (position === index ? next : row)),
  );
}
const setSource = (index: number, source: string | null | undefined) =>
  replaceRow(index, withSource(props.rows[index], source ?? null));
const setItem = (index: number, position: number, value: number | null | undefined) =>
  replaceRow(index, withItem(props.rows[index], position, value ?? null));
</script>

<template>
  <div class="space-y-4">
    <p v-if="!simple" class="m-0 text-sm text-surface-500">
      {{ help }} Changing a source resets that field's output rules.
    </p>
    <div v-if="fileType === 'pdf_form' && !simple" class="flex flex-wrap items-center gap-3">
      <label class="text-sm text-surface-700">
        Import reviewed mappings (JSON)
        <input
          type="file"
          accept=".json,application/json"
          :disabled="disabled || loading || importing"
          class="ml-2 max-w-full text-sm"
          @change="importFile"
        />
      </label>
      <Select
        v-model="statusFilter"
        :options="statusOptions"
        option-label="label"
        option-value="value"
        aria-label="Filter mapping status"
      />
    </div>
    <Message v-if="importMessage" severity="info" :closable="false">{{ importMessage }}</Message>
    <Message v-if="importError" severity="error" :closable="false">{{ importError }}</Message>

    <details
      v-if="!simple && hasAutoBinderHelpers && !loading && !error"
      class="rounded-[2px] border border-surface-200 bg-surface-0 p-3 text-sm text-surface-700"
    >
      <summary class="cursor-pointer font-semibold text-surface-900">
        Auto binder: limits, deductibles and helper fields
      </summary>
      <div class="mt-3 space-y-3">
        <p class="m-0">
          Map these fields once. Staff choose the vehicle in Generate Document. No vehicle number or
          coverage row number is needed in these mappings.
        </p>
        <ul class="m-0 list-disc space-y-1 pl-5">
          <li>
            <strong>Policy → Named Insureds - Combined Names (helper)</strong>: all insured names
            joined with &amp;.
          </li>
          <li>
            <strong>Selected vehicle → Year Make Model (helper)</strong>: the selected vehicle's
            year, make and model.
          </li>
          <li>
            <strong>Selected vehicle → Liability Limit (helper)</strong>: that vehicle's third-party
            liability limit.
          </li>
          <li>
            <strong
              >Selected vehicle → All Perils / Collision / Comprehensive Deductible (helper)</strong
            >: choose the specific coverage you need.
          </li>
        </ul>
        <p class="m-0">
          Amounts stay blank unless the coverage is included. An included zero deductible remains 0.
          Each coverage also has a <strong>Coverage Status (helper)</strong> field: Included,
          Excluded, Unknown, or Not specified when no coverage row was recorded.
        </p>
      </div>
    </details>

    <Message v-if="error" severity="error" :closable="false">{{ error }}</Message>
    <div v-else-if="loading" class="space-y-3" aria-busy="true">
      <Skeleton v-for="placeholder in 3" :key="placeholder" height="3.25rem" />
    </div>
    <p v-else-if="rows.length === 0" class="m-0 text-sm text-surface-700">{{ emptyText }}</p>
    <template v-else>
      <div class="flex flex-wrap items-center justify-between gap-3">
        <span v-if="activeCount > 0" class="text-sm text-surface-700">{{ summary }}</span>
        <InputText
          v-if="searchable"
          :id="`${prefix}-search`"
          v-model="search"
          placeholder="Find a field"
          aria-label="Find a field"
          autocomplete="off"
          class="w-64"
        />
      </div>

      <ul class="m-0 list-none space-y-2 p-0">
        <li
          v-for="{ row, index, status } in visible"
          :key="row.target"
          class="rounded-[2px] border border-surface-200 bg-surface-0 p-3"
        >
          <div class="grid gap-3 md:grid-cols-[minmax(0,1fr)_minmax(0,2fr)] md:items-start">
            <span
              :id="`${prefix}-${index}-target`"
              class="min-w-0 break-words text-sm font-semibold text-surface-900"
            >
              {{ row.target }}
              <span
                v-if="pdfMetadata.has(row.target)"
                class="mt-1 block text-xs font-normal text-surface-500"
              >
                {{
                  pdfMetadata.get(row.target)!.radio
                    ? "Radio group"
                    : pdfMetadata.get(row.target)!.type
                }}
                <template v-if="pdfMetadata.get(row.target)!.pages.length">
                  · Page {{ pdfMetadata.get(row.target)!.pages.join(", ") }}</template
                >
                <template v-if="pdfMetadata.get(row.target)!.options.length">
                  · Options: {{ pdfMetadata.get(row.target)!.options.join(", ") }}</template
                >
              </span>
            </span>
            <div class="min-w-0 space-y-2">
              <div class="flex flex-wrap items-center gap-2">
                <Select
                  :model-value="row.source"
                  :options="groups"
                  option-group-label="label"
                  option-group-children="items"
                  option-label="label"
                  option-value="path"
                  :filter-fields="['label', 'path']"
                  filter
                  show-clear
                  scroll-height="22rem"
                  :input-id="`${prefix}-${index}-source`"
                  :aria-labelledby="`${prefix}-${index}-target`"
                  :disabled="disabled"
                  class="min-w-56 flex-1"
                  @update:model-value="setSource(index, $event)"
                >
                  <template #value="{ value }">
                    <span v-if="value && optionNames.has(value)" class="text-sm text-surface-900">
                      {{ optionNames.get(value) }}
                    </span>
                    <span v-else class="text-sm text-surface-500">Choose a field</span>
                  </template>
                  <template #option="{ option }">
                    <div class="min-w-0">
                      <div class="text-sm text-surface-900">{{ option.label }}</div>
                      <div v-if="!simple" class="break-all text-xs text-surface-500">
                        {{ option.path }}
                      </div>
                    </div>
                  </template>
                </Select>
                <template v-for="(level, position) in levels(row)" :key="position">
                  <label
                    :for="`${prefix}-${index}-item-${position}`"
                    class="text-sm text-surface-500"
                  >
                    {{ level }} #
                  </label>
                  <InputNumber
                    :model-value="row.items[position] ?? null"
                    :min="1"
                    :max="99"
                    :use-grouping="false"
                    :max-fraction-digits="0"
                    :input-id="`${prefix}-${index}-item-${position}`"
                    :aria-label="`${level} number for ${row.target}`"
                    :disabled="disabled"
                    class="w-20"
                    input-class="w-full text-center"
                    @update:model-value="setItem(index, position, $event)"
                  />
                </template>
              </div>
              <p
                v-if="hint(row, status)"
                :class="[
                  'm-0 flex items-start gap-1.5 text-sm',
                  TONE_CLASS[hint(row, status)!.tone],
                ]"
              >
                <i
                  v-if="hint(row, status)!.tone !== 'muted'"
                  class="pi pi-exclamation-circle mt-0.5"
                  aria-hidden="true"
                />
                <span>{{ hint(row, status)!.text }}</span>
              </p>
              <div
                v-if="status === 'unmapped' && suggestions.get(row.target)?.length"
                class="flex flex-wrap items-center gap-1"
              >
                <span class="text-xs text-surface-500"
                  >Suggested matches — review before using:</span
                >
                <Button
                  v-for="suggestion in suggestions.get(row.target)"
                  :key="suggestion.path"
                  :label="`Use ${suggestion.label}`"
                  :title="suggestion.path"
                  size="small"
                  text
                  :disabled="disabled"
                  class="max-w-full whitespace-normal text-left"
                  @click="setSource(index, suggestion.path)"
                />
              </div>
              <Message
                v-for="warning in pdfMetadata.get(row.target)?.warnings ?? []"
                :key="warning"
                severity="warn"
                :closable="false"
                >{{ warning }}</Message
              >
              <details
                v-if="simple && fileType === 'pdf_form' && row.source !== null && !row.unused"
                class="text-sm text-surface-700"
              >
                <summary class="cursor-pointer">
                  Advanced output rules{{
                    row.rules && Object.keys(row.rules).length ? " (configured)" : ""
                  }}
                </summary>
                <RewritePdfMappingRules
                  :model-value="row.rules ?? {}"
                  :pdf-field="pdfMetadata.get(row.target)"
                  :source-type="sourceTypes.get(row.source)"
                  :repeated="row.source.includes('[]')"
                  :catalogue="catalogue"
                  :disabled="disabled"
                  @update:model-value="replaceRow(index, { ...row, rules: $event })"
                />
              </details>
              <RewritePdfMappingRules
                v-if="!simple && fileType === 'pdf_form' && row.source !== null && !row.unused"
                :model-value="row.rules ?? {}"
                :pdf-field="pdfMetadata.get(row.target)"
                :source-type="sourceTypes.get(row.source)"
                :repeated="row.source.includes('[]')"
                :catalogue="catalogue"
                :disabled="disabled"
                @update:model-value="replaceRow(index, { ...row, rules: $event })"
              />
            </div>
          </div>
        </li>
      </ul>

      <p v-if="visible.length === 0" class="m-0 text-sm text-surface-500">
        No fields match "{{ search.trim() }}".
      </p>
    </template>
  </div>
</template>
