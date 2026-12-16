import { afterEach, beforeEach, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Button from "primevue/button";
import AutoComplete from "primevue/autocomplete";
import Checkbox from "primevue/checkbox";
import InputNumber from "primevue/inputnumber";
import Select from "primevue/select";
import Tab from "primevue/tab";
import TabPanel from "primevue/tabpanel";
import Tooltip from "primevue/tooltip";
import type { Account, AccountMember } from "@/services/accountsApi";
import type { PolicyRewriteQuote, PolicyRewriteQuoteInput } from "@/services/policyRewriteApi";
import type {
  RewriteHomeContract,
  RewriteHomeCoverageCatalogue,
  RewriteHomePolicyType,
  RewriteHomeProperty,
  RewriteHomeQuotePreview,
} from "../services/homeReferenceApi";
import RewriteHomeQuoteForm from "./RewriteHomeQuoteForm.vue";

const mocks = vi.hoisted(() => ({
  options: vi.fn(),
  create: vi.fn(),
  update: vi.fn(),
  catalogue: vi.fn(),
  parseQuote: vi.fn(),
  additionalInterests: vi.fn(),
  toastAdd: vi.fn(),
}));

vi.mock("@/services/policyRewriteApi", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/services/policyRewriteApi")>()),
  policyRewriteApi: {
    quoteOptions: mocks.options,
    createQuote: mocks.create,
    updateQuote: mocks.update,
  },
}));
vi.mock("../services/homeReferenceApi", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../services/homeReferenceApi")>()),
  homeReferenceApi: {
    getCoverageCatalogue: mocks.catalogue,
    parseQuote: mocks.parseQuote,
  },
}));
vi.mock("@/services/contactsApi", () => ({
  additionalInterestsApi: { list: mocks.additionalInterests },
}));
vi.mock("primevue/usetoast", () => ({
  useToast: () => ({ add: mocks.toastAdd }),
}));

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

const property: RewriteHomeProperty = {
  risk_address: null,
  risk_city: null,
  risk_province: null,
  risk_postal_code: null,
  year_built: null,
  construction_type: null,
  roof_type: null,
  roof_year: null,
  square_footage: null,
  num_stories: null,
  num_full_baths: null,
  num_half_baths: null,
  occupancy_type: null,
  structure_type: null,
  dwelling_occupied_since: null,
  mortgage_count: null,
  family_count: null,
  number_of_units: null,
  in_law_suite: null,
  basement_present: null,
  garage_type: null,
  garage_spaces: null,
  basement_area_sqft: null,
  finished_basement_percent: null,
  metres_to_hydrant: null,
  kilometres_to_firehall: null,
  coverage_type: null,
  single_limit: null,
  replacement_cost_guaranteed: null,
  dwelling_limit: null,
  detached_structures: null,
  improvements_limit: null,
  loss_assessment: null,
  unit_owners_protection: null,
  contents_limit: null,
  contents_deductible: null,
  additional_living: null,
  liability_limit: null,
  base_deductible: null,
  water_damage_deductible: null,
  all_risk_contents: null,
  all_peril_deductible: null,
};

const agreement = {
  id: 5,
  insurance_company_id: 3,
  insurance_company_name: "Test insurer",
  line_of_business_id: 4,
  line_of_business_name: "Home",
  label: "NBS",
  commission_rate: 0.1,
  eligible: true,
  eligibility_error: null,
};

