import { afterEach, beforeEach, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Tab from "primevue/tab";
import { defineComponent } from "vue";
import type {
  PolicyRewriteFormBundle,
  PolicyRewriteFormContract,
  PolicyRewriteQuote,
  PolicyRewriteRevisionDetail,
  RewriteContractSnapshot,
} from "@/services/policyRewriteApi";
import PolicyRewriteCoverageFormDetailPage from "./PolicyRewriteCoverageFormDetailPage.vue";
import RewritePolicyInformationSnapshot from "../components/RewritePolicyInformationSnapshot.vue";
import { defaultCommercialContract } from "@/services/policyRewriteApi";
import RewriteCommercialCustomerInformation from "../components/RewriteCommercialCustomerInformation.vue";
import RewriteCommercialNonLocationCoverages from "../components/RewriteCommercialNonLocationCoverages.vue";
import RewriteCommercialLiability from "../components/RewriteCommercialLiability.vue";
import RewriteCommercialLocations from "../components/RewriteCommercialLocations.vue";
import RewriteCommercialOperations from "../components/RewriteCommercialOperations.vue";
import { defaultCommercialLocation } from "@/services/policyRewriteApi";
import ConfirmationService from "primevue/confirmationservice";
import RewriteCommercialBrokerDeclaration from "../components/RewriteCommercialBrokerDeclaration.vue";

const mocks = vi.hoisted(() => ({
  quote: vi.fn(),
  formBundle: vi.fn(),
  revisions: vi.fn(),
  replace: vi.fn(),
  push: vi.fn(),
  setTitle: vi.fn(),
  changes: vi.fn(),
}));

const authState = vi.hoisted(() => ({
  isAdmin: false,
  hasPermission: () => true,
}));

vi.mock("@/services/policyRewriteApi", async (original) => ({
  ...(await original<typeof import("@/services/policyRewriteApi")>()),
  policyRewriteApi: {
    getQuote: mocks.quote,
    getQuoteCoverageForm: mocks.formBundle,
    getRevisions: mocks.revisions,
    listChanges: mocks.changes,
  },
}));
vi.mock("@/stores/auth", () => ({ useAuthStore: () => authState }));
vi.mock("@/stores/tabs", () => ({
  useTabStore: () => ({ setTitle: mocks.setTitle, pendingNewTab: false }),
}));
vi.mock("vue-router", () => ({
  useRouter: () => ({ replace: mocks.replace, push: mocks.push }),
}));

const contract: PolicyRewriteFormContract = {
  schema_version: 1,
  form_id: 31,
  form_version: 2,
  policy_answers: {},
  policy_specialty_pages: [],
  locations: [],
};
const snapshot: RewriteContractSnapshot<PolicyRewriteFormContract> = {
  quote_id: 19,
  policy_number: "COMM-19",
  insurance_company_id: 5,
  line_of_business_id: 2,
  start_date: "2026-12-01",
  expiry_date: "2027-12-01",
  premium: "2400.00",
  statement_month: "2026-11",
  named_insureds: [
    {
      member_id: 7,
      company_name: null,
      first_name: "Jane",
      last_name: "Person",
      date_of_birth: null,
    },
  ],
  contract_data: contract,
  policy_information: {
    mailing_same_as_account: false,
    mailing_address1: "20 Broker Street",
    mailing_address2: null,
    mailing_city: "Ottawa",
    mailing_province: "ON",
    mailing_postal_code: "K1A 0A1",
    risk_same_as_mailing: true,
    risk_address1: null,
    risk_address2: null,
    risk_city: null,
    risk_province: null,
    risk_postal_code: null,
  },
  resolved_addresses: {
    mailing: {
      address1: "20 Broker Street",
      address2: null,
      city: "Ottawa",
      province: "ON",
      postal_code: "K1A 0A1",
    },
    risk: {
      address1: "20 Broker Street",
      address2: null,
      city: "Ottawa",
      province: "ON",
      postal_code: "K1A 0A1",
    },
  },
  commission_basis: {
    company: { id: 5, name: "North Insurer", rate: "0.12", label: "Standard" },
    line_of_business: { id: 2, name: "Commercial Property" },
    brokerage: { agreement_id: 11, id: 13, percentage: "20" },
    branch: { id: 14, percentage: "30" },
    agent: { agreement_id: 12, id: 15, percentage: "50", allow_chargeback: false },
    transaction_type: "NBS",
    effective_date: "2026-12-01",
  },
};

const quote: PolicyRewriteQuote<PolicyRewriteFormContract> = {
  id: 19,
  version: 4,
  client_customer_code: "123456",
  status: "issued",
  policy_number: "COMM-19",
  insurance_company_id: 5,
  insurance_company_name: "North Insurer",
  line_of_business_id: 2,
  line_of_business_name: "Commercial Property",
  coverage_type: "commercial",
  contract_type: "form",
  commission_agreement_id: 10,
  brokerage_branch_agreement_id: 11,
  user_commission_agreement_id: 12,
  brokerage_id: 13,
  branch_id: 14,
  writing_user_id: 15,
  start_date: "2026-12-01",
  expiry_date: "2027-12-01",
  premium: 2400,
  statement_month: "2026-11",
  named_insureds: snapshot.named_insureds,
  contract_data: contract,
  commission_basis: snapshot.commission_basis,
  notes: null,
  issued_at: "2026-11-11T12:00:00Z",
  created_at: null,
  updated_at: null,
  transaction: null,
};

const bundle: PolicyRewriteFormBundle = {
  form: {
    id: 31,
    version: 2,
    name: "Commercial Property",
    description: "",
    pages: [],
    specialty_pages: [],
  },
  source_context: {
    account: {
      customer_code: "123456",
      name: "Current account",
      phone: null,
      email: null,
      address: {
        address1: null,
        address2: null,
        city: null,
        province: null,
        postal_code: null,
      },
    },
    members: [],
    primary_insured_id: null,
  },
  contract_data: contract,
  quote_version: 4,
  quote_status: "issued",
};

const CoverageStub = defineComponent({
  name: "PolicyRewriteCoverageFormEditor",
  template: "<div data-testid='coverage-panel' />",
});
const DocumentsStub = defineComponent({
  name: "RewritePolicyDocumentsPanel",
  props: {
    customerCode: String,
    quoteId: Number,
    contractType: String,
    lineOfBusinessId: Number,
    formId: Number,
    formVersion: Number,
  },
  template: "<div data-testid='documents-panel' />",
});

let wrapper: VueWrapper;

beforeEach(() => {
  vi.resetAllMocks();
  authState.isAdmin = false;
  vi.stubGlobal("matchMedia", () => ({
    matches: false,
    addEventListener() {},
    removeEventListener() {},
  }));
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  );
  mocks.quote.mockResolvedValue(quote);
  mocks.formBundle.mockResolvedValue(bundle);
  mocks.revisions.mockResolvedValue({
    quote_id: quote.id,
    version: quote.version,
    status: "issued",
    issued_at: quote.issued_at ?? "2026-11-11T12:00:00Z",
    transaction: null,
    revisions: [
      {
        id: 30,
        quote_version: quote.version,
        revision_type: "issue",
        created_at: quote.issued_at ?? "2026-11-11T12:00:00Z",
        created_by_user_id: 1,
        contract_snapshot: snapshot,
      },
    ],
  } satisfies PolicyRewriteRevisionDetail<PolicyRewriteFormContract>);
});

