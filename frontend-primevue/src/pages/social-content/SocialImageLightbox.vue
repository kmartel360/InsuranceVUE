<script setup lang="ts">
import { computed } from "vue";
import Button from "primevue/button";
import Dialog from "primevue/dialog";

export interface LightboxImage {
  src: string;
  title: string;
  alt?: string;
  width?: number | null;
  height?: number | null;
  sizeBytes?: number | null;
  subtitle?: string | null;
  downloadName?: string | null;
}

const props = defineProps<{
  visible: boolean;
  image: LightboxImage | null;
}>();

const emit = defineEmits<{
  "update:visible": [value: boolean];
}>();

const dialogVisible = computed({
  get: () => props.visible,
  set: (value: boolean) => emit("update:visible", value),
});

function formatBytes(bytes: number): string {
  return bytes >= 1024 * 1024
    ? `${(bytes / (1024 * 1024)).toFixed(1)} MB`
    : `${Math.max(1, Math.round(bytes / 1024))} KB`;
}

function openExternal() {
  if (!props.image?.src) return;
  window.open(props.image.src, "_blank", "noopener,noreferrer");
}
</script>

<template>
  <Dialog
    v-model:visible="dialogVisible"
    :header="image?.title || 'Image Preview'"
    :style="{ width: 'min(96vw, 1080px)' }"
    modal
    dismissable-mask
  >
    <div v-if="image" class="flex flex-col gap-3">
      <div
        class="flex max-h-[78vh] items-center justify-center rounded-[2px] border border-surface-200 bg-surface-50 p-3"
      >
        <img
          :src="image.src"
          :alt="image.alt || image.title"
          class="social-content-asset-expanded max-h-[74vh] max-w-full object-contain"
        />
      </div>

      <div class="flex flex-wrap items-center justify-between gap-3">
        <div class="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs tabular-nums text-surface-700">
          <span v-if="image.width && image.height">{{ image.width }} × {{ image.height }} px</span>
          <span v-if="image.sizeBytes">{{ formatBytes(image.sizeBytes) }}</span>
          <span v-if="image.subtitle || image.alt" class="text-surface-600">
            {{ image.subtitle || image.alt }}
          </span>
        </div>

        <div class="flex items-center gap-2">
          <a
            v-if="image.downloadName"
            :href="image.src"
            :download="image.downloadName"
            class="inline-flex items-center gap-1.5 rounded border border-surface-200 bg-surface-0 px-2.5 py-1.5 text-xs font-semibold text-surface-700 no-underline hover:bg-surface-50"
          >
            <i class="pi pi-download text-xs" />
            Download
          </a>
          <Button
            v-if="image.src.startsWith('http') || image.src.startsWith('/')"
            label="Open full image"
            icon="pi pi-external-link"
            severity="secondary"
            outlined
            size="small"
            @click="openExternal"
          />
        </div>
      </div>
    </div>
  </Dialog>
</template>
