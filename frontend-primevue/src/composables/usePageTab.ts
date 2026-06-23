import { computed, watch } from "vue";
import { useRoute } from "vue-router";
import { useTabStore } from "@/stores/tabs";

/**
 * Call inside a page component's setup() to register the page as a tab
 * and optionally upgrade the tab title after async data loads.
 *
 * @example
 * const { setTabTitle } = usePageTab()
 * // After loading client data:
 * setTabTitle(`Smith, John`)
 */
export function usePageTab() {
  const route = useRoute();
  const tabStore = useTabStore();
  const currentTabKey = computed(() => route.fullPath);
  const defaultTabTitle = computed(() => String(route.meta.title ?? "Page"));

  function syncTabTitle(title: string) {
    tabStore.setTitle(currentTabKey.value, title);
  }

  function setTabTitle(title: string | null | undefined) {
    const normalizedTitle = title?.trim();
    syncTabTitle(normalizedTitle || defaultTabTitle.value);
  }

  function resetTabTitle() {
    syncTabTitle(defaultTabTitle.value);
  }

  // When the route key changes, re-apply the route meta title until the page
  // upgrades it with real loaded data.
  watch(
    [currentTabKey, defaultTabTitle],
    () => {
      resetTabTitle();
    },
    { immediate: true },
  );

  return { setTabTitle, resetTabTitle };
}
