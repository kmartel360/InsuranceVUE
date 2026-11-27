<template>
  <div
    v-if="tabStore.tabs.length > 0"
    class="tab-bar flex items-stretch border-b border-surface-200 bg-surface-50 overflow-hidden shrink-0 h-[34px]"
  >
    <!-- Scrollable tab list + inline "+" button -->
    <div
      ref="scrollEl"
      role="tablist"
      aria-label="Open workspace tabs"
      class="flex items-stretch overflow-x-auto flex-1 scroll-smooth"
      style="scrollbar-width: none"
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
            ? 'bg-surface-0 text-surface-900 font-semibold border-b-navy-900 dark:border-b-surface-0'
            : 'bg-surface-50 text-surface-500 font-medium border-b-transparent hover:bg-surface-100 dark:hover:bg-surface-800 hover:text-surface-900 dark:hover:text-surface-100',
        ]"
        style="max-width: 210px; min-width: 100px"
        :title="tab.title"
        @click="navigateTo(tab)"
        @keydown.enter="navigateTo(tab)"
        @keydown.space.prevent="navigateTo(tab)"
        @mousedown.middle.prevent="tryClose(tab)"
      >
        <i
          v-if="tab.icon"
          :class="[
            'pi shrink-0 text-[11px]',
            tab.icon,
            tab.key === tabStore.activeKey ? 'text-navy-900 dark:text-surface-0' : 'text-surface-400',
          ]"
          aria-hidden="true"
        />
        <span class="text-xs truncate flex-1">{{ tab.title }}</span>
        <button
          v-if="tab.closable"
          type="button"
          :aria-label="`Close ${tab.title}`"
          class="shrink-0 w-4 h-4 flex items-center justify-center rounded-[2px] text-surface-400 hover:text-surface-900 hover:bg-surface-200 dark:hover:bg-surface-700 dark:hover:text-surface-0 opacity-0 group-hover:opacity-100 focus:opacity-100 border-none bg-transparent cursor-pointer p-0 transition-opacity"
          :class="{ 'opacity-100': tab.key === tabStore.activeKey }"
          @click.stop="tryClose(tab)"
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
        @click="addTab"
      >
        <i class="pi pi-plus text-[11px]" aria-hidden="true" />
      </button>
    </div>

    <!-- Close-all button — fixed at the far right -->
    <button
      v-if="tabStore.tabs.some((t) => t.closable)"
      type="button"
      aria-label="Close all tabs"
      class="shrink-0 flex items-center justify-center w-8 border-0 border-l border-surface-200 bg-surface-50 text-surface-400 hover:text-surface-900 hover:bg-surface-100 dark:hover:bg-surface-800 dark:hover:text-surface-100 transition-colors cursor-pointer"
      title="Close all tabs"
      @click="closeAll"
    >
      <i class="pi pi-times text-[11px]" aria-hidden="true" />
    </button>
  </div>
</template>

<script setup lang="ts">
import { ref, watch, nextTick } from "vue";
import { useRouter } from "vue-router";
import { useTabStore, type AppTab } from "@/stores/tabs";

const router = useRouter();
const tabStore = useTabStore();
const scrollEl = ref<HTMLElement | null>(null);

function addTab() {
  tabStore.pendingNewTab = true;
  router.push({ path: "/new-tab", query: { t: Date.now() } });
}

function navigateTo(tab: AppTab) {
  tabStore.activeKey = tab.key;
  // Switching to an already-open tab must not grow browser history — otherwise
  // native/back-button navigation drifts through stale tab-switch entries.
  router.replace(tab.path);
}

function tryClose(tab: AppTab) {
  if (!tab.closable) return;
  const navigatePath = tabStore.close(tab.key);
  if (navigatePath !== null) {
    router.replace(navigatePath);
  }
}

function closeAll() {
  tabStore.closeAll();
  router.replace("/dashboard");
}

// Scroll the active tab into view whenever it changes
watch(
  () => tabStore.activeKey,
  async () => {
    await nextTick();
    const el = scrollEl.value;
    if (!el) return;
    const active = el.querySelector('.tab-item[data-active="true"]') as HTMLElement | null;
    active?.scrollIntoView({ inline: "nearest", block: "nearest" });
  },
);
</script>

<style scoped>
/* Hide scrollbar on the tab strip */
div::-webkit-scrollbar {
  display: none;
}
</style>
