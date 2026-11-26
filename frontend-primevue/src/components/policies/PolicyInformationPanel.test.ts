import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Button from "primevue/button";
import Select from "primevue/select";
import InputText from "primevue/inputtext";
import InputNumber from "primevue/inputnumber";
import DatePicker from "primevue/datepicker";
import PolicyInformationPanel from "./PolicyInformationPanel.vue";
import type { Policy } from "@/services/policiesApi";
import type { CompanyAgreement } from "@/services/commissionsApi";
import { defaultRewritePolicyInformation } from "@/services/policyRewriteApi";

const mocks = vi.hoisted(() => ({
  update: vi.fn(),
  setInsureds: vi.fn(),
  get: vi.fn(),
  list: vi.fn(),
  toast: vi.fn(),
  agreements: vi.fn(),
}));
vi.mock("@/services/policiesApi", () => ({
  policiesApi: { update: mocks.update, setInsureds: mocks.setInsureds, get: mocks.get },
}));
vi.mock("@/services/insuranceCompaniesApi", () => ({
  insuranceCompaniesApi: { list: mocks.list },
}));
vi.mock("primevue/usetoast", () => ({ useToast: () => ({ add: mocks.toast }) }));
vi.mock("@/services/commissionsApi", () => ({
  commissionsApi: { getAgreements: mocks.agreements },
}));

let wrapper: VueWrapper | undefined;

function policy(issued: boolean): Policy {
  return {
    id: 1,
    policy_number: "ORIGINAL",
    line_of_business: null,
    line_of_business_id: null,
    insurance_company: null,
    insurance_company_id: null,
    lob_coverage_type: null,
    coverage_template_id: null,
    start_date: "2026-01-01",
    expiry_date: "2027-01-01",
    is_renewal: false,
    term_type: "NBS",
    issued_at: issued ? "2026-01-01T12:00:00" : null,
    premium: "1000",
    latest_premium: "1200",
    is_active: true,
    policy_status: issued ? "active" : "pending",
    cancellation_date: null,
    commission_rate: "0.1",
    actual_commission: "100",
    commission_agreement_id: null,
    created_at: null,
    updated_at: null,
    version: 3,
  };
}

beforeEach(() => {
  mocks.list.mockResolvedValue([]);
  mocks.agreements.mockResolvedValue([]);
  mocks.setInsureds.mockResolvedValue({ added: [], failed: [] });
  vi.stubGlobal(
    "matchMedia",
    vi.fn().mockReturnValue({
      matches: false,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
    }),
  );
});
afterEach(() => {
  wrapper?.unmount();
  vi.resetAllMocks();
  vi.unstubAllGlobals();
});

async function open(issued: boolean, readonly = false) {
  const record = policy(issued);
  mocks.update.mockResolvedValue(record);
  mocks.get.mockResolvedValue(record);
  wrapper = mount(PolicyInformationPanel, {
    props: { policy: record, account: null, lineOfBusinessId: null, readonly },
    global: { plugins: [PrimeVue], directives: { tooltip: {} } },
  });
  await flushPromises();
  return wrapper;
}

async function save(page: VueWrapper) {
  await page
    .findAllComponents(Button)
    .find((item) => item.props("label") === "Save")!
    .trigger("click");
  await flushPromises();
}

