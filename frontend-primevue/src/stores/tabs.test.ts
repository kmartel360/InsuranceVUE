import { beforeEach, describe, expect, it } from "vite-plus/test";
import { createPinia, setActivePinia } from "pinia";
import { defineComponent, h, KeepAlive, nextTick, watch } from "vue";
import { createMemoryHistory, createRouter, RouterView, useRoute } from "vue-router";
import { flushPromises, mount } from "@vue/test-utils";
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

  it("never collides KeepAlive keys when navigating from /new-tab, switching tabs, or closing active tabs", async () => {
    const DashboardStub = defineComponent({
      name: "DashboardStub",
      setup() {
        return () => h("div", { "data-testid": "page" }, "Dashboard Page");
      },
    });
    const NewTabStub = defineComponent({
      name: "NewTabStub",
      setup() {
        return () => h("div", { "data-testid": "page" }, "New Tab Page");
      },
    });
    const AccountStub = defineComponent({
      name: "AccountStub",
      setup() {
        const r = useRoute();
        return () => h("div", { "data-testid": "page" }, `Account ${String(r.params.id)}`);
      },
    });

    const router = createRouter({
      history: createMemoryHistory(),
      routes: [
        { path: "/dashboard", name: "dashboard", component: () => Promise.resolve(DashboardStub) },
        { path: "/new-tab", name: "new-tab", component: () => Promise.resolve(NewTabStub) },
        {
          path: "/accounts/:id",
          name: "account-detail",
          component: () => Promise.resolve(AccountStub),
        },
      ],
    });

    const Shell = defineComponent({
      setup() {
        const route = useRoute();
        const tabStore = useTabStore();
        watch(
          () => route.fullPath,
          () => tabStore.syncRoute(route),
          { immediate: true, flush: "sync" },
        );
        return () =>
          h(RouterView, null, {
            default: ({ Component, route: currentRoute }: { Component: unknown; route: typeof route }) =>
              h(KeepAlive, { max: 15 }, () =>
                Component
                  ? h(Component as object, { key: tabStore.instanceKeyForRoute(currentRoute) })
                  : null,
              ),
          });
      },
    });

    const errors: unknown[] = [];
    const pinia = createPinia();
    setActivePinia(pinia);

    await router.push("/dashboard");
    await router.isReady();

    const wrapper = mount(Shell, {
      global: {
        plugins: [pinia, router],
        config: {
          errorHandler(err) {
            errors.push(err);
          },
        },
      },
    });
    await flushPromises();
    expect(wrapper.text()).toContain("Dashboard Page");

    const store = useTabStore();

    // 1. Open New Tab, then navigate to /accounts/158317 (previously triggered ctx.deactivate crash)
    store.pendingNewTab = true;
    await router.push("/new-tab");
    await flushPromises();
    expect(wrapper.text()).toContain("New Tab Page");

    await router.push("/accounts/158317");
    await flushPromises();
    expect(wrapper.text()).toContain("Account 158317");

    // 2. Simulate tab switch where activeKey changes BEFORE async router.replace resolves
    store.activeKey = DASHBOARD_KEY;
    await nextTick();
    await router.replace(DASHBOARD_KEY);
    await flushPromises();
    expect(wrapper.text()).toContain("Dashboard Page");

    // 3. Switch back to Account 158317, then close it (activeKey changes before router.replace)
    store.activeKey = "/accounts/158317";
    await nextTick();
    await router.replace("/accounts/158317");
    await flushPromises();
    expect(wrapper.text()).toContain("Account 158317");

    const nextPath = store.close("/accounts/158317");
    await nextTick();
    await router.replace(nextPath ?? DASHBOARD_KEY);
    await flushPromises();
    expect(wrapper.text()).toContain("Dashboard Page");

    // 4. Reopen Account 158317 — gets a fresh key without any Vue runtime errors
    await router.push("/accounts/158317");
    await flushPromises();
    expect(wrapper.text()).toContain("Account 158317");

    expect(errors).toEqual([]);
    wrapper.unmount();
  });

  it("prunes permission-gated tabs via pruneUnauthorizedTabs while preserving permitted ones", () => {
    const store = useTabStore();
    store.pendingNewTab = true;
    store.syncRoute({
      name: "rewrite-earnings",
      path: "/rewrite-earnings",
      fullPath: "/rewrite-earnings",
      meta: { title: "Earnings", permission: "commissions.read" },
    });
    store.pendingNewTab = true;
    store.syncRoute({
      name: "social-content",
      path: "/social-content",
      fullPath: "/social-content",
      meta: { title: "Social Content", permission: "marketing.manage" },
    });
    store.pendingNewTab = true;
    store.syncRoute({
      name: "budget",
      path: "/budget",
      fullPath: "/budget",
      meta: { title: "Budget & Tax", permission: "finance.personal" },
    });

    store.pruneUnauthorizedTabs(false, (perm) => perm === "commissions.read");

    expect(store.tabs.map((t) => t.key)).toEqual([DASHBOARD_KEY, "/rewrite-earnings"]);
    expect(store.activeKey).toBe(DASHBOARD_KEY);
  });
});
