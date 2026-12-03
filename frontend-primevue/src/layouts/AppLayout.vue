<template>
  <div
    class="fixed inset-0 flex overflow-hidden bg-surface-ground transition-colors duration-200"
    data-testid="app-layout-shell"
    @dragenter="onGlobalDragEnter"
    @dragover="onGlobalDragOver"
    @dragleave="onGlobalDragLeave"
    @drop="onGlobalDrop"
  >
    <!-- Global Drop-Anywhere Email Overlay -->
    <div
      v-if="globalEmailDragActive"
      data-testid="global-email-drop-overlay"
      class="pointer-events-none fixed inset-0 z-50 flex items-center justify-center bg-primary/[0.08] backdrop-blur-[2px] border-4 border-dashed border-primary"
    >
      <div class="rounded-lg bg-surface-0/95 px-8 py-6 text-center shadow-lg border border-primary/30 max-w-md mx-4">
        <i class="pi pi-envelope text-4xl text-primary block mb-2.5" aria-hidden="true" />
        <p class="m-0 text-base font-semibold text-surface-900">
          Drop email (.eml / .msg) to log to Activities
        </p>
        <p class="m-0 mt-1 text-xs text-surface-500">
          Automatically matches the client &amp; policy, offers contact updates, and files attachments to Documents.
        </p>
      </div>
    </div>

    <!-- Mobile backdrop -->
    <Transition name="backdrop-fade">
      <div
        v-if="mobileDrawerOpen"
        class="fixed inset-0 bg-black/50 z-40 md:hidden"
        @click="mobileDrawerOpen = false"
      />
    </Transition>

    <!-- Sidebar -->
    <AppSidebar
      :collapsed="sidebarCollapsed"
      :mobile-open="mobileDrawerOpen"
      @close="mobileDrawerOpen = false"
    />

    <div
      class="flex flex-col flex-1 min-w-0 min-h-0 overflow-hidden pt-[env(safe-area-inset-top)]"
    >
      <!-- Top header -->
      <AppHeader
        @toggle-sidebar="handleToggleSidebar"
        @toggle-assistant="assistantOpen = !assistantOpen"
      />

      <!-- Open-tab strip -->
      <AppTabBar />

      <!-- Built-in Windows / Android GitHub update banner (only renders in Tauri shell) -->
      <AppUpdateBanner />

      <!-- Page content -->
      <main
        ref="mainEl"
        class="relative flex-1 min-h-0 overflow-y-auto overscroll-y-contain p-3 pb-[max(0.75rem,env(safe-area-inset-bottom))] sm:p-4 md:p-5"
        style="-webkit-overflow-scrolling: touch"
      >
        <!-- Pull-to-refresh indicator -->
        <Transition
          enter-active-class="transition-all duration-200"
          leave-active-class="transition-all duration-200"
          enter-from-class="opacity-0 -translate-y-2"
          leave-to-class="opacity-0 -translate-y-2"
        >
          <div
            v-if="isPulling || isRefreshing"
            class="fixed left-1/2 -translate-x-1/2 z-50 flex items-center gap-2 px-3 py-1.5 rounded bg-surface-0 border border-surface-200 shadow-[0_4px_12px_rgba(0,0,0,0.08)] text-xs font-medium text-surface-700"
            :style="{ top: isPulling ? `${Math.min(pullPx, 56) + 64}px` : '68px' }"
          >
            <i
              :class="isRefreshing ? 'pi pi-spin pi-spinner' : 'pi pi-arrow-down'"
              class="text-surface-500 text-xs"
            />
            <span>{{ isRefreshing ? "Refreshing…" : "Release to refresh" }}</span>
          </div>
        </Transition>

        <RouterView v-slot="{ Component, route }">
          <keep-alive :max="15">
            <component
              v-if="Component"
              :is="Component"
              :key="tabStore.instanceKeyForRoute(route)"
            />
          </keep-alive>
        </RouterView>
      </main>
    </div>

    <!-- Global toast -->
    <Toast position="bottom-right" />

    <!-- Global reauth dialog (ApiErrorDialog is mounted in App.vue for public + auth routes) -->
    <GoogleReauthDialog />

    <!-- Global confirm dialog -->
    <ConfirmDialog />

    <!-- Global Broker AI Assistant drawer -->
    <BrokerAssistantDrawer v-model:visible="assistantOpen" />

    <!-- Global Drop-Anywhere Email Intake dialog -->
    <EmailIntakeDialog
      v-model="emailIntakeOpen"
      :initial-file="droppedEmailFile"
      :current-customer-code="activeRouteCustomerCode"
      :current-quote-id="activeRouteQuoteId"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from "vue";