describe("Policy edit boundaries", () => {
  it("supports controlled rewrite drafts without legacy policy, insured, or company requests", async () => {
    wrapper = mount(PolicyInformationPanel, {
      props: {
        policy: null,
        account: null,
        lineOfBusinessId: 1,
        companyChoices: [{ id: 2, name: "Eligible insurer" }],
        modelValue: {
          ...defaultRewritePolicyInformation(),
          policy_number: "RW-1",
          insurance_company_id: 2,
          start_date: "2026-01-01",
          expiry_date: "2027-01-01",
          premium: 0,
          named_insured_ids: [],
        },
      },
      global: { plugins: [PrimeVue], directives: { tooltip: {} } },
    });
    await flushPromises();
    expect(wrapper.text()).toContain("Policy Number");
    expect(wrapper.text()).not.toContain("Billing Type");
    await wrapper.findComponent(InputText).setValue("RW-EDITED");
    await flushPromises();
    expect(wrapper.emitted("update:modelValue")?.at(-1)?.[0]).toMatchObject({
      policy_number: "RW-EDITED",
      premium: 0,
      mailing_same_as_account: true,
    });
    await save(wrapper);
    expect(wrapper.emitted("save-draft")).toHaveLength(1);
    expect(mocks.update).not.toHaveBeenCalled();
    expect(mocks.setInsureds).not.toHaveBeenCalled();
    expect(mocks.get).not.toHaveBeenCalled();
    expect(mocks.list).not.toHaveBeenCalled();
    expect(mocks.agreements).not.toHaveBeenCalled();
  });

  it("allows issued number corrections without sending locked or derived inputs", async () => {
    const page = await open(true);
    const number = page.findComponent(InputText);
    expect(number.props("disabled")).toBe(false);
    await number.setValue("CORRECTED");
    expect(page.findAllComponents(Select).every((item) => item.props("disabled"))).toBe(true);
    expect(page.findComponent(InputNumber).props("disabled")).toBe(true);
    expect(page.findAllComponents(DatePicker).every((item) => item.props("disabled"))).toBe(true);
    await save(page);
    const payload = mocks.update.mock.calls[0]![1];
    expect(payload).toEqual(expect.objectContaining({ policy_number: "CORRECTED", version: 3 }));
    for (const key of [
      "premium",
      "latest_premium",
      "billing_type",
      "insurance_company_id",
      "start_date",
      "expiry_date",
      "actual_commission",
      "is_active",
      "policy_status",
      "term_type",
    ]) {
      expect(payload).not.toHaveProperty(key);
    }
    expect(page.emitted("saved")).toHaveLength(1);
  });

  it("keeps quote inputs editable and submits the quote baseline, not its derived premium", async () => {
    const page = await open(false);
    expect(page.findComponent(InputNumber).props("disabled")).toBe(false);
    await save(page);
    expect(mocks.update).toHaveBeenCalledWith(
      1,
      expect.objectContaining({
        policy_number: "ORIGINAL",
        premium: 1000,
        start_date: "2026-01-01",
        expiry_date: "2027-01-01",
      }),
    );
    expect(mocks.update.mock.calls[0]![1]).not.toHaveProperty("latest_premium");
    expect(mocks.update.mock.calls[0]![1]).not.toHaveProperty("billing_type");
    expect(page.text()).not.toContain("Billing Type");
  });

  it("explicitly clears stale commission context when a quote changes insurer", async () => {
    const page = await open(false);
    page.findComponent(Select).vm.$emit("update:modelValue", 42);
    await flushPromises();
    expect(page.text()).toContain("Changing the insurer clears");
    await save(page);
    expect(mocks.update).toHaveBeenCalledWith(
      1,
      expect.objectContaining({
        insurance_company_id: 42,
        commission_agreement_id: null,
        commission_rate: null,
      }),
    );
  });

  it("disables number editing and saving on read-only historical terms", async () => {
    const page = await open(true, true);
    expect(page.findComponent(InputText).props("disabled")).toBe(true);
    expect(page.findAllComponents(Button).some((item) => item.props("label") === "Save")).toBe(
      false,
    );
  });

  it("surfaces rejected edits without saving insureds or emitting success", async () => {
    const page = await open(true);
    mocks.update.mockRejectedValue(new Error("Edit rejected"));
    await save(page);
    expect(mocks.toast).toHaveBeenCalledWith(expect.objectContaining({ severity: "error" }));
    expect(mocks.setInsureds).not.toHaveBeenCalled();
    expect(page.emitted("saved")).toBeUndefined();
  });
});

