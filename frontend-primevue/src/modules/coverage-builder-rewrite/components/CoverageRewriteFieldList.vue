<script setup lang="ts">
import { computed } from "vue";
import type { CoverageField } from "../services/coverageBuilderApi";
import CoverageRewriteField from "./CoverageRewriteField.vue";
import { useRenderer } from "./rendererContext";

const props = defineProps<{
  /** Visible fields only, in definition order. */
  fields: CoverageField[];
  columns: 1 | 2;
}>();
const state = useRenderer();
const split = computed(() =>
  ([1, 2] as const).map((column) => props.fields.filter((field) => (field.column ?? 1) === column)),
);
// Blank rows only line up fields side by side, so a column of blank rows counts as empty.
const answerable = (list: CoverageField[]) => list.some((field) => field.type !== "spacer");
// When conditions empty one column, the other takes the full width instead of leaving a gap.
const twoUp = computed(
  () => props.columns === 2 && (state.design || split.value.every(answerable)),
);
const live = computed(() => props.columns === 2 && !state.design);
const merged = computed(() =>
  live.value ? props.fields.filter((field) => field.type !== "spacer") : props.fields,
);
</script>
<template>
  <div v-if="twoUp" class="rewrite-field-list">
    <div class="rewrite-field-columns" :class="{ 'rewrite-field-columns--live': live }">
      <div v-for="(list, index) in split" :key="index" class="rewrite-field-column">
        <CoverageRewriteField v-for="field in list" :key="field.id" :field="field" />
        <p v-if="!list.length" class="rewrite-field-column-empty text-sm m-0">
          No fields in column {{ index + 1 }}.
        </p>
      </div>
    </div>
  </div>
  <template v-else>
    <CoverageRewriteField v-for="field in merged" :key="field.id" :field="field" />
  </template>
</template>
<style scoped>
.rewrite-field-list {
  container: rewrite-fields / inline-size;
}
.rewrite-field-columns {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
}
.rewrite-field-column {
  min-width: 0;
}
.rewrite-field-column + .rewrite-field-column {
  border-top: 1px solid var(--group-line);
}
/* Stacked columns drop blank rows; design keeps them selectable. */
.rewrite-field-columns--live :deep(.rewrite-field--spacer) {
  display: none;
}
.rewrite-field-columns--live :deep(.rewrite-field--spacer:first-child + .rewrite-field) {
  border-top: 0;
}
.rewrite-field-column-empty {
  padding: var(--rewrite-row-pad-y) var(--rewrite-row-pad-x);
  color: var(--rewrite-muted);
}
/* Two field columns need room for two label/control pairs; narrower groups stack them. */
@container rewrite-fields (min-width: 40rem) {
  .rewrite-field-columns {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .rewrite-field-column + .rewrite-field-column {
    border-top: 0;
    border-left: 1px solid var(--group-line);
  }
  .rewrite-field-columns--live :deep(.rewrite-field--spacer) {
    display: block;
  }
  .rewrite-field-columns--live :deep(.rewrite-field--spacer:first-child + .rewrite-field) {
    border-top: 1px solid var(--group-line);
  }
}
</style>
