<script setup lang="ts">
import { onMounted, onUnmounted, ref } from "vue";
import Button from "primevue/button";
import Message from "primevue/message";
import CoverageRewriteRenderer from "../components/CoverageRewriteRenderer.vue";
import type { Answers, CoverageDefinition, SourceContext } from "../services/coverageBuilderApi";
import { activeOutput, isAnswers, isSourceContext } from "../services/definition";

const definition = ref<CoverageDefinition | null>(null);
const answers = ref<Answers>({});
const context = ref<SourceContext | null>(null);
const validate = ref(false);
const output = ref("");
const error = ref("");
function receive(event: MessageEvent) {
  if (event.origin !== location.origin || event.source !== parent || parent === window) return;
  if (event.data?.type !== "coverage-builder-rewrite:render" || !isAnswers(event.data.answers))
    return;
  definition.value = event.data.definition;
  answers.value = event.data.answers;
  context.value = isSourceContext(event.data.context) ? event.data.context : null;
}
function update(value: Answers) {
  answers.value = value;
  output.value = "";
  parent.postMessage({ type: "coverage-builder-rewrite:answers", answers: value }, location.origin);
}
function check() {
  validate.value = true;
  error.value = "";
  try {
    output.value = JSON.stringify(
      activeOutput(definition.value!, answers.value, context.value),
      null,
      2,
    );
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : "Invalid form rules.";
  }
}
onMounted(() => {
  window.addEventListener("message", receive);
  parent.postMessage({ type: "coverage-builder-rewrite:ready" }, location.origin);
});
onUnmounted(() => window.removeEventListener("message", receive));
</script>
<template>
  <main class="p-4">
    <template v-if="definition">
      <CoverageRewriteRenderer
        :definition="definition"
        :model-value="answers"
        :context="context"
        :validate="validate"
        @update:model-value="update"
      />
      <div class="flex flex-wrap gap-2 mt-4">
        <Button label="Check answers" size="small" @click="check" />
        <Button
          label="Reset test answers"
          severity="secondary"
          size="small"
          @click="
            update({});
            validate = false;
          "
        />
      </div>
      <Message v-if="error" severity="error" class="mt-3">{{ error }}</Message>
      <details v-if="output" class="mt-3 text-sm text-surface-700">
        <summary>Active output (hidden answers excluded)</summary>
        <pre class="whitespace-pre-wrap break-words">{{ output }}</pre>
      </details>
    </template>
    <p v-else role="status" class="text-sm text-surface-500">
      Open Test form from Coverage Builder Rewrite.
    </p>
  </main>
</template>
