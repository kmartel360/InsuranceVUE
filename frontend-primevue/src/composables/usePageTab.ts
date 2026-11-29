import { useRoute } from "vue-router";
import { useTabStore, normalizeTabKey } from "@/stores/tabs";

/**
 * Call inside a page component's setup() to upgrade its own workspace tab title
 * after async data loads.
 *
 * Captures the page's own canonical tab key once at setup time so cached
 * `<keep-alive>` instances NEVER overwrite another tab's title when the user
 * switches routes.
 *
 * @example
 * const { setTabTitle } = usePageTab();
 * setTabTitle("Smith, John");
 */
export function usePageTab() {
  const route = useRoute();
  const tabStore = useTabStore();

  // Captured once per mounted page instance — immune to global route changes while cached.
  const ownTabKey = normalizeTabKey(route.path);
  const defaultTabTitle = String(route.meta?.title ?? "Page");

  function setTabTitle(title: string | null | undefined) {
    const normalizedTitle = title?.trim();
    tabStore.setTitle(ownTabKey, normalizedTitle || defaultTabTitle);
  }

  function resetTabTitle() {
    tabStore.setTitle(ownTabKey, defaultTabTitle);
  }

  return { setTabTitle, resetTabTitle, ownTabKey };
}
