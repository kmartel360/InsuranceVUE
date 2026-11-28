import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { mount, type VueWrapper } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import AppHeader from "./AppHeader.vue";
import { useTabStore, DASHBOARD_KEY } from "@/stores/tabs";

const routerMock = vi.hoisted(() => ({
  push: vi.fn(),
  replace: vi.fn(),
}));

const routeMock = vi.hoisted(() => ({
  fullPath: "/dashboard",
  meta: { title: "Dashboard" },
}));

vi.mock("vue-router", () => ({
  useRoute: () => routeMock,
  useRouter: () => routerMock,
}));

vi.mock("@/stores/auth", () => ({
  useAuthStore: () => ({ user: { username: "kevin" } }),
}));

vi.mock("@/composables/useTheme", () => ({
  useTheme: () => ({ isDark: false, toggle: vi.fn() }),
}));

let wrapper: VueWrapper | undefined;

beforeEach(() => {
  localStorage.clear();
  setActivePinia(createPinia());
  routerMock.push.mockReset();
  routerMock.replace.mockReset();
});

afterEach(() => {
  wrapper?.unmount();
  wrapper = undefined;
});

function mountHeader() {
  return mount(AppHeader, {
    global: {
      directives: { tooltip: () => {} },
      stubs: {
        GlobalSearch: true,
        Drawer: {
          props: ["visible"],
          emits: ["update:visible"],
          template:
            '<div v-if="visible" data-testid="mobile-tabs-drawer"><slot name="header" /><slot /></div>',
        },
        Button: {
          props: ["label", "icon"],
          emits: ["click"],
          template: '<button type="button" @click="$emit(\'click\', $event)">{{ label }}</button>',
        },
      },
    },
  });
}

describe("AppHeader mobile tab switcher", () => {
  it("shows open tab count and switches, closes, adds, and clears tabs from the drawer", async () => {
    const tabStore = useTabStore();
    tabStore.openInNewTab({
      key: "/accounts/SMITJ01",
      path: "/accounts/SMITJ01",
      title: "John Smith",
      icon: "pi-user",
      closable: true,
    });
    tabStore.openInNewTab({
      key: "/renewals",
      path: "/renewals",
      title: "Renewals",
      icon: "pi-calendar",
      closable: true,
    });

    wrapper = mountHeader();
    const trigger = wrapper.get('[data-testid="mobile-tab-switcher-btn"]');
    expect(trigger.text()).toBe("3");

    await trigger.trigger("click");
    const drawer = wrapper.get('[data-testid="mobile-tabs-drawer"]');
    expect(drawer.text()).toContain("Dashboard");
    expect(drawer.text()).toContain("John Smith");
    expect(drawer.text()).toContain("Renewals");

    // Switch to John Smith
    const smithRow = drawer.findAll('[role="button"]').find((el) => el.text().includes("John Smith"));
    expect(smithRow).toBeDefined();
    await smithRow!.trigger("click");
    expect(routerMock.replace).toHaveBeenCalledWith("/accounts/SMITJ01");
    expect(tabStore.activeKey).toBe("/accounts/SMITJ01");
    expect(wrapper.find('[data-testid="mobile-tabs-drawer"]').exists()).toBe(false);

    // Reopen drawer and close Renewals
    await trigger.trigger("click");
    const closeRenewals = wrapper.get('button[aria-label="Close Renewals"]');
    await closeRenewals.trigger("click");
    expect(tabStore.tabs.map((t) => t.key)).toEqual([DASHBOARD_KEY, "/accounts/SMITJ01"]);
    expect(trigger.text()).toBe("2");

    // Close All resets to Dashboard
    const closeAllBtn = wrapper
      .get('[data-testid="mobile-tabs-drawer"]')
      .findAll("button")
      .find((b) => b.text() === "Close All");
    expect(closeAllBtn).toBeDefined();
    await closeAllBtn!.trigger("click");
    expect(tabStore.tabs.map((t) => t.key)).toEqual([DASHBOARD_KEY]);
    expect(routerMock.replace).toHaveBeenCalledWith("/dashboard");
    expect(trigger.text()).toBe("1");

    // New Tab sets pendingNewTab and pushes /new-tab
    await trigger.trigger("click");
    const newTabBtn = wrapper
      .get('[data-testid="mobile-tabs-drawer"]')
      .findAll("button")
      .find((b) => b.text() === "New Tab");
    expect(newTabBtn).toBeDefined();
    await newTabBtn!.trigger("click");
    expect(tabStore.pendingNewTab).toBe(true);
    expect(routerMock.push).toHaveBeenCalledWith(
      expect.objectContaining({ path: "/new-tab" }),
    );
  });
});
