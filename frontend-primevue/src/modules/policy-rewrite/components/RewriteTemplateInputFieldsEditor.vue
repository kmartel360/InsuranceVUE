<script setup lang="ts">
import { computed, ref, useId } from "vue";
import Button from "primevue/button";
import InputText from "primevue/inputtext";
import {
  REWRITE_DOCUMENT_INPUT_TYPES,
  type RewriteDocumentInputField,
  type RewriteDocumentInputType,
} from "@/services/policyRewriteDocumentsApi";
import {
  buildInputFormBlocks,
  inputFieldProblems,
  MAX_INPUT_FIELDS,
  moveInputBlock,
  moveInputFieldToSection,
  moveInputFieldToTopLevel,
  newInputField,
  normalizeSectionName,
  renameInputSection,
  suggestInputKey,
  withInputType,
} from "../services/documentTemplateEditor";
import RewriteTemplateInputFieldBody from "./RewriteTemplateInputFieldBody.vue";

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
  renameKey: [oldKey: string, newKey: string];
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

// Unified drag-and-drop state (questions & sections) with zero dead zones.
type ActiveDrag =
  | { kind: "field"; index: number }
  | { kind: "section"; section: string };

type DropTarget =
  | { kind: "top-slot"; blockIndex: number }
  | {
      kind: "section-item";
      section: string;
      position: number;
      anchorIndex: number;
      placement: "before" | "after";
    }
  | { kind: "section-body"; section: string; position: number };

const activeDrag = ref<ActiveDrag | null>(null);
const dropTarget = ref<DropTarget | null>(null);

const blocks = computed(() => buildInputFormBlocks(props.modelValue, draftEmptySections.value));
const nonEmptyBlocks = computed(() => buildInputFormBlocks(props.modelValue));

const existingSections = computed(() => {
  const seen = new Set<string>();
  for (const block of blocks.value) {
    if (block.kind === "section") seen.add(block.section);
  }
  return [...seen];
});

const typeLabel = (type: RewriteDocumentInputType) =>
  REWRITE_DOCUMENT_INPUT_TYPES.find((item) => item.value === type)?.label ?? type;

const fieldStableId = (field: RewriteDocumentInputField, index: number) =>
  field.key ? `key:${field.key}` : `idx:${index}`;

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

function replace(index: number, field: RewriteDocumentInputField) {
  emit(
    "update:modelValue",
    props.modelValue.map((item, position) => (position === index ? field : item)),
  );
}

function renameFieldKey(index: number, nextKey: string) {
  const current = props.modelValue[index];
  if (!current || current.key === nextKey) return;
  const oldId = fieldStableId(current, index);
  const newId = nextKey ? `key:${nextKey}` : `idx:${index}`;
  if (props.collapsible && expandedIds.value.has(oldId)) {
    const nextExpanded = new Set(expandedIds.value);
    nextExpanded.delete(oldId);
    nextExpanded.add(newId);
    expandedIds.value = nextExpanded;
  }
  const oldKey = current.key;
  replace(index, { ...current, key: nextKey });
  if (oldKey && nextKey) {
    emit("renameKey", oldKey, nextKey);
  }
}

