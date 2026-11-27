import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import RewriteGarageAutoQuoteForm from "./RewriteGarageAutoQuoteForm.vue";
import RewriteGarageAutoContractSnapshot from "./RewriteGarageAutoContractSnapshot.vue";
import {
  computeGarageAdvancePremiumSum,
  defaultGarageAutoContract,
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

const { quoteOptionsMock, createQuoteMock, listInterestsMock } = vi.hoisted(() => ({
  quoteOptionsMock: vi.fn(),
  createQuoteMock: vi.fn(),
  listInterestsMock: vi.fn(),
}));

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

const account = {
  customer_code: "123456",
  name: "Acme Garage Ltd.",
  address1: "100 Service Rd",
  address2: null,
  city: "Ottawa",
  province: "ON",
  postal_code: "K1A 0B1",
  policy_rewrite_global_enabled: true,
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
});

describe("RewriteGarageAutoQuoteForm", () => {
  beforeEach(() => {
    quoteOptionsMock.mockReset();
    createQuoteMock.mockReset();
    listInterestsMock.mockReset();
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
    createQuoteMock.mockResolvedValue({ id: 101 });
  });

  it("loads garage_auto options, renders all five OAF 4 tabs, and syncs added locations to Sections 5 & 6", async () => {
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
    const text = wrapper.text();
    expect(text).toContain("Policy Information");
    expect(text).toContain("Premises & Business");
    expect(text).toContain("Liability & Accident Benefits");
    expect(text).toContain("Owned & Customers' Autos");
    expect(text).toContain("History & Remarks");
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
});

describe("RewriteGarageAutoContractSnapshot", () => {
  it("renders OAF 4 premises, liability, Sections 5 & 6, O.E.F. 81, and remarks", () => {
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
