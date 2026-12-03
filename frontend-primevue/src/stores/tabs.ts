import { defineStore } from "pinia";
import { computed, ref, watch } from "vue";
import type { RouteLocationNormalizedLoaded } from "vue-router";

export interface AppTab {
  /** Canonical tab key — normalized route path (without query/hash) */
  key: string;
  /** Full route path (including query/hash) to navigate back to */
  path: string;
  /** Display label in tab strip & header */
  title: string;
  /** PrimeIcons class e.g. 'pi-home' */
  icon?: string;
  /** Whether the X button shows. Dashboard sets this false. */
  closable: boolean;
  /** Monotonic instance id used to evict <keep-alive> cache when a tab is closed and reopened */
  instanceId: number;
  /** Whether this tab points to an admin-only route */
  requiresAdmin?: boolean;
  /** Optional IAM permission key required for this tab's route */
  requiredPermission?: string;
}

/** The pinned dashboard tab — always first, never closable, never replaced. */
export const DASHBOARD_KEY = "/dashboard";
export const NEW_TAB_PATH = "/new-tab";
export const MAX_TABS = 15;

const STORAGE_KEY = "icm-tabs-state";

let _nextInstanceId = 1;
function nextInstanceId(): number {
  return _nextInstanceId++;
}

/**
 * Normalize a path or fullPath into a canonical tab key.
 * Strips query strings and hashes so e.g. `/accounts/SMITJ01?tab=policies`
 * reuses the existing `/accounts/SMITJ01` tab instead of creating a duplicate.
 */
export function normalizeTabKey(pathOrFullPath: string): string {
  const withoutHash = pathOrFullPath.split("#")[0] ?? pathOrFullPath;
  const withoutQuery = withoutHash.split("?")[0] ?? withoutHash;
  if (withoutQuery.length > 1 && withoutQuery.endsWith("/")) {
    return withoutQuery.slice(0, -1);
  }
  return withoutQuery || "/";
}

function inferRequiredPermission(key: string): string | undefined {
  if (key === "/social-content") return "marketing.manage";
  if (key === "/rewrite-earnings" || key.startsWith("/rewrite-earnings/")) return "commissions.read";
  if (key === "/budget") return "finance.personal";
  if (
    key === "/admin/policy-rewrite/document-templates" ||
    key.startsWith("/admin/policy-rewrite/document-templates/") ||
    key === "/admin/document-categories" ||
    key === "/admin/document-templates" ||
    key.startsWith("/admin/document-templates/")
  ) {
    return "templates.manage";
  }
  return undefined;
}

function createDashboardTab(): AppTab {
  return {
    key: DASHBOARD_KEY,
    path: DASHBOARD_KEY,
    title: "Dashboard",
    icon: "pi-home",
    closable: false,
    instanceId: nextInstanceId(),
  };
}

function loadPersistedState(): { tabs: AppTab[]; activeKey: string } {
  const dashboardTab = createDashboardTab();
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return { tabs: [dashboardTab], activeKey: DASHBOARD_KEY };
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed.tabs) || parsed.tabs.length === 0) {
      return { tabs: [dashboardTab], activeKey: DASHBOARD_KEY };
    }
    const seen = new Set<string>([DASHBOARD_KEY]);
    const restored: AppTab[] = [dashboardTab];
    for (const item of parsed.tabs as Partial<AppTab>[]) {
      if (!item || typeof item.path !== "string") continue;
      const key = normalizeTabKey(item.key ?? item.path);
      if (key === NEW_TAB_PATH || seen.has(key)) continue;
      seen.add(key);
      const restoredPermission =
        typeof item.requiredPermission === "string"
          ? item.requiredPermission
          : inferRequiredPermission(key);
      restored.push({
        key,
        path: item.path,
        title: typeof item.title === "string" && item.title.trim() ? item.title : "Page",
        ...(typeof item.icon === "string" ? { icon: item.icon } : {}),
        closable: item.closable !== false,
        instanceId: nextInstanceId(),
        requiresAdmin: Boolean(item.requiresAdmin || (key.startsWith("/admin") && !restoredPermission)),
        ...(restoredPermission ? { requiredPermission: restoredPermission } : {}),
      });
      if (restored.length >= MAX_TABS) break;
    }
    const rawActiveKey =
      typeof parsed.activeKey === "string" ? normalizeTabKey(parsed.activeKey) : DASHBOARD_KEY;
    const activeKey = seen.has(rawActiveKey) ? rawActiveKey : DASHBOARD_KEY;
    return { tabs: restored, activeKey };
  } catch {
    return { tabs: [dashboardTab], activeKey: DASHBOARD_KEY };
  }
}

