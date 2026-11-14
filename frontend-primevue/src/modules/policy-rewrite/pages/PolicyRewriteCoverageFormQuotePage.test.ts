import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Select from "primevue/select";
import Button from "primevue/button";
import InputText from "primevue/inputtext";
import InputNumber from "primevue/inputnumber";
import DatePicker from "primevue/datepicker";
import { defineComponent } from "vue";
import type { AccountMember } from "@/services/accountsApi";
import {
  defaultRewritePolicyInformation,
  defaultCommercialContract,
  defaultCommercialOperations,
  defaultCommercialLocation,
  type RewriteCommercialContract,
  type PolicyRewriteFormBundle,
  type PolicyRewriteFormContract,
  type PolicyRewriteQuote,
  type RewritePolicyInformationDraft,
} from "@/services/policyRewriteApi";
import PolicyRewriteCoverageFormQuotePage from "./PolicyRewriteCoverageFormQuotePage.vue";
import RewritePolicyInformationPanel from "../components/RewritePolicyInformationPanel.vue";
import RewriteCommercialCustomerInformation from "../components/RewriteCommercialCustomerInformation.vue";
import RewriteCommercialNonLocationCoverages from "../components/RewriteCommercialNonLocationCoverages.vue";
import RewriteCommercialLiability from "../components/RewriteCommercialLiability.vue";
import RewriteCommercialLocations from "../components/RewriteCommercialLocations.vue";
import RewriteCommercialOperations from "../components/RewriteCommercialOperations.vue";
import RewriteCommercialBrokerDeclaration from "../components/RewriteCommercialBrokerDeclaration.vue";
import Tab from "primevue/tab";

const mocks = vi.hoisted(() => ({
  account: vi.fn(),
  members: vi.fn(),
  quote: vi.fn(),
  quoteOptions: vi.fn(),
  renewalOptions: vi.fn(),
  lineForm: vi.fn(),
  create: vi.fn(),
  update: vi.fn(),
  push: vi.fn(),
  resolve: vi.fn(),
  setTitle: vi.fn(),
  close: vi.fn(),
  confirm: vi.fn(),
}));

vi.mock("@/services/accountsApi", () => ({
  accountsApi: { get: mocks.account },
}));
vi.mock("@/services/membersApi", () => ({
  membersApi: { listForAccount: mocks.members },
}));
vi.mock("@/services/policyRewriteApi", async (original) => ({
  ...(await original<typeof import("@/services/policyRewriteApi")>()),
  policyRewriteApi: {
    getQuote: mocks.quote,
    quoteOptions: mocks.quoteOptions,
    renewalOptions: mocks.renewalOptions,
    getLineCoverageForm: mocks.lineForm,
    getQuoteCoverageForm: mocks.lineForm,
    createQuote: mocks.create,
    updateQuote: mocks.update,
  },
}));
vi.mock("@/stores/tabs", () => ({
  useTabStore: () => ({ setTitle: mocks.setTitle, close: mocks.close }),
}));
vi.mock("vue-router", () => ({
  useRoute: () => ({ fullPath: "/accounts/123456/policy-rewrite/form-quotes/new", query: {} }),
  useRouter: () => ({ push: mocks.push, resolve: mocks.resolve }),
}));
vi.mock("primevue/useconfirm", () => ({
  useConfirm: () => ({ require: mocks.confirm }),
}));

const contract: PolicyRewriteFormContract = {
  schema_version: 1,
  form_id: 31,
  form_version: 2,
  policy_answers: {},
  policy_specialty_pages: [],
  locations: [
    {
      location_id: "location-one",
      address: {
        address1: null,
        address2: null,
        city: null,
        province: null,
        postal_code: null,
      },
      answers: {},
      specialty_pages: [],
    },
  ],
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
  contract_data: null,
  quote_version: null,
  quote_status: null,
};

