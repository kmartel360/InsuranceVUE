import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Button from "primevue/button";
import ProspectAutoQuoteIntakePage from "./ProspectAutoQuoteIntakePage.vue";

const mocks = vi.hoisted(() => ({
  parseQuote: vi.fn(),
  searchAccounts: vi.fn(),
  searchMembers: vi.fn(),
  getMember: vi.fn(),
  importAutoQuote: vi.fn(),
  push: vi.fn(),
  toast: vi.fn(),
}));
vi.mock("vue-router", () => ({ useRouter: () => ({ push: mocks.push }) }));
vi.mock("primevue/usetoast", () => ({ useToast: () => ({ add: mocks.toast }) }));
vi.mock("@/services/autoPolicyApi", () => ({ autoApi: { parseQuote: mocks.parseQuote } }));
vi.mock("@/services/accountsApi", () => ({ accountsApi: { search: mocks.searchAccounts } }));
vi.mock("@/services/membersApi", () => ({
  membersApi: { search: mocks.searchMembers, get: mocks.getMember },
}));
vi.mock("@/services/prospectsApi", () => ({
  prospectsApi: { importAutoQuote: mocks.importAutoQuote },
}));

const quote = {
  insured_name: "Jordan Lee",
  effective_date: "2026-07-13",
  expiry_date: "2027-01-13",
  carrier: "Echelon",
  premium: 6611,
  applicant_contact: {
    phones: [{ type: "home", number: "(416)555-0123" }],
    emails: [{ type: "personal", email: "jordan@example.test" }],
    addresses: [
      {
        type: "mailing",
        is_primary: true,
        address1: "12 Applicant Street",
        address2: "Unit 4",
        city: "Ottawa",
        province: "ON",
        postal_code: "K1A 0B1",
      },
    ],
  },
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
  vi.stubGlobal("matchMedia", () => ({
    matches: false,
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  }));
  mocks.parseQuote.mockResolvedValue(structuredClone(quote));
  mocks.searchAccounts.mockResolvedValue([]);
  mocks.searchMembers.mockResolvedValue([]);
  mocks.importAutoQuote.mockResolvedValue({
    customer_code: "100001",
    account_name: "Jordan Lee",
    policy: { policy_number: "QUOTE-1" },
  });
});
afterEach(() => {
  wrapper?.unmount();
  vi.unstubAllGlobals();
});

async function click(label: string) {
  const button = wrapper.findAllComponents(Button).find((item) => item.props("label") === label);
  expect(button).toBeDefined();
  await button!.trigger("click");
  await flushPromises();
}

async function prepareNewProspect(createMember = true) {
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
  if (createMember) {
    expect(wrapper.text()).toContain("No matching Members found.");
    await click("Create new");
  }
}

const existingMember = {
  id: 8,
  version: 3,
  first_name: "Jordan",
  last_name: "Lee",
  member_type: "insured",
  phones: [{ type: "home", number: "(416)555-0199" }],
  emails: [{ type: "work", email: "onfile@example.test" }],
  addresses: [],
  accounts: [],
};

