import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Button from "primevue/button";
import Step from "primevue/step";
import InputNumber from "primevue/inputnumber";
import type { AccountMember } from "@/services/accountsApi";
import type { PolicyRewriteQuote } from "@/services/policyRewriteApi";
import PolicyRewriteAutoQuoteForm from "./PolicyRewriteAutoQuoteForm.vue";

const mocks = vi.hoisted(() => ({
  options: vi.fn(),
  create: vi.fn(),
  update: vi.fn(),
  toast: vi.fn(),
}));
vi.mock("@/services/policyRewriteApi", () => ({
  policyRewriteApi: {
    autoOptions: mocks.options,
    createAutoQuote: mocks.create,
    updateAutoQuote: mocks.update,
  },
}));
vi.mock("primevue/usetoast", () => ({ useToast: () => ({ add: mocks.toast }) }));

const member: AccountMember = {
  id: 2,
  version: 1,
  customer_code: "100001",
  member_type: "insured",
  first_name: "Jane",
  last_name: "Doe",
  company_name: null,
  dob: "1990-02-01",
  relationship: null,
  phones: [],
  emails: [],
  addresses: [],
  is_primary: true,
  notes: null,
  google_contact_id: null,
  created_at: "",
  updated_at: "",
};
const agreement = {
  id: 5,
  insurance_company_id: 3,
  insurance_company_name: "Test insurer",
  line_of_business_id: 4,
  line_of_business_name: "Auto",
  label: "NBS",
  commission_rate: 0.1,
  eligible: true,
  eligibility_error: null,
};
function existingQuote(): PolicyRewriteQuote {
  return {
    id: 9,
    version: 7,
    client_customer_code: "100001",
    status: "quote",
    policy_number: "QUOTE-9",
    insurance_company_id: 3,
    insurance_company_name: "Test insurer",
    line_of_business_id: 4,
    line_of_business_name: "Auto",
    commission_agreement_id: 5,
    brokerage_branch_agreement_id: 6,
    user_commission_agreement_id: 7,
    brokerage_id: 1,
    branch_id: 2,
    writing_user_id: 3,
    start_date: "2026-11-05",
    expiry_date: "2027-11-05",
    premium: null,
    statement_month: null,
    billing_type: "company_bill",
    named_insureds: [
      {
        member_id: 2,
        first_name: "Jane",
        last_name: "Doe",
        company_name: null,
        date_of_birth: "1990-02-01",
      },
    ],
    auto_contract: {
      vehicles: [
        {
          vehicle_key: "vehicle-one",
          year: 2026,
          make: "Honda",
          model: "Civic",
          coverages: [
            { coverage_code: "tpl", state: "included", limit_amount: "2000000", endorsements: [] },
          ],
        },
      ],
      drivers: [
        {
          member_id: 2,
          role: "principal",
          principal_vehicle_key: "vehicle-one",
          member_snapshot: {
            first_name: "Jane",
            last_name: "Doe",
            company_name: null,
            date_of_birth: "1990-02-01",
          },
          claims: [{ date: "2024-01-01", at_fault: false, description: "Glass" }],
        },
      ],
    },
    commission_basis: {
      company: { id: 3, name: "Test insurer", rate: "0.1", label: "NBS" },
      line_of_business: { id: 4, name: "Auto" },
      brokerage: { agreement_id: 6, id: 1, percentage: "20" },
      branch: { id: 2, percentage: "30" },
      agent: { agreement_id: 7, id: 3, percentage: "50", allow_chargeback: true },
      transaction_type: "NBS",
      effective_date: "2026-11-05",
    },
    notes: null,
    issued_at: null,
    created_at: null,
    updated_at: null,
    transaction: null,
  };
}
let wrapper: VueWrapper;
beforeEach(() => {
  mocks.options.mockResolvedValue({ agreements: [agreement], auto_lines_of_business: [] });
  mocks.create.mockResolvedValue({});
  mocks.update.mockResolvedValue({});
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  );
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
async function open(quote?: PolicyRewriteQuote) {
  wrapper = mount(PolicyRewriteAutoQuoteForm, {
    props: { customerCode: "100001", members: [member], quote: quote ?? null },
    global: { plugins: [PrimeVue], stubs: { teleport: true } },
  });
  await flushPromises();
}
async function click(label: string) {
  await wrapper
    .findAllComponents(Button)
    .find((button) => button.props("label") === label)!
    .trigger("click");
  await flushPromises();
}
async function step(value: string) {
  await wrapper
    .findAllComponents(Step)
    .find((item) => item.props("value") === value)!
    .find("button")
    .trigger("click");
  await flushPromises();
}

describe("Rewrite Auto quote workspace", () => {
  it("uses the existing five-step Auto layout without a dialog", async () => {
    await open();
    expect(wrapper.findAllComponents(Step).map((item) => item.text())).toEqual([
      "0Policy Details",
      "1Vehicles",
      "2Drivers",
      "3Coverages",
      "4Review & Submit",
    ]);
    expect(wrapper.find('[role="dialog"]').exists()).toBe(false);
    await click("Next");
    expect(wrapper.text()).toContain("Add Vehicle");
    await click("Next");
    expect(wrapper.text()).toContain("Add Driver");
    await click("Next");
    expect(wrapper.text()).toContain("Third-party liability");
    await click("Previous");
    expect(wrapper.text()).toContain("Add Driver");
  });

  it("preserves inputs across steps and creates only a rewrite quote", async () => {
    await open();
    await step("1");
    await wrapper.find('input[aria-label="Vehicle make"]').setValue("Honda");
    await wrapper.find('input[aria-label="Vehicle model"]').setValue("Civic");
    await step("4");
    expect(wrapper.text()).toContain("Honda Civic");
    await click("Save as Quote");
    expect(mocks.create).toHaveBeenCalledWith(
      "100001",
      expect.objectContaining({
        commission_agreement_id: 5,
        premium: null,
        auto_contract: expect.objectContaining({
          vehicles: [expect.objectContaining({ make: "Honda", model: "Civic" })],
        }),
      }),
    );
    expect(mocks.update).not.toHaveBeenCalled();
    expect(wrapper.emitted("saved")).toHaveLength(1);
  });

  it("updates with the loaded version and excludes server-only member snapshots", async () => {
    await open(existingQuote());
    await step("0");
    await wrapper.findAllComponents(InputNumber)[0].setValue(0);
    await step("4");
    await click("Save changes");
    expect(mocks.update).toHaveBeenCalledWith(
      "100001",
      9,
      expect.objectContaining({
        version: 7,
        premium: 0,
      }),
    );
    expect(mocks.update.mock.calls[0][2].auto_contract.drivers[0]).not.toHaveProperty(
      "member_snapshot",
    );
    expect(mocks.create).not.toHaveBeenCalled();
  });

  it("retains unsaved edits and the loaded version after a conflict", async () => {
    mocks.update.mockRejectedValue({
      response: { data: { message: "Reload and review this quote." } },
    });
    await open(existingQuote());
    await step("4");
    await click("Save changes");
    expect(wrapper.text()).toContain("Reload and review this quote.");
    expect(wrapper.text()).toContain("Honda Civic");
    expect(wrapper.emitted("saved")).toBeUndefined();
    expect(mocks.update).toHaveBeenCalledTimes(1);
  });
});
