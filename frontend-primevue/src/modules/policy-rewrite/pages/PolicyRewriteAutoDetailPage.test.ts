import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Button from "primevue/button";
import Select from "primevue/select";
import PolicyRewriteAutoDetailPage from "./PolicyRewriteAutoDetailPage.vue";
import type {
  PolicyRewriteRevisionDetail,
  RewriteContractSnapshot,
} from "@/services/policyRewriteApi";
import routes from "../router";

const mocks = vi.hoisted(() => ({ get: vi.fn(), push: vi.fn(), title: vi.fn() }));
vi.mock("@/services/policyRewriteApi", async (original) => ({
  ...(await original<typeof import("@/services/policyRewriteApi")>()),
  policyRewriteApi: { getAutoRevisions: mocks.get },
}));
vi.mock("@/stores/tabs", () => ({ useTabStore: () => ({ setTitle: mocks.title }) }));
vi.mock("vue-router", () => ({
  useRouter: () => ({
    push: mocks.push,
    currentRoute: { value: { fullPath: "/accounts/123456/policy-rewrite/auto-quotes/9" } },
  }),
}));

const snapshot: RewriteContractSnapshot = {
  quote_id: 9,
  policy_number: "RW-AUTO-9",
  insurance_company_id: 1,
  line_of_business_id: 2,
  start_date: "2026-12-01",
  expiry_date: "2027-12-01",
  premium: "0.00",
  statement_month: null,
  named_insureds: [
    {
      member_id: 7,
      company_name: null,
      first_name: "Saved",
      last_name: "Insured",
      date_of_birth: null,
    },
  ],
  auto_contract: {
    vehicles: [
      {
        vehicle_key: "car-1",
        year: 2022,
        make: "Honda",
        model: "Civic",
        business_km: null,
        coverages: [
          { coverage_code: "tpl", state: "included", limit_amount: "2000000", deductible: "0.00" },
          { coverage_code: "opcf_5a", state: "excluded" },
          { coverage_code: "collision", state: "unknown" },
          {
            coverage_code: "accident_benefits",
            state: "included",
            notes: '{"dependant_care":"none","income_replacement":"800"}',
          },
        ],
      },
    ],
    drivers: [
      {
        member_id: 7,
        first_name: "Saved",
        last_name: "Driver",
        role: "principal",
        principal_vehicle_key: "car-1",
        vehicle_assignments: [{ vehicle_key: "car-1", role: "principal" }],
        suspensions: [{ date: "2025-01-01", duration_months: 0 }],
        claims: [{ at_fault: false, description: "Saved claim", payments: { collision: 0 } }],
        convictions: [],
        lapses: [],
      },
    ],
  },
  policy_information: {},
  resolved_addresses: {
    mailing: { address1: "10 Saved Street", city: "Ottawa" },
    risk: { address1: "20 Saved Risk Road", city: "Toronto" },
  },
  commission_basis: {
    company: { id: 1, name: "Saved Insurer", rate: "12.5", label: "Saved agreement" },
    line_of_business: { id: 2, name: "Personal Auto" },
    brokerage: { agreement_id: 3, id: 4, percentage: "20" },
    branch: { id: 5, percentage: "80" },
    agent: { agreement_id: 6, id: 7, percentage: "50", allow_chargeback: false },
    transaction_type: "NBS",
    effective_date: "2026-12-01",
  },
};
function fixture(): PolicyRewriteRevisionDetail {
  return {
    quote_id: 9,
    version: 5,
    status: "issued",
    issued_at: "2026-11-06T15:00:00",
    transaction: {
      id: 1,
      transaction_type: "NBS",
      effective_date: "2026-12-01",
      premium: 0,
      statement_month: null,
      status: "pending",
      gross_commission: null,
      brokerage_amount: null,
      branch_amount: null,
      agent_amount: null,
    },
    revisions: [
      {
        id: 12,
        quote_version: 4,
        revision_type: "issue",
        created_at: "2026-11-06T15:00:00",
        created_by_user_id: 2,
        contract_snapshot: structuredClone(snapshot),
      },
      {
        id: 11,
        quote_version: 4,
        revision_type: "review",
        created_at: "2026-11-06T14:00:00",
        created_by_user_id: 2,
        contract_snapshot: structuredClone(snapshot),
      },
    ],
  };
}
let wrapper: VueWrapper;
beforeEach(() => {
  vi.resetAllMocks();
  vi.stubGlobal("matchMedia", () => ({
    matches: false,
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  }));
  mocks.get.mockResolvedValue(fixture());
});
afterEach(() => {
  wrapper?.unmount();
  vi.unstubAllGlobals();
});
async function open(quoteId = "9") {
  wrapper = mount(PolicyRewriteAutoDetailPage, {
    props: { customerCode: "123456", quoteId },
    global: { plugins: [PrimeVue] },
  });
  await flushPromises();
}

