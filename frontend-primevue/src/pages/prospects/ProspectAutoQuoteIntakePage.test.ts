import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Button from "primevue/button";
import ProspectAutoQuoteIntakePage from "./ProspectAutoQuoteIntakePage.vue";

const mocks = vi.hoisted(() => ({
  parseQuote: vi.fn(),
  searchAccounts: vi.fn(),
  searchMembers: vi.fn(),
  importAutoQuote: vi.fn(),
  push: vi.fn(),
  toast: vi.fn(),
}));
vi.mock("vue-router", () => ({ useRouter: () => ({ push: mocks.push }) }));
vi.mock("primevue/usetoast", () => ({ useToast: () => ({ add: mocks.toast }) }));
vi.mock("@/services/autoPolicyApi", () => ({ autoApi: { parseQuote: mocks.parseQuote } }));
vi.mock("@/services/accountsApi", () => ({ accountsApi: { search: mocks.searchAccounts } }));
vi.mock("@/services/membersApi", () => ({ membersApi: { search: mocks.searchMembers } }));
vi.mock("@/services/prospectsApi", () => ({
  prospectsApi: { importAutoQuote: mocks.importAutoQuote },
}));

const quote = {
  insured_name: "Jordan Lee",
  effective_date: "2026-07-13",
  expiry_date: "2027-01-13",
  carrier: "Echelon",
  premium: 6611,
  vehicles: [],
  drivers: [
    {
      first_name: "Jordan",
      last_name: "Lee",
      date_of_birth: "1990-04-03",
      relationship: "Self",
    },
  ],
};
let wrapper: ReturnType<typeof mount>;

beforeEach(() => {
  vi.resetAllMocks();
  mocks.parseQuote.mockResolvedValue(quote);
  mocks.searchAccounts.mockResolvedValue([]);
  mocks.searchMembers.mockResolvedValue([]);
  mocks.importAutoQuote.mockResolvedValue({
    customer_code: "100001",
    account_name: "Jordan Lee",
    policy: { policy_number: "QUOTE-1" },
  });
});
afterEach(() => wrapper?.unmount());

async function click(label: string) {
  const button = wrapper.findAllComponents(Button).find((item) => item.props("label") === label);
  expect(button).toBeDefined();
  await button!.trigger("click");
  await flushPromises();
}

async function prepareNewProspect() {
  wrapper = mount(ProspectAutoQuoteIntakePage, {
    global: { plugins: [PrimeVue], stubs: { RouterLink: { template: "<a><slot /></a>" } } },
  });
  const input = wrapper.find<HTMLInputElement>('input[type="file"]');
  Object.defineProperty(input.element, "files", {
    value: [new File(["quote"], "quote.pdf", { type: "application/pdf" })],
  });
  await input.trigger("change");
  await flushPromises();
  await click("Create a new prospect");
  await click("Find Member");
  expect(wrapper.text()).toContain("No matching Members found.");
  await click("Create new");
}

describe("Auto quote PDF intake", () => {
  it("creates one Member for the matching named insured and driver with the parsed term", async () => {
    await prepareNewProspect();
    expect(wrapper.find("#auto-quote-insurer").element).toHaveProperty("value", "Echelon");
    expect(wrapper.find("#auto-quote-premium").element).toHaveProperty("value", "6611");
    expect(wrapper.find("#auto-quote-expiry-date").element).toHaveProperty("value", "2027-01-13");
    expect(wrapper.text()).toContain("Term premium");
    await click("Create prospect and quote");
    expect(mocks.importAutoQuote).toHaveBeenCalledWith(
      expect.objectContaining({
        existing_customer_code: null,
        account_name: "Jordan Lee",
        members: [
          {
            key: "person_0",
            first_name: "Jordan",
            last_name: "Lee",
            dob: "1990-04-03",
            relationship: "Self",
          },
        ],
        named_insured_key: "person_0",
        driver_member_keys: ["person_0"],
        extracted: quote,
        start_date: "2026-07-13",
        expiry_date: "2027-01-13",
        premium: 6611,
        insurer_name: "Echelon",
      }),
    );
    expect(mocks.push).toHaveBeenCalledWith("/accounts/100001");
  });

  it("shows nested validation details and retains the unsaved draft", async () => {
    mocks.importAutoQuote.mockRejectedValue({
      response: {
        data: {
          message: "Review the account, member, and quote details.",
          details: { extracted: { expiry_date: { value: ["Field may not be null."] } } },
        },
      },
    });
    await prepareNewProspect();
    await click("Create prospect and quote");
    expect(wrapper.text()).toContain("extracted.expiry_date.value: Field may not be null.");
    expect(wrapper.find("#prospect-account-name").element).toHaveProperty("value", "Jordan Lee");
    expect(mocks.push).not.toHaveBeenCalled();
    expect(mocks.toast).not.toHaveBeenCalled();
  });
});
