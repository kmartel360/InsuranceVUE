import { afterEach, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import { defineComponent } from "vue";
import AccountDetailDossierSquare from "./AccountDetailDossierSquare.vue";
import type { Client } from "@/services/clientsApi";
import type { PolicyRewriteLineQuote } from "@/services/policyRewriteApi";

const mocks = vi.hoisted(() => ({
  listActivities: vi.fn(),
  updateClient: vi.fn(),
  updateMember: vi.fn(),
  listMembers: vi.fn(),
  byClientGc: vi.fn(),
  toast: vi.fn(),
  push: vi.fn(),
}));

vi.mock("@/services/activitiesApi", () => ({
  activitiesApi: { list: mocks.listActivities },
}));
vi.mock("@/services/clientsApi", () => ({
  clientsApi: { update: mocks.updateClient },
  membersApi: {
    listForAccount: mocks.listMembers,
    update: mocks.updateMember,
  },
}));
vi.mock("@/services/membersApi", () => ({
  membersApi: {
    listForAccount: mocks.listMembers,
    update: mocks.updateMember,
  },
}));
vi.mock("@/services/googleContactsApi", () => ({
  googleContactsApi: { byClient: mocks.byClientGc },
}));
vi.mock("@/stores/tabs", () => ({
  useTabStore: () => ({ pendingNewTab: false }),
}));
vi.mock("@/stores/auth", () => ({
  useAuthStore: () => ({
    isAdmin: true,
    hasPermission: () => true,
  }),
}));
vi.mock("primevue/usetoast", () => ({
  useToast: () => ({ add: mocks.toast }),
}));
vi.mock("primevue/useconfirm", () => ({
  useConfirm: () => ({ require: vi.fn() }),
}));
vi.mock("vue-router", () => ({
  useRoute: () => ({ fullPath: "/accounts/482910" }),
  useRouter: () => ({ push: mocks.push }),
}));

let wrapper: VueWrapper | undefined;

afterEach(() => {
  wrapper?.unmount();
  vi.resetAllMocks();
  vi.unstubAllGlobals();
});

function makeClient(overrides: Partial<Client> = {}): Client {
  return {
    customer_code: "482910",
    customer_type: "personal",
    name: "Martin & Claire Tremblay",
    contact: null,
    phones: [{ type: "primary", number: "(613) 555-0194", is_primary: true }],
    emails: [{ type: "primary", email: "martin@example.ca", is_primary: true }],
    primary_phone: "(613) 555-0194",
    primary_email: "martin@example.ca",
    address1: "412 Meadowbrook Cres",
    address2: null,
    city: "Ottawa",
    province: "ON",
    postal_code: "K2G 4R1",
    notes: "Prefers email for renewal packages.",
    active: true,
    brokerage_id: 1,
    branch_id: 1,
    writing_user_id: 1,
    is_prospect: false,
    lifecycle_status: "client",
    source: null,
    prospect_stage: null,
    do_not_solicit: false,
    follow_up_date: null,
    estimated_annual_premium: null,
    created_at: "2019-05-01T10:00:00Z",
    updated_at: "2026-11-01T10:00:00Z",
    version: 5,
    policy_rewrite_global_enabled: true,
    total_premium: 4780,
    total_premium_formatted: "$4,780.00",
    total_commission: 685.5,
    total_commission_formatted: "$685.50",
    ...overrides,
  };
}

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
    start_date: "2026-11-01",
    expiry_date: "2027-11-01",
    premium: 2480,
    statement_month: "2026-11",
    named_insureds: [],
    contract_data: {},
    commission_basis: {
      company: { id: 3, name: "Aviva Canada", rate: "0.125", label: null },
      line_of_business: { id: 2, name: "Personal Auto" },
      brokerage: { id: 6, agreement_id: 4, percentage: "10" },
      branch: { id: 7, percentage: "30" },
      agent: { id: 8, agreement_id: 5, percentage: "60", allow_chargeback: false },
      transaction_type: "NBS",
      effective_date: "2026-11-01",
    },
    notes: null,
    issued_at: "2026-11-01T10:00:00Z",
    created_at: null,
    updated_at: null,
    transaction: {
      id,
      transaction_type: "NBS",
      status: "confirmed",
      effective_date: "2026-11-01",
      premium: 2480,
      statement_month: "2026-11",
      gross_commission: 310,
      brokerage_amount: 31,
      branch_amount: 93,
      agent_amount: 186,
    },
    financial_summary: {
      premium_complete: true,
      net_term_premium: 2480,
      pending_transactions: 0,
    },
    ...overrides,
  };
}