const agreementRows: CompanyAgreement[] = [
  {
    id: 10,
    insurance_company_id: 7,
    insurance_company_name: null,
    line_of_business_id: 2,
    line_of_business_name: null,
    label: "Standard Auto",
    commission_rate: 0.1,
    commission_rate_percent: 10,
    effective_date: "2025-01-01",
    end_date: null,
    transaction_types: null,
    is_active: true,
    priority: 1,
    notes: null,
    created_at: "",
    updated_at: "",
    created_by: null,
  },
  {
    id: 11,
    insurance_company_id: 7,
    insurance_company_name: null,
    line_of_business_id: 2,
    line_of_business_name: null,
    label: "Preferred Auto",
    commission_rate: 0.15,
    commission_rate_percent: 15,
    effective_date: "2025-01-01",
    end_date: null,
    transaction_types: null,
    is_active: true,
    priority: 1,
    notes: null,
    created_at: "",
    updated_at: "",
    created_by: null,
  },
  {
    id: 12,
    insurance_company_id: 7,
    insurance_company_name: null,
    line_of_business_id: 2,
    line_of_business_name: null,
    label: "Expired",
    commission_rate: 0.2,
    commission_rate_percent: 20,
    effective_date: "2024-01-01",
    end_date: "2025-01-01",
    transaction_types: null,
    is_active: false,
    priority: 1,
    notes: null,
    created_at: "",
    updated_at: "",
    created_by: null,
  },
  {
    id: 13,
    insurance_company_id: 7,
    insurance_company_name: null,
    line_of_business_id: 2,
    line_of_business_name: null,
    label: "Future",
    commission_rate: 0.2,
    commission_rate_percent: 20,
    effective_date: "2027-01-01",
    end_date: null,
    transaction_types: null,
    is_active: false,
    priority: 1,
    notes: null,
    created_at: "",
    updated_at: "",
    created_by: null,
  },
];
function agreementSelect(page: VueWrapper) {
  return page
    .findAllComponents(Select)
    .find((select) => select.props("inputId") === "policy-agreement")!;
}
async function openAgreements(issued = false, wait = true) {
  const record = {
    ...policy(issued),
    insurance_company_id: 7,
    line_of_business_id: 2,
    commission_agreement_id: 10,
  };
  mocks.update.mockResolvedValue({ ...record, version: 4 });
  mocks.get.mockResolvedValue(record);
  wrapper = mount(PolicyInformationPanel, {
    props: {
      policy: record,
      account: null,
      lineOfBusinessId: 2,
      companyChoices: [
        { id: 7, name: "Insurer One" },
        { id: 8, name: "Insurer Two" },
      ],
    },
    global: { plugins: [PrimeVue], directives: { tooltip: {} } },
  });
  if (wait) await flushPromises();
  return wrapper;
}

