import { useRouter } from "vue-router";
import { useTabStore, DASHBOARD_KEY, NEW_TAB_PATH, type AppTab } from "@/stores/tabs";

/**
 * Shared workspace tab navigation actions used by both desktop AppTabBar
 * and mobile AppHeader tab drawer (plus sidebar/search Ctrl+Click).
 */
export function useTabActions() {
  const router = useRouter();
  const tabStore = useTabStore();

  function openNewTab() {
    tabStore.pendingNewTab = true;
    void router.push(NEW_TAB_PATH);
  }

  function openPathInNewTab(path: string) {
    tabStore.pendingNewTab = true;
    void router.push(path);
  }

  function switchToTab(tab: AppTab) {
    tabStore.activeKey = tab.key;
    // Switching to an already-open tab must not grow browser history — otherwise
    // native/back-button navigation drifts through stale tab-switch entries.
    void router.replace(tab.path);
  }

  function closeTab(tab: AppTab) {
    if (!tab.closable) return;
    const navigatePath = tabStore.close(tab.key);
    if (navigatePath !== null) {
      const prevEntry =
        typeof window !== "undefined" ? (window.history.state?.back as string | null) : null;
      if (prevEntry === navigatePath) {
        router.back();
      } else {
        void router.replace(navigatePath);
      }
    }
  }

  function closeOtherTabs(tab: AppTab) {
    const targetPath = tabStore.closeOthers(tab.key);
    if (targetPath !== null) {
      void router.replace(targetPath);
    }
  }

  function closeAllTabs() {
    tabStore.closeAll();
    void router.replace(DASHBOARD_KEY);
  }

  return {
    tabStore,
    openNewTab,
    openPathInNewTab,
    switchToTab,
    closeTab,
    closeOtherTabs,
    closeAllTabs,
  };
}