function mountSquare(
  policies: PolicyRewriteLineQuote[] = [makePolicy(101)],
  clientOverrides: Partial<Client> = {},
) {
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  );
  mocks.listActivities.mockResolvedValue({
    data: [],
    total: 0,
    page: 1,
    per_page: 25,
    pages: 0,
  });
  mocks.listMembers.mockResolvedValue([]);
  mocks.byClientGc.mockResolvedValue({ data: { data: [] } });

  wrapper = mount(AccountDetailDossierSquare, {
    props: {
      client: makeClient(clientOverrides),
      customerCode: "482910",
      issuedRewritePolicies: policies,
      unissuedRewriteQuotes: [],
      rewriteLoading: false,
      rewriteLoadError: "",
      activeTab: "policies",
      supportingDataWarning: null,
      overflowActionItems: [],
      addressStreet: "412 Meadowbrook Cres",
      clientAddress: null,
      clientNotes: "Prefers email for renewal packages.",
    },
    global: {
      plugins: [PrimeVue],
      directives: { tooltip: () => {} },
      stubs: {
        RewriteAccountPoliciesCards: defineComponent({ template: "<div data-stub='policies' />" }),
        ClientQuotesTab: defineComponent({ template: "<div data-stub='quotes' />" }),
        ClientActivitiesTab: defineComponent({ template: "<div data-stub='activities' />" }),
        ClientDocumentsTab: defineComponent({ template: "<div data-stub='documents' />" }),
        ActivityDialog: true,
        CloseActivityDialog: true,
      },
    },
  });
  return wrapper;
}

it("renders the square dossier with Total Commission instead of Next Renewal", async () => {
  const policies = [
    makePolicy(101),
    makePolicy(102, {
      policy_number: "INT-102",
      line_of_business_name: "Homeowner",
      premium: 1890,
      financial_summary: { premium_complete: true, net_term_premium: 1890, pending_transactions: 0 },
      transaction: {
        id: 102,
        transaction_type: "RWL",
        status: "confirmed",
        effective_date: "2026-11-01",
        premium: 1890,
        statement_month: "2026-11",
        gross_commission: 378,
        brokerage_amount: 37.8,
        branch_amount: 113.4,
        agent_amount: 226.8,
      },
    }),
  ];
  const view = mountSquare(policies);
  await flushPromises();

  const summary = view.find('[aria-label="Account summary"]');
  expect(summary.text()).toContain("In-Force Prem.");
  expect(summary.text()).toContain("$4,370.00");
  expect(summary.text()).toContain("Total Comm.");
  expect(summary.text()).toContain("$412.80");
  expect(summary.text()).not.toContain("Next Renewal");
  expect(summary.text()).toContain("2 policies");
  expect(summary.text()).toContain("All clear");
  expect(mocks.listActivities).toHaveBeenCalledWith(
    expect.objectContaining({
      "filter[client_customer_code_eq]": "482910",
      "filter[status_eq]": "open",
    }),
  );
});

it("shows Pending honestly for Total Commission when active policies have only pending transactions", async () => {
  const pendingPolicy = makePolicy(201, {
    transaction: {
      id: 201,
      transaction_type: "NBS",
      status: "pending",
      effective_date: "2026-11-01",
      premium: 2480,
      statement_month: null,
      gross_commission: null,
      brokerage_amount: null,
      branch_amount: null,
      agent_amount: null,
    },
    financial_summary: { premium_complete: true, net_term_premium: 2480, pending_transactions: 1 },
  });

  const view = mountSquare([pendingPolicy]);
  await flushPromises();

  const summary = view.find('[aria-label="Account summary"]');
  expect(summary.text()).toContain("Total Comm.");
  expect(summary.text()).toContain("Pending");
  expect(view.text()).toContain("Action needed:");
  expect(view.text()).toContain("AVV-201");
});

it("does not count assets_unrecorded toward Attention or the action banner", async () => {
  const unrecordedAssetsPolicy = makePolicy(301, {
    assets_unrecorded: true,
  });

  const view = mountSquare([unrecordedAssetsPolicy]);
  await flushPromises();

  const summary = view.find('[aria-label="Account summary"]');
  expect(summary.text()).toContain("All clear");
  expect(view.text()).not.toContain("Action needed:");
  expect(view.text()).not.toContain("Assets unrecorded");
});
