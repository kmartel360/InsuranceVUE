import { afterEach, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import ConfirmationService from "primevue/confirmationservice";
import ToastService from "primevue/toastservice";
import InsuranceCompaniesPage from "./InsuranceCompaniesPage.vue";
import type { InsuranceCompany } from "@/services/insuranceCompaniesApi";

const mocks = vi.hoisted(() => ({
  list: vi.fn(),
  create: vi.fn(),
  delete: vi.fn(),
  push: vi.fn(),
}));

vi.mock("@/services/insuranceCompaniesApi", () => ({
  insuranceCompaniesApi: {
    list: mocks.list,
    create: mocks.create,
    delete: mocks.delete,
  },
}));

vi.mock("vue-router", () => ({
  useRouter: () => ({ push: mocks.push }),
}));

vi.mock("@/stores/auth", () => ({
  useAuthStore: () => ({
    user: { id: 1, is_admin: true, roles: [{ id: 1, name: "admin" }] },
    isAdmin: true,
    hasPermission: () => true,
  }),
}));

let wrapper: VueWrapper | undefined;

afterEach(() => {
  wrapper?.unmount();
  vi.resetAllMocks();
  vi.unstubAllGlobals();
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
        { type: "primary", number: "1-800-555-0100" },
        { type: "claims", number: "1-800-555-0199" },
      ],
      emails: [{ type: "underwriting", email: "uw@intact.example" }],
      created_at: "2024-01-01",
      google_contact_id: null,
      active_agreements_count: 5,
      short_rate_tables_count: 2,
    },
    {
      id: 2,
      name: "Forward Insurance",
      address1: null,
      address2: null,
      city: "London",
      province: "ON",
      postal_code: null,
      phones: [],
      emails: [],
      created_at: "2025-05-10",
      google_contact_id: null,
      active_agreements_count: 0,
      short_rate_tables_count: 0,
    },
  ];
}

function mountPage() {
  vi.stubGlobal("matchMedia", () => ({
    matches: false,
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
    addListener: vi.fn(),
    removeListener: vi.fn(),
  }));
  wrapper = mount(InsuranceCompaniesPage, {
    global: {
      plugins: [PrimeVue, ToastService, ConfirmationService],
      stubs: {
        Drawer: {
          props: ["visible", "header"],
          template:
            "<div v-if='visible' data-testid='add-company-drawer'><h3>{{ header }}</h3><slot /><slot name='footer' /></div>",
        },
        PhoneEmailEditor: true,
        ConfirmDialog: true,
      },
    },
  });
  return wrapper;
}

it("renders the 4-card readiness strip, inline contacts, and single-click navigation without row expanders", async () => {
  mocks.list.mockResolvedValue(makeCompanies());
  const view = mountPage();
  await flushPromises();

  const text = view.text();
  expect(text).toContain("Intact Insurance");
  expect(text).toContain("1-800-555-0100");
  expect(text).toContain("+1");
  expect(text).toContain("uw@intact.example");
  expect(text).toContain("5 active");
  expect(text).toContain("2 tables");
  expect(text).toContain("1 missing");
  expect(text).toContain("None set");

  // Click company row directly -> opens detail workspace
  const intactRow = view.findAll("tbody tr").find((tr) => tr.text().includes("Intact Insurance"))!;
  await intactRow.trigger("click");
  expect(mocks.push).toHaveBeenCalledWith({
    path: "/admin/insurance-companies/1",
    query: undefined,
  });

  // Click Agreements pill -> deep-links straight to agreements tab
  const agreementsBtn = view.find('button[aria-label="Manage commission agreements for Intact Insurance"]');
  await agreementsBtn.trigger("click");
  expect(mocks.push).toHaveBeenLastCalledWith({
    path: "/admin/insurance-companies/1",
    query: { tab: "agreements" },
  });

  // Click Short Rate pill -> deep-links straight to short-rate tab
  const shortRateBtn = view.find('button[aria-label="Manage short rate tables for Intact Insurance"]');
  await shortRateBtn.trigger("click");
  expect(mocks.push).toHaveBeenLastCalledWith({
    path: "/admin/insurance-companies/1",
    query: { tab: "short-rate" },
  });
});

it("filters by Missing Agreements and searches across email/city", async () => {
  mocks.list.mockResolvedValue(makeCompanies());
  const view = mountPage();
  await flushPromises();

  const missingBtn = view.findAll("button").find((b) => b.text().includes("Missing Agreements"))!;
  await missingBtn.trigger("click");
  await flushPromises();

  const rows = view.findAll("tbody tr");
  expect(rows).toHaveLength(1);
  expect(rows[0]!.text()).toContain("Forward Insurance");

  const allBtn = view.findAll("button").find((b) => b.text().trim().startsWith("All"))!;
  await allBtn.trigger("click");
  const searchInput = view.find('input[aria-label="Search insurance companies"]');
  await searchInput.setValue("uw@intact.example");
  await flushPromises();

  expect(view.findAll("tbody tr")).toHaveLength(1);
  expect(view.find("tbody").text()).toContain("Intact Insurance");
});

it("creates a new company via the slide-over drawer and opens its agreements tab", async () => {
  mocks.list.mockResolvedValue(makeCompanies());
  mocks.create.mockResolvedValue({
    id: 99,
    name: "Gore Mutual",
    city: "Cambridge",
    province: "ON",
    phones: [],
    emails: [],
  });

  const view = mountPage();
  await flushPromises();

  const addBtn = view.findAll("button").find((b) => b.text().includes("Add Company"))!;
  await addBtn.trigger("click");
  await flushPromises();

  const drawer = view.find('[data-testid="add-company-drawer"]');
  expect(drawer.exists()).toBe(true);

  const nameInput = drawer.find('input[placeholder="e.g. Intact Insurance"]');
  await nameInput.setValue("Gore Mutual");

  const createBtn = drawer.findAll("button").find((b) => b.text().includes("Create & Configure"))!;
  await createBtn.trigger("click");
  await flushPromises();

  expect(mocks.create).toHaveBeenCalledWith(
    expect.objectContaining({ name: "Gore Mutual" }),
  );
  expect(mocks.push).toHaveBeenCalledWith({
    path: "/admin/insurance-companies/99",
    query: { tab: "agreements" },
  });
});
