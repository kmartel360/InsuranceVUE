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
import { defaultRewritePolicyInformation } from "@/services/policyRewriteApi";

const mocks = vi.hoisted(() => ({
  update: vi.fn(),
  setInsureds: vi.fn(),
  get: vi.fn(),
  list: vi.fn(),
  toast: vi.fn(),
}));
vi.mock("@/services/policiesApi", () => ({
  policiesApi: { update: mocks.update, setInsureds: mocks.setInsureds, get: mocks.get },
}));
vi.mock("@/services/insuranceCompaniesApi", () => ({
  insuranceCompaniesApi: { list: mocks.list },
}));
vi.mock("primevue/usetoast", () => ({ useToast: () => ({ add: mocks.toast }) }));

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
    billing_type: "company_bill",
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
        hideBilling: true,
        companyChoices: [{ id: 2, name: "Eligible insurer" }],
        modelValue: {
          ...defaultRewritePolicyInformation(),
          policy_number: "RW-1",
          billing_type: "company_bill",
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
        billing_type: "company_bill",
        start_date: "2026-01-01",
        expiry_date: "2027-01-01",
      }),
    );
    expect(mocks.update.mock.calls[0]![1]).not.toHaveProperty("latest_premium");
  });

  it("explicitly clears stale commission context when a quote changes insurer", async () => {
    const page = await open(false);
    page.findAllComponents(Select)[1]!.vm.$emit("update:modelValue", 42);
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
