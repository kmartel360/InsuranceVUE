<script setup lang="ts">
import { onMounted, onUnmounted, ref } from "vue";
import Button from "primevue/button";
import Message from "primevue/message";
import CoverageRewriteRenderer from "../components/CoverageRewriteRenderer.vue";
import type { Answers, CoverageDefinition, SourceContext } from "../services/coverageBuilderApi";
import { activeOutput, isAnswers, isSourceContext } from "../services/definition";
import {
  isPageAnswers,
  isPreviewBlocks,
  pageOutput,
  type PageAnswers,
  type PreviewBlock,
} from "../services/pageDefinition";

const definition = ref<CoverageDefinition | null>(null);
const answers = ref<Answers>({});
const blocks = ref<PreviewBlock[] | null>(null);
const pageAnswers = ref<PageAnswers>({});
const lockedAnswers = ref<PageAnswers>({});
const context = ref<SourceContext | null>(null);
const readOnly = ref(false);
const validate = ref(false);
const output = ref("");
const error = ref("");
// What the host is previewing. A new scope is a different page, so it starts a fresh test session.
let scope = "";
function receive(event: MessageEvent) {
  if (event.origin !== location.origin || event.source !== parent || parent === window) return;
  const data = event.data;
  if (data?.type !== "coverage-builder-rewrite:render") return;
  if (data.blocks !== undefined) {
    if (
      !isPreviewBlocks(data.blocks) ||
      !isPageAnswers(data.answers) ||
      (data.lockedAnswers !== undefined && !isPageAnswers(data.lockedAnswers))
    )
      return;
    blocks.value = data.blocks;
    pageAnswers.value = data.answers;
    lockedAnswers.value = isPageAnswers(data.lockedAnswers) ? data.lockedAnswers : {};
    definition.value = null;
  } else {
    if (!isAnswers(data.answers)) return;
    definition.value = data.definition;
    answers.value = data.answers;
    lockedAnswers.value = {};
    blocks.value = null;
  }
  context.value = isSourceContext(data.context) ? data.context : null;
  readOnly.value = data.readonly === true;
  const next = typeof data.scope === "string" ? data.scope : "";
  if (next !== scope) {
    scope = next;
    validate.value = false;
    output.value = "";
    error.value = "";
    window.scrollTo({ top: 0 });
  }
}
// Lists in answers (checkbox groups, repeating items) can be reactive proxies, which
// postMessage cannot clone; answers are plain JSON, so a JSON copy is exact.
const post = (value: Answers | PageAnswers) =>
  parent.postMessage(
    { type: "coverage-builder-rewrite:answers", answers: JSON.parse(JSON.stringify(value)) },
    location.origin,
  );
function update(value: Answers) {
  answers.value = value;
  output.value = "";
  post(value);
}
function updateBlock(id: string, value: Answers) {
  const next: PageAnswers = JSON.parse(JSON.stringify({ ...pageAnswers.value, [id]: value }));
  pageAnswers.value = next;
  output.value = "";
  post(next);
}
function reset() {
  if (blocks.value) {
    pageAnswers.value = {};
    output.value = "";
    post({});
  } else {
    update({});
  }
  validate.value = false;
}
function check() {
  validate.value = true;
  error.value = "";
  try {
    output.value = JSON.stringify(
      blocks.value
        ? pageOutput(blocks.value, pageAnswers.value, context.value, lockedAnswers.value)
        : activeOutput(definition.value!, answers.value, context.value),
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
    <template v-if="blocks || definition">
      <div v-if="blocks" class="space-y-6">
        <section
          v-for="(block, index) in blocks"
          :key="block.id"
          :aria-labelledby="`preview-block-${block.id}`"
          :class="{ 'pt-6 border-t border-surface-200': index > 0 }"
        >
          <h2
            :id="`preview-block-${block.id}`"
            class="text-xs font-semibold text-surface-500 uppercase tracking-wider m-0 mb-2"
          >
            {{ block.title }}
          </h2>
          <CoverageRewriteRenderer
            :definition="block.definition"
            :model-value="pageAnswers[block.id] ?? {}"
            :locked-answers="lockedAnswers[block.id] ?? {}"
            :context="context"
            :readonly="readOnly"
            :validate="validate"
            @update:model-value="updateBlock(block.id, $event)"
          />
        </section>
      </div>
      <CoverageRewriteRenderer
        v-else-if="definition"
        :definition="definition"
        :model-value="answers"
        :context="context"
        :readonly="readOnly"
        :validate="validate"
        @update:model-value="update"
      />
      <div v-if="!readOnly" class="flex flex-wrap gap-2 mt-4">
        <Button label="Check answers" size="small" @click="check" />
        <Button label="Reset test answers" severity="secondary" size="small" @click="reset" />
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
