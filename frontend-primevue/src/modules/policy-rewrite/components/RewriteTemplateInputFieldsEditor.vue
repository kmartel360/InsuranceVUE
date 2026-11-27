<script setup lang="ts">
import { computed, ref, useId } from "vue";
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
import {
  groupInputFields,
  inputFieldProblems,
  MAX_INPUT_FIELDS,
  moveInputFieldToSection,
  moveInputSection,
  newInputField,
  normalizeSectionName,
  renameInputSection,
  suggestInputKey,
  withInputType,
} from "../services/documentTemplateEditor";

const props = defineProps<{
  modelValue: RewriteDocumentInputField[];
  disabled?: boolean;
  simple?: boolean;
  collapsible?: boolean;
  usedByMap?: Record<string, string[]>;
  idPrefix?: string;
}>();
const emit = defineEmits<{
  "update:modelValue": [fields: RewriteDocumentInputField[]];
}>();

const listId = useId();
const problems = computed(() => inputFieldProblems(props.modelValue));
const atLimit = computed(() => props.modelValue.length >= MAX_INPUT_FIELDS);

// Track expanded cards by stable key (or fallback index for newly added keyless fields).
const expandedIds = ref<Set<string>>(new Set());
// Draft empty sections created by "+ Add section" before a question is dropped into them.
const draftEmptySections = ref<string[]>([]);
const addingSection = ref(false);
const newSectionName = ref("");

// Inline section header rename state.
const renamingSection = ref<string | null>(null);
const renameDraft = ref("");

// Local per-field section text drafts so typing a section name never jumps the card mid-keystroke.
const sectionDrafts = ref<Record<string, string>>({});

// Drag-and-drop state (questions & sections).
const draggingFieldIndex = ref<number | null>(null);
const fieldDropTarget = ref<{
  section: string;
  position: number;
  placement: "before" | "after" | "empty";
  targetIndex?: number;
} | null>(null);

const draggingSection = ref<string | null>(null);
const sectionDropTarget = ref<{ index: number; placement: "before" | "after" } | null>(null);

const groups = computed(() => groupInputFields(props.modelValue, draftEmptySections.value));

const existingSections = computed(() => {
  const seen = new Set<string>();
  for (const group of groups.value) {
    if (group.section) seen.add(group.section);
  }
  return [...seen];
});

const typeLabel = (type: RewriteDocumentInputType) =>
  REWRITE_DOCUMENT_INPUT_TYPES.find((item) => item.value === type)?.label ?? type;

const fieldStableId = (field: RewriteDocumentInputField, index: number) =>
  field.key ? `key:${field.key}` : `idx:${index}`;

const inputId = (index: number, part: string) =>
  `${props.idPrefix ?? "rewrite-input"}-${index}-${part}`;
const displayName = (field: RewriteDocumentInputField, index: number) =>
  field.label.trim() || `input ${index + 1}`;

function isExpanded(field: RewriteDocumentInputField, index: number): boolean {
  if (!props.collapsible) return true;
  if (Object.keys(problems.value[index] ?? {}).length > 0) return true;
  return expandedIds.value.has(fieldStableId(field, index));
}

function toggleExpanded(field: RewriteDocumentInputField, index: number) {
  if (!props.collapsible) return;
  const id = fieldStableId(field, index);
  const next = new Set(expandedIds.value);
  if (next.has(id)) next.delete(id);
  else next.add(id);
  expandedIds.value = next;
}

function wordExample(field: RewriteDocumentInputField): string {
  return field.type === "entity" ? `{{ input.${field.key}.name }}` : `{{ input.${field.key} }}`;
}

function replace(index: number, field: RewriteDocumentInputField) {
  emit(
    "update:modelValue",
    props.modelValue.map((item, position) => (position === index ? field : item)),
  );
}

