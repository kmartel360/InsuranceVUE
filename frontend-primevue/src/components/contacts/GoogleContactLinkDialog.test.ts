import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import AutoComplete from "primevue/autocomplete";
import GoogleContactLinkDialog from "./GoogleContactLinkDialog.vue";
import type { GoogleContact } from "@/services/googleContactsApi";
import type { AccountSearchResult } from "@/services/accountsApi";

const mocks = vi.hoisted(() => ({
  search: vi.fn(),
  getAccount: vi.fn(),
  listMembers: vi.fn(),
  getMatches: vi.fn(),
  toast: vi.fn(),
}));

vi.mock("@/services/accountsApi", () => ({
  accountsApi: {
    search: mocks.search,
    get: mocks.getAccount,
  },
}));

vi.mock("@/services/membersApi", () => ({
  membersApi: {
    listForAccount: mocks.listMembers,
  },
}));

vi.mock("@/services/googleContactsApi", () => ({
  googleContactsApi: {
    getMatches: mocks.getMatches,
  },
}));

vi.mock("primevue/usetoast", () => ({
  useToast: () => ({ add: mocks.toast }),
}));

const contact: GoogleContact = {
  id: 99,
  google_resource_name: "people/99",
  display_name: "Sterling Archer",
  given_name: "Sterling",
  family_name: "Archer",
  organization: null,
  photo_url: null,
  emails: [{ value: "sterling@example.com", type: "work" }],
  phone_numbers: [],
  google_address1: null,
  google_city: null,
  google_province: null,
  google_postal_code: null,
  google_dob: null,
  synced_at: null,
  match_status: "pending",
  match_score: null,
  matched_client_id: null,
  matched_client_name: null,
  matched_member_id: null,
  best_candidate_id: null,
  best_candidate_name: null,
  matched_insurance_company_id: null,
  matched_insurance_company_name: null,
};

const searchResult: AccountSearchResult = {
  customer_code: "STER01",
  customer_type: "personal",
  name: "Sterling Archer",
  email: "sterling@example.com",
  phone: "514-555-0100",
  city: "Montreal",
  province: "QC",
  matching_policy: null,
};

let wrapper: VueWrapper | undefined;

beforeEach(() => {
  mocks.getMatches.mockResolvedValue({ data: { data: [] } });
  mocks.search.mockResolvedValue([searchResult]);
  mocks.listMembers.mockResolvedValue([]);
});

afterEach(() => {
  wrapper?.unmount();
  wrapper = undefined;
  vi.resetAllMocks();
});

async function openDialog() {
  wrapper = mount(GoogleContactLinkDialog, {
    props: { modelValue: false, contact },
    global: {
      plugins: [PrimeVue],
      directives: { tooltip: () => {} },
      stubs: {
        Dialog: { template: "<div><slot /><slot name='footer' /></div>" },
      },
    },
  });
  await wrapper.setProps({ modelValue: true });
  await flushPromises();
  return wrapper;
}

describe("GoogleContactLinkDialog manual client search", () => {
  it("queries accountsApi.search and loads members when a suggestion is selected", async () => {
    const page = await openDialog();
    const autoComplete = page.findComponent(AutoComplete);

    autoComplete.vm.$emit("complete", { originalEvent: new Event("input"), query: "Sterli" });
    await flushPromises();

    expect(mocks.search).toHaveBeenCalledWith("Sterli", 20);
    expect(autoComplete.props("suggestions")).toEqual([searchResult]);

    autoComplete.vm.$emit("item-select", {
      originalEvent: new Event("click"),
      value: searchResult,
    });
    await flushPromises();

    expect(mocks.listMembers).toHaveBeenCalledWith("STER01");
  });

  it("clears suggestions without calling accountsApi.search for queries shorter than 2 chars", async () => {
    const page = await openDialog();
    const autoComplete = page.findComponent(AutoComplete);

    autoComplete.vm.$emit("complete", { originalEvent: new Event("input"), query: "S" });
    await flushPromises();

    expect(mocks.search).not.toHaveBeenCalled();
    expect(autoComplete.props("suggestions")).toEqual([]);
  });
});