async function chooseExistingMember() {
  mocks.searchMembers.mockResolvedValue([structuredClone(existingMember)]);
  await prepareNewProspect(false);
  const result = wrapper.findAll("button").find((button) => button.text().includes("Jordan Lee"));
  expect(result).toBeDefined();
  await result!.trigger("click");
  await flushPromises();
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
            ...quote.applicant_contact,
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

  it("allows reviewing and editing imported contacts before creating a Member", async () => {
    await prepareNewProspect();
    expect(wrapper.find("#person_0-address-0-address1").element).toHaveProperty(
      "value",
      "12 Applicant Street",
    );
    await wrapper.find('input[placeholder="Phone number"]').setValue("6475550124");
    await wrapper.find('input[placeholder="Email address"]').setValue("reviewed@example.test");
    await wrapper.find("#person_0-address-0-address1").setValue("25 Reviewed Street");
    await click("Create prospect and quote");
    expect(mocks.importAutoQuote.mock.calls[0][0].members[0]).toMatchObject({
      phones: [{ type: "home", number: "6475550124" }],
      emails: [{ type: "personal", email: "reviewed@example.test" }],
      addresses: [{ address1: "25 Reviewed Street", address2: "Unit 4" }],
    });
    expect(mocks.importAutoQuote.mock.calls[0][0].extracted).toEqual(quote);
  });

  it("does not copy applicant contacts to a separate driver", async () => {
    mocks.parseQuote.mockResolvedValue({
      ...structuredClone(quote),
      drivers: [{ first_name: "Alex", last_name: "Lee", date_of_birth: null }],
    });
    await prepareNewProspect();
    await click("Create new");
    await click("Create prospect and quote");
    expect(mocks.importAutoQuote.mock.calls[0][0].members).toEqual([
      expect.objectContaining({ key: "person_0", ...quote.applicant_contact }),
      expect.objectContaining({ key: "person_1", phones: [], emails: [], addresses: [] }),
    ]);
  });

  it("supports PDFs without applicant contact details", async () => {
    const { applicant_contact: _contacts, ...withoutContacts } = structuredClone(quote);
    mocks.parseQuote.mockResolvedValue(withoutContacts);
    await prepareNewProspect();
    expect(wrapper.find("#person_0-address-0-address1").exists()).toBe(false);
    await click("Create prospect and quote");
    expect(mocks.importAutoQuote.mock.calls[0][0].members[0]).toMatchObject({
      phones: [],
      emails: [],
      addresses: [],
    });
  });

  it("leaves an existing Member's contacts alone unless explicitly selected", async () => {
    await chooseExistingMember();
    expect(wrapper.text()).toContain("onfile@example.test");
    expect(wrapper.text()).toContain("jordan@example.test");
    expect(wrapper.find<HTMLInputElement>("#person_0-merge-contacts").element.checked).toBe(false);
    await click("Create prospect and quote");
    expect(mocks.importAutoQuote.mock.calls[0][0].members).toEqual([
      { key: "person_0", member_id: 8, relationship: "Self" },
    ]);
  });

  it("submits only reviewed contact additions with the selected Member version after opt-in", async () => {
    await chooseExistingMember();
    await wrapper.find("#person_0-merge-contacts").setValue(true);
    await wrapper.find('input[placeholder="Email address"]').setValue("reviewed@example.test");
    await click("Remove address");
    await click("Create prospect and quote");
    expect(mocks.importAutoQuote.mock.calls[0][0].members).toEqual([
      {
        key: "person_0",
        member_id: 8,
        relationship: "Self",
        merge_contacts: true,
        member_version: 3,
        phones: quote.applicant_contact.phones,
        emails: [{ type: "personal", email: "reviewed@example.test" }],
        addresses: [],
      },
    ]);
  });

  it("keeps contact edits after a conflict and requires explicit reload and renewed consent", async () => {
    await chooseExistingMember();
    mocks.importAutoQuote.mockRejectedValueOnce({
      response: { status: 409, data: { message: "The record changed." } },
    });
    await wrapper.find("#person_0-merge-contacts").setValue(true);
    await wrapper.find('input[placeholder="Email address"]').setValue("reviewed@example.test");
    await click("Create prospect and quote");
    expect(wrapper.text()).toContain("Your imported contact edits have been kept");
    expect(wrapper.find<HTMLInputElement>("#person_0-merge-contacts").element).toMatchObject({
      checked: false,
      disabled: true,
    });
    const saveButton = () =>
      wrapper
        .findAllComponents(Button)
        .find((item) => item.props("label") === "Create prospect and quote")!;
    expect(saveButton().element).toHaveProperty("disabled", true);
    expect(mocks.getMember).not.toHaveBeenCalled();
    mocks.getMember.mockRejectedValueOnce(new Error("Member reload failed"));
    await click("Reload Member profile");
    expect(wrapper.text()).toContain("Member reload failed");
    expect(saveButton().element).toHaveProperty("disabled", true);
    mocks.getMember.mockResolvedValue({ ...existingMember, version: 4 });
    await click("Reload Member profile");
    expect(mocks.getMember).toHaveBeenLastCalledWith(8);
    expect(wrapper.find<HTMLInputElement>("#person_0-merge-contacts").element.checked).toBe(false);
    expect(mocks.importAutoQuote).toHaveBeenCalledTimes(1);
    await wrapper.find("#person_0-merge-contacts").setValue(true);
    expect(wrapper.find('input[placeholder="Email address"]').element).toHaveProperty(
      "value",
      "reviewed@example.test",
    );
    await click("Create prospect and quote");
    expect(mocks.importAutoQuote.mock.calls[1][0].members[0]).toMatchObject({
      member_version: 4,
      merge_contacts: true,
      emails: [{ type: "personal", email: "reviewed@example.test" }],
    });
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
