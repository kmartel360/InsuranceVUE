<script setup lang="ts">
import { onMounted, onUnmounted, ref, shallowRef, watch } from "vue";
import Button from "primevue/button";
import Message from "primevue/message";
import Skeleton from "primevue/skeleton";
import type { PDFDocumentProxy, PDFDocumentLoadingTask, RenderTask } from "pdfjs-dist";
import workerUrl from "pdfjs-dist/build/pdf.worker.min.mjs?url";
import { documentErrorMessage } from "../services/documentGeneration";

const props = defineProps<{ src: string }>();
const host = ref<HTMLElement | null>(null);
const canvas = ref<HTMLCanvasElement | null>(null);
const document = shallowRef<PDFDocumentProxy | null>(null);
const pageNumber = ref(1);
const width = ref(600);
const loading = ref(true);
const error = ref("");
const rendering = ref(false);
let observer: ResizeObserver | null = null;
onMounted(() => {
  observer = new ResizeObserver(([entry]) => {
    if (entry && entry.contentRect.width > 0) width.value = Math.floor(entry.contentRect.width);
  });
  if (host.value) observer.observe(host.value);
});
onUnmounted(() => observer?.disconnect());

watch(
  () => props.src,
  async (src, _previous, onCleanup) => {
    let active = true;
    let task: PDFDocumentLoadingTask | undefined;
    onCleanup(() => {
      active = false;
      if (task) void task.destroy();
    });
    document.value = null;
    pageNumber.value = 1;
    error.value = "";
    loading.value = true;
    try {
      const pdf = await import("pdfjs-dist");
      if (!active) return;
      pdf.GlobalWorkerOptions.workerSrc = workerUrl;
      task = pdf.getDocument({ url: src, enableXfa: false });
      const loaded = await task.promise;
      if (active) document.value = loaded;
    } catch (cause) {
      if (active)
        error.value = documentErrorMessage(
          cause,
          "Could not preview the source PDF. Use Download source in Settings.",
        );
    } finally {
      if (active) loading.value = false;
    }
  },
  { immediate: true },
);

watch(
  [document, pageNumber, width, canvas],
  async ([pdf, number, availableWidth, element], _previous, onCleanup) => {
    if (!pdf || !element) return;
    let active = true;
    let task: RenderTask | undefined;
    onCleanup(() => {
      active = false;
      task?.cancel();
    });
    rendering.value = true;
    error.value = "";
    try {
      const page = await pdf.getPage(number);
      if (!active) return;
      const base = page.getViewport({ scale: 1 });
      const viewport = page.getViewport({
        scale: (availableWidth / base.width) * Math.min(devicePixelRatio || 1, 2),
      });
      element.width = Math.ceil(viewport.width);
      element.height = Math.ceil(viewport.height);
      task = page.render({ canvas: element, viewport });
      await task.promise;
    } catch (cause) {
      if (active) error.value = documentErrorMessage(cause, "Could not render this PDF page.");
    } finally {
      if (active) rendering.value = false;
    }
  },
);
</script>

<template>
  <section aria-label="Source PDF reference" class="rounded-lg border border-surface-200">
    <div class="flex items-center justify-between gap-2 border-b border-surface-200 p-2">
      <Button
        icon="pi pi-chevron-left"
        aria-label="Previous PDF page"
        text
        severity="secondary"
        size="small"
        :disabled="!document || pageNumber <= 1 || rendering"
        @click="pageNumber--"
      />
      <span class="text-sm text-surface-700"
        >Page {{ pageNumber }} of {{ document?.numPages ?? "—" }}</span
      >
      <Button
        icon="pi pi-chevron-right"
        aria-label="Next PDF page"
        text
        severity="secondary"
        size="small"
        :disabled="!document || pageNumber >= document.numPages || rendering"
        @click="pageNumber++"
      />
    </div>
    <div class="max-h-[75vh] overflow-y-auto p-2">
      <Message v-if="error" severity="error" :closable="false">{{ error }}</Message>
      <div v-if="loading" role="status" aria-label="Loading source PDF">
        <Skeleton height="28rem" />
      </div>
      <div ref="host" class="min-w-0">
        <canvas
          v-show="!loading && !error"
          ref="canvas"
          role="img"
          :aria-label="`Source PDF page ${pageNumber}`"
          class="block h-auto w-full"
        />
      </div>
    </div>
  </section>
</template>
