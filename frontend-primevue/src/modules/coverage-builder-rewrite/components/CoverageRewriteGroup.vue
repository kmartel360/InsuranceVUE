<script setup lang="ts">
import { computed } from "vue";
import type { CoverageGroup } from "../services/coverageBuilderApi";
import CoverageRewriteFieldList from "./CoverageRewriteFieldList.vue";
import CoverageRewriteRepeatGroup from "./CoverageRewriteRepeatGroup.vue";
import CoverageRewriteTableGroup from "./CoverageRewriteTableGroup.vue";
import { useRenderer } from "./rendererContext";

const props = defineProps<{ group: CoverageGroup }>();
const state = useRenderer();
const visibleFields = computed(() =>
  props.group.fields.filter((field) => state.visible.has(field.id)),
);
// Repeating groups always show, so staff can add the first item.
const shown = computed(
  () =>
    state.design ||
    props.group.kind === "repeat" ||
    (props.group.kind === "table"
      ? !!props.group.table?.rows.some((row) => state.rows.has(row.id))
      : visibleFields.value.length > 0),
);
</script>
<template>
  <section
    v-if="shown"
    class="rewrite-group"
    :class="[
      `rewrite-group--${group.tone ?? 'neutral'}`,
      { 'rewrite-group--toned': group.tone && group.tone !== 'neutral' },
    ]"
  >
    <h4 v-if="group.title" class="rewrite-group-title text-sm font-semibold m-0">
      {{ group.title }}
    </h4>
    <CoverageRewriteTableGroup
      v-if="group.kind === 'table' && group.table"
      :table="group.table"
      :title="group.title"
    />
    <CoverageRewriteRepeatGroup
      v-else-if="group.kind === 'repeat' && group.repeat"
      :group="group"
    />
    <p v-else-if="state.design && !group.fields.length" class="rewrite-group-empty text-sm p-3 m-0">
      No fields yet.
    </p>
    <CoverageRewriteFieldList
      v-else
      :fields="group.fields"
      :columns="group.field_columns ?? 1"
      :layout="group.field_layout"
      :label-placement="group.label_placement"
    />
  </section>
</template>
<style scoped>
.rewrite-group {
  --group-bg: var(--p-content-background);
  --group-line: var(--p-content-border-color);
  --group-head-bg: transparent;
  --group-head-text: var(--p-text-color);
  border: 1px solid var(--group-line);
  border-radius: 0.5rem;
  overflow-wrap: anywhere;
  min-width: 0;
  background: var(--group-bg);
}
/* Surface tokens flip under .app-dark, so mixing against them adapts tones to both themes. */
.rewrite-group--toned {
  --group-bg: color-mix(in srgb, var(--tone) 6%, var(--p-content-background));
  --group-line: color-mix(in srgb, var(--tone) 30%, var(--p-content-background));
  --group-head-bg: color-mix(in srgb, var(--tone) 13%, var(--p-content-background));
  --group-head-text: color-mix(in srgb, var(--tone) 50%, var(--p-text-hover-color));
}
.rewrite-group--blue {
  --tone: var(--p-blue-500);
}
.rewrite-group--green {
  --tone: var(--p-green-500);
}
.rewrite-group--amber {
  --tone: var(--p-amber-500);
}
.rewrite-group--rose {
  --tone: var(--p-rose-500);
}
.rewrite-group--violet {
  --tone: var(--p-violet-500);
}
.rewrite-group-title {
  /* A title is exactly one row tall, so it lines up with a table heading or a field row beside it. */
  padding: var(--rewrite-band-pad-y) var(--rewrite-row-pad-x);
  line-height: 1.25rem;
  color: var(--group-head-text);
  background: var(--group-head-bg);
  border-bottom: 1px solid var(--group-line);
  border-radius: 0.5rem 0.5rem 0 0;
}
.rewrite-group-empty {
  color: var(--rewrite-muted);
}
</style>
