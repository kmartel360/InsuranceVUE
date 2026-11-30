import { afterEach, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import { defineComponent } from "vue";
import PrimeVue from "primevue/config";
import type { MenuItem } from "primevue/menuitem";
import RewriteAccountPoliciesCards from "./RewriteAccountPoliciesCards.vue";
import type { PolicyRewriteLineQuote } from "@/services/policyRewriteApi";

const mocks = vi.hoisted(() => ({
  push: vi.fn(),
  listChanges: vi.fn(),
  listAutoCancellations: vi.fn(),
  getQuote: vi.fn(),
}));

vi.mock("vue-router", () => ({
  useRouter: () => ({ push: mocks.push }),
}));
vi.mock("@/stores/tabs", () => ({
  useTabStore: () => ({ pendingNewTab: false }),
}));
vi.mock("@/stores/auth", () => ({
  useAuthStore: () => ({
    user: { id: 8 },
    canManageOwned: () => true,
    hasPermission: () => true,
  }),
}));
vi.mock("@/services/policyRewriteApi", () => ({
  policyRewriteApi: {
    listChanges: mocks.listChanges,
    listAutoCancellations: mocks.listAutoCancellations,
    getQuote: mocks.getQuote,
  },
}));

let wrapper: VueWrapper | undefined;

afterEach(() => {
  wrapper?.unmount();
  vi.resetAllMocks();
});

function makePolicy(
  id: number,
  overrides: Partial<PolicyRewriteLineQuote> = {},
): PolicyRewriteLineQuote {
  return {
    id,
    version: 1,
    status: "issued",
    recorded_status: "issued",
    term_state: "in_force",
    in_force: true,
    coverage_type: "auto",
    contract_type: "auto",
    client_customer_code: "482910",
    policy_number: `AVV-${id}`,
    insurance_company_id: 1,
    insurance_company_name: "Aviva Canada",
    line_of_business_id: 2,
    line_of_business_name: "Personal Auto",
    commission_agreement_id: 3,
    brokerage_branch_agreement_id: 4,
    user_commission_agreement_id: 5,
    brokerage_id: 6,
    branch_id: 7,
    writing_user_id: 8,
    start_date: "2026-01-01",
    expiry_date: "2027-01-01",
    premium: 2400,
    statement_month: "2026-01",
    named_insureds: [],
    contract_data: {},
    commission_basis: {
      company: { id: 3, name: "Aviva Canada", rate: "0.125", label: null },
      line_of_business: { id: 2, name: "Personal Auto" },
      brokerage: { id: 6, agreement_id: 4, percentage: "10" },
      branch: { id: 7, percentage: "30" },
      agent: { id: 8, agreement_id: 5, percentage: "60", allow_chargeback: false },
      transaction_type: "NBS",
      effective_date: "2026-01-01",
    },
    notes: null,
    issued_at: "2026-01-01T10:00:00Z",
    created_at: null,
    updated_at: null,
    transaction: {
      id,
      transaction_type: "NBS",
      status: "confirmed",
      effective_date: "2026-01-01",
      premium: 2400,
      statement_month: "2026-01",
      gross_commission: 300,
      brokerage_amount: 30,
      branch_amount: 90,
      agent_amount: 180,
    },
    financial_summary: {
      premium_complete: true,
      net_term_premium: 2400,
      pending_transactions: 0,
    },
    ...overrides,
  };
}

it("hides warning badges and disallowed actions on historical stub cards while keeping Transactions inspectable", async () => {
  const activePolicy = makePolicy(101);
  const stubPolicy = makePolicy(202, {
    policy_number: "AVV-STUB",
    is_historical_stub: true,
    opening_premium_unrecorded: true,
    assets_unrecorded: true,
    term_state: "expired",
    in_force: false,
    opening_type: "RWL",
    start_date: "2024-06-01",
    expiry_date: "2025-01-01",
    premium: 0,
    financial_summary: {
      premium_complete: false,
      net_term_premium: null,
      pending_transactions: 1,
    },
  });

  wrapper = mount(RewriteAccountPoliciesCards, {
    props: {
      policies: [activePolicy, stubPolicy],
      customerCode: "482910",
      accountOwnerId: 8,
      loading: false,
      error: "",
    },
    global: {
      plugins: [PrimeVue],
      stubs: {
        RewriteDocumentActions: {
          template: '<button data-testid="doc-actions">Docs</button>',
        },
        RewritePolicyActionDialog: true,
        RewritePolicyServicing: true,
        ShortRateCalculatorDialog: true,
      },
    },
  });

  // Active filter excludes historical stub
  expect(wrapper.text()).toContain("Active (1)");
  expect(wrapper.text()).toContain("All Terms (2)");
  expect(wrapper.text()).not.toContain("AVV-STUB");

  // Switch to All Terms to view the historical stub
  const allTermsBtn = wrapper.findAll("button").find((b) => b.text().includes("All Terms"))!;
  await allTermsBtn.trigger("click");
  await flushPromises();

  expect(wrapper.text()).toContain("AVV-STUB");
  expect(wrapper.text()).toContain("Historical stub");
  expect(wrapper.text()).toContain("Prior-term stub");
  expect(wrapper.text()).not.toContain("Premium unrecorded");
  expect(wrapper.text()).not.toContain("Financials pending");

  // Active card gets Coverage / Change / Docs / More actions; stub card only gets Transactions
  const buttons = wrapper.findAll("button").map((b) => b.text().trim());
  expect(buttons.filter((t) => t === "Coverage")).toHaveLength(1);
  expect(buttons.filter((t) => t === "Change")).toHaveLength(1);
  expect(buttons.filter((t) => t === "Transactions")).toHaveLength(1);
  expect(wrapper.findAll('[data-testid="doc-actions"]')).toHaveLength(1);
  expect(wrapper.findAll('button[aria-label="More actions"]')).toHaveLength(1);
});

it("opens ShortRateCalculatorDialog pre-filled with the selected policy from the 3-dot menu", async () => {
  const activePolicy = makePolicy(303, {
    policy_number: "AVV-303",
    insurance_company_id: 12,
    line_of_business_id: 4,
    start_date: "2026-03-01",
    expiry_date: "2027-03-01",
    premium: 1850,
  });

  const MenuStub = defineComponent({
    name: "Menu",
    props: ["model"],
    setup(_props, { expose }) {
      expose({ show: vi.fn(), hide: vi.fn() });
      return {};
    },
    template: "<div />",
  });

  const ShortRateStub = defineComponent({
    name: "ShortRateCalculatorDialog",
    props: ["modelValue", "initialPolicy"],
    emits: ["update:modelValue", "hide"],
    template: "<div data-testid='short-rate-stub' />",
  });

  wrapper = mount(RewriteAccountPoliciesCards, {
    props: {
      policies: [activePolicy],
      customerCode: "482910",
      accountOwnerId: 8,
      loading: false,
      error: "",
    },
    global: {
      plugins: [PrimeVue],
      stubs: {
        Menu: MenuStub,
        RewriteDocumentActions: true,
        RewritePolicyActionDialog: true,
        RewritePolicyServicing: true,
        ShortRateCalculatorDialog: ShortRateStub,
      },
    },
  });

  await wrapper.find('button[aria-label="More actions"]').trigger("click");
  await flushPromises();

  const items = wrapper.findComponent(MenuStub).props("model") as MenuItem[];
  const shortRateItem = items.find((item) => item.label === "Calculate Short Rate");
  expect(shortRateItem).toBeDefined();

  shortRateItem?.command?.({ originalEvent: new Event("click"), item: shortRateItem });
  await flushPromises();

  const dialog = wrapper.findComponent(ShortRateStub);
  expect(dialog.props("modelValue")).toBe(true);
  expect(dialog.props("initialPolicy")).toMatchObject({
    id: 303,
    policy_number: "AVV-303",
    insurance_company_id: 12,
    line_of_business_id: 4,
    start_date: "2026-03-01",
    expiry_date: "2027-03-01",
  });
});

it("sorts renewed policies with the newest expiry and effective dates to the top of the list", () => {
  const homeCurrent = makePolicy(11, {
    policy_number: "P96166388HAB-OLD",
    start_date: "2025-12-14",
    expiry_date: "2026-12-14",
  });
  const homeRenewal = makePolicy(12, {
    policy_number: "P96166388HAB-NEW",
    start_date: "2026-12-14",
    expiry_date: "2027-12-14",
  });
  const autoCurrent = makePolicy(21, {
    policy_number: "A96165233PLA-OLD",
    start_date: "2025-12-14",
    expiry_date: "2026-12-14",
  });
  const autoRenewal = makePolicy(22, {
    policy_number: "A96165233PLA-NEW",
    start_date: "2026-12-14",
    expiry_date: "2027-12-14",
  });

  wrapper = mount(RewriteAccountPoliciesCards, {
    props: {
      policies: [homeRenewal, homeCurrent, autoRenewal, autoCurrent],
      customerCode: "482910",
      accountOwnerId: 8,
      loading: false,
      error: "",
    },
    global: {
      plugins: [PrimeVue],
      stubs: {
        RewriteDocumentActions: true,
        RewritePolicyActionDialog: true,
        RewritePolicyServicing: true,
        ShortRateCalculatorDialog: true,
      },
    },
  });

  const text = wrapper.text();
  const autoNewIdx = text.indexOf("A96165233PLA-NEW");
  const homeNewIdx = text.indexOf("P96166388HAB-NEW");
  const autoOldIdx = text.indexOf("A96165233PLA-OLD");
  const homeOldIdx = text.indexOf("P96166388HAB-OLD");

  // Both 2026-2027 renewals appear before both 2025-2026 policies
  expect(autoNewIdx).toBeGreaterThan(-1);
  expect(homeNewIdx).toBeGreaterThan(-1);
  expect(autoNewIdx).toBeLessThan(autoOldIdx);
  expect(homeNewIdx).toBeLessThan(autoOldIdx);
  expect(homeNewIdx).toBeLessThan(homeOldIdx);
});

it("copies the policy number to the clipboard without navigating or expanding the row", async () => {
  const writeText = vi.fn().mockResolvedValue(undefined);
  Object.defineProperty(navigator, "clipboard", {
    value: { writeText },
    configurable: true,
  });

  const policy = makePolicy(404, { policy_number: "P96166388HAB" });
  wrapper = mount(RewriteAccountPoliciesCards, {
    props: {
      policies: [policy],
      customerCode: "482910",
      accountOwnerId: 8,
      loading: false,
      error: "",
    },
    global: {
      plugins: [PrimeVue],
      stubs: {
        RewriteDocumentActions: true,
        RewritePolicyActionDialog: true,
        RewritePolicyServicing: true,
        ShortRateCalculatorDialog: true,
      },
    },
  });

  const copyBtn = wrapper.find('button[aria-label="Copy policy number P96166388HAB"]');
  expect(copyBtn.exists()).toBe(true);
  await copyBtn.trigger("click");
  await flushPromises();

  expect(writeText).toHaveBeenCalledWith("P96166388HAB");
  expect(mocks.push).not.toHaveBeenCalled();
  expect(mocks.listChanges).not.toHaveBeenCalled();
});
