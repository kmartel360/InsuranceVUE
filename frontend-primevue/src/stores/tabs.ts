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

export const useTabStore = defineStore('tabs', () => {
  const tabs = ref<AppTab[]>([])
  const activeKey = ref<string>('')

  /** Open a route as a tab (or activate it if already open). */
  function open(tab: AppTab) {
    const existing = tabs.value.find(t => t.key === tab.key)
    if (existing) {
      activeKey.value = tab.key
    } else {
      tabs.value.push(tab)
      activeKey.value = tab.key
    }
  }

  /** Update the display title of an already-open tab (call after data loads). */
  function setTitle(key: string, title: string) {
    const tab = tabs.value.find(t => t.key === key)
    if (tab) tab.title = title
  }

  /** Close a tab by key. Navigates to the adjacent tab. Returns the path to navigate to, or null if it was not active. */
  function close(key: string): string | null {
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
    // Keep only the first non-closable tab (Dashboard)
    const pinned = tabs.value.find(t => !t.closable)
    tabs.value = pinned ? [pinned] : []
    activeKey.value = pinned?.key ?? ''
  }

  return { tabs, activeKey, open, setTitle, close, closeAll }
})