function add(presetType: RewriteDocumentInputType = "text", targetSection?: string) {
  if (atLimit.value) return;
  const base = withInputType(newInputField(), presetType);
  const normalizedSection = normalizeSectionName(targetSection);
  if (normalizedSection) base.section = normalizedSection;

  const appended = [...props.modelValue, base];
  const newIndex = appended.length - 1;
  // Keep new question neatly inside its target section if that section already exists.
  const ordered = normalizedSection
    ? moveInputFieldToSection(appended, newIndex, normalizedSection)
    : appended;

  if (normalizedSection) {
    draftEmptySections.value = draftEmptySections.value.filter((s) => s !== normalizedSection);
  }
  emit("update:modelValue", ordered);
  if (props.collapsible) {
    const finalIndex = ordered.indexOf(base);
    expandedIds.value = new Set([
      ...expandedIds.value,
      fieldStableId(base, finalIndex >= 0 ? finalIndex : newIndex),
    ]);
  }
}

function remove(index: number) {
  const field = props.modelValue[index];
  if (field) {
    const nextExpanded = new Set(expandedIds.value);
    nextExpanded.delete(fieldStableId(field, index));
    expandedIds.value = nextExpanded;
  }
  emit(
    "update:modelValue",
    props.modelValue.filter((_, position) => position !== index),
  );
}

function move(index: number, offset: -1 | 1) {
  const target = index + offset;
  if (target < 0 || target >= props.modelValue.length) return;
  const fields = [...props.modelValue];
  [fields[index], fields[target]] = [fields[target], fields[index]];
  emit("update:modelValue", fields);
}

// Only an empty key is suggested, so a key that mappings already use never changes under them.
function suggestKey(index: number) {
  const field = props.modelValue[index];
  if (field.key !== "") return;
  const others = props.modelValue
    .filter((_, position) => position !== index)
    .map((item) => item.key);
  const key = suggestInputKey(field.label, others);
  if (key !== "") {
    if (props.collapsible && expandedIds.value.has(`idx:${index}`)) {
      const next = new Set(expandedIds.value);
      next.delete(`idx:${index}`);
      next.add(`key:${key}`);
      expandedIds.value = next;
    }
    replace(index, { ...field, key });
  }
}

// ─── Section Management ──────────────────────────────────────────────────────

function sectionDraftValue(field: RewriteDocumentInputField, index: number): string {
  const id = fieldStableId(field, index);
  return sectionDrafts.value[id] ?? (field.section ?? "");
}

function setSectionDraft(field: RewriteDocumentInputField, index: number, value: string) {
  const id = fieldStableId(field, index);
  sectionDrafts.value = { ...sectionDrafts.value, [id]: value };
}

function commitSectionDraft(field: RewriteDocumentInputField, index: number) {
  const id = fieldStableId(field, index);
  if (!(id in sectionDrafts.value)) return;
  const nextSection = normalizeSectionName(sectionDrafts.value[id]);
  const { [id]: _dropped, ...rest } = sectionDrafts.value;
  sectionDrafts.value = rest;

  if (nextSection === normalizeSectionName(field.section)) return;
  if (nextSection) {
    draftEmptySections.value = draftEmptySections.value.filter((s) => s !== nextSection);
  }
  emit("update:modelValue", moveInputFieldToSection(props.modelValue, index, nextSection));
}

function createEmptySection() {
  const trimmed = normalizeSectionName(newSectionName.value);
  if (!trimmed) return;
  if (!groups.value.some((group) => group.section === trimmed)) {
    draftEmptySections.value = [...draftEmptySections.value, trimmed];
  }
  newSectionName.value = "";
  addingSection.value = false;
}

function removeEmptySection(section: string) {
  draftEmptySections.value = draftEmptySections.value.filter((s) => s !== section);
}

function startRenameSection(section: string) {
  renamingSection.value = section;
  renameDraft.value = section;
}

function commitRenameSection(oldSection: string) {
  const nextName = normalizeSectionName(renameDraft.value);
  renamingSection.value = null;
  renameDraft.value = "";
  if (nextName === oldSection) return;
  // Handle empty draft section rename too.
  if (draftEmptySections.value.includes(oldSection)) {
    draftEmptySections.value = nextName
      ? draftEmptySections.value.map((s) => (s === oldSection ? nextName : s))
      : draftEmptySections.value.filter((s) => s !== oldSection);
    return;
  }
  emit("update:modelValue", renameInputSection(props.modelValue, oldSection, nextName));
}