function catalogue(policyType?: RewriteHomePolicyType): RewriteHomeCoverageCatalogue {
  return {
    schema_version: 1,
    policy_types: [
      { value: "homeowner", label: "Homeowner" },
      { value: "condo", label: "Condo" },
      { value: "tenant", label: "Tenant" },
    ],
    selected_policy_type: policyType ?? null,
    property_fields: policyType
      ? [
          { key: "risk_address", label: "Risk address", kind: "text", required: true },
          { key: "risk_city", label: "City", kind: "text", required: true },
          { key: "risk_province", label: "Province", kind: "text", required: true },
          { key: "risk_postal_code", label: "Postal Code", kind: "text", required: true },
          {
            key: "replacement_cost_guaranteed",
            label: "Guaranteed Replacement Cost",
            kind: "boolean",
          },
          {
            key: "occupancy_type",
            label: "Occupancy",
            kind: "enum",
            options: ["owner_occupied", "tenant_occupied", "seasonal", "rental_property"],
          },
          { key: "family_count", label: "Family Count", kind: "integer" },
          { key: "year_built", label: "Year built", kind: "year" },
          { key: "num_stories", label: "Number of Stories", kind: "integer" },
          { key: "basement_area_sqft", label: "Basement Area (sq. ft.)", kind: "integer" },
          { key: "dwelling_occupied_since", label: "Dwelling Occupied Since", kind: "date" },
          { key: "in_law_suite", label: "In-Law Suite", kind: "boolean" },
          { key: "metres_to_hydrant", label: "Distance to Hydrant (m)", kind: "decimal" },
          {
            key: "kilometres_to_firehall",
            label: "Distance to Fire Hall (km)",
            kind: "decimal",
          },
        ]
      : [],
    policy_fields: policyType
      ? [
          {
            key: "base_deductible",
            label: "Base Deductible",
            kind: "choice",
            values: [500, 1000, 1500, 2000, 2500, 5000],
            empty_label: "Not recorded",
          },
          {
            key: "water_damage_deductible",
            label: "Water Damage Deductible",
            kind: "choice",
            values: [500, 1000, 1500, 2000, 2500, 5000],
            empty_label: "Not used / not recorded",
          },
        ]
      : [],
    coverages:
      policyType === "homeowner"
        ? [
            { source_code: "dwelling", label: "Dwelling", kind: "limit", required: true },
            {
              source_code: "detached_structures",
              label: "Detached Private Structures",
              kind: "limit",
              required: true,
            },
            { source_code: "contents", label: "Contents", kind: "limit", required: true },
            {
              source_code: "additional_living",
              label: "Additional Living Expenses",
              kind: "limit",
              required: true,
            },
            {
              source_code: "liability",
              label: "Personal Liability",
              kind: "limit",
              required: true,
              limit_presets: [1000000, 2000000, 3000000, 4000000, 5000000],
            },
          ]
        : policyType === "condo"
          ? [
              { source_code: "contents", label: "Contents", kind: "limit", required: true },
              {
                source_code: "additional_living",
                label: "Additional Living Expenses",
                kind: "limit",
                required: true,
              },
              {
                source_code: "liability",
                label: "Personal Liability",
                kind: "limit",
                required: true,
              },
              {
                source_code: "improvements",
                label: "Improvements & Betterments",
                kind: "limit",
                required: true,
              },
              {
                source_code: "loss_assessment",
                label: "Loss Assessment",
                kind: "limit",
                required: true,
              },
              {
                source_code: "contingent_liability",
                label: "Contingent Liability",
                kind: "limit",
                required: true,
              },
              {
                source_code: "unit_owners_protection",
                label: "Unit Owner's Protection",
                kind: "boolean",
                required: true,
              },
            ]
          : policyType === "tenant"
            ? [
                { source_code: "contents", label: "Contents", kind: "limit", required: true },
                {
                  source_code: "additional_living",
                  label: "Additional Living Expenses",
                  kind: "limit",
                  required: true,
                },
                {
                  source_code: "liability",
                  label: "Personal Liability",
                  kind: "limit",
                  required: true,
                },
              ]
            : [],
    endorsements: policyType
      ? [
          {
            code: "sewer_backup",
            source_code: "sewer_backup",
            label: "Sewer backup",
            value_fields: ["limit", "deductible"],
          },
        ]
      : [],
  };
}

