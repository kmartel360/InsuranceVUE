<script setup lang="ts">
import { computed, nextTick, ref } from "vue";
import Button from "primevue/button";
import type { CoverageField, CoverageGroup } from "../services/coverageBuilderApi";
import {
  addRepeatItem,
  itemFields,
  itemNoun,
  itemsKey,
  itemTitle,
  removeRepeatItem,
  repeatItems,
} from "../services/definition";
import CoverageRewriteField from "./CoverageRewriteField.vue";
import CoverageRewriteFieldList from "./CoverageRewriteFieldList.vue";
import { useRenderer } from "./rendererContext";

const props = defineProps<{ group: CoverageGroup }>();
const state = useRenderer();
const settings = computed(() => props.group.repeat!);
const DESIGN_ITEM = "design-sample";
// Design mode shows one sample item built from the template fields, so they stay selectable.
const items = computed(() => (state.design ? [DESIGN_ITEM] : repeatItems(props.group, state.raw)));
const count = computed(() => items.value.length);
const canAdd = computed(() => !state.design && count.value < settings.value.max_items);
const canRemove = computed(() => !state.design && count.value > settings.value.min_items);
const itemName = computed(() => settings.value.item_label.trim() || "Item");
const noun = (n: number) => itemNoun(settings.value.item_label, n);
const error = computed(() => state.errors[itemsKey(props.group.id)]);
const errorId = computed(() => `${state.uid}-${props.group.id}-items-error`);
const domId = (itemId: string) => `${state.uid}-${itemId}`;

function fieldsFor(itemId: string): CoverageField[] {
  if (itemId === DESIGN_ITEM) return props.group.fields;
  return itemFields(props.group, itemId);
}
/** Line layout keeps every column, leaving a hidden field's cell empty so columns stay aligned. */
function cellsFor(itemId: string) {
  if (itemId === DESIGN_ITEM) return props.group.fields.map((field) => ({ field, shown: true }));
  return itemFields(props.group, itemId).map((field) => ({
    field,
    shown: state.visible.has(field.id),
  }));
}
const title = (itemId: string, index: number) =>
  itemId === DESIGN_ITEM
    ? `${itemName.value} 1`
    : itemTitle(props.group, itemId, index, state.answers);

const addButton = ref<{ $el: HTMLElement } | null>(null);
async function add() {
  state.setAnswers(addRepeatItem(props.group, state.raw));
  await nextTick();
  const added = items.value.at(-1);
  const focusable = added
    ? document
        .getElementById(domId(added))
        ?.querySelector<HTMLElement>("input:not([disabled]), textarea:not([disabled])")
    : null;
  focusable?.focus();
}
async function remove(itemId: string) {
  state.setAnswers(removeRepeatItem(props.group, state.raw, itemId));
  await nextTick();
  addButton.value?.$el.focus();
}
const lineTracks = computed(() =>
  [
    "2rem",
    ...props.group.fields.map((field) =>
      field.type === "checkbox" ? "minmax(3.5rem, auto)" : "minmax(0, 1fr)",
    ),
    ...(state.readOnly ? [] : ["2.25rem"]),
  ].join(" "),
);
</script>
<template>
  <div class="rewrite-repeat">
    <p v-if="state.design && !group.fields.length" class="rewrite-repeat-empty text-sm m-0">
      No fields yet.
    </p>
    <template v-else-if="settings.layout === 'line'">
      <div
        v-if="items.length"
        class="rewrite-repeat-lines"
        role="table"
        :aria-label="group.title || `${itemName} list`"
        :style="{ '--repeat-tracks': lineTracks }"
      >
        <div class="rewrite-repeat-line rewrite-repeat-line-head" role="row">
          <span role="columnheader" class="rewrite-repeat-heading"
            ><span class="sr-only">{{ itemName }}</span></span
          >
          <span
            v-for="field in group.fields"
            :key="field.id"
            role="columnheader"
            class="rewrite-repeat-heading"
            >{{ field.label || "Untitled field"
            }}<span v-if="field.required" class="text-red-600 ml-1">*</span></span
          >
          <span v-if="!state.readOnly" role="columnheader" class="rewrite-repeat-heading"
            ><span class="sr-only">Remove</span></span
          >
        </div>
        <div
          v-for="(itemId, index) in items"
          :id="domId(itemId)"
          :key="itemId"
          role="row"
          class="rewrite-repeat-line"
        >
          <span role="rowheader" class="rewrite-repeat-index text-sm"
            ><span class="rewrite-repeat-prefix">{{ `${itemName} ` }}</span
            >{{ index + 1 }}</span
          >
          <div
            v-for="cell in cellsFor(itemId)"
            :key="cell.field.id"
            role="cell"
            class="rewrite-repeat-cell"
          >
            <template v-if="cell.shown">
              <span class="rewrite-repeat-cell-label" aria-hidden="true">{{
                cell.field.label
              }}</span>
              <CoverageRewriteField :field="cell.field" variant="cell" />
            </template>
          </div>
          <div v-if="!state.readOnly" role="cell" class="rewrite-repeat-cell rewrite-repeat-remove">
            <Button
              icon="pi pi-trash"
              text
              rounded
              size="small"
              severity="secondary"
              :aria-label="`Remove ${itemName} ${index + 1}`"
              :disabled="!canRemove"
              @click="remove(itemId)"
            />
          </div>
        </div>
      </div>
    </template>
    <template v-else>
      <section
        v-for="(itemId, index) in items"
        :id="domId(itemId)"
        :key="itemId"
        class="rewrite-repeat-item"
        :aria-labelledby="`${domId(itemId)}-title`"
      >
        <div class="rewrite-repeat-item-head">
          <h5
            :id="`${domId(itemId)}-title`"
            class="rewrite-repeat-title text-sm font-semibold text-surface-900 m-0"
          >
            {{ title(itemId, index) }}
          </h5>
          <Button
            v-if="!state.readOnly"
            icon="pi pi-trash"
            text
            rounded
            size="small"
            severity="secondary"
            :aria-label="`Remove ${title(itemId, index)}`"
            :disabled="!canRemove"
            @click="remove(itemId)"
          />
        </div>
        <CoverageRewriteFieldList
          :fields="fieldsFor(itemId)"
          :columns="group.field_columns ?? 1"
          :layout="group.field_layout"
          :label-placement="group.label_placement"
        />
      </section>
    </template>
    <p
      v-if="!items.length && !(state.design && !group.fields.length)"
      class="rewrite-repeat-empty text-sm m-0"
    >
      No {{ noun(2) }} {{ state.readOnly ? "listed" : "yet" }}.
    </p>
    <div v-if="!state.readOnly && group.fields.length" class="rewrite-repeat-foot">
      <Button
        ref="addButton"
        :label="`Add ${noun(1)}`"
        icon="pi pi-plus"
        text
        size="small"
        :disabled="!canAdd"
        :aria-describedby="error ? errorId : undefined"
        @click="add"
      />
      <span v-if="!state.design && !canAdd" class="rewrite-repeat-limit text-xs">
        Up to {{ settings.max_items }} {{ noun(settings.max_items) }}.
      </span>
    </div>
    <small
      v-if="error"
      :id="errorId"
      class="rewrite-repeat-error block text-red-600"
      role="alert"
      >{{ error }}</small
    >
  </div>
