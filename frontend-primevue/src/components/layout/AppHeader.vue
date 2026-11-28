<template>
  <header
    class="flex items-center h-14 px-2.5 sm:px-4 bg-surface-0 border-b border-surface-200 shrink-0 gap-2 sm:gap-3"
  >
    <!-- Left: sidebar toggle + route title -->
    <div class="flex items-center gap-2.5 shrink-0">
      <Button
        icon="pi pi-bars"
        text
        size="small"
        severity="secondary"
        class="h-8! w-8! rounded!"
        aria-label="Toggle navigation sidebar"
        v-tooltip.bottom="'Toggle sidebar'"
        @click="emit('toggle-sidebar')"
      />
      <span class="h-4 w-px bg-surface-200 hidden md:block" aria-hidden="true" />
      <h1
        class="text-[13px] font-semibold tracking-tight text-surface-900 m-0 hidden md:block whitespace-nowrap"
      >
        {{ pageTitle }}
      </h1>
    </div>

    <!-- Centre: global client / member / policy search -->
    <div class="flex-1 flex justify-center px-1 sm:px-4 min-w-0">
      <div class="w-full max-w-xl">
        <GlobalSearch />
      </div>
    </div>

    <!-- Right: mobile tab switcher + theme toggle + user identity -->
    <div class="flex items-center gap-2 shrink-0">
      <button
        v-if="tabStore.tabs.length > 0"
        type="button"
        class="sm:hidden inline-flex h-8 min-w-8 items-center justify-center rounded-[2px] border border-surface-300 bg-surface-0 px-1.5 text-xs font-bold tabular-nums text-surface-800 transition-colors hover:bg-surface-100 dark:border-surface-600 dark:bg-surface-900 dark:text-surface-100 dark:hover:bg-surface-800 cursor-pointer"
        :aria-label="`Open tabs switcher (${tabStore.tabs.length} open)`"
        v-tooltip.bottom="'Open tabs'"
        data-testid="mobile-tab-switcher-btn"
        @click="tabSheetOpen = true"
      >
        {{ tabStore.tabs.length }}
      </button>
      <Button
        icon="pi pi-sparkles"
        label="AI"
        text
        size="small"
        severity="secondary"
        class="h-8! px-2! rounded! text-xs! font-semibold!"
        aria-label="Open Broker AI Assistant"
        v-tooltip.bottom="'Broker AI Assistant (UW Manuals & Page Helper)'"
        data-testid="header-ai-assistant-btn"
        @click="emit('toggle-assistant')"
      />
      <Button
        :icon="isDark ? 'pi pi-sun' : 'pi pi-moon'"
        text
        size="small"
        severity="secondary"
        class="h-8! w-8! rounded!"
        :aria-label="isDark ? 'Switch to light mode' : 'Switch to dark mode'"
        v-tooltip.bottom="isDark ? 'Switch to light mode' : 'Switch to dark mode'"
        @click="toggle"
      />
      <span class="h-4 w-px bg-surface-200 hidden sm:block" aria-hidden="true" />
      <div class="flex items-center gap-2 pl-0.5">
        <span class="text-xs font-medium text-surface-600 hidden sm:block max-w-[140px] truncate">
          {{ auth.user?.username }}
        </span>
        <div
          class="flex h-7 w-7 shrink-0 items-center justify-center rounded-[2px] border border-surface-200 bg-surface-100 text-xs font-semibold text-surface-700 select-none"
          :title="auth.user?.username"
          aria-hidden="true"
        >
          {{ avatarLabel }}
        </div>
      </div>
    </div>
  </header>

  <!-- Mobile Open Tabs bottom sheet (replaces desktop AppTabBar below sm) -->
  <Drawer
    v-model:visible="tabSheetOpen"
    position="bottom"
    :style="{ height: 'auto', maxHeight: '72vh' }"
    class="sm:hidden"
  >
    <template #header>
      <div class="flex items-center gap-2">
        <span class="text-xs font-semibold uppercase tracking-wider text-surface-500">
          Open Tabs
        </span>
        <span
          class="rounded-[2px] border border-surface-200 bg-surface-100 px-1.5 py-0.5 text-[11px] font-semibold tabular-nums text-surface-700"
        >
          {{ tabStore.tabs.length }}
        </span>
      </div>
    </template>

    <div class="flex flex-col gap-1.5 pb-2">
      <div
        v-for="tab in tabStore.tabs"
        :key="tab.key"
        role="button"
        tabindex="0"
        :aria-current="tab.key === tabStore.activeKey ? 'page' : undefined"
        class="flex min-h-[44px] cursor-pointer items-center gap-2.5 rounded-[2px] border px-3 py-2 transition-colors"
        :class="
          tab.key === tabStore.activeKey
            ? 'border-navy-200 border-l-[3px] border-l-primary bg-navy-50 font-semibold text-navy-900 dark:border-surface-600 dark:border-l-primary dark:bg-surface-800 dark:text-surface-0'
            : 'border-surface-200 bg-surface-0 text-surface-700 hover:bg-surface-50 dark:hover:bg-surface-800'
        "
        @click="navigateToTab(tab)"
        @keydown.enter="navigateToTab(tab)"
        @keydown.space.prevent="navigateToTab(tab)"
      >
        <i
          v-if="tab.icon"
          :class="[
            'pi shrink-0 text-xs',
            tab.icon,
            tab.key === tabStore.activeKey ? 'text-primary' : 'text-surface-400',
          ]"
          aria-hidden="true"
        />
        <span class="min-w-0 flex-1 truncate text-sm">{{ tab.title }}</span>
        <span
          v-if="!tab.closable"
          class="shrink-0 text-[11px] font-medium uppercase tracking-wider text-surface-400"
        >
          Pinned
        </span>
        <Button
          v-else
          icon="pi pi-times"
          text
          size="small"
          severity="secondary"
          class="h-8! w-8! shrink-0"
          :aria-label="`Close ${tab.title}`"
          @click.stop="tryCloseTab(tab)"
        />
      </div>

      <div class="mt-2 flex items-center gap-2 border-t border-surface-200 pt-3">
        <Button
          label="New Tab"
          icon="pi pi-plus"
          severity="secondary"
          outlined
          size="small"
          class="flex-1"
          @click="addNewTab"
        />
        <Button
          v-if="hasClosableTabs"
          label="Close All"
          icon="pi pi-times"
          severity="danger"
          outlined
          size="small"
          @click="closeAllTabs"
        />
      </div>
    </div>
  </Drawer>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import Button from "primevue/button";
