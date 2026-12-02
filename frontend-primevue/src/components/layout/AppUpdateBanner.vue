<template>
  <div
    v-if="updateInfo?.available && updateInfo.latestVersion && !dismissed"
    role="status"
    class="flex flex-wrap items-center justify-between gap-2 px-3 sm:px-4 py-1.5 bg-navy-50 dark:bg-surface-900 border-b border-navy-200 dark:border-surface-700 text-xs text-navy-900 dark:text-surface-100 shrink-0"
    data-testid="app-update-banner"
  >
    <div class="flex items-center gap-2 min-w-0">
      <i class="pi pi-download text-primary shrink-0" aria-hidden="true" />
      <span class="truncate">
        <strong>InsureManager v{{ updateInfo.latestVersion }}</strong>
        is available
        <span class="text-surface-500 dark:text-surface-400">
          (currently v{{ updateInfo.currentVersion }})
        </span>
      </span>
    </div>

    <div class="flex items-center gap-1.5 shrink-0">
      <Button
        :label="installing ? 'Downloading…' : 'Install Update'"
        icon="pi pi-arrow-circle-down"
        size="small"
        class="h-7! text-xs! py-0! px-2.5!"
        :loading="installing"
        :disabled="installing"
        data-testid="app-update-install-btn"
        @click="handleInstall"
      />
      <Button
        icon="pi pi-times"
        text
        size="small"
        severity="secondary"
        class="h-7! w-7!"
        aria-label="Dismiss update notification"
        :disabled="installing"
        data-testid="app-update-dismiss-btn"
        @click="dismissed = true"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from "vue";
import Button from "primevue/button";
import { useToast } from "primevue/usetoast";
import {
  checkForAppUpdate,
  installAppUpdate,
  isTauri,
  type AppUpdateCheckResult,
} from "@/utils/platform";

let toast: ReturnType<typeof useToast> | null = null;
try {
  toast = useToast();
} catch {
  toast = null;
}

const updateInfo = ref<AppUpdateCheckResult | null>(null);
const installing = ref(false);
const dismissed = ref(false);

onMounted(async () => {
  if (!isTauri()) return;
  try {
    const result = await checkForAppUpdate();
    if (result?.available && result.latestVersion) {
      updateInfo.value = result;
    }
  } catch {
    // Silent background check — never interrupt startup if offline or GitHub is unreachable
  }
});

async function handleInstall() {
  if (installing.value) return;
  installing.value = true;
  try {
    const message = await installAppUpdate();
    toast?.add({
      severity: "info",
      summary: "Updating InsureManager",
      detail: message,
      life: 6000,
    });
  } catch (err: unknown) {
    toast?.add({
      severity: "error",
      summary: "Update failed",
      detail: err instanceof Error ? err.message : String(err),
      life: 7000,
    });
  } finally {
    installing.value = false;
  }
}
</script>
