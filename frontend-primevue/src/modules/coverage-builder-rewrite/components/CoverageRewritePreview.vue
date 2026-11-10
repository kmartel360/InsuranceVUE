<script setup lang="ts">
import { computed } from "vue";
import type { Answers, CoverageDefinition, SourceContext } from "../services/coverageBuilderApi";
import { isAnswers } from "../services/definition";
import CoverageRewritePreviewFrame from "./CoverageRewritePreviewFrame.vue";
const props = withDefaults(
  defineProps<{
    definition: CoverageDefinition;
    modelValue: Answers;
    context?: SourceContext | null;
  }>(),
  { context: null },
);
const emit = defineEmits<{ "update:modelValue": [Answers] }>();
const message = computed(() => ({
  definition: props.definition,
  answers: props.modelValue,
  context: props.context,
}));
function receive(answers: unknown) {
  if (isAnswers(answers)) emit("update:modelValue", answers);
}
</script>
<template>
  <CoverageRewritePreviewFrame
    :message="message"
    note="Test answers stay in this editor only. They are never saved with the component."
    @answers="receive"
  />
</template>
