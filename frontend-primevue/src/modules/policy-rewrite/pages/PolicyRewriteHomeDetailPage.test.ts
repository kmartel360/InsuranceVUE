import { afterEach, beforeEach, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Tab from "primevue/tab";
import type {
  PolicyRewriteQuote,
  PolicyRewriteRevisionDetail,
  RewriteContractSnapshot,
} from "@/services/policyRewriteApi";
import type { RewriteHomeContract, RewriteHomeProperty } from "../services/homeReferenceApi";
import RewritePolicyDocumentsPanel from "../components/RewritePolicyDocumentsPanel.vue";
import PolicyRewriteHomeDetailPage from "./PolicyRewriteHomeDetailPage.vue";

const mocks = vi.hoisted(() => ({
  quote: vi.fn(),
  revisions: vi.fn(),
  push: vi.fn(),
  setTitle: vi.fn(),
}));

vi.mock("@/services/policyRewriteApi", () => ({
  policyRewriteApi: {
    getQuote: mocks.quote,
    getRevisions: mocks.revisions,
  },
}));
vi.mock("@/stores/tabs", () => ({
  useTabStore: () => ({ setTitle: mocks.setTitle }),
}));
vi.mock("@/stores/auth", () => ({ useAuthStore: () => ({ isAdmin: true }) }));
vi.mock("vue-router", () => ({
  useRouter: () => ({
    push: mocks.push,
    currentRoute: { value: { fullPath: "/accounts/100001/policy-rewrite/home-quotes/9" } },
  }),
}));

const commissionBasis: PolicyRewriteQuote["commission_basis"] = {
  company: { id: 3, name: "Test insurer", rate: "0.10", label: "NBS" },
  line_of_business: { id: 4, name: "Home" },
  brokerage: { agreement_id: 6, id: 1, percentage: "10" },
  branch: { id: 2, percentage: "25" },
  agent: { agreement_id: 7, id: 3, percentage: "65", allow_chargeback: false },
  transaction_type: "NBS",
  effective_date: "2026-11-05",
};

const property: RewriteHomeProperty = {
  risk_address: "Current quote address",
  risk_city: "Ottawa",
  risk_province: "ON",
  risk_postal_code: "K1A 0B1",
  year_built: 2005,
  construction_type: null,
  roof_type: null,
  roof_year: null,
  square_footage: null,
  num_stories: null,
  num_full_baths: null,
  num_half_baths: null,
  occupancy_type: null,
  structure_type: null,
  dwelling_occupied_since: null,
  mortgage_count: null,
  family_count: null,
  number_of_units: null,
  in_law_suite: null,
  basement_present: null,
  garage_type: null,
  garage_spaces: null,
  basement_area_sqft: null,
  finished_basement_percent: null,
  metres_to_hydrant: null,
  kilometres_to_firehall: null,
  coverage_type: null,
  single_limit: null,
  replacement_cost_guaranteed: null,
  dwelling_limit: 400000,
  detached_structures: null,
  improvements_limit: null,
  loss_assessment: null,
  unit_owners_protection: null,
  contents_limit: null,
  contents_deductible: null,
  additional_living: null,
  liability_limit: null,
  base_deductible: 1000,
  water_damage_deductible: null,
  all_risk_contents: null,
  all_peril_deductible: null,
};

const quote: PolicyRewriteQuote<RewriteHomeContract> = {
  id: 9,
  version: 3,
  client_customer_code: "100001",
  status: "issued",
  policy_number: "HOME-9",
  insurance_company_id: 3,
  insurance_company_name: "Test insurer",
  line_of_business_id: 4,
  line_of_business_name: "Home",
  coverage_type: "home",
  commission_agreement_id: 5,
  brokerage_branch_agreement_id: 6,
  user_commission_agreement_id: 7,
  brokerage_id: 1,
  branch_id: 2,
  writing_user_id: 3,
  start_date: "2026-11-05",
  expiry_date: "2027-11-05",
  premium: 1800,
  statement_month: "2026-11",
  named_insureds: [],
  contract_data: {
    schema_version: 2,
    locations: [
      {
        location_id: "home-1",
        policy_type: "homeowner",
        property,
        coverages: [],
      },
    ],
  },
  commission_basis: commissionBasis,
  notes: null,
  issued_at: "2026-11-05T12:00:00Z",
  created_at: null,
  updated_at: null,
  transaction: null,
};

const issuedSnapshot: RewriteContractSnapshot<RewriteHomeContract> = {
  quote_id: 9,
  policy_number: "HOME-9",
  insurance_company_id: 3,
  line_of_business_id: 4,
  start_date: "2026-11-05",
  expiry_date: "2027-11-05",
  premium: "1800.00",
  statement_month: "2026-11",
  named_insureds: [],
  contract_data: {
    schema_version: 2,
    locations: [
      {
        location_id: "home-1",
        policy_type: "homeowner",
        property: { ...property, risk_address: "Issued snapshot address" },
        mortgages: [
          {
            name: "Issued Mortgage Company",
            address: "10 King Street",
            city: "Ottawa",
            province: "ON",
            postal_code: "K1A 0B1",
          },
        ],
        coverages: [
          {
            code: "sewer_backup",
            label: "Sewer Backup",
            status: "included",
            limit_amount: null,
            deductible: null,
            premium: null,
            source_pages: [],
          },
        ],
      },
      {
        location_id: "tenant-1",
        policy_type: "tenant",
        property: { ...property, risk_address: "Second location address" },
        coverages: [],
      },
    ],
  },
  policy_information: {},
  commission_basis: commissionBasis,
};

let wrapper: VueWrapper | undefined;

beforeEach(() => {
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  );
});
afterEach(() => {
  wrapper?.unmount();
  vi.resetAllMocks();
  vi.unstubAllGlobals();
});

