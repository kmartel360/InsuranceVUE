import { beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { reactive } from "vue";
import { createPinia, setActivePinia } from "pinia";
import { useTabStore } from "@/stores/tabs";
import { usePageTab } from "./usePageTab";

const routeMock = reactive({
  path: "/accounts/SMITJ01",
  fullPath: "/accounts/SMITJ01",
  meta: { title: "Account Detail" } as Record<string, unknown>,
});

vi.mock("vue-router", () => ({
  useRoute: () => routeMock,
}));

describe("usePageTab", () => {
  beforeEach(() => {
    localStorage.clear();
    setActivePinia(createPinia());
    routeMock.path = "/accounts/SMITJ01";
    routeMock.fullPath = "/accounts/SMITJ01";
    routeMock.meta = { title: "Account Detail" };
  });

  it("captures its own tab key so switching routes never clobbers another tab's title", () => {
    const store = useTabStore();

    // Open Account tab and set its title via usePageTab
    store.syncRoute({
      name: "account-detail",
      path: "/accounts/SMITJ01",
      fullPath: "/accounts/SMITJ01",
      meta: { title: "Account Detail" },
    });
    const accountTab = usePageTab();
    accountTab.setTabTitle("Smith, John");

    // Open a Policy tab and set its dynamic title
    store.pendingNewTab = true;
    store.syncRoute({
      name: "policy-auto-detail",
      path: "/policies/auto/42",
      fullPath: "/policies/auto/42",
      meta: { title: "Auto Policy" },
    });
    store.setTitle("/policies/auto/42", "POL-999 · Contract");

    // Simulate global reactive route changing while the Account page is cached in <keep-alive>
    routeMock.path = "/policies/auto/42";
    routeMock.fullPath = "/policies/auto/42";
    routeMock.meta = { title: "Auto Policy" };

    // Policy tab's title must NOT be clobbered, and late updates from Account still target Account
    expect(store.tabs.find((t) => t.key === "/policies/auto/42")?.title).toBe("POL-999 · Contract");
    accountTab.setTabTitle("Smith, John (Updated)");
    expect(store.tabs.find((t) => t.key === "/accounts/SMITJ01")?.title).toBe(
      "Smith, John (Updated)",
    );
    expect(store.tabs.find((t) => t.key === "/policies/auto/42")?.title).toBe("POL-999 · Contract");
  });
});
