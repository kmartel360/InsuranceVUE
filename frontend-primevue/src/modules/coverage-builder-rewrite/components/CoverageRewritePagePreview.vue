<script setup lang="ts">
import { computed } from "vue";
import type { SourceContext } from "../services/coverageBuilderApi";
import { isPageAnswers, type PageAnswers, type PreviewBlock } from "../services/pageDefinition";
import CoverageRewritePreviewFrame from "./CoverageRewritePreviewFrame.vue";
const props = withDefaults(
  defineProps<{
    blocks: PreviewBlock[];
    modelValue: PageAnswers;
    context?: SourceContext | null;
    /** Changing it starts a fresh test session in the preview, as when another page is shown. */
    scope?: string;
    note?: string;
    failureAction?: string;
  }>(),
  {
    context: null,
    scope: "",
    note: "Test answers stay in this editor only. They are never saved with the page.",
    failureAction: "reload this page",
  },
);
const emit = defineEmits<{ "update:modelValue": [PageAnswers] }>();
const message = computed(() => ({
  blocks: props.blocks,
  answers: props.modelValue,
  context: props.context,
  scope: props.scope,
}));
function receive(answers: unknown) {
  if (isPageAnswers(answers)) emit("update:modelValue", answers);
}
</script>
<template>
  <CoverageRewritePreviewFrame
    :message="message"
    :height="760"
    :failure-action="failureAction"
    :note="note"
    @answers="receive"
  />
</template>