describe("Rewrite saved contract detail", () => {
  it("defaults to the issued snapshot and displays coverage, driver and financial distinctions", async () => {
    await open();
    expect(mocks.get).toHaveBeenCalledWith("123456", 9);
    expect(wrapper.findComponent(Select).props("modelValue")).toBe(12);
    for (const text of [
      "RW-AUTO-9",
      "Saved Insured",
      "Saved Driver",
      "Saved Insurer",
      "10 Saved Street",
      "20 Saved Risk Road",
      "Honda Civic",
      "Business kilometres",
      "Selected",
      "Not selected",
      "Not recorded",
      "$2,000,000.00",
      "$0.00",
      "Dependant care",
      "none",
      "Saved claim",
      "Suspensions",
      "Honda Civic (car-1)",
      "Finance pending",
      "unknown, not zero",
    ])
      expect(wrapper.text()).toContain(text);
    expect(wrapper.findAll("input").filter((input) => !input.attributes("readonly"))).toHaveLength(
      0,
    );
    expect(wrapper.text()).not.toContain('{"dependant_care"');
    const businessKm = wrapper.findAll("dt").find((item) => item.text() === "Business kilometres");
    expect(businessKm?.element.nextElementSibling?.textContent?.trim()).toBe("0");
    expect(wrapper.findAll("tbody th")).toHaveLength(4);
    expect(mocks.title).toHaveBeenCalledWith(expect.any(String), "RW-AUTO-9 · Contract");
  });

  it("offers explicit historic review selection without conflating it with issue", async () => {
    await open();
    wrapper.findComponent(Select).vm.$emit("update:modelValue", 11);
    await flushPromises();
    expect(wrapper.text()).toContain("You are viewing a review, not the issued revision");
    expect(wrapper.text()).toContain("Reviewed contract · Quote version 4");
    expect(mocks.get).toHaveBeenCalledTimes(1);
  });

  it("warns when a saved review is older than the current quote version", async () => {
    const data = fixture();
    data.status = "quote";
    data.revisions = data.revisions.filter((row) => row.revision_type === "review");
    data.transaction = null;
    mocks.get.mockResolvedValue(data);
    await open();
    expect(wrapper.text()).toContain("Historical review");
    expect(wrapper.text()).not.toContain("Issued new-business transaction");
  });

  it("never substitutes current addresses when older snapshots lack resolved addresses", async () => {
    const data = fixture();
    delete data.revisions[0].contract_snapshot.resolved_addresses;
    mocks.get.mockResolvedValue(data);
    await open();
    expect(wrapper.text()).toContain("Current Account addresses are not substituted");
    expect(wrapper.text()).not.toContain("10 Saved Street");
  });

  it("preserves free-text notes and handles unknown premium independently from zero", async () => {
    const data = fixture();
    data.revisions[0].contract_snapshot.premium = null;
    data.revisions[0].contract_snapshot.auto_contract.vehicles[0].coverages[3].notes =
      "{Not structured benefits";
    mocks.get.mockResolvedValue(data);
    await open();
    expect(wrapper.text()).toContain("Unknown");
    expect(wrapper.text()).toContain("{Not structured benefits");
  });

  it("shows confirmed zero commissions without the finance-pending warning", async () => {
    const data = fixture();
    data.transaction = {
      ...data.transaction!,
      status: "confirmed",
      statement_month: "2026-12",
      gross_commission: 0,
      brokerage_amount: 0,
      branch_amount: 0,
      agent_amount: 0,
    };
    mocks.get.mockResolvedValue(data);
    await open();
    expect(wrapper.text()).not.toContain("Finance pending");
    expect(wrapper.text()).toContain("confirmed");
    expect(wrapper.text()).toContain("2026-12");
  });

  it("provides an explicit empty review state and back navigation", async () => {
    mocks.get.mockResolvedValue({ ...fixture(), status: "quote", revisions: [] });
    await open();
    expect(wrapper.text()).toContain("No saved review yet");
    await wrapper.findComponent(Button).trigger("click");
    expect(mocks.push).toHaveBeenCalledWith("/accounts/123456?tab=quotes");
  });

  it("reports missing issued records rather than reconstructing them", async () => {
    const data = fixture();
    data.revisions = [data.revisions[1]];
    data.transaction = null;
    mocks.get.mockResolvedValue(data);
    await open();
    expect(wrapper.text()).toContain("The issued snapshot is missing");
    expect(wrapper.text()).toContain("The issued financial transaction is missing");
  });

  it("shows a read error and supports explicit retry without an empty policy", async () => {
    mocks.get.mockRejectedValueOnce({ response: { data: { message: "Account not found." } } });
    await open();
    expect(wrapper.text()).toContain("Account not found.");
    expect(wrapper.text()).not.toContain("Saved Insurer");
    await wrapper
      .findAllComponents(Button)
      .find((button) => button.props("label") === "Retry")!
      .trigger("click");
    await flushPromises();
    expect(wrapper.text()).toContain("Saved Insurer");
  });

  it("rejects invalid IDs without a request and owns its account-scoped route", async () => {
    await open("bad");
    expect(mocks.get).not.toHaveBeenCalled();
    expect(wrapper.text()).toContain("This policy link is invalid");
    expect(routes.find((route) => route.name === "policy-rewrite-auto-detail")?.props).toBe(true);
  });
});