</template>
<style scoped>
.rewrite-repeat {
  container: rewrite-repeat / inline-size;
}
.rewrite-repeat-empty {
  padding: var(--rewrite-row-pad-y) var(--rewrite-row-pad-x);
  color: var(--rewrite-muted);
}
.rewrite-repeat-item + .rewrite-repeat-item {
  border-top: 1px solid var(--group-line);
}
.rewrite-repeat-item-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
  min-height: calc(var(--rewrite-control-height) + 2 * var(--rewrite-row-pad-y));
  padding: 0.25rem 0.5rem 0.25rem var(--rewrite-row-pad-x);
  background: color-mix(in srgb, var(--group-line) 22%, transparent);
  border-bottom: 1px solid var(--group-line);
}
.rewrite-repeat-title {
  min-width: 0;
}
.rewrite-repeat-foot {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.25rem 0.75rem;
  min-height: calc(var(--rewrite-control-height) + 2 * var(--rewrite-row-pad-y));
  padding: 0.375rem 0.5rem;
  border-top: 1px solid var(--group-line);
}
.rewrite-repeat-limit {
  color: var(--rewrite-muted);
}
.rewrite-repeat-error {
  padding: 0 var(--rewrite-row-pad-x) var(--rewrite-row-pad-y);
}
.rewrite-repeat-lines {
  min-width: 0;
}
.rewrite-repeat-line {
  display: grid;
  grid-template-columns: var(--repeat-tracks);
  gap: 0.5rem;
  align-items: start;
  padding: var(--rewrite-row-pad-y) 0.5rem var(--rewrite-row-pad-y) var(--rewrite-row-pad-x);
}
.rewrite-repeat-line + .rewrite-repeat-line {
  border-top: 1px solid var(--group-line);
}
.rewrite-repeat-line-head {
  align-items: end;
  padding-block: var(--rewrite-band-pad-y);
}
.rewrite-repeat-heading {
  min-width: 0;
  font-size: 0.875rem;
  line-height: 1.25rem;
  font-weight: 600;
  color: var(--group-head-text);
}
.rewrite-repeat-index {
  display: flex;
  align-items: center;
  min-height: var(--rewrite-control-height);
  font-weight: 600;
  color: var(--rewrite-muted);
}
/* Visually hidden on wide lines, where the column says what the number counts. */
.rewrite-repeat-prefix {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
  white-space: nowrap;
}
.rewrite-repeat-cell {
  min-width: 0;
}
.rewrite-repeat-cell-label {
  display: none;
  margin-bottom: 0.15rem;
  font-size: 0.75rem;
  line-height: 1rem;
  color: var(--rewrite-muted);
}
.rewrite-repeat-remove {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  min-height: var(--rewrite-control-height);
}
/* Narrow lines stack: the item number becomes a heading and each answer gets its caption. */
@container rewrite-repeat (max-width: 36rem) {
  .rewrite-repeat-line-head {
    display: none;
  }
  .rewrite-repeat-line {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    row-gap: 0.4rem;
  }
  .rewrite-repeat-index {
    grid-column: 1 / span 1;
    color: var(--p-text-color);
  }
  .rewrite-repeat-prefix {
    position: static;
    width: auto;
    height: auto;
    overflow: visible;
    clip-path: none;
    white-space: pre;
  }
  .rewrite-repeat-remove {
    grid-column: 2;
    grid-row: 1;
  }
  .rewrite-repeat-cell-label {
    display: block;
  }
}
</style>
