import { afterEach, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import { defineComponent } from "vue";
import AccountDetailRedesigned from "./AccountDetailRedesigned.vue";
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

function makeClient(): Client {
  return {
    customer_code: "482910",
    customer_type: "personal",
    name: "Sarah & Mark Reynolds",
    contact: null,
    phones: [{ type: "primary", number: "(519) 555-0142", is_primary: true }],
    emails: [{ type: "primary", email: "sarah@example.ca", is_primary: true }],
    primary_phone: "(519) 555-0142",
    primary_email: "sarah@example.ca",
    address1: "418 Maple Grove Rd",
    address2: null,
    city: "London",
    province: "ON",
    postal_code: "N6H 3V4",
    notes: "Prefers email before 3 PM.",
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
    created_at: "2021-05-01T10:00:00Z",
    updated_at: "2026-11-01T10:00:00Z",
    version: 5,
    policy_rewrite_global_enabled: true,
    total_premium: 4820,
    total_premium_formatted: "$4,820.00",
    total_commission: 720,
    total_commission_formatted: "$720.00",
  };
}

function makePolicy(id: number, overrides: Partial<PolicyRewriteLineQuote> = {}): PolicyRewriteLineQuote {
  return {
    id,
    version: 1,
    status: "issued",
    recorded_status: "issued",
    term_state: "in_force",
    in_force: true,
    coverage_type: "auto",
    client_customer_code: "482910",
    policy_number: `PA-${id}`,
    insurance_company_id: 1,
    insurance_company_name: "Intact Insurance",
    line_of_business_id: 2,
    line_of_business_name: "Personal Auto",
    commission_agreement_id: 3,
    brokerage_branch_agreement_id: 4,
    user_commission_agreement_id: 5,
    brokerage_id: 6,
    branch_id: 7,
    writing_user_id: 8,
    start_date: "2025-12-18",
    expiry_date: "2026-12-18",
    premium: 2840,
    statement_month: null,
    named_insureds: [],
    contract_data: {},
    commission_basis: {
      company: { id: 3, name: "Intact Insurance", rate: "0.125", label: null },
      line_of_business: { id: 2, name: "Personal Auto" },
      brokerage: { id: 6, agreement_id: 4, percentage: "10" },
      branch: { id: 7, percentage: "30" },
      agent: { id: 8, agreement_id: 5, percentage: "60", allow_chargeback: false },
      transaction_type: "RWL",
      effective_date: "2025-12-18",
    },
    notes: null,
    issued_at: "2025-12-01T10:00:00Z",
    created_at: null,
    updated_at: null,
    transaction: null,
    financial_summary: {
      premium_complete: true,
      net_term_premium: 2840,
      pending_transactions: 1,
    },
    ...overrides,
  };
}

function mountView(policies: PolicyRewriteLineQuote[] = [makePolicy(101)]) {
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  );
  mocks.listMembers.mockResolvedValue([
    {
      id: 1,
      version: 2,
      customer_code: "482910",
      member_type: "insured",
      relationship: null,
      company_name: null,
      first_name: "Sarah",
      last_name: "Reynolds",
      dob: "1984-04-14",
      phones: [{ type: "mobile", number: "(519) 555-0142", is_primary: true }],
      emails: [{ type: "primary", email: "sarah@example.ca", is_primary: true }],
      addresses: [],
      is_primary: true,
      notes: null,
      google_contact_id: null,
      created_at: "2021-05-01T10:00:00Z",
      updated_at: "2026-11-01T10:00:00Z",
    },
  ]);
  mocks.byClientGc.mockResolvedValue({ data: { data: [] } });
  mocks.listActivities.mockResolvedValue({
    data: [
      {
        id: 301,
        activity_type: "policy_change",
        client_customer_code: "482910",
        title: "Send updated pink slips",
        status: "open",
        priority: "high",
        follow_up_date: "2026-11-28",
        source: "manual",
        created_at: "2026-11-24T12:00:00Z",
      },
    ],
    total: 1,
    page: 1,
    per_page: 25,
    pages: 1,
  });

  wrapper = mount(AccountDetailRedesigned, {
    props: {
      client: makeClient(),
      customerCode: "482910",
      issuedRewritePolicies: policies,
      unissuedRewriteQuotes: [],
      rewriteLoading: false,
      rewriteLoadError: "",
      activeTab: "policies",
      supportingDataWarning: null,
      overflowActionItems: [],
      addressStreet: "418 Maple Grove Rd",
      clientAddress: null,
      clientNotes: "Prefers email before 3 PM.",
    },
    global: {
      plugins: [PrimeVue],
      directives: { tooltip: () => {} },
      stubs: {
        Tabs: defineComponent({
          props: ["value"],
          emits: ["update:value"],
          template: "<div><slot /></div>",
        }),
        TabList: defineComponent({ template: "<div><slot /></div>" }),
        Tab: defineComponent({ props: ["value"], template: "<div><slot /></div>" }),
        TabPanels: defineComponent({ template: "<div><slot /></div>" }),
        TabPanel: defineComponent({ props: ["value"], template: "<div><slot /></div>" }),
        RewriteAccountPoliciesCards: defineComponent({
          props: ["policies", "focusPolicyId"],
          template: "<div data-testid='policy-cards'>{{ policies.length }} policies</div>",
        }),
        ClientQuotesTab: true,
        ClientActivitiesTab: true,
        ClientDocumentsTab: true,
        ActivityDialog: true,
        CloseActivityDialog: true,
      },
    },
  });
  return wrapper;
}

it("renders KPI rollups, inline header metadata, household rail, and open follow-ups", async () => {
  const view = mountView([
    makePolicy(101, {
      financial_summary: { premium_complete: true, net_term_premium: 2840, pending_transactions: 1 },
    }),
    makePolicy(102, {
      policy_number: "HO-551",
      line_of_business_name: "Homeowners",
      expiry_date: "2027-05-01",
      financial_summary: { premium_complete: true, net_term_premium: 1980, pending_transactions: 0 },
    }),
  ]);
  await flushPromises();

  const text = view.text();
  expect(text).toContain("Sarah & Mark Reynolds");
  expect(text).toContain("#482910");
  expect(text).toContain("418 Maple Grove Rd, London, ON N6H 3V4");
  expect(text).toContain("$4,820.00");
  expect(text).toContain("2 active policies");
  expect(text).toContain("1 open");
  expect(text).toContain("1 pending");
  expect(text).toContain("Send updated pink slips");
  expect(text).toContain("Sarah Reynolds");
});

it("saves inline account notes using optimistic version concurrency", async () => {
  mocks.updateClient.mockResolvedValue({ ...makeClient(), notes: "Updated broker note", version: 6 });
  const view = mountView();
  await flushPromises();

  const editNoteBtn = view
    .findAll("button")
    .find(
      (b) =>
        b.text().trim() === "Edit" &&
        b.element.closest("section")?.textContent?.includes("Account Notes"),
    );
  expect(editNoteBtn).toBeDefined();
  await editNoteBtn!.trigger("click");

  const textarea = view.find("textarea");
  await textarea.setValue("Updated broker note");
  const saveBtn = view.findAll("button").find((b) => b.text().includes("Save"));
  await saveBtn!.trigger("click");
  await flushPromises();

  expect(mocks.updateClient).toHaveBeenCalledWith("482910", {
    notes: "Updated broker note",
    version: 5,
  });
  expect(view.emitted("client-changed")).toBeTruthy();
});