afterEach(() => {
  wrapper?.unmount();
  vi.unstubAllGlobals();
});

it("shows the latest coded commercial snapshot without using builder definitions or current customer data", async () => {
  const contract = defaultCommercialContract();
  contract.postal_address.address1 = "18 Frozen Street";
  contract.broker_declaration.applicant_since = "2021-04";
  contract.non_location_coverages = {
    multi_peril: { tools_over_1000: { included: true, limit: 25000 } },
    crime: { form_a: { included: true } },
  };
  contract.liability!.coverages.general_aggregate = { limit: 5000000 };
  const location = defaultCommercialLocation();
  location.address.address1 = "21 Frozen Location Street";
  location.information.occupied_as = "Workshop";
  location.coverages.coverages.building = { included: true, limit: 500000 };
  contract.locations = [location];
  mocks.quote.mockResolvedValue({
    ...quote,
    contract_type: "commercial",
    contract_data: defaultCommercialContract(),
    broker_information: {
      branch_name: "Assigned Branch",
      broker_name: "Assigned Broker",
      broker_phone: null,
    },
  });
  mocks.changes.mockResolvedValue({ latest_contract: { ...snapshot, contract_data: contract } });
  wrapper = mount(PolicyRewriteCoverageFormDetailPage, {
    props: { customerCode: "123456", quoteId: "19", commercial: true },
    global: {
      plugins: [PrimeVue, ConfirmationService],
      stubs: { RewritePolicyDocumentsPanel: DocumentsStub },
    },
  });
  await flushPromises();
  expect(mocks.formBundle).not.toHaveBeenCalled();
  expect(mocks.revisions).not.toHaveBeenCalled();
  expect(wrapper.findComponent(RewriteCommercialBrokerDeclaration).exists()).toBe(true);
  expect(wrapper.findAllComponents(Tab).map((tab) => tab.props("value"))).toEqual([
    "policy-information",
    "customer-information",
    "operations",
    "location-information",
    "location-coverage",
    "non-location-coverages",
    "liability",
    "certificates",
    "documents",
  ]);
  await wrapper
    .findAllComponents(Tab)
    .find((tab) => tab.props("value") === "customer-information")!
    .trigger("click");
  const customer = wrapper.findComponent(RewriteCommercialCustomerInformation);
  expect(customer.exists()).toBe(true);
  expect(customer.props()).toMatchObject({ readonly: true, namedInsuredNames: ["Jane Person"] });
  expect(
    customer
      .findAll("input")
      .some((input) => (input.element as HTMLInputElement).value === "18 Frozen Street"),
  ).toBe(true);
  for (const [tab, component] of [
    ["operations", RewriteCommercialOperations],
    ["non-location-coverages", RewriteCommercialNonLocationCoverages],
    ["liability", RewriteCommercialLiability],
  ] as const) {
    await wrapper
      .findAllComponents(Tab)
      .find((item) => item.props("value") === tab)!
      .trigger("click");
    expect(wrapper.findComponent(component).props()).toMatchObject({
      modelValue: contract,
      readonly: true,
    });
  }
  await wrapper
    .findAllComponents(Tab)
    .find((tab) => tab.props("value") === "location-coverage")!
    .trigger("click");
  expect(wrapper.text()).toContain("21 Frozen Location Street");
  expect(
    wrapper
      .findAllComponents(RewriteCommercialLocations)
      .every((location) => (location.props() as { readonly: boolean }).readonly),
  ).toBe(true);
  await wrapper
    .findAllComponents(Tab)
    .find((tab) => tab.props("value") === "documents")!
    .trigger("click");
  expect(wrapper.findComponent(DocumentsStub).props()).toMatchObject({
    contractType: "commercial",
    lineOfBusinessId: quote.line_of_business_id,
    formId: null,
    formVersion: null,
  });
  expect(wrapper.findComponent({ name: "RewriteDocumentActions" }).props("initialSourceKey")).toBe(
    "quote",
  );
});

