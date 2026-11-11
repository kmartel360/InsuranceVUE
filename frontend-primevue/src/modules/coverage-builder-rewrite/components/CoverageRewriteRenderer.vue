<script setup lang="ts">
import { computed, provide, useId } from "vue";
import Message from "primevue/message";
import type {
  Answer,
  Answers,
  CoverageDefinition,
  CoverageGroup,
  CoverageSection,
  SourceContext,
} from "../services/coverageBuilderApi";
import {
  activeFields,
  activeRows,
  answerErrors,
  effectiveAnswers,
  fieldsOf,
  rowsOf,
} from "../services/definition";
import CoverageRewriteGroup from "./CoverageRewriteGroup.vue";
import { rendererKey, type RendererState } from "./rendererContext";

const props = withDefaults(
  defineProps<{
    definition: CoverageDefinition;
    modelValue: Answers;
    lockedAnswers?: Answers;
    /** Account and member data for locked fields and member pickers. */
    context?: SourceContext | null;
    design?: boolean;
    selectedId?: string;
    readonly?: boolean;
    validate?: boolean;
  }>(),
  { context: null, design: false, readonly: false, validate: false },
);
const emit = defineEmits<{ "update:modelValue": [Answers]; select: [string] }>();
// Reads use effective answers (defaults and locked values); writes always go to the raw answers.
const answers = computed(() =>
  effectiveAnswers(props.definition, props.modelValue, props.context, props.lockedAnswers),
);
const evaluation = computed(() => {
  try {
    const fields = props.design
      ? fieldsOf(props.definition)
      : activeFields(props.definition, answers.value);
    return {
      visible: new Set(fields.map((field) => field.id)),
      rows: props.design
        ? new Set(rowsOf(props.definition).map((row) => row.id))
        : activeRows(props.definition, answers.value, fields),
      errors: props.validate
        ? answerErrors(
            props.definition,
            props.modelValue,
            props.context,
            props.lockedAnswers,
          )
        : {},
      error: "",
    };
  } catch (error) {
    return {
      visible: new Set<string>(),
      rows: new Set<string>(),
      errors: {} as Record<string, string>,
      error: error instanceof Error ? error.message : "Invalid form rules.",
    };
  }
});
const uid = useId();
const state: RendererState = {
  get definition() {
    return props.definition;
  },
  get answers() {
    return answers.value;
  },
  get raw() {
    return props.modelValue;
  },
  get errors() {
    return evaluation.value.errors;
  },
  get visible() {
    return evaluation.value.visible;
  },
  get rows() {
    return evaluation.value.rows;
  },
  get context() {
    return props.context;
  },
  get design() {
    return props.design;
  },
  get readOnly() {
    return props.readonly;
  },
  get selectedId() {
    return props.selectedId;
  },
  uid,
  setAnswer(key: string, value: Answer) {
    emit("update:modelValue", { ...props.modelValue, [key]: value });
  },
  setAnswers(next: Answers) {
    emit("update:modelValue", next);
  },
  select(id: string) {
    emit("select", id);
  },
};
provide(rendererKey, state);

type Band =
  | { key: string; span: true; group: CoverageGroup }
  | { key: string; span: false; columns: CoverageGroup[][] };
/**
 * Two-column sections read top to bottom in bands: consecutive regular groups share a
 * two-column band, and a spanning group takes a full-width band of its own.
 */
function bandsOf(section: CoverageSection): Band[] {
  if (section.columns !== 2) return [{ key: section.id, span: false, columns: [section.groups] }];
  const bands: Band[] = [];
  let current: CoverageGroup[][] | null = null;
  for (const group of section.groups) {
    if (group.span) {
      bands.push({ key: group.id, span: true, group });
      current = null;
      continue;
    }
    if (!current) {
      current = [[], []];
      bands.push({ key: group.id, span: false, columns: current });
    }
    current[group.column === 2 ? 1 : 0]!.push(group);
  }
  return bands;
}
</script>
<template>
  <div class="rewrite-form" :class="`rewrite-form--${definition.layout}`">
    <Message v-if="evaluation.error" severity="error" :closable="false">{{
      evaluation.error
    }}</Message>
    <p v-if="!definition.sections.length" class="text-sm text-surface-500">
      Add a section to begin.
    </p>
    <section v-for="section in definition.sections" :key="section.id" class="rewrite-section">
      <h3 v-if="section.title" class="text-base font-semibold text-surface-900 m-0 mb-3">
        {{ section.title }}
      </h3>
      <div class="rewrite-bands">
        <template v-for="band in bandsOf(section)" :key="band.key">
          <CoverageRewriteGroup v-if="band.span" :group="band.group" />
          <div
            v-else
            class="rewrite-columns"
            :class="{ 'rewrite-columns--two': section.columns === 2 }"
          >
            <div v-for="(groups, index) in band.columns" :key="index" class="rewrite-column">
              <CoverageRewriteGroup v-for="group in groups" :key="group.id" :group="group" />
            </div>
          </div>
        </template>
      </div>
    </section>
  </div>
</template>
<style scoped>
.rewrite-form {
  container: rewrite-form / inline-size;
  /* Height of a size="small" control, so text-only cells and labels line up with inputs. */
  --rewrite-control-height: calc(
    var(--p-form-field-sm-font-size) * 1.5 + var(--p-form-field-sm-padding-y) * 2 + 2px
  );
  /*
   * One row rhythm for every group: field rows, table rows, group titles and table headings are
   * all one control height plus the same padding, so groups placed side by side line up row for row.
   */
  --rewrite-row-pad-x: 0.85rem;
  --rewrite-row-pad-y: 0.5rem;
  --rewrite-band-pad-y: calc(
    var(--rewrite-row-pad-y) + (var(--rewrite-control-height) - 1.25rem) / 2
  );
  /* Two label lines fill exactly one control height, so a wrapped label doesn't grow its row. */
  --rewrite-label-leading: calc(var(--rewrite-control-height) / 2);
  /* Plain muted text dips under 4.5:1 on tinted groups. */
  --rewrite-muted: color-mix(in srgb, var(--p-text-muted-color) 80%, var(--p-text-color));
}
.rewrite-section + .rewrite-section {
  margin-top: 1.5rem;
}
.rewrite-bands,
.rewrite-columns,
.rewrite-column {
  display: grid;
  gap: 1rem;
  align-items: start;
  min-width: 0;
}
@container rewrite-form (min-width: 52rem) {
  .rewrite-columns--two {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