function add(presetType: RewriteDocumentInputType = "text", targetSection?: string) {
  if (atLimit.value) return;
  const base = withInputType(newInputField(), presetType);
  const normalizedSection = normalizeSectionName(targetSection);
  if (normalizedSection) base.section = normalizedSection;

  const existingSet = new Set(props.modelValue);
  const appended = [...props.modelValue, base];
  const newIndex = appended.length - 1;
  const ordered = normalizedSection
    ? moveInputFieldToSection(appended, newIndex, normalizedSection)
    : appended;

  if (normalizedSection) {
    draftEmptySections.value = draftEmptySections.value.filter((s) => s !== normalizedSection);
  }
  emit("update:modelValue", ordered);
  if (props.collapsible) {
    const finalIndex = ordered.findIndex((item) => item === base || !existingSet.has(item));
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

function moveStandaloneBlock(blockIdx: number, delta: -1 | 1) {
  const targetSlot = delta === -1 ? blockIdx - 1 : blockIdx + 2;
  if (targetSlot < 0 || targetSlot > nonEmptyBlocks.value.length) return;
  emit("update:modelValue", moveInputBlock(props.modelValue, blockIdx, targetSlot));
}

function moveFieldInsideSection(
  blockIdx: number,
  section: string,
  index: number,
  posInSection: number,
  sectionLength: number,
  delta: -1 | 1,
) {
  if (delta === -1) {
    if (posInSection > 0) {
      emit(
        "update:modelValue",
        moveInputFieldToSection(props.modelValue, index, section, posInSection - 1),
      );
    } else {
      // Moving the top item up pops it out as a standalone field right above the section.
      emit("update:modelValue", moveInputFieldToTopLevel(props.modelValue, index, blockIdx));
    }
    return;
  }
  if (posInSection < sectionLength - 1) {
    emit(
      "update:modelValue",
      moveInputFieldToSection(props.modelValue, index, section, posInSection + 2),
    );
  } else {
    // Moving the bottom item down pops it out as a standalone field right below the section.
    emit("update:modelValue", moveInputFieldToTopLevel(props.modelValue, index, blockIdx + 1));
  }
}

// Only an empty key is suggested, so a key that mappings already use never changes under them.
function suggestKey(index: number) {
  const field = props.modelValue[index];
  if (!field || field.key !== "") return;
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

function clearFieldSection(field: RewriteDocumentInputField, index: number) {
  const id = fieldStableId(field, index);
  if (id in sectionDrafts.value) {
    const { [id]: _dropped, ...rest } = sectionDrafts.value;
    sectionDrafts.value = rest;
  }
  emit("update:modelValue", moveInputFieldToSection(props.modelValue, index, ""));
}

function createEmptySection() {
  const trimmed = normalizeSectionName(newSectionName.value);
  if (!trimmed) return;
  if (!blocks.value.some((block) => block.kind === "section" && block.section === trimmed)) {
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

function nonEmptySectionBlockIndex(section: string): number {
  return nonEmptyBlocks.value.findIndex(
    (block) => block.kind === "section" && block.section === section,
  );
}

function moveSectionBy(section: string, delta: -1 | 1) {
  const idx = nonEmptySectionBlockIndex(section);
  if (idx === -1) return;
  const targetSlot = delta === -1 ? idx - 1 : idx + 2;
  if (targetSlot < 0 || targetSlot > nonEmptyBlocks.value.length) return;
  emit("update:modelValue", moveInputBlock(props.modelValue, idx, targetSlot));
}

// ─── Drag & Drop (Unified, Zero Dead Zones) ──────────────────────────────────

function startedOnInteractiveControl(event: DragEvent): boolean {
  const target = event.target as HTMLElement | null;
  return Boolean(target?.closest("button, input, textarea, select, a"));
}

function onFieldDragStart(event: DragEvent, index: number) {
  if (props.disabled || startedOnInteractiveControl(event)) {
    event.preventDefault();
    return;
  }
  activeDrag.value = { kind: "field", index };
  dropTarget.value = null;
  if (event.dataTransfer) {
    event.dataTransfer.effectAllowed = "move";
    event.dataTransfer.setData("text/plain", `field:${index}`);
  }
}

function onSectionDragStart(event: DragEvent, section: string) {
  if (props.disabled || startedOnInteractiveControl(event)) {
    event.preventDefault();
    return;
  }
  activeDrag.value = { kind: "section", section };
  dropTarget.value = null;
  if (event.dataTransfer) {
    event.dataTransfer.effectAllowed = "move";
    event.dataTransfer.setData("text/plain", `section:${section}`);
  }
}

function onTopSlotDragOver(event: DragEvent, slotIndex: number) {
  if (!activeDrag.value) return;
  event.preventDefault();
  event.stopPropagation();
  if (event.dataTransfer) event.dataTransfer.dropEffect = "move";
  dropTarget.value = { kind: "top-slot", blockIndex: slotIndex };
}

function onStandaloneCardDragOver(event: DragEvent, blockIdx: number, fieldIndex: number) {
  const drag = activeDrag.value;
  if (!drag) return;
  event.preventDefault();
  event.stopPropagation();
  if (event.dataTransfer) event.dataTransfer.dropEffect = "move";

  if (drag.kind === "field" && drag.index === fieldIndex) {
    dropTarget.value = null;
    return;
  }
  const el = event.currentTarget as HTMLElement | null;
  const rect = el?.getBoundingClientRect();
  const isAfter = rect ? event.clientY - rect.top > rect.height / 2 : false;
  dropTarget.value = { kind: "top-slot", blockIndex: isAfter ? blockIdx + 1 : blockIdx };
}

function onSectionPanelDragOver(event: DragEvent, blockIdx: number, section: string) {
  const drag = activeDrag.value;
  if (!drag) return;
  event.preventDefault();
  event.stopPropagation();
  if (event.dataTransfer) event.dataTransfer.dropEffect = "move";

  const el = event.currentTarget as HTMLElement | null;
  const rect = el?.getBoundingClientRect();

  if (drag.kind === "section") {
    if (drag.section === section) {
      dropTarget.value = null;
      return;
    }
    const isAfter = rect ? event.clientY - rect.top > rect.height / 2 : false;
    dropTarget.value = { kind: "top-slot", blockIndex: isAfter ? blockIdx + 1 : blockIdx };
    return;
  }

  // Dragging a field over a section panel (header / empty body / edges):
  // Hovering the very top edge targets the standalone slot right above the section;
  // otherwise drop into the top of the section.
  if (rect && rect.height > 0 && event.clientY - rect.top < Math.min(12, rect.height * 0.2)) {
    dropTarget.value = { kind: "top-slot", blockIndex: blockIdx };
  } else {
    dropTarget.value = { kind: "section-body", section, position: 0 };
  }
}

function onSectionItemDragOver(
  event: DragEvent,
  blockIdx: number,
  section: string,
  posInSection: number,
  targetIndex: number,
) {
  const drag = activeDrag.value;
  if (!drag) return;
  event.preventDefault();
  event.stopPropagation();
  if (event.dataTransfer) event.dataTransfer.dropEffect = "move";

  if (drag.kind === "section") {
    if (drag.section === section) {
      dropTarget.value = null;
      return;
    }
    const sectionEl = (event.currentTarget as HTMLElement | null)?.closest("section");
    const rect = sectionEl?.getBoundingClientRect();
    const isAfter = rect ? event.clientY - rect.top > rect.height / 2 : false;
    dropTarget.value = { kind: "top-slot", blockIndex: isAfter ? blockIdx + 1 : blockIdx };
    return;
  }

  if (drag.index === targetIndex) {
    dropTarget.value = null;
    return;
  }
  const el = event.currentTarget as HTMLElement | null;
  const rect = el?.getBoundingClientRect();
  const isAfter = rect ? event.clientY - rect.top > rect.height / 2 : false;
  dropTarget.value = {
    kind: "section-item",
    section,
    position: isAfter ? posInSection + 1 : posInSection,
    anchorIndex: targetIndex,
    placement: isAfter ? "after" : "before",
  };
}

function onContainerDragOver(event: DragEvent) {
  if (!activeDrag.value) return;
  // Keep drop cursor valid even over borders/margins so releasing never silently cancels.
  event.preventDefault();
  if (event.dataTransfer) event.dataTransfer.dropEffect = "move";
}

function commitDrop(event: DragEvent) {
  if (!activeDrag.value) return;
  event.preventDefault();
  event.stopPropagation();

  const drag = activeDrag.value;
  const target = dropTarget.value;
  clearDragState();
  if (!target || props.disabled) return;

  if (drag.kind === "field") {
    if (target.kind === "top-slot") {
      // Translate slot index cleanly against non-empty blocks (draft empty sections are always trailing).
      const clampedSlot = Math.min(target.blockIndex, nonEmptyBlocks.value.length);
      emit(
        "update:modelValue",
        moveInputFieldToTopLevel(props.modelValue, drag.index, clampedSlot),
      );
      return;
    }
    draftEmptySections.value = draftEmptySections.value.filter((s) => s !== target.section);
    emit(
      "update:modelValue",
      moveInputFieldToSection(props.modelValue, drag.index, target.section, target.position),
    );
    return;
  }

  // Reordering a whole section block.
  if (target.kind === "top-slot") {
    const fromIdx = nonEmptySectionBlockIndex(drag.section);
    if (fromIdx === -1) return;
    const clampedSlot = Math.min(target.blockIndex, nonEmptyBlocks.value.length);
    emit("update:modelValue", moveInputBlock(props.modelValue, fromIdx, clampedSlot));
  }
}

function clearDragState() {
  activeDrag.value = null;
  dropTarget.value = null;
}

const isTopSlotActive = (slotIndex: number) =>
  dropTarget.value?.kind === "top-slot" && dropTarget.value.blockIndex === slotIndex;
</script>

<template>
  <div class="space-y-4">
    <datalist :id="`${listId}-sections`">
      <option v-for="sec in existingSections" :key="sec" :value="sec" />
    </datalist>

    <p class="m-0 text-xs text-surface-500">
      Drag questions into sections or into the spaces above, between, or below sections to place
      them on their own. Drag a section header to reorder whole sections. Answers are used once and
      never stored; use <strong>Text</strong> for bank, transit, and account numbers to preserve
      leading zeros.
    </p>

    <div
      v-if="blocks.length === 0"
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

    <!-- Top-level Form Blocks (Standalone Fields & Named Sections) -->
    <div
      v-else
      class="relative"
      @dragenter.prevent
      @dragover="onContainerDragOver"
      @drop="commitDrop"
    >
      <!-- Top Drop Slot 0 (above the very first block) -->
      <div
        class="relative flex h-4 items-center transition-colors"
        data-testid="top-drop-slot-0"
        @dragenter.prevent
        @dragover="onTopSlotDragOver($event, 0)"
        @drop="commitDrop"
      >
        <div
          class="pointer-events-none h-0.5 w-full rounded-full transition-opacity"
          :class="
            isTopSlotActive(0)
              ? 'bg-primary opacity-100'
              : activeDrag
                ? 'border-t border-dashed border-surface-300 opacity-75'
                : 'opacity-0'
          "
        />
        <span
          class="pointer-events-none absolute left-1/2 -translate-x-1/2 rounded-[2px] bg-primary px-2 py-0.5 text-[10px] font-semibold tracking-wide text-white transition-opacity"
          :class="isTopSlotActive(0) ? 'opacity-100' : 'opacity-0'"
        >
          {{
            activeDrag?.kind === "section"
              ? "Drop section here"
              : "Place standalone field here"
          }}
        </span>
      </div>

      <template v-for="(block, blockIdx) in blocks" :key="block.id">
        <!-- Standalone Field Block (no forced section wrapper) -->
        <ul v-if="block.kind === 'field'" class="m-0 list-none p-0">
          <li
            class="im-panel relative overflow-hidden transition-opacity"
            :class="[
              activeDrag?.kind === 'field' && activeDrag.index === block.index ? 'opacity-45' : '',
              Object.keys(problems[block.index] ?? {}).length > 0
                ? 'border-red-300 bg-red-50/40 dark:border-red-800 dark:bg-red-950/25'
                : '',
            ]"
            @dragenter.prevent
            @dragover="onStandaloneCardDragOver($event, blockIdx, block.index)"
            @drop="commitDrop"
          >
            <div
              :draggable="!disabled"
              class="flex select-none flex-wrap items-center justify-between gap-2 px-3 py-2.5"
              :class="[
                isExpanded(block.field, block.index)
                  ? 'border-b border-surface-100 bg-surface-50/60'
                  : '',
                collapsible ? 'cursor-pointer hover:bg-surface-50' : '',
              ]"
              @dragstart.stop="onFieldDragStart($event, block.index)"
              @dragend="clearDragState"
              @click="collapsible && toggleExpanded(block.field, block.index)"
            >
              <div class="flex min-w-0 flex-1 flex-wrap items-center gap-2">
                <span
                  class="cursor-grab text-surface-400 hover:text-surface-700 active:cursor-grabbing"
                  title="Drag to reorder or drop into a section"
                  aria-hidden="true"
                  @click.stop
                >
                  <i class="pi pi-bars text-xs" />
                </span>
                <i
                  v-if="collapsible"
                  :class="
                    isExpanded(block.field, block.index)
                      ? 'pi pi-chevron-down'
                      : 'pi pi-chevron-right'
                  "
                  class="text-[11px] text-surface-400"
                  aria-hidden="true"
                />
                <span class="truncate text-sm font-semibold text-surface-900">
                  {{ block.field.label.trim() || `Question ${block.index + 1}` }}
                </span>
                <span
                  class="rounded-[2px] border border-surface-200 bg-surface-100 px-1.5 py-0.5 text-[11px] font-medium text-surface-700"
                >
                  {{ typeLabel(block.field.type) }}
                </span>
                <span
                  v-if="block.field.width && block.field.width !== 'full'"
                  class="rounded-[2px] border border-surface-200 bg-surface-0 px-1.5 py-0.5 text-[11px] text-surface-500"
                >
                  {{ block.field.width === "half" ? "½ row" : "⅓ row" }}
                </span>
                <span
                  v-if="block.field.required"
                  class="rounded-[2px] border border-amber-200 bg-amber-50 px-1.5 py-0.5 text-[11px] font-semibold text-amber-800 dark:border-amber-800/60 dark:bg-amber-950/40 dark:text-amber-200"
                >
                  Required
                </span>
                <span
                  v-if="block.field.sensitive"
                  class="inline-flex items-center gap-1 text-[11px] text-surface-500"
                >
                  <i class="pi pi-lock text-[10px]" aria-hidden="true" />Masked
                </span>
                <span
                  v-if="
                    usedByMap && block.field.key && (usedByMap[block.field.key]?.length ?? 0) > 0
                  "
                  class="text-[11px] text-emerald-700 dark:text-emerald-400"
                >
                  Fills {{ usedByMap[block.field.key]!.length }}
                  {{ usedByMap[block.field.key]!.length === 1 ? "field" : "fields" }}:
                  {{ usedByMap[block.field.key]!.slice(0, 3).join(", ") }}
                  <template v-if="usedByMap[block.field.key]!.length > 3">
                    +{{ usedByMap[block.field.key]!.length - 3 }} more
                  </template>
                </span>
                <span
                  v-else-if="usedByMap && block.field.key"
                  class="text-[11px] text-amber-700 dark:text-amber-300"
                >
                  Not linked to a document field yet
                </span>
              </div>

              <div class="flex shrink-0 items-center gap-0.5" @click.stop>
                <Button
                  icon="pi pi-arrow-up"
                  text
                  size="small"
                  severity="secondary"
                  v-tooltip.top="'Move up'"
                  :aria-label="`Move ${displayName(block.field, block.index)} up`"
                  :disabled="disabled || blockIdx === 0"
                  @click="moveStandaloneBlock(blockIdx, -1)"
                />
                <Button
                  icon="pi pi-arrow-down"
                  text
                  size="small"
                  severity="secondary"
                  v-tooltip.top="'Move down'"
                  :aria-label="`Move ${displayName(block.field, block.index)} down`"
                  :disabled="disabled || blockIdx >= nonEmptyBlocks.length - 1"
                  @click="moveStandaloneBlock(blockIdx, 1)"
                />
                <Button
                  icon="pi pi-trash"
                  text
                  size="small"
                  severity="danger"
                  v-tooltip.top="'Remove'"
                  :aria-label="`Remove ${displayName(block.field, block.index)}`"
                  :disabled="disabled"
                  @click="remove(block.index)"
                />
              </div>
            </div>

            <RewriteTemplateInputFieldBody
              v-if="isExpanded(block.field, block.index)"
              :field="block.field"
              :index="block.index"
              :problem="problems[block.index] ?? {}"
              :section-draft="sectionDraftValue(block.field, block.index)"
              :section-list-id="`${listId}-sections`"
              :disabled="disabled"
              :simple="simple"
              :id-prefix="idPrefix"
              @replace="replace(block.index, $event)"
              @rename-key="renameFieldKey(block.index, $event)"
              @suggest-key="suggestKey(block.index)"
              @section-draft-change="setSectionDraft(block.field, block.index, $event)"
              @commit-section="commitSectionDraft(block.field, block.index)"
              @clear-section="clearFieldSection(block.field, block.index)"
            />
          </li>
        </ul>

        <!-- Named Section Block -->
        <section
          v-else
          class="im-panel relative overflow-hidden transition-opacity"
          :class="[
            activeDrag?.kind === 'section' && activeDrag.section === block.section
              ? 'opacity-45'
              : '',
            dropTarget?.kind === 'section-body' && dropTarget.section === block.section
              ? 'border-primary ring-1 ring-primary/30'
              : '',
          ]"
          @dragenter.prevent
          @dragover="onSectionPanelDragOver($event, blockIdx, block.section)"
          @drop="commitDrop"
        >
          <!-- Section Header Band -->
          <div
            class="im-panel-header select-none flex-wrap px-3! py-2!"
            :draggable="!disabled && block.items.length > 0 && renamingSection !== block.section"
            @dragstart="onSectionDragStart($event, block.section)"
            @dragend="clearDragState"
          >
            <div class="flex min-w-0 flex-1 items-center gap-2">
              <span
                v-if="block.items.length > 0"
                class="cursor-grab text-surface-400 hover:text-surface-700 active:cursor-grabbing"
                title="Drag to reorder section"
                aria-hidden="true"
              >
                <i class="pi pi-bars text-xs" />
              </span>

              <div
                v-if="renamingSection === block.section"
                class="flex flex-wrap items-center gap-1.5"
                @click.stop
              >
                <InputText
                  v-model="renameDraft"
                  size="small"
                  placeholder="Section name (blank to ungroup)"
                  class="w-56"
                  autofocus
                  @keyup.enter="commitRenameSection(block.section)"
                  @keyup.esc="cancelRenameSection"
                />
                <Button
                  icon="pi pi-check"
                  aria-label="Save section name"
                  size="small"
                  severity="secondary"
                  outlined
                  @click="commitRenameSection(block.section)"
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
                <h3
                  class="m-0 truncate text-xs font-semibold uppercase tracking-wider text-surface-700"
                >
                  {{ block.section }}
                </h3>
                <span
                  class="rounded-[2px] border border-surface-200 bg-surface-0 px-1.5 py-0.5 text-[11px] font-medium tabular-nums text-surface-500"
                >
                  {{ block.items.length }} {{ block.items.length === 1 ? "question" : "questions" }}
                </span>
                <Button
                  icon="pi pi-pencil"
                  text
                  size="small"
                  severity="secondary"
                  v-tooltip.top="'Rename section (or clear to ungroup)'"
                  :aria-label="`Rename section ${block.section}`"
                  :disabled="disabled"
                  @click="startRenameSection(block.section)"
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
                @click="add('text', block.section)"
              />
              <template v-if="block.items.length > 0 && nonEmptyBlocks.length > 1">
                <Button
                  icon="pi pi-arrow-up"
                  text
                  size="small"
                  severity="secondary"
                  v-tooltip.top="'Move section up'"
                  :aria-label="`Move section ${block.section} up`"
                  :disabled="disabled || nonEmptySectionBlockIndex(block.section) <= 0"
                  @click="moveSectionBy(block.section, -1)"
                />
                <Button
                  icon="pi pi-arrow-down"
                  text
                  size="small"
                  severity="secondary"
                  v-tooltip.top="'Move section down'"
                  :aria-label="`Move section ${block.section} down`"
                  :disabled="
                    disabled ||
                    nonEmptySectionBlockIndex(block.section) >= nonEmptyBlocks.length - 1
                  "
                  @click="moveSectionBy(block.section, 1)"
                />
              </template>
              <Button
                v-if="block.items.length === 0"
                icon="pi pi-trash"
                text
                size="small"
                severity="danger"
                v-tooltip.top="'Remove empty section'"
                :aria-label="`Remove empty section ${block.section}`"
                :disabled="disabled"
                @click="removeEmptySection(block.section)"
              />
            </div>
          </div>

          <!-- Empty section drop zone -->
          <div
            v-if="block.items.length === 0"
            class="px-4 py-5 text-center text-xs text-surface-400"
            @dragenter.prevent
            @dragover="onSectionPanelDragOver($event, blockIdx, block.section)"
            @drop="commitDrop"
          >
            Drag questions here or click <strong>+ Question</strong> above.
          </div>

          <!-- Questions list inside section -->
          <ul v-else class="m-0 list-none divide-y divide-surface-100 p-0">
            <li
              v-for="({ field, index }, posInSection) in block.items"
              :key="fieldStableId(field, index)"
              class="relative bg-surface-0 transition-opacity"
              :class="[
                activeDrag?.kind === 'field' && activeDrag.index === index ? 'opacity-45' : '',
                Object.keys(problems[index] ?? {}).length > 0
                  ? 'bg-red-50/40 dark:bg-red-950/25'
                  : '',
              ]"
              @dragenter.prevent
              @dragover="onSectionItemDragOver($event, blockIdx, block.section, posInSection, index)"
              @drop="commitDrop"
            >
              <!-- Zero-layout-shift drop indicator line -->
              <div
                v-if="
                  dropTarget?.kind === 'section-item' &&
                  dropTarget.anchorIndex === index &&
                  dropTarget.placement === 'before'
                "
                class="pointer-events-none absolute inset-x-0 top-0 z-10 h-0.5 bg-primary"
              />
              <div
                v-if="
                  dropTarget?.kind === 'section-item' &&
                  dropTarget.anchorIndex === index &&
                  dropTarget.placement === 'after'
                "
                class="pointer-events-none absolute inset-x-0 bottom-0 z-10 h-0.5 bg-primary"
              />

              <div
                :draggable="!disabled"
                class="flex select-none flex-wrap items-center justify-between gap-2 px-3 py-2.5"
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
                    class="cursor-grab text-surface-400 hover:text-surface-700 active:cursor-grabbing"
                    title="Drag to reorder, move to another section, or pull outside as standalone"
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
                  <span
                    v-else-if="usedByMap && field.key"
                    class="text-[11px] text-amber-700 dark:text-amber-300"
                  >
                    Not linked to a document field yet
                  </span>
                </div>

                <div class="flex shrink-0 items-center gap-0.5" @click.stop>
                  <Button
                    icon="pi pi-arrow-up"
                    text
                    size="small"
                    severity="secondary"
                    v-tooltip.top="
                      posInSection === 0 ? 'Move standalone above section' : 'Move up'
                    "
                    :aria-label="`Move ${displayName(field, index)} up`"
                    :disabled="disabled"
                    @click="
                      moveFieldInsideSection(
                        blockIdx,
                        block.section,
                        index,
                        posInSection,
                        block.items.length,
                        -1,
                      )
                    "
                  />
                  <Button
                    icon="pi pi-arrow-down"
                    text
                    size="small"
                    severity="secondary"
                    v-tooltip.top="
                      posInSection === block.items.length - 1
                        ? 'Move standalone below section'
                        : 'Move down'
                    "
                    :aria-label="`Move ${displayName(field, index)} down`"
                    :disabled="disabled"
                    @click="
                      moveFieldInsideSection(
                        blockIdx,
                        block.section,
                        index,
                        posInSection,
                        block.items.length,
                        1,
                      )
                    "
                  />
                  <Button
                    icon="pi pi-trash"
                    text
                    size="small"
                    severity="danger"
                    v-tooltip.top="'Remove'"
                    :aria-label="`Remove ${displayName(field, index)}`"
                    :disabled="disabled"
                    @click="remove(index)"
                  />
                </div>
              </div>

              <RewriteTemplateInputFieldBody
                v-if="isExpanded(field, index)"
                :field="field"
                :index="index"
                :problem="problems[index] ?? {}"
                :section-draft="sectionDraftValue(field, index)"
                :section-list-id="`${listId}-sections`"
                :disabled="disabled"
                :simple="simple"
                :id-prefix="idPrefix"
                @replace="replace(index, $event)"
                @rename-key="renameFieldKey(index, $event)"
                @suggest-key="suggestKey(index)"
                @section-draft-change="setSectionDraft(field, index, $event)"
                @commit-section="commitSectionDraft(field, index)"
                @clear-section="clearFieldSection(field, index)"
              />
            </li>
          </ul>
        </section>

        <!-- Drop Slot immediately after this block -->
        <div
          class="relative flex h-4 items-center transition-colors"
          :data-testid="`top-drop-slot-${blockIdx + 1}`"
          @dragenter.prevent
          @dragover="onTopSlotDragOver($event, blockIdx + 1)"
          @drop="commitDrop"
        >
          <div
            class="pointer-events-none h-0.5 w-full rounded-full transition-opacity"
            :class="
              isTopSlotActive(blockIdx + 1)
                ? 'bg-primary opacity-100'
                : activeDrag
                  ? 'border-t border-dashed border-surface-300 opacity-75'
                  : 'opacity-0'
            "
          />
          <span
            class="pointer-events-none absolute left-1/2 -translate-x-1/2 rounded-[2px] bg-primary px-2 py-0.5 text-[10px] font-semibold tracking-wide text-white transition-opacity"
            :class="isTopSlotActive(blockIdx + 1) ? 'opacity-100' : 'opacity-0'"
          >
            {{
              activeDrag?.kind === "section"
                ? "Drop section here"
                : "Place standalone field here"
            }}
          </span>
        </div>
      </template>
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