it("shows issued policy information, coverage and existing documents in separate tabs", async () => {
  wrapper = mount(PolicyRewriteCoverageFormDetailPage, {
    props: { customerCode: "123456", quoteId: "19" },
    global: {
      plugins: [PrimeVue],
      stubs: {
        PolicyRewriteCoverageFormEditor: CoverageStub,
        RewritePolicyDocumentsPanel: DocumentsStub,
        teleport: true,
      },
    },
  });
  await flushPromises();

  expect(mocks.revisions).toHaveBeenCalledExactlyOnceWith("123456", 19);
  expect(wrapper.findComponent(RewritePolicyInformationSnapshot).exists()).toBe(true);
  expect(wrapper.text()).toContain("20 Broker Street");
  expect(wrapper.findAllComponents(Tab).map((tab) => tab.props("value"))).toEqual([
    "policy-information",
    "coverage",
    "documents",
  ]);
  expect(wrapper.find("[data-testid='coverage-panel']").exists()).toBe(true);
  expect(wrapper.find("[data-testid='documents-panel']").exists()).toBe(false);

  await wrapper
    .findAllComponents(Tab)
    .find((tab) => tab.props("value") === "documents")!
    .trigger("click");
  await flushPromises();

  const documents = wrapper.findComponent(DocumentsStub);
  expect(documents.exists()).toBe(true);
  expect(documents.props()).toMatchObject({ customerCode: "123456", quoteId: 19 });
  expect(documents.props("contractType")).toBe("form");
  expect(documents.props("lineOfBusinessId")).toBe(quote.line_of_business_id);
  expect(documents.props("formId")).toBe(bundle.contract_data?.form_id);
  expect(documents.props("formVersion")).toBe(bundle.contract_data?.form_version);
});

