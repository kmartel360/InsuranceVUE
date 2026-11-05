import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Button from "primevue/button";
import Tab from "primevue/tab";
import InputNumber from "primevue/inputnumber";
import Select from "primevue/select";
import Tooltip from "primevue/tooltip";
import VehicleCard from "@/modules/auto-policy/components/VehicleCard.vue";
import DriverCard from "@/modules/auto-policy/components/DriverCard.vue";
import RewriteAutoCoverageEditor from "./RewriteAutoCoverageEditor.vue";
import type { Account, AccountMember } from "@/services/accountsApi";
import { mapRewriteAutoPdf, type PolicyRewriteQuote } from "@/services/policyRewriteApi";
import type { AppliedQuoteResult } from "@/services/autoPolicyApi";
import PolicyRewriteAutoQuoteForm from "./PolicyRewriteAutoQuoteForm.vue";

const mocks = vi.hoisted(() => ({
  options: vi.fn(),
  create: vi.fn(),
  update: vi.fn(),
  toast: vi.fn(),
  parsePdf: vi.fn(),
  linkMember: vi.fn(),
  getAccount: vi.fn(),
  listMembers: vi.fn(),
}));
vi.mock("@/services/policyRewriteApi", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/services/policyRewriteApi")>()),
  policyRewriteApi: {
    autoOptions: mocks.options,
    createAutoQuote: mocks.create,
    updateAutoQuote: mocks.update,
    parseAutoQuotePdf: mocks.parsePdf,
  },
}));
vi.mock("@/services/membersApi", () => ({
  membersApi: { linkToAccount: mocks.linkMember, listForAccount: mocks.listMembers },
}));
vi.mock("@/services/accountsApi", () => ({
  accountsApi: { get: mocks.getAccount },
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
const account: Account = {
  customer_code: "100001",
  customer_type: "personal",
  name: "Jane Doe",
  contact: null,
  phones: [],
  emails: [],
  primary_phone: null,
  primary_email: null,
  address1: null,
  address2: null,
  city: null,
  province: null,
  postal_code: null,
  notes: null,
  active: true,
  brokerage_id: 1,
  branch_id: 2,
  writing_user_id: 3,
  is_prospect: false,
  lifecycle_status: null,
  source: null,
  prospect_stage: null,
  do_not_solicit: false,
  follow_up_date: null,
  estimated_annual_premium: null,
  created_at: null,
  updated_at: null,
  version: 3,
  total_premium: null,
  total_premium_formatted: null,
  total_commission: null,
  total_commission_formatted: null,
};
async function open(quote?: PolicyRewriteQuote) {
  wrapper = mount(PolicyRewriteAutoQuoteForm, {
    props: { customerCode: "100001", members: [member], quote: quote ?? null, account },
    global: { plugins: [PrimeVue], directives: { tooltip: Tooltip }, stubs: { teleport: true } },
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
async function tab(value: string) {
  await wrapper
    .findAllComponents(Tab)
    .find((item) => item.props("value") === value)!
    .trigger("click");
  await flushPromises();
}

function pdfResult(): AppliedQuoteResult {
  return {
    insured_name: "Jane Doe",
    carrier: "Test insurer",
    effective_date: "2026-12-01",
    vehicles: [
      {
        year: 2025,
        make: "Toyota",
        model: "Camry",
        trim: "SE",
        vin: "12345678901234567",
        use_code: "commute",
        annual_km: 15000,
        class_rating: "1",
        liability_star: "6",
        collision_star: "6",
        vehicle_premium: 1200,
        coverages: [
          {
            coverage_code: "tpl",
            limit_amount: 2000000,
            deductible: 0,
            is_waived: false,
            endorsements: [],
          },
          {
            coverage_code: "accident_benefits",
            is_waived: false,
            endorsements: [],
            notes: '{"income_replacement":"600"}',
          },
          { coverage_code: "collision", deductible: 1000, is_waived: true, endorsements: [] },
          { coverage_code: "opcf44", is_waived: false, endorsements: [] },
        ],
        driver_roles: [{ name: "Jane Doe", role: "principal" }],
      },
    ],
    drivers: [
      {
        first_name: "Jane",
        last_name: "Doe",
        date_of_birth: "1990-02-01",
        gender: "female",
        marital_status: null,
        licence_number: "G1234",
        licence_province: "ON",
        licence_class: "G",
        g_date: "2010-03-01",
        g2_date: null,
        g1_date: null,
        role: "principal",
      },
    ],
  };
}
async function uploadPdf(result = pdfResult()) {
  mocks.parsePdf.mockResolvedValue(result);
  const file = new File(["test quote"], "quote.pdf", { type: "application/pdf" });
  const input = wrapper.find<HTMLInputElement>('input[type="file"]');
  Object.defineProperty(input.element, "files", { configurable: true, value: [file] });
  await input.trigger("change");
  await flushPromises();
  return file;
}

describe("Rewrite Auto quote workspace", () => {
  it("preserves the shared asset cards' legacy defaults", async () => {
    wrapper = mount(VehicleCard, {
      props: {
        modelValue: {
          year: 2025,
          make: "Honda",
          model: "Civic",
          ownership: "owned",
          coverages: [
            {
              coverage_code: "opcf_5a",
              is_waived: true,
              limit_amount: null,
              deductible: null,
              endorsements: [],
            },
          ],
        },
        index: 0,
      },
      global: { plugins: [PrimeVue], directives: { tooltip: Tooltip } },
    });
    expect(
      wrapper
        .findAllComponents(Button)
        .some((item) => item.props("icon") === "pi pi-arrow-right-arrow-left"),
    ).toBe(true);
    wrapper
      .findAllComponents(Select)
      .find((item) => item.props("options")?.some((option) => option.value === "leased"))!
      .vm.$emit("update:modelValue", "leased");
    await flushPromises();
    expect(wrapper.emitted("update:modelValue")?.[0]?.[0]).toMatchObject({
      ownership: "leased",
      coverages: [{ coverage_code: "opcf_5a", is_waived: false }],
    });
    wrapper.unmount();
    wrapper = mount(DriverCard, {
      props: { modelValue: { first_name: "Jane", last_name: "Doe" }, index: 0 },
      global: { plugins: [PrimeVue], directives: { tooltip: Tooltip } },
    });
    expect(wrapper.find('input[placeholder="Jane"]').attributes("readonly")).toBeUndefined();
    expect(
      wrapper.findAllComponents(Button).some((item) => item.props("icon") === "pi pi-search"),
    ).toBe(true);
    expect(
      wrapper.findAllComponents(Select).some((item) => item.props("options")?.includes("M2")),
    ).toBe(true);
  });

  it("uses production-style tabs without a stepper, dialog, or billing selector", async () => {
    await open();
    expect(wrapper.findAllComponents(Tab).map((item) => item.text())).toEqual([
      "Policy Information",
      "Drivers (1)",
      "Vehicles (1)",
      "Coverages",
      "Review",
    ]);
    expect(wrapper.find('[role="dialog"]').exists()).toBe(false);
    expect(wrapper.findAllComponents(Button).map((item) => item.props("label"))).not.toContain(
      "Next",
    );
    expect(wrapper.text()).not.toContain("Company bill");
    expect(wrapper.text()).not.toContain("Agency bill");
    await tab("vehicles");
    expect(wrapper.text()).toContain("Add Vehicle");
    await tab("drivers");
    expect(wrapper.text()).toContain("Add Driver");
    await tab("coverages");
    expect(wrapper.text()).toContain("Third Party Liability");
    await tab("drivers");
    expect(wrapper.text()).toContain("Add Driver");
  });

  it("preserves inputs across tabs and creates a rewrite quote without billing input", async () => {
    await open();
    await tab("vehicles");
    await wrapper.find('input[aria-label="Vehicle make"]').setValue("Honda");
    await wrapper.find('input[aria-label="Vehicle model"]').setValue("Civic");
    await tab("review");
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
    expect(mocks.create.mock.calls[0][1]).not.toHaveProperty("billing_type");
    expect(wrapper.emitted("saved")).toHaveLength(1);
  });

  it("updates with the loaded version and excludes server-only member snapshots", async () => {
    await open(existingQuote());
    await tab("policy-information");
    await wrapper.findAllComponents(InputNumber)[0].setValue(0);
    await tab("review");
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

  it("uses the production asset cards without legacy actions and retains extended fields on save", async () => {
    const quote = existingQuote();
    quote.auto_contract.vehicles[0]!.trim = "Touring";
    quote.auto_contract.vehicles[0]!.plate = "ABC123";
    quote.auto_contract.vehicles[0]!.coverages[0]!.endorsements = [
      { code: "CUSTOM", label: "Keep me" },
    ];
    await open(quote);
    await tab("vehicles");
    const card = wrapper.findComponent(VehicleCard);
    expect(
      card
        .findAllComponents(Button)
        .some((item) => item.props("icon") === "pi pi-arrow-right-arrow-left"),
    ).toBe(false);
    card.vm.$emit("update:modelValue", {
      ...quote.auto_contract.vehicles[0],
      ownership: "financed",
      purchase_price: 35000,
      purchase_date: "2026-10-01",
      lienholder_name: "Test lender",
      lienholder_city: "Ottawa",
      use_class: 35,
      is_commercial: true,
    });
    await flushPromises();
    await tab("drivers");
    const driver = wrapper.findComponent(DriverCard);
    expect(
      driver.findAllComponents(Button).some((item) => item.props("icon") === "pi pi-search"),
    ).toBe(false);
    expect(driver.find('input[placeholder="Jane"]').attributes("readonly")).toBeDefined();
    expect(
      driver.findAllComponents(Select).some((item) => item.props("options")?.includes("M2")),
    ).toBe(false);
    driver.vm.$emit("update:modelValue", {
      ...quote.auto_contract.drivers[0],
      first_name: "Jane",
      last_name: "Doe",
      occupation: "Teacher",
      retired: false,
      convictions: [{ id: "local-only", conviction_type: "Speeding", date: "", severity: "Minor" }],
      claims: [{ id: "claim-local", description: "Glass", date: "", at_fault: false }],
    });
    await flushPromises();
    await click("Save changes");
    expect(mocks.update, wrapper.text()).toHaveBeenCalledOnce();
    const payload = mocks.update.mock.calls[0][2];
    expect(payload.auto_contract.vehicles[0]).toMatchObject({
      trim: "Touring",
      plate: "ABC123",
      ownership: "financed",
      purchase_price: 35000,
      purchase_date: "2026-10-01",
      lienholder_name: "Test lender",
      lienholder_city: "Ottawa",
      is_commercial: true,
      use_class: 35,
    });
    expect(payload.auto_contract.vehicles[0].coverages[0].endorsements).toEqual([
      { code: "CUSTOM", label: "Keep me" },
      { code: "23A", label: "OPCF 23A – Lienholder Protection" },
    ]);
    expect(payload.auto_contract.drivers[0]).toMatchObject({
      member_id: 2,
      principal_vehicle_key: "vehicle-one",
      occupation: "Teacher",
      convictions: [{ conviction_type: "Speeding", date: null, severity: "Minor" }],
      claims: [{ description: "Glass", date: null, at_fault: false }],
    });
    expect(payload.auto_contract.drivers[0]).not.toHaveProperty("first_name");
    expect(payload.auto_contract.drivers[0]).not.toHaveProperty("member_snapshot");
  });

  it("persists coverage limits and endorsements through the coverage editor and review", async () => {
    await open(existingQuote());
    await tab("coverages");
    const editor = wrapper.findComponent(RewriteAutoCoverageEditor);
    editor.vm.$emit("update:vehicle", {
      ...existingQuote().auto_contract.vehicles[0],
      quoted_premium: 0,
      coverages: [
        {
          coverage_code: "tpl",
          state: "included",
          limit_amount: 5000000,
          deductible: null,
          endorsements: [{ code: "43", label: "Waiver of Depreciation", months: "48" }],
        },
        { coverage_code: "dcpd", state: "included", limit_amount: null, deductible: 0 },
      ],
    });
    await flushPromises();
    await tab("review");
    expect(wrapper.text()).toContain("Limit: $5,000,000");
    expect(wrapper.text()).toContain("Deductible: $0");
    expect(wrapper.text()).toContain("Waiver of Depreciation (48 months)");
    await click("Save changes");
    expect(mocks.update.mock.calls[0][2].auto_contract.vehicles[0]).toMatchObject({
      quoted_premium: 0,
      coverages: [
        {
          coverage_code: "tpl",
          state: "included",
          limit_amount: 5000000,
          endorsements: [{ code: "43", label: "Waiver of Depreciation", months: "48" }],
        },
        { coverage_code: "dcpd", state: "included", deductible: 0 },
      ],
    });
  });

  it("retains unsaved edits and the loaded version after a conflict", async () => {
    mocks.update.mockRejectedValue({
      response: { data: { message: "Reload and review this quote." } },
    });
    await open(existingQuote());
    await tab("review");
    await click("Save changes");
    expect(wrapper.text()).toContain("Reload and review this quote.");
    expect(wrapper.text()).toContain("Honda Civic");
    expect(wrapper.emitted("saved")).toBeUndefined();
    expect(mocks.update).toHaveBeenCalledTimes(1);
  });

  it("previews the PDF without saving, then populates dates, coverage states and matched drivers", async () => {
    await open(existingQuote());
    const file = await uploadPdf();
    expect(mocks.parsePdf).toHaveBeenCalledWith(file);
    expect(wrapper.text()).toContain("PDF import preview");
    await tab("review");
    expect(wrapper.text()).toContain("Honda Civic");
    expect(mocks.create).not.toHaveBeenCalled();
    expect(mocks.update).not.toHaveBeenCalled();
    expect(mocks.linkMember).not.toHaveBeenCalled();
    await click("Apply PDF import");
    expect(wrapper.text()).toContain("Toyota Camry");
    await click("Save changes");
    const payload = mocks.update.mock.calls[0][2];
    expect(payload).toEqual(
      expect.objectContaining({
        start_date: "2026-12-01",
        expiry_date: "2027-12-01",
        premium: 1200,
        named_insured_ids: [2],
        commission_agreement_id: 5,
        version: 7,
      }),
    );
    const vehicle = payload.auto_contract.vehicles[0];
    expect(vehicle.coverages).toContainEqual(
      expect.objectContaining({
        coverage_code: "tpl",
        state: "included",
        deductible: 0,
        endorsements: [{ code: "44", label: "Family Protection" }],
      }),
    );
    expect(vehicle.coverages).toContainEqual(
      expect.objectContaining({ coverage_code: "collision", state: "excluded" }),
    );
    expect(vehicle.coverages).toContainEqual(
      expect.objectContaining({ coverage_code: "comprehensive", state: "unknown" }),
    );
    expect(vehicle.coverages).toContainEqual(
      expect.objectContaining({
        coverage_code: "accident_benefits",
        notes: '{"income_replacement":"600"}',
      }),
    );
    expect(payload.auto_contract.drivers).toEqual([
      expect.objectContaining({
        member_id: 2,
        licence_number: "G1234",
        principal_vehicle_key: vehicle.vehicle_key,
      }),
    ]);
  });

  it("keeps all unmatched driver details until explicit account-member creation", async () => {
    await open();
    const result = pdfResult();
    result.drivers[0].first_name = "Alex";
    result.drivers[0].date_of_birth = "1992-03-04";
    result.vehicles[0].driver_roles[0].name = "Alex Doe";
    await uploadPdf(result);
    await click("Apply PDF import");
    await click("Save as Quote");
    expect(mocks.create).not.toHaveBeenCalled();
    expect(wrapper.text()).toContain("Imported driver: Alex Doe");
    expect(mocks.linkMember).not.toHaveBeenCalled();
    mocks.linkMember.mockResolvedValue({
      ...member,
      id: 8,
      first_name: "Alex",
      account_version: 4,
    });
    await click("Create and link member");
    expect(mocks.linkMember).toHaveBeenCalledWith("100001", {
      first_name: "Alex",
      last_name: "Doe",
      dob: "1992-03-04",
      member_type: "insured",
      is_primary: false,
      account_version: 3,
    });
    await click("Save as Quote");
    expect(mocks.create.mock.calls[0][1].auto_contract.drivers).toEqual([
      expect.objectContaining({
        member_id: 8,
        licence_number: "G1234",
        date_of_birth: "1992-03-04",
      }),
    ]);
  });

  it("can explicitly link an unmatched imported driver to an existing account member without creating one", async () => {
    await open();
    const result = pdfResult();
    result.drivers[0].first_name = "J.";
    await uploadPdf(result);
    await click("Apply PDF import");
    await tab("drivers");
    wrapper
      .findAllComponents(Select)
      .find((select) => select.props("placeholder") === "Select an account member")!
      .vm.$emit("update:modelValue", 2);
    await flushPromises();
    await click("Link driver");
    await click("Save as Quote");
    expect(mocks.linkMember).not.toHaveBeenCalled();
    expect(mocks.create.mock.calls[0][1].auto_contract.drivers[0].member_id).toBe(2);
  });

  it("preserves unmatched drivers and does not retry member creation after a version conflict", async () => {
    await open();
    const result = pdfResult();
    result.drivers[0].first_name = "Alex";
    await uploadPdf(result);
    await click("Apply PDF import");
    await tab("drivers");
    mocks.linkMember.mockRejectedValue({
      response: { status: 409, data: { message: "Account version conflict. Reload and review." } },
    });
    await click("Create and link member");
    expect(mocks.linkMember).toHaveBeenCalledTimes(1);
    expect(wrapper.text()).toContain("Account version conflict. Reload and review.");
    expect(wrapper.text()).toContain("Imported driver: Alex Doe");
    expect(mocks.create).not.toHaveBeenCalled();
    mocks.getAccount.mockRejectedValueOnce({
      response: { data: { message: "Account temporarily unavailable." } },
    });
    mocks.listMembers.mockResolvedValue([member]);
    await click("Reload account members");
    expect(wrapper.text()).toContain("Account temporarily unavailable.");
    expect(wrapper.text()).toContain("Imported driver: Alex Doe");
    expect(mocks.linkMember).toHaveBeenCalledTimes(1);
    mocks.getAccount.mockResolvedValue({ ...account, version: 5 });
    await click("Reload account members");
    expect(mocks.linkMember).toHaveBeenCalledTimes(1);
    expect(wrapper.text()).toContain("Imported driver: Alex Doe");
    mocks.linkMember.mockResolvedValue({
      ...member,
      id: 8,
      first_name: "Alex",
      account_version: 6,
    });
    await click("Create and link member");
    expect(mocks.linkMember.mock.calls[1][1].account_version).toBe(5);
    expect(wrapper.text()).not.toContain("Imported driver: Alex Doe");
  });

  it("leaves the draft unchanged and shows the parser's error when PDF extraction fails", async () => {
    await open(existingQuote());
    const input = wrapper.find<HTMLInputElement>('input[type="file"]');
    Object.defineProperty(input.element, "files", { value: [new File(["bad"], "bad.pdf")] });
    mocks.parsePdf.mockRejectedValue({
      response: { data: { error: "Could not recognize this PDF." } },
    });
    await input.trigger("change");
    await flushPromises();
    expect(wrapper.text()).toContain("Could not recognize this PDF.");
    expect(wrapper.text()).not.toContain("PDF import preview");
    await tab("review");
    expect(wrapper.text()).toContain("Honda Civic");
    expect(input.element.value).toBe("");
  });

  it("keeps the existing hidden billing value on edits without asking for it", async () => {
    const quote = existingQuote();
    quote.billing_type = "agency_bill";
    await open(quote);
    await click("Save changes");
    expect(mocks.update.mock.calls[0][2].billing_type).toBe("agency_bill");
    expect(wrapper.text()).not.toContain("Agency bill");
  });
});

describe("Rewrite PDF contract mapping", () => {
  it("does not mistake the first vehicle premium for a multi-vehicle total", () => {
    const result = pdfResult();
    result.vehicles.push({ ...result.vehicles[0], vehicle_premium: null });
    expect(mapRewriteAutoPdf(result, [member]).premium).toBeNull();
    result.vehicles[1].vehicle_premium = 800;
    expect(mapRewriteAutoPdf(result, [member]).premium).toBe(2000);
    result.vehicles.forEach((vehicle) => (vehicle.vehicle_premium = 0));
    expect(mapRewriteAutoPdf(result, [member]).premium).toBe(0);
  });

  it("does not auto-link ambiguous names or conflicting birth dates", () => {
    const result = pdfResult();
    expect(mapRewriteAutoPdf(result, [member, { ...member, id: 3 }]).unmatchedDrivers).toHaveLength(
      1,
    );
    expect(
      mapRewriteAutoPdf(result, [{ ...member, dob: "1991-01-01" }]).unmatchedDrivers,
    ).toHaveLength(1);
  });

  it("rejects unrecognized coverage instead of silently losing contract data", () => {
    const result = pdfResult();
    result.vehicles[0].coverages[0].coverage_code = "unsupported";
    expect(() => mapRewriteAutoPdf(result, [member])).toThrow("Unsupported imported coverage");
  });
});
