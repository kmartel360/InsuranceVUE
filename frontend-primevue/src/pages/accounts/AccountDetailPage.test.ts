import { afterEach, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, shallowMount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Button from "primevue/button";
import { defineComponent } from "vue";
import AccountDetailPage from "./AccountDetailPage.vue";
import TestAccountResetDialog from "@/components/accounts/TestAccountResetDialog.vue";
import ClientQuotesTab from "@/components/accounts/ClientQuotesTab.vue";
import ClientDocumentsTab from "@/components/accounts/ClientDocumentsTab.vue";
import ClientPoliciesTab from "@/components/accounts/ClientPoliciesTab.vue";
import AccountDetailRedesigned from "@/components/accounts/AccountDetailRedesigned.vue";
import RewriteAccountPolicies from "@/modules/policy-rewrite/components/RewriteAccountPolicies.vue";
import Tabs from "primevue/tabs";
import Tab from "primevue/tab";
import type { PolicyRewriteQuote } from "@/services/policyRewriteApi";
import type { MenuItem } from "primevue/menuitem";

const mocks = vi.hoisted(() => ({
  admin: true,
  get: vi.fn(),
  relationships: vi.fn(),
  listRewrite: vi.fn(),
  replace: vi.fn(),
  push: vi.fn(),
  toast: vi.fn(),
  close: vi.fn(),
  tabs: [
    { key: "account", path: "/accounts/123456" },
    { key: "quote", path: "/accounts/123456/policy-rewrite/auto-quotes/9" },
    { key: "other", path: "/accounts/654321" },
    { key: "list", path: "/accounts" },
  ],
}));
vi.mock("@/services/policyRewriteApi", () => ({
  policyRewriteApi: { listQuotes: mocks.listRewrite },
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
  useRouter: () => ({ replace: mocks.replace, push: mocks.push }),
}));

let wrapper: VueWrapper | undefined;
afterEach(() => {
  wrapper?.unmount();
  vi.resetAllMocks();
  vi.unstubAllGlobals();
  localStorage.clear();
});

async function open(admin = true, rewriteRecords: PolicyRewriteQuote[] = []) {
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
  mocks.listRewrite.mockResolvedValue(rewriteRecords);
  wrapper = shallowMount(AccountDetailPage, {
    global: {
      directives: { tooltip: () => {} },
      stubs: {
        PageLoadState: defineComponent({ template: "<div><slot /></div>" }),
        Menu: defineComponent({ name: "Menu", props: ["model"], template: "<div />" }),
        Card: defineComponent({ template: "<div><slot name='content' /></div>" }),
        Tabs: defineComponent({
          props: ["value"],
          emits: ["update:value"],
          template: "<div><slot /></div>",
        }),
        TabList: defineComponent({ template: "<div><slot /></div>" }),
        Tab: defineComponent({ props: ["value"], template: "<div><slot /></div>" }),
        TabPanels: defineComponent({ template: "<div><slot /></div>" }),
        TabPanel: defineComponent({ template: "<div><slot /></div>" }),
      },
    },
  });
  await flushPromises();
  return wrapper;
}

function rewriteRecord(
  id: number,
  status: "quote" | "issued",
  financialStatus: "pending" | "confirmed" = "pending",
): PolicyRewriteQuote {
  return {
    id,
    version: 1,
    status,
    coverage_type: "auto",
    client_customer_code: "123456",
    policy_number: `RW-${id}`,
    insurance_company_id: 1,
    insurance_company_name: "Test insurer",
    line_of_business_id: 2,
    line_of_business_name: "Auto",
    commission_agreement_id: 3,
    brokerage_branch_agreement_id: 4,
    user_commission_agreement_id: 5,
    brokerage_id: 6,
    branch_id: 7,
    writing_user_id: 8,
    start_date: "2026-12-01",
    expiry_date: "2027-12-01",
    premium: 0,
    statement_month: null,
    named_insureds: [],
    contract_data: { drivers: [], vehicles: [] },
    commission_basis: {
      company: { id: 3, name: "Test insurer", rate: "0.12", label: null },
      line_of_business: { id: 2, name: "Auto" },
      brokerage: { id: 6, agreement_id: 4, percentage: "10" },
      branch: { id: 7, percentage: "30" },
      agent: { id: 8, agreement_id: 5, percentage: "60", allow_chargeback: false },
      transaction_type: "NBS",
      effective_date: "2026-12-01",
    },
    notes: null,
    issued_at: status === "issued" ? "2026-11-06T15:00:00" : null,
    created_at: null,
    updated_at: null,
    transaction:
      status === "issued"
        ? {
            id,
            transaction_type: "NBS",
            status: financialStatus,
            effective_date: "2026-12-01",
            premium: 0,
            statement_month: financialStatus === "confirmed" ? "2026-11" : null,
            gross_commission: financialStatus === "confirmed" ? 0 : null,
            brokerage_amount: financialStatus === "confirmed" ? 0 : null,
            branch_amount: financialStatus === "confirmed" ? 0 : null,
            agent_amount: financialStatus === "confirmed" ? 0 : null,
          }
        : null,
  };
}
it("partitions rewrite records by issuance, not financial readiness, with matching tab counts", async () => {
  const records = [
    rewriteRecord(1, "quote"),
    rewriteRecord(2, "issued"),
    rewriteRecord(3, "issued", "confirmed"),
  ];
  const component = await open(true, records);
  expect(mocks.listRewrite).toHaveBeenCalledExactlyOnceWith("123456");
  expect(component.findComponent(ClientQuotesTab).props()).toMatchObject({
    rewriteQuotes: [records[0]],
  });
  expect(component.findComponent(RewriteAccountPolicies).props()).toMatchObject({
    policies: records.slice(1),
  });
  expect(component.findComponent(ClientPoliciesTab).exists()).toBe(false);
  const tabs = component.findAllComponents(Tab);
  expect(tabs.find((tab) => tab.props().value === "policies")!.text()).toContain("2");
  expect(tabs.find((tab) => tab.props().value === "quotes")!.text()).toContain("1");
});
it.each(["pending", "confirmed"] as const)(
  "moves a newly issued record to policies with %s financials and persists after reload",
  async (status) => {
    const component = await open(true, [rewriteRecord(1, "quote")]);
    const issued = rewriteRecord(1, "issued", status);
    mocks.listRewrite.mockResolvedValue([issued]);
    component.findComponent(ClientQuotesTab).vm.$emit("reload", "policies");
    await flushPromises();
    expect(component.findComponent(Tabs).props()).toMatchObject({ value: "policies" });
    expect(component.findComponent(ClientQuotesTab).props()).toMatchObject({ rewriteQuotes: [] });
    expect(component.findComponent(RewriteAccountPolicies).props()).toMatchObject({
      policies: [issued],
    });
    expect(mocks.listRewrite).toHaveBeenCalledTimes(2);
    component.findComponent(RewriteAccountPolicies).vm.$emit("reload");
    await flushPromises();
    expect(component.findComponent(ClientQuotesTab).props()).toMatchObject({ rewriteQuotes: [] });
    expect(component.findComponent(RewriteAccountPolicies).props()).toMatchObject({
      policies: [issued],
    });
  },
);
it("surfaces rewrite load failures in both tabs without hiding the account", async () => {
  const component = await open();
  mocks.listRewrite.mockRejectedValue({ response: { data: { message: "Rewrite unavailable." } } });
  component.findComponent(RewriteAccountPolicies).vm.$emit("reload");
  await flushPromises();
  expect(component.findComponent(ClientQuotesTab).props()).toMatchObject({
    rewriteLoadError: "Rewrite unavailable.",
  });
  expect(component.findComponent(RewriteAccountPolicies).props()).toMatchObject({
    error: "Rewrite unavailable.",
    policies: [],
  });
  expect(component.findComponent(ClientPoliciesTab).exists()).toBe(false);
});
it("hides legacy policies and quotes and excludes them from tab counts", async () => {
  const component = await open(true, [rewriteRecord(1, "quote"), rewriteRecord(2, "issued")]);
  const account = await mocks.get();
  const legacyQuote = { id: 20, issued_at: null, start_date: "2026-12-01" };
  const legacyPolicy = {
    id: 21,
    issued_at: "2026-11-06T15:00:00",
    policy_status: "active",
    start_date: "2026-12-01",
  };
  mocks.get.mockResolvedValue({ ...account, policies: [legacyQuote, legacyPolicy] });
  component.findComponent(RewriteAccountPolicies).vm.$emit("reload");
  await flushPromises();
  expect(component.findComponent(ClientQuotesTab).props()).toMatchObject({
    rewriteQuotes: [expect.objectContaining({ id: 1 })],
  });
  expect(component.findComponent(ClientQuotesTab).props()).not.toHaveProperty("quotes");
  expect(component.findComponent(ClientQuotesTab).props()).not.toHaveProperty("hideLegacy");
  expect(component.findComponent(ClientDocumentsTab).props()).not.toHaveProperty("policies");
  expect(component.text()).not.toMatch(/enroll|opt.in|legacy/i);
  expect(component.findComponent(ClientPoliciesTab).exists()).toBe(false);
  const tabs = component.findAllComponents(Tab);
  expect(tabs.find((tab) => tab.props().value === "policies")!.text()).toContain("1");
  expect(tabs.find((tab) => tab.props().value === "quotes")!.text()).toContain("1");
});

it("opens rewrite quote choices from New Policy instead of the legacy creation dialog", async () => {
  const component = await open();
  const menu = component.findComponent({ name: "Menu" }).props() as { model: MenuItem[] };
  const action = menu.model
    .find((group) => group.label === "Policies")
    ?.items?.find((item) => item.label === "New Policy");
  expect(action?.command).toBeDefined();
  action!.command!({ originalEvent: new Event("click"), item: action! });
  await flushPromises();
  expect(component.findComponent(Tabs).props()).toMatchObject({ value: "quotes" });
  expect(component.findComponent(ClientQuotesTab).props()).not.toHaveProperty("hideLegacy");
  expect(component.findComponent(ClientPoliciesTab).exists()).toBe(false);
});

it("uses current rewrite terms rather than legacy copies in the deactivation warning", async () => {
  const component = await open(true, [
    { ...rewriteRecord(1, "issued"), in_force: true, term_state: "in_force" },
    { ...rewriteRecord(2, "issued"), in_force: false, term_state: "cancelled" },
    { ...rewriteRecord(3, "issued"), in_force: false, term_state: "expired" },
    { ...rewriteRecord(4, "issued"), in_force: false, term_state: "future" },
  ]);
  const account = await mocks.get();
  mocks.get.mockResolvedValue({
    ...account,
    policies: [{ issued_at: "2026-01-01", policy_status: "active" }],
  });
  component.findComponent(RewriteAccountPolicies).vm.$emit("reload");
  await flushPromises();
  const vm = component.vm as typeof component.vm & { activePolicyCount: number };
  expect(vm.activePolicyCount).toBe(2);
});
it("does not replace a newer issued-policy refresh with an older quote response", async () => {
  const component = await open(true, [rewriteRecord(1, "quote")]);
  let resolveOlder!: (value: PolicyRewriteQuote[]) => void;
  const older = new Promise<PolicyRewriteQuote[]>((resolve) => {
    resolveOlder = resolve;
  });
  mocks.listRewrite.mockReturnValueOnce(older).mockResolvedValueOnce([rewriteRecord(1, "issued")]);
  component.findComponent(RewriteAccountPolicies).vm.$emit("reload");
  component.findComponent(ClientQuotesTab).vm.$emit("reload", "policies");
  await flushPromises();
  resolveOlder([rewriteRecord(1, "quote")]);
  await flushPromises();
  expect(component.findComponent(ClientQuotesTab).props()).toMatchObject({ rewriteQuotes: [] });
  expect(component.findComponent(RewriteAccountPolicies).props()).toMatchObject({
    policies: [expect.objectContaining({ id: 1, status: "issued" })],
  });
});
it("loads all rewrite lines so Home quotes and policies reach their account surfaces", async () => {
  const homeQuote = {
    ...rewriteRecord(4, "quote"),
    coverage_type: "home",
    line_of_business_name: "Home",
  };
  const homePolicy = {
    ...rewriteRecord(5, "issued"),
    coverage_type: "home",
    line_of_business_name: "Home",
  };
  const component = await open(true, [homeQuote, homePolicy]);
  expect(mocks.listRewrite).toHaveBeenCalledWith("123456");
  expect(component.findComponent(ClientQuotesTab).props()).toMatchObject({
    rewriteQuotes: [homeQuote],
  });
  expect(component.findComponent(RewriteAccountPolicies).props()).toMatchObject({
    policies: [homePolicy],
  });
});
it("offers an explicit retry without financial indicators on the policy row", async () => {
  vi.stubGlobal("matchMedia", () => ({
    matches: false,
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  }));
  const policy = { ...rewriteRecord(2, "issued"), transaction: null };
  wrapper = mount(RewriteAccountPolicies, {
    props: { policies: [policy], customerCode: "123456", loading: false, error: "" },
    global: { plugins: [PrimeVue] },
  });
  expect(wrapper.text()).not.toContain("Transaction missing");
  await wrapper.setProps({ policies: [], error: "Rewrite unavailable." });
  expect(wrapper.text()).toContain("Rewrite unavailable.");
  expect(wrapper.text()).toContain("Rewrite policies could not be loaded.");
  await wrapper.findComponent(Button).trigger("click");
  expect(wrapper.emitted("reload")).toEqual([[]]);
});
it("keeps financial readiness off policy rows with rewrite-only action links", async () => {
  vi.stubGlobal("matchMedia", () => ({
    matches: false,
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  }));
  const pending = rewriteRecord(2, "issued");
  const finalized = rewriteRecord(3, "issued", "confirmed");
  wrapper = mount(RewriteAccountPolicies, {
    props: { policies: [pending, finalized], customerCode: "123456", loading: false, error: "" },
    global: { plugins: [PrimeVue] },
  });
  expect(wrapper.text()).toContain("RW-2");
  expect(wrapper.text()).toContain("RW-3");
  expect(wrapper.text()).not.toContain("Pending");
  expect(wrapper.text()).not.toContain("Finalized");
  expect(wrapper.text()).toContain("$0.00");
  expect(wrapper.text()).not.toContain("Cancel policy");
  expect(wrapper.text()).not.toContain("Renew");
  expect(wrapper.findAllComponents(Button)).toHaveLength(8);
  await wrapper.find('button[aria-label="View issued rewrite policy"]').trigger("click");
  expect(mocks.push).toHaveBeenCalledWith({
    name: "policy-rewrite-auto-detail",
    params: { customerCode: "123456", quoteId: 2 },
  });
  await wrapper.find('button[aria-label="Policy Change"]').trigger("click");
  expect(mocks.push).toHaveBeenLastCalledWith({
    name: "policy-rewrite-auto-changes",
    params: { customerCode: "123456", quoteId: 2 },
    query: { action: "new" },
  });
});
it("retains incomplete aggregate premium without a policy-row financial badge", () => {
  vi.stubGlobal("matchMedia", () => ({
    matches: false,
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  }));
  const policy = {
    ...rewriteRecord(2, "issued", "confirmed"),
    financial_summary: {
      premium_complete: false,
      net_term_premium: null,
      pending_transactions: 2,
    },
  };
  wrapper = mount(RewriteAccountPolicies, {
    props: { policies: [policy], customerCode: "123456", loading: false, error: "" },
    global: { plugins: [PrimeVue] },
  });
  expect(wrapper.text()).toContain("Incomplete — premium pending");
  expect(wrapper.text()).not.toContain("Pending (2)");
  expect(wrapper.text()).not.toContain("Finalized");
});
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
    expect(mocks.replace).toHaveBeenCalledWith(pending ? "/admin" : "/dashboard");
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

it("switches between Classic and New layouts via the A/B toggle and persists the choice", async () => {
  const records = [rewriteRecord(1, "quote"), rewriteRecord(2, "issued", "confirmed")];
  const component = await open(true, records);

  // Defaults to Classic
  expect(component.findComponent(AccountDetailRedesigned).exists()).toBe(false);
  expect(component.findComponent(RewriteAccountPolicies).exists()).toBe(true);

  const switcher = component.find('[data-testid="account-detail-layout-switcher"]');
  expect(switcher.exists()).toBe(true);
  const buttons = switcher.findAll("button");
  const classicBtn = buttons.find((b) => b.text().includes("Classic"))!;
  const newBtn = buttons.find((b) => b.text().includes("New"))!;

  expect(classicBtn.attributes("aria-pressed")).toBe("true");
  expect(newBtn.attributes("aria-pressed")).toBe("false");

  // Toggle to New
  await newBtn.trigger("click");
  await flushPromises();

  expect(localStorage.getItem("icm_account_detail_layout")).toBe("new");
  expect(newBtn.attributes("aria-pressed")).toBe("true");
  expect(component.findComponent(AccountDetailRedesigned).exists()).toBe(true);
  expect(component.findComponent(AccountDetailRedesigned).props()).toMatchObject({
    customerCode: "123456",
    issuedRewritePolicies: [records[1]],
    unissuedRewriteQuotes: [records[0]],
  });

  // Toggle back to Classic
  await classicBtn.trigger("click");
  await flushPromises();

  expect(localStorage.getItem("icm_account_detail_layout")).toBe("classic");
  expect(component.findComponent(AccountDetailRedesigned).exists()).toBe(false);
  expect(component.findComponent(RewriteAccountPolicies).exists()).toBe(true);
});

it("restores the persisted New layout from localStorage on load", async () => {
  localStorage.setItem("icm_account_detail_layout", "new");
  const component = await open(true, [rewriteRecord(2, "issued", "confirmed")]);
  expect(component.findComponent(AccountDetailRedesigned).exists()).toBe(true);
  expect(component.findComponent(RewriteAccountPolicies).exists()).toBe(false);
});