function homeQuote(): PolicyRewriteQuote<RewriteHomeContract> {
  return {
    id: 9,
    version: 7,
    client_customer_code: "100001",
    status: "quote",
    policy_number: "HOME-9",
    insurance_company_id: 3,
    insurance_company_name: "Test insurer",
    line_of_business_id: 4,
    line_of_business_name: "Home",
    coverage_type: "home",
    commission_agreement_id: 5,
    brokerage_branch_agreement_id: 6,
    user_commission_agreement_id: 7,
    brokerage_id: 1,
    branch_id: 2,
    writing_user_id: 3,
    start_date: "2026-11-05",
    expiry_date: "2027-11-05",
    premium: 1800,
    statement_month: "2026-11",
    named_insureds: [],
    contract_data: {
      schema_version: 2,
      locations: [
        {
          location_id: "condo-1",
          policy_type: "condo",
          property: {
            ...property,
            risk_address: "22 Lake Road",
            year_built: 2005,
            all_peril_deductible: 1000,
          },
          coverages: [
            {
              code: "dwelling",
              label: "Dwelling",
              status: "included",
              limit_amount: 250000,
              deductible: null,
              premium: null,
              source_pages: [],
            },
            {
              code: "all_risk_contents",
              label: "All Risk Contents",
              status: "unknown",
              limit_amount: null,
              deductible: null,
              premium: null,
              source_pages: [],
            },
          ],
        },
      ],
    },
    commission_basis: {
      company: { id: 3, name: "Test insurer", rate: "0.10", label: "NBS" },
      line_of_business: { id: 4, name: "Home" },
      brokerage: { agreement_id: 6, id: 1, percentage: "10" },
      branch: { id: 2, percentage: "25" },
      agent: { agreement_id: 7, id: 3, percentage: "65", allow_chargeback: false },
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

function homePreview(): RewriteHomeQuotePreview {
  return {
    schema_version: 1,
    line_of_business: "home",
    policy_type: "homeowner",
    property: {
      ...property,
      risk_address: "11 Imported Street",
      year_built: 1998,
      num_stories: 1,
      num_full_baths: 1,
      num_half_baths: 1,
      occupancy_type: "owner_occupied",
      structure_type: "Detached",
      dwelling_occupied_since: "2024-08-08",
      mortgage_count: 0,
      family_count: 1,
      number_of_units: 1,
      in_law_suite: false,
      basement_present: false,
      garage_type: "Built-in",
      garage_spaces: 1,
      basement_area_sqft: 700,
      finished_basement_percent: 90,
      metres_to_hydrant: 150,
      kilometres_to_firehall: 5,
      coverage_type: "All Risk / All Risk",
      single_limit: true,
      replacement_cost_guaranteed: true,
    },
    term: { effective_date: "2026-12-01", expiry_date: "2027-12-01" },
    carrier: "Extracted carrier",
    premium: { annual: 1900, tax: null, total: null },
    coverages: [
      {
        code: "dwelling",
        label: "Dwelling",
        status: "included",
        limit_amount: 400000,
        deductible: null,
        premium: null,
        source_pages: [1],
      },
      {
        code: "carrier_special",
        label: "Special coverage",
        status: "unknown",
        limit_amount: null,
        deductible: null,
        premium: null,
        source_pages: [2],
      },
    ],
    warnings: ["Verify the replacement-cost limit."],
    metadata: {
      parser_version: 1,
      pages: [{ number: 1, method: "text", text_chars: 100 }],
    },
  };
}

let wrapper: VueWrapper;

beforeEach(() => {
  vi.resetAllMocks();
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(new Date("2026-11-01T12:00:00Z"));
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  );
  vi.stubGlobal("matchMedia", () => ({
    matches: false,
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  }));
  mocks.catalogue.mockImplementation(async (policyType?: RewriteHomePolicyType) =>
    catalogue(policyType),
  );
  mocks.options.mockResolvedValue({
    start_date: "2026-11-01",
    agreements: [agreement],
    lines_of_business: [{ id: 4, name: "Home" }],
  });
  mocks.create.mockResolvedValue(homeQuote());
  mocks.update.mockResolvedValue(homeQuote());
  mocks.additionalInterests.mockResolvedValue({
    data: [
      {
        id: 33,
        name: "First Mortgage",
        address1: "10 King Street",
        address2: "Suite 2",
        city: "Toronto",
        province: "ON",
        postal_code: "M1M 1M1",
        created_at: null,
      },
    ],
    pagination: { page: 1, per_page: 20, total: 1, pages: 1 },
  });
});

afterEach(() => {
  wrapper?.unmount();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

async function open(quote?: PolicyRewriteQuote<RewriteHomeContract>) {
  wrapper = mount(RewriteHomeQuoteForm, {
    props: {
      customerCode: "100001",
      members: [] as AccountMember[],
      quote: quote ?? null,
      account,
    },
    global: {
      plugins: [PrimeVue],
      components: { Tab, TabPanel },
      directives: { tooltip: Tooltip },
      stubs: { teleport: true },
    },
  });
  await flushPromises();
  return wrapper;
}

async function choosePolicyType(policyType: RewriteHomePolicyType) {
  const select = wrapper
    .findAllComponents(Select)
    .find((item) => item.props("inputId") === "home-policy-type")!;
  select.vm.$emit("update:modelValue", policyType);
  await flushPromises();
}

async function click(label: string) {
  const button = wrapper.findAllComponents(Button).find((item) => item.props("label") === label)!;
  button.vm.$emit("click");
  await flushPromises();
}

it("starts unrecorded Home assets with an unselected type and saves through the correction callback", async () => {
  const quote = {
    ...homeQuote(),
    status: "issued" as const,
    contract_data: { schema_version: 2 as const, locations: [] },
  };
  const save = vi.fn().mockResolvedValue(undefined);
  await open(quote);
  await wrapper.setProps({ assetCorrection: true, changeDraft: { save } });
  const selector = wrapper
    .findAllComponents(Select)
    .find((item) => item.props("inputId") === "home-policy-type")!;
  expect(selector.props("modelValue")).toBeNull();
  expect(selector.props("disabled")).toBe(false);
  await choosePolicyType("tenant");
  await click("Save assets");
  expect(save).toHaveBeenCalledWith(
    expect.objectContaining({
      contract_data: expect.objectContaining({
        locations: [expect.objectContaining({ policy_type: "tenant" })],
      }),
    }),
  );
  expect(mocks.update).not.toHaveBeenCalled();
});

it("allows saving and issuing a Home policy change when no locations are recorded yet", async () => {
  const quote = {
    ...homeQuote(),
    status: "issued" as const,
    contract_data: { schema_version: 2 as const, locations: [] },
  };
  const save = vi.fn().mockResolvedValue(undefined);
  const issue = vi.fn().mockResolvedValue(undefined);
  await open(quote);
  await wrapper.setProps({ changeDraft: { save, issue } });

  const selector = wrapper
    .findAllComponents(Select)
    .find((item) => item.props("inputId") === "home-policy-type")!;
  expect(selector.props("modelValue")).toBeNull();
  expect(selector.props("disabled")).toBe(false);

  const saveButton = wrapper
    .findAllComponents(Button)
    .find((item) => item.props("label") === "Save change draft")!;
  const issueButton = wrapper
    .findAllComponents(Button)
    .find((item) => item.props("label") === "Issue Change")!;
  expect(saveButton.attributes("disabled")).toBeUndefined();
  expect(issueButton.attributes("disabled")).toBeUndefined();

  await click("Save change draft");
  expect(save).toHaveBeenCalledWith(
    expect.objectContaining({
      contract_data: { schema_version: 2, locations: [] },
    }),
  );

  await click("Issue Change");
  expect(issue).toHaveBeenCalledWith(
    expect.objectContaining({
      contract_data: { schema_version: 2, locations: [] },
    }),
  );
});

it.each([false, true])(
  "imports a PDF into the selected Home asset without adding a location or changing financials (empty: %s)",
  async (empty) => {
    const quote = { ...homeQuote(), status: "issued" as const };
    const original = quote.contract_data.locations[0]!;
    quote.contract_data.locations = empty
      ? []
      : [
          original,
          {
            ...structuredClone(original),
            location_id: "second-property",
            property: { ...original.property, risk_address: "Second property" },
            mortgages: [
              {
                name: "Existing lender",
                address: null,
                city: null,
                province: null,
                postal_code: null,
              },
            ],
          },
        ];
    const save = vi.fn().mockResolvedValue(undefined);
    mocks.parseQuote.mockResolvedValue(homePreview());
    await open(quote);
    await wrapper.setProps({ assetCorrection: true, changeDraft: { save } });
    expect(
      wrapper
        .findAllComponents(Button)
        .some((button) => button.props().label === "Import from PDF"),
    ).toBe(true);
    if (!empty) {
      const locationSelect = wrapper
        .findAllComponents(Select)
        .find((item) => item.props("inputId") === "home-location-select")!;
      locationSelect.vm.$emit("update:modelValue", "second-property");
      await flushPromises();
    }
    const input = wrapper.find('input[type="file"]');
    const file = new File(["quote"], "home-assets.pdf", { type: "application/pdf" });
    Object.defineProperty(input.element, "files", { configurable: true, value: [file] });
    await input.trigger("change");
    await flushPromises();
    expect(mocks.parseQuote).toHaveBeenCalledWith(file);
    expect(wrapper.text()).toContain("Applying replaces the selected location");
    expect(save).not.toHaveBeenCalled();
    await click("Apply extracted details");
    expect(save).not.toHaveBeenCalled();
    await click("Save assets");
    expect(save, wrapper.text()).toHaveBeenCalledOnce();
    const payload = save.mock.calls[0]![0] as PolicyRewriteQuoteInput<RewriteHomeContract>;
    expect(payload).toMatchObject({
      start_date: quote.start_date,
      expiry_date: quote.expiry_date,
      premium: quote.premium,
      commission_agreement_id: quote.commission_agreement_id,
    });
    expect(payload.contract_data.locations).toHaveLength(empty ? 1 : 2);
    const imported = payload.contract_data.locations[empty ? 0 : 1]!;
    expect(imported).toMatchObject({
      policy_type: "homeowner",
      property: { risk_address: "11 Imported Street", year_built: 1998 },
      coverages: expect.arrayContaining([
        expect.objectContaining({ code: "dwelling", limit_amount: 400000 }),
      ]),
    });
    if (!empty) {
      expect(imported.location_id).toBe("second-property");
      expect(imported.mortgages).toEqual(quote.contract_data.locations[1]!.mortgages);
      expect(payload.contract_data.locations[0]).toMatchObject({
        location_id: original.location_id,
        property: { risk_address: original.property.risk_address },
      });
    }
    expect(mocks.create).not.toHaveBeenCalled();
    expect(mocks.update).not.toHaveBeenCalled();
  },
);

it("renders catalogue-driven property and coverage definitions and saves an incomplete draft", async () => {
  await open();
  await choosePolicyType("homeowner");
  await wrapper
    .findAllComponents(Tab)
    .find((item) => item.props("value") === "property")!
    .trigger("click");
  expect(wrapper.text()).toContain("Risk address");
  expect(wrapper.text()).toContain("City");
  expect(wrapper.text()).toContain("Province");
  expect(wrapper.text()).toContain("Postal Code");
  expect(wrapper.text()).toContain("Base Home Information");
  expect(wrapper.text()).toContain("Guaranteed Replacement Cost");
  expect(wrapper.text()).toContain("Occupancy Type");
  expect(wrapper.text()).toContain("Occupied Since");
  expect(wrapper.text()).toContain("Number of Families");
  expect(wrapper.text()).toContain("Distance to Hydrant (m)");
  expect(wrapper.text()).toContain("Distance to Fire Hall (km)");
  expect(wrapper.text()).toContain("Other Property Information");
  expect(wrapper.find(".home-property-edit-columns").exists()).toBe(true);
  expect(wrapper.find('[aria-label="Risk Address"] .home-property-field-list').exists()).toBe(true);
  expect(
    wrapper.find('[aria-label="Base Home Information"] .home-property-field-list').exists(),
  ).toBe(true);
  expect(
    wrapper.find('[aria-label="Other Property Information"] .home-property-field-list').exists(),
  ).toBe(true);
  expect(wrapper.text()).toContain("Year built");
  expect(wrapper.text()).toContain("Occupied Since");
  expect(wrapper.text()).toContain("Basement Area (sq. ft.)");
  expect(wrapper.text()).toContain("Distance to Hydrant (m)");
  expect(wrapper.find('[aria-label="Coverages"]').exists()).toBe(true);
  expect(wrapper.find('[aria-label="Endorsements"]').exists()).toBe(true);
  expect(wrapper.text()).toContain("Always included");
  expect(wrapper.text()).not.toContain("All Risk Contents");
  const baseDeductible = wrapper
    .findAllComponents(Select)
    .find((item) => item.props("inputId") === "home-policy-field-base_deductible");
  expect(baseDeductible).toBeDefined();
  baseDeductible!.vm.$emit("update:modelValue", 1500);
  await flushPromises();
  const liabilityLimit = wrapper
    .findAllComponents(Select)
    .find((item) =>
      (item.props("options") as Array<{ value: unknown }> | undefined)?.some(
        (option) => option.value === 1000000,
      ),
    );
  expect(liabilityLimit).toBeDefined();
  liabilityLimit!.vm.$emit("update:modelValue", 2000000);
  await flushPromises();
  const sewerBackupToggle = wrapper
    .findAllComponents(Checkbox)
    .find((item) => item.props("inputId") === "home-endorsement-sewer_backup");
  expect(sewerBackupToggle).toBeDefined();
  sewerBackupToggle!.vm.$emit("update:modelValue", true);
  await flushPromises();
  const endorsementDeductible = wrapper
    .findAllComponents(Select)
    .find((item) =>
      (item.props("options") as Array<{ label: string; value: unknown }> | undefined)?.some(
        (option) => option.label === "Use base deductible ($1,500)" && option.value === null,
      ),
    );
  expect(endorsementDeductible).toBeDefined();
  endorsementDeductible!.vm.$emit("update:modelValue", 2500);

  await click("Save as Quote");
  expect(mocks.create).toHaveBeenCalledTimes(1);
  const payload = mocks.create.mock.calls[0]?.[1] as PolicyRewriteQuoteInput<RewriteHomeContract>;
  expect(payload).toMatchObject({
    line_of_business_id: 4,
    commission_agreement_id: 5,
    named_insured_ids: [],
    contract_data: {
      schema_version: 2,
      locations: [
        expect.objectContaining({
          policy_type: "homeowner",
          property: expect.objectContaining({
            risk_address: null,
            year_built: null,
            base_deductible: 1500,
            all_risk_contents: null,
            all_peril_deductible: null,
            contents_deductible: null,
            liability_limit: 2000000,
          }),
          coverages: [
            expect.objectContaining({ code: "dwelling", status: "included" }),
            expect.objectContaining({ code: "detached_structures", status: "included" }),
            expect.objectContaining({ code: "contents", status: "included" }),
            expect.objectContaining({ code: "additional_living", status: "included" }),
            expect.objectContaining({
              code: "liability",
              status: "included",
              limit_amount: 2000000,
            }),
            expect.objectContaining({ code: "sewer_backup", status: "included", deductible: 2500 }),
          ],
        }),
      ],
    },
  });
  expect(wrapper.emitted("saved")).toHaveLength(1);
});

it("searches and saves multiple mortgage companies for the active location", async () => {
  await open();
  await choosePolicyType("homeowner");
  await wrapper
    .findAllComponents(Tab)
    .find((item) => item.props("value") === "property")!
    .trigger("click");

  await click("Add mortgage");
  const firstMortgage = wrapper.findAllComponents(AutoComplete)[0]!;
  firstMortgage.vm.$emit("complete", { query: "First" });
  await flushPromises();
  expect(mocks.additionalInterests).toHaveBeenCalledWith({ search: "First", per_page: 20 });
  firstMortgage.vm.$emit("item-select", {
    value: {
      id: 33,
      name: "First Mortgage",
      address1: "10 King Street",
      address2: "Suite 2",
      city: "Toronto",
      province: "ON",
      postal_code: "M1M 1M1",
      created_at: null,
    },
  });
  await flushPromises();

  await click("Add mortgage");
  const secondMortgage = wrapper.findAllComponents(AutoComplete)[1]!;
  secondMortgage.vm.$emit("update:modelValue", "Second Mortgage");
  await flushPromises();
  await click("Save as Quote");

  const payload = mocks.create.mock.calls[0]?.[1] as PolicyRewriteQuoteInput<RewriteHomeContract>;
  expect(payload.contract_data.locations[0]?.mortgages).toEqual([
    {
      name: "First Mortgage",
      address: "10 King Street, Suite 2",
      city: "Toronto",
      province: "ON",
      postal_code: "M1M 1M1",
    },
    {
      name: "Second Mortgage",
      address: null,
      city: null,
      province: null,
      postal_code: null,
    },
  ]);
});

it("keeps PDF extraction in a preview until explicitly applied and never saves it automatically", async () => {
  mocks.parseQuote.mockResolvedValue(homePreview());
  await open();
  await choosePolicyType("homeowner");
  const input = wrapper.find('input[type="file"]');
  const file = new File(["quote"], "home-quote.pdf", { type: "application/pdf" });
  Object.defineProperty(input.element, "files", { configurable: true, value: [file] });
  await input.trigger("change");
  await flushPromises();

  expect(wrapper.text()).toContain("PDF import preview");
  expect(wrapper.text()).toContain("Applying adds the extracted property as a location");
  expect(wrapper.text()).toContain("Verify the replacement-cost limit.");
  expect(mocks.create).not.toHaveBeenCalled();

  await click("Apply extracted details");
  expect(wrapper.text()).toContain("Required coverages not found in the PDF");
  const sewerBackupToggle = wrapper
    .findAllComponents(Checkbox)
    .find((item) => item.props("inputId") === "home-endorsement-sewer_backup");
  expect(sewerBackupToggle?.props("modelValue")).toBe(false);
  expect(
    wrapper
      .findAllComponents(Select)
      .find((item) => item.props("inputId") === "home-property-in_law_suite")
      ?.props("modelValue"),
  ).toBe(false);
  expect(
    wrapper
      .findAllComponents(InputNumber)
      .find((item) => item.props("inputId") === "home-property-metres_to_hydrant")
      ?.props("modelValue"),
  ).toBe(150);
  const occupiedSince = wrapper.find('input[type="date"]').element;
  expect(occupiedSince).toBeInstanceOf(HTMLInputElement);
  expect((occupiedSince as HTMLInputElement).value).toBe("2024-08-08");
  expect(mocks.create).not.toHaveBeenCalled();
  await click("Save as Quote");
  const payload = mocks.create.mock.calls[0]?.[1] as PolicyRewriteQuoteInput<RewriteHomeContract>;
  expect(payload).toMatchObject({
    start_date: "2026-12-01",
    expiry_date: "2027-12-01",
    premium: 1900,
    contract_data: {
      schema_version: 2,
      locations: [
        expect.objectContaining({
          policy_type: "homeowner",
          property: expect.objectContaining({
            risk_address: "11 Imported Street",
            year_built: 1998,
            num_stories: 1,
            dwelling_occupied_since: "2024-08-08",
            in_law_suite: false,
            metres_to_hydrant: 150,
          }),
          coverages: expect.arrayContaining([
            expect.objectContaining({ code: "dwelling", source_pages: [1] }),
            expect.objectContaining({ code: "other:carrier_special", source_pages: [2] }),
            expect.objectContaining({ code: "contents", status: "included" }),
            expect.objectContaining({ code: "liability", status: "included" }),
            expect.objectContaining({ code: "sewer_backup", status: "unavailable" }),
          ]),
        }),
      ],
    },
  });
});

it("marks a parsed Home endorsement as taken when the parser finds it included", async () => {
  mocks.parseQuote.mockResolvedValue({
    ...homePreview(),
    coverages: [
      ...homePreview().coverages,
      {
        code: "sewer_backup",
        label: "Sewer backup",
        status: "included",
        limit_amount: 25000,
        deductible: 1000,
        premium: null,
        source_pages: [2],
      },
    ],
  });
  await open();
  await choosePolicyType("homeowner");
  const input = wrapper.find('input[type="file"]');
  Object.defineProperty(input.element, "files", {
    configurable: true,
    value: [new File(["quote"], "home-quote.pdf", { type: "application/pdf" })],
  });
  await input.trigger("change");
  await flushPromises();
  await click("Apply extracted details");

  const sewerBackupToggle = wrapper
    .findAllComponents(Checkbox)
    .find((item) => item.props("inputId") === "home-endorsement-sewer_backup");
  expect(sewerBackupToggle?.props("modelValue")).toBe(true);

  await click("Save as Quote");
  const payload = mocks.create.mock.calls[0]?.[1] as PolicyRewriteQuoteInput<RewriteHomeContract>;
  expect(payload.contract_data.locations[0]?.coverages).toContainEqual(
    expect.objectContaining({
      code: "sewer_backup",
      status: "included",
      limit_amount: 25000,
      deductible: 1000,
    }),
  );
});

it("waits for a policy type before adding required rows after an ambiguous import", async () => {
  mocks.parseQuote.mockResolvedValue({
    ...homePreview(),
    policy_type: null,
    coverages: [],
  });
  await open();
  const input = wrapper.find('input[type="file"]');
  const file = new File(["quote"], "home-quote.pdf", { type: "application/pdf" });
  Object.defineProperty(input.element, "files", { configurable: true, value: [file] });
  await input.trigger("change");
  await flushPromises();
  await click("Apply extracted details");

  expect(wrapper.text()).not.toContain("Required coverages not found in the PDF");
  await choosePolicyType("tenant");
  await wrapper
    .findAllComponents(Tab)
    .find((item) => item.props("value") === "property")!
    .trigger("click");
  expect(wrapper.text()).toContain("Always included");
  expect(wrapper.text()).not.toContain("Other source coverages");
});

it("keeps each location's policy type, property, and coverages separate", async () => {
  await open();
  await wrapper
    .findAllComponents(Tab)
    .find((item) => item.props("value") === "property")!
    .trigger("click");
  await choosePolicyType("homeowner");
  await wrapper.find("#home-property-risk_address").setValue("11 Lake Road");
  await flushPromises();

  await click("Add location");
  await choosePolicyType("condo");

  const locationSelect = wrapper
    .findAllComponents(Select)
    .find((item) => item.props("inputId") === "home-location-select")!;
  const locationOptions = locationSelect.props("options") as Array<{
    label: string;
    value: string;
  }>;
  expect(locationOptions).toHaveLength(2);
  locationSelect.vm.$emit("update:modelValue", locationOptions[0]!.value);
  await flushPromises();
  expect(
    wrapper
      .findAllComponents(Select)
      .find((item) => item.props("inputId") === "home-policy-type")!
      .props("modelValue"),
  ).toBe("homeowner");
  expect((wrapper.find("#home-property-risk_address").element as HTMLInputElement).value).toBe(
    "11 Lake Road",
  );

  locationSelect.vm.$emit("update:modelValue", locationOptions[1]!.value);
  await flushPromises();
  expect(
    wrapper
      .findAllComponents(Select)
      .find((item) => item.props("inputId") === "home-policy-type")!
      .props("modelValue"),
  ).toBe("condo");
  await click("Save as Quote");

  const payload = mocks.create.mock.calls[0]?.[1] as PolicyRewriteQuoteInput<RewriteHomeContract>;
  expect(payload.contract_data.locations).toHaveLength(2);
  expect(payload.contract_data.locations.map((location) => location.policy_type)).toEqual([
    "homeowner",
    "condo",
  ]);
  expect(payload.contract_data.locations[0]?.property.risk_address).toBe("11 Lake Road");
  expect(
    payload.contract_data.locations[0]?.coverages.some((coverage) => coverage.code === "dwelling"),
  ).toBe(true);
  expect(
    payload.contract_data.locations[1]?.coverages.some((coverage) => coverage.code === "dwelling"),
  ).toBe(false);
});

it("imports a second PDF as a new location without changing the existing location or policy values", async () => {
  mocks.parseQuote.mockResolvedValue(homePreview());
  await open();
  await wrapper
    .findAllComponents(Tab)
    .find((item) => item.props("value") === "property")!
    .trigger("click");
  await choosePolicyType("tenant");
  await wrapper.find("#home-property-risk_address").setValue("First insured address");
  await flushPromises();
  const input = wrapper.find('input[type="file"]');
  Object.defineProperty(input.element, "files", {
    configurable: true,
    value: [new File(["quote"], "second-home.pdf", { type: "application/pdf" })],
  });
  await input.trigger("change");
  await flushPromises();
  await click("Apply extracted details");

  const locationSelect = wrapper
    .findAllComponents(Select)
    .find((item) => item.props("inputId") === "home-location-select")!;
  const options = locationSelect.props("options") as Array<{ label: string; value: string }>;
  expect(options).toHaveLength(2);
  expect((wrapper.find("#home-property-risk_address").element as HTMLInputElement).value).toBe(
    "11 Imported Street",
  );
  locationSelect.vm.$emit("update:modelValue", options[0]!.value);
  await flushPromises();
  expect((wrapper.find("#home-property-risk_address").element as HTMLInputElement).value).toBe(
    "First insured address",
  );

  await click("Save as Quote");
  const payload = mocks.create.mock.calls[0]?.[1] as PolicyRewriteQuoteInput<RewriteHomeContract>;
  expect(payload.contract_data.locations.map((location) => location.property.risk_address)).toEqual(
    ["First insured address", "11 Imported Street"],
  );
  expect(payload.start_date).not.toBe(homePreview().term.effective_date);
  expect(payload.premium).toBeNull();
});

it("loads saved Home contract values and updates the same quote with its version", async () => {
  const quote = homeQuote();
  await open(quote);
  expect(mocks.catalogue).toHaveBeenCalledWith("condo");
  expect(
    wrapper
      .findAllComponents(Select)
      .find((item) => item.props("inputId") === "home-policy-type")!
      .props("modelValue"),
  ).toBe("condo");

  await click("Save changes");
  expect(mocks.update).toHaveBeenCalledWith(
    "100001",
    9,
    expect.objectContaining({
      version: 7,
      premium: 1800,
      contract_data: expect.objectContaining({
        schema_version: 2,
        locations: [
          expect.objectContaining({
            policy_type: "condo",
            property: expect.objectContaining({
              ...quote.contract_data.locations[0]!.property,
              base_deductible: 1000,
              all_peril_deductible: null,
              unit_owners_protection: true,
            }),
            coverages: expect.arrayContaining([
              expect.objectContaining({ code: "other:all_risk_contents", status: "unknown" }),
              expect.objectContaining({ code: "sewer_backup", status: "unavailable" }),
            ]),
          }),
        ],
      }),
    }),
  );
  expect(mocks.create).not.toHaveBeenCalled();
});

it("restores decimal-string deductibles from saved quotes and switches ALE to Rental Income for rental properties", async () => {
  const quote = homeQuote();
  const location = quote.contract_data.locations[0]!;
  location.policy_type = "homeowner";
  location.property = {
    ...location.property,
    occupancy_type: "owner_occupied",
    base_deductible: "1500.00" as unknown as number,
    water_damage_deductible: "2500.00" as unknown as number,
    all_peril_deductible: null,
  };
  location.coverages = [
    {
      code: "dwelling",
      label: "Dwelling",
      status: "included",
      limit_amount: "500000.00" as unknown as number,
      deductible: null,
      premium: null,
      source_pages: [],
    },
    {
      code: "detached_structures",
      label: "Detached Private Structures",
      status: "included",
      limit_amount: "50000.00" as unknown as number,
      deductible: null,
      premium: null,
      source_pages: [],
    },
    {
      code: "contents",
      label: "Contents",
      status: "included",
      limit_amount: "300000.00" as unknown as number,
      deductible: null,
      premium: null,
      source_pages: [],
    },
    {
      code: "additional_living",
      label: "Additional Living Expenses",
      status: "included",
      limit_amount: "100000.00" as unknown as number,
      deductible: null,
      premium: null,
      source_pages: [],
    },
    {
      code: "liability",
      label: "Personal Liability",
      status: "included",
      limit_amount: "2000000.00" as unknown as number,
      deductible: null,
      premium: null,
      source_pages: [],
    },
    {
      code: "sewer_backup",
      label: "Sewer Backup",
      status: "included",
      limit_amount: "50000.00" as unknown as number,
      deductible: "2500.00" as unknown as number,
      premium: null,
      source_pages: [],
    },
  ];

  await open(quote);
  await wrapper
    .findAllComponents(Tab)
    .find((item) => item.props("value") === "property")!
    .trigger("click");
  await flushPromises();

  const baseDeductible = wrapper
    .findAllComponents(Select)
    .find((item) => item.props("inputId") === "home-policy-field-base_deductible")!;
  const waterDeductible = wrapper
    .findAllComponents(Select)
    .find((item) => item.props("inputId") === "home-policy-field-water_damage_deductible")!;
  const sewerDeductible = wrapper
    .findAllComponents(Select)
    .find((item) =>
      (item.props("options") as Array<{ label: string; value: unknown }> | undefined)?.some(
        (option) => option.label === "Use base deductible ($1,500)" && option.value === null,
      ),
    )!;

  expect(baseDeductible.props("modelValue")).toBe(1500);
  expect(waterDeductible.props("modelValue")).toBe(2500);
  expect(sewerDeductible.props("modelValue")).toBe(2500);
  expect(
    (sewerDeductible.props("options") as Array<{ label: string; value: unknown }>).some((opt) =>
      opt.label.includes("(from source)"),
    ),
  ).toBe(false);

  expect(wrapper.text()).toContain("Additional Living Expenses");
  const occupancySelect = wrapper
    .findAllComponents(Select)
    .find((item) => item.props("inputId") === "home-property-occupancy_type")!;
  occupancySelect.vm.$emit("update:modelValue", "rental_property");
  await flushPromises();

  expect(wrapper.text()).toContain("Rental Income");
  expect(wrapper.text()).not.toContain("Additional Living Expenses");

  baseDeductible.vm.$emit("update:modelValue", 2000);
  await flushPromises();

  await click("Save changes");
  expect(mocks.update).toHaveBeenCalledWith(
    "100001",
    9,
    expect.objectContaining({
      contract_data: expect.objectContaining({
        locations: [
          expect.objectContaining({
            property: expect.objectContaining({
              occupancy_type: "rental_property",
              base_deductible: 2000,
              water_damage_deductible: 2500,
            }),
            coverages: expect.arrayContaining([
              expect.objectContaining({
                code: "additional_living",
                label: "Rental Income",
                limit_amount: 100000,
              }),
              expect.objectContaining({
                code: "sewer_backup",
                deductible: 2500,
              }),
            ]),
          }),
        ],
      }),
    }),
  );
});
