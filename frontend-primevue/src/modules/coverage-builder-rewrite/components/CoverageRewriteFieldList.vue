<script setup lang="ts">
import { computed } from "vue";
import type { CoverageField, CoverageGroup } from "../services/coverageBuilderApi";
import { fieldLines } from "../services/definition";
import CoverageRewriteField from "./CoverageRewriteField.vue";
import { useRenderer } from "./rendererContext";

const props = defineProps<{
  fields: CoverageField[];
  columns: CoverageGroup["field_columns"];
  layout?: CoverageGroup["field_layout"];
  labelPlacement?: CoverageGroup["label_placement"];
}>();
const state = useRenderer();
const lines = computed(() =>
  fieldLines(props.fields, props.columns, props.layout)
    .map((line) => {
      // Fill legacy column gaps without inventing fields or changing saved identities.
      const cells: { field?: CoverageField; span: number; shown: boolean }[] = [];
      let next = 1;
      for (const cell of line) {
        while (next < cell.start) {
          cells.push({ span: 1, shown: false });
          next++;
        }
        cells.push({
          field: cell.field,
          span: cell.span,
          shown: state.design || state.visible.has(cell.field.id),
        });
        next += cell.span;
      }
      return cells;
    })
    .filter((line) => line.some((cell) => cell.shown)),
);
const placement = computed(
  () => props.labelPlacement ?? (state.definition.layout === "standard" ? "above" : "beside"),
);
</script>
<template>
  <div
    class="rewrite-field-list"
    :class="[`rewrite-field-list--${placement}`, { 'rewrite-field-list--design': state.design }]"
  >
    <div
      v-for="(line, index) in lines"
      :key="index"
      class="rewrite-field-line"
      :class="[
        `rewrite-field-line--${columns}`,
        {
          'rewrite-field-line--empty':
            columns > 1 && line.every((cell) => !cell.shown || cell.field?.type === 'spacer'),
        },
      ]"
    >
      <div
        v-for="(cell, cellIndex) in line"
        :key="cell.field?.id ?? `gap-${cellIndex}`"
        class="rewrite-field-cell"
        :class="{
          'rewrite-field-cell--blank':
            !cell.shown || (columns > 1 && cell.field?.type === 'spacer'),
        }"
        :style="{ '--cell-span': cell.span, '--cell-span-two': Math.min(cell.span, 2) }"
      >
        <CoverageRewriteField v-if="cell.shown && cell.field" :field="cell.field" />
      </div>
    </div>
  </div>
</template>
<style scoped>
.rewrite-field-list {
  container: rewrite-fields / inline-size;
}
.rewrite-field-line {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  align-items: stretch;
}
.rewrite-field-line + .rewrite-field-line,
.rewrite-field-cell + .rewrite-field-cell {
  border-top: 1px solid var(--group-line);
}
.rewrite-field-cell {
  min-width: 0;
}
.rewrite-field-cell > :deep(.rewrite-field) {
  height: 100%;
}
.rewrite-field-list:not(.rewrite-field-list--design) .rewrite-field-cell--blank {
  display: none;
}
.rewrite-field-list:where(:not(.rewrite-field-list--design)) .rewrite-field-line--empty {
  display: none;
}
.rewrite-field-list--above :deep(.rewrite-field-row:not(.rewrite-field-row--checkbox)) {
  grid-template-columns: minmax(0, 1fr);
  align-items: start;
}
.rewrite-field-list--above :deep(.rewrite-field-row > .rewrite-field-label) {
  padding-block: 0;
}
.rewrite-field-list--above :deep(.rewrite-field-row--checkbox > .rewrite-field-label) {
  padding-block: calc((var(--rewrite-control-height) - var(--rewrite-label-leading)) / 2);
}
.rewrite-field-list--beside :deep(.rewrite-field-row:not(.rewrite-field-row--full)) {
  grid-template-columns: minmax(0, 42fr) minmax(0, 58fr);
}
@container rewrite-fields (min-width: 24rem) {
  .rewrite-field-list--above .rewrite-field-line--2,
  .rewrite-field-list--above .rewrite-field-line--4 {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .rewrite-field-list--above
    :is(.rewrite-field-line--2, .rewrite-field-line--4)
    > .rewrite-field-cell {
    display: block;
    grid-column: span var(--cell-span-two);
    border: 0;
    box-shadow: inset 1px 0 var(--group-line);
  }
}
@container rewrite-fields (min-width: 36rem) {
  .rewrite-field-list--above .rewrite-field-line--3 {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
  .rewrite-field-list--above .rewrite-field-line--3 > .rewrite-field-cell {
    display: block;
    grid-column: span var(--cell-span);
    border: 0;
    box-shadow: inset 1px 0 var(--group-line);
  }
}
@container rewrite-fields (min-width: 40rem) {
  .rewrite-field-list--beside .rewrite-field-line--2,
  .rewrite-field-list--beside .rewrite-field-line--4 {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .rewrite-field-list--beside
    :is(.rewrite-field-line--2, .rewrite-field-line--4)
    > .rewrite-field-cell {
    display: block;
    grid-column: span var(--cell-span-two);
    border: 0;
    box-shadow: inset 1px 0 var(--group-line);
  }
}
@container rewrite-fields (min-width: 48rem) {
  .rewrite-field-list--above .rewrite-field-line--4 {
    grid-template-columns: repeat(4, minmax(0, 1fr));
  }
  .rewrite-field-list--above .rewrite-field-line--4 > .rewrite-field-cell {
    grid-column: span var(--cell-span);
  }
}
@container rewrite-fields (min-width: 60rem) {
  .rewrite-field-list--beside .rewrite-field-line--3 {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
  .rewrite-field-list--beside .rewrite-field-line--3 > .rewrite-field-cell {
    display: block;
    grid-column: span var(--cell-span);
    border: 0;
    box-shadow: inset 1px 0 var(--group-line);
  }
}
@container rewrite-fields (min-width: 80rem) {
  .rewrite-field-list--beside .rewrite-field-line--4 {
    grid-template-columns: repeat(4, minmax(0, 1fr));
  }
  .rewrite-field-list--beside .rewrite-field-line--4 > .rewrite-field-cell {
    grid-column: span var(--cell-span);
  }
}
</style>
