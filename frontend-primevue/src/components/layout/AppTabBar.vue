<template>
  <div
    v-if="tabStore.tabs.length > 0"
    class="tab-bar hidden sm:flex items-stretch border-b border-surface-200 bg-surface-50 overflow-hidden shrink-0 h-[34px]"
  >
    <!-- Scrollable tab list with overflow edge fades + inline "+" button -->
    <div class="relative flex flex-1 min-w-0 items-stretch overflow-hidden">
      <div
        v-if="canScrollLeft"
        class="pointer-events-none absolute inset-y-0 left-0 z-10 w-6 bg-gradient-to-r from-surface-50 to-transparent"
        aria-hidden="true"
      />

      <div
        ref="scrollEl"
        role="tablist"
        aria-label="Open workspace tabs"
        class="flex items-stretch overflow-x-auto flex-1 scroll-smooth"
        style="scrollbar-width: none"
        @scroll="updateScrollShadows"
      >
        <div
          v-for="tab in tabStore.tabs"
          :key="tab.key"
          role="tab"
          tabindex="0"
          :aria-selected="tab.key === tabStore.activeKey"
          :data-active="tab.key === tabStore.activeKey ? 'true' : undefined"
          :class="[
            'tab-item group flex items-center gap-1.5 px-3 shrink-0 cursor-pointer select-none border-r border-surface-200 border-b-2 transition-colors',
            tab.key === tabStore.activeKey
              ? 'bg-surface-0 text-surface-900 font-semibold border-b-primary'
              : 'bg-surface-50 text-surface-500 font-medium border-b-transparent hover:bg-surface-100 dark:hover:bg-surface-800 hover:text-surface-900 dark:hover:text-surface-100',
          ]"
          style="max-width: 210px; min-width: 100px"
          :title="tab.title"
          @click="switchToTab(tab)"
          @keydown.enter="switchToTab(tab)"
          @keydown.space.prevent="switchToTab(tab)"
          @mousedown.middle.prevent="closeTab(tab)"
          @contextmenu.prevent="openContextMenu($event, tab)"
        >
          <i
            v-if="tab.icon"
            :class="[
              'pi shrink-0 text-[11px]',
              tab.icon,
              tab.key === tabStore.activeKey ? 'text-primary' : 'text-surface-400',
            ]"
            aria-hidden="true"
          />
          <span class="text-xs truncate flex-1">{{ tab.title }}</span>
          <button
            v-if="tab.closable"
            type="button"
            :aria-label="`Close ${tab.title}`"
            class="shrink-0 w-6 h-6 md:w-4 md:h-4 flex items-center justify-center rounded-[2px] text-surface-400 hover:text-surface-900 hover:bg-surface-200 dark:hover:bg-surface-700 dark:hover:text-surface-0 opacity-100 md:opacity-0 md:group-hover:opacity-100 focus:opacity-100 border-none bg-transparent cursor-pointer p-0 transition-opacity"
            :class="{ 'md:opacity-100': tab.key === tabStore.activeKey }"
            @click.stop="closeTab(tab)"
          >
            <i class="pi pi-times text-[10px]" aria-hidden="true" />
          </button>
        </div>

        <!-- "+" sits right after the last tab, scrolls with them -->
        <button
          type="button"
          aria-label="Open new tab"
          class="shrink-0 flex items-center justify-center w-8 h-full bg-surface-50 text-surface-400 hover:text-surface-900 hover:bg-surface-100 dark:hover:bg-surface-800 dark:hover:text-surface-100 transition-colors cursor-pointer border-0 border-r border-surface-200"
          title="New tab"
          @click="openNewTab"
        >
          <i class="pi pi-plus text-[11px]" aria-hidden="true" />
        </button>
      </div>

      <div
        v-if="canScrollRight"
        class="pointer-events-none absolute inset-y-0 right-0 z-10 w-6 bg-gradient-to-l from-surface-50 to-transparent"
        aria-hidden="true"
      />
    </div>

    <!-- Close-all button — fixed at the far right -->
    <button
      v-if="hasClosableTabs"
      type="button"
      aria-label="Close all tabs"
      class="shrink-0 flex items-center justify-center w-8 border-0 border-l border-surface-200 bg-surface-50 text-surface-400 hover:text-surface-900 hover:bg-surface-100 dark:hover:bg-surface-800 dark:hover:text-surface-100 transition-colors cursor-pointer"
      title="Close all tabs"
      @click="closeAllTabs"
    >
      <i class="pi pi-times text-[11px]" aria-hidden="true" />
    </button>

    <!-- Desktop tab context menu -->
    <Menu ref="contextMenuRef" :model="contextMenuItems" popup />
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from "vue";
import Menu from "primevue/menu";
import type { MenuItem } from "primevue/menuitem";
import type { AppTab } from "@/stores/tabs";
import { useTabActions } from "@/composables/useTabActions";

const { tabStore, openNewTab, switchToTab, closeTab, closeOtherTabs, closeAllTabs } =
  useTabActions();

const scrollEl = ref<HTMLElement | null>(null);
const canScrollLeft = ref(false);
const canScrollRight = ref(false);
const contextMenuRef = ref<InstanceType<typeof Menu> | null>(null);
const contextTab = ref<AppTab | null>(null);

const hasClosableTabs = computed(() => tabStore.tabs.some((t) => t.closable));

const contextMenuItems = computed<MenuItem[]>(() => {
  const target = contextTab.value;
  if (!target) return [];
  const otherClosableCount = tabStore.tabs.filter((t) => t.closable && t.key !== target.key).length;
  const items: MenuItem[] = [];
  if (target.closable) {
    items.push({
      label: "Close Tab",
      icon: "pi pi-times",
      command: () => closeTab(target),
    });
  }
  if (otherClosableCount > 0) {
    items.push({
      label: "Close Other Tabs",
      icon: "pi pi-minus-circle",
      command: () => closeOtherTabs(target),
    });
  }
  if (hasClosableTabs.value) {
    items.push({
      label: "Close All Tabs",
      icon: "pi pi-trash",
      command: () => closeAllTabs(),
    });
  }
  return items;
});

function openContextMenu(event: MouseEvent, tab: AppTab) {
  contextTab.value = tab;
  if (contextMenuItems.value.length > 0) {
    contextMenuRef.value?.show(event);
  }
}

function updateScrollShadows() {
  const el = scrollEl.value;
  if (!el) return;
  canScrollLeft.value = el.scrollLeft > 4;
  canScrollRight.value = el.scrollLeft + el.clientWidth < el.scrollWidth - 4;
}

let resizeObserver: ResizeObserver | null = null;

onMounted(() => {
  updateScrollShadows();
  if (typeof ResizeObserver !== "undefined" && scrollEl.value) {
    resizeObserver = new ResizeObserver(updateScrollShadows);
    resizeObserver.observe(scrollEl.value);
  }
});

onUnmounted(() => {
  resizeObserver?.disconnect();
  resizeObserver = null;
});

// Scroll active tab into view and refresh overflow shadows whenever tabs change
watch(
  [() => tabStore.activeKey, () => tabStore.tabs.length],
  async () => {
    await nextTick();
    const el = scrollEl.value;
    if (!el) return;
    const active = el.querySelector('.tab-item[data-active="true"]') as HTMLElement | null;
    active?.scrollIntoView({ inline: "nearest", block: "nearest" });
    updateScrollShadows();
  },
);
</script>

<style scoped>
/* Hide scrollbar on the tab strip */
div::-webkit-scrollbar {
  display: none;
}
</style>
