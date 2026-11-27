import { afterEach, expect, it, vi } from "vite-plus/test";
import { flushPromises, shallowMount, type VueWrapper } from "@vue/test-utils";
import { defineComponent } from "vue";
import AccountDetailPage from "./AccountDetailPage.vue";
import TestAccountResetDialog from "@/components/accounts/TestAccountResetDialog.vue";
import AccountDetailRedesigned from "@/components/accounts/AccountDetailRedesigned.vue";
import AccountDetailDossierSquare from "@/components/accounts/AccountDetailDossierSquare.vue";
import AccountDetailWorkbench from "@/components/accounts/AccountDetailWorkbench.vue";
import AccountDetailClassicV2 from "@/components/accounts/AccountDetailClassicV2.vue";
import type { PolicyRewriteQuote } from "@/services/policyRewriteApi";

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
vi.mock("@/services/accountsApi", () => ({
  accountsApi: { get: mocks.get },
}));
vi.mock("@/services/membersApi", () => ({
  membersApi: { listRelationshipTypes: mocks.relationships },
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
it("renders the redesigned account layout directly without the deprecated Classic/New switcher", async () => {
  const records = [
    rewriteRecord(1, "quote"),
    rewriteRecord(2, "issued"),
    rewriteRecord(3, "issued", "confirmed"),
  ];
  const component = await open(true, records);
  expect(mocks.listRewrite).toHaveBeenCalledExactlyOnceWith("123456");
  expect(component.find('[data-testid="account-detail-layout-switcher"]').exists()).toBe(false);
  const redesigned = component.findComponent(AccountDetailRedesigned);
  expect(redesigned.exists()).toBe(true);
  expect(redesigned.props()).toMatchObject({
    customerCode: "123456",
    unissuedRewriteQuotes: [records[0]],
    issuedRewritePolicies: records.slice(1),
  });
  expect(component.findComponent({ name: "ClientPoliciesTab" }).exists()).toBe(false);
});

it("toggles across Layout A, B, C (3-Zone Workbench), and D (Classic v2.0) and persists selection", async () => {
  const records = [rewriteRecord(2, "issued", "confirmed")];
  const component = await open(true, records);

  const switcher = component.find('[data-testid="account-detail-ab-switcher"]');
  expect(switcher.exists()).toBe(true);
  expect(component.findComponent(AccountDetailRedesigned).exists()).toBe(true);
  expect(component.findComponent(AccountDetailDossierSquare).exists()).toBe(false);
  expect(component.findComponent(AccountDetailWorkbench).exists()).toBe(false);
  expect(component.findComponent(AccountDetailClassicV2).exists()).toBe(false);

  const btnB = switcher.findAll("button").find((b) => b.text().includes("Square Dossier"))!;
  await btnB.trigger("click");
  await flushPromises();

  expect(localStorage.getItem("account_detail_ab_layout")).toBe("b");
  expect(component.findComponent(AccountDetailDossierSquare).exists()).toBe(true);
  expect(component.findComponent(AccountDetailDossierSquare).props()).toMatchObject({
    customerCode: "123456",
    issuedRewritePolicies: records,
  });

  const btnC = switcher.findAll("button").find((b) => b.text().includes("3-Zone Workbench"))!;
  await btnC.trigger("click");
  await flushPromises();

  expect(localStorage.getItem("account_detail_ab_layout")).toBe("c");
  const workbench = component.findComponent(AccountDetailWorkbench);
  expect(workbench.exists()).toBe(true);
  expect(workbench.props()).toMatchObject({
    customerCode: "123456",
    issuedRewritePolicies: records,
  });

  // Switching away from Workbench while on "household" normalizes activeTab back to "policies"
  workbench.vm.$emit("update:activeTab", "household");
  await flushPromises();

  const btnD = switcher.findAll("button").find((b) => b.text().includes("Classic v2.0"))!;
  await btnD.trigger("click");
  await flushPromises();

  expect(localStorage.getItem("account_detail_ab_layout")).toBe("d");
  const classicV2 = component.findComponent(AccountDetailClassicV2);
  expect(classicV2.exists()).toBe(true);
  expect(classicV2.props()).toMatchObject({
    customerCode: "123456",
    activeTab: "policies",
    issuedRewritePolicies: records,
  });
});

it.each(["pending", "confirmed"] as const)(
  "moves a newly issued record to policies with %s financials and persists after reload",
  async (status) => {
    const component = await open(true, [rewriteRecord(1, "quote")]);
    const issued = rewriteRecord(1, "issued", status);
    mocks.listRewrite.mockResolvedValue([issued]);
    component.findComponent(AccountDetailRedesigned).vm.$emit("quotes-reload", "policies");
    await flushPromises();
    expect(component.findComponent(AccountDetailRedesigned).props()).toMatchObject({
      activeTab: "policies",
      unissuedRewriteQuotes: [],
      issuedRewritePolicies: [issued],
    });
    expect(mocks.listRewrite).toHaveBeenCalledTimes(2);
    component.findComponent(AccountDetailRedesigned).vm.$emit("reload");
    await flushPromises();
    expect(component.findComponent(AccountDetailRedesigned).props()).toMatchObject({
      unissuedRewriteQuotes: [],
      issuedRewritePolicies: [issued],
    });
  },
);

it("surfaces rewrite load failures to the account layout without hiding the account", async () => {
  const component = await open();
  mocks.listRewrite.mockRejectedValue({ response: { data: { message: "Rewrite unavailable." } } });
  component.findComponent(AccountDetailRedesigned).vm.$emit("reload");
  await flushPromises();
  expect(component.findComponent(AccountDetailRedesigned).props()).toMatchObject({
    rewriteLoadError: "Rewrite unavailable.",
    issuedRewritePolicies: [],
    unissuedRewriteQuotes: [],
  });
  expect(component.findComponent({ name: "ClientPoliciesTab" }).exists()).toBe(false);
});

it("hides legacy policies and quotes and excludes them from passed rewrite collections", async () => {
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
  component.findComponent(AccountDetailRedesigned).vm.$emit("reload");
  await flushPromises();
  expect(component.findComponent(AccountDetailRedesigned).props()).toMatchObject({
    unissuedRewriteQuotes: [expect.objectContaining({ id: 1 })],
    issuedRewritePolicies: [expect.objectContaining({ id: 2 })],
  });
  expect(component.text()).not.toMatch(/enroll|opt.in|legacy/i);
  expect(component.findComponent({ name: "ClientPoliciesTab" }).exists()).toBe(false);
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
  component.findComponent(AccountDetailRedesigned).vm.$emit("reload");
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
  component.findComponent(AccountDetailRedesigned).vm.$emit("reload");
  component.findComponent(AccountDetailRedesigned).vm.$emit("quotes-reload", "policies");
  await flushPromises();
  resolveOlder([rewriteRecord(1, "quote")]);
  await flushPromises();
  expect(component.findComponent(AccountDetailRedesigned).props()).toMatchObject({
    unissuedRewriteQuotes: [],
    issuedRewritePolicies: [expect.objectContaining({ id: 1, status: "issued" })],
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
  expect(component.findComponent(AccountDetailRedesigned).props()).toMatchObject({
    unissuedRewriteQuotes: [homeQuote],
    issuedRewritePolicies: [homePolicy],
  });
});

it("mounts TestAccountResetDialog only for administrators and omits reset from overflow actions", async () => {
  const nonAdmin = await open(false);
  expect(nonAdmin.findComponent(TestAccountResetDialog).exists()).toBe(false);
  nonAdmin.unmount();

  const adminView = await open(true);
  expect(adminView.findComponent(TestAccountResetDialog).exists()).toBe(true);
  const overflowItems = (
    adminView.findComponent(AccountDetailRedesigned).props() as {
      overflowActionItems?: { items?: { label: string }[] }[];
    }
  ).overflowActionItems ?? [];
  expect(
    overflowItems
      .flatMap((group) => group.items ?? [])
      .some((item) => item.label === "Reset test account"),
  ).toBe(false);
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
