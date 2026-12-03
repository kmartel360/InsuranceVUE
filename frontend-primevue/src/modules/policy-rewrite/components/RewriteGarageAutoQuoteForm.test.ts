import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import RewriteGarageAutoQuoteForm from "./RewriteGarageAutoQuoteForm.vue";
import RewriteGarageAutoContractSnapshot from "./RewriteGarageAutoContractSnapshot.vue";
import {
  applyAutoOptionsToGarageAb,
  computeGarageAdvancePremiumSum,
  defaultGarageAutoContract,
  garageAbToAutoOptions,
  garageLocationLetter,
} from "../services/garageAutoContract";

class MockResizeObserver {
  observe() {}
  unobserve() {}
  disconnect() {}
}
vi.stubGlobal("ResizeObserver", MockResizeObserver);
vi.stubGlobal(
  "matchMedia",
  vi.fn(() => ({
    matches: false,
    media: "",
    onchange: null,
    addListener: vi.fn(),
    removeListener: vi.fn(),
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
    dispatchEvent: vi.fn(),
  })),
);

const { quoteOptionsMock, createQuoteMock, listInterestsMock, autoCatalogueMock } = vi.hoisted(
  () => ({
    quoteOptionsMock: vi.fn(),
    createQuoteMock: vi.fn(),
    listInterestsMock: vi.fn(),
    autoCatalogueMock: vi.fn(),
  }),
);

vi.mock("@/services/policyRewriteApi", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/services/policyRewriteApi")>();
  return {
    ...actual,
    policyRewriteApi: {
      ...actual.policyRewriteApi,
      quoteOptions: quoteOptionsMock,
      createQuote: createQuoteMock,
    },
  };
});

vi.mock("@/services/contactsApi", () => ({
  additionalInterestsApi: {
    list: listInterestsMock,
  },
}));

vi.mock("../services/autoCoverageCatalogueApi", () => ({
  autoCoverageCatalogueApi: {
    get: autoCatalogueMock,
  },
}));

const account = {
  customer_code: "123456",
  name: "Acme Garage Ltd.",
  address1: "100 Service Rd",
  address2: null,
  city: "Ottawa",
  province: "ON",
  postal_code: "K1A 0B1",
} as never;

const members = [
  {
    id: 42,
    member_type: "entity",
    company_name: "Acme Garage Ltd.",
    first_name: null,
    last_name: null,
    is_primary: true,
    is_active: true,
  },
] as never;

let wrapper: VueWrapper | undefined;

afterEach(() => {
  wrapper?.unmount();
  wrapper = undefined;
});

describe("garageAutoContract helpers", () => {
  it("computes location letters and advance premium sums", () => {
    expect(garageLocationLetter(0)).toBe("A");
    expect(garageLocationLetter(3)).toBe("D");
    expect(garageLocationLetter(26)).toBe("AA");

    const contract = defaultGarageAutoContract();
    expect(computeGarageAdvancePremiumSum(contract)).toBeNull();
    contract.section_1_liability.advance_premium = 2500;
    contract.section_2_accident_benefits.standard_advance_premium = 400;
    contract.section_5_owned_automobiles.location_coverages[0]!.advance_premium = 600.5;
    contract.endorsements.oef_77_advance_premium = 250;
    expect(computeGarageAdvancePremiumSum(contract)).toBe(3750.5);
  });

  it("round-trips Garage Auto Section 2 Accident Benefits with Ontario Auto options", () => {
    const contract = defaultGarageAutoContract();
    const ab = contract.section_2_accident_benefits;
    applyAutoOptionsToGarageAb(ab, {
      med_rehab_upgrade: "130k",
      med_rehab_catastrophic: true,
      income_replacement: "800",
      non_earner: "185",
      caregiver: "250_50",
      caregiver_condition: "impairment",
      lost_education: "15k",
      visitors_expenses: true,
      housekeeping: "100",
      housekeeping_condition: "catastrophic_only",
      personal_items: true,
      death_benefit: "50k_20k",
      funeral: "8000",
      dependant_care: "150",
      indexation: true,
      opcf48: false,
    });

    expect(ab.medical_rehab_attendant_care.option).toBe("130000");
    expect(ab.optional_catastrophic_impairment.included).toBe(true);
    expect(ab.income_replacement.weekly_limit).toBe(800);
    expect(ab.caregiver.condition).toBe("an_impairment");
    expect(ab.death.limit).toBe(50_000);
    expect(ab.funeral.limit).toBe(8_000);

    const roundTripped = garageAbToAutoOptions(ab);
    expect(roundTripped.med_rehab_upgrade).toBe("130k");
    expect(roundTripped.income_replacement).toBe("800");
    expect(roundTripped.caregiver_condition).toBe("impairment");
    expect(roundTripped.death_benefit).toBe("50k_20k");
    expect(roundTripped.funeral).toBe("8000");
    expect(roundTripped.indexation).toBe(true);
  });
});

