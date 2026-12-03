<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, shallowRef, watch } from "vue";
import Button from "primevue/button";
import Message from "primevue/message";
import Skeleton from "primevue/skeleton";
import type { PDFDocumentProxy, PDFDocumentLoadingTask, RenderTask } from "pdfjs-dist";
import workerUrl from "pdfjs-dist/build/pdf.worker.min.mjs?url";
import { documentErrorMessage } from "../services/documentGeneration";

export type PdfOverlayStatus = "data" | "input" | "blank" | "unassigned" | "attention";

export interface PdfOverlayField {
  name: string;
  status: PdfOverlayStatus;
  summary?: string;
}

interface AnnotationBox {
  id: string;
  fieldName: string;
  left: number;
  top: number;
  width: number;
  height: number;
}

const props = withDefaults(
  defineProps<{
    src: string | Blob | Uint8Array;
    page?: number | undefined;
    fields?: PdfOverlayField[];
    selectedField?: string | null;
    hoveredField?: string | null;
    interactive?: boolean;
  }>(),
  {
    fields: () => [],
    selectedField: null,
    hoveredField: null,
    interactive: true,
  },
);

const emit = defineEmits<{
  "update:page": [page: number];
  "pages-loaded": [numPages: number];
  "select-field": [fieldName: string];
  "hover-field": [fieldName: string | null];
}>();

const host = ref<HTMLElement | null>(null);
const canvas = ref<HTMLCanvasElement | null>(null);
const document = shallowRef<PDFDocumentProxy | null>(null);
const pageNumber = ref(props.page ?? 1);
const zoom = ref(1);
const showBoxes = ref(true);
const width = ref(600);
const loading = ref(true);
const error = ref("");
const rendering = ref(false);
const boxes = ref<AnnotationBox[]>([]);
let observer: ResizeObserver | null = null;
let resizeTimer: ReturnType<typeof setTimeout> | null = null;
let activeRenderTask: RenderTask | null = null;

function destroyPdfProxy(proxy: PDFDocumentProxy | null) {
  const destroy = (proxy as { destroy?: () => Promise<void> } | null)?.destroy;
  if (typeof destroy === "function") void destroy.call(proxy);
}

const fieldLookup = computed(() => new Map(props.fields.map((field) => [field.name, field])));
const hasOverlays = computed(() => props.interactive && props.fields.length > 0);
const activeFieldName = computed(() => props.hoveredField || props.selectedField || null);

const visibleBoxes = computed(() => {
  if (!hasOverlays.value || !showBoxes.value) return [];
  return boxes.value.filter((box) => fieldLookup.value.has(box.fieldName));
});

const selectedBox = computed(() => {
  if (!activeFieldName.value) return null;
  return visibleBoxes.value.find((box) => box.fieldName === activeFieldName.value) ?? null;
});

function setPage(next: number) {
  const max = document.value?.numPages ?? 1;
  const clamped = Math.max(1, Math.min(next, max));
  if (clamped === pageNumber.value) return;
  pageNumber.value = clamped;
  emit("update:page", clamped);
}

watch(
  () => props.page,
  (next) => {
    if (next == null) return;
    const max = document.value?.numPages;
    const clamped = max ? Math.max(1, Math.min(next, max)) : Math.max(1, next);
    if (clamped !== pageNumber.value) pageNumber.value = clamped;
  },
);

onMounted(() => {
  observer = new ResizeObserver(([entry]) => {
    if (!entry || entry.contentRect.width <= 0) return;
    const nextWidth = Math.floor(entry.contentRect.width);
    if (nextWidth === width.value) return;
    if (resizeTimer) clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => {
      resizeTimer = null;
      width.value = nextWidth;
    }, 120);
  });
  if (host.value) observer.observe(host.value);
});
onUnmounted(() => {
  if (resizeTimer) clearTimeout(resizeTimer);
  observer?.disconnect();
  activeRenderTask?.cancel();
  activeRenderTask = null;
  if (document.value) {
    destroyPdfProxy(document.value);
    document.value = null;
  }
  if (canvas.value) {
    canvas.value.width = 0;
    canvas.value.height = 0;
  }
});

