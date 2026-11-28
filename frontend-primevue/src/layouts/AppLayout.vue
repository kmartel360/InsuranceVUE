<template>
  <div
    class="fixed inset-0 flex overflow-hidden bg-surface-ground transition-colors duration-200"
  >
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

    <div class="flex flex-col flex-1 min-w-0 min-h-0 overflow-hidden">
      <!-- Top header -->
      <AppHeader
        @toggle-sidebar="handleToggleSidebar"
        @toggle-assistant="assistantOpen = !assistantOpen"
      />

      <!-- Open-tab strip -->
      <AppTabBar />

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
            <component :is="Component" :key="route.fullPath" />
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
  </div>
</template>

<script setup lang="ts">
import { ref, watch } from "vue";
import { useRoute } from "vue-router";
import Toast from "primevue/toast";
import ConfirmDialog from "primevue/confirmdialog";
import GoogleReauthDialog from "@/components/GoogleReauthDialog.vue";
import AppSidebar from "@/components/layout/AppSidebar.vue";
import AppHeader from "@/components/layout/AppHeader.vue";
import AppTabBar from "@/components/layout/AppTabBar.vue";
import BrokerAssistantDrawer from "@/components/assistant/BrokerAssistantDrawer.vue";
import { useTabStore, DASHBOARD_KEY } from "@/stores/tabs";
import { usePullToRefresh } from "@/composables/usePullToRefresh";

const sidebarCollapsed = ref(false);
const mobileDrawerOpen = ref(false);
const assistantOpen = ref(false);
const mainEl = ref<HTMLElement | null>(null);
const route = useRoute();
const tabStore = useTabStore();
const { isPulling, pullPx, isRefreshing } = usePullToRefresh(mainEl);

function handleToggleSidebar() {
  if (window.innerWidth < 768) {
    mobileDrawerOpen.value = !mobileDrawerOpen.value;
  } else {
    sidebarCollapsed.value = !sidebarCollapsed.value;
  }
}

// Register every navigation — reuse current tab unless a new tab was requested
watch(
  () => route.fullPath,
  () => {
    if (!route.name) return; // skip non-named routes (404, etc.)
    const name = String(route.name);
    const isDashboard = name === "dashboard";

    // 1. Dashboard: always activate the pinned tab — never replace or open a new one
    if (isDashboard) {
      tabStore.activeKey = DASHBOARD_KEY;
      tabStore.pendingNewTab = false;
      return;
    }

    const tab = {
      key: route.fullPath,
      path: route.fullPath,
      title: String(route.meta.title ?? "Page"),
      icon: String(route.meta.icon ?? "pi-file"),
      closable: true,
    };

    // 2. Path already has an open tab — just activate it
    const existing = tabStore.tabs.find((t) => t.key === route.fullPath);
    if (existing) {
      tabStore.activeKey = route.fullPath;
      tabStore.pendingNewTab = false;
      return;
    }

    // 3. New tab explicitly requested, OR current active tab is the pinned dashboard
    //    (first navigation from dashboard always opens a new tab)
    if (tabStore.pendingNewTab || tabStore.activeKey === DASHBOARD_KEY) {
      tabStore.openInNewTab(tab);
      tabStore.pendingNewTab = false;
      return;
    }

    // 4. Normal navigation — replace the current focused tab in-place
    tabStore.replaceCurrentTab(tab);
  },
  { immediate: true },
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