it("consolidates commercial header actions into Policy Change, Documents menu, More menu, and metadata strip", async () => {
  authState.isAdmin = true;
  const commercialData = defaultCommercialContract();
  commercialData.locations = [defaultCommercialLocation()];
  mocks.quote.mockResolvedValue({
    ...quote,
    contract_type: "commercial",
    contract_data: commercialData,
  });
  mocks.changes.mockResolvedValue({
    latest_contract: { ...snapshot, contract_data: commercialData },
  });

  wrapper = mount(PolicyRewriteCoverageFormDetailPage, {
    props: { customerCode: "123456", quoteId: "19", commercial: true },
    global: {
      plugins: [PrimeVue, ConfirmationService],
      stubs: {
        RewritePolicyDocumentsPanel: DocumentsStub,
        teleport: true,
      },
    },
  });
  await flushPromises();

  const header = wrapper.find("header");
  expect(header.classes()).toContain("im-panel");
  expect(header.text()).toContain("Policy Change");
  expect(header.text()).toContain("Policy Term");
  expect(header.text()).toContain("Term Premium");
  expect(header.text()).toContain("Insurer");
  expect(header.text()).toContain("Insured Locations");
  expect(header.text()).toContain("1 location");

  // Servicing and renewal buttons are no longer loose in the header
  expect(header.text()).not.toContain("Edit policy number");
  expect(header.text()).not.toContain("Edit transactions");
  expect(header.text()).not.toContain("Edit assets");

  const docActions = wrapper.findComponent({ name: "RewriteDocumentActions" });
  expect(docActions.props("menuMode")).toBe(true);
  expect(docActions.props("commercialLiabilityCert")).toBe(true);
  expect(docActions.props("initialSourceKey")).toBe("quote");

  const moreButton = wrapper.find("button[aria-label='More policy actions']");
  expect(moreButton.exists()).toBe(true);

  const menus = wrapper.findAllComponents({ name: "Menu" });
  const docLabels = (
    menus[0]!.props("model") as Array<{ label?: string; items?: Array<{ label?: string }> }>
  )
    .flatMap((group) => group.items ?? [])
    .map((item) => item.label);
  expect(docLabels).toEqual([
    "Certificate of Liability",
    "Policy Change Letter",
    "Generate Document",
  ]);

  const moreLabels = (
    menus[menus.length - 1]!.props("model") as Array<{
      label?: string;
      items?: Array<{ label?: string }>;
    }>
  )
    .flatMap((group) => group.items ?? [])
    .map((item) => item.label);
  expect(moreLabels).toEqual([
    "Renew Policy",
    "Edit Policy Number",
    "Edit Transactions",
    "Edit Assets",
  ]);
});

it("suppresses commercial changes, documents, and admin actions for historical stubs", async () => {
  authState.isAdmin = true;
  const commercialData = defaultCommercialContract();
  mocks.quote.mockResolvedValue({
    ...quote,
    contract_type: "commercial",
    contract_data: commercialData,
    is_historical_stub: true,
  });
  mocks.changes.mockResolvedValue({
    latest_contract: { ...snapshot, contract_data: commercialData },
  });

  wrapper = mount(PolicyRewriteCoverageFormDetailPage, {
    props: { customerCode: "123456", quoteId: "19", commercial: true },
    global: {
      plugins: [PrimeVue, ConfirmationService],
      stubs: {
        RewritePolicyDocumentsPanel: DocumentsStub,
        teleport: true,
      },
    },
  });
  await flushPromises();

  expect(wrapper.text()).toContain("Historical stub");
  expect(wrapper.find("header").text()).not.toContain("Policy Change");
  expect(wrapper.findComponent({ name: "RewriteDocumentActions" }).exists()).toBe(false);
  expect(wrapper.findAllComponents(Tab).map((tab) => tab.props("value"))).toEqual([
    "policy-information",
  ]);

  const menu = wrapper.findComponent({ name: "Menu" });
  const labels = (
    menu.props("model") as Array<{ label?: string; items?: Array<{ label?: string }> }>
  )
    .flatMap((group) => group.items ?? [])
    .map((item) => item.label);
  expect(labels).toEqual(["Edit Transactions"]);
});
