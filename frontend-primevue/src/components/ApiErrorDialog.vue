<template>
  <Dialog
    v-model:visible="errorState.visible"
    :header="errorState.isVersionConflict ? 'Record Changed' : 'Request Failed'"
    :style="{ width: '560px', maxWidth: '95vw' }"
    modal
    :draggable="false"
  >
    <template #header>
      <div class="flex items-center gap-2">
        <i class="pi pi-exclamation-circle text-red-600 text-base" aria-hidden="true" />
        <span class="text-sm font-semibold text-surface-900">
          {{ errorState.isVersionConflict ? "Record Changed" : "Request Failed" }}
        </span>
        <Tag
          v-if="errorState.status"
          :value="String(errorState.status)"
          severity="danger"
          class="ml-1 tabular-nums"
        />
      </div>
    </template>

    <div class="space-y-3 pt-1">
      <div v-if="errorState.isVersionConflict" class="im-alert-bar" role="status">
        Your unsaved form input is preserved. Dismiss this message, reload the latest record, and
        review it before applying your changes again.
      </div>
      <div v-if="errorState.url">
        <p class="text-[11px] font-semibold text-surface-500 uppercase tracking-wider m-0 mb-1">
          URL
        </p>
        <p
          class="text-xs tabular-nums text-surface-700 m-0 break-all bg-surface-50 rounded-[2px] px-2.5 py-1.5 border border-surface-200"
        >
          {{ errorState.url }}
        </p>
      </div>

      <div v-if="errorState.requestId">
        <p class="text-[11px] font-semibold text-surface-500 uppercase tracking-wider m-0 mb-1">
          Request ID
        </p>
        <p
          class="text-xs tabular-nums text-surface-700 m-0 break-all bg-surface-50 rounded-[2px] px-2.5 py-1.5 border border-surface-200"
        >
          {{ errorState.requestId }}
        </p>
      </div>

      <div>
        <p class="text-[11px] font-semibold text-surface-500 uppercase tracking-wider m-0 mb-1">
          Error Detail
        </p>
        <pre
          class="font-sans text-xs tabular-nums text-red-700 dark:text-red-300 bg-red-50 dark:bg-red-950/30 border border-red-200 dark:border-red-800/60 rounded-[2px] p-3 m-0 overflow-auto max-h-48 whitespace-pre-wrap break-all"
          >{{ formattedDetail }}</pre>
      </div>
    </div>

    <template #footer>
      <div class="flex items-center justify-between w-full">
        <Button
          label="Copy to clipboard"
          icon="pi pi-copy"
          severity="secondary"
          size="small"
          text
          @click="copyError"
        />
        <Button
          label="Dismiss"
          icon="pi pi-times"
          size="small"
          @click="errorState.visible = false"
        />
      </div>
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { computed } from "vue";
import Dialog from "primevue/dialog";
import Button from "primevue/button";
import Tag from "primevue/tag";
import { errorState } from "@/utils/globalErrorHandler";

const formattedDetail = computed(() => {
  try {
    const parsed = JSON.parse(errorState.value.detail);
    return JSON.stringify(parsed, null, 2);
  } catch {
    return errorState.value.detail;
  }
});

const copyError = () => {
  const lines = [
    `Status: ${errorState.value.status ?? "network error"}`,
    `URL: ${errorState.value.url ?? ""}`,
  ];
  if (errorState.value.requestId) {
    lines.push(`Request ID: ${errorState.value.requestId}`);
  }
  lines.push(`Detail: ${formattedDetail.value}`);
  navigator.clipboard.writeText(lines.join("\n")).catch(() => {});
};
</script>
