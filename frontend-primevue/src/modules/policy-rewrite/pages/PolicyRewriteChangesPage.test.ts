import { afterEach, beforeEach, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import ConfirmationService from "primevue/confirmationservice";
import Button from "primevue/button";
import Checkbox from "primevue/checkbox";
import Message from "primevue/message";
import InputText from "primevue/inputtext";
import InputNumber from "primevue/inputnumber";
import RadioButton from "primevue/radiobutton";
import Dialog from "primevue/dialog";
import Tab from "primevue/tab";
import RewriteContractDetails from "../components/RewriteContractDetails.vue";
import RewritePolicyInformationPanel from "../components/RewritePolicyInformationPanel.vue";
import DataTable from "primevue/datatable";
import { defineComponent, type PropType } from "vue";
import {
  defaultRewritePolicyInformation,
  defaultCommercialContract,
  defaultCommercialLocation,
  type RewriteCommercialContract,
  type PolicyRewriteChangeLetters,
  type PolicyRewriteQuote,
  type PolicyRewriteChange,
  type PolicyRewriteChanges,
  type PolicyRewriteQuoteInput,
  type PolicyRewriteFormBundle,
  type PolicyRewriteFormContract,
  type RewriteContractSnapshot,
  type RewritePolicyInformationDraft,
} from "@/services/policyRewriteApi";
import type { RewriteHomeContract } from "../services/homeReferenceApi";
import Page from "./PolicyRewriteChangesPage.vue";
import routes from "../router";
import { historyEffectiveDate } from "../services/transactionHistory";
import { snapshotChanges } from "../services/snapshotChanges";
import RewriteCommercialCustomerInformation from "../components/RewriteCommercialCustomerInformation.vue";
import RewriteCommercialNonLocationCoverages from "../components/RewriteCommercialNonLocationCoverages.vue";
import RewriteCommercialLiability from "../components/RewriteCommercialLiability.vue";
import RewriteCommercialLocations from "../components/RewriteCommercialLocations.vue";
import RewriteCommercialOperations from "../components/RewriteCommercialOperations.vue";
import RewriteCommercialBrokerDeclaration from "../components/RewriteCommercialBrokerDeclaration.vue";

const FormStub = defineComponent({
  name: "PolicyRewriteAutoQuoteForm",
  props: {
    quote: Object as PropType<PolicyRewriteQuote>,
    changeDraft: {
      type: Object as PropType<{
        effectiveDate?: string;
        save: (payload: PolicyRewriteQuoteInput) => Promise<void>;
        issue: (payload: PolicyRewriteQuoteInput) => Promise<void>;
      }>,
      required: true,
    },
  },
  emits: ["saved", "cancel", "busy"],
  template: "<div />",
});
const HomeFormStub = defineComponent({
  name: "RewriteHomeQuoteForm",
  props: {
    quote: Object as PropType<PolicyRewriteQuote<RewriteHomeContract>>,
    changeDraft: {
      type: Object as PropType<{
        save: (payload: PolicyRewriteQuoteInput<RewriteHomeContract>) => Promise<void>;
        issue: (payload: PolicyRewriteQuoteInput<RewriteHomeContract>) => Promise<void>;
      }>,
      required: true,
    },
  },
  emits: ["saved", "cancel", "busy"],
  template: "<div />",
});
const CoverageFormStub = defineComponent({
  name: "PolicyRewriteCoverageFormEditor",
  props: {
    form: Object,
    modelValue: Object,
    sourceContext: Object,
    readonly: Boolean,
  },
  emits: ["update:modelValue"],
  template: '<div data-testid="coverage-form-editor" />',
});
const mocks = vi.hoisted(() => ({
  account: vi.fn(),
  members: vi.fn(),
  quote: vi.fn(),
  formBundle: vi.fn(),
  list: vi.fn(),
  start: vi.fn(),
  update: vi.fn(),
  command: vi.fn(),
  finalize: vi.fn(),
  push: vi.fn(),
  title: vi.fn(),
}));
vi.mock("@/services/accountsApi", () => ({ accountsApi: { get: mocks.account } }));
vi.mock("@/services/membersApi", () => ({ membersApi: { listForAccount: mocks.members } }));
vi.mock("@/services/policyRewriteApi", async (original) => ({
  ...(await original<typeof import("@/services/policyRewriteApi")>()),
  policyRewriteApi: {
    getQuote: mocks.quote,
    getQuoteCoverageForm: mocks.formBundle,
    listChanges: mocks.list,
    startChange: mocks.start,
    updateChange: mocks.update,
    commandChange: mocks.command,
    finalizeChangeTransaction: mocks.finalize,
  },
}));
vi.mock("@/stores/tabs", () => ({ useTabStore: () => ({ setTitle: mocks.title }) }));
vi.mock("vue-router", () => ({
  useRouter: () => ({ push: mocks.push, currentRoute: { value: { fullPath: "/changes" } } }),
}));

function snapshot(): RewriteContractSnapshot {
  return {
    quote_id: 9,
    policy_number: "RW-9",
    insurance_company_id: 1,
    line_of_business_id: 2,
    start_date: "2026-12-01",
    expiry_date: "2027-12-01",
    premium: "6611",
    statement_month: null,
    named_insureds: [
      {
        member_id: 1,
        first_name: "Saved",
        last_name: "Insured",
        date_of_birth: null,
        company_name: null,
      },
    ],
    contract_data: {
      drivers: [],
      vehicles: [{ vehicle_key: "one", year: 2022, make: "Honda", model: "Civic", coverages: [] }],
    },
    policy_information: defaultRewritePolicyInformation(),
    resolved_addresses: {
      mailing: { address1: "Saved address" },
      risk: { address1: "Saved address" },
    },
    commission_basis: {
      company: { id: 1, name: "Saved insurer", label: null, rate: ".1250" },
      line_of_business: { id: 2, name: "Auto" },
      brokerage: { id: 1, agreement_id: 1, percentage: "10" },
      branch: { id: 2, percentage: "25" },
      agent: { id: 3, agreement_id: 3, percentage: "65", allow_chargeback: false },
      transaction_type: "NBS",
      effective_date: "2026-12-01",
    },
  };
}
function quote(): PolicyRewriteQuote {
  const saved = snapshot();
  return {
    ...saved,
    named_insureds: saved.named_insureds,
    policy_information: defaultRewritePolicyInformation(),
    premium: 6611,
    id: 9,
    version: 5,
    client_customer_code: "123456",
    status: "issued",
    coverage_type: "auto",
    insurance_company_name: "Saved insurer",
    line_of_business_name: "Auto",
    commission_agreement_id: 1,
    brokerage_branch_agreement_id: 1,
    user_commission_agreement_id: 3,
    brokerage_id: 1,
    branch_id: 2,
    writing_user_id: 3,
    notes: null,
    issued_at: "2026-11-06T15:00:00",
    created_at: null,
    updated_at: null,
    transaction: null,
  };
}
function homeContract(): RewriteHomeContract {
  return {
    schema_version: 2,
    locations: [
      {
        location_id: "home-1",
        policy_type: "homeowner",
        property: {
          risk_address: "11 Lake Road",
        } as RewriteHomeContract["locations"][number]["property"],
        coverages: [],
      },
    ],
  };
}
function homeSnapshot(): RewriteContractSnapshot<RewriteHomeContract> {
  return { ...snapshot(), contract_data: homeContract() };
}
function homeQuote(): PolicyRewriteQuote<RewriteHomeContract> {
  return {
    ...quote(),
    coverage_type: "home",
    line_of_business_name: "Home",
    contract_data: homeContract(),
  };
}
function formContract(): PolicyRewriteFormContract {
  return {
    schema_version: 1,
    form_id: 31,
    form_version: 2,
    policy_answers: { liability: { general: { limit: 1000000 } } },
    policy_specialty_pages: [],
    locations: [
      {
        location_id: "location-one",
        address: {
          address1: "18 Main Street",
          address2: null,
          city: "Ottawa",
          province: "ON",
          postal_code: "K1A 0A1",
        },
        answers: { building: { general: { construction: "Brick" } } },
        specialty_pages: [],
      },
    ],
  };
}
function formSnapshot(): RewriteContractSnapshot<PolicyRewriteFormContract> {
  return { ...snapshot(), contract_data: formContract() };
}
function formQuote(): PolicyRewriteQuote<PolicyRewriteFormContract> {
  return {
    ...quote(),
    coverage_type: "commercial",
    contract_type: "form",
    line_of_business_name: "Commercial Property",
    contract_data: formContract(),
  };
}
function formChange(): PolicyRewriteChange<PolicyRewriteFormContract> {
  return {
    ...change(),
    contract_snapshot: formSnapshot(),
  };
}
function formDetail(
  changes: PolicyRewriteChange<PolicyRewriteFormContract>[] = [],
): PolicyRewriteChanges<PolicyRewriteFormContract> {
  return {
    ...detail(),
    latest_contract: formSnapshot(),
    opening_contract: formSnapshot(),
    applicable_contract: formSnapshot(),
    changes,
  };
}
function formBundle(): PolicyRewriteFormBundle {
  return {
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
    contract_data: formContract(),
    quote_version: 5,
    quote_status: "issued",
  };
}
function change(
  status: PolicyRewriteChange["status"] = "draft",
  premium: number | null = 0,
): PolicyRewriteChange {
  const contract = snapshot();
  contract.contract_data.vehicles[0]!.make = "Toyota";
  return {
    id: 10,
    source_change_id: null,
    effective_at: "2027-01-01T15:30",
    status,
    premium,
    notes: "Saved change notes",
    contract_snapshot: contract,
    created_at: "2026-11-06T15:00:00Z",
    issued_at: status === "issued" ? "2026-11-06T15:30:00Z" : null,
    bound_at: null,
    reversed_at: null,
    reviewed: false,
    transactions:
      status === "draft"
        ? []
        : [
            {
              id: 20,
              transaction_type: "PCH",
              effective_date: "2027-01-01",
              premium,
              status: "pending",
              statement_month: null,
              gross_commission: null,
              brokerage_amount: null,
              branch_amount: null,
              agent_amount: null,
              reversal_of_id: null,
            },
          ],
  };
}
function homeChange(
  status: PolicyRewriteChange<RewriteHomeContract>["status"] = "draft",
): PolicyRewriteChange<RewriteHomeContract> {
  return { ...change(status), contract_snapshot: homeSnapshot() };
}
function detail(changes: PolicyRewriteChange[] = []): PolicyRewriteChanges {
  return {
    quote_id: 9,
    version: 5,
    latest_change_id: changes.find((row) => row.status === "issued")?.id ?? null,
    latest_contract: snapshot(),
    opening_contract: snapshot(),
    applicable_contract: snapshot(),
    as_of: "2026-11-06T20:00:00Z",
    net_term_premium: 6611,
    premium_complete: true,
    changes,
  };
}
function homeDetail(
  changes: PolicyRewriteChange<RewriteHomeContract>[] = [],
): PolicyRewriteChanges<RewriteHomeContract> {
  return {
    ...detail(),
    latest_contract: homeSnapshot(),
    opening_contract: homeSnapshot(),
    applicable_contract: homeSnapshot(),
    changes,
  };
}
let wrapper: VueWrapper;
let restoreClock: () => void;
beforeEach(() => {
  // VTU stamps trigger() events with Date.now() + 1 and Vue drops events stamped at or before the
  // time their listener was attached, so a backwards wall-clock step (seen on WSL2 under load)
  // silently swallows clicks. Keep the clock monotonic.
  const wallClock = Date.now.bind(Date);
  let latest = 0;
  const clock = vi.spyOn(Date, "now").mockImplementation(() => {
    latest = Math.max(latest, wallClock());
    return latest;
  });
  restoreClock = () => clock.mockRestore();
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
  mocks.account.mockResolvedValue({ customer_code: "123456", name: "Current account", version: 1 });
  mocks.members.mockResolvedValue([]);
  mocks.quote.mockResolvedValue(quote());
  mocks.formBundle.mockResolvedValue(formBundle());
  mocks.list.mockResolvedValue(detail());
  mocks.command.mockResolvedValue({ version: 5, change: { ...change(), reviewed: true } });
});
afterEach(() => {
  restoreClock();
  wrapper?.unmount();
  vi.resetAllMocks();
  vi.unstubAllGlobals();
});
async function open(changes: PolicyRewriteChange[] = [], newChange = false, changeId?: string) {
  mocks.list.mockResolvedValue(detail(changes));
  wrapper = mount(Page, {
    props: { customerCode: "123456", quoteId: "9", newChange, ...(changeId ? { changeId } : {}) },
    global: {
      plugins: [PrimeVue],
      stubs: {
        PolicyRewriteAutoQuoteForm: FormStub,
        RewriteHomeQuoteForm: HomeFormStub,
        PolicyRewriteCoverageFormEditor: CoverageFormStub,
        teleport: true,
      },
    },
  });
  await flushPromises();
  return wrapper;
}
async function openHome(changes: PolicyRewriteChange<RewriteHomeContract>[] = []) {
  mocks.quote.mockResolvedValue(homeQuote());
  mocks.list.mockResolvedValue(homeDetail(changes));
  wrapper = mount(Page, {
    props: { customerCode: "123456", quoteId: "9" },
    global: {
      plugins: [PrimeVue],
      stubs: {
        PolicyRewriteAutoQuoteForm: FormStub,
        RewriteHomeQuoteForm: HomeFormStub,
        PolicyRewriteCoverageFormEditor: CoverageFormStub,
        teleport: true,
      },
    },
  });
  await flushPromises();
  return wrapper;
}
async function openForm(changes: PolicyRewriteChange<PolicyRewriteFormContract>[] = []) {
  mocks.quote.mockResolvedValue(formQuote());
  mocks.list.mockResolvedValue(formDetail(changes));
  mocks.formBundle.mockResolvedValue(formBundle());
  wrapper = mount(Page, {
    props: { customerCode: "123456", quoteId: "9" },
    global: {
      plugins: [PrimeVue],
      stubs: {
        PolicyRewriteAutoQuoteForm: FormStub,
        RewriteHomeQuoteForm: HomeFormStub,
        PolicyRewriteCoverageFormEditor: CoverageFormStub,
        teleport: true,
      },
    },
  });
  await flushPromises();
  return wrapper;
}
function button(label: string) {
  return wrapper.findAllComponents(Button).find((row) => row.props().label === label)!;
}
function propsOf<T>(component: VueWrapper): T {
  return component.props() as T;
}
function dialog() {
  return wrapper.findAllComponents(Dialog).find((row) => row.props().visible)!;
}
async function openEditor() {
  expect(button("Edit draft").attributes("disabled")).toBeUndefined();
  button("Edit draft").vm.$emit("click");
  await flushPromises();
  await vi.waitFor(() => expect(wrapper.findComponent(FormStub).exists()).toBe(true));
}
async function readyToIssue(premium: number | null = 0) {
  const draft = change("draft", premium);
  draft.reviewed = true;
  mocks.command.mockResolvedValue({ version: 5, change: draft });
  await open([draft]);
  expect(button("Issue Change").attributes("disabled")).toBeUndefined();
  button("Issue Change").vm.$emit("click");
  await flushPromises();
  await vi.waitFor(() => expect(dialog()).toBeDefined());
  mocks.command.mockClear();
  return draft;
}

it("opens a focused new-change workflow without history or automatic draft creation", async () => {
  await open([change("issued")], true);
  expect(wrapper.find('[aria-label="Policy change history"]').exists()).toBe(false);
  expect(wrapper.find('[aria-label="Selected policy change"]').exists()).toBe(false);
  expect(wrapper.find('input[type="datetime-local"]').exists()).toBe(true);
  expect(button("Start policy change").exists()).toBe(true);
  expect(mocks.start).not.toHaveBeenCalled();
  mocks.start.mockResolvedValue({ version: 6, change: change() });
  await button("Start policy change").trigger("click");
  await flushPromises();
  expect(wrapper.findComponent(FormStub).exists()).toBe(true);
  expect(mocks.start).toHaveBeenCalledOnce();
  expect(wrapper.find('[aria-label="Policy change history"]').exists()).toBe(false);
});
it("routes to rewrite changes and starts an independent draft from saved coverage", async () => {
  await open();
  expect(typeof routes.find((route) => route.name === "policy-rewrite-auto-changes")?.props).toBe(
    "function",
  );
  expect(wrapper.text()).toContain("No change draft selected");
  mocks.start.mockResolvedValue({ version: 6, change: change() });
  await button("Start policy change").trigger("click");
  await flushPromises();
  expect(mocks.start).toHaveBeenCalledWith("123456", 9, 5, expect.stringContaining("T00:01"));
  const editor = wrapper.findComponent(FormStub);
  expect(editor.props().quote?.contract_data.vehicles[0]?.make).toBe("Toyota");
  expect(editor.props().quote?.premium).toBe(6611);
  expect(editor.props().changeDraft?.effectiveDate).toBe("2027-01-01");
  expect(mocks.command).not.toHaveBeenCalled();
});
it("routes Home changes through the shared lifecycle and saves the Home contract shape", async () => {
  const draft = homeChange();
  await openHome([draft]);
  expect(typeof routes.find((route) => route.name === "policy-rewrite-home-changes")?.props).toBe(
    "function",
  );
  expect(wrapper.text()).toContain("11 Lake Road");
  await button("Edit draft").trigger("click");
  await flushPromises();
  const editor = wrapper.findComponent(HomeFormStub);
  expect(editor.exists()).toBe(true);
  expect(editor.props("quote")?.contract_data.locations[0]?.policy_type).toBe("homeowner");

  const payload: PolicyRewriteQuoteInput<RewriteHomeContract> = {
    insurance_company_id: 1,
    line_of_business_id: 2,
    commission_agreement_id: 1,
    start_date: "2026-12-01",
    expiry_date: "2027-12-01",
    named_insured_ids: [1],
    contract_data: homeContract(),
    policy_information: defaultRewritePolicyInformation(),
    policy_number: "RW-9",
    premium: 6611,
    statement_month: null,
    notes: null,
  };
  mocks.update.mockResolvedValue({ version: 6, change: draft });
  await editor.props("changeDraft")!.save(payload);
  expect(mocks.update).toHaveBeenCalledExactlyOnceWith("123456", 9, 10, {
    version: 5,
    effective_at: "2027-01-01T15:30",
    premium: 0,
    notes: "Saved change notes",
    named_insured_ids: [1],
    contract_data: homeContract(),
    policy_information: defaultRewritePolicyInformation(),
  });

  mocks.update.mockResolvedValue({ version: 7, change: draft });
  mocks.command.mockResolvedValue({
    version: 7,
    change: { ...draft, reviewed: true },
  });
  await editor.props("changeDraft")!.issue(payload);
  editor.vm.$emit("saved", "issue");
  await flushPromises();
  expect(mocks.command).toHaveBeenCalledExactlyOnceWith("123456", 9, 10, "review", {
    version: 7,
  });
  expect(dialog().props("visible")).toBe(true);
});
it("routes form-backed commercial policies to location-aware change editing", async () => {
  const draft = formChange();
  await openForm([draft]);
  expect(mocks.formBundle).toHaveBeenCalledWith(9);
  expect(typeof routes.find((route) => route.name === "policy-rewrite-form-changes")?.props).toBe(
    "function",
  );
  const readonlyEditor = wrapper.findComponent(CoverageFormStub);
  expect(readonlyEditor.exists()).toBe(true);
  const readonlyContract = readonlyEditor.props("modelValue") as PolicyRewriteFormContract;
  expect(readonlyContract.locations[0]?.location_id).toBe("location-one");
  await button("Edit draft").trigger("click");
  await flushPromises();
  expect(wrapper.find('[data-testid="coverage-form-editor"]').exists()).toBe(true);
  expect(wrapper.findComponent(CoverageFormStub).props("readonly")).toBe(false);
  const policyInformation = wrapper.findComponent(RewritePolicyInformationPanel);
  const policyInformationProps = propsOf<{
    modelValue: RewritePolicyInformationDraft;
    lockedIdentity: boolean;
    hideRiskAddress: boolean;
  }>(policyInformation);
  const policyDraft = policyInformationProps.modelValue;
  expect(policyInformationProps.lockedIdentity).toBe(true);
  expect(policyInformationProps.hideRiskAddress).toBe(true);
  policyInformation.vm.$emit("update:modelValue", {
    ...policyDraft,
    named_insured_ids: [7],
    mailing_same_as_account: false,
    mailing_address1: "20 Broker Street",
    mailing_city: "Ottawa",
    mailing_province: "ON",
    mailing_postal_code: "K1A 0A1",
  });

  await flushPromises();

  mocks.update.mockResolvedValue({ version: 6, change: draft });
  await button("Save draft").trigger("click");
  await flushPromises();
  expect(mocks.update).toHaveBeenCalledExactlyOnceWith("123456", 9, 10, {
    version: 5,
    effective_at: "2027-01-01T15:30",
    premium: 0,
    notes: "Saved change notes",
    named_insured_ids: [7],
    contract_data: formContract(),
    policy_information: {
      ...defaultRewritePolicyInformation(),
      mailing_same_as_account: false,
      mailing_address1: "20 Broker Street",
      mailing_city: "Ottawa",
      mailing_province: "ON",
      mailing_postal_code: "K1A 0A1",
    },
  });
});
it("edits coded commercial declarations and customer answers through the shared change lifecycle", async () => {
  const contract = defaultCommercialContract();
  const commercialSnapshot = { ...snapshot(), contract_data: contract };
  const draft = { ...change(), contract_snapshot: commercialSnapshot };
  mocks.quote.mockResolvedValue({
    ...quote(),
    coverage_type: null,
    contract_type: "commercial",
    contract_data: contract,
  });
  mocks.list.mockResolvedValue({
    ...detail(),
    latest_contract: commercialSnapshot,
    opening_contract: commercialSnapshot,
    applicable_contract: commercialSnapshot,
    changes: [draft],
  });
  mocks.update.mockResolvedValue({ version: 6, change: draft });
  wrapper = mount(Page, {
    props: { customerCode: "123456", quoteId: "9" },
    global: {
      plugins: [PrimeVue, ConfirmationService],
      stubs: {
        PolicyRewriteAutoQuoteForm: FormStub,
        RewriteHomeQuoteForm: HomeFormStub,
        PolicyRewriteCoverageFormEditor: CoverageFormStub,
        teleport: true,
      },
    },
  });
  await flushPromises();
  expect(mocks.formBundle).not.toHaveBeenCalled();
  // Viewing a commercial change draft keeps the tabbed layout
  expect(wrapper.findAll('[role="tab"]').map((tab) => tab.text())).toEqual([
    "Policy Information",
    "Customer Information",
    "Operations",
    "Location Information",
    "Location Coverage",
    "Non-Location Coverages",
    "Liability",
    "Changes",
  ]);
  await button("Edit draft").trigger("click");
  await flushPromises();
  // Editing a commercial change draft also keeps the tabbed layout
  expect(wrapper.findAll('[role="tab"]').map((tab) => tab.text())).toEqual([
    "Policy Information",
    "Customer Information",
    "Operations",
    "Location Information",
    "Location Coverage",
    "Non-Location Coverages",
    "Liability",
    "Changes",
  ]);
  wrapper.findComponent(RewriteCommercialBrokerDeclaration).vm.$emit("update:modelValue", {
    applicant_since: "2019-08",
    new_business_to_office: false,
  });
  await flushPromises();
  const customer = wrapper.findComponent(RewriteCommercialCustomerInformation);
  customer.vm.$emit("update:modelValue", {
    ...contract,
    broker_declaration: { applicant_since: "2019-08", new_business_to_office: false },
    credit_consent: { ...contract.credit_consent, phone: "613-555-0101" },
  });
  await flushPromises();
  const coverages = wrapper.findComponent(RewriteCommercialNonLocationCoverages);
  const coverageData = propsOf<{ modelValue: RewriteCommercialContract }>(coverages).modelValue;
  coverages.vm.$emit("update:modelValue", {
    ...coverageData,
    non_location_coverages: {
      multi_peril: { installation_floater: { included: true, limit: 100000 } },
      crime: {},
    },
  });
  await flushPromises();
  const liability = wrapper.findComponent(RewriteCommercialLiability);
  const liabilityData = propsOf<{ modelValue: RewriteCommercialContract }>(liability).modelValue;
  liability.vm.$emit("update:modelValue", {
    ...liabilityData,
    liability: { ...liabilityData.liability!, commercial_liability_type: ["occurrence"] },
  });
  await flushPromises();
  const location = defaultCommercialLocation();
  location.information.occupied_as = "Workshop";
  location.coverages.coverages.building = { included: true, limit: 500000 };
  const locationEditor = wrapper.findComponent(RewriteCommercialLocations);
  locationEditor.vm.$emit("update:modelValue", {
    ...propsOf<{ modelValue: RewriteCommercialContract }>(locationEditor).modelValue,
    locations: [location],
  });
  await flushPromises();
  const operationsEditor = wrapper
    .findAllComponents(RewriteCommercialOperations)
    .find((component) => !propsOf<{ readonly: boolean }>(component).readonly)!;
  const operationsData = propsOf<{ modelValue: RewriteCommercialContract }>(
    operationsEditor,
  ).modelValue;
  operationsEditor.vm.$emit("update:modelValue", {
    ...operationsData,
    operations: { ...contract.operations!, description: "Updated business operations" },
  });
  await flushPromises();
  await button("Save draft").trigger("click");
  await flushPromises();
  expect(mocks.update).toHaveBeenCalledWith(
    "123456",
    9,
    10,
    expect.objectContaining({
      contract_data: expect.objectContaining({
        commercial_schema_version: 1,
        broker_declaration: { applicant_since: "2019-08", new_business_to_office: false },
        credit_consent: expect.objectContaining({ phone: "613-555-0101" }),
        non_location_coverages: {
          multi_peril: { installation_floater: { included: true, limit: 100000 } },
          crime: {},
        },
        liability: expect.objectContaining({ commercial_liability_type: ["occurrence"] }),
        locations: [location],
        operations: expect.objectContaining({ description: "Updated business operations" }),
      }),
    }),
  );
  expect(wrapper.findComponent(FormStub).exists()).toBe(false);
  expect(wrapper.findComponent(CoverageFormStub).exists()).toBe(false);
});
it("opens the requested saved draft directly in the editor without creating another draft", async () => {
  await open([change()], false, "10");
  expect(wrapper.findComponent(FormStub).exists()).toBe(true);
  expect(wrapper.findComponent(FormStub).props("quote")?.contract_data.vehicles[0]?.make).toBe(
    "Toyota",
  );
  expect(mocks.start).not.toHaveBeenCalled();
  expect(wrapper.findComponent(FormStub).vm.$slots["extra-tabs"]).toBeDefined();
  expect(wrapper.findComponent(FormStub).vm.$slots["extra-panels"]).toBeDefined();
});
it("rejects a withdrawn or invalid draft link without editing another record", async () => {
  await open([{ ...change(), status: "withdrawn", transactions: [] }], false, "10");
  expect(wrapper.text()).toContain("invalid or no longer available");
  expect(wrapper.findComponent(FormStub).exists()).toBe(false);
  expect(mocks.start).not.toHaveBeenCalled();
});
it("saves only editable contract fields and change metadata through the change command", async () => {
  const draft = change();
  await open([draft]);
  await openEditor();
  await flushPromises();
  mocks.update.mockResolvedValue({ version: 6, change: draft });
  const editor = wrapper.findComponent(FormStub);
  await editor.props().changeDraft!.save({
    insurance_company_id: 99,
    line_of_business_id: 99,
    commission_agreement_id: 99,
    start_date: "2000-01-01",
    expiry_date: "2001-01-01",
    premium: 999,
    named_insured_ids: [1],
    contract_data: draft.contract_snapshot.contract_data,
    policy_information: defaultRewritePolicyInformation(),
  });
  expect(mocks.update).toHaveBeenCalledWith("123456", 9, 10, {
    version: 5,
    effective_at: "2027-01-01T15:30",
    premium: 0,
    notes: "Saved change notes",
    named_insured_ids: [1],
    contract_data: draft.contract_snapshot.contract_data,
    policy_information: defaultRewritePolicyInformation(),
  });
});
it("saves review explicitly and shows before/after contract evidence", async () => {
  const draft = change();
  await open([draft]);
  expect(button("Issue Change").attributes("disabled")).toBeUndefined();
  expect(wrapper.text()).toContain("Honda");
  expect(wrapper.text()).toContain("Toyota");
  mocks.command.mockResolvedValue({ version: 5, change: { ...draft, reviewed: true } });
  await button("Issue Change").trigger("click");
  await flushPromises();
  expect(mocks.command).toHaveBeenCalledExactlyOnceWith("123456", 9, 10, "review", { version: 5 });
  expect(dialog().props("visible")).toBe(true);
  const comparison = wrapper.find('[aria-label="Auto contract changes"]');
  expect(comparison.text()).toContain("Honda");
  expect(comparison.text()).toContain("Toyota");
  expect(comparison.findAll("dt").map((field) => field.text())).not.toContain("Model");
  expect(comparison.findAll("dt").map((field) => field.text())).not.toContain("Year");
  expect(comparison.text()).not.toContain("Vehicle key");
  expect(comparison.text()).not.toContain("Coverages");
});

it("shows only the changed coverage field on the matching vehicle", () => {
  const before = {
    vehicles: [
      {
        vehicle_key: "one",
        make: "Honda",
        vin: "SAVEDVIN",
        coverages: [
          { coverage_code: "tpl", state: "included", limit_amount: "2000000", deductible: 0 },
        ],
      },
      { vehicle_key: "two", make: "Toyota", coverages: [] },
    ],
    drivers: [{ member_id: 1, first_name: "Saved", last_name: "Driver" }],
  };
  const after = structuredClone(before);
  after.vehicles[0]!.coverages[0]!.limit_amount = "3000000";
  expect(snapshotChanges(before, after)).toEqual({
    before: {
      vehicles: [
        { vehicle_key: "one", coverages: [{ coverage_code: "tpl", limit_amount: "2000000" }] },
      ],
    },
    after: {
      vehicles: [
        { vehicle_key: "one", coverages: [{ coverage_code: "tpl", limit_amount: "3000000" }] },
      ],
    },
  });
  expect(before.vehicles[0]!.coverages[0]!.limit_amount).toBe("2000000");
});

it("identifies added and removed vehicles without pairing them to unrelated items", () => {
  const retained = { vehicle_key: "one", make: "Honda" };
  const removed = { vehicle_key: "two", make: "Toyota" };
  const added = { vehicle_key: "three", make: "Ford" };
  expect(snapshotChanges([retained, removed], [added, retained])).toEqual({
    before: [removed, null],
    after: [null, added],
  });
  expect(snapshotChanges([retained, removed], [removed, retained])).toBeNull();
});

it("shows changed driver values while preserving zero, false and missing values", () => {
  expect(
    snapshotChanges(
      [{ member_id: 1, retired: false, years_licensed: 0, first_name: "Saved" }],
      [{ member_id: 1, retired: true, years_licensed: null, first_name: "Saved" }],
    ),
  ).toEqual({
    before: [{ member_id: 1, retired: false, years_licensed: 0 }],
    after: [{ member_id: 1, retired: true, years_licensed: null }],
  });
  expect(snapshotChanges({ first: 0, second: false }, { second: false, first: 0 })).toBeNull();
});

it("compares structured coverage notes by changed fields and preserves free text", () => {
  const before = { notes: '{"income_replacement":"400","funeral":"6000"}' };
  const after = { notes: '{"funeral":"6000","income_replacement":"800"}' };
  expect(snapshotChanges(before, after)).toEqual({
    before: { notes: { income_replacement: "400" } },
    after: { notes: { income_replacement: "800" } },
  });
  expect(snapshotChanges({ notes: "Old note" }, { notes: "New note" })).toEqual({
    before: { notes: "Old note" },
    after: { notes: "New note" },
  });
});

it("shows saved contract details and a separate Changes tab without a history table", async () => {
  const draft = change("draft", null);
  await open([draft]);
  expect(wrapper.find('[aria-label="Policy change history"]').exists()).toBe(false);
  expect(wrapper.findAllComponents(Tab).map((tab) => tab.props("value"))).toEqual([
    "policy-information",
    "drivers",
    "vehicles",
    "changes",
  ]);
  expect(wrapper.findComponent(RewriteContractDetails).props()).toMatchObject({
    snapshot: draft.contract_snapshot,
  });
  expect(wrapper.text()).toContain("Saved insurer");
  const comparison = wrapper.find('[aria-label="Auto contract changes"]');
  expect(comparison.isVisible()).toBe(false);
  await wrapper
    .findAllComponents(Tab)
    .find((tab) => tab.props("value") === "changes")!
    .trigger("click");
  await flushPromises();
  expect(comparison.isVisible()).toBe(true);
  expect(comparison.text()).toContain("2022 Honda Civic");
  expect(comparison.text()).toContain("2022 Toyota Civic");
  expect(comparison.text()).not.toContain("Vehicle key");
});

it("renders the saved driver and vehicle detail panels without internal vehicle keys", async () => {
  const draft = change();
  draft.contract_snapshot.contract_data.drivers = [
    {
      member_id: 1,
      first_name: "Saved",
      last_name: "Driver",
      gender: "Female",
      date_of_birth: "1990-04-03",
      licence_class: "G",
      licence_province: "ON",
      g2_date: "2010-04-03",
      retired: false,
      vehicle_assignments: [{ vehicle_key: "one", role: "principal" }],
      suspensions: [],
      convictions: [],
      claims: [],
      lapses: [],
    },
  ];
  await open([draft]);
  expect(wrapper.find('[aria-label="Policy change history"]').exists()).toBe(false);
  await wrapper
    .findAllComponents(Tab)
    .find((tab) => tab.props("value") === "drivers")!
    .trigger("click");
  await flushPromises();
  const drivers = wrapper
    .findAllComponents(DataTable)
    .find((table) => table.props("dataKey") === "member_id")!;
  drivers.vm.$emit("update:expandedRows", { "1": true });
  await flushPromises();
  expect(wrapper.find('[aria-label="Identity"]').text()).toContain("Saved");
  expect(wrapper.find('[aria-label="Licence Information"]').text()).toContain("G2 date");
  expect(wrapper.find('[aria-label="Insurance Information"]').exists()).toBe(true);
  expect(wrapper.find('[aria-label="Vehicle assignments"]').text()).toContain("2022 Toyota Civic");
  await wrapper
    .findAllComponents(Tab)
    .find((tab) => tab.props("value") === "vehicles")!
    .trigger("click");
  await flushPromises();
  const vehicles = wrapper
    .findAllComponents(DataTable)
    .find((table) => table.props("dataKey") === "vehicle_key")!;
  vehicles.vm.$emit("update:expandedRows", { one: true });
  await flushPromises();
  expect(wrapper.find('[aria-label="Vehicle Details"]').text()).toContain("2022 Toyota Civic");
  expect(wrapper.find('[aria-label="Ownership"]').exists()).toBe(true);
  expect(wrapper.find('[aria-label="Usage"]').exists()).toBe(true);
  await wrapper
    .findAllComponents(Tab)
    .find((tab) => tab.props("value") === "changes")!
    .trigger("click");
  await flushPromises();
  const comparison = wrapper.find('[aria-label="Auto contract changes"]');
  expect(comparison.text()).not.toContain("Vehicle key");
  expect(comparison.findAll("dd").map((value) => value.text())).not.toContain("one");
});

it("keeps financial transactions in their own tab with recorded zero values", async () => {
  const saved = change("issued", 0);
  saved.transactions[0]!.gross_commission = 0;
  saved.transactions[0]!.statement_month = "2027-01";
  await open([saved]);
  const financials = wrapper.find('[aria-label="Change financial transactions"]');
  expect(financials.isVisible()).toBe(false);
  await wrapper
    .findAllComponents(Tab)
    .find((tab) => tab.props("value") === "financials")!
    .trigger("click");
  await flushPromises();
  expect(financials.isVisible()).toBe(true);
  expect(financials.text()).toContain("$0.00");
  expect(financials.text()).toContain("2027-01");
});

it.each([
  ["00:01", "12:01 AM"],
  ["12:00", "12:00 PM"],
  ["15:30", "3:30 PM"],
  ["23:59", "11:59 PM"],
])("formats effective wall time %s as %s without a timezone suffix", (time, expected) => {
  expect(historyEffectiveDate(`2027-01-01T${time}`)).toBe(`Jan 1, 2027 ${expected}`);
});

it("prepares the editor change for issue with the saved version and opens confirmation without issuing", async () => {
  const draft = change();
  await open([draft]);
  await openEditor();
  const editor = wrapper.findComponent(FormStub);
  const payload: PolicyRewriteQuoteInput = {
    insurance_company_id: 1,
    line_of_business_id: 2,
    commission_agreement_id: 1,
    start_date: "2026-12-01",
    expiry_date: "2027-12-01",
    premium: 6611,
    named_insured_ids: [1],
    contract_data: draft.contract_snapshot.contract_data,
    policy_information: defaultRewritePolicyInformation(),
  };
  mocks.update.mockResolvedValue({ version: 6, change: draft });
  mocks.command.mockResolvedValue({ version: 7, change: { ...draft, reviewed: true } });
  editor.vm.$emit("busy", true);
  await editor.props().changeDraft!.issue(payload);
  expect(mocks.update.mock.calls[0]![3]).toMatchObject({ version: 5, premium: 0 });
  expect(mocks.command).toHaveBeenCalledExactlyOnceWith("123456", 9, 10, "review", { version: 6 });
  expect(mocks.update.mock.invocationCallOrder[0]).toBeLessThan(
    mocks.command.mock.invocationCallOrder[0]!,
  );
  editor.vm.$emit("saved", "issue");
  await flushPromises();
  expect(wrapper.findComponent(FormStub).exists()).toBe(false);
  expect(dialog().props().visible).toBe(true);
  expect(button("Issue policy change").attributes("disabled")).toBeDefined();
  dialog().findAllComponents(RadioButton)[0]!.vm.$emit("update:modelValue", "pending");
  await flushPromises();
  mocks.command.mockResolvedValue({ version: 8, change: change("issued") });
  await button("Issue policy change").trigger("click");
  await flushPromises();
  expect(mocks.command).toHaveBeenLastCalledWith("123456", 9, 10, "issue", {
    version: 7,
    financials: null,
    bound_at: null,
    generate_change_letter: true,
  });
});

it.each(["save", "review"] as const)(
  "keeps the editor open when issue preparation fails at %s",
  async (stage) => {
    const draft = change();
    await open([draft]);
    await openEditor();
    const editor = wrapper.findComponent(FormStub);
    const payload: PolicyRewriteQuoteInput = {
      insurance_company_id: 1,
      line_of_business_id: 2,
      commission_agreement_id: 1,
      start_date: "2026-12-01",
      expiry_date: "2027-12-01",
      premium: 6611,
      named_insured_ids: [1],
      contract_data: draft.contract_snapshot.contract_data,
    };
    mocks.update.mockResolvedValue({ version: 6, change: draft });
    if (stage === "save") mocks.update.mockRejectedValue(new Error("Save conflict"));
    else mocks.command.mockRejectedValue(new Error("Review conflict"));
    await expect(editor.props().changeDraft!.issue(payload)).rejects.toThrow(/conflict/);
    expect(wrapper.findComponent(FormStub).exists()).toBe(true);
    expect(wrapper.findAllComponents(Dialog).some((row) => row.props().visible)).toBe(false);
    if (stage === "save") expect(mocks.command).not.toHaveBeenCalled();
    else
      expect(mocks.command).toHaveBeenCalledExactlyOnceWith("123456", 9, 10, "review", {
        version: 6,
      });
  },
);
it("requires an explicit financial decision and issues unknown premium as pending", async () => {
  await readyToIssue(null);
  expect(button("Issue policy change").attributes("disabled")).toBeDefined();
  const choices = dialog().findAllComponents(RadioButton);
  expect(choices.every((radio) => radio.props().modelValue === "")).toBe(true);
  expect(choices[1]!.props().disabled).toBe(true);
  choices[0]!.vm.$emit("update:modelValue", "pending");
  await flushPromises();
  mocks.command.mockResolvedValue({ version: 6, change: change("issued", null) });
  await button("Issue policy change").trigger("click");
  await flushPromises();
  expect(mocks.command).toHaveBeenCalledExactlyOnceWith("123456", 9, 10, "issue", {
    version: 5,
    financials: null,
    bound_at: null,
    generate_change_letter: true,
  });
});
it("atomically finalizes a zero-premium change with its own month", async () => {
  await readyToIssue(0);
  dialog().findAllComponents(RadioButton)[1]!.vm.$emit("update:modelValue", "finalize");
  await flushPromises();
  const month = dialog()
    .findAllComponents(InputText)
    .find((input) => input.attributes("type") === "month")!;
  month.vm.$emit("update:modelValue", "2027-02");
  await flushPromises();
  mocks.command.mockResolvedValue({ version: 6, change: change("issued", 0) });
  await button("Issue policy change").trigger("click");
  await flushPromises();
  expect(mocks.command).toHaveBeenCalledWith("123456", 9, 10, "issue", {
    version: 5,
    financials: { statement_month: "2027-02" },
    bound_at: null,
    generate_change_letter: true,
  });
});
it("retains issue inputs on conflict and never retries automatically", async () => {
  await readyToIssue(0);
  dialog().findAllComponents(RadioButton)[0]!.vm.$emit("update:modelValue", "pending");
  await flushPromises();
  mocks.command.mockRejectedValue({
    response: { status: 409, data: { message: "Review the current version." } },
  });
  await button("Issue policy change").trigger("click");
  await flushPromises();
  expect(dialog().text()).toContain("Review the current version.");
  expect(dialog().findAllComponents(RadioButton)[0]!.props().modelValue).toBe("pending");
  expect(mocks.command).toHaveBeenCalledTimes(1);
  expect(mocks.list).toHaveBeenCalledTimes(1);
});
function warning() {
  return wrapper.findAllComponents(Message).find((row) => row.props().severity === "warn");
}
async function issuePending(documents?: PolicyRewriteChangeLetters) {
  dialog().findAllComponents(RadioButton)[0]!.vm.$emit("update:modelValue", "pending");
  await flushPromises();
  mocks.command.mockResolvedValue({
    version: 6,
    change: change("issued", 0),
    ...(documents ? { documents } : {}),
  });
  await button("Issue policy change").trigger("click");
  await flushPromises();
}
it("offers the change letter by default, with its condition, when issuing", async () => {
  await readyToIssue(0);
  const letter = dialog().findComponent(Checkbox);
  expect(letter.props().modelValue).toBe(true);
  expect(letter.props().binary).toBe(true);
  expect(dialog().text()).toContain("Generate change letter");
  expect(dialog().text()).toContain("only when a change letter template applies");
});
it("does not offer a change letter when reversing a change", async () => {
  await open([change("issued", null)]);
  await button("Reverse change").trigger("click");
  await flushPromises();
  await vi.waitFor(() => expect(dialog()).toBeDefined());
  expect(dialog().text()).toContain("does not cancel the policy");
  expect(dialog().findComponent(Checkbox).exists()).toBe(false);
  expect(dialog().text()).not.toContain("Generate change letter");
});
it("sends the opt-out when the change letter is unchecked", async () => {
  await readyToIssue(0);
  dialog().findComponent(Checkbox).vm.$emit("update:modelValue", false);
  await flushPromises();
  expect(dialog().findComponent(Checkbox).props().modelValue).toBe(false);
  await issuePending();
  expect(mocks.command).toHaveBeenCalledExactlyOnceWith("123456", 9, 10, "issue", {
    version: 5,
    financials: null,
    bound_at: null,
    generate_change_letter: false,
  });
});
it("turns the change letter back on each time the issue dialog opens", async () => {
  await readyToIssue(0);
  dialog().findComponent(Checkbox).vm.$emit("update:modelValue", false);
  await flushPromises();
  await button("Cancel").trigger("click");
  await flushPromises();
  expect(wrapper.findAllComponents(Dialog).some((row) => row.props().visible)).toBe(false);
  await button("Issue Change").trigger("click");
  await flushPromises();
  await vi.waitFor(() => expect(dialog()).toBeDefined());
  expect(dialog().findComponent(Checkbox).props().modelValue).toBe(true);
});
it("confirms a change letter that was added to the policy's Documents", async () => {
  await readyToIssue(0);
  mocks.list.mockResolvedValue(detail([change("issued", 0)]));
  await issuePending({
    generated: [{ template_id: 3, name: "Policy change letter", document_id: 41 }],
    skipped: [],
    failed: [],
  });
  expect(wrapper.text()).toContain(
    `Policy change issued. Its effective time and financial status are recorded separately. Change letter "Policy change letter" was added to the policy's Documents.`,
  );
  expect(warning()).toBeUndefined();
});
it("keeps the issued change and explains each letter that was skipped or failed", async () => {
  await readyToIssue(0);
  mocks.list.mockResolvedValue(detail([change("issued", 0)]));
  await issuePending({
    generated: [],
    skipped: [{ template_id: 4, name: "Reason letter", reason: "requires_inputs" }],
    failed: [{ template_id: 5, name: "Broken letter", message: "The template could not be read." }],
  });
  expect(wrapper.findAllComponents(Dialog).some((row) => row.props().visible)).toBe(false);
  expect(mocks.list).toHaveBeenCalledTimes(2);
  expect(wrapper.text()).toContain("Policy change issued.");
  expect(wrapper.text()).not.toContain("was added to the policy's Documents");
  const notice = warning()!;
  expect(notice.props().closable).toBe(false);
  expect(notice.findAll("li").map((row) => row.text())).toEqual([
    `"Reason letter" needs details entered for each letter, so it was not generated automatically.`,
    `Could not generate "Broken letter": The template could not be read.`,
  ]);
  expect(notice.text()).toContain(
    "Create any missing letters from the policy's Documents tab with Generate document.",
  );
});
it.each([
  ["no documents", undefined],
  ["no applicable letters", { generated: [], skipped: [], failed: [] }],
])("says nothing about letters when the response has %s", async (_name, documents) => {
  await readyToIssue(0);
  mocks.list.mockResolvedValue(detail([change("issued", 0)]));
  await issuePending(documents);
  expect(wrapper.text()).toContain("Policy change issued.");
  expect(wrapper.text()).not.toContain("change letter");
  expect(warning()).toBeUndefined();
});
it("replaces the letter warnings when financials are finalized afterwards", async () => {
  await readyToIssue(null);
  mocks.list.mockResolvedValue(detail([change("issued", null)]));
  await issuePending({
    generated: [],
    skipped: [{ template_id: 4, name: "Reason letter", reason: "time_limit" }],
    failed: [],
  });
  expect(warning()!.text()).toContain(
    `"Reason letter" was not generated because earlier letters took too long.`,
  );
  await button("Finalize financials").trigger("click");
  await flushPromises();
  dialog().findComponent(InputNumber).vm.$emit("update:modelValue", 100);
  dialog()
    .findAllComponents(InputText)
    .find((input) => input.attributes("type") === "month")!
    .vm.$emit("update:modelValue", "2027-02");
  await flushPromises();
  mocks.finalize.mockResolvedValue({ version: 7 });
  await button("Confirm financials").trigger("click");
  await flushPromises();
  expect(wrapper.text()).toContain("Financials finalized");
  expect(warning()).toBeUndefined();
});
it("clears the letter warnings when the next review starts and fails", async () => {
  const draft = change("draft", 0);
  draft.reviewed = true;
  await open([draft]);
  mocks.command.mockResolvedValue({ version: 5, change: draft });
  button("Issue Change").vm.$emit("click");
  await flushPromises();
  await vi.waitFor(() => expect(dialog()).toBeDefined());
  mocks.list.mockResolvedValue(detail([draft]));
  await issuePending({
    generated: [],
    skipped: [{ template_id: 4, name: "Reason letter", reason: "time_limit" }],
    failed: [],
  });
  expect(warning()).toBeDefined();
  mocks.command.mockRejectedValue(new Error("Review conflict"));
  await button("Issue Change").trigger("click");
  await flushPromises();
  expect(warning()).toBeUndefined();
  expect(wrapper.text()).toContain("Review conflict");
});
it("blocks a stale draft but keeps its contract available for reference", async () => {
  const draft = { ...change(), source_change_id: 99 };
  const source = { ...change("reversed"), id: 99, contract_snapshot: snapshot() };
  await open([draft, source]);
  expect(wrapper.text()).toContain("based on superseded coverage");
  expect(button("Edit draft").attributes("disabled")).toBeDefined();
  expect(button("Issue Change").attributes("disabled")).toBeDefined();
  expect(wrapper.text()).toContain("Toyota");
});
it("reverses coverage only after explicit confirmation and keeps unknown financials pending", async () => {
  const issued = change("issued", null);
  await open([issued]);
  await button("Reverse change").trigger("click");
  await flushPromises();
  expect(dialog().text()).toContain("does not cancel the policy");
  dialog().findAllComponents(RadioButton)[0]!.vm.$emit("update:modelValue", "pending");
  await flushPromises();
  mocks.command.mockResolvedValue({ version: 6, change: { ...issued, status: "reversed" } });
  await button("Confirm reversal").trigger("click");
  await flushPromises();
  expect(mocks.command).toHaveBeenCalledWith("123456", 9, 10, "reverse", {
    version: 5,
    financials: null,
  });
});
it("completes unknown insurer premium and month without changing contract evidence", async () => {
  await open([change("issued", null)]);
  await button("Finalize financials").trigger("click");
  await flushPromises();
  dialog().findComponent(InputNumber).vm.$emit("update:modelValue", -100.01);
  const monthInput = dialog()
    .findAllComponents(InputText)
    .find((input) => input.attributes("type") === "month")!;
  monthInput.vm.$emit("update:modelValue", "2027-02");
  await flushPromises();
  expect(dialog().findComponent(InputNumber).props().modelValue).toBe(-100.01);
  expect(monthInput.props().modelValue).toBe("2027-02");
  expect(button("Confirm financials").attributes("disabled")).toBeUndefined();
  mocks.finalize.mockResolvedValue({ version: 6 });
  await button("Confirm financials").trigger("click");
  await flushPromises();
  expect(mocks.finalize).toHaveBeenCalledWith("123456", 9, 20, {
    version: 5,
    premium: -100.01,
    statement_month: "2027-02",
  });
});
it("lets the user refresh an updated account address on a commercial policy change", async () => {
  const contract = defaultCommercialContract();
  const commercialSnapshot = {
    ...snapshot(),
    contract_data: contract,
    resolved_addresses: {
      mailing: {
        address1: "10 Saved Street",
        address2: null,
        city: "Toronto",
        province: "ON",
        postal_code: "M5V 1A1",
      },
      risk: {
        address1: "10 Saved Street",
        address2: null,
        city: "Toronto",
        province: "ON",
        postal_code: "M5V 1A1",
      },
    },
  };
  const draft = { ...change(), contract_snapshot: commercialSnapshot };
  mocks.account.mockResolvedValue({
    customer_code: "123456",
    active: true,
    address1: "99 Updated Account Ave",
    address2: null,
    city: "Ottawa",
    province: "ON",
    postal_code: "K1A 0B1",
  });
  mocks.quote.mockResolvedValue({
    ...quote(),
    coverage_type: null,
    contract_type: "commercial",
    contract_data: contract,
  });
  mocks.list.mockResolvedValue({
    quote_id: 9,
    version: 5,
    latest_change_id: null,
    latest_contract: commercialSnapshot,
    changes: [draft],
  });
  wrapper = mount(Page, {
    props: { customerCode: "123456", quoteId: "9" },
    global: {
      plugins: [PrimeVue],
      stubs: {
        PolicyRewriteAutoQuoteForm: true,
        RewriteHomeQuoteForm: true,
        PolicyRewriteCoverageFormEditor: true,
        RewriteCommercialBrokerDeclaration: true,
        RewriteCommercialCustomerInformation: true,
        RewriteCommercialOperations: true,
        RewriteCommercialNonLocationCoverages: true,
        RewriteCommercialLocations: true,
        RewriteCommercialLiability: true,
      },
    },
  });
  await flushPromises();
  await button("Edit draft").trigger("click");
  await flushPromises();

  expect(wrapper.text()).toContain("10 Saved Street");
  expect(wrapper.text()).toContain("99 Updated Account Ave");
  await button("Use updated account address").trigger("click");
  await flushPromises();

  mocks.update.mockResolvedValue({ version: 6, change: draft });
  await button("Save draft").trigger("click");
  await flushPromises();
  expect(mocks.update).toHaveBeenCalledExactlyOnceWith("123456", 9, 10, {
    version: 5,
    effective_at: "2027-01-01T15:30",
    premium: 0,
    notes: "Saved change notes",
    named_insured_ids: [1],
    contract_data: contract,
    policy_information: defaultRewritePolicyInformation(),
    refresh_account_address: true,
  });
});
