<script setup lang="ts">
import { computed, nextTick, ref, useId, watch } from "vue";
import Button from "primevue/button";
import Checkbox from "primevue/checkbox";
import InputNumber from "primevue/inputnumber";
import InputText from "primevue/inputtext";
import Menu from "primevue/menu";
import Message from "primevue/message";
import Select from "primevue/select";
import Skeleton from "primevue/skeleton";
import {
  REWRITE_DOCUMENT_INPUT_TYPES,
  type RewriteDocumentCatalogueField,
  type RewriteDocumentFileType,
  type RewriteDocumentInputField,
  type RewriteDocumentInputType,
  type RewriteDocumentPurpose,
  type RewritePdfField,
} from "@/services/policyRewriteDocumentsApi";
import {
  allowedSources,
  assignDocumentField,
  createInputForTarget,
  documentFieldKind,
  existingInputBindingOptions,
  humanizeFieldName,
  importTemplateConfiguration,
  indexLabels,
  mappingOptionGroups,
  mappingSuggestions,
  MAX_INPUT_FIELDS,
  moveInputFieldToSection,
  normalizeSectionName,
  rowStatus,
  withInputType,
  withItem,
  withSource,
  type DocumentFieldKind,
  type MappingRow,
  type RowStatus,
} from "../services/documentTemplateEditor";
import RewriteDocumentInputs from "./RewriteDocumentInputs.vue";
import RewritePdfMappingRules from "./RewritePdfMappingRules.vue";
import RewriteTemplateInputFieldsEditor from "./RewriteTemplateInputFieldsEditor.vue";

type FilterStatus = "all" | "unassigned" | "data" | "input" | "blank" | "attention";

const props = defineProps<{
  mode: "data" | "input";
  rows: MappingRow[];
  inputFields: RewriteDocumentInputField[];
  blankFields: string[];
  fileType: RewriteDocumentFileType;
  purpose: RewriteDocumentPurpose;
  catalogue: RewriteDocumentCatalogueField[];
  pdfFields: RewritePdfField[];
  selectedField?: string | null;
  hoveredField?: string | null;
  activePage?: number | null;
  numPages?: number;
  disabled?: boolean;
  loading?: boolean;
  error?: string | null;
}>();

const emit = defineEmits<{
  change: [
    value: { rows: MappingRow[]; inputs: RewriteDocumentInputField[]; blankFields: string[] },
  ];
  "select-field": [fieldName: string | null];
  "hover-field": [fieldName: string | null];
  "update:activePage": [page: number | null];
  "open-inputs-tab": [];
}>();

const id = useId();
const search = ref("");
const statusFilter = ref<FilterStatus>("all");
const showPreview = ref(false);
const expandedTarget = ref<string | null>(null);
const rulesOpen = ref<Set<string>>(new Set());
const wordRefOpen = ref(false);
const wordRefSearch = ref("");
const copiedPlaceholder = ref("");
const importMessage = ref("");
const importError = ref("");
const bulkNotice = ref("");
const toolsMenu = ref();
const importInput = ref<HTMLInputElement | null>(null);
const rowRefs = new Map<string, HTMLElement>();

function setRowRef(target: string, el: unknown) {
  if (el instanceof HTMLElement) rowRefs.set(target, el);
  else rowRefs.delete(target);
}

const pdfMetadata = computed(
  () => new Map(props.pdfFields.map((field) => [field.name, field])),
);
const sourceTypes = computed(
  () => new Map(props.catalogue.map((field) => [field.path, field.type])),
);
const dataGroups = computed(() =>
  mappingOptionGroups(props.catalogue, props.purpose, [], props.fileType === "pdf_form"),
);
const allGroups = computed(() =>
  mappingOptionGroups(
    props.catalogue,
    props.purpose,
    props.inputFields,
    props.fileType === "pdf_form",
  ),
);
const allowed = computed(() => allowedSources(allGroups.value));

const optionNames = computed(() => {
  const names = new Map<string, string>();
  for (const group of allGroups.value) {
    for (const item of group.items) names.set(item.path, `${group.label} › ${item.label}`);
  }
  return names;
});

const inputBindings = computed(() => existingInputBindingOptions(props.inputFields));
const inputsByKey = computed(
  () => new Map(props.inputFields.map((field, index) => [field.key, { field, index }])),
);
const existingInputSections = computed(() => {
  const seen = new Set<string>();
  for (const field of props.inputFields) {
    const trimmed = normalizeSectionName(field.section);
    if (trimmed) seen.add(trimmed);
  }
  return [...seen];
});
const quickSectionDrafts = ref<Record<string, string>>({});

function commitQuickSection(key: string) {
  const entry = inputsByKey.value.get(key);
  if (!entry || !(key in quickSectionDrafts.value)) return;
  const nextSection = normalizeSectionName(quickSectionDrafts.value[key]);
  const { [key]: _dropped, ...rest } = quickSectionDrafts.value;
  quickSectionDrafts.value = rest;
  if (nextSection === normalizeSectionName(entry.field.section)) return;
  setInputs(moveInputFieldToSection(props.inputFields, entry.index, nextSection));
}

const usedByMap = computed(() => {
  const map: Record<string, string[]> = {};
  for (const row of props.rows) {
    if (row.unused || !row.source?.startsWith("input.")) continue;
    const key = row.source.split(".")[1];
    if (!key) continue;
    (map[key] ??= []).push(row.target);
  }
  return map;
});

const kind = (row: MappingRow): DocumentFieldKind => documentFieldKind(row, props.blankFields);

const rowEntries = computed(() =>
  props.rows.map((row, index) => {
    const fieldKind = kind(row);
    const status = rowStatus(row, allowed.value);
    const meta = pdfMetadata.value.get(row.target);
    const needsAttention = status === "incomplete" || status === "unavailable" || status === "unused";
    return { row, index, fieldKind, status, meta, needsAttention };
  }),
);

const suggestions = computed(() => {
  const map = new Map<string, ReturnType<typeof mappingSuggestions>>();
  for (const { row, meta } of rowEntries.value) {
    if (row.unused || meta?.type === "Signature") continue;
    map.set(row.target, mappingSuggestions(row.target, dataGroups.value));
  }
  return map;
});

const counts = computed(() => {
  const active = rowEntries.value.filter((entry) => !entry.row.unused);
  const unassigned = active.filter((entry) => entry.fieldKind === "unassigned").length;
  const data = active.filter((entry) => entry.fieldKind === "data").length;
  const input = active.filter((entry) => entry.fieldKind === "input").length;
  const blank = active.filter((entry) => entry.fieldKind === "blank").length;
  const attention = rowEntries.value.filter((entry) => entry.needsAttention).length;
  return { all: active.length, unassigned, data, input, blank, attention };
});