function cancelRenameSection() {
  renamingSection.value = null;
  renameDraft.value = "";
}

function moveSectionBy(section: string, delta: -1 | 1) {
  const nonEmptyGroups = groupInputFields(props.modelValue);
  const idx = nonEmptyGroups.findIndex((group) => group.section === section);
  if (idx === -1) return;
  const target = idx + delta;
  if (target < 0 || target >= nonEmptyGroups.length) return;
  emit("update:modelValue", moveInputSection(props.modelValue, section, target));
}

// ─── Drag & Drop: Questions ──────────────────────────────────────────────────

function onFieldDragStart(event: DragEvent, index: number) {
  if (props.disabled) return;
  draggingFieldIndex.value = index;
  draggingSection.value = null;
  if (event.dataTransfer) {
    event.dataTransfer.effectAllowed = "move";
    event.dataTransfer.setData("text/plain", `field:${index}`);
  }
}

function onFieldDragOver(
  event: DragEvent,
  section: string,
  posInSection: number,
  targetIndex: number,
) {
  if (draggingFieldIndex.value === null) return;
  event.preventDefault();
  event.stopPropagation();
  if (event.dataTransfer) event.dataTransfer.dropEffect = "move";
  const el = event.currentTarget as HTMLElement | null;
  const rect = el?.getBoundingClientRect();
  const isAfter = rect ? event.clientY - rect.top > rect.height / 2 : false;
  fieldDropTarget.value = {
    section,
    position: isAfter ? posInSection + 1 : posInSection,
    placement: isAfter ? "after" : "before",
    targetIndex,
  };
}

function onEmptySectionDragOver(event: DragEvent, section: string, itemCount: number) {
  if (draggingFieldIndex.value === null) return;
  event.preventDefault();
  event.stopPropagation();
  if (event.dataTransfer) event.dataTransfer.dropEffect = "move";
  fieldDropTarget.value = {
    section,
    position: itemCount,
    placement: "empty",
  };
}

function onFieldDrop(event: DragEvent) {
  event.preventDefault();
  event.stopPropagation();
  const from = draggingFieldIndex.value;
  const target = fieldDropTarget.value;
  clearDragState();
  if (from === null || target === null || props.disabled) return;
  if (target.section) {
    draftEmptySections.value = draftEmptySections.value.filter((s) => s !== target.section);
  }
  emit(
    "update:modelValue",
    moveInputFieldToSection(props.modelValue, from, target.section, target.position),
  );
}

// ─── Drag & Drop: Sections ───────────────────────────────────────────────────

function onSectionDragStart(event: DragEvent, section: string) {
  if (props.disabled) return;
  draggingSection.value = section;
  draggingFieldIndex.value = null;
  if (event.dataTransfer) {
    event.dataTransfer.effectAllowed = "move";
    event.dataTransfer.setData("text/plain", `section:${section}`);
  }
}

function onSectionDragOver(event: DragEvent, groupIdx: number, section: string, itemCount: number) {
  if (draggingFieldIndex.value !== null) {
    onEmptySectionDragOver(event, section, itemCount);
    return;
  }
  if (draggingSection.value === null || draggingSection.value === section) return;
  event.preventDefault();
  if (event.dataTransfer) event.dataTransfer.dropEffect = "move";
  const el = event.currentTarget as HTMLElement | null;
  const rect = el?.getBoundingClientRect();
  const isAfter = rect ? event.clientY - rect.top > rect.height / 2 : false;
  sectionDropTarget.value = {
    index: groupIdx,
    placement: isAfter ? "after" : "before",
  };
}

function onSectionDrop(event: DragEvent) {
  if (draggingFieldIndex.value !== null) {
    onFieldDrop(event);
    return;
  }
  event.preventDefault();
  const fromSection = draggingSection.value;
  const target = sectionDropTarget.value;
  clearDragState();
  if (fromSection === null || target === null || props.disabled) return;

  const nonEmpty = groupInputFields(props.modelValue);
  const fromIdx = nonEmpty.findIndex((g) => g.section === fromSection);
  if (fromIdx === -1) return;
  let toIdx = target.placement === "after" ? target.index + 1 : target.index;
  if (fromIdx < toIdx) toIdx -= 1;
  emit("update:modelValue", moveInputSection(props.modelValue, fromSection, toIdx));
}

