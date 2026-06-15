import { watch } from "vue";
import { useRoute } from "vue-router";
import { useTabStore } from "@/stores/tabs";

/**
 * Call inside a page component's setup() to register the page as a tab
 * and optionally update the tab title after async data loads.
 *
 * @example
 * const { setTabTitle } = usePageTab()
 * // After loading client data:
 * setTabTitle(`Smith, John`)
 */
export function usePageTab() {
  const route = useRoute();
  const tabStore = useTabStore();

  function setTabTitle(title: string) {
    tabStore.setTitle(route.fullPath, title);
  }

  // Also update if the route itself changes (e.g. query param tabs)
  watch(
    () => route.fullPath,
    () => {
      // Reset to meta title on navigation
      tabStore.setTitle(route.fullPath, String(route.meta.title ?? "Page"));
    },
  );

  return { setTabTitle };
}