describe("RewriteGarageAutoQuoteForm", () => {
  beforeEach(() => {
    quoteOptionsMock.mockReset();
    createQuoteMock.mockReset();
    listInterestsMock.mockReset();
    autoCatalogueMock.mockReset();
    quoteOptionsMock.mockResolvedValue({
      start_date: "2026-11-27",
      lines_of_business: [{ id: 9, name: "Garage Auto" }],
      agreements: [
        {
          id: 55,
          insurance_company_id: 7,
          insurance_company_name: "Northbridge",
          line_of_business_id: 9,
          line_of_business_name: "Garage Auto",
          label: "Standard Garage",
          commission_rate: 0.15,
          eligible: true,
          eligibility_error: null,
        },
      ],
    });
    autoCatalogueMock.mockResolvedValue({
      schema_version: 1,
      effective_date: "2026-11-27",
      period: "2026-07",
      ownership: "owned",
      coverages: [],
      benefits: [],
    });
    createQuoteMock.mockResolvedValue({ id: 101 });
  });

  it("loads garage_auto options and auto AB catalogue, uses single liability limit box, and renders O.E.F. 71/77/81", async () => {
    wrapper = mount(RewriteGarageAutoQuoteForm, {
      props: {
        customerCode: "123456",
        account,
        members,
      },
      global: {
        plugins: [PrimeVue],
        directives: { tooltip: () => {} },
      },
    });
    await flushPromises();

    expect(quoteOptionsMock).toHaveBeenCalledWith("123456", expect.any(String), "garage_auto");
    expect(autoCatalogueMock).toHaveBeenCalledWith(expect.any(String), "owned");
    const text = wrapper.text();
    expect(text).toContain("Policy Information");
    expect(text).toContain("Premises & Business");
    expect(text).toContain("Liability & Accident Benefits");
    expect(text).toContain("Owned & Customers' Autos");
    expect(text).toContain("History & Remarks");
    // Single Liability Limit box (no split BI / PD boxes) and no redundant Advance Premium boxes
    expect(text).toContain("Third Party Liability Limit");
    expect(text).not.toContain("Bodily Injury Limit");
    expect(text).not.toContain("Property Damage Limit");
    expect(text).not.toContain("Advance Premium");
    // Auto Accident Benefits editor dropdown labels
    expect(text).toContain("Medical, Rehab & Attendant Care");
    expect(text).toContain("Income Replacement");
    expect(text).toContain("Housekeeping & Home Maint.");
    // Endorsements
    expect(text).toContain("O.E.F. 71 — Excluding Owned Automobiles");
    expect(text).toContain("O.E.F. 77 — Liability for Comprehensive Damage to a Customer's Automobile");
    expect(text).toContain("O.E.F. 81 — Garage Family Protection Endorsement");

    const addLocationBtn = wrapper
      .findAll("button")
      .find((btn) => btn.text().includes("Add Location"));
    expect(addLocationBtn).toBeDefined();
    await addLocationBtn!.trigger("click");
    expect(wrapper.text()).toContain("Location (B)");
  });

  it("populates the recorded insurer commission agreement in edit mode and asset-correction mode", async () => {
    const savedQuote = {
      id: 202,
      version: 3,
      client_customer_code: "123456",
      status: "issued",
      policy_number: "704607131",
      insurance_company_id: 7,
      insurance_company_name: "Northbridge",
      line_of_business_id: 9,
      line_of_business_name: "Garage Auto",
      coverage_type: "garage_auto",
      contract_type: "garage_auto",
      commission_agreement_id: 88,
      brokerage_branch_agreement_id: null,
      user_commission_agreement_id: null,
      brokerage_id: 1,
      branch_id: 1,
      writing_user_id: 1,
      start_date: "2026-01-01",
      expiry_date: "2027-01-01",
      premium: 4200,
      statement_month: null,
      named_insureds: [{ member_id: 42, company_name: "Acme Garage Ltd.", first_name: null, last_name: null, date_of_birth: null }],
      contract_data: defaultGarageAutoContract(),
      commission_basis: {
        company: { id: 7, name: "Northbridge", rate: "0.15", label: "Garage Commercial" },
        line_of_business: { id: 9, name: "Garage Auto" },
        brokerage: { agreement_id: null, id: 1, percentage: "0" },
        branch: { id: 1, percentage: "0" },
        agent: { agreement_id: null, id: 1, percentage: "0", allow_chargeback: false },
        transaction_type: "NBS",
        effective_date: "2026-01-01",
      },
      notes: null,
      issued_at: "2026-01-01T00:00:00Z",
      created_at: "2026-01-01T00:00:00Z",
      updated_at: "2026-01-01T00:00:00Z",
      transaction: null,
    } as never;

    // 1. Asset correction / changeDraft mode (loadOptions is skipped)
    wrapper = mount(RewriteGarageAutoQuoteForm, {
      props: {
        customerCode: "123456",
        account,
        members,
        quote: savedQuote,
        changeDraft: { save: vi.fn() },
        assetCorrection: true,
      },
      global: {
        plugins: [PrimeVue],
        directives: { tooltip: () => {} },
      },
    });
    await flushPromises();
    expect(wrapper.text()).toContain("Garage Commercial · 15.00%");
    wrapper.unmount();

    // 2. Edit quote mode where quoteOptions does not return agreement 88 (e.g. RWL-only or legacy)
    wrapper = mount(RewriteGarageAutoQuoteForm, {
      props: {
        customerCode: "123456",
        account,
        members,
        quote: savedQuote,
      },
      global: {
        plugins: [PrimeVue],
        directives: { tooltip: () => {} },
      },
    });
    await flushPromises();
    expect(wrapper.text()).toContain("Garage Commercial · 15.00%");
  });

  it("navigates to owned-customers tab on Section 5 / OEF 81 validation failure", async () => {
    wrapper = mount(RewriteGarageAutoQuoteForm, {
      props: {
        customerCode: "123456",
        account,
        members,
      },
      global: {
        plugins: [PrimeVue],
        directives: { tooltip: () => {} },
      },
    });
    await flushPromises();

    const saveBtn = wrapper.findAll("button").find((btn) => btn.text().includes("Save as Quote"));
    expect(saveBtn).toBeDefined();
    const vm = wrapper.vm as unknown as {
      activeTab: string;
      agreementId: number | null;
      form: {
        contract: {
          section_5_owned_automobiles: { rating_basis: string; rating_basis_other: string | null };
          endorsements: {
            oef_81_included: boolean;
            oef_81_same_as_section_1: boolean;
            oef_81_limit: number | null;
          };
        };
      };
    };
    vm.agreementId = 55;
    await flushPromises();

    vm.activeTab = "policy-information";
    vm.form.contract.section_5_owned_automobiles.rating_basis = "other";
    vm.form.contract.section_5_owned_automobiles.rating_basis_other = "";
    await saveBtn!.trigger("click");
    await flushPromises();
    expect(vm.activeTab).toBe("owned-customers");
    expect(wrapper.text()).toContain("Section 5 rating basis");

    vm.activeTab = "policy-information";
    vm.form.contract.section_5_owned_automobiles.rating_basis = "monthly_average";
    vm.form.contract.endorsements.oef_81_included = true;
    vm.form.contract.endorsements.oef_81_same_as_section_1 = false;
    vm.form.contract.endorsements.oef_81_limit = null;
    await saveBtn!.trigger("click");
    await flushPromises();
    expect(vm.activeTab).toBe("owned-customers");
    expect(wrapper.text()).toContain("OEF 81 limit");
  });
});

describe("RewriteGarageAutoContractSnapshot", () => {
  it("renders OAF 4 premises, liability, Sections 5 & 6, O.E.F. 71/77/81, and remarks", () => {
    const contract = defaultGarageAutoContract();
    contract.locations[0]!.address1 = "100 Service Rd";
    contract.locations[0]!.city = "Ottawa";
    contract.locations[0]!.building = true;
    contract.business.business_types = ["repair_garage"];
    contract.business.estimated_total_payroll = 350000;
    contract.section_1_liability.inclusive_limit = 5_000_000;
    contract.endorsements.oef_71_included = true;
    contract.endorsements.oef_77_included = true;
    contract.endorsements.oef_77_deductible = 1_000;
    contract.remarks = [{ id: "r1", item_no: "5", text: "OPCF 77" }];

    wrapper = mount(RewriteGarageAutoContractSnapshot, {
      props: { contract },
      global: { plugins: [PrimeVue] },
    });

    const text = wrapper.text();
    expect(text).toContain("100 Service Rd");
    expect(text).toContain("Repair Garage");
    expect(text).toContain("$5,000,000");
    expect(text).toContain("O.E.F. 71");
    expect(text).toContain("O.E.F. 77");
    expect(text).toContain("OPCF 77");
  });
});
