<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from "vue";
import { useRouter } from "vue-router";
import Button from "primevue/button";
import Checkbox from "primevue/checkbox";
import type { Answers, CoverageDefinition, SourceContext } from "../services/coverageBuilderApi";
import { isAnswers } from "../services/definition";
const props = withDefaults(
  defineProps<{
    definition: CoverageDefinition;
    modelValue: Answers;
    context?: SourceContext | null;
  }>(),
  { context: null },
);
const emit = defineEmits<{ "update:modelValue": [Answers] }>();
const router = useRouter();
const frame = ref<HTMLIFrameElement>();
const viewport = ref<HTMLElement>();
const width = ref(1100);
const fit = ref(true);
const available = ref(1100);
const ready = ref(false);
const failed = ref(false);
const scale = computed(() => (fit.value ? Math.min(1, available.value / width.value) : 1));
const src = router.resolve({ name: "coverage-builder-rewrite-preview" }).href;
let observer: ResizeObserver | undefined;
let timeout: ReturnType<typeof setTimeout>;
function send() {
  if (ready.value)
    frame.value?.contentWindow?.postMessage(
      {
        type: "coverage-builder-rewrite:render",
        definition: JSON.parse(JSON.stringify(props.definition)),
        answers: JSON.parse(JSON.stringify(props.modelValue)),
        context: props.context ? JSON.parse(JSON.stringify(props.context)) : null,
      },
      location.origin,
    );
}
function receive(event: MessageEvent) {
  if (event.origin !== location.origin || event.source !== frame.value?.contentWindow) return;
  if (event.data?.type === "coverage-builder-rewrite:ready") {
    ready.value = true;
    failed.value = false;
    clearTimeout(timeout);
    send();
  } else if (
    event.data?.type === "coverage-builder-rewrite:answers" &&
    isAnswers(event.data.answers)
  ) {
    emit("update:modelValue", event.data.answers);
  }
}
watch(() => [props.definition, props.modelValue, props.context], send, { deep: true });
onMounted(() => {
  window.addEventListener("message", receive);
  observer = new ResizeObserver((entries) => {
    available.value = entries[0]?.contentRect.width ?? 1100;
  });
  if (viewport.value) {
    available.value = viewport.value.clientWidth;
    observer.observe(viewport.value);
  }
  timeout = setTimeout(() => {
    if (!ready.value) failed.value = true;
  }, 15000);
});
onUnmounted(() => {
  window.removeEventListener("message", receive);
  observer?.disconnect();
  clearTimeout(timeout);
});
</script>
<template>
  <div>
    <div class="flex flex-wrap items-center gap-2 mb-3" role="group" aria-label="Preview viewport">
      <Button
        label="Desktop"
        icon="pi pi-desktop"
        size="small"
        :severity="width === 1100 ? 'primary' : 'secondary'"
        :aria-pressed="width === 1100"
        @click="width = 1100"
      />
      <Button
        label="Mobile"
        icon="pi pi-mobile"
        size="small"
        :severity="width === 390 ? 'primary' : 'secondary'"
        :aria-pressed="width === 390"
        @click="width = 390"
      />
      <Checkbox v-model="fit" input-id="rewrite-preview-fit" binary /><label
        for="rewrite-preview-fit"
        class="text-sm text-surface-700"
        >Fit</label
      >
      <span class="text-sm text-surface-500">{{ width }}px · {{ Math.round(scale * 100) }}%</span>
    </div>
    <p v-if="failed" role="alert" class="text-sm text-red-600">
      Preview did not load. Check your session, then reopen Test form.
    </p>
    <div
      ref="viewport"
      class="overflow-auto border border-surface-200 rounded-lg bg-surface-0"
      tabindex="0"
      aria-label="Form preview viewport"
    >
      <div :style="{ width: `${width * scale}px`, height: `${680 * scale}px` }">
        <iframe
          ref="frame"
          :src="src"
          title="Coverage form test preview"
          class="border-0 origin-top-left"
          :style="{ width: `${width}px`, height: '680px', transform: `scale(${scale})` }"
        />
      </div>
    </div>
    <p class="text-sm text-surface-500">
      Test answers stay in this editor only. They are never saved with the component.
    </p>
  </div>
</template>