import { useRoute } from "vue-router";
import Toast from "primevue/toast";
import ConfirmDialog from "primevue/confirmdialog";
import GoogleReauthDialog from "@/components/GoogleReauthDialog.vue";
import AppSidebar from "@/components/layout/AppSidebar.vue";
import AppHeader from "@/components/layout/AppHeader.vue";
import AppTabBar from "@/components/layout/AppTabBar.vue";
import AppUpdateBanner from "@/components/layout/AppUpdateBanner.vue";
import BrokerAssistantDrawer from "@/components/assistant/BrokerAssistantDrawer.vue";
import EmailIntakeDialog from "@/components/email/EmailIntakeDialog.vue";
import {
  CLASSIC_OUTLOOK_BROWSER_DROP_HINT,
  isEmailFilename,
  looksLikeClassicOutlookDragText,
} from "@/services/emailIntakeApi";
import { useTabStore } from "@/stores/tabs";
import { usePullToRefresh } from "@/composables/usePullToRefresh";
import { useToast } from "primevue/usetoast";
import {
  claimNativeDroppedFile,
  listenNativeFileDrag,
  type NativeDragEnterPayload,
  type NativeFileDropPayload,
} from "@/utils/platform";

const sidebarCollapsed = ref(false);
const mobileDrawerOpen = ref(false);
const assistantOpen = ref(false);
const emailIntakeOpen = ref(false);
const droppedEmailFile = ref<File | null>(null);
const globalEmailDragActive = ref(false);
const globalDragDepth = ref(0);
const mainEl = ref<HTMLElement | null>(null);
const route = useRoute();
const tabStore = useTabStore();
const toast = useToast();
const { isPulling, pullPx, isRefreshing } = usePullToRefresh(mainEl);
let unlistenNativeDrag: (() => void) | null = null;
let layoutUnmounted = false;

const activeRouteCustomerCode = computed<string | null>(() => {
  const raw = route.params.customerCode;
  if (typeof raw === "string" && raw.trim()) return raw.trim();
  if (route.name === "account-detail" && typeof route.params.id === "string") {
    return route.params.id.trim();
  }
  return null;
});

const activeRouteQuoteId = computed<number | null>(() => {
  const raw = route.params.quoteId;
  if (typeof raw === "string" && /^\d+$/.test(raw.trim())) {
    return Number.parseInt(raw.trim(), 10);
  }
  return null;
});

watch(emailIntakeOpen, (open) => {
  if (!open) droppedEmailFile.value = null;
});

function isInsideLocalDropzone(target: EventTarget | null): boolean {
  if (!(target instanceof Element)) return false;
  return Boolean(
    target.closest(
      '[data-testid="account-documents-dropzone"], [data-testid="policy-documents-dropzone"], [data-testid="email-intake-dialog"]',
    ),
  );
}

function isEditableTarget(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  if (target.isContentEditable) return true;
  const tag = target.tagName;
  return tag === "INPUT" || tag === "TEXTAREA";
}

function dragHasFiles(event: DragEvent): boolean {
  const types = event.dataTransfer?.types;
  return !!types && Array.from(types).includes("Files");
}

function dragHasPlainText(event: DragEvent): boolean {
  const types = event.dataTransfer?.types;
  return !!types && Array.from(types).includes("text/plain");
}

function dragLooksLikeEmail(event: DragEvent): boolean {
  const items = event.dataTransfer?.items;
  if (!items || items.length === 0) return true;
  for (const item of Array.from(items)) {
    if (item.kind !== "file") continue;
    const t = (item.type || "").toLowerCase();
    // Browsers frequently report "" or application/octet-stream for .msg/.eml during dragover,
    // or message/rfc822 / vnd.ms-outlook
    if (
      t === "" ||
      t === "application/octet-stream" ||
      t === "message/rfc822" ||
      t.includes("ms-outlook") ||
      t.includes("rfc822")
    ) {
      return true;
    }
  }
  return false;
}

function onGlobalDragEnter(event: DragEvent) {
  if (!dragHasFiles(event) || isInsideLocalDropzone(event.target) || !dragLooksLikeEmail(event)) {
    return;
  }
  event.preventDefault();
  globalDragDepth.value += 1;
  globalEmailDragActive.value = true;
}

function onGlobalDragOver(event: DragEvent) {
  if (isInsideLocalDropzone(event.target)) {
    globalEmailDragActive.value = false;
    globalDragDepth.value = 0;
    return;
  }
  if (dragHasFiles(event) && dragLooksLikeEmail(event)) {
    event.preventDefault();
    if (event.dataTransfer) event.dataTransfer.dropEffect = "copy";
    globalEmailDragActive.value = true;
    return;
  }
  // Prevent the browser from navigating / opening a new tab when a Classic Outlook
  // email (exposed only as `text/plain` TSV) is dropped outside an editable input.
  if (!event.defaultPrevented && !isEditableTarget(event.target) && dragHasPlainText(event)) {
    event.preventDefault();
  }
}

function onGlobalDragLeave() {
  if (!globalEmailDragActive.value) return;
  globalDragDepth.value = Math.max(0, globalDragDepth.value - 1);
  if (globalDragDepth.value === 0) {
    globalEmailDragActive.value = false;
  }
}