import Drawer from "primevue/drawer";
import { useAuthStore } from "@/stores/auth";
import { useTabStore, type AppTab } from "@/stores/tabs";
import { useTheme } from "@/composables/useTheme";
import GlobalSearch from "@/components/ui/GlobalSearch.vue";

const emit = defineEmits<{ "toggle-sidebar": []; "toggle-assistant": [] }>();

const route = useRoute();
const router = useRouter();
const auth = useAuthStore();
const tabStore = useTabStore();
const { isDark, toggle } = useTheme();

const tabSheetOpen = ref(false);

const pageTitle = computed(() => (route.meta.title as string) ?? "Dashboard");
const avatarLabel = computed(() => {
  const name = auth.user?.username ?? "?";
  return name.charAt(0).toUpperCase();
});
const hasClosableTabs = computed(() => tabStore.tabs.some((t) => t.closable));

function navigateToTab(tab: AppTab) {
  tabStore.activeKey = tab.key;
  tabSheetOpen.value = false;
  router.replace(tab.path);
}

function tryCloseTab(tab: AppTab) {
  if (!tab.closable) return;
  const navigatePath = tabStore.close(tab.key);
  if (navigatePath !== null) {
    router.replace(navigatePath);
  }
}

function addNewTab() {
  tabSheetOpen.value = false;
  tabStore.pendingNewTab = true;
  router.push({ path: "/new-tab", query: { t: Date.now() } });
}

function closeAllTabs() {
  tabSheetOpen.value = false;
  tabStore.closeAll();
  router.replace("/dashboard");
}

watch(
  () => route.fullPath,
  () => {
    tabSheetOpen.value = false;
  },
);
</script>
