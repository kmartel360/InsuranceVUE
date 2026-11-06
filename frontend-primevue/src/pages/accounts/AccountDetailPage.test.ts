import { afterEach, expect, it, vi } from "vite-plus/test";
import { flushPromises, shallowMount, type VueWrapper } from "@vue/test-utils";
import { defineComponent } from "vue";
import AccountDetailPage from "./AccountDetailPage.vue";
import TestAccountResetDialog from "@/components/accounts/TestAccountResetDialog.vue";

const mocks = vi.hoisted(() => ({
  admin: true,
  get: vi.fn(),
  relationships: vi.fn(),
  replace: vi.fn(),
  toast: vi.fn(),
  close: vi.fn(),
  tabs: [
    { key: "account", path: "/accounts/123456" },
    { key: "quote", path: "/accounts/123456/policy-rewrite/auto-quotes/9" },
    { key: "other", path: "/accounts/654321" },
    { key: "list", path: "/accounts" },
  ],
}));
vi.mock("@/services/clientsApi", () => ({
  clientsApi: { get: mocks.get, listRelationshipTypes: mocks.relationships },
}));
vi.mock("@/stores/auth", () => ({
  useAuthStore: () => ({ isAdmin: mocks.admin, user: { roles: [] } }),
}));
vi.mock("@/stores/tabs", () => ({ useTabStore: () => ({ tabs: mocks.tabs, close: mocks.close }) }));
vi.mock("@/composables/usePageTab", () => ({ usePageTab: () => ({ setTabTitle: vi.fn() }) }));
vi.mock("primevue/usetoast", () => ({ useToast: () => ({ add: mocks.toast }) }));
vi.mock("vue-router", () => ({
  useRoute: () => ({ name: "account-detail", params: { id: "123456" }, query: {} }),
  useRouter: () => ({ replace: mocks.replace }),
}));

let wrapper: VueWrapper | undefined;
afterEach(() => {
  wrapper?.unmount();
  vi.resetAllMocks();
  localStorage.clear();
});

async function open(admin = true) {
  mocks.admin = admin;
  mocks.get.mockResolvedValue({
    customer_code: "123456",
    name: "Fake household",
    customer_type: "personal",
    active: true,
    is_prospect: true,
    version: 3,
    phones: [],
    emails: [],
    policies: [],
  });
  mocks.relationships.mockResolvedValue([]);
  wrapper = shallowMount(AccountDetailPage, {
    global: {
      directives: { tooltip: () => {} },
      stubs: {
        PageLoadState: defineComponent({ template: "<div><slot /></div>" }),
        Menu: defineComponent({ name: "Menu", props: ["model"], template: "<div />" }),
      },
    },
  });
  await flushPromises();
  return wrapper;
}

it("offers the full test reset only to administrators", async () => {
  const component = await open(false);
  expect(component.findComponent(TestAccountResetDialog).exists()).toBe(false);
  const menu = component.findComponent({ name: "Menu" });
  const groups = menu.props("model") as { items?: { label: string }[] }[];
  expect(
    groups
      .flatMap((group) => group.items ?? [])
      .some((item) => item.label === "Reset test account"),
  ).toBe(false);
});

it("opens the admin reset action and updates designation/version without unmounting the preview", async () => {
  const component = await open();
  const groups = component.findComponent({ name: "Menu" }).props("model") as {
    items?: { label: string; command: () => void }[];
  }[];
  groups
    .flatMap((group) => group.items ?? [])
    .find((item) => item.label === "Reset test account")!
    .command();
  await flushPromises();
  const dialog = component.findComponent(TestAccountResetDialog);
  expect(dialog.props()).toMatchObject({ modelValue: true });
  dialog.vm.$emit("marked", { is_test_data: true, version: 4 });
  await flushPromises();
  expect(mocks.get).toHaveBeenCalledTimes(1);
  expect(component.findComponent(TestAccountResetDialog).props()).toMatchObject({
    modelValue: true,
  });
});

it.each([false, true])(
  "closes only deleted-account tabs, clears its recent entry and navigates to cleanup recovery (pending=%s)",
  async (pending) => {
    localStorage.setItem(
      "icm_recent_clients",
      JSON.stringify([
        { customer_code: "123456", name: "Fake" },
        { customer_code: "654321", name: "Keep" },
      ]),
    );
    const component = await open();
    component
      .findComponent(TestAccountResetDialog)
      .vm.$emit("reset", { reset_id: "receipt", cleanup_pending: pending });
    await flushPromises();
    expect(mocks.close.mock.calls).toEqual([["account"], ["quote"]]);
    expect(JSON.parse(localStorage.getItem("icm_recent_clients")!)).toEqual([
      { customer_code: "654321", name: "Keep" },
    ]);
    expect(mocks.replace).toHaveBeenCalledWith("/accounts");
    expect(mocks.toast).toHaveBeenCalledWith(
      expect.objectContaining({
        severity: pending ? "warn" : "success",
        summary: pending
          ? "Account deleted; file cleanup pending"
          : "Test account permanently deleted",
      }),
    );
  },
);