watch(
  () => props.src,
  async (src, _previous, onCleanup) => {
    let active = true;
    let task: PDFDocumentLoadingTask | undefined;
    let loadedProxy: PDFDocumentProxy | null = null;
    onCleanup(() => {
      active = false;
      if (task) {
        void task.destroy();
        task = undefined;
      } else if (loadedProxy) {
        destroyPdfProxy(loadedProxy);
      }
      loadedProxy = null;
    });
    if (document.value) {
      destroyPdfProxy(document.value);
      document.value = null;
    }
    boxes.value = [];
    pageNumber.value = props.page ?? 1;
    error.value = "";
    loading.value = true;
    try {
      const pdf = await import("pdfjs-dist");
      if (!active) return;
      pdf.GlobalWorkerOptions.workerSrc = workerUrl;
      if (src instanceof Blob) {
        const bytes = new Uint8Array(await src.arrayBuffer());
        if (!active) return;
        task = pdf.getDocument({ data: bytes, enableXfa: false });
      } else if (src instanceof Uint8Array) {
        task = pdf.getDocument({ data: src.slice(), enableXfa: false });
      } else {
        task = pdf.getDocument({ url: src, enableXfa: false });
      }
      const loaded = await task.promise;
      if (!active) {
        destroyPdfProxy(loaded);
        return;
      }
      loadedProxy = loaded;
      document.value = loaded;
      if (pageNumber.value > loaded.numPages) {
        pageNumber.value = 1;
        emit("update:page", 1);
      }
      emit("pages-loaded", loaded.numPages);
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

function extractAnnotationBoxes(
  rawAnnotations: unknown[],
  baseViewport: {
    width: number;
    height: number;
    convertToViewportRectangle?: (rect: number[]) => number[];
  },
): AnnotationBox[] {
  const result: AnnotationBox[] = [];
  rawAnnotations.forEach((raw, idx) => {
    if (!raw || typeof raw !== "object") return;
    const annotation = raw as {
      subtype?: string;
      fieldName?: string;
      rect?: number[];
      id?: string;
    };
    if (annotation.subtype !== "Widget" || !annotation.fieldName) return;
    const rect = annotation.rect;
    if (!Array.isArray(rect) || rect.length < 4) return;
    const converted =
      typeof baseViewport.convertToViewportRectangle === "function"
        ? baseViewport.convertToViewportRectangle(rect)
        : [
            rect[0]!,
            baseViewport.height - rect[3]!,
            rect[2]!,
            baseViewport.height - rect[1]!,
          ];
    const minX = Math.min(converted[0]!, converted[2]!);
    const maxX = Math.max(converted[0]!, converted[2]!);
    const minY = Math.min(converted[1]!, converted[3]!);
    const maxY = Math.max(converted[1]!, converted[3]!);
    const left = Math.max(0, Math.min(100, (minX / baseViewport.width) * 100));
    const top = Math.max(0, Math.min(100, (minY / baseViewport.height) * 100));
    const boxWidth = Math.max(0.5, Math.min(100 - left, ((maxX - minX) / baseViewport.width) * 100));
    const boxHeight = Math.max(
      0.5,
      Math.min(100 - top, ((maxY - minY) / baseViewport.height) * 100),
    );
    result.push({
      id: `${annotation.id ?? idx}-${annotation.fieldName}`,
      fieldName: annotation.fieldName,
      left,
      top,
      width: boxWidth,
      height: boxHeight,
    });
  });
  return result;
}

watch(
  [document, pageNumber, width, zoom, canvas],
  async ([pdf, number, availableWidth, currentZoom, element], _previous, onCleanup) => {
    if (!pdf || !element) return;
    let active = true;
    let task: RenderTask | undefined;
    onCleanup(() => {
      active = false;
      task?.cancel();
    });
    rendering.value = true;
    error.value = "";
    boxes.value = [];
    try {
      if (activeRenderTask) {
        const previousTask = activeRenderTask;
        previousTask.cancel();
        await previousTask.promise.catch(() => {});
        if (activeRenderTask === previousTask) activeRenderTask = null;
      }
      if (!active) return;
      const page = await pdf.getPage(number);
      if (!active) return;
      const base = page.getViewport({ scale: 1 });
      const targetWidth = Math.max(240, availableWidth * currentZoom);
      const viewport = page.getViewport({
        scale: (targetWidth / base.width) * Math.min(devicePixelRatio || 1, 2),
      });
      element.width = Math.ceil(viewport.width);
      element.height = Math.ceil(viewport.height);
      task = page.render({ canvas: element, viewport });
      activeRenderTask = task;
      const annotationsPromise =
        typeof page.getAnnotations === "function"
          ? page.getAnnotations().catch(() => [])
          : Promise.resolve([]);
      const [, rawAnnotations] = await Promise.all([task.promise, annotationsPromise]);
      if (activeRenderTask === task) activeRenderTask = null;
      if (active) {
        boxes.value = extractAnnotationBoxes(rawAnnotations as unknown[], base);
      }
    } catch (cause) {
      if (activeRenderTask === task) activeRenderTask = null;
      if (active) error.value = documentErrorMessage(cause, "Could not render this PDF page.");
    } finally {
      if (active) rendering.value = false;
    }
  },
);

const STATUS_STYLES: Record<PdfOverlayStatus, string> = {
  data: "border-emerald-600/80 bg-emerald-500/12 hover:bg-emerald-500/24",
  input: "border-navy-700/85 bg-navy-700/12 hover:bg-navy-700/24",
  blank: "border-dashed border-surface-400/80 bg-surface-300/15 hover:bg-surface-300/30",
  unassigned: "border-amber-500/90 bg-amber-400/15 hover:bg-amber-400/28",
  attention: "border-red-600 bg-red-500/18 hover:bg-red-500/28",
};

function boxClass(fieldName: string): string {
  const meta = fieldLookup.value.get(fieldName);
  const status = meta?.status ?? "unassigned";
  const isSelected = props.selectedField === fieldName;
  const isHovered = props.hoveredField === fieldName;
  return [
    STATUS_STYLES[status],
    isSelected
      ? "z-20 ring-2 ring-surface-900 ring-offset-1 shadow-sm"
      : isHovered
        ? "z-10 ring-2 ring-primary/80"
        : "z-0",
  ].join(" ");
}

function boxTooltip(fieldName: string): string {
  const meta = fieldLookup.value.get(fieldName);
  if (!meta?.summary) return fieldName;
  return `${fieldName} — ${meta.summary}`;
}

function adjustZoom(delta: number) {
  zoom.value = Math.round(Math.max(0.75, Math.min(2, zoom.value + delta)) * 100) / 100;
}
</script>

<template>
  <section aria-label="Source PDF reference" class="im-panel overflow-hidden">
    <div class="im-panel-header flex-wrap px-2.5! py-1.5!">
      <div class="flex items-center gap-1">
        <Button
          icon="pi pi-chevron-left"
          aria-label="Previous PDF page"
          text
          severity="secondary"
          size="small"
          :disabled="!document || pageNumber <= 1 || rendering"
          @click="setPage(pageNumber - 1)"
        />
        <span class="text-xs font-medium tabular-nums text-surface-700">
          Page {{ pageNumber }} of {{ document?.numPages ?? "—" }}
        </span>
        <Button
          icon="pi pi-chevron-right"
          aria-label="Next PDF page"
          text
          severity="secondary"
          size="small"
          :disabled="!document || pageNumber >= document.numPages || rendering"
          @click="setPage(pageNumber + 1)"
        />
      </div>

      <div class="flex items-center gap-1">
        <Button
          icon="pi pi-minus"
          aria-label="Zoom out"
          text
          severity="secondary"
          size="small"
          :disabled="zoom <= 0.75"
          @click="adjustZoom(-0.25)"
        />
        <button
          type="button"
          class="cursor-pointer rounded border-none bg-transparent px-1.5 py-0.5 text-xs font-medium tabular-nums text-surface-600 hover:bg-surface-100"
          title="Reset zoom to fit width"
          @click="zoom = 1"
        >
          {{ Math.round(zoom * 100) }}%
        </button>
        <Button
          icon="pi pi-plus"
          aria-label="Zoom in"
          text
          severity="secondary"
          size="small"
          :disabled="zoom >= 2"
          @click="adjustZoom(0.25)"
        />
        <Button
          v-if="hasOverlays"
          :icon="showBoxes ? 'pi pi-eye' : 'pi pi-eye-slash'"
          :label="showBoxes ? 'Boxes on' : 'Boxes off'"
          text
          severity="secondary"
          size="small"
          @click="showBoxes = !showBoxes"
        />
      </div>
    </div>

    <div class="max-h-[75vh] overflow-auto bg-surface-100/60 p-2">
      <Message v-if="error" severity="error" :closable="false">{{ error }}</Message>
      <div v-if="loading" role="status" aria-label="Loading source PDF">
        <Skeleton height="28rem" border-radius="2px" />
      </div>
      <div ref="host" class="min-w-0">
        <div
          v-show="!loading && !error"
          class="relative mx-auto border border-surface-200 bg-white shadow-xs"
          :style="{ width: zoom === 1 ? '100%' : `${Math.round(zoom * 100)}%` }"
        >
          <canvas
            ref="canvas"
            role="img"
            :aria-label="`Source PDF page ${pageNumber}`"
            class="block h-auto w-full"
          />

          <div v-if="visibleBoxes.length > 0" class="pointer-events-none absolute inset-0">
            <button
              v-for="box in visibleBoxes"
              :key="box.id"
              type="button"
              :aria-label="`Select PDF field ${box.fieldName}`"
              :title="boxTooltip(box.fieldName)"
              :style="{
                left: `${box.left}%`,
                top: `${box.top}%`,
                width: `${box.width}%`,
                height: `${box.height}%`,
              }"
              class="pointer-events-auto absolute cursor-pointer rounded-[1px] border p-0 transition-all focus:outline-none"
              :class="boxClass(box.fieldName)"
              @click="emit('select-field', box.fieldName)"
              @mouseenter="emit('hover-field', box.fieldName)"
              @mouseleave="emit('hover-field', null)"
            />

            <div
              v-if="selectedBox"
              :style="{
                left: `${Math.min(Math.max(selectedBox.left, 2), 68)}%`,
                top: `${Math.max(selectedBox.top - 3.6, 0.5)}%`,
              }"
              class="pointer-events-none absolute z-30 max-w-[16rem] truncate rounded-[2px] bg-surface-900 px-1.5 py-0.5 text-[11px] font-medium text-surface-0 shadow-sm"
            >
              {{ selectedBox.fieldName }}
              <span v-if="fieldLookup.get(selectedBox.fieldName)?.summary" class="opacity-80">
                · {{ fieldLookup.get(selectedBox.fieldName)?.summary }}
              </span>
            </div>
          </div>
        </div>
      </div>
    </div>

    <div
      v-if="hasOverlays"
      class="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 border-t border-surface-200 bg-surface-50 px-3 py-1.5 text-[11px] text-surface-500"
    >
      <span>Click any highlighted box to configure it.</span>
      <div class="flex flex-wrap items-center gap-3">
        <span class="inline-flex items-center gap-1">
          <span class="h-2 w-2 border border-emerald-600 bg-emerald-500/20" />Saved data
        </span>
        <span class="inline-flex items-center gap-1">
          <span class="h-2 w-2 border border-navy-700 bg-navy-700/20" />Ask user
        </span>
        <span class="inline-flex items-center gap-1">
          <span class="h-2 w-2 border border-amber-500 bg-amber-400/25" />Unassigned
        </span>
        <span class="inline-flex items-center gap-1">
          <span class="h-2 w-2 border border-dashed border-surface-400 bg-surface-300/25" />Blank
        </span>
        <span class="inline-flex items-center gap-1">
          <span class="h-2 w-2 border border-red-600 bg-red-500/25" />Issue
        </span>
      </div>
    </div>
  </section>
</template>