describe("saved-policy insurance agreements", () => {
  it("keeps compact layout opt-in and groups policy fields, insureds and addresses", async () => {
    const page = await openAgreements();
    expect(page.find(".policy-information-compact").exists()).toBe(false);
    await page.setProps({ compact: true });
    expect(page.find(".policy-information-compact").exists()).toBe(true);
    expect(page.find(".policy-details-fields").text()).toContain("Insurance Agreement");
    expect(page.find(".policy-details-fields").text()).toContain("Premium");
    expect(page.find(".policy-people-pane").text()).toContain("Named Insureds");
    expect(page.find(".policy-address-fields").text()).toContain("Mailing address same as account");
    expect(page.find(".policy-address-fields").text()).toContain(
      "Risk address same as mailing address",
    );
    expect(page.emitted("update:modelValue")).toBeUndefined();
    expect(mocks.update).not.toHaveBeenCalled();
  });

  it("retains the saved agreement and saves a replacement together with its rate", async () => {
    mocks.agreements.mockResolvedValue(agreementRows);
    const page = await openAgreements();
    const select = agreementSelect(page);
    expect(select.props("modelValue")).toBe(10);
    expect(select.props("options")!.map((row: { id: number }) => row.id)).toEqual([10, 11]);
    expect(mocks.agreements).toHaveBeenCalledWith({
      insurance_company_id: 7,
      line_of_business_id: 2,
    });
    expect(mocks.update).not.toHaveBeenCalled();
    select.vm.$emit("update:modelValue", 11);
    await flushPromises();
    await save(page);
    expect(mocks.update).toHaveBeenCalledWith(
      1,
      expect.objectContaining({ commission_agreement_id: 11, commission_rate: 0.15, version: 3 }),
    );
  });

  it("clears stale agreement context when the effective date changes", async () => {
    mocks.agreements.mockResolvedValue(agreementRows);
    const page = await openAgreements();
    page.findComponent(DatePicker).vm.$emit("update:modelValue", new Date(2028, 0, 1));
    await flushPromises();
    expect(agreementSelect(page).props("modelValue")).toBeNull();
    await save(page);
    expect(mocks.update).toHaveBeenCalledWith(
      1,
      expect.objectContaining({
        start_date: "2028-01-01",
        commission_agreement_id: null,
        commission_rate: null,
      }),
    );
  });

  it("ignores an older insurer response and never carries its agreement to the replacement insurer", async () => {
    let resolveOld!: (rows: CompanyAgreement[]) => void;
    const pending = new Promise<CompanyAgreement[]>((resolve) => {
      resolveOld = resolve;
    });
    mocks.agreements.mockImplementation((params: { insurance_company_id?: number }) =>
      params.insurance_company_id === 7
        ? pending
        : Promise.resolve([{ ...agreementRows[0]!, id: 20, insurance_company_id: 8 }]),
    );
    const page = await openAgreements(false, false);
    expect(agreementSelect(page).props("loading")).toBe(true);
    page.findComponent(Select).vm.$emit("update:modelValue", 8);
    await flushPromises();
    resolveOld(agreementRows);
    await flushPromises();
    expect(agreementSelect(page).props("modelValue")).toBeNull();
    expect(
      agreementSelect(page)
        .props("options")!
        .map((row: { id: number }) => row.id),
    ).toEqual([20]);
    agreementSelect(page).vm.$emit("update:modelValue", 20);
    await flushPromises();
    await save(page);
    expect(mocks.update).toHaveBeenCalledWith(
      1,
      expect.objectContaining({
        insurance_company_id: 8,
        commission_agreement_id: 20,
        commission_rate: 0.1,
      }),
    );
  });

  it("blocks saves after loading fails and supports retry without losing the recorded agreement", async () => {
    mocks.agreements.mockRejectedValueOnce(new Error("Offline")).mockResolvedValue(agreementRows);
    const page = await openAgreements();
    expect(page.get('[role="alert"]').text()).toContain("Could not load");
    expect(
      page
        .findAllComponents(Button)
        .find((button) => button.props("label") === "Save")!
        .attributes("disabled"),
    ).toBeDefined();
    await save(page);
    expect(mocks.update).not.toHaveBeenCalled();
    await page
      .findAllComponents(Button)
      .find((button) => button.props("label") === "Retry agreements")!
      .trigger("click");
    await flushPromises();
    expect(agreementSelect(page).props("modelValue")).toBe(10);
    expect(page.find('[role="alert"]').exists()).toBe(false);
    await save(page);
    expect(mocks.update.mock.calls[0]![1]).not.toHaveProperty("commission_agreement_id");
  });

  it("shows a recorded out-of-date agreement without replacing it or changing issued commission context", async () => {
    mocks.agreements.mockResolvedValue([{ ...agreementRows[0]!, end_date: "2025-01-01" }]);
    const page = await openAgreements(true);
    const select = agreementSelect(page);
    expect(select.props("modelValue")).toBe(10);
    expect(select.props("disabled")).toBe(true);
    expect(select.props("options")![0]).toMatchObject({ id: 10, disabled: true });
    await save(page);
    expect(mocks.update.mock.calls[0]![1]).not.toHaveProperty("commission_agreement_id");
    expect(mocks.update.mock.calls[0]![1]).not.toHaveProperty("commission_rate");
  });
});