const issuedRevisions = (): PolicyRewriteRevisionDetail<RewriteHomeContract> => ({
  quote_id: 9,
  version: 3,
  status: "issued",
  issued_at: quote.issued_at,
  transaction: null,
  revisions: [
    {
      id: 12,
      quote_version: 3,
      revision_type: "issue",
      created_at: "2026-11-05T12:00:00Z",
      created_by_user_id: 1,
      contract_snapshot: issuedSnapshot,
    },
  ],
});

async function openHome(
  overrides: Partial<PolicyRewriteQuote<RewriteHomeContract>> = {},
  revisions: PolicyRewriteRevisionDetail<RewriteHomeContract> = issuedRevisions(),
) {
  mocks.quote.mockResolvedValue({ ...quote, ...overrides });
  mocks.revisions.mockResolvedValue(revisions);
  wrapper = mount(PolicyRewriteHomeDetailPage, {
    props: { customerCode: "100001", quoteId: "9" },
    global: { plugins: [PrimeVue], stubs: { RewritePolicyDocumentsPanel: true } },
  });
  await flushPromises();
}
const tabs = () => wrapper!.findAllComponents(Tab);

it("renders the issued Home snapshot rather than substituting the quote record", async () => {
  mocks.quote.mockResolvedValue(quote);
  mocks.revisions.mockResolvedValue(issuedRevisions());
  wrapper = mount(PolicyRewriteHomeDetailPage, {
    props: { customerCode: "100001", quoteId: "9" },
    global: { plugins: [PrimeVue] },
  });
  await flushPromises();

  expect(mocks.quote).toHaveBeenCalledWith("100001", 9);
  expect(mocks.revisions).toHaveBeenCalledWith("100001", 9);
  expect(wrapper.text()).toContain("2 insured locations");
  expect(wrapper.text()).toContain("Issued snapshot address");
  expect(wrapper.text()).toContain("Second location address");
  expect(wrapper.text()).toContain("Issued Mortgage Company");
  expect(wrapper.text()).toContain("10 King Street");
  expect(wrapper.text()).not.toContain("Current quote address");
  expect(wrapper.text()).toContain("Dwelling Limit");
  expect(wrapper.text()).toContain("Base (");
});

