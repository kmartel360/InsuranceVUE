<template>
  <div
    v-if="tabStore.tabs.length > 0"
    class="tab-bar flex items-stretch border-b border-surface-200 bg-surface-50 overflow-hidden shrink-0"
    style="min-height: 36px"
  >
    <!-- Scrollable tab list + inline "+" button -->
    <div
      ref="scrollEl"
      class="flex items-stretch overflow-x-auto flex-1 scroll-smooth"
      style="scrollbar-width: none"
    >
      <div
        v-for="tab in tabStore.tabs"
        :key="tab.key"
        :class="[
          'tab-item group flex items-center gap-1.5 px-3 shrink-0 cursor-pointer select-none border-r border-surface-200 transition-colors',
          tab.key === tabStore.activeKey
            ? 'bg-surface-0 text-surface-900 font-medium border-b-2 border-b-primary'
            : 'bg-surface-50 text-surface-500 hover:bg-surface-100 hover:text-surface-700',
        ]"
        style="max-width: 200px; min-width: 100px; height: 36px"
        :title="tab.title"
        @click="navigateTo(tab)"
        @mousedown.middle.prevent="tryClose(tab)"
      >
        <i v-if="tab.icon" :class="['pi shrink-0 text-xs', tab.icon]" />
        <span class="text-xs truncate flex-1">{{ tab.title }}</span>
        <button
          v-if="tab.closable"
          class="shrink-0 w-4 h-4 flex items-center justify-center rounded hover:bg-surface-200 opacity-0 group-hover:opacity-100 border-none bg-transparent cursor-pointer p-0 transition-opacity"
          :class="{ 'opacity-100': tab.key === tabStore.activeKey }"
          @click.stop="tryClose(tab)"
        >
          <i class="pi pi-times text-[10px] text-surface-400" />
        </button>
      </div>

      <!-- "+" sits right after the last tab, scrolls with them -->
      <button
        class="shrink-0 flex items-center justify-center w-8 h-full bg-surface-50 text-surface-400 hover:text-surface-700 hover:bg-surface-100 transition-colors cursor-pointer border-none border-r border-surface-200"
        title="New tab"
        @click="addTab"
      >
        <i class="pi pi-plus text-xs" />
      </button>
    </div>

    <!-- Close-all button — fixed at the far right -->
    <button
      v-if="tabStore.tabs.some((t) => t.closable)"
      class="shrink-0 flex items-center justify-center w-8 border-l border-surface-200 bg-surface-50 text-surface-400 hover:text-surface-700 hover:bg-surface-100 transition-colors cursor-pointer border-t-0 border-r-0 border-b-0"
      title="Close all tabs"
      @click="closeAll"
    >
      <i class="pi pi-times text-xs" />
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
    const active = el.querySelector(".tab-item.bg-surface-0") as HTMLElement | null;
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
