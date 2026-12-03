import { afterEach, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import ToastService from "primevue/toastservice";
import InsuranceCompaniesPage from "./InsuranceCompaniesPage.vue";
import type { InsuranceCompany } from "@/services/insuranceCompaniesApi";

const mocks = vi.hoisted(() => ({
  list: vi.fn(),
  push: vi.fn(),
  writeText: vi.fn(),
}));

vi.mock("@/services/insuranceCompaniesApi", () => ({
  insuranceCompaniesApi: {
    list: mocks.list,
  },
}));

vi.mock("vue-router", () => ({
  useRouter: () => ({ push: mocks.push }),
}));

vi.mock("@/stores/auth", () => ({
  useAuthStore: () => ({
    user: { id: 2, is_admin: false, roles: [{ id: 2, name: "broker" }] },
    isAdmin: false,
    hasPermission: () => false,
  }),
}));

let wrapper: VueWrapper | undefined;

afterEach(() => {
  wrapper?.unmount();
  vi.resetAllMocks();
});

function makeCompanies(): InsuranceCompany[] {
  return [
    {
      id: 1,
      name: "Intact Insurance",
      address1: "700 University Ave",
      address2: null,
      city: "Toronto",
      province: "ON",
      postal_code: "M5G 0A1",
      phones: [
        { type: "claims", number: "1-866-464-2424" },
        { type: "commercial auto", number: "1-800-555-0100" },
      ],
      emails: [{ type: "commercial auto underwriting", email: "uw@intact.example" }],
      created_at: "2024-01-01",
      google_contact_id: null,
      active_agreements_count: 4,
      short_rate_tables_count: 1,
    },
    {
      id: 2,
      name: "Economical Insurance",
      address1: "111 Westmount Rd S",
      address2: null,
      city: "Waterloo",
      province: "ON",
      postal_code: "N2L 2L6",
      phones: [{ type: "primary", number: "1-800-265-2180" }],
      emails: [],
      created_at: "2024-02-01",
      google_contact_id: null,
      active_agreements_count: 2,
      short_rate_tables_count: 0,
    },
  ];
}

function mountPage() {
  Object.defineProperty(navigator, "clipboard", {
    value: { writeText: mocks.writeText },
    configurable: true,
  });
  wrapper = mount(InsuranceCompaniesPage, {
    global: {
      plugins: [PrimeVue, ToastService],
      directives: { tooltip: {} },
    },
  });
  return wrapper;
}

it("renders direct contact cards with tel:/mailto: links, copy actions, and search by department", async () => {
  mocks.list.mockResolvedValue(makeCompanies());
  mocks.writeText.mockResolvedValue(undefined);

  const view = mountPage();
  await flushPromises();

  expect(view.text()).toContain("Intact Insurance");
  expect(view.text()).toContain("1-866-464-2424");
  expect(view.text()).toContain("uw@intact.example");
  expect(view.text()).toContain("700 University Ave, Toronto, ON, M5G 0A1");
  expect(view.text()).not.toContain("Manage in Admin");

  // Copy claims phone directly from card
  const copyBtn = view.find('button[aria-label="Copy claims phone for Intact Insurance"]');
  await copyBtn.trigger("click");
  expect(mocks.writeText).toHaveBeenCalledWith("1-866-464-2424");

  // Search by department keyword ("claims") filters to Intact
  const searchInput = view.find('input[aria-label="Search insurers"]');
  await searchInput.setValue("claims");
  await flushPromises();
  expect(view.text()).toContain("Intact Insurance");
  expect(view.text()).not.toContain("Economical Insurance");
});

it("switches cleanly between Cards and List views and opens carrier detail on click", async () => {
  mocks.list.mockResolvedValue(makeCompanies());
  const view = mountPage();
  await flushPromises();

  const listBtn = view.findAll("button").find((b) => b.text().trim() === "List")!;
  await listBtn.trigger("click");
  await flushPromises();

  const rows = view.findAll("tbody tr");
  expect(rows).toHaveLength(2);
  expect(rows[0]!.text()).toContain("Commercial Auto Underwriting:");
  await rows[1]!.trigger("click");
  expect(mocks.push).toHaveBeenCalledWith("/insurance-companies/2");
});

it("gives phone and email category badges wider layout and full-label hover titles", async () => {
  mocks.list.mockResolvedValue(makeCompanies());
  const view = mountPage();
  await flushPromises();

  const phoneBadge = view.find('span[title="Commercial Auto"]');
  expect(phoneBadge.exists()).toBe(true);
  expect(phoneBadge.text()).toBe("Commercial Auto");
  expect(phoneBadge.classes()).toContain("sm:w-36");

  const emailBadge = view.find('span[title="Commercial Auto Underwriting"]');
  expect(emailBadge.exists()).toBe(true);
  expect(emailBadge.text()).toBe("Commercial Auto Underwriting");
  expect(emailBadge.classes()).toContain("sm:w-36");
});
