import { defineStore } from 'pinia'
import { ref } from 'vue'

export interface AppTab {
  /** Unique key — route.fullPath */
  key: string
  /** Route path for navigation */
  path: string
  /** Display label in tab strip */
  title: string
  /** PrimeIcons class e.g. 'pi-home' */
  icon?: string
  /** Whether the X button shows. Dashboard-like tabs set this false. */
  closable: boolean
}

/** The pinned dashboard tab — always first, never closable, never replaced. */
export const DASHBOARD_KEY = '/dashboard'

const DASHBOARD_TAB: AppTab = {
  key: DASHBOARD_KEY,
  path: DASHBOARD_KEY,
  title: 'Dashboard',
  icon: 'pi-home',
  closable: false,
}

export const useTabStore = defineStore('tabs', () => {
  const tabs = ref<AppTab[]>([DASHBOARD_TAB])
  const activeKey = ref<string>(DASHBOARD_KEY)

  /**
   * Set this to true before navigating to force the next route change to open
   * in a new tab rather than replacing the current one.
   * Automatically reset to false after the next navigation is processed.
   */
  const pendingNewTab = ref(false)

  /** Add a brand-new tab and make it active. */
  function openInNewTab(tab: AppTab) {
    tabs.value.push(tab)
    activeKey.value = tab.key
  }

  /**
   * Replace the currently active tab in-place with new route data.
   * Used when navigating within the same tab context.
   * Never replaces the pinned dashboard tab.
   */
  function replaceCurrentTab(tab: AppTab) {
    const idx = tabs.value.findIndex(t => t.key === activeKey.value)
    if (idx === -1 || tabs.value[idx].key === DASHBOARD_KEY) {
      openInNewTab(tab)
      return
    }
    tabs.value[idx] = tab
    activeKey.value = tab.key
  }

  /** Update the display title of an already-open tab (call after data loads). */
  function setTitle(key: string, title: string) {
    const tab = tabs.value.find(t => t.key === key)
    if (tab) tab.title = title
  }

  /** Close a tab by key. Returns the path to navigate to if it was active, or null. */
  function close(key: string): string | null {
    const tab = tabs.value.find(t => t.key === key)
    if (!tab || !tab.closable) return null   // guard: dashboard can never be closed
    const idx = tabs.value.findIndex(t => t.key === key)
    if (idx === -1) return null
    const wasActive = activeKey.value === key
    tabs.value.splice(idx, 1)
    if (!wasActive) return null
    if (tabs.value.length === 0) return '/'
    // Prefer the tab to the left; fall back to the new item at same index
    const nextIdx = Math.max(0, idx - 1)
    const next = tabs.value[nextIdx]
    activeKey.value = next.key
    return next.path
  }

  function closeAll() {
    // Always keep the pinned dashboard tab first
    tabs.value = [DASHBOARD_TAB]
    activeKey.value = DASHBOARD_KEY
  }

  return { tabs, activeKey, pendingNewTab, openInNewTab, replaceCurrentTab, setTitle, close, closeAll }
})