function member(id: number, memberType: AccountMember["member_type"], name: string): AccountMember {
  return {
    id,
    version: 1,
    customer_code: "123456",
    member_type: memberType,
    relationship: null,
    company_name: memberType === "entity" ? name : null,
    first_name: memberType === "entity" ? null : name,
    last_name: memberType === "entity" ? null : "Person",
    dob: null,
    phones: [],
    emails: [],
    addresses: [],
    is_primary: false,
    notes: null,
    google_contact_id: null,
    created_at: "2026-01-01",
    updated_at: "2026-01-01",
  };
}

const agreement = {
  id: 10,
  insurance_company_id: 5,
  insurance_company_name: "North Insurer",
  line_of_business_id: 2,
  line_of_business_name: "Commercial Property",
  label: "Standard",
  commission_rate: 0.12,
  eligible: true,
  eligibility_error: null,
};

const renewalQuote: PolicyRewriteQuote<PolicyRewriteFormContract> = {
  id: 19,
  version: 4,
  client_customer_code: "123456",
  status: "quote",
  policy_number: "COMM-19",
  insurance_company_id: 5,
  insurance_company_name: "North Insurer",
  line_of_business_id: 2,
  line_of_business_name: "Commercial Property",
  coverage_type: "commercial",
  contract_type: "form",
  commission_agreement_id: agreement.id,
  brokerage_branch_agreement_id: 11,
  user_commission_agreement_id: 12,
  brokerage_id: 13,
  branch_id: 14,
  writing_user_id: 15,
  start_date: "2026-12-01",
  expiry_date: "2027-12-01",
  premium: 2400,
  statement_month: null,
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
  commission_basis: {
    company: { id: 5, name: "North Insurer", rate: "0.12", label: "Standard" },
    line_of_business: { id: 2, name: "Commercial Property" },
    brokerage: { agreement_id: 11, id: 13, percentage: "20" },
    branch: { id: 14, percentage: "30" },
    agent: { agreement_id: 12, id: 15, percentage: "50", allow_chargeback: false },
    transaction_type: "RWL",
    effective_date: "2026-12-01",
  },
  notes: null,
  issued_at: null,
  created_at: null,
  updated_at: null,
  transaction: null,
  renewal_of_id: 8,
};

const CoverageFormStub = defineComponent({
  name: "PolicyRewriteCoverageFormEditor",
  props: {
    form: Object,
    modelValue: Object,
    sourceContext: Object,
  },
  emits: ["update:modelValue"],
  template: "<div data-testid='coverage-form' />",
});

let wrapper: VueWrapper;

beforeEach(() => {
  vi.resetAllMocks();
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  );
  vi.stubGlobal("matchMedia", () => ({
    matches: false,
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  }));
  mocks.account.mockResolvedValue({
    customer_code: "123456",
    name: "Current account",
    address1: "10 Main Street",
    address2: null,
    city: "Ottawa",
    province: "ON",
    postal_code: "K1A 0A1",
    policy_rewrite_global_enabled: true,
  });
  mocks.members.mockResolvedValue([
    member(7, "insured", "Jane"),
    member(8, "contact", "Broker Contact"),
    member(9, "entity", "Acme Ltd."),
  ]);
  mocks.quoteOptions.mockResolvedValue({
    start_date: "2026-11-11",
    agreements: [agreement],
    lines_of_business: [
      { id: 2, name: "Commercial Property" },
      { id: 3, name: "Fleet" },
    ],
  });
  mocks.renewalOptions.mockResolvedValue({
    start_date: "2026-12-01",
    policy_number: "COMM-19",
    insurer_agreement_date: "2026-12-01",
    selected_agreement_id: agreement.id,
    agreements: [
      {
        id: agreement.id,
        eligible: true,
        commission_basis: renewalQuote.commission_basis,
      },
    ],
  });
  mocks.lineForm.mockResolvedValue(bundle);
  mocks.create.mockResolvedValue({});
  mocks.update.mockResolvedValue({});
  mocks.push.mockResolvedValue(undefined);
  mocks.resolve.mockReturnValue({ name: "account-detail", params: { id: "123456" } });
});

