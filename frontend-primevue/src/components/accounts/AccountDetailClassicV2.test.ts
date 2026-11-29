import { afterEach, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import { defineComponent } from "vue";
import AccountDetailClassicV2 from "./AccountDetailClassicV2.vue";
import type { Client } from "@/services/accountsApi";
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
vi.mock("@/services/accountsApi", () => ({
  accountsApi: { update: mocks.updateClient },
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
  localStorage.clear();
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

function mountClassicV2(policies: PolicyRewriteLineQuote[] = [makePolicy(101)]) {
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

  wrapper = mount(AccountDetailClassicV2, {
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

it("renders Classic v2.0 with joined hairline KPIs, Total Commission, and classic right rail cards", async () => {
  const view = mountClassicV2([makePolicy(101), makePolicy(102, { assets_unrecorded: true })]);
  await flushPromises();

  const summary = view.find('[aria-label="Account summary"]');
  expect(summary.text()).toContain("In-Force Premium");
  expect(summary.text()).toContain("$4,960.00");
  expect(summary.text()).toContain("Total Commission");
  expect(summary.text()).toContain("$372.00");
  expect(summary.text()).toContain("Open Activities");
  expect(summary.text()).toContain("Needs Attention");
  expect(summary.text()).toContain("All clear");
  expect(summary.text()).not.toContain("Next Renewal");

  expect(view.text()).toContain("Open Follow-Ups (0)");
  expect(view.text()).toContain("Account Notes");
  expect(view.text()).toContain("Mailing Address");
  expect(view.text()).not.toContain("Action needed:");
});

it("ignores historical stubs for Needs Attention warnings and active policy KPI rollups", async () => {
  const view = mountClassicV2([
    makePolicy(101),
    makePolicy(999, {
      policy_number: "STUB-999",
      is_historical_stub: true,
      opening_premium_unrecorded: true,
      assets_unrecorded: true,
      term_state: "expired",
      in_force: false,
      premium: 0,
      financial_summary: {
        premium_complete: false,
        net_term_premium: null,
        pending_transactions: 1,
      },
    }),
  ]);
  await flushPromises();

  const summary = view.find('[aria-label="Account summary"]');
  expect(summary.text()).toContain("In-Force Premium");
  expect(summary.text()).toContain("$2,480.00");
  expect(summary.text()).toContain("1 active policy");
  expect(summary.text()).toContain("All clear");
  expect(summary.text()).not.toContain("Opening premium unrecorded");
  expect(view.text()).not.toContain("Action needed:");
});

it("saves inline account notes using optimistic version concurrency", async () => {
  mocks.updateClient.mockResolvedValue({
    ...makeClient(),
    notes: "Updated broker note",
    version: 6,
  });
  const view = mountClassicV2();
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

it("omits address from header, renders customer code as a square pill, orders Mailing Address above Follow-Ups, and supports collapsing Follow-Ups & Notes", async () => {
  const view = mountClassicV2();
  await flushPromises();

  const header = view.find("header");
  expect(header.text()).not.toContain("412 Meadowbrook Cres");
  expect(header.text()).toContain("Client since 2019");

  const codePill = header.findAll("button").find((b) => b.text().trim() === "#482910");
  expect(codePill).toBeDefined();
  expect(codePill!.classes()).toContain("rounded-[2px]");
  expect(codePill!.classes()).toContain("border-surface-200");
  expect(codePill!.classes()).toContain("bg-surface-50");

  // Right rail ordering: Mailing Address before Open Follow-Ups before Account Notes
  const asideText = view.find("aside").text();
  const mailingIdx = asideText.indexOf("Mailing Address");
  const followUpsIdx = asideText.indexOf("Open Follow-Ups (0)");
  const notesIdx = asideText.indexOf("Account Notes");
  expect(mailingIdx).toBeGreaterThan(-1);
  expect(mailingIdx).toBeLessThan(followUpsIdx);
  expect(followUpsIdx).toBeLessThan(notesIdx);

  // Collapse and expand Open Follow-Ups
  const toggleFollowUps = view.find('button[aria-label="Toggle Open Follow-Ups"]');
  expect(toggleFollowUps.attributes("aria-expanded")).toBe("true");
  expect(view.find("aside").text()).toContain("No open follow-ups.");
  await toggleFollowUps.trigger("click");
  expect(toggleFollowUps.attributes("aria-expanded")).toBe("false");
  expect(view.find("aside").text()).not.toContain("No open follow-ups.");

  // Collapse Account Notes, then clicking Edit expands and opens the editor
  const toggleNotes = view.find('button[aria-label="Toggle Account Notes"]');
  expect(toggleNotes.attributes("aria-expanded")).toBe("true");
  expect(view.find("aside").text()).toContain("Prefers email for renewal packages.");
  await toggleNotes.trigger("click");
  expect(toggleNotes.attributes("aria-expanded")).toBe("false");
  expect(view.find("aside").text()).not.toContain("Prefers email for renewal packages.");

  const editNoteBtn = view
    .findAll("button")
    .find(
      (b) =>
        b.text().trim() === "Edit" &&
        b.element.closest("section")?.textContent?.includes("Account Notes"),
    );
  await editNoteBtn!.trigger("click");
  expect(toggleNotes.attributes("aria-expanded")).toBe("true");
  expect(view.find("textarea").exists()).toBe(true);
});