function clearDragState() {
  draggingFieldIndex.value = null;
  fieldDropTarget.value = null;
  draggingSection.value = null;
  sectionDropTarget.value = null;
}

const sectionDisplayTitle = (section: string) =>
  section || "Details for this document (unsectioned)";

const nonEmptyGroupIndex = (section: string) =>
  groupInputFields(props.modelValue).findIndex((g) => g.section === section);
const nonEmptyGroupCount = computed(() => groupInputFields(props.modelValue).length);
</script>

<template>
  <div class="space-y-4">
    <datalist :id="`${listId}-sections`">
      <option v-for="sec in existingSections" :key="sec" :value="sec" />
    </datalist>

    <p class="m-0 text-xs text-surface-500">
      Drag questions to reorder them or move them between sections. Drag a section header to
      reorder whole sections. Answers are used once and never stored; use <strong>Text</strong> for
      bank, transit, and account numbers to preserve leading zeros.
    </p>

    <div
      v-if="groups.length === 0"
      class="rounded-[2px] border border-surface-200 bg-surface-50 px-4 py-6 text-center"
    >
      <p class="m-0 text-sm font-medium text-surface-700">
        This template asks for nothing when it is generated.
      </p>
      <p class="m-0 mt-1 text-xs text-surface-500">
        Add a question (like a certificate holder contact or banking details), or assign any PDF
        field to <strong>Ask user</strong> on the Field Mappings tab.
      </p>
    </div>

    <!-- Section Groups -->
    <div v-else class="space-y-3">
      <section
        v-for="(group, groupIdx) in groups"
        :key="group.section || '__default__'"
        class="im-panel overflow-hidden transition-all"
        :class="[
          draggingSection === group.section ? 'opacity-50' : '',
          sectionDropTarget?.index === groupIdx && sectionDropTarget.placement === 'before'
            ? 'border-t-2 border-t-primary'
            : '',
          sectionDropTarget?.index === groupIdx && sectionDropTarget.placement === 'after'
            ? 'border-b-2 border-b-primary'
            : '',
          fieldDropTarget?.section === group.section && fieldDropTarget.placement === 'empty'
            ? 'border-primary ring-1 ring-primary/30'
            : '',
        ]"
        @dragover="onSectionDragOver($event, groupIdx, group.section, group.items.length)"
        @drop="onSectionDrop($event)"
      >
        <!-- Section Header Band -->
        <div
          class="im-panel-header flex-wrap px-3! py-2!"
          :draggable="!disabled && group.items.length > 0 && renamingSection !== group.section"
          @dragstart="onSectionDragStart($event, group.section)"
          @dragend="clearDragState"
        >
          <div class="flex min-w-0 flex-1 items-center gap-2">
            <span
              v-if="group.items.length > 0"
              class="cursor-grab text-surface-400 hover:text-surface-600 active:cursor-grabbing"
              title="Drag to reorder section"
              aria-hidden="true"
            >
              <i class="pi pi-bars text-xs" />
            </span>

            <div
              v-if="renamingSection === group.section"
              class="flex flex-wrap items-center gap-1.5"
              @click.stop
            >
              <InputText
                v-model="renameDraft"
                size="small"
                placeholder="Section name (blank for unsectioned)"
                class="w-56"
                autofocus
                @keyup.enter="commitRenameSection(group.section)"
                @keyup.esc="cancelRenameSection"
              />
              <Button
                icon="pi pi-check"
                aria-label="Save section name"
                size="small"
                severity="secondary"
                outlined
                @click="commitRenameSection(group.section)"
              />
              <Button
                icon="pi pi-times"
                aria-label="Cancel rename"
                size="small"
                text
                severity="secondary"
                @click="cancelRenameSection"
              />
            </div>

            <template v-else>
              <h3 class="m-0 truncate text-xs font-semibold uppercase tracking-wider text-surface-700">
                {{ sectionDisplayTitle(group.section) }}
              </h3>
              <span
                class="rounded-[2px] border border-surface-200 bg-surface-0 px-1.5 py-0.5 text-[11px] font-medium tabular-nums text-surface-500"
              >
                {{ group.items.length }} {{ group.items.length === 1 ? "question" : "questions" }}
              </span>
              <Button
                icon="pi pi-pencil"
                text
                rounded
                size="small"
                severity="secondary"
                v-tooltip.top="group.section ? 'Rename section' : 'Name this section'"
                :aria-label="
                  group.section ? `Rename section ${group.section}` : 'Name unsectioned group'
                "
                :disabled="disabled"
                @click="startRenameSection(group.section)"
              />
            </template>
          </div>

          <div class="flex shrink-0 items-center gap-0.5">
            <Button
              label="Question"
              icon="pi pi-plus"
              text
              size="small"
              severity="secondary"
              :disabled="disabled || atLimit"
              @click="add('text', group.section)"
            />
            <template v-if="group.items.length > 0 && nonEmptyGroupCount > 1">
              <Button
                icon="pi pi-arrow-up"
                text
                rounded
                size="small"
                severity="secondary"
                v-tooltip.top="'Move section up'"
                :aria-label="`Move section ${sectionDisplayTitle(group.section)} up`"
                :disabled="disabled || nonEmptyGroupIndex(group.section) <= 0"
                @click="moveSectionBy(group.section, -1)"
              />
              <Button
                icon="pi pi-arrow-down"
                text
                rounded
                size="small"
                severity="secondary"
                v-tooltip.top="'Move section down'"
                :aria-label="`Move section ${sectionDisplayTitle(group.section)} down`"
                :disabled="
                  disabled || nonEmptyGroupIndex(group.section) >= nonEmptyGroupCount - 1
                "
                @click="moveSectionBy(group.section, 1)"
              />
            </template>
            <Button
              v-if="group.items.length === 0"
              icon="pi pi-trash"
              text
              rounded
              size="small"
              severity="danger"
              v-tooltip.top="'Remove empty section'"
              :aria-label="`Remove empty section ${group.section}`"
              :disabled="disabled"
              @click="removeEmptySection(group.section)"
            />
          </div>
        </div>

        <!-- Empty section drop zone -->
        <div
          v-if="group.items.length === 0"
          class="px-4 py-5 text-center text-xs text-surface-400"
          @dragover="onEmptySectionDragOver($event, group.section, 0)"
          @drop="onFieldDrop($event)"
        >
          Drag questions here or click <strong>+ Question</strong> above.
        </div>

        <!-- Questions list inside section -->
        <ul v-else class="m-0 list-none divide-y divide-surface-100 p-0">
          <li
            v-for="({ field, index }, posInSection) in group.items"
            :key="fieldStableId(field, index)"
            class="bg-surface-0 transition-colors"
            :class="[
              draggingFieldIndex === index ? 'opacity-45' : '',
              Object.keys(problems[index] ?? {}).length > 0
                ? 'bg-red-50/40 dark:bg-red-950/25'
                : '',
              fieldDropTarget?.targetIndex === index && fieldDropTarget.placement === 'before'
                ? 'border-t-2 border-t-primary'
                : '',
              fieldDropTarget?.targetIndex === index && fieldDropTarget.placement === 'after'
                ? 'border-b-2 border-b-primary'
                : '',
            ]"
            @dragover="onFieldDragOver($event, group.section, posInSection, index)"
            @drop="onFieldDrop($event)"
          >
            <div
              :draggable="!disabled"
              class="flex flex-wrap items-center justify-between gap-2 px-3 py-2.5"
              :class="[
                isExpanded(field, index) ? 'border-b border-surface-100 bg-surface-50/60' : '',
                collapsible ? 'cursor-pointer hover:bg-surface-50' : '',
              ]"
              @dragstart.stop="onFieldDragStart($event, index)"
              @dragend="clearDragState"
              @click="collapsible && toggleExpanded(field, index)"
            >
              <div class="flex min-w-0 flex-1 flex-wrap items-center gap-2">
                <span
                  class="cursor-grab text-surface-300 hover:text-surface-600 active:cursor-grabbing"
                  title="Drag to reorder or move to another section"
                  aria-hidden="true"
                  @click.stop
                >
                  <i class="pi pi-bars text-xs" />
                </span>
                <i
                  v-if="collapsible"
                  :class="isExpanded(field, index) ? 'pi pi-chevron-down' : 'pi pi-chevron-right'"
                  class="text-[11px] text-surface-400"
                  aria-hidden="true"
                />
                <span class="truncate text-sm font-semibold text-surface-900">
                  {{ field.label.trim() || `Question ${index + 1}` }}
                </span>
                <span
                  class="rounded-[2px] border border-surface-200 bg-surface-100 px-1.5 py-0.5 text-[11px] font-medium text-surface-700"
                >
                  {{ typeLabel(field.type) }}
                </span>
                <span
                  v-if="field.width && field.width !== 'full'"
                  class="rounded-[2px] border border-surface-200 bg-surface-0 px-1.5 py-0.5 text-[11px] text-surface-500"
                >
                  {{ field.width === "half" ? "½ row" : "⅓ row" }}
                </span>
                <span
                  v-if="field.required"
                  class="rounded-[2px] border border-amber-200 bg-amber-50 px-1.5 py-0.5 text-[11px] font-semibold text-amber-800 dark:border-amber-800/60 dark:bg-amber-950/40 dark:text-amber-200"
                >
                  Required
                </span>
                <span
                  v-if="field.sensitive"
                  class="inline-flex items-center gap-1 text-[11px] text-surface-500"
                >
                  <i class="pi pi-lock text-[10px]" aria-hidden="true" />Masked
                </span>
                <span
                  v-if="usedByMap && field.key && (usedByMap[field.key]?.length ?? 0) > 0"
                  class="text-[11px] text-emerald-700 dark:text-emerald-400"
                >
                  Fills {{ usedByMap[field.key]!.length }}
                  {{ usedByMap[field.key]!.length === 1 ? "field" : "fields" }}:
                  {{ usedByMap[field.key]!.slice(0, 3).join(", ") }}
                  <template v-if="usedByMap[field.key]!.length > 3">
                    +{{ usedByMap[field.key]!.length - 3 }} more
                  </template>
                </span>
                <span v-else-if="usedByMap && field.key" class="text-[11px] text-amber-700 dark:text-amber-300">
                  Not linked to a document field yet
                </span>
              </div>

              <div class="flex shrink-0 items-center gap-0.5" @click.stop>
                <Button
                  icon="pi pi-arrow-up"
                  text
                  rounded
                  size="small"
                  severity="secondary"
                  v-tooltip.top="'Move up'"
                  :aria-label="`Move ${displayName(field, index)} up`"
                  :disabled="disabled || index === 0"
                  @click="move(index, -1)"
                />
                <Button
                  icon="pi pi-arrow-down"
                  text
                  rounded
                  size="small"
                  severity="secondary"
                  v-tooltip.top="'Move down'"
                  :aria-label="`Move ${displayName(field, index)} down`"
                  :disabled="disabled || index === modelValue.length - 1"
                  @click="move(index, 1)"
                />
                <Button
                  icon="pi pi-trash"
                  text
                  rounded
                  size="small"
                  severity="danger"
                  v-tooltip.top="'Remove'"
                  :aria-label="`Remove ${displayName(field, index)}`"
                  :disabled="disabled"
                  @click="remove(index)"
                />
              </div>
            </div>

            <div v-if="isExpanded(field, index)" class="p-4">
              <div class="grid gap-3 md:grid-cols-2">
                <div>
                  <label
                    :for="inputId(index, 'label')"
                    class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                  >
                    Question label
                  </label>
                  <InputText
                    :id="inputId(index, 'label')"
                    :model-value="field.label"
                    :maxlength="160"
                    :invalid="Boolean(problems[index].label)"
                    :aria-invalid="problems[index].label ? 'true' : undefined"
                    :aria-describedby="
                      problems[index].label ? inputId(index, 'label-error') : undefined
                    "
                    :disabled="disabled"
                    autocomplete="off"
                    size="small"
                    class="w-full"
                    @update:model-value="replace(index, { ...field, label: $event ?? '' })"
                    @blur="suggestKey(index)"
                  />
                  <small
                    v-if="problems[index].label"
                    :id="inputId(index, 'label-error')"
                    class="mt-1 block text-xs text-red-600"
                  >
                    {{ problems[index].label }}
                  </small>
                </div>

                <div>
                  <label
                    :for="inputId(index, 'type')"
                    :id="inputId(index, 'type-label')"
                    class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                  >
                    Answer type
                  </label>
                  <Select
                    :model-value="field.type"
                    :options="REWRITE_DOCUMENT_INPUT_TYPES"
                    option-label="label"
                    option-value="value"
                    :input-id="inputId(index, 'type')"
                    :aria-labelledby="inputId(index, 'type-label')"
                    :disabled="disabled"
                    size="small"
                    class="w-full"
                    @update:model-value="
                      (value: RewriteDocumentInputType) =>
                        replace(index, withInputType(field, value))
                    "
                  />
                </div>

                <div>
                  <label
                    :for="inputId(index, 'section')"
                    class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                  >
                    Section heading
                  </label>
                  <InputText
                    :id="inputId(index, 'section')"
                    :model-value="sectionDraftValue(field, index)"
                    :list="`${listId}-sections`"
                    :maxlength="100"
                    placeholder="e.g. Certificate holder, Bank account"
                    :disabled="disabled"
                    size="small"
                    class="w-full"
                    @update:model-value="setSectionDraft(field, index, $event ?? '')"
                    @blur="commitSectionDraft(field, index)"
                    @keyup.enter="commitSectionDraft(field, index)"
                  />
                </div>

                <div>
                  <label
                    :for="inputId(index, 'width')"
                    :id="inputId(index, 'width-label')"
                    class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                  >
                    Row width
                  </label>
                  <Select
                    :input-id="inputId(index, 'width')"
                    :aria-labelledby="inputId(index, 'width-label')"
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
                    @update:model-value="replace(index, { ...field, width: $event })"
                  />
                </div>

                <div class="md:col-span-2">
                  <label
                    :for="inputId(index, 'help')"
                    class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                  >
                    Help text (optional)
                  </label>
                  <InputText
                    :id="inputId(index, 'help')"
                    :model-value="field.help_text ?? ''"
                    :maxlength="500"
                    placeholder="Short guidance shown beneath this field when generating"
                    :disabled="disabled"
                    size="small"
                    class="w-full"
                    @update:model-value="replace(index, { ...field, help_text: $event ?? '' })"
                  />
                </div>

                <div v-if="field.type === 'choice'" class="space-y-2 md:col-span-2">
                  <p class="m-0 text-xs text-surface-600">
                    <strong>Choices</strong> — the left label is shown to staff; the right value
                    must match the PDF's stored option value.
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
                        replace(index, {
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
                        replace(index, {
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
                        replace(index, {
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
                      replace(index, {
                        ...field,
                        options: [...(field.options ?? []), { label: '', value: '' }],
                      })
                    "
                  />
                </div>

                <div v-if="field.type === 'number'" class="grid gap-3 md:col-span-2 md:grid-cols-3">
                  <div v-for="limit in ['min', 'max'] as const" :key="limit">
                    <label
                      :for="inputId(index, limit)"
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      {{ limit === "min" ? "Minimum" : "Maximum" }}
                    </label>
                    <InputNumber
                      :input-id="inputId(index, limit)"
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
                          replace(index, next);
                        }
                      "
                    />
                  </div>
                  <div class="flex items-center gap-2 md:pt-5">
                    <Checkbox
                      :input-id="inputId(index, 'integer')"
                      :model-value="field.integer ?? false"
                      binary
                      :disabled="disabled"
                      @update:model-value="replace(index, { ...field, integer: $event })"
                    />
                    <label :for="inputId(index, 'integer')" class="text-xs text-surface-700">
                      Whole numbers only
                    </label>
                  </div>
                </div>

                <p
                  v-if="problems[index].configuration"
                  role="alert"
                  class="m-0 text-xs text-red-600 md:col-span-2"
                >
                  {{ problems[index].configuration }}
                </p>

                <div class="flex flex-wrap items-center gap-x-6 gap-y-2 md:col-span-2">
                  <div class="flex items-center gap-2">
                    <Checkbox
                      :model-value="field.required"
                      binary
                      :input-id="inputId(index, 'required')"
                      :disabled="disabled"
                      @update:model-value="
                        (value: boolean) => replace(index, { ...field, required: value })
                      "
                    />
                    <label :for="inputId(index, 'required')" class="text-xs text-surface-700">
                      Required
                    </label>
                  </div>
                  <div v-if="field.type === 'text'" class="flex items-center gap-2">
                    <Checkbox
                      :model-value="field.sensitive"
                      binary
                      :input-id="inputId(index, 'sensitive')"
                      :disabled="disabled"
                      @update:model-value="
                        (value: boolean) => replace(index, { ...field, sensitive: value })
                      "
                    />
                    <label :for="inputId(index, 'sensitive')" class="text-xs text-surface-700">
                      Hide while typing
                    </label>
                  </div>
                </div>

                <div v-if="!simple" class="border-t border-surface-100 pt-3 md:col-span-2">
                  <label
                    :for="inputId(index, 'key')"
                    class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                  >
                    Internal key
                  </label>
                  <InputText
                    :id="inputId(index, 'key')"
                    :model-value="field.key"
                    :maxlength="64"
                    :invalid="Boolean(problems[index].key)"
                    :aria-invalid="problems[index].key ? 'true' : undefined"
                    :aria-describedby="
                      problems[index].key ? inputId(index, 'key-error') : undefined
                    "
                    :disabled="disabled"
                    autocomplete="off"
                    spellcheck="false"
                    size="small"
                    class="w-full max-w-sm"
                    @update:model-value="replace(index, { ...field, key: $event ?? '' })"
                  />
                  <small
                    v-if="problems[index].key"
                    :id="inputId(index, 'key-error')"
                    class="mt-1 block text-xs text-red-600"
                  >
                    {{ problems[index].key }}
                  </small>
                </div>
              </div>

              <p v-if="field.type === 'entity'" class="m-0 mt-3 text-xs text-surface-500">
                Staff pick an existing contact or add a new one when generating. On the Field
                Mappings tab, you can map multiple PDF boxes (Name, Address 1, City/Province,
                Postal Code) to this single contact picker.
              </p>
              <p v-if="!simple && !problems[index].key" class="m-0 mt-3 text-xs text-surface-500">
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
          </li>
        </ul>
      </section>
    </div>

    <!-- Bottom Add Bar -->
    <div class="flex flex-wrap items-center gap-2">
      <Button
        label="Add input"
        icon="pi pi-plus"
        size="small"
        severity="secondary"
        outlined
        :disabled="disabled || atLimit"
        @click="add('text')"
      />
      <Button
        label="Add contact picker"
        icon="pi pi-address-book"
        size="small"
        severity="secondary"
        outlined
        :disabled="disabled || atLimit"
        @click="add('entity')"
      />
      <template v-if="addingSection">
        <div class="flex flex-wrap items-center gap-1.5">
          <InputText
            v-model="newSectionName"
            placeholder="New section name..."
            size="small"
            class="w-48"
            autofocus
            @keyup.enter="createEmptySection"
            @keyup.esc="
              addingSection = false;
              newSectionName = '';
            "
          />
          <Button
            label="Create"
            size="small"
            severity="secondary"
            outlined
            :disabled="!newSectionName.trim()"
            @click="createEmptySection"
          />
          <Button
            icon="pi pi-times"
            aria-label="Cancel new section"
            size="small"
            text
            severity="secondary"
            @click="
              addingSection = false;
              newSectionName = '';
            "
          />
        </div>
      </template>
      <Button
        v-else
        label="Add section"
        icon="pi pi-folder-plus"
        size="small"
        severity="secondary"
        outlined
        :disabled="disabled"
        @click="addingSection = true"
      />
      <span v-if="atLimit" class="text-xs text-surface-500">
        A template can have up to {{ MAX_INPUT_FIELDS }} inputs.
      </span>
    </div>
  </div>
</template>