function onGlobalDrop(event: DragEvent) {
  globalDragDepth.value = 0;
  globalEmailDragActive.value = false;
  if (event.defaultPrevented) return;
  const files = Array.from(event.dataTransfer?.files ?? []);
  const emailFile = files.find((f) => isEmailFilename(f.name));
  if (emailFile) {
    event.preventDefault();
    droppedEmailFile.value = emailFile;
    emailIntakeOpen.value = true;
    return;
  }
  if (files.length === 0 && !isEditableTarget(event.target) && dragHasPlainText(event)) {
    const text = event.dataTransfer?.getData("text/plain") ?? "";
    event.preventDefault();
    if (looksLikeClassicOutlookDragText(text)) {
      toast.add({
        severity: "warn",
        summary: "Classic Outlook drag not supported in browser",
        detail: CLASSIC_OUTLOOK_BROWSER_DROP_HINT,
        life: 8000,
      });
    }
  }
}

function onOpenEmailIntakeEvent(event: Event) {
  const custom = event as CustomEvent<{ file?: File | null }>;
  droppedEmailFile.value = custom.detail?.file ?? null;
  emailIntakeOpen.value = true;
}

function handleNativeDragEnter(payload: NativeDragEnterPayload) {
  if (payload?.filenames?.some((name) => isEmailFilename(name))) {
    globalEmailDragActive.value = true;
  }
}

function handleNativeDragLeave() {
  globalDragDepth.value = 0;
  globalEmailDragActive.value = false;
}

async function handleNativeFileDrop(payload: NativeFileDropPayload) {
  globalDragDepth.value = 0;
  globalEmailDragActive.value = false;

  const items = payload?.files ?? [];
  if (items.length === 0) return;

  const dpr = window.devicePixelRatio || 1;
  const cssX = payload.x / dpr;
  const cssY = payload.y / dpr;
  const dropTarget = document.elementFromPoint(cssX, cssY);
  const droppedInsideDocuments = Boolean(
    dropTarget?.closest(
      '[data-testid="account-documents-dropzone"], [data-testid="policy-documents-dropzone"]',
    ),
  );

  const emailItem = !droppedInsideDocuments
    ? items.find((f) => isEmailFilename(f.fileName))
    : undefined;
  if (emailItem) {
    try {
      const file = await claimNativeDroppedFile(emailItem.id, emailItem.fileName);
      droppedEmailFile.value = file;
      emailIntakeOpen.value = true;
    } catch (err: unknown) {
      toast.add({
        severity: "error",
        summary: "Could not read dropped email",
        detail: err instanceof Error ? err.message : String(err),
        life: 6000,
      });
    }
    return;
  }

  // Forward Explorer files or Outlook attachments (e.g. PDFs) as a standard
  // synthetic drop event at the cursor so any active dropzone handles them.
  if (typeof DataTransfer === "undefined" || typeof DragEvent === "undefined" || !dropTarget) return;
  try {
    const files = await Promise.all(
      items.map((item) => claimNativeDroppedFile(item.id, item.fileName)),
    );

    const dt = new DataTransfer();
    for (const f of files) {
      dt.items.add(f);
    }
    const dropEvent = new DragEvent("drop", {
      bubbles: true,
      cancelable: true,
      dataTransfer: dt,
      clientX: cssX,
      clientY: cssY,
    });
    dropTarget.dispatchEvent(dropEvent);
  } catch (err: unknown) {
    toast.add({
      severity: "error",
      summary: "Could not read dropped file",
      detail: err instanceof Error ? err.message : String(err),
      life: 6000,
    });
  }
}

onMounted(() => {
  layoutUnmounted = false;
  window.addEventListener("insure:open-email-intake", onOpenEmailIntakeEvent);
  void listenNativeFileDrag({
    onDragEnter: handleNativeDragEnter,
    onDragLeave: handleNativeDragLeave,
    onFileDrop: (payload) => {
      void handleNativeFileDrop(payload);
    },
  }).then((unlisten) => {
    if (layoutUnmounted) {
      unlisten();
    } else {
      unlistenNativeDrag = unlisten;
    }
  });
});

onUnmounted(() => {
  layoutUnmounted = true;
  window.removeEventListener("insure:open-email-intake", onOpenEmailIntakeEvent);
  unlistenNativeDrag?.();
  unlistenNativeDrag = null;
});

function handleToggleSidebar() {
  if (window.innerWidth < 768) {
    mobileDrawerOpen.value = !mobileDrawerOpen.value;
  } else {
    sidebarCollapsed.value = !sidebarCollapsed.value;
  }
}

// Register every navigation — reuse canonical tab unless a new tab was requested.
// `flush: "sync"` ensures tab state updates before <RouterView> renders the next route.
watch(
  () => route.fullPath,
  () => {
    tabStore.syncRoute(route);
  },
  { immediate: true, flush: "sync" },
);
</script>

<style scoped>
.backdrop-fade-enter-active,
.backdrop-fade-leave-active {
  transition: opacity 0.25s ease;
}
.backdrop-fade-enter-from,
.backdrop-fade-leave-to {
  opacity: 0;
}
</style>
