<script setup lang="ts">
import { computed, ref } from "vue";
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
} from "@/services/policyRewriteDocumentsApi";
import {
  allowedSources,
  indexLabels,
  mappingOptionGroups,
  rowStatus,
  withItem,
  withSource,
  type MappingRow,
  type RowStatus,
} from "../services/documentTemplateEditor";

const props = defineProps<{
  fileType: RewriteDocumentFileType;
  purpose: RewriteDocumentPurpose;
  catalogue: RewriteDocumentCatalogueField[];
  inputFields: RewriteDocumentInputField[];
  rows: MappingRow[];
  loading?: boolean;
  error?: string | null;
  disabled?: boolean;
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

const groups = computed(() =>
  mappingOptionGroups(props.catalogue, props.purpose, props.inputFields),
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
  if (!searchable.value || needle === "") return entries.value;
  return entries.value.filter(({ row }) => row.target.toLowerCase().includes(needle));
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
    <p class="m-0 text-sm text-surface-500">{{ help }}</p>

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
          id="rewrite-map-search"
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
          class="rounded-lg border border-surface-200 p-3"
        >
          <div class="grid gap-3 md:grid-cols-[minmax(0,1fr)_minmax(0,2fr)] md:items-start">
            <span
              :id="`rewrite-map-${index}-target`"
              class="min-w-0 break-words text-sm font-semibold text-surface-900"
            >
              {{ row.target }}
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
                  :input-id="`rewrite-map-${index}-source`"
                  :aria-labelledby="`rewrite-map-${index}-target`"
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
                      <div class="break-all text-xs text-surface-500">{{ option.path }}</div>
                    </div>
                  </template>
                </Select>
                <template v-for="(level, position) in levels(row)" :key="position">
                  <label
                    :for="`rewrite-map-${index}-item-${position}`"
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
                    :input-id="`rewrite-map-${index}-item-${position}`"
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
