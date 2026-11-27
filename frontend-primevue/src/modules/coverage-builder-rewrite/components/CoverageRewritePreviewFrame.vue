<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from "vue";
import { useRouter } from "vue-router";
import Button from "primevue/button";
import Checkbox from "primevue/checkbox";

/**
 * Hosts the sandboxed preview page: viewport sizing, the ready handshake and message passing.
 * It knows nothing about definitions; callers decide what the render message contains and how
 * to read the answers the preview reports back.
 */
const props = withDefaults(
  defineProps<{
    message: Record<string, unknown>;
    note: string;
    failureAction?: string;
    height?: number;
  }>(),
  { failureAction: "reopen Test form", height: 680 },
);
const emit = defineEmits<{ answers: [unknown] }>();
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
// What the preview already shows, as JSON: the rest of the last render and its latest answers.
// Sending the preview's own answers back could land after newer input and undo it.
let shownRest: string | null = null;
let shownAnswers: string | null = null;
function send() {
  if (!ready.value) return;
  const { answers, ...rest } = props.message;
  const restJson = JSON.stringify(rest);
  const answersJson = JSON.stringify(answers ?? null);
  if (restJson === shownRest && answersJson === shownAnswers) return;
  shownRest = restJson;
  shownAnswers = answersJson;
  frame.value?.contentWindow?.postMessage(
    {
      type: "coverage-builder-rewrite:render",
      ...JSON.parse(JSON.stringify(props.message)),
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
    shownRest = shownAnswers = null;
    send();
  } else if (event.data?.type === "coverage-builder-rewrite:answers") {
    shownAnswers = JSON.stringify(event.data.answers ?? null);
    emit("answers", event.data.answers);
  }
}
watch(() => props.message, send, { deep: true });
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
      Preview did not load. Check your session, then {{ failureAction }}.
    </p>
    <div
      ref="viewport"
      class="overflow-auto border border-surface-200 rounded-[2px] bg-surface-0"
      tabindex="0"
      aria-label="Form preview viewport"
    >
      <div :style="{ width: `${width * scale}px`, height: `${height * scale}px` }">
        <iframe
          ref="frame"
          :src="src"
          title="Coverage form test preview"
          class="border-0 origin-top-left"
          :style="{ width: `${width}px`, height: `${height}px`, transform: `scale(${scale})` }"
        />
      </div>
    </div>
    <p class="text-sm text-surface-500">{{ note }}</p>
  </div>
</template>