it("splits an issued Home policy into Policy Information, Property & Coverages and Documents tabs", async () => {
  await openHome();

  expect(tabs().map((tab) => tab.text())).toEqual([
    "Policy Information",
    "Property & Coverages (2)",
    "Documents",
  ]);
  expect(wrapper!.find(".snapshot-policy-information").exists()).toBe(true);
  expect(wrapper!.text()).toContain("Issued snapshot address");
});

it("mounts the documents panel for this Home policy only once its tab is opened", async () => {
  await openHome();
  expect(wrapper!.findComponent(RewritePolicyDocumentsPanel).exists()).toBe(false);

  await tabs()
    .find((tab) => tab.props("value") === "documents")!
    .trigger("click");
  await flushPromises();

  const panel = wrapper!.findComponent(RewritePolicyDocumentsPanel);
  expect(panel.exists()).toBe(true);
  expect(panel.props()).toMatchObject({
    customerCode: "100001",
    quoteId: 9,
    contractType: "home",
    lineOfBusinessId: 4,
    refreshKey: 0,
  });
});

it("does not offer Documents for a quote that is not issued", async () => {
  await openHome({ status: "quote" });

  expect(tabs().map((tab) => tab.props("value"))).toEqual(["policy-information", "property"]);
});

it("shows no tabs, and no Documents, when the issued snapshot is missing", async () => {
  await openHome({}, { ...issuedRevisions(), revisions: [] });

  expect(wrapper!.text()).toContain("The issued Home snapshot is missing");
  expect(tabs()).toHaveLength(0);
});

it("opens an imported Home contract without inventing property or coverage details", async () => {
  const importedContract = { locations: [] };
  mocks.quote.mockResolvedValue({
    ...quote,
    contract_data: importedContract,
    assets_unrecorded: true,
  });
  mocks.revisions.mockResolvedValue({
    ...issuedRevisions(),
    revisions: [
      {
        ...issuedRevisions().revisions[0],
        contract_snapshot: { ...issuedSnapshot, contract_data: importedContract },
      },
    ],
  });
  wrapper = mount(PolicyRewriteHomeDetailPage, {
    props: { customerCode: "100001", quoteId: "9" },
    global: { plugins: [PrimeVue], stubs: { RewritePolicyDocumentsPanel: true } },
  });
  await flushPromises();
  expect(wrapper.text()).toContain("Property & Coverages (0)");
  expect(wrapper.text()).toContain("Property and coverage details have not been recorded");
  expect(wrapper.text()).not.toContain("Issued snapshot address");
});

it("shows the latest audited asset correction rather than the original issued assets", async () => {
  const revisions = issuedRevisions();
  revisions.revisions.unshift({
    ...revisions.revisions[0]!,
    id: 20,
    quote_version: 4,
    revision_type: "asset_baseline",
    contract_snapshot: {
      ...issuedSnapshot,
      contract_data: {
        schema_version: 2,
        locations: [
          {
            ...issuedSnapshot.contract_data.locations[0]!,
            property: { ...property, risk_address: "Corrected home address" },
          },
        ],
      },
    },
  });
  await openHome({}, revisions);
  expect(wrapper!.text()).toContain("Corrected home address");
  expect(wrapper!.text()).not.toContain("Issued snapshot address");
  expect(wrapper!.findComponent({ name: "RewriteDocumentActions" }).props("initialSourceKey")).toBe(
    "quote",
  );
});

it("consolidates issued Home header actions into Documents and More menus", async () => {
  await openHome();
  const header = wrapper!.find("header");
  expect(header.find('[aria-label="Documents menu"]').exists()).toBe(true);
  expect(header.find('[aria-label="More policy actions"]').exists()).toBe(true);

  const menus = wrapper!.findAllComponents({ name: "Menu" });
  const allMenuLabels = menus.flatMap((menu) =>
    ((menu.props("model") as Array<{ items?: Array<{ label?: string }> }>) ?? [])
      .flatMap((group) => group.items ?? [])
      .map((item) => item.label),
  );
  expect(allMenuLabels).toEqual(
    expect.arrayContaining([
      "Generate Document",
      "Quote Proposal PDF",
      "Email Quote Proposal",
      "Edit Policy Number",
      "Edit Transactions",
      "Edit Assets",
    ]),
  );
});