export const useTabStore = defineStore("tabs", () => {
  const persisted = loadPersistedState();
  const tabs = ref<AppTab[]>(persisted.tabs);
  const activeKey = ref<string>(persisted.activeKey);

  // Per-canonical-path instance ids used to build <keep-alive> keys from the rendered
  // `route` itself (never from `activeKey`, which can briefly diverge from `route` during
  // async navigation or tab switching and cause Vue KeepAlive `ctx.deactivate` crashes).
  const instanceIdByKey = new Map<string, number>();
  const closedKeys = new Set<string>();
  for (const tab of persisted.tabs) {
    instanceIdByKey.set(tab.key, tab.instanceId);
  }

  function resolveInstanceIdForOpen(key: string, explicitId?: number): number {
    if (explicitId !== undefined) {
      closedKeys.delete(key);
      instanceIdByKey.set(key, explicitId);
      return explicitId;
    }
    if (closedKeys.has(key)) {
      closedKeys.delete(key);
      const fresh = nextInstanceId();
      instanceIdByKey.set(key, fresh);
      return fresh;
    }
    const existing = instanceIdByKey.get(key);
    if (existing !== undefined) {
      return existing;
    }
    const created = nextInstanceId();
    instanceIdByKey.set(key, created);
    return created;
  }

  /**
   * Set to true before navigating to open the next route in a new tab
   * rather than replacing the currently focused tab.
   * Automatically reset to false after the next navigation is processed.
   */
  const pendingNewTab = ref(false);

  const activeTab = computed(() => tabs.value.find((t) => t.key === activeKey.value) ?? null);

  /**
   * Key for the currently active tab (useful for diagnostics/tests).
   * For `<keep-alive>` inside `<RouterView>`, always prefer `instanceKeyForRoute(route)`
   * so the VNode key is strictly bound to the rendered `route`/`Component`.
   */
  const activeInstanceKey = computed(() => {
    const tab = activeTab.value;
    return tab ? `${tab.key}#${tab.instanceId}` : "";
  });

  /**
   * Compute a `<keep-alive>` key strictly from the rendered Vue Router `route`.
   * Including `route.name` + canonical `route.path` guarantees two different route
   * components can never collide on the same KeepAlive cache key while navigation
   * or tab switching is in flight.
   */
  function instanceKeyForRoute(
    route: Pick<RouteLocationNormalizedLoaded, "name" | "path">,
  ): string {
    const key = normalizeTabKey(route.path);
    const routeName = route.name ? String(route.name) : "";
    let instanceId = instanceIdByKey.get(key);
    if (instanceId === undefined) {
      instanceId = nextInstanceId();
      instanceIdByKey.set(key, instanceId);
    }
    return routeName ? `${routeName}:${key}#${instanceId}` : `${key}#${instanceId}`;
  }

  function findTabIndex(key: string): number {
    const exact = tabs.value.findIndex((t) => t.key === key);
    if (exact !== -1) return exact;
    const normalized = normalizeTabKey(key);
    return tabs.value.findIndex((t) => t.key === normalized);
  }

  /** Add a brand-new tab and make it active, enforcing MAX_TABS to match <keep-alive>. */
  function openInNewTab(tab: Omit<AppTab, "instanceId"> & { instanceId?: number }) {
    const key = normalizeTabKey(tab.key);
    const existingIdx = tabs.value.findIndex((t) => t.key === key);
    if (existingIdx !== -1) {
      tabs.value[existingIdx]!.path = tab.path;
      activeKey.value = key;
      return;
    }

    if (tabs.value.length >= MAX_TABS) {
      // Evict the oldest closable non-active tab first
      const evictIdx = tabs.value.findIndex((t) => t.closable && t.key !== activeKey.value);
      if (evictIdx !== -1) {
        const evicted = tabs.value[evictIdx]!;
        closedKeys.add(evicted.key);
        tabs.value.splice(evictIdx, 1);
      }
    }

    const instanceId = resolveInstanceIdForOpen(key, tab.instanceId);
    tabs.value.push({
      ...tab,
      key,
      instanceId,
    });
    activeKey.value = key;
  }

  /**
   * Replace the currently active tab in-place with new route data.
   * Never replaces the pinned dashboard tab.
   */
  function replaceCurrentTab(tab: Omit<AppTab, "instanceId"> & { instanceId?: number }) {
    const key = normalizeTabKey(tab.key);
    const idx = tabs.value.findIndex((t) => t.key === activeKey.value);
    if (idx === -1 || tabs.value[idx]!.key === DASHBOARD_KEY) {
      openInNewTab(tab);
      return;
    }
    const previous = tabs.value[idx]!;
    if (previous.key !== key) {
      closedKeys.add(previous.key);
    }
    const instanceId = resolveInstanceIdForOpen(key, tab.instanceId);
    tabs.value[idx] = {
      ...tab,
      key,
      instanceId,
    };
    activeKey.value = key;
  }

  /** Sync Vue Router navigation into the workspace tab list. */
  function syncRoute(route: Pick<RouteLocationNormalizedLoaded, "name" | "path" | "fullPath" | "meta">) {
    if (!route.name || route.meta?.public === true) return;
    const name = String(route.name);
    if (name === "not-found") return;

    // 1. Dashboard: always activate the pinned tab — never replace or open a new one
    if (name === "dashboard") {
      activeKey.value = DASHBOARD_KEY;
      pendingNewTab.value = false;
      return;
    }

    const key = normalizeTabKey(route.path);
    const requiredPermission =
      typeof route.meta?.permission === "string"
        ? route.meta.permission
        : inferRequiredPermission(key);
    const tab: Omit<AppTab, "instanceId"> = {
      key,
      path: route.fullPath,
      title: String(route.meta?.title ?? "Page"),
      icon: String(route.meta?.icon ?? "pi-file"),
      closable: true,
      requiresAdmin: Boolean(route.meta?.requiresAdmin || (key.startsWith("/admin") && !requiredPermission)),
      ...(requiredPermission ? { requiredPermission } : {}),
    };

    // 2. Canonical tab already open — activate it and keep its latest fullPath (query/hash)
    const existing = tabs.value.find((t) => t.key === key);
    if (existing) {
      existing.path = route.fullPath;
      activeKey.value = key;
      pendingNewTab.value = false;
      return;
    }

    // 3. New tab requested, OR current tab is the pinned dashboard
    if (pendingNewTab.value || activeKey.value === DASHBOARD_KEY) {
      openInNewTab(tab);
      pendingNewTab.value = false;
      return;
    }

    // 4. Normal navigation — replace the current focused tab in-place
    replaceCurrentTab(tab);
  }

  /** Update the display title of an already-open tab (call after async data loads). */
  function setTitle(key: string, title: string) {
    const idx = findTabIndex(key);
    if (idx !== -1 && title.trim()) {
      tabs.value[idx]!.title = title.trim();
    }
  }

  /** Close a tab by key (accepts canonical path or fullPath). Returns next path if it was active. */
  function close(key: string): string | null {
    const idx = findTabIndex(key);
    if (idx === -1) return null;
    const tab = tabs.value[idx]!;
    if (!tab.closable) return null; // guard: dashboard can never be closed
    closedKeys.add(tab.key);
    const wasActive = activeKey.value === tab.key;
    tabs.value.splice(idx, 1);
    if (!wasActive) return null;
    if (tabs.value.length === 0) return DASHBOARD_KEY;
    const nextIdx = Math.max(0, idx - 1);
    const next = tabs.value[nextIdx]!;
    activeKey.value = next.key;
    return next.path;
  }

  /** Close all closable tabs except `keepKey` (keeps Dashboard + the target tab). */
  function closeOthers(keepKey: string): string | null {
    const keepNormalized = normalizeTabKey(keepKey);
    for (const tab of tabs.value) {
      if (tab.closable && tab.key !== keepNormalized) {
        closedKeys.add(tab.key);
      }
    }
    const target = tabs.value.find((t) => t.key === keepNormalized);
    tabs.value = tabs.value.filter((t) => !t.closable || t.key === keepNormalized);
    if (target) {
      activeKey.value = target.key;
      return target.path;
    }
    activeKey.value = DASHBOARD_KEY;
    return DASHBOARD_KEY;
  }

  /** Close all closable tabs and return to the pinned Dashboard tab. */
  function closeAll() {
    for (const tab of tabs.value) {
      if (tab.closable) {
        closedKeys.add(tab.key);
      }
    }
    const existingDashboard = tabs.value.find((t) => t.key === DASHBOARD_KEY);
    const dashboardTab = existingDashboard ?? createDashboardTab();
    instanceIdByKey.set(DASHBOARD_KEY, dashboardTab.instanceId);
    tabs.value = [dashboardTab];
    activeKey.value = DASHBOARD_KEY;
    pendingNewTab.value = false;
  }

  /** Reset tabs and optionally clear localStorage (used on logout / clearAuth). */
  function reset(clearStorage = true) {
    for (const tab of tabs.value) {
      closedKeys.add(tab.key);
    }
    const dashboardTab = createDashboardTab();
    closedKeys.delete(DASHBOARD_KEY);
    instanceIdByKey.set(DASHBOARD_KEY, dashboardTab.instanceId);
    tabs.value = [dashboardTab];
    activeKey.value = DASHBOARD_KEY;
    pendingNewTab.value = false;
    if (clearStorage) {
      try {
        localStorage.removeItem(STORAGE_KEY);
      } catch {
        /* storage unavailable */
      }
    }
  }

  /** Remove any restored tabs the signed-in user is not authorized to view. */
  function pruneUnauthorizedTabs(
    isAdmin: boolean,
    hasPermission?: (permissionKey: string) => boolean,
  ) {
    if (isAdmin) return;
    const before = tabs.value.length;
    tabs.value = tabs.value.filter((t) => {
      if (t.requiresAdmin || t.key.startsWith("/admin")) {
        closedKeys.add(t.key);
        return false;
      }
      const perm = t.requiredPermission ?? inferRequiredPermission(t.key);
      if (perm && hasPermission && !hasPermission(perm)) {
        closedKeys.add(t.key);
        return false;
      }
      return true;
    });
    if (tabs.value.length !== before && !tabs.value.some((t) => t.key === activeKey.value)) {
      activeKey.value = DASHBOARD_KEY;
    }
  }

  /** Remove any restored admin tabs when the signed-in user is not an admin. */
  function pruneAdminTabs(isAdmin: boolean) {
    pruneUnauthorizedTabs(isAdmin);
  }

  // Persist tabs and activeKey to localStorage on every change (excluding transient New Tab)
  watch(
    [tabs, activeKey],
    () => {
      try {
        const persistable = tabs.value
          .filter((t) => t.key !== NEW_TAB_PATH)
          .map(({ key, path, title, icon, closable, requiresAdmin, requiredPermission }) => ({
            key,
            path,
            title,
            icon,
            closable,
            requiresAdmin,
            ...(requiredPermission ? { requiredPermission } : {}),
          }));
        const persistedActive = persistable.some((t) => t.key === activeKey.value)
          ? activeKey.value
          : DASHBOARD_KEY;
        localStorage.setItem(
          STORAGE_KEY,
          JSON.stringify({
            tabs: persistable,
            activeKey: persistedActive,
          }),
        );
      } catch {
        /* storage unavailable */
      }
    },
    { deep: true },
  );

  return {
    tabs,
    activeKey,
    activeTab,
    activeInstanceKey,
    instanceKeyForRoute,
    pendingNewTab,
    openInNewTab,
    replaceCurrentTab,
    syncRoute,
    setTitle,
    close,
    closeOthers,
    closeAll,
    reset,
    pruneAdminTabs,
    pruneUnauthorizedTabs,
  };
});