const availablePages = computed(() => {
  const pages = new Set<number>();
  for (const field of props.pdfFields) {
    for (const p of field.pages) pages.add(p);
  }
  if (props.numPages && props.numPages > 1) {
    for (let p = 1; p <= props.numPages; p += 1) pages.add(p);
  }
  return [...pages].sort((a, b) => a - b);
});

const unassignedSuggestions = computed(() =>
  rowEntries.value
    .filter((entry) => !entry.row.unused && entry.fieldKind === "unassigned")
    .map((entry) => ({
      entry,
      top: suggestions.value.get(entry.row.target)?.[0] ?? null,
    }))
    .filter(
      (item): item is { entry: (typeof rowEntries.value)[number]; top: NonNullable<ReturnType<typeof mappingSuggestions>[number]> } =>
        item.top !== null && item.top.score >= 0.72,
    ),
);

const visibleEntries = computed(() => {
  const needle = search.value.trim().toLowerCase();
  return rowEntries.value.filter(({ row, fieldKind, meta, needsAttention }) => {
    if (row.unused && statusFilter.value !== "attention" && statusFilter.value !== "all") {
      return false;
    }
    if (props.fileType === "pdf_form" && props.activePage != null && meta?.pages.length) {
      if (!meta.pages.includes(props.activePage)) return false;
    }
    if (statusFilter.value === "unassigned" && fieldKind !== "unassigned") return false;
    if (statusFilter.value === "data" && fieldKind !== "data") return false;
    if (statusFilter.value === "input" && fieldKind !== "input") return false;
    if (statusFilter.value === "blank" && fieldKind !== "blank") return false;
    if (statusFilter.value === "attention" && !needsAttention) return false;

    if (!needle) return true;
    const displayLabel = humanizeFieldName(row.target).toLowerCase();
    const mappedLabel = row.source ? (optionNames.value.get(row.source) ?? row.source).toLowerCase() : "";
    return (
      row.target.toLowerCase().includes(needle) ||
      displayLabel.includes(needle) ||
      mappedLabel.includes(needle)
    );
  });
});