afterEach(() => {
  wrapper?.unmount();
  vi.unstubAllGlobals();
});

async function open(quoteId?: string, commercial = false) {
  wrapper = mount(PolicyRewriteCoverageFormQuotePage, {
    props: { customerCode: "123456", commercial, ...(quoteId ? { quoteId } : {}) },
    global: {
      plugins: [PrimeVue],
      directives: { tooltip: {} },
      stubs: {
        PolicyRewriteCoverageFormEditor: CoverageFormStub,
        teleport: true,
      },
    },
  });
  await flushPromises();
  return wrapper;
}

function select(inputId: string) {
  return wrapper
    .findAllComponents(Select)
    .find((component) => component.props("inputId") === inputId)!;
}

function button(label: string) {
  return wrapper.findAllComponents(Button).find((component) => component.props("label") === label)!;
}

function propsOf<T>(component: VueWrapper): T {
  return component.props() as T;
}

async function chooseLine(lineId = 2) {
  select("rewrite-form-line").vm.$emit("update:modelValue", lineId);
  await flushPromises();
}

describe("form-backed policy quote workspace", () => {
  it("saves a coded commercial quote with named-insured customer names and no builder dependency", async () => {
    const broker = {
      branch_name: "Assigned Branch",
      broker_name: "Assigned Broker",
      broker_phone: "613-555-0101",
    };
    mocks.quoteOptions.mockResolvedValue({
      start_date: "2026-11-12",
      agreements: [agreement],
      lines_of_business: [{ id: 2, name: "Commercial" }],
      broker_information: broker,
    });
    await open(undefined, true);
    await chooseLine();
    expect(mocks.lineForm).not.toHaveBeenCalled();
    expect(mocks.quoteOptions).toHaveBeenLastCalledWith("123456", expect.any(String), "commercial");
    const panel = wrapper.findComponent(RewritePolicyInformationPanel);
    const draft = propsOf<{ modelValue: RewritePolicyInformationDraft }>(panel).modelValue;
    panel.vm.$emit("update:modelValue", {
      ...draft,
      insurance_company_id: 5,
      policy_number: "COMM-CORE",
      named_insured_ids: [9, 7],
    });
    await flushPromises();
    select("rewrite-form-agreement").vm.$emit("update:modelValue", agreement.id);
    const declaration = wrapper.findComponent(RewriteCommercialBrokerDeclaration);
    expect(propsOf<{ broker: typeof broker }>(declaration).broker).toEqual(broker);
    expect(declaration.find("#commercial-broker-name").attributes("readonly")).toBeDefined();
    declaration.vm.$emit("update:modelValue", {
      applicant_since: "2020-03",
      new_business_to_office: false,
    });
    await flushPromises();
    await wrapper
      .findAllComponents(Tab)
      .find((tab) => tab.props("value") === "customer-information")!
      .trigger("click");
    const customer = wrapper.findComponent(RewriteCommercialCustomerInformation);
    expect(customer.text()).not.toContain("Broker Declaration");
    expect(propsOf<{ namedInsuredNames: string[] }>(customer).namedInsuredNames).toEqual([
      "Acme Ltd.",
      "Jane Person",
    ]);
    const data = propsOf<{ modelValue: RewriteCommercialContract }>(customer).modelValue;
    customer.vm.$emit("update:modelValue", {
      ...data,
      credit_consent: {
        ...data.credit_consent,
        received: true,
        first_name: "Jane",
        date_of_birth: "1980-03-02",
      },
    });
    await flushPromises();
    await wrapper
      .findAllComponents(Tab)
      .find((tab) => tab.props("value") === "operations")!
      .trigger("click");
    const operations = wrapper.findComponent(RewriteCommercialOperations);
    const operationsData = propsOf<{ modelValue: RewriteCommercialContract }>(
      operations,
    ).modelValue;
    operations.vm.$emit("update:modelValue", {
      ...operationsData,
      operations: { ...defaultCommercialOperations(), description: "Contractor operations" },
    });
    await flushPromises();
    await wrapper
      .findAllComponents(Tab)
      .find((tab) => tab.props("value") === "location-information")!
      .trigger("click");
    const location = defaultCommercialLocation();
    location.address.address1 = "18 Location Road";
    location.information.occupied_as = "Workshop";
    location.coverages.coverages.building = { included: true, limit: 500000 };
    const locationInformation = wrapper
      .findAllComponents(RewriteCommercialLocations)
      .find((component) => propsOf<{ mode: string }>(component).mode === "information")!;
    locationInformation.vm.$emit("update:modelValue", {
      ...propsOf<{ modelValue: RewriteCommercialContract }>(locationInformation).modelValue,
      locations: [location],
    });
    locationInformation.vm.$emit("update:selection", location.location_id);
    await flushPromises();
    await wrapper
      .findAllComponents(Tab)
      .find((tab) => tab.props("value") === "location-coverage")!
      .trigger("click");
    const locationCoverage = wrapper
      .findAllComponents(RewriteCommercialLocations)
      .find((component) => propsOf<{ mode: string }>(component).mode === "coverage")!;
    expect(propsOf<{ selection: string }>(locationCoverage).selection).toBe(location.location_id);
    expect(
      propsOf<{ modelValue: RewriteCommercialContract }>(locationCoverage).modelValue.locations,
    ).toEqual([location]);
    await wrapper
      .findAllComponents(Tab)
      .find((tab) => tab.props("value") === "non-location-coverages")!
      .trigger("click");
    const coverages = wrapper.findComponent(RewriteCommercialNonLocationCoverages);
    coverages.vm.$emit("update:modelValue", {
      ...propsOf<{ modelValue: RewriteCommercialContract }>(coverages).modelValue,
      non_location_coverages: {
        multi_peril: { contractors_equipment: { included: true, limit: 25000 } },
        crime: { social_engineering: { included: false, limit: 10000 } },
      },
    });
    await flushPromises();
    await wrapper
      .findAllComponents(Tab)
      .find((tab) => tab.props("value") === "liability")!
      .trigger("click");
    const liability = wrapper.findComponent(RewriteCommercialLiability);
    const coverageData = propsOf<{ modelValue: RewriteCommercialContract }>(liability).modelValue;
    liability.vm.$emit("update:modelValue", {
      ...coverageData,
      liability: {
        ...coverageData.liability!,
        coverages: { general_aggregate: { limit: 5000000 } },
      },
    });
    await flushPromises();
    await button("Save quote").trigger("click");
    await flushPromises();
    expect(mocks.create).toHaveBeenCalledWith(
      "123456",
      expect.objectContaining({
        contract_type: "commercial",
        named_insured_ids: [9, 7],
        contract_data: expect.objectContaining({
          commercial_schema_version: 1,
          broker_declaration: { applicant_since: "2020-03", new_business_to_office: false },
          credit_consent: expect.objectContaining({ received: true, date_of_birth: "1980-03-02" }),
          non_location_coverages: {
            multi_peril: { contractors_equipment: { included: true, limit: 25000 } },
            crime: { social_engineering: { included: false, limit: 10000 } },
          },
          liability: expect.objectContaining({
            coverages: { general_aggregate: { limit: 5000000 } },
          }),
          locations: [location],
          operations: expect.objectContaining({ description: "Contractor operations" }),
        }),
      }),
    );
    expect(mocks.lineForm).not.toHaveBeenCalled();
  });

  it("loads the separate commercial editor without resolving a builder form", async () => {
    mocks.quote.mockResolvedValue({
      ...renewalQuote,
      renewal_of_id: null,
      contract_type: "commercial",
      contract_data: defaultCommercialContract(),
    });
    await open("19", true);
    expect(mocks.lineForm).not.toHaveBeenCalled();
    expect(wrapper.findComponent(RewriteCommercialBrokerDeclaration).exists()).toBe(true);
    expect(wrapper.findAllComponents(Tab).map((tab) => tab.props("value"))).toEqual([
      "policy-information",
      "customer-information",
      "operations",
      "location-information",
      "location-coverage",
      "non-location-coverages",
      "liability",
    ]);
  });
  it("uses the shared policy-information panel and submits insurer, agreement, address and named insured data", async () => {
    await open();
    await chooseLine();

    expect(mocks.lineForm).toHaveBeenCalledExactlyOnceWith("123456", 2);
    const panel = wrapper.findComponent(RewritePolicyInformationPanel);
    expect(panel.exists()).toBe(true);
    expect(panel.text()).toContain("Jane Person");
    expect(panel.text()).toContain("Acme Ltd.");
    expect(panel.text()).not.toContain("Broker Contact");

    const draft = propsOf<{ modelValue: RewritePolicyInformationDraft }>(panel).modelValue;
    panel.vm.$emit("update:modelValue", {
      ...draft,
      policy_number: "COMM-100",
      insurance_company_id: 5,
      start_date: "2026-12-01",
      expiry_date: "2027-12-01",
      premium: 2400,
      named_insured_ids: [7, 9],
      mailing_same_as_account: false,
      mailing_address1: "20 Broker Street",
      mailing_city: "Ottawa",
      mailing_province: "ON",
      mailing_postal_code: "K1A 0A1",
    });
    await flushPromises();

    select("rewrite-form-agreement").vm.$emit("update:modelValue", agreement.id);
    await flushPromises();
    await button("Save quote").trigger("click");
    await flushPromises();

    expect(mocks.create).toHaveBeenCalledExactlyOnceWith(
      "123456",
      expect.objectContaining({
        insurance_company_id: 5,
        line_of_business_id: 2,
        commission_agreement_id: 10,
        start_date: "2026-12-01",
        expiry_date: "2027-12-01",
        named_insured_ids: [7, 9],
        policy_number: "COMM-100",
        premium: 2400,
        policy_information: {
          ...defaultRewritePolicyInformation(),
          mailing_same_as_account: false,
          mailing_address1: "20 Broker Street",
          mailing_city: "Ottawa",
          mailing_province: "ON",
          mailing_postal_code: "K1A 0A1",
        },
      }),
    );
  });

  it("confirms before replacing a form that already has answers", async () => {
    await open();
    await chooseLine();

    const editor = wrapper.findComponent(CoverageFormStub);
    editor.vm.$emit("update:modelValue", {
      ...contract,
      policy_answers: { liability: { aggregate: { limit: 1000000 } } },
    });
    await flushPromises();

    select("rewrite-form-line").vm.$emit("update:modelValue", 3);
    expect(mocks.confirm).toHaveBeenCalledExactlyOnceWith(
      expect.objectContaining({
        header: "Change line of business?",
        acceptLabel: "Change line",
      }),
    );
    expect(mocks.lineForm).toHaveBeenCalledExactlyOnceWith("123456", 2);

    mocks.confirm.mock.calls[0]![0].accept();
    await flushPromises();
    expect(mocks.lineForm).toHaveBeenCalledTimes(2);
    expect(mocks.lineForm).toHaveBeenLastCalledWith("123456", 3);
  });

  it("locks renewal identity while leaving expiry and premium editable", async () => {
    mocks.quote.mockResolvedValue(renewalQuote);
    await open("19");

    const panel = wrapper.findComponent(RewritePolicyInformationPanel);
    expect(propsOf<{ renewalIdentity: boolean }>(panel).renewalIdentity).toBe(true);
    expect(mocks.renewalOptions).toHaveBeenCalledExactlyOnceWith("123456", 8);
    expect(select("rewrite-form-line").props("disabled")).toBe(true);
    expect(select("rewrite-form-agreement").props("disabled")).toBe(true);
    expect(panel.findComponent(InputText).props("disabled")).toBe(true);
    const dates = panel.findAllComponents(DatePicker);
    expect(dates[0]!.props("disabled")).toBe(true);
    expect(dates[1]!.props("disabled")).toBe(false);
    expect(panel.findComponent(InputNumber).props("disabled")).toBe(false);
  });
});
