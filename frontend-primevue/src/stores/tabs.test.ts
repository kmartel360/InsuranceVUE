import { beforeEach, describe, expect, it } from "vite-plus/test";
import { createPinia, setActivePinia } from "pinia";
import { nextTick } from "vue";
import {
  useTabStore,
  DASHBOARD_KEY,
  NEW_TAB_PATH,
  MAX_TABS,
  normalizeTabKey,
} from "./tabs";

describe("useTabStore", () => {
  beforeEach(() => {
    localStorage.clear();
    setActivePinia(createPinia());
  });

  it("normalizes tab keys by stripping query strings, hashes, and trailing slashes", () => {
    expect(normalizeTabKey("/accounts/SMITJ01?tab=policies#top")).toBe("/accounts/SMITJ01");
    expect(normalizeTabKey("/accounts/SMITJ01/")).toBe("/accounts/SMITJ01");
    expect(normalizeTabKey("/")).toBe("/");
  });

  it("deduplicates query-string variants into one canonical tab and updates path", () => {
    const store = useTabStore();

    store.syncRoute({
      name: "account-detail",
      path: "/accounts/SMITJ01",
      fullPath: "/accounts/SMITJ01",
      meta: { title: "Account Detail", icon: "pi-user" },
    });
    store.setTitle("/accounts/SMITJ01", "Smith, John");

    store.syncRoute({
      name: "account-detail",
      path: "/accounts/SMITJ01",
      fullPath: "/accounts/SMITJ01?tab=policies",
      meta: { title: "Account Detail", icon: "pi-user" },
    });

    expect(store.tabs).toHaveLength(2); // Dashboard + Smith, John
    expect(store.activeTab?.key).toBe("/accounts/SMITJ01");
    expect(store.activeTab?.path).toBe("/accounts/SMITJ01?tab=policies");
    expect(store.activeTab?.title).toBe("Smith, John");
  });

  it("assigns a fresh instanceId when closing and reopening a route to evict keep-alive cache", () => {
    const store = useTabStore();

    store.syncRoute({
      name: "account-detail",
      path: "/accounts/SMITJ01",
      fullPath: "/accounts/SMITJ01",
      meta: { title: "Account Detail" },
    });
    const firstKey = store.activeInstanceKey;

    store.close("/accounts/SMITJ01?tab=policies");
    expect(store.tabs).toHaveLength(1);
    expect(store.activeKey).toBe(DASHBOARD_KEY);

    store.syncRoute({
      name: "account-detail",
      path: "/accounts/SMITJ01",
      fullPath: "/accounts/SMITJ01",
      meta: { title: "Account Detail" },
    });
    expect(store.activeInstanceKey).not.toBe(firstKey);
  });

  it("enforces MAX_TABS cap, supports closeOthers, prunes admin tabs, and resets localStorage", async () => {
    const store = useTabStore();

    for (let i = 1; i <= MAX_TABS + 3; i++) {
      store.pendingNewTab = true;
      store.syncRoute({
        name: "account-detail",
        path: `/accounts/C${i}`,
        fullPath: `/accounts/C${i}`,
        meta: { title: `Client ${i}` },
      });
    }
    expect(store.tabs.length).toBe(MAX_TABS);
    expect(store.tabs[0]?.key).toBe(DASHBOARD_KEY);

    // Open an admin tab and a transient /new-tab
    store.pendingNewTab = true;
    store.syncRoute({
      name: "admin-iam",
      path: "/admin/iam",
      fullPath: "/admin/iam",
      meta: { title: "Users & Access Control", requiresAdmin: true },
    });
    store.pendingNewTab = true;
    store.syncRoute({
      name: "new-tab",
      path: NEW_TAB_PATH,
      fullPath: NEW_TAB_PATH,
      meta: { title: "New Tab" },
    });
    await nextTick();

    // Persistence excludes transient /new-tab
    const saved = JSON.parse(localStorage.getItem("icm-tabs-state") ?? "{}");
    expect(saved.tabs.some((t: { key: string }) => t.key === NEW_TAB_PATH)).toBe(false);

    // Non-admin prune removes /admin/* tabs
    store.pruneAdminTabs(false);
    expect(store.tabs.some((t) => t.key === "/admin/iam")).toBe(false);

    // Close others keeps only Dashboard + target tab
    const target = store.tabs.find((t) => t.closable)!;
    store.closeOthers(target.key);
    expect(store.tabs.map((t) => t.key)).toEqual([DASHBOARD_KEY, target.key]);

    // Reset clears both state and localStorage
    store.reset(true);
    expect(store.tabs.map((t) => t.key)).toEqual([DASHBOARD_KEY]);
    expect(localStorage.getItem("icm-tabs-state")).toBeNull();
  });
});