// Sync when user clicks a field box on the PDF preview.
watch(
  () => props.selectedField,
  async (target) => {
    if (!target || props.mode !== "data") return;
    expandedTarget.value = target;
    const match = rowEntries.value.find((entry) => entry.row.target === target);
    if (match) {
      const stillVisible = visibleEntries.value.some((entry) => entry.row.target === target);
      if (!stillVisible) {
        statusFilter.value = "all";
        search.value = "";
        if (props.activePage != null && match.meta?.pages.length && !match.meta.pages.includes(props.activePage)) {
          emit("update:activePage", match.meta.pages[0]!);
        }
      }
      await nextTick();
      rowRefs.get(target)?.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
  },
);

function selectRow(target: string) {
  const next = expandedTarget.value === target ? null : target;
  expandedTarget.value = next;
  emit("select-field", next);
}

function toggleRules(target: string) {
  const next = new Set(rulesOpen.value);
  if (next.has(target)) next.delete(target);
  else next.add(target);
  rulesOpen.value = next;
}

function emitState(
  rows: MappingRow[],
  inputs: RewriteDocumentInputField[] = props.inputFields,
  blankFields: string[] = props.blankFields,
) {
  emit("change", { rows, inputs, blankFields });
}

function pruneUnusedPdfInput(
  previousKey: string | null,
  nextRows: MappingRow[],
  nextInputs: RewriteDocumentInputField[],
): RewriteDocumentInputField[] {
  if (!previousKey || props.fileType !== "pdf_form") return nextInputs;
  const stillReferenced = nextRows.some(
    (item) =>
      item.source === `input.${previousKey}` || item.source?.startsWith(`input.${previousKey}.`),
  );
  return stillReferenced ? nextInputs : nextInputs.filter((field) => field.key !== previousKey);
}

function assign(row: MappingRow, value: DocumentFieldKind) {
  if (props.disabled) return;
  if (value === kind(row)) return;
  const result = assignDocumentField(
    row,
    value,
    props.inputFields,
    pdfMetadata.value.get(row.target),
  );
  const nextRows = props.rows.map((item) => (item.target === row.target ? result.row : item));
  const previousKey = row.source?.startsWith("input.") ? (row.source.split(".")[1] ?? null) : null;
  const nextInputs = pruneUnusedPdfInput(previousKey, nextRows, result.inputs);
  const nextBlanks = [
    ...props.blankFields.filter((target) => target !== row.target),
    ...(value === "blank" ? [row.target] : []),
  ];
  emitState(nextRows, nextInputs, nextBlanks);
  if (value === "data" || value === "input") {
    expandedTarget.value = row.target;
    emit("select-field", row.target);
  }
}

function updateRow(index: number, nextRow: MappingRow) {
  const previous = props.rows[index];
  const nextRows = props.rows.map((item, position) => (position === index ? nextRow : item));
  const previousKey = previous?.source?.startsWith("input.")
    ? (previous.source.split(".")[1] ?? null)
    : null;
  const nextInputs = pruneUnusedPdfInput(previousKey, nextRows, props.inputFields);
  const nextBlanks =
    nextRow.source !== null
      ? props.blankFields.filter((target) => target !== nextRow.target)
      : props.blankFields;
  emitState(nextRows, nextInputs, nextBlanks);
}

function setDataSource(index: number, source: string | null | undefined) {
  const current = props.rows[index];
  if (!current) return;
  const next = withSource(current, source ?? null);
  if (source) delete next.pendingData;
  else next.pendingData = true;
  updateRow(index, next);
}

function quickAcceptSuggestion(index: number, path: string) {
  const current = props.rows[index];
  if (!current || props.disabled) return;
  const next = withSource(current, path);
  delete next.pendingData;
  updateRow(index, next);
}

function bindToExistingInput(index: number, inputPath: string | null) {
  const current = props.rows[index];
  if (!current || !inputPath) return;
  const next = withSource(current, inputPath);
  delete next.pendingData;
  updateRow(index, next);
}

function createAndBindNewInput(index: number, overrideType?: RewriteDocumentInputType) {
  const current = props.rows[index];
  if (!current || props.disabled || props.inputFields.length >= MAX_INPUT_FIELDS) return;
  const created = createInputForTarget(
    current.target,
    props.inputFields,
    pdfMetadata.value.get(current.target),
    overrideType,
  );
  const path = created.type === "entity" ? `input.${created.key}.name` : `input.${created.key}`;
  const nextRow = withSource(current, path);
  delete nextRow.pendingData;
  const nextRows = props.rows.map((item, position) => (position === index ? nextRow : item));
  const previousKey = current.source?.startsWith("input.")
    ? (current.source.split(".")[1] ?? null)
    : null;
  const nextInputs = pruneUnusedPdfInput(previousKey, nextRows, [...props.inputFields, created]);
  const nextBlanks = props.blankFields.filter((target) => target !== current.target);
  emitState(nextRows, nextInputs, nextBlanks);
}

function updateLinkedInput(key: string, patch: Partial<RewriteDocumentInputField>) {
  const entry = inputsByKey.value.get(key);
  if (!entry) return;
  const nextField =
    patch.type && patch.type !== entry.field.type
      ? withInputType({ ...entry.field, ...patch }, patch.type)
      : { ...entry.field, ...patch };
  const nextInputs = props.inputFields.map((item, idx) => (idx === entry.index ? nextField : item));
  setInputs(nextInputs);
}

function setInputs(inputs: RewriteDocumentInputField[]) {
  const removed = new Set(
    props.inputFields
      .filter((field) => !inputs.some((next) => next.key === field.key))
      .map((field) => field.key),
  );
  const nextRows = props.rows.map((row) => {
    if (!row.source?.startsWith("input.")) return row;
    const key = row.source.split(".")[1]!;
    if (removed.has(key)) return withSource(row, null);
    const before = props.inputFields.find((field) => field.key === key);
    const after = inputs.find((field) => field.key === key);
    if (before?.type !== after?.type) {
      return withSource(row, `input.${key}${after?.type === "entity" ? ".name" : ""}`);
    }
    return row;
  });
  emitState(nextRows, inputs, props.blankFields);
}

function renameInputKey(oldKey: string, newKey: string) {
  if (!oldKey || !newKey || oldKey === newKey) return;
  const nextInputs = props.inputFields.map((field) =>
    field.key === oldKey ? { ...field, key: newKey } : field,
  );
  const nextRows = props.rows.map((row) => {
    if (!row.source?.startsWith("input.")) return row;
    const parts = row.source.split(".");
    if (parts[1] !== oldKey) return row;
    parts[1] = newKey;
    return { ...row, source: parts.join(".") };
  });
  emitState(nextRows, nextInputs, props.blankFields);
}

function applyAllSuggestions() {
  if (props.disabled || unassignedSuggestions.value.length === 0) return;
  const byTarget = new Map(
    unassignedSuggestions.value.map(({ entry, top }) => [entry.row.target, top.path]),
  );
  const nextRows = props.rows.map((row) => {
    const suggested = byTarget.get(row.target);
    if (!suggested) return row;
    const next = withSource(row, suggested);
    delete next.pendingData;
    return next;
  });
  const nextBlanks = props.blankFields.filter((target) => !byTarget.has(target));
  emitState(nextRows, props.inputFields, nextBlanks);
  bulkNotice.value = `Applied ${byTarget.size} suggested ${byTarget.size === 1 ? "mapping" : "mappings"}. Review them and save when ready.`;
}

function markUnassignedAsBlank() {
  if (props.disabled || props.fileType !== "pdf_form") return;
  const toBlank = rowEntries.value
    .filter((entry) => !entry.row.unused && entry.fieldKind === "unassigned")
    .map((entry) => entry.row.target);
  if (toBlank.length === 0) return;
  const nextBlanks = [...new Set([...props.blankFields, ...toBlank])];
  emitState(props.rows, props.inputFields, nextBlanks);
  bulkNotice.value = `Marked ${toBlank.length} unassigned ${toBlank.length === 1 ? "field" : "fields"} as blank.`;
}

async function importFile(event: Event) {
  const input = event.target;
  if (!(input instanceof HTMLInputElement)) return;
  const file = input.files?.[0];
  if (!file) return;
  importMessage.value = "";
  importError.value = "";
  try {
    if (file.size > 2 * 1024 * 1024) {
      throw new Error("Mapping JSON files cannot exceed 2 MB.");
    }
    const raw: unknown = JSON.parse(await file.text());
    const result = importTemplateConfiguration(
      raw,
      props.rows,
      props.inputFields,
      props.blankFields,
      props.catalogue,
      props.purpose,
      props.fileType,
    );
    emitState(result.rows, result.inputs, result.blankFields);
    const parts = [
      `${result.addedMappings} ${result.addedMappings === 1 ? "mapping" : "mappings"}`,
      ...(result.addedInputs > 0
        ? [`${result.addedInputs} ${result.addedInputs === 1 ? "question" : "questions"}`]
        : []),
      ...(result.addedBlanks > 0
        ? [`${result.addedBlanks} blank ${result.addedBlanks === 1 ? "field" : "fields"}`]
        : []),
    ];
    importMessage.value = `Imported ${parts.join(", ")}${result.skippedMappings > 0 ? ` (${result.skippedMappings} skipped)` : ""}. Review and click Save changes.`;
  } catch (cause) {
    importError.value =
      cause instanceof Error ? cause.message : "The mapping file could not be read.";
  } finally {
    input.value = "";
  }
}

const overflowItems = computed(() => {
  const items = [];
  if (props.fileType === "pdf_form" && counts.value.unassigned > 0) {
    items.push({
      label: `Mark ${counts.value.unassigned} unassigned as blank`,
      icon: "pi pi-minus-circle",
      command: markUnassignedAsBlank,
    });
  }
  if (props.fileType === "pdf_form") {
    items.push({
      label: "Import template JSON",
      icon: "pi pi-upload",
      command: () => importInput.value?.click(),
    });
  }
  return items;
});

function levels(row: MappingRow): string[] {
  return row.source === null ? [] : indexLabels(row.source);
}

function validItem(value: number | null | undefined): boolean {
  return value != null && Number.isInteger(value) && value >= 1;
}

function statusMessage(row: MappingRow, status: RowStatus): string | null {
  switch (status) {
    case "incomplete": {
      if (row.source === null) return "Choose the saved data field to use.";
      const labels = levels(row);
      const missing = labels.filter((_, pos) => !validItem(row.items[pos]));
      const names = missing.length > 0 ? missing : labels;
      const list = new Intl.ListFormat("en", { type: "conjunction" }).format(names);
      return names.length === 1 ? `Enter the ${list} number.` : `Enter the ${list} numbers.`;
    }
    case "unavailable":
      return `${row.source} is not available for this template source. Choose another field.`;
    case "unused":
      return "No longer in the uploaded file. Removed automatically when you save.";
    default:
      return null;
  }
}

function rowSummary(row: MappingRow, fieldKind: DocumentFieldKind): string {
  if (fieldKind === "blank") return "Leave blank";
  if (fieldKind === "unassigned") return "Not assigned";
  if (row.source === null) return "Choose saved data…";
  const friendly = optionNames.value.get(row.source);
  if (fieldKind === "input") {
    const clean = friendly?.replace(/^One-off inputs › /, "") ?? row.source;
    return `Ask: ${clean}`;
  }
  if (friendly && row.items.length > 0) {
    return `${friendly} (#${row.items.map((item) => item ?? "?").join(", #")})`;
  }
  return friendly ?? row.source;
}

function linkedInputKey(row: MappingRow): string | null {
  return row.source?.startsWith("input.") ? (row.source.split(".")[1] ?? null) : null;
}

function fieldTypeTag(meta?: RewritePdfField): string | null {
  if (!meta) return null;
  if (meta.radio) return "Radio";
  if (meta.type === "Button") return "Checkbox";
  return meta.type;
}

function ruleCount(row: MappingRow): number {
  const rules = row.rules;
  if (!rules) return 0;
  let total = 0;
  if (rules.format && rules.format !== "raw") total += 1;
  if (rules.contains) total += 1;
  if (rules.when) total += 1;
  if (rules.option_map && Object.keys(rules.option_map).length > 0) total += 1;
  return total;
}

function setBlankIfMissing(index: number, checked: boolean) {
  const current = props.rows[index];
  if (!current) return;
  const nextRules = { ...current.rules };
  if (checked) nextRules.blank_if_missing = true;
  else delete nextRules.blank_if_missing;
  const next: MappingRow = { ...current };
  if (Object.keys(nextRules).length > 0) next.rules = nextRules;
  else delete next.rules;
  updateRow(index, next);
}

const filteredWordCatalogue = computed(() => {
  const q = wordRefSearch.value.trim().toLowerCase();
  return allGroups.value
    .map((group) => ({
      label: group.label,
      items: q
        ? group.items.filter(
            (item) =>
              item.label.toLowerCase().includes(q) ||
              item.path.toLowerCase().includes(q) ||
              group.label.toLowerCase().includes(q),
          )
        : group.items,
    }))
    .filter((group) => group.items.length > 0);
});

async function copyWordTag(path: string) {
  const tag = `{{ ${path} }}`;
  try {
    await navigator.clipboard?.writeText(tag);
    copiedPlaceholder.value = path;
    setTimeout(() => {
      if (copiedPlaceholder.value === path) copiedPlaceholder.value = "";
    }, 1800);
  } catch {
    copiedPlaceholder.value = "";
  }
}

const filterTabs = computed(() => {
  const base: { value: FilterStatus; label: string; count: number; dot: string }[] = [
    { value: "all", label: "All", count: counts.value.all, dot: "bg-surface-400" },
    { value: "unassigned", label: "Unassigned", count: counts.value.unassigned, dot: "bg-amber-500" },
    { value: "data", label: "Saved data", count: counts.value.data, dot: "bg-emerald-600" },
    { value: "input", label: "Ask user", count: counts.value.input, dot: "bg-navy-700" },
  ];
  if (props.fileType === "pdf_form") {
    base.push({ value: "blank", label: "Blank", count: counts.value.blank, dot: "bg-surface-300" });
  }
  if (counts.value.attention > 0) {
    base.push({
      value: "attention",
      label: "Needs attention",
      count: counts.value.attention,
      dot: "bg-red-600",
    });
  }
  return base;
});

function microMarkClass(fieldKind: DocumentFieldKind, needsAttention: boolean): string {
  if (needsAttention) return "bg-red-600";
  if (fieldKind === "data") return "bg-emerald-600";
  if (fieldKind === "input") return "bg-navy-700";
  if (fieldKind === "blank") return "bg-surface-300";
  return "bg-amber-500";
}

function summaryBadgeClass(fieldKind: DocumentFieldKind, needsAttention: boolean): string {
  if (needsAttention) {
    return "border-red-200 bg-red-50 text-red-700 dark:border-red-800/60 dark:bg-red-950/40 dark:text-red-300";
  }
  if (fieldKind === "data") {
    return "border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-800/60 dark:bg-emerald-950/40 dark:text-emerald-300";
  }
  if (fieldKind === "input") return "border-surface-300 bg-surface-100 text-surface-900";
  if (fieldKind === "blank") return "border-surface-200 bg-surface-50 text-surface-500";
  return "border-amber-200 bg-amber-50 text-amber-800 dark:border-amber-800/60 dark:bg-amber-950/40 dark:text-amber-200";
}
</script>

<template>
  <div class="space-y-4">
    <input
      ref="importInput"
      type="file"
      accept=".json,application/json"
      class="hidden"
      :disabled="disabled || loading"
      @change="importFile"
    />

    <!-- ─── FIELD MAPPINGS TAB ─────────────────────────────────────────────── -->
    <template v-if="mode === 'data'">
      <Message v-if="error" severity="error" :closable="false">{{ error }}</Message>
      <div v-else-if="loading" class="space-y-2.5" aria-busy="true">
        <Skeleton height="3rem" border-radius="2px" />
        <Skeleton v-for="placeholder in 4" :key="placeholder" height="3.25rem" border-radius="2px" />
      </div>

      <template v-else>
        <!-- Progress & status filter bar -->
        <section
          v-if="rows.length > 0"
          class="overflow-hidden rounded-[2px] border border-surface-200 bg-surface-0"
        >
          <div class="flex flex-wrap items-center gap-px border-b border-surface-200 bg-surface-200">
            <button
              v-for="tab in filterTabs"
              :key="tab.value"
              type="button"
              class="flex min-w-24 flex-1 cursor-pointer items-center justify-between gap-2 border-none px-3 py-2 text-left transition-colors"
              :class="
                statusFilter === tab.value
                  ? 'bg-surface-0 font-semibold text-surface-900'
                  : 'bg-surface-50 text-surface-600 hover:bg-surface-0'
              "
              @click="statusFilter = tab.value"
            >
              <span class="flex items-center gap-1.5 text-xs">
                <span class="h-1.5 w-1.5 shrink-0" :class="tab.dot" />
                {{ tab.label }}
              </span>
              <span class="text-xs font-bold tabular-nums">{{ tab.count }}</span>
            </button>
          </div>

          <!-- Search, page filter & bulk actions -->
          <div class="flex flex-wrap items-center justify-between gap-2 bg-surface-50 px-3 py-2">
            <div class="flex min-w-0 flex-1 flex-wrap items-center gap-2">
              <div class="relative min-w-44 flex-1 sm:max-w-72">
                <i
                  class="pi pi-search pointer-events-none absolute top-1/2 left-2.5 -translate-y-1/2 text-xs text-surface-400"
                  aria-hidden="true"
                />
                <InputText
                  :id="`${id}-search`"
                  v-model="search"
                  placeholder="Find field or mapping..."
                  aria-label="Find a document field"
                  autocomplete="off"
                  size="small"
                  class="w-full pl-8!"
                />
              </div>

              <div
                v-if="fileType === 'pdf_form' && availablePages.length > 1"
                class="flex flex-wrap items-center gap-1"
                role="group"
                aria-label="Filter by PDF page"
              >
                <button
                  type="button"
                  class="cursor-pointer rounded border px-2 py-1 text-xs font-medium transition-colors"
                  :class="
                    activePage == null
                      ? 'border-surface-900 bg-surface-900 text-surface-0'
                      : 'border-surface-200 bg-surface-0 text-surface-600 hover:bg-surface-100'
                  "
                  @click="emit('update:activePage', null)"
                >
                  All pages
                </button>
                <button
                  v-for="p in availablePages"
                  :key="p"
                  type="button"
                  class="cursor-pointer rounded border px-2 py-1 text-xs font-medium tabular-nums transition-colors"
                  :class="
                    activePage === p
                      ? 'border-surface-900 bg-surface-900 text-surface-0'
                      : 'border-surface-200 bg-surface-0 text-surface-600 hover:bg-surface-100'
                  "
                  @click="emit('update:activePage', p)"
                >
                  P{{ p }}
                </button>
              </div>
            </div>

            <div class="flex shrink-0 items-center gap-1.5">
              <Button
                v-if="unassignedSuggestions.length > 0"
                :label="`Apply ${unassignedSuggestions.length} suggestions`"
                icon="pi pi-sparkles"
                size="small"
                severity="secondary"
                outlined
                :disabled="disabled"
                @click="applyAllSuggestions"
              />
              <Button
                v-if="overflowItems.length > 0"
                icon="pi pi-ellipsis-h"
                aria-label="More mapping actions"
                size="small"
                severity="secondary"
                outlined
                :disabled="disabled"
                @click="(event) => toolsMenu?.toggle(event)"
              />
              <Menu ref="toolsMenu" :model="overflowItems" popup />
            </div>
          </div>
        </section>

        <Message
          v-if="bulkNotice"
          severity="info"
          closable
          @close="bulkNotice = ''"
        >
          {{ bulkNotice }}
        </Message>
        <Message
          v-if="importMessage"
          severity="info"
          closable
          @close="importMessage = ''"
        >
          {{ importMessage }}
        </Message>
        <Message
          v-if="importError"
          severity="error"
          closable
          @close="importError = ''"
        >
          {{ importError }}
        </Message>

        <!-- Word template variable cheatsheet -->
        <section
          v-if="fileType === 'docx'"
          class="rounded-[2px] border border-surface-200 bg-surface-0"
        >
          <button
            type="button"
            class="flex w-full cursor-pointer items-center justify-between border-none bg-surface-50 px-3.5 py-2.5 text-left hover:bg-surface-100"
            @click="wordRefOpen = !wordRefOpen"
          >
            <span class="flex items-center gap-2 text-xs font-semibold text-surface-900">
              <i class="pi pi-book text-surface-500" aria-hidden="true" />
              Available Word placeholders ({{ catalogue.length }} saved fields)
            </span>
            <i
              :class="wordRefOpen ? 'pi pi-chevron-up' : 'pi pi-chevron-down'"
              class="text-xs text-surface-500"
              aria-hidden="true"
            />
          </button>
          <div v-if="wordRefOpen" class="space-y-3 border-t border-surface-200 p-3">
            <p class="m-0 text-xs text-surface-500">
              Word templates can use these placeholders directly inside the document (for example
              <code class="rounded-[2px] bg-surface-100 px-1 py-0.5 text-surface-700"
                >&#123;&#123; policy.policy_number &#125;&#125;</code
              >). Click any item to copy its tag.
            </p>
            <InputText
              v-model="wordRefSearch"
              placeholder="Search available Word fields..."
              size="small"
              class="w-full"
            />
            <div class="max-h-64 space-y-3 overflow-y-auto pr-1">
              <div v-for="group in filteredWordCatalogue" :key="group.label" class="space-y-1">
                <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
                  {{ group.label }}
                </div>
                <div class="grid gap-1 sm:grid-cols-2">
                  <button
                    v-for="item in group.items"
                    :key="item.path"
                    type="button"
                    class="flex cursor-pointer items-center justify-between gap-2 rounded-[2px] border border-surface-200 bg-surface-0 px-2.5 py-1.5 text-left text-xs hover:bg-surface-50"
                    @click="copyWordTag(item.path)"
                  >
                    <span class="min-w-0 truncate font-medium text-surface-900">
                      {{ item.label }}
                    </span>
                    <span class="shrink-0 text-[11px] text-surface-500">
                      {{ copiedPlaceholder === item.path ? "Copied!" : item.path }}
                    </span>
                  </button>
                </div>
              </div>
            </div>
          </div>
        </section>

        <!-- Empty state -->
        <div
          v-if="rows.length === 0"
          class="rounded-[2px] border border-surface-200 bg-surface-50 px-4 py-8 text-center"
        >
          <p class="m-0 text-sm font-medium text-surface-700">
            {{
              fileType === "docx"
                ? "This Word file has no extra variables that require mapping."
                : "This PDF has no fillable fields."
            }}
          </p>
          <p v-if="fileType === 'docx'" class="m-0 mt-1 text-xs text-surface-500">
            Standard placeholders like <code class="bg-surface-100 px-1">&#123;&#123; policy.policy_number &#125;&#125;</code>
            fill automatically. Open the placeholder reference above to copy available fields.
          </p>
        </div>

        <!-- Unified field list -->
        <div
          v-else-if="visibleEntries.length === 0"
          class="rounded-[2px] border border-surface-200 bg-surface-50 px-4 py-6 text-center text-xs text-surface-500"
        >
          No fields match this filter.
          <button
            type="button"
            class="ml-2 cursor-pointer border-none bg-transparent p-0 text-xs font-semibold text-surface-700 underline"
            @click="
              search = '';
              statusFilter = 'all';
              emit('update:activePage', null);
            "
          >
            Reset filters
          </button>
        </div>

        <ul v-else class="m-0 list-none space-y-1.5 p-0">
          <li
            v-for="{ row, index, fieldKind, status, meta, needsAttention } in visibleEntries"
            :key="row.target"
            :ref="(el) => setRowRef(row.target, el)"
            class="rounded-[2px] border bg-surface-0 transition-colors"
            :class="[
              expandedTarget === row.target
                ? 'border-surface-900 ring-1 ring-surface-900/10'
                : hoveredField === row.target
                  ? 'border-primary'
                  : needsAttention
                    ? 'border-red-300'
                    : 'border-surface-200',
            ]"
            @mouseenter="emit('hover-field', row.target)"
            @mouseleave="emit('hover-field', null)"
          >
            <!-- Compact Scannable Header -->
            <div
              class="flex flex-wrap items-center justify-between gap-2 px-3 py-2.5"
              :class="expandedTarget === row.target ? 'border-b border-surface-200 bg-surface-50' : 'cursor-pointer hover:bg-surface-50'"
              @click="selectRow(row.target)"
            >
              <div class="flex min-w-0 flex-1 items-start gap-2.5">
                <span
                  class="mt-1.5 h-1.5 w-1.5 shrink-0"
                  :class="microMarkClass(fieldKind, needsAttention)"
                />
                <div class="min-w-0 flex-1">
                  <div class="flex flex-wrap items-center gap-1.5">
                    <span class="break-words text-sm font-semibold text-surface-900">
                      {{ humanizeFieldName(row.target) }}
                    </span>
                    <span
                      v-if="fieldTypeTag(meta)"
                      class="rounded-[2px] border border-surface-200 bg-surface-100 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-surface-600"
                    >
                      {{ fieldTypeTag(meta) }}
                    </span>
                    <span
                      v-if="meta?.pages.length"
                      class="text-[11px] tabular-nums text-surface-400"
                    >
                      P{{ meta.pages.join(",") }}
                    </span>
                    <i
                      v-if="meta?.warnings.length"
                      class="pi pi-exclamation-triangle text-xs text-amber-600"
                      :title="meta.warnings.join(' ')"
                      aria-hidden="true"
                    />
                  </div>
                  <div
                    v-if="humanizeFieldName(row.target) !== row.target"
                    class="truncate text-[11px] text-surface-400"
                  >
                    {{ row.target }}
                  </div>
                </div>
              </div>

              <div class="flex shrink-0 flex-wrap items-center gap-1.5" @click.stop>
                <!-- 1-click suggestion shortcut right on unassigned rows -->
                <Button
                  v-if="
                    fieldKind === 'unassigned' &&
                    expandedTarget !== row.target &&
                    suggestions.get(row.target)?.[0]
                  "
                  :label="`Use ${suggestions.get(row.target)![0]!.label.split(' › ').pop()}`"
                  :title="`Map to ${suggestions.get(row.target)![0]!.label}`"
                  icon="pi pi-sparkles"
                  size="small"
                  severity="secondary"
                  outlined
                  :disabled="disabled"
                  @click="quickAcceptSuggestion(index, suggestions.get(row.target)![0]!.path)"
                />

                <button
                  type="button"
                  class="inline-flex max-w-60 cursor-pointer items-center gap-1.5 truncate rounded-[2px] border px-2 py-0.5 text-xs font-medium"
                  :class="summaryBadgeClass(fieldKind, needsAttention)"
                  @click="selectRow(row.target)"
                >
                  <span class="truncate">{{ rowSummary(row, fieldKind) }}</span>
                  <i
                    :class="expandedTarget === row.target ? 'pi pi-chevron-up' : 'pi pi-chevron-down'"
                    class="text-[10px] opacity-70"
                    aria-hidden="true"
                  />
                </button>
              </div>
            </div>

            <!-- Inline Configuration Panel -->
            <div v-if="expandedTarget === row.target" class="space-y-3 p-3.5">
              <Message
                v-for="warning in meta?.warnings ?? []"
                :key="warning"
                severity="warn"
                :closable="false"
              >
                {{ warning }}
              </Message>

              <p v-if="statusMessage(row, status)" class="m-0 flex items-start gap-1.5 text-xs text-red-600">
                <i class="pi pi-exclamation-circle mt-0.5" aria-hidden="true" />
                <span>{{ statusMessage(row, status) }}</span>
              </p>

              <!-- 1. Assignment Mode Bar -->
              <div v-if="!row.unused" class="space-y-1.5">
                <span class="block text-[11px] font-semibold uppercase tracking-wider text-surface-500">
                  How should this field be filled?
                </span>
                <div
                  class="inline-flex flex-wrap overflow-hidden rounded border border-surface-300 bg-surface-100 p-0.5"
                  role="group"
                  :aria-label="`How to fill ${row.target}`"
                >
                  <button
                    v-if="meta?.type !== 'Signature'"
                    type="button"
                    class="cursor-pointer rounded-[3px] border-none px-2.5 py-1 text-xs font-medium transition-colors"
                    :class="
                      fieldKind === 'data'
                        ? 'bg-surface-0 text-surface-900 shadow-xs'
                        : 'bg-transparent text-surface-600 hover:text-surface-900'
                    "
                    :disabled="disabled"
                    @click="assign(row, 'data')"
                  >
                    Saved data
                  </button>
                  <button
                    v-if="meta?.type !== 'Signature'"
                    type="button"
                    class="cursor-pointer rounded-[3px] border-none px-2.5 py-1 text-xs font-medium transition-colors"
                    :class="
                      fieldKind === 'input'
                        ? 'bg-surface-0 text-surface-900 shadow-xs'
                        : 'bg-transparent text-surface-600 hover:text-surface-900'
                    "
                    :disabled="disabled || (fieldKind !== 'input' && inputFields.length >= MAX_INPUT_FIELDS)"
                    @click="assign(row, 'input')"
                  >
                    Ask user
                  </button>
                  <button
                    v-if="fileType === 'pdf_form'"
                    type="button"
                    class="cursor-pointer rounded-[3px] border-none px-2.5 py-1 text-xs font-medium transition-colors"
                    :class="
                      fieldKind === 'blank'
                        ? 'bg-surface-0 text-surface-900 shadow-xs'
                        : 'bg-transparent text-surface-600 hover:text-surface-900'
                    "
                    :disabled="disabled"
                    @click="assign(row, 'blank')"
                  >
                    Leave blank
                  </button>
                  <button
                    type="button"
                    class="cursor-pointer rounded-[3px] border-none px-2.5 py-1 text-xs font-medium transition-colors"
                    :class="
                      fieldKind === 'unassigned'
                        ? 'bg-surface-0 text-surface-900 shadow-xs'
                        : 'bg-transparent text-surface-600 hover:text-surface-900'
                    "
                    :disabled="disabled"
                    @click="assign(row, 'unassigned')"
                  >
                    Not assigned
                  </button>
                </div>
              </div>

              <!-- 2a. SAVED DATA CONFIG -->
              <div v-if="fieldKind === 'data' && !row.unused" class="space-y-3">
                <div>
                  <label
                    :for="`${id}-${index}-source`"
                    class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                  >
                    Policy / account data field
                  </label>
                  <Select
                    :model-value="row.source"
                    :options="dataGroups"
                    option-group-label="label"
                    option-group-children="items"
                    option-label="label"
                    option-value="path"
                    :filter-fields="['label', 'path']"
                    filter
                    filter-placeholder="Search fields (e.g. policy number, deductible, address)..."
                    show-clear
                    scroll-height="22rem"
                    size="small"
                    :input-id="`${id}-${index}-source`"
                    :disabled="disabled"
                    class="w-full"
                    @update:model-value="setDataSource(index, $event)"
                  >
                    <template #value="{ value }">
                      <span v-if="value && optionNames.has(value)" class="text-sm text-surface-900">
                        {{ optionNames.get(value) }}
                      </span>
                      <span v-else class="text-sm text-surface-500">Choose a saved field...</span>
                    </template>
                    <template #option="{ option }">
                      <div class="min-w-0">
                        <div class="text-sm text-surface-900">{{ option.label }}</div>
                        <div class="break-all text-[11px] text-surface-400">{{ option.path }}</div>
                      </div>
                    </template>
                  </Select>
                </div>

                <!-- Suggested matches -->
                <div
                  v-if="suggestions.get(row.target)?.length && row.source === null"
                  class="flex flex-wrap items-center gap-1.5"
                >
                  <span class="text-xs text-surface-500">Suggested:</span>
                  <Button
                    v-for="suggestion in suggestions.get(row.target)"
                    :key="suggestion.path"
                    :label="suggestion.label"
                    icon="pi pi-sparkles"
                    size="small"
                    severity="secondary"
                    outlined
                    :disabled="disabled"
                    @click="setDataSource(index, suggestion.path)"
                  />
                </div>

                <!-- Repeater index & blank_if_missing inline -->
                <div
                  v-if="levels(row).length > 0"
                  class="flex flex-wrap items-center gap-3 rounded-[2px] border border-surface-200 bg-surface-50 px-3 py-2"
                >
                  <div
                    v-for="(level, position) in levels(row)"
                    :key="position"
                    class="flex items-center gap-2"
                  >
                    <label
                      :for="`${id}-${index}-item-${position}`"
                      class="text-xs font-medium text-surface-700"
                    >
                      {{ level }} #
                    </label>
                    <InputNumber
                      :model-value="row.items[position] ?? null"
                      :min="1"
                      :max="99"
                      :use-grouping="false"
                      :max-fraction-digits="0"
                      size="small"
                      :input-id="`${id}-${index}-item-${position}`"
                      :aria-label="`${level} number for ${row.target}`"
                      :disabled="disabled"
                      class="w-20"
                      input-class="w-full text-center"
                      @update:model-value="updateRow(index, withItem(row, position, $event ?? null))"
                    />
                  </div>
                  <label
                    v-if="fileType === 'pdf_form'"
                    class="flex items-center gap-2 text-xs text-surface-700"
                  >
                    <Checkbox
                      :model-value="row.rules?.blank_if_missing ?? false"
                      binary
                      :disabled="disabled"
                      @update:model-value="setBlankIfMissing(index, $event)"
                    />
                    Leave blank if this row doesn't exist
                  </label>
                </div>

                <!-- Single clean formatting & rules toggle (no double accordion!) -->
                <div v-if="fileType === 'pdf_form' && row.source !== null" class="space-y-2">
                  <button
                    type="button"
                    class="inline-flex cursor-pointer items-center gap-1.5 border-none bg-transparent p-0 text-xs font-semibold text-surface-700 hover:text-surface-900 hover:underline"
                    @click="toggleRules(row.target)"
                  >
                    <i
                      :class="rulesOpen.has(row.target) ? 'pi pi-chevron-down' : 'pi pi-chevron-right'"
                      class="text-[10px]"
                      aria-hidden="true"
                    />
                    Formatting &amp; display rules
                    <span
                      v-if="ruleCount(row) > 0"
                      class="rounded-[2px] bg-surface-200 px-1.5 py-0.5 text-[10px] font-semibold text-surface-700"
                    >
                      {{ ruleCount(row) }} active
                    </span>
                  </button>
                  <RewritePdfMappingRules
                    v-if="rulesOpen.has(row.target)"
                    inline
                    hide-blank-if-missing
                    :model-value="row.rules ?? {}"
                    :pdf-field="meta"
                    :source-type="sourceTypes.get(row.source)"
                    :repeated="row.source.includes('[]')"
                    :catalogue="catalogue"
                    :purpose="purpose"
                    :disabled="disabled"
                    @update:model-value="updateRow(index, { ...row, rules: $event })"
                  />
                </div>
              </div>

              <!-- 2b. ASK USER CONFIG (Supports linking to existing questions / Contact sub-parts!) -->
              <div v-else-if="fieldKind === 'input' && !row.unused" class="space-y-3">
                <div class="flex flex-wrap items-end gap-2">
                  <div class="min-w-48 flex-1">
                    <label
                      :for="`${id}-${index}-input-bind`"
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      Linked question / contact field
                    </label>
                    <Select
                      :input-id="`${id}-${index}-input-bind`"
                      :model-value="row.source"
                      :options="inputBindings"
                      option-label="label"
                      option-value="path"
                      filter
                      size="small"
                      placeholder="Choose a question..."
                      :disabled="disabled"
                      class="w-full"
                      @update:model-value="bindToExistingInput(index, $event)"
                    />
                  </div>
                  <Button
                    label="New question"
                    icon="pi pi-plus"
                    size="small"
                    severity="secondary"
                    outlined
                    :disabled="disabled || inputFields.length >= MAX_INPUT_FIELDS"
                    @click="createAndBindNewInput(index)"
                  />
                  <Button
                    label="New contact"
                    icon="pi pi-address-book"
                    size="small"
                    severity="secondary"
                    outlined
                    :disabled="disabled || inputFields.length >= MAX_INPUT_FIELDS"
                    @click="createAndBindNewInput(index, 'entity')"
                  />
                </div>

                <!-- Inline quick-edit of the linked question -->
                <div
                  v-if="linkedInputKey(row) && inputsByKey.has(linkedInputKey(row)!)"
                  class="space-y-3 rounded-[2px] border border-surface-200 bg-surface-50 p-3"
                >
                  <div class="flex flex-wrap items-center justify-between gap-2">
                    <span class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
                      Quick-edit question settings
                    </span>
                    <button
                      type="button"
                      class="cursor-pointer border-none bg-transparent p-0 text-xs font-semibold text-surface-700 hover:text-surface-900 hover:underline"
                      @click="emit('open-inputs-tab')"
                    >
                      Edit layout &amp; preview in Generation Form →
                    </button>
                  </div>
                  <div class="grid gap-3 sm:grid-cols-3">
                    <div>
                      <label class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500">
                        Label
                      </label>
                      <InputText
                        :model-value="inputsByKey.get(linkedInputKey(row)!)!.field.label"
                        size="small"
                        class="w-full"
                        :disabled="disabled"
                        @update:model-value="
                          updateLinkedInput(linkedInputKey(row)!, { label: $event ?? '' })
                        "
                      />
                    </div>
                    <div>
                      <label class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500">
                        Type
                      </label>
                      <Select
                        :model-value="inputsByKey.get(linkedInputKey(row)!)!.field.type"
                        :options="REWRITE_DOCUMENT_INPUT_TYPES"
                        option-label="label"
                        option-value="value"
                        size="small"
                        class="w-full"
                        :disabled="disabled"
                        @update:model-value="
                          updateLinkedInput(linkedInputKey(row)!, { type: $event })
                        "
                      />
                    </div>
                    <div>
                      <label class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500">
                        Section
                      </label>
                      <datalist :id="`${id}-quick-sections`">
                        <option v-for="sec in existingInputSections" :key="sec" :value="sec" />
                      </datalist>
                      <InputText
                        :model-value="
                          quickSectionDrafts[linkedInputKey(row)!] ??
                          (inputsByKey.get(linkedInputKey(row)!)!.field.section ?? '')
                        "
                        :list="`${id}-quick-sections`"
                        placeholder="e.g. Certificate holder"
                        size="small"
                        class="w-full"
                        :disabled="disabled"
                        @update:model-value="
                          (val) =>
                            (quickSectionDrafts = {
                              ...quickSectionDrafts,
                              [linkedInputKey(row)!]: val ?? '',
                            })
                        "
                        @blur="commitQuickSection(linkedInputKey(row)!)"
                        @keyup.enter="commitQuickSection(linkedInputKey(row)!)"
                      />
                    </div>
                  </div>
                  <div class="flex flex-wrap items-center gap-4">
                    <label class="flex items-center gap-2 text-xs text-surface-700">
                      <Checkbox
                        :model-value="inputsByKey.get(linkedInputKey(row)!)!.field.required"
                        binary
                        :disabled="disabled"
                        @update:model-value="
                          updateLinkedInput(linkedInputKey(row)!, { required: $event })
                        "
                      />
                      Required when generating
                    </label>
                    <label
                      v-if="inputsByKey.get(linkedInputKey(row)!)!.field.type === 'text'"
                      class="flex items-center gap-2 text-xs text-surface-700"
                    >
                      <Checkbox
                        :model-value="inputsByKey.get(linkedInputKey(row)!)!.field.sensitive"
                        binary
                        :disabled="disabled"
                        @update:model-value="
                          updateLinkedInput(linkedInputKey(row)!, { sensitive: $event })
                        "
                      />
                      Hide while typing
                    </label>
                  </div>
                  <div v-if="fileType === 'pdf_form' && row.source !== null" class="space-y-2 border-t border-surface-200 pt-2.5">
                    <button
                      type="button"
                      class="inline-flex cursor-pointer items-center gap-1.5 border-none bg-transparent p-0 text-xs font-semibold text-surface-700 hover:text-surface-900 hover:underline"
                      @click="toggleRules(row.target)"
                    >
                      <i
                        :class="rulesOpen.has(row.target) ? 'pi pi-chevron-down' : 'pi pi-chevron-right'"
                        class="text-[10px]"
                        aria-hidden="true"
                      />
                      Formatting &amp; display rules
                      <span
                        v-if="ruleCount(row) > 0"
                        class="rounded-[2px] bg-surface-200 px-1.5 py-0.5 text-[10px] font-semibold text-surface-700"
                      >
                        {{ ruleCount(row) }} active
                      </span>
                    </button>
                    <RewritePdfMappingRules
                      v-if="rulesOpen.has(row.target)"
                      inline
                      hide-blank-if-missing
                      :model-value="row.rules ?? {}"
                      :pdf-field="meta"
                      :source-type="
                        inputsByKey.get(linkedInputKey(row)!)?.field.type === 'date'
                          ? 'date'
                          : inputsByKey.get(linkedInputKey(row)!)?.field.type === 'number'
                            ? 'number'
                            : inputsByKey.get(linkedInputKey(row)!)?.field.type === 'checkbox'
                              ? 'boolean'
                              : 'string'
                      "
                      :repeated="false"
                      :catalogue="catalogue"
                      :purpose="purpose"
                      :disabled="disabled"
                      @update:model-value="updateRow(index, { ...row, rules: $event })"
                    />
                  </div>
                </div>
              </div>

              <!-- 2c. LEAVE BLANK -->
              <p v-else-if="fieldKind === 'blank'" class="m-0 text-xs text-surface-500">
                This box will always be cleared when the document is generated (including any
                default value stored in the PDF).
              </p>

              <!-- 2d. UNASSIGNED WITH SUGGESTIONS -->
              <div
                v-else-if="fieldKind === 'unassigned' && !row.unused"
                class="space-y-2 text-xs text-surface-500"
              >
                <p class="m-0">
                  {{
                    meta?.type === "Signature"
                      ? "Signature fields cannot be filled automatically. Choose Leave blank to keep this area clear for manual signing."
                      : "Choose Saved data to pull from the policy automatically, Ask user to prompt staff when generating, or Leave blank."
                  }}
                </p>
                <div
                  v-if="suggestions.get(row.target)?.length"
                  class="flex flex-wrap items-center gap-1.5 pt-1"
                >
                  <span class="font-medium text-surface-700">Quick match:</span>
                  <Button
                    v-for="suggestion in suggestions.get(row.target)"
                    :key="suggestion.path"
                    :label="suggestion.label"
                    icon="pi pi-sparkles"
                    size="small"
                    severity="secondary"
                    outlined
                    :disabled="disabled"
                    @click="quickAcceptSuggestion(index, suggestion.path)"
                  />
                </div>
              </div>
            </div>
          </li>
        </ul>
      </template>
    </template>

    <!-- ─── GENERATION FORM (USER INPUTS) TAB ─────────────────────────────── -->
    <template v-else>
      <div class="flex flex-wrap items-center justify-between gap-2">
        <p class="m-0 text-sm text-surface-700">
          Organize the questions staff fill in when generating this document.
        </p>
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

      <div
        v-if="showPreview"
        class="rounded-[2px] border border-surface-200 bg-surface-0 p-4"
      >
        <p class="mt-0 text-xs text-surface-500">
          Layout preview only. No answers are entered or saved here.
        </p>
        <RewriteDocumentInputs :fields="inputFields" :model-value="{}" preview />
      </div>

      <RewriteTemplateInputFieldsEditor
        v-else
        :model-value="inputFields"
        :disabled="disabled"
        :used-by-map="usedByMap"
        collapsible
        :id-prefix="`${id}-questions`"
        @update:model-value="setInputs"
        @rename-key="renameInputKey"
      />
    </template>
  </div>
</template>
