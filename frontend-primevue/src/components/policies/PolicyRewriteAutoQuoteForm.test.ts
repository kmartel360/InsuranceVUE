import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Button from "primevue/button";
import Tab from "primevue/tab";
import TabPanel from "primevue/tabpanel";
import InputNumber from "primevue/inputnumber";
import Select from "primevue/select";
import Tooltip from "primevue/tooltip";
import VehicleCard from "@/modules/policy-rewrite/components/RewriteAutoVehicleCard.vue";
import DriverCard from "@/modules/policy-rewrite/components/RewriteAutoDriverCard.vue";
import VehicleCoverageGrid from "@/modules/policy-rewrite/components/RewriteAutoVehicleCoverageGrid.vue";
import AutoQuoteImportPreview from "@/modules/policy-rewrite/components/RewriteAutoQuoteImportPreview.vue";
import PolicyInformationPanel from "@/modules/policy-rewrite/components/RewritePolicyInformationPanel.vue";
import ApplicationRemarks from "@/modules/policy-rewrite/components/RewriteAutoApplicationRemarks.vue";
import MemberFinderDialog from "@/components/members/MemberFinderDialog.vue";
import Checkbox from "primevue/checkbox";
import type { Account, AccountMember } from "@/services/accountsApi";
import {
  mapRewriteAutoPdf,
  type PolicyRewriteQuote,
  type RewriteAutoApplicationRemarks,
} from "@/services/policyRewriteApi";
import {
  defaultCoverages,
  type AppliedQuoteResult,
} from "@/modules/policy-rewrite/services/autoEditor";
import PolicyRewriteAutoQuoteForm from "./PolicyRewriteAutoQuoteForm.vue";
import catalogueFixture from "@/services/__fixtures__/autoCoverageCatalogue.json";

const mocks = vi.hoisted(() => ({
  options: vi.fn(),
  create: vi.fn(),
  update: vi.fn(),
  toast: vi.fn(),
  parsePdf: vi.fn(),
  linkMember: vi.fn(),
  getAccount: vi.fn(),
  listMembers: vi.fn(),
  history: vi.fn(),
  updateMember: vi.fn(),
  catalogue: vi.fn(),
}));
vi.mock("@/modules/policy-rewrite/services/autoCoverageCatalogueApi", () => ({
  autoCoverageCatalogueApi: { get: mocks.catalogue },
}));
vi.mock("@/services/policyRewriteApi", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/services/policyRewriteApi")>()),
  policyRewriteApi: {
    quoteOptions: mocks.options,
    createAutoQuote: mocks.create,
    updateAutoQuote: mocks.update,
    parseAutoQuotePdf: mocks.parsePdf,
  },
}));
vi.mock("@/services/membersApi", () => ({
  membersApi: {
    linkToAccount: mocks.linkMember,
    listForAccount: mocks.listMembers,
    updateOnAccount: mocks.updateMember,
  },
}));
vi.mock("@/services/accountsApi", () => ({
  accountsApi: { get: mocks.getAccount },
}));
vi.mock("@/modules/policy-rewrite/services/autoReferenceApi", () => ({
  autoReferenceApi: { getLatestDriverForMember: mocks.history },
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
    named_insureds: [
      {
        member_id: 2,
        first_name: "Jane",
        last_name: "Doe",
        company_name: null,
        date_of_birth: "1990-02-01",
      },
    ],
    contract_data: {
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
let restoreClock: () => void;
beforeEach(() => {
  const wallClock = Date.now.bind(Date);
  let latest = 0;
  const clock = vi.spyOn(Date, "now").mockImplementation(() => {
    latest = Math.max(latest, wallClock());
    return latest;
  });
  restoreClock = () => clock.mockRestore();
  mocks.catalogue.mockResolvedValue(structuredClone(catalogueFixture));
  mocks.options.mockResolvedValue({ agreements: [agreement], auto_lines_of_business: [] });
  mocks.create.mockResolvedValue({});
  mocks.update.mockResolvedValue({});
  mocks.history.mockResolvedValue({ data: null, candidates: [] });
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
  restoreClock();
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
async function open(
  quote?: PolicyRewriteQuote,
  otherMembers: AccountMember[] = [],
  changeDraft?: {
    effectiveDate: string;
    save: (payload: import("@/services/policyRewriteApi").PolicyRewriteQuoteInput) => Promise<void>;
    issue?: (
      payload: import("@/services/policyRewriteApi").PolicyRewriteQuoteInput,
    ) => Promise<void>;
  },
  slots?: Record<string, string>,
) {
  wrapper = mount(PolicyRewriteAutoQuoteForm, {
    props: {
      customerCode: "100001",
      members: [member, ...otherMembers],
      quote: quote ?? null,
      account,
      ...(changeDraft ? { changeDraft } : {}),
    },
    ...(slots ? { slots } : {}),
    global: {
      plugins: [PrimeVue],
      components: { Tab, TabPanel },
      directives: { tooltip: Tooltip },
      stubs: { teleport: true },
    },
  });
  await flushPromises();
}
async function click(label: string) {
  const button = wrapper
    .findAllComponents(Button)
    .find((button) => button.props("label") === label)!;
  expect(
    button.attributes("disabled"),
    `${label}: busy events ${JSON.stringify(wrapper.emitted("busy"))}`,
  ).toBeUndefined();
  button.vm.$emit("click");
  await flushPromises();
}
async function tab(value: string) {
  await wrapper
    .findAllComponents(Tab)
    .find((item) => item.props("value") === value)!
    .trigger("click");
  await flushPromises();
}

it("keeps a renewal's insurer issuance basis and identity without substituting NBS options", async () => {
  const quote = existingQuote();
  quote.renewal_of_id = 1;
  quote.premium = 0;
  quote.commission_basis.transaction_type = "RWL";
  await open(quote);
  expect(mocks.options).not.toHaveBeenCalled();
  expect(wrapper.findComponent(PolicyInformationPanel).props()).toMatchObject({
    renewalIdentity: true,
  });
  expect(
    wrapper
      .findAllComponents(Select)
      .find((select) => select.props("placeholder") === "Select an eligible insurer agreement")!
      .props("disabled"),
  ).toBe(true);
  await click("Save changes");
  expect(mocks.update).toHaveBeenCalled();
  expect(mocks.create).not.toHaveBeenCalled();
});
it.each([null, -1])(
  "rejects unknown/negative renewal draft premium %s without a write",
  async (premium) => {
    const quote = existingQuote();
    quote.renewal_of_id = 1;
    quote.premium = premium;
    await open(quote);
    await click("Save changes");
    expect(wrapper.text()).toContain(
      "A renewal requires a known nonnegative premium, including $0.",
    );
    expect(mocks.update).not.toHaveBeenCalled();
  },
);
it("uses the saved term agreement for change drafts and never calls quote mutation APIs", async () => {
  const save = vi.fn().mockResolvedValue(undefined);
  const quote = existingQuote();
  quote.status = "issued";
  await open(quote, [], { effectiveDate: "2027-01-01", save });
  expect(mocks.options).not.toHaveBeenCalled();
  expect(mocks.catalogue).toHaveBeenCalledWith("2027-01-01");
  expect(wrapper.findComponent(PolicyInformationPanel).props()).toMatchObject({
    lockedIdentity: true,
  });
  expect(
    wrapper.findAllComponents(Button).some((button) => button.props().label === "Import from PDF"),
  ).toBe(false);
  expect(
    wrapper
      .findAllComponents(Select)
      .find((select) => select.props().placeholder === "Select an eligible insurer agreement")
      ?.props().disabled,
  ).toBe(true);
  await click("Save change draft");
  expect(save).toHaveBeenCalledTimes(1);
  expect(mocks.update).not.toHaveBeenCalled();
  expect(mocks.create).not.toHaveBeenCalled();
  expect(wrapper.emitted("saved")).toEqual([[]]);
});
it("saves Auto asset corrections through the supplied callback rather than quote or change APIs", async () => {
  const save = vi.fn().mockResolvedValue(undefined);
  const quote = { ...existingQuote(), status: "issued" as const };
  await open(quote, [], { effectiveDate: quote.start_date, save });
  await wrapper.setProps({ assetCorrection: true });
  await click("Save assets");
  expect(save).toHaveBeenCalledOnce();
  expect(mocks.update).not.toHaveBeenCalled();
  expect(mocks.create).not.toHaveBeenCalled();
});
it.each([1, 2])(
  "imports a v%s PDF into Auto asset corrections without changing policy information or saving automatically",
  async (schemaVersion) => {
    const save = vi.fn().mockResolvedValue(undefined);
    const quote = { ...existingQuote(), status: "issued" as const, premium: 1750 };
    quote.contract_data.application_remarks = {
      underwriter_name: "Saved underwriter",
      vehicle_records: [
        { vehicle_key: "vehicle-one", coverage_discussions: { collision: "declined" } },
      ],
    };
    await open(quote, [], { effectiveDate: quote.start_date, save });
    await wrapper.setProps({ assetCorrection: true });
    expect(
      wrapper
        .findAllComponents(Button)
        .some((button) => button.props().label === "Import from PDF"),
    ).toBe(true);
    const result = pdfResult();
    if (schemaVersion === 2) result.schema_version = 2;
    result.premium = 9900;
    result.carrier = "Different PDF insurer";
    await uploadPdf(result);
    if (schemaVersion === 2) {
      expect(wrapper.findComponent(AutoQuoteImportPreview).props()).toMatchObject({
        assetsOnly: true,
      });
    }
    expect(save).not.toHaveBeenCalled();
    await click("Apply PDF import");
    expect(save).not.toHaveBeenCalled();
    expect(mocks.options).not.toHaveBeenCalled();
    await click("Save assets");
    expect(save, wrapper.text()).toHaveBeenCalledWith(
      expect.objectContaining({
        policy_number: quote.policy_number,
        start_date: quote.start_date,
        expiry_date: quote.expiry_date,
        premium: quote.premium,
        insurance_company_id: quote.insurance_company_id,
        commission_agreement_id: quote.commission_agreement_id,
        named_insured_ids: [member.id],
        contract_data: expect.objectContaining({
          vehicles: [expect.objectContaining({ make: "Toyota", model: "Camry" })],
          drivers: [expect.objectContaining({ member_id: member.id, licence_number: "G1234" })],
          application_remarks: { underwriter_name: "Saved underwriter", vehicle_records: [] },
        }),
      }),
    );
    expect(mocks.update).not.toHaveBeenCalled();
    expect(mocks.create).not.toHaveBeenCalled();
  },
);
it("allows a Changes tab in the change editor without changing draft save behavior", async () => {
  const save = vi.fn().mockResolvedValue(undefined);
  await open(
    existingQuote(),
    [],
    { effectiveDate: "2027-01-01", save },
    {
      "extra-tabs": '<Tab value="changes">Changes</Tab>',
      "extra-panels":
        '<TabPanel value="changes"><p data-test="saved-comparison">Saved changes</p></TabPanel>',
    },
  );
  await tab("changes");
  expect(wrapper.find('[data-test="saved-comparison"]').isVisible()).toBe(true);
  await click("Save change draft");
  expect(save).toHaveBeenCalledOnce();
  expect(mocks.update).not.toHaveBeenCalled();
  expect(mocks.create).not.toHaveBeenCalled();
});
it("reloads the catalogue for a changed effective date without replacing saved coverage or rates", async () => {
  const save = vi.fn().mockRejectedValue(new Error("The draft is stale. Review current coverage."));
  await open(existingQuote(), [], { effectiveDate: "2027-01-01", save });
  await wrapper.setProps({ changeDraft: { effectiveDate: "2027-02-01", save } });
  await flushPromises();
  expect(mocks.catalogue).toHaveBeenLastCalledWith("2027-02-01");
  expect(mocks.options).not.toHaveBeenCalled();
  await click("Save change draft");
  expect(wrapper.text()).toContain("The draft is stale. Review current coverage.");
  expect(wrapper.emitted("saved")).toBeUndefined();
  expect(save).toHaveBeenCalledWith(
    expect.objectContaining({
      commission_agreement_id: 5,
      insurance_company_id: 3,
      start_date: "2026-11-05",
      contract_data: expect.objectContaining({
        vehicles: [
          expect.objectContaining({
            vehicle_key: "vehicle-one",
            coverages: [expect.objectContaining({ coverage_code: "tpl", state: "included" })],
          }),
        ],
      }),
    }),
  );
});

it("offers Issue Change beside draft saving and sends the validated edits to its callback", async () => {
  const save = vi.fn().mockResolvedValue(undefined);
  const issue = vi.fn().mockResolvedValue(undefined);
  await open(existingQuote(), [], { effectiveDate: "2027-01-01", save, issue });
  expect(wrapper.findAllComponents(Button).map((button) => button.props().label)).toContain(
    "Save change draft",
  );
  await click("Issue Change");
  expect(issue).toHaveBeenCalledExactlyOnceWith(
    expect.objectContaining({
      contract_data: expect.objectContaining({ vehicles: expect.any(Array) }),
      commission_agreement_id: 5,
    }),
  );
  expect(save).not.toHaveBeenCalled();
  expect(mocks.update).not.toHaveBeenCalled();
  expect(mocks.create).not.toHaveBeenCalled();
  expect(wrapper.emitted("saved")).toEqual([["issue"]]);
});

it("preserves the editor and does not emit issue success when preparation fails", async () => {
  const issue = vi.fn().mockRejectedValue(new Error("Review failed. Check the saved change."));
  await open(existingQuote(), [], { effectiveDate: "2027-01-01", save: vi.fn(), issue });
  await click("Issue Change");
  expect(wrapper.text()).toContain("Review failed. Check the saved change.");
  expect(wrapper.emitted("saved")).toBeUndefined();
  expect(
    wrapper
      .findAllComponents(Button)
      .find((button) => button.props().label === "Issue Change")!
      .attributes("disabled"),
  ).toBeUndefined();
});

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
  const input = wrapper.find<HTMLInputElement>('input[aria-label="Applied quote PDF"]');
  Object.defineProperty(input.element, "files", { configurable: true, value: [file] });
  await input.trigger("change");
  await flushPromises();
  return file;
}

describe("Rewrite Auto quote workspace", () => {
  async function editDriverIdentity() {
    await tab("drivers");
    wrapper.findComponent(DriverCard).vm.$emit("update:modelValue", {
      ...existingQuote().contract_data.drivers[0],
      first_name: "Janet",
      last_name: "Smith",
      date_of_birth: "1991-02-01",
    });
    await flushPromises();
  }

  it("requires explicit confirmation before updating a shared driver's identity", async () => {
    await open(existingQuote());
    await editDriverIdentity();
    await click("Save changes");
    expect(wrapper.text()).toContain("Confirm shared member corrections");
    expect(wrapper.text()).toContain("First name: Jane");
    expect(wrapper.text()).toContain("Last name: Doe");
    expect(wrapper.text()).toContain("Birth date: 1990-02-01");
    expect(mocks.updateMember).not.toHaveBeenCalled();
    expect(mocks.update).not.toHaveBeenCalled();
    await click("Keep editing");
    expect(mocks.updateMember).not.toHaveBeenCalled();
    expect(
      wrapper.findComponent(DriverCard).find('input[placeholder="Jane"]').element,
    ).toHaveProperty("value", "Janet");
  });

  it("saves confirmed member corrections with their loaded version before saving the quote", async () => {
    mocks.updateMember.mockResolvedValue({
      ...member,
      version: 2,
      first_name: "Janet",
      last_name: "Smith",
      dob: "1991-02-01",
    });
    await open(existingQuote());
    await editDriverIdentity();
    await click("Save changes");
    await click("Update members and save quote");
    expect(mocks.updateMember).toHaveBeenCalledWith(
      "100001",
      2,
      { first_name: "Janet", last_name: "Smith", dob: "1991-02-01" },
      { member_version: 1 },
    );
    expect(mocks.updateMember.mock.invocationCallOrder[0]).toBeLessThan(
      mocks.update.mock.invocationCallOrder[0]!,
    );
    expect(mocks.update.mock.calls[0][2].contract_data.drivers[0]).toMatchObject({
      member_id: 2,
      first_name: "Janet",
      last_name: "Smith",
      date_of_birth: "1991-02-01",
    });
  });

  it("retains confirmed member corrections after a quote conflict without repeating the profile update", async () => {
    mocks.updateMember.mockResolvedValue({
      ...member,
      version: 2,
      first_name: "Janet",
      last_name: "Smith",
      dob: "1991-02-01",
    });
    mocks.update.mockRejectedValue({
      response: { status: 409, data: { message: "Quote version conflict" } },
    });
    await open(existingQuote());
    await editDriverIdentity();
    await click("Save changes");
    await click("Update members and save quote");
    expect(wrapper.text()).toContain("Quote version conflict");
    expect(wrapper.text()).toContain(
      "profile corrections remain saved even if the quote cannot be saved",
    );
    await click("Save changes");
    expect(mocks.updateMember).toHaveBeenCalledOnce();
    expect(mocks.update).toHaveBeenCalledTimes(2);
    expect(mocks.update.mock.calls[1][2].version).toBe(7);
  });

  it("stops on a member version conflict, preserves proposed corrections, and requires review before retrying", async () => {
    mocks.updateMember.mockRejectedValue({
      response: { status: 409, data: { message: "Member version conflict" } },
    });
    await open(existingQuote());
    await editDriverIdentity();
    await click("Save changes");
    await click("Update members and save quote");
    expect(wrapper.text()).toContain("Member version conflict");
    expect(wrapper.text()).toContain("The quote was not saved");
    expect(mocks.update).not.toHaveBeenCalled();
    expect(mocks.updateMember).toHaveBeenCalledOnce();
    mocks.getAccount.mockResolvedValue({ ...account, version: 4 });
    mocks.listMembers.mockResolvedValue([{ ...member, version: 3, first_name: "Janice" }]);
    await click("Reload account members");
    expect(
      wrapper.findComponent(DriverCard).find('input[placeholder="Jane"]').element,
    ).toHaveProperty("value", "Janet");
    await click("Save changes");
    expect(wrapper.text()).toContain("First name: Janice");
    mocks.updateMember.mockResolvedValue({
      ...member,
      version: 4,
      first_name: "Janet",
      last_name: "Smith",
      dob: "1991-02-01",
    });
    await click("Update members and save quote");
    expect(mocks.updateMember.mock.calls[1]?.[3]).toEqual({ member_version: 3 });
    expect(mocks.update).toHaveBeenCalledOnce();
  });

  it("does not rewrite member identity merely because a saved contract snapshot differs", async () => {
    const quote = existingQuote();
    quote.contract_data.drivers[0]!.first_name = "Recorded name";
    quote.contract_data.drivers[0]!.date_of_birth = "1980-01-01";
    await open(quote);
    await click("Save changes");
    expect(mocks.update).toHaveBeenCalledOnce();
    expect(mocks.updateMember).not.toHaveBeenCalled();
  });

  it("identifies earlier saved profiles if a later member update fails and does not save the quote", async () => {
    const otherMember = { ...member, id: 8, first_name: "Alex" };
    const quote = existingQuote();
    quote.contract_data.drivers.push({
      member_id: 8,
      role: "occasional",
      first_name: "Alex",
      last_name: "Doe",
    });
    await open(quote, [otherMember]);
    await tab("drivers");
    const cards = wrapper.findAllComponents(DriverCard);
    cards[0]!.vm.$emit("update:modelValue", {
      ...quote.contract_data.drivers[0],
      first_name: "Janet",
      last_name: "Doe",
    });
    cards[1]!.vm.$emit("update:modelValue", {
      ...quote.contract_data.drivers[1],
      first_name: "Sam",
      last_name: "Doe",
    });
    await flushPromises();
    mocks.updateMember
      .mockResolvedValueOnce({ ...member, first_name: "Janet", version: 2 })
      .mockRejectedValueOnce({
        response: { status: 409, data: { message: "Second member changed" } },
      });
    await click("Save changes");
    await click("Update members and save quote");
    expect(wrapper.text()).toContain("Shared member identity saved for Janet Doe");
    expect(wrapper.text()).toContain("Second member changed");
    expect(mocks.update).not.toHaveBeenCalled();
    expect(mocks.updateMember).toHaveBeenCalledTimes(2);
  });

  it("updates only explicitly corrected identity fields without clearing an unedited member birth date", async () => {
    mocks.updateMember.mockResolvedValue({ ...member, first_name: "Janet", version: 2 });
    await open(existingQuote());
    await tab("drivers");
    wrapper.findComponent(DriverCard).vm.$emit("update:modelValue", {
      ...existingQuote().contract_data.drivers[0],
      first_name: "Janet",
      last_name: "Doe",
    });
    await flushPromises();
    await click("Save changes");
    await click("Update members and save quote");
    expect(mocks.updateMember.mock.calls[0]?.[2]).toEqual({ first_name: "Janet" });
  });

  it("preserves unknown recorded coverage without applying new defaults or offering a state dropdown", async () => {
    const quote = existingQuote();
    quote.contract_data.vehicles[0]!.coverages = [{ coverage_code: "tpl", state: "unknown" }];
    await open(quote);
    expect(wrapper.text()).not.toContain("Coverage defaults applied to this draft");
    expect(mocks.update).not.toHaveBeenCalled();
    await tab("vehicles");
    const checks = wrapper.findAllComponents(Checkbox);
    expect(checks.filter((item) => item.props("disabled")).length).toBeGreaterThanOrEqual(1);
    expect(
      wrapper
        .findAllComponents(Select)
        .some((item) => item.props("options")?.some((option) => option?.value === "unknown")),
    ).toBe(false);
    expect(wrapper.findComponent(VehicleCoverageGrid).props()).toEqual(
      expect.objectContaining({
        modelValue: [
          expect.objectContaining({ coverage_code: "tpl", is_waived: true, limit_amount: null }),
        ],
      }),
    );
  });

  it("uses catalogue defaults for a fresh vehicle without persisting on load", async () => {
    await open();
    await tab("vehicles");
    expect(wrapper.findComponent(VehicleCoverageGrid).props()).toEqual(
      expect.objectContaining({
        modelValue: expect.arrayContaining([
          expect.objectContaining({
            coverage_code: "collision",
            is_waived: true,
            deductible: 1000,
          }),
          expect.objectContaining({
            coverage_code: "opcf27",
            is_waived: true,
            limit_amount: 50000,
          }),
        ]),
      }),
    );
    expect(mocks.create).not.toHaveBeenCalled();
  });

  it("preserves the draft when the catalogue fails and loads it after an explicit retry", async () => {
    mocks.catalogue.mockRejectedValueOnce(new Error("network"));
    await open(existingQuote());
    expect(mocks.catalogue).toHaveBeenCalledTimes(1);
    await tab("vehicles");
    expect(wrapper.findComponent(VehicleCoverageGrid).exists()).toBe(false);
    expect(mocks.update).not.toHaveBeenCalled();
    await tab("policy-information");
    await click("Retry agreements and coverages");
    await tab("vehicles");
    expect(wrapper.findComponent(VehicleCoverageGrid).props()).toEqual(
      expect.objectContaining({
        modelValue: [expect.objectContaining({ coverage_code: "tpl", limit_amount: 2000000 })],
      }),
    );
  });

  it("roundtrips custom mailing and risk fields through the actual Policy Information editor", async () => {
    await open(existingQuote());
    const editor = wrapper.findComponent(PolicyInformationPanel);
    editor.vm.$emit("update:modelValue", {
      policy_number: "CUSTOM",
      insurance_company_id: 3,
      start_date: "2026-11-05",
      expiry_date: "2027-11-05",
      premium: 0,
      named_insured_ids: [2],
      mailing_same_as_account: false,
      mailing_address1: "10 Main",
      mailing_address2: "Unit A",
      mailing_city: "Ottawa",
      mailing_province: "ON",
      mailing_postal_code: "K1A 0B1",
      risk_same_as_mailing: false,
      risk_address1: "20 Main",
      risk_address2: "Unit B",
      risk_city: "Toronto",
      risk_province: "ON",
      risk_postal_code: "M1M 1M1",
    });
    await flushPromises();
    await tab("vehicles");
    await click("Save changes");
    expect(mocks.update.mock.calls[0][2]).toMatchObject({
      policy_number: "CUSTOM",
      premium: 0,
      policy_information: {
        mailing_same_as_account: false,
        mailing_address1: "10 Main",
        mailing_address2: "Unit A",
        mailing_city: "Ottawa",
        mailing_province: "ON",
        mailing_postal_code: "K1A 0B1",
        risk_same_as_mailing: false,
        risk_address1: "20 Main",
        risk_address2: "Unit B",
        risk_city: "Toronto",
        risk_province: "ON",
        risk_postal_code: "M1M 1M1",
      },
    });
  });

  it("selects an existing account member and copies history without foreign vehicle IDs or legacy writes", async () => {
    const other = { ...member, id: 8, first_name: "Alex", accounts: [] };
    await open(existingQuote());
    await wrapper.setProps({ members: [member, other] });
    mocks.linkMember.mockResolvedValue({ ...other, account_version: 4 });
    mocks.history.mockResolvedValue({
      data: {
        id: 99,
        auto_policy_id: 100,
        member_id: 8,
        first_name: "Old name",
        last_name: "Old last",
        full_name: "Old name Old last",
        removed_date: "2025-01-01",
        licence_class: "M2",
        licence_number: "M1234",
        principal_vehicle_id: 555,
        occupation: "Teacher",
        convictions: [{ id: 19, conviction_type: "Speeding", severity: "Minor" }],
      },
    });
    await tab("drivers");
    await click("Add Driver");
    wrapper.findAllComponents(MemberFinderDialog).at(-1)!.vm.$emit("select", other);
    await flushPromises();
    expect(wrapper.text()).toContain("Link driver to account");
    expect(mocks.linkMember).not.toHaveBeenCalled();
    await click("Link member and continue");
    expect(mocks.linkMember).toHaveBeenCalledWith("100001", {
      member_id: 8,
      member_type: "contact",
      is_primary: false,
      account_version: 3,
    });
    expect(mocks.history).toHaveBeenCalledWith(8);
    expect(wrapper.findAllComponents(DriverCard), wrapper.text()).toHaveLength(2);
    await click("Save changes");
    expect(mocks.update.mock.calls[0][2].contract_data.drivers[1]).toMatchObject({
      member_id: 8,
      first_name: "Alex",
      licence_class: "M2",
      principal_vehicle_key: null,
      occupation: "Teacher",
      convictions: [{ conviction_type: "Speeding", severity: "Minor", date: null }],
    });
    expect(mocks.update.mock.calls[0][2].contract_data.drivers[1]).not.toHaveProperty(
      "principal_vehicle_id",
    );
    expect(mocks.update.mock.calls[0][2].contract_data.drivers[1]).not.toHaveProperty("full_name");
    expect(mocks.update.mock.calls[0][2].contract_data.drivers[1]).not.toHaveProperty(
      "removed_date",
    );
  });

  it("cancels external-member linking without account writes or driver changes", async () => {
    await open(existingQuote());
    await tab("drivers");
    await click("Add Driver");
    wrapper
      .findAllComponents(MemberFinderDialog)
      .at(-1)!
      .vm.$emit("select", { ...member, id: 8, accounts: [] });
    await flushPromises();
    const cancels = wrapper
      .findAllComponents(Button)
      .filter((button) => button.props("label") === "Cancel");
    cancels.at(-1)!.vm.$emit("click");
    await flushPromises();
    expect(mocks.linkMember).not.toHaveBeenCalled();
    expect(mocks.history).not.toHaveBeenCalled();
    await click("Save changes");
    expect(mocks.update.mock.calls[0][2].contract_data.drivers).toHaveLength(1);
  });

  it("offers conflicting history choices and never copies source policy or principal-vehicle IDs", async () => {
    const quote = existingQuote();
    quote.contract_data.drivers = [];
    mocks.history.mockResolvedValue({
      data: null,
      candidates: [
        {
          id: 20,
          first_name: "Old",
          last_name: "Name",
          licence_number: "G111",
          licence_class: "G",
          principal_vehicle_id: 555,
        },
        {
          id: 21,
          first_name: "Old",
          last_name: "Name",
          licence_number: "M222",
          licence_class: "M1",
          principal_vehicle_id: 777,
        },
      ],
    });
    await open(quote);
    await tab("drivers");
    await click("Add Driver");
    wrapper
      .findAllComponents(MemberFinderDialog)
      .at(-1)!
      .vm.$emit("select", { ...member, accounts: [] });
    await flushPromises();
    expect(wrapper.text()).toContain("Multiple driving histories found");
    expect(mocks.linkMember).not.toHaveBeenCalled();
    const choice = wrapper
      .findAllComponents(Button)
      .find((button) => button.props("label")?.includes("M222"));
    choice!.vm.$emit("click");
    await flushPromises();
    await click("Save changes");
    expect(mocks.update.mock.calls[0][2].contract_data.drivers).toEqual([
      expect.objectContaining({
        member_id: 2,
        first_name: "Jane",
        licence_number: "M222",
        licence_class: "M1",
        principal_vehicle_key: null,
      }),
    ]);
  });

  it("shows failed history lookups without applying a success-shaped empty driver", async () => {
    const quote = existingQuote();
    quote.contract_data.drivers = [];
    await open(quote);
    mocks.history.mockRejectedValue(new Error("History unavailable"));
    await tab("drivers");
    await click("Add Driver");
    wrapper
      .findAllComponents(MemberFinderDialog)
      .at(-1)!
      .vm.$emit("select", { ...member, accounts: [] });
    await flushPromises();
    expect(wrapper.text()).toContain("History unavailable");
    expect(wrapper.findAllComponents(DriverCard)).toHaveLength(0);
    expect(mocks.update).not.toHaveBeenCalled();
  });

  it("retains the driver draft after a link conflict and never retries automatically", async () => {
    await open(existingQuote());
    mocks.linkMember.mockRejectedValue({
      response: { status: 409, data: { message: "Account changed. Reload members." } },
    });
    await tab("drivers");
    await click("Add Driver");
    wrapper
      .findAllComponents(MemberFinderDialog)
      .at(-1)!
      .vm.$emit("select", { ...member, id: 8, accounts: [] });
    await flushPromises();
    await click("Link member and continue");
    expect(wrapper.text()).toContain("Account changed. Reload members.");
    expect(mocks.linkMember).toHaveBeenCalledTimes(1);
    expect(mocks.history).not.toHaveBeenCalled();
    expect(wrapper.findAllComponents(DriverCard)).toHaveLength(1);
  });

  it("allows creating a new account member from Add Driver and adds them directly as a driver", async () => {
    await open(existingQuote());
    mocks.linkMember.mockResolvedValue({
      id: 42,
      version: 1,
      account_version: 4,
      customer_code: "100001",
      member_type: "insured",
      relationship: null,
      company_name: null,
      first_name: "Sam",
      last_name: "Rivera",
      dob: "1995-04-12",
      phones: [],
      emails: [],
      addresses: [],
      is_primary: false,
      notes: null,
      google_contact_id: null,
      created_at: "2026-01-01",
      updated_at: "2026-01-01",
    });

    await tab("drivers");
    await click("Add Driver");
    const finder = wrapper.findAllComponents(MemberFinderDialog).at(-1)!;
    expect((finder.props() as { allowCreate?: boolean }).allowCreate).toBe(true);
    finder.vm.$emit("create-new", {
      first_name: "Sam",
      last_name: "Rivera",
      dob: "1995-04-12",
    });
    await flushPromises();

    expect(wrapper.text()).toContain("Create & add driver member");
    await click("Create & add driver");
    await flushPromises();

    expect(mocks.linkMember).toHaveBeenCalledWith("100001", {
      first_name: "Sam",
      last_name: "Rivera",
      dob: "1995-04-12",
      member_type: "contact",
      is_primary: false,
      account_version: 3,
    });
    expect(mocks.history).not.toHaveBeenCalled();
    expect(wrapper.findAllComponents(DriverCard)).toHaveLength(2);

    await click("Save changes");
    await flushPromises();
    expect(mocks.update.mock.calls[0][2].contract_data.drivers[1]).toMatchObject({
      member_id: 42,
      first_name: "Sam",
      last_name: "Rivera",
      date_of_birth: "1995-04-12",
    });
  });

  it("allows saving drivers with zero vehicles or partial vehicle details in asset-correction mode", async () => {
    const saveAssets = vi.fn().mockResolvedValue(undefined);
    const quote = existingQuote();
    quote.contract_data.vehicles = [];
    quote.contract_data.drivers[0]!.principal_vehicle_key = null;
    await open(quote);
    await wrapper.setProps({
      assetCorrection: true,
      changeDraft: { effectiveDate: quote.start_date, save: saveAssets },
    });
    await flushPromises();

    await click("Save assets");
    await flushPromises();

    expect(saveAssets).toHaveBeenCalledTimes(1);
    expect(saveAssets.mock.calls[0]![0].contract_data).toMatchObject({
      vehicles: [],
      drivers: [expect.objectContaining({ member_id: 2 })],
    });
  });

  it("applies per-vehicle PDF import only after preview without replacing quote identity or drivers", async () => {
    await open(existingQuote());
    mocks.parsePdf.mockResolvedValue(pdfResult());
    await tab("vehicles");
    const input = wrapper.findComponent(VehicleCoverageGrid).find('input[type="file"]');
    const file = new File(["PDF"], "vehicle.pdf", { type: "application/pdf" });
    Object.defineProperty(input.element, "files", { configurable: true, value: [file] });
    await input.trigger("change");
    await flushPromises();
    expect(wrapper.text()).toContain("Applying replaces only the selected vehicle");
    expect(mocks.update).not.toHaveBeenCalled();
    await click("Apply PDF import");
    await click("Save changes");
    const saved = mocks.update.mock.calls[0][2];
    expect(saved).toMatchObject({
      policy_number: "QUOTE-9",
      start_date: "2026-11-05",
      premium: null,
    });

    expect(saved.contract_data.vehicles[0]).toMatchObject({
      vehicle_key: "vehicle-one",
      make: "Honda",
      model: "Civic",
      quoted_premium: 1200,
    });
    expect(saved.contract_data.drivers).toEqual([
      expect.objectContaining({ member_id: 2, principal_vehicle_key: "vehicle-one" }),
    ]);
  });

  it("requires a source choice rather than falling back to the first vehicle in a multi-car PDF", async () => {
    await open(existingQuote());
    const result = pdfResult();
    result.schema_version = 2;
    result.vehicles.push({
      ...result.vehicles[0]!,
      make: "Ford",
      model: "Focus",
      vin: null,
      vehicle_premium: 8888,
      class_rating: "07",
    });
    result.vehicles[0]!.vin = null;
    mocks.parsePdf.mockResolvedValue(result);
    await tab("vehicles");
    const input = wrapper.findComponent(VehicleCoverageGrid).find('input[type="file"]');
    Object.defineProperty(input.element, "files", {
      configurable: true,
      value: [new File(["PDF"], "multi.pdf")],
    });
    await input.trigger("change");
    await flushPromises();
    await click("Apply PDF import");
    expect(wrapper.text()).toContain("Select the source PDF vehicle");
    expect(mocks.update).not.toHaveBeenCalled();
    const source = wrapper.findComponent(AutoQuoteImportPreview).findComponent(Select);
    source.vm.$emit("update:modelValue", 1);
    await flushPromises();
    await click("Apply PDF import");
    await click("Save changes");
    expect(mocks.update.mock.calls[0][2].contract_data.vehicles[0]).toMatchObject({
      make: "Honda",
      model: "Civic",
      vehicle_key: "vehicle-one",
      quoted_premium: 8888,
      class_rating: "07",
    });
  });

  it("uses the actual coverage checkboxes to enforce physical-damage exclusions", async () => {
    await open(existingQuote());
    await tab("vehicles");
    await wrapper.find('input[aria-label="Comprehensive"]').setValue(true);
    expect(
      wrapper.find('input[aria-label="Specified Perils"]').attributes("disabled"),
    ).toBeDefined();
    await wrapper.find('input[aria-label="Comprehensive"]').setValue(false);
    await wrapper.find('input[aria-label="Specified Perils"]').setValue(true);
    await click("Save changes");
    expect(mocks.update.mock.calls[0][2].contract_data.vehicles[0].coverages).toEqual(
      expect.arrayContaining([
        expect.objectContaining({ coverage_code: "comprehensive", state: "excluded" }),
        expect.objectContaining({ coverage_code: "specified_perils", state: "included" }),
      ]),
    );
    await wrapper.find('input[aria-label="All Perils"]').setValue(true);
    await click("Save changes");
    expect(mocks.update.mock.calls[1][2].contract_data.vehicles[0].coverages).toEqual(
      expect.arrayContaining([
        expect.objectContaining({ coverage_code: "specified_perils", state: "excluded" }),
        expect.objectContaining({ coverage_code: "all_perils", state: "included" }),
      ]),
    );
  });

  it("preserves malformed benefits and requires an explicit correction before saving", async () => {
    const quote = existingQuote();
    quote.contract_data.vehicles[0]!.coverages.push({
      coverage_code: "accident_benefits",
      state: "included",
      notes: "{bad json",
    });
    await open(quote);
    await click("Save changes");
    expect(wrapper.text()).toContain("Correct the vehicle's Accident Benefits");
    expect(wrapper.text()).toContain("The original settings are preserved");
    expect(mocks.update).not.toHaveBeenCalled();
    await click("Use standard benefits");
    await click("Save changes");
    expect(mocks.update).toHaveBeenCalledOnce();
  });

  it.each([null, "owned", "financed", "leased"] as const)(
    "keeps lender entry optional unless ownership is %s financing or leasing",
    (ownership) => {
      wrapper = mount(VehicleCard, {
        props: {
          modelValue: { year: 2025, make: "Honda", model: "Civic", ownership, coverages: [] },
          index: 0,
          compact: true,
        },
        global: { plugins: [PrimeVue], directives: { tooltip: Tooltip } },
      });
      expect(wrapper.find('input[placeholder="Search lender / lessor…"]').exists()).toBe(
        ownership === "financed" || ownership === "leased",
      );
      expect(wrapper.text()).not.toContain("Not selected");
      expect(wrapper.emitted("update:modelValue")).toBeUndefined();
    },
  );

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
      "Vehicles & Coverages (1)",
      "Application Remarks",
    ]);
    expect(wrapper.find('[role="dialog"]').exists()).toBe(false);
    expect(wrapper.findAllComponents(Button).map((item) => item.props("label"))).not.toContain(
      "Next",
    );
    expect(wrapper.text()).not.toContain("Company bill");
    expect(wrapper.text()).not.toContain("Agency bill");
    await tab("vehicles");
    expect(wrapper.text()).toContain("Add Vehicle");
    expect(wrapper.findComponent(VehicleCard).classes()).toContain("vehicle-card-compact");
    expect(
      wrapper.findComponent(VehicleCard).findComponent(VehicleCoverageGrid).classes(),
    ).toContain("coverage-grid-embedded");
    expect(wrapper.findAllComponents(VehicleCard)).toHaveLength(1);
    expect(wrapper.findAllComponents(VehicleCoverageGrid)).toHaveLength(1);
    await tab("drivers");
    expect(wrapper.text()).toContain("Add Driver");
    expect(wrapper.findComponent(DriverCard).find(".driver-card-compact").exists()).toBe(true);
    await tab("vehicles");
    expect(wrapper.text()).toContain("Third-party liability");
    await tab("drivers");
    expect(wrapper.text()).toContain("Add Driver");
  });

  it("preserves inputs across tabs and creates a rewrite quote without billing input", async () => {
    await open();
    await tab("vehicles");
    await wrapper.find('input[aria-label="Vehicle make"]').setValue("Honda");
    await wrapper.find('input[aria-label="Vehicle model"]').setValue("Civic");
    const vehicleCard = wrapper.findComponent(VehicleCard);
    await vehicleCard.findAllComponents(InputNumber)[0]!.setValue(2026);
    await tab("vehicles");
    expect(wrapper.find('input[aria-label="Vehicle model"]').element).toHaveProperty(
      "value",
      "Civic",
    );
    await click("Save as Quote");
    expect(mocks.create).toHaveBeenCalledWith(
      "100001",
      expect.objectContaining({
        commission_agreement_id: 5,
        premium: null,
        contract_data: expect.objectContaining({
          vehicles: [expect.objectContaining({ make: "Honda", model: "Civic" })],
        }),
      }),
    );
    expect(mocks.update).not.toHaveBeenCalled();
    expect(mocks.create.mock.calls[0][1]).not.toHaveProperty("billing_type");
    const savedVehicle = mocks.create.mock.calls[0][1].contract_data.vehicles[0];
    expect(savedVehicle).not.toHaveProperty("vehicle_uuid");
    expect(savedVehicle).not.toHaveProperty("added_date");
    expect(savedVehicle).not.toHaveProperty("id");
    expect(wrapper.emitted("saved")).toHaveLength(1);
  });

  it("updates with the loaded version and excludes server-only member snapshots", async () => {
    await open(existingQuote());
    await tab("policy-information");
    await wrapper.findAllComponents(InputNumber)[0].setValue(0);
    await tab("vehicles");
    await click("Save changes");
    expect(mocks.update).toHaveBeenCalledWith(
      "100001",
      9,
      expect.objectContaining({
        version: 7,
        premium: 0,
      }),
    );
    expect(mocks.update.mock.calls[0][2].contract_data.drivers[0]).not.toHaveProperty(
      "member_snapshot",
    );
    expect(mocks.create).not.toHaveBeenCalled();
  });

  it("requires other edited policy information to be saved before remarks printing", async () => {
    await open(existingQuote());
    await tab("application-remarks");
    const printDisabled = () =>
      (wrapper.findComponent(ApplicationRemarks).props() as { printDisabled: boolean })
        .printDisabled;
    expect(printDisabled()).toBe(false);
    await tab("policy-information");
    await wrapper.findAllComponents(InputNumber)[0].setValue(0);
    await tab("application-remarks");
    expect(printDisabled()).toBe(true);
  });

  it("prefills the writing agent rather than the operator and saves the editable answer", async () => {
    const quote = existingQuote();
    quote.broker_information = {
      branch_name: null,
      broker_name: "Writing Agent",
      broker_phone: null,
    };
    mocks.options.mockResolvedValue({
      agreements: [agreement],
      broker_information: { broker_name: "Other Operator" },
    });
    await open(quote);
    await tab("application-remarks");
    const remarks = wrapper.findComponent(ApplicationRemarks);
    const values = remarks.props() as {
      modelValue: RewriteAutoApplicationRemarks;
      printDisabled: boolean;
    };
    expect(values.modelValue.account_executive).toBe("Writing Agent");
    expect(values.printDisabled).toBe(true);
    remarks.vm.$emit("update:modelValue", {
      ...values.modelValue,
      account_executive: "Corrected Executive",
    });
    await flushPromises();
    await click("Save changes");
    expect(
      mocks.update.mock.calls[0]?.[2].contract_data.application_remarks.account_executive,
    ).toBe("Corrected Executive");
    expect(quote.contract_data.application_remarks).toBeUndefined();
  });

  it.each(["Saved Executive", null])(
    "preserves an explicitly saved executive answer %s",
    async (answer) => {
      const quote = existingQuote();
      quote.broker_information = {
        branch_name: null,
        broker_name: "Writing Agent",
        broker_phone: null,
      };
      quote.contract_data.application_remarks = { account_executive: answer };
      await open(quote);
      await tab("application-remarks");
      const values = wrapper.findComponent(ApplicationRemarks).props() as {
        modelValue: RewriteAutoApplicationRemarks;
      };
      expect(values.modelValue.account_executive).toBe(answer);
    },
  );

  it("retains remarks across tabs and sends them with the entire draft without mutating the saved quote", async () => {
    const quote = existingQuote();
    quote.contract_data.application_remarks = { underwriter_name: "Saved underwriter" };
    await open(quote);
    expect(wrapper.findComponent(ApplicationRemarks).exists()).toBe(false);
    await tab("application-remarks");
    const remarks = wrapper.findComponent(ApplicationRemarks);
    const remarksProps = () =>
      remarks.props() as {
        modelValue: RewriteAutoApplicationRemarks;
        printDisabled: boolean;
      };
    expect(remarksProps().modelValue).toEqual({ underwriter_name: "Saved underwriter" });
    remarks.vm.$emit("update:modelValue", {
      underwriter_name: "Edited underwriter",
      vehicle_records: [
        { vehicle_key: "vehicle-one", coverage_discussions: { collision: "declined" } },
      ],
    });
    await flushPromises();
    expect(remarksProps().printDisabled).toBe(true);
    await tab("vehicles");
    await click("Save changes");
    expect(mocks.update.mock.calls[0]?.[2].contract_data.application_remarks).toEqual({
      underwriter_name: "Edited underwriter",
      vehicle_records: [
        { vehicle_key: "vehicle-one", coverage_discussions: { collision: "declined" } },
      ],
    });
    expect(quote.contract_data.application_remarks).toEqual({
      underwriter_name: "Saved underwriter",
    });
  });

  it("uses the production asset cards without legacy actions and retains extended fields on save", async () => {
    const quote = existingQuote();
    quote.contract_data.vehicles[0]!.trim = "Touring";
    quote.contract_data.vehicles[0]!.plate = "ABC123";
    quote.contract_data.vehicles[0]!.coverages[0]!.endorsements = [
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
      ...quote.contract_data.vehicles[0],
      coverages: defaultCoverages().map((row) =>
        row.coverage_code === "tpl"
          ? { ...row, endorsements: [{ code: "CUSTOM", label: "Keep me" }] }
          : row,
      ),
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
    ).toBe(true);
    expect(driver.find('input[placeholder="Jane"]').attributes("readonly")).toBeUndefined();
    expect(
      driver.findAllComponents(Select).some((item) => item.props("options")?.includes("M2")),
    ).toBe(true);
    driver.vm.$emit("update:modelValue", {
      ...quote.contract_data.drivers[0],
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
    expect(payload.contract_data.vehicles[0]).toMatchObject({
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
    expect(payload.contract_data.vehicles[0].coverages[0].endorsements).toEqual([
      { code: "CUSTOM", label: "Keep me" },
    ]);
    expect(payload.contract_data.drivers[0]).toMatchObject({
      member_id: 2,
      principal_vehicle_key: "vehicle-one",
      occupation: "Teacher",
      convictions: [{ conviction_type: "Speeding", date: null, severity: "Minor" }],
      claims: [{ description: "Glass", date: null, at_fault: false }],
    });
    expect(payload.contract_data.drivers[0]).toHaveProperty("first_name", "Jane");
    expect(payload.contract_data.drivers[0]).not.toHaveProperty("member_snapshot");
  });

  it("persists limits, zero deductibles, optional checkboxes and OPCF duration through the real grid", async () => {
    await open(existingQuote());
    await tab("vehicles");
    const editor = wrapper.findComponent(VehicleCoverageGrid);
    expect(wrapper.findAllComponents(Checkbox).length).toBeGreaterThan(10);
    expect(wrapper.text()).not.toContain("Not yet determined");
    const rows = defaultCoverages().map((row) =>
      row.coverage_code === "tpl"
        ? { ...row, limit_amount: 5000000 }
        : row.coverage_code === "opcf_43"
          ? { ...row, is_waived: false, notes: "48" }
          : row,
    );
    editor.vm.$emit("update:modelValue", rows);
    await flushPromises();
    await click("Save changes");
    expect(mocks.update, wrapper.text()).toHaveBeenCalledOnce();
    expect(mocks.update.mock.calls[0][2].contract_data.vehicles[0].coverages).toEqual(
      expect.arrayContaining([
        expect.objectContaining({ coverage_code: "tpl", state: "included", limit_amount: 5000000 }),
        expect.objectContaining({ coverage_code: "dcpd", state: "included", deductible: 0 }),
        expect.objectContaining({ coverage_code: "opcf_43", state: "included", notes: "48" }),
      ]),
    );
  });

  it("retains unsaved edits and the loaded version after a conflict", async () => {
    mocks.update.mockRejectedValue({
      response: { data: { message: "Reload and review this quote." } },
    });
    await open(existingQuote());
    await tab("vehicles");
    await click("Save changes");
    expect(wrapper.text()).toContain("Reload and review this quote.");
    expect(wrapper.find('input[aria-label="Vehicle model"]').element).toHaveProperty(
      "value",
      "Civic",
    );
    expect(wrapper.emitted("saved")).toBeUndefined();
    expect(mocks.update).toHaveBeenCalledTimes(1);
  });

  it("selects the PDF insurer without guessing between its personal and commercial Auto agreements", async () => {
    mocks.options.mockResolvedValue({
      agreements: [
        agreement,
        { ...agreement, id: 17, line_of_business_id: 15, label: "Commercial Auto" },
      ],
      auto_lines_of_business: [],
    });
    await open(existingQuote());
    await uploadPdf();
    await click("Apply PDF import");
    const panel = wrapper.findComponent(PolicyInformationPanel);
    expect(panel.props()).toMatchObject({ modelValue: { insurance_company_id: 3 } });
    expect(panel.findComponent(Select).props("modelValue")).toBe(3);
    const agreementSelect = wrapper
      .findAllComponents(Select)
      .find((select) =>
        select.props("options")?.some((option: { value?: number }) => option.value === 17),
      )!;
    expect(agreementSelect.props("modelValue")).toBeNull();
    expect(wrapper.text()).toContain(
      "Select an eligible insurer agreement for the imported carrier",
    );
    expect(mocks.update).not.toHaveBeenCalled();
    expect(mocks.create).not.toHaveBeenCalled();
  });

  it("retains a uniquely matched insurer even when its agreement is ineligible", async () => {
    mocks.options.mockResolvedValue({
      agreements: [
        { ...agreement, eligible: false, eligibility_error: "Missing branch agreement" },
      ],
      auto_lines_of_business: [],
    });
    await open(existingQuote());
    await uploadPdf();
    await click("Apply PDF import");
    expect(wrapper.findComponent(PolicyInformationPanel).props()).toMatchObject({
      modelValue: { insurance_company_id: 3 },
    });
    expect(wrapper.text()).toContain(
      "Select an eligible insurer agreement for the imported carrier",
    );
    expect(mocks.update).not.toHaveBeenCalled();
  });

  it("selects the sole eligible agreement among multiple matches for the same insurer", async () => {
    mocks.options.mockResolvedValue({
      agreements: [
        agreement,
        { ...agreement, id: 17, eligible: false, eligibility_error: "Unsupported criteria" },
      ],
      auto_lines_of_business: [],
    });
    await open(existingQuote());
    await uploadPdf();
    await click("Apply PDF import");
    expect(wrapper.findComponent(PolicyInformationPanel).props()).toMatchObject({
      modelValue: { insurance_company_id: 3 },
    });
    await click("Save changes");
    expect(mocks.update.mock.calls[0][2]).toMatchObject({
      insurance_company_id: 3,
      commission_agreement_id: 5,
    });
  });

  it("clears an unrelated automatic default when the PDF carrier has no match", async () => {
    mocks.options.mockResolvedValue({
      agreements: [{ ...agreement, insurance_company_name: "Another insurer" }],
      auto_lines_of_business: [],
    });
    await open(existingQuote());
    await uploadPdf();
    await click("Apply PDF import");
    expect(wrapper.findComponent(PolicyInformationPanel).props()).toMatchObject({
      modelValue: { insurance_company_id: null },
    });
    expect(wrapper.text()).toContain("Select the insurance company and an eligible agreement");
    expect(mocks.update).not.toHaveBeenCalled();
  });

  it("does not guess between different insurer records with the same PDF carrier name", async () => {
    mocks.options.mockResolvedValue({
      agreements: [agreement, { ...agreement, id: 17, insurance_company_id: 99 }],
      auto_lines_of_business: [],
    });
    await open(existingQuote());
    await uploadPdf();
    await click("Apply PDF import");
    expect(wrapper.findComponent(PolicyInformationPanel).props()).toMatchObject({
      modelValue: { insurance_company_id: null },
    });
    expect(wrapper.text()).toContain("Select the insurance company and an eligible agreement");
    expect(mocks.update).not.toHaveBeenCalled();
  });

  it("previews the PDF without saving, then populates dates, coverage states and matched drivers", async () => {
    await open(existingQuote());
    const file = await uploadPdf();
    expect(mocks.parsePdf).toHaveBeenCalledWith(file);
    expect(wrapper.text()).toContain("PDF import preview");
    await tab("vehicles");
    expect(wrapper.find('input[aria-label="Vehicle model"]').element).toHaveProperty(
      "value",
      "Civic",
    );
    expect(mocks.create).not.toHaveBeenCalled();
    expect(mocks.update).not.toHaveBeenCalled();
    expect(mocks.linkMember).not.toHaveBeenCalled();
    await click("Apply PDF import");
    expect(wrapper.findComponent(PolicyInformationPanel).props()).toMatchObject({
      modelValue: { insurance_company_id: 3 },
    });
    await tab("vehicles");
    expect(wrapper.find('input[aria-label="Vehicle model"]').element).toHaveProperty(
      "value",
      "Camry",
    );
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
    const vehicle = payload.contract_data.vehicles[0];
    expect(vehicle.coverages).toContainEqual(
      expect.objectContaining({
        coverage_code: "tpl",
        state: "included",
        deductible: 0,
      }),
    );
    expect(vehicle.coverages).toContainEqual(
      expect.objectContaining({ coverage_code: "collision", state: "excluded" }),
    );
    expect(vehicle.coverages).toContainEqual(
      expect.objectContaining({ coverage_code: "comprehensive", state: "excluded" }),
    );
    expect(
      JSON.parse(
        vehicle.coverages.find(
          (coverage: { coverage_code: string }) => coverage.coverage_code === "accident_benefits",
        ).notes,
      ),
    ).toMatchObject({ income_replacement: "600", death_benefit: "20k_10k" });
    expect(payload.contract_data.drivers).toEqual([
      expect.objectContaining({
        member_id: 2,
        licence_number: "G1234",
        principal_vehicle_key: vehicle.vehicle_key,
      }),
    ]);
  });

  it("applies canonical unknown states and history without normalization or an inferred total", async () => {
    await open(existingQuote());
    const result = pdfResult();
    result.schema_version = 2;
    result.premium = 0;
    result.drivers[0]!.claims = [
      {
        date: "2025-01-01",
        description: "Glass",
        at_fault: null,
        source_charge: null,
        payments: { collision: 0, tp_bi: null },
      },
    ];
    result.vehicles[0]!.coverages = [
      ...result.vehicles[0]!.coverages.filter((row) => row.coverage_code !== "comprehensive"),
      { coverage_code: "comprehensive", is_waived: true, is_unrecorded: true, endorsements: [] },
    ];
    await uploadPdf(result);
    expect(wrapper.findComponent(AutoQuoteImportPreview).exists()).toBe(true);
    expect(mocks.update).not.toHaveBeenCalled();
    await click("Apply PDF import");
    await click("Save changes");
    const payload = mocks.update.mock.calls[0][2];
    expect(payload.premium).toBe(0);
    expect(payload.contract_data.vehicles[0].coverages).toContainEqual(
      expect.objectContaining({ coverage_code: "comprehensive", state: "unknown" }),
    );
    expect(payload.contract_data.drivers[0].claims).toEqual([
      expect.objectContaining({
        at_fault: null,
        source_charge: null,
        payments: { collision: 0, tp_bi: null },
      }),
    ]);
    await tab("drivers");
    const fault = wrapper
      .findComponent(DriverCard)
      .findAllComponents(Select)
      .find((select) => select.props().ariaLabel === "Claim fault")!;
    fault.vm.$emit("update:modelValue", true);
    await flushPromises();
    await click("Save changes");
    expect(mocks.update.mock.calls[1][2].contract_data.drivers[0].claims[0]).toMatchObject({
      at_fault: true,
      source_charge: "Yes",
      payments: { collision: 0, tp_bi: null },
    });
  });

  it("appends canonical assets without replacing existing policy information or duplicating matched drivers", async () => {
    await open(existingQuote());
    await uploadPdf({ ...pdfResult(), schema_version: 2, premium: 9999 });
    wrapper.findComponent(AutoQuoteImportPreview).vm.$emit("apply", "append");
    await flushPromises();
    await click("Save changes");
    const payload = mocks.update.mock.calls[0][2];
    expect(payload).toMatchObject({
      start_date: "2026-11-05",
      premium: null,
      named_insured_ids: [2],
    });
    expect(payload.contract_data.vehicles).toHaveLength(2);
    expect(payload.contract_data.drivers).toHaveLength(1);
    expect(wrapper.text()).toContain("were not duplicated");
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
      dob: "1992-03-04",
      account_version: 4,
    });
    await click("Create and link member");
    expect(mocks.linkMember).toHaveBeenCalledWith("100001", {
      first_name: "Alex",
      last_name: "Doe",
      dob: "1992-03-04",
      member_type: "contact",
      is_primary: false,
      account_version: 3,
    });
    await click("Save as Quote");
    expect(mocks.create.mock.calls[0][1].contract_data.drivers).toEqual([
      expect.objectContaining({
        member_id: 8,
        licence_number: "G1234",
        date_of_birth: "1992-03-04",
      }),
    ]);
  });

  it("allows an imported driver to be explicitly created as an account holder", async () => {
    await open();
    const result = pdfResult();
    result.drivers[0].first_name = "Alex";
    await uploadPdf(result);
    await click("Apply PDF import");
    await tab("drivers");
    const role = wrapper
      .findAllComponents(Select)
      .find((select) => select.props("inputId")?.startsWith("import-driver-role-"));
    expect(role?.props("modelValue")).toBe("contact");
    role!.vm.$emit("update:modelValue", "insured");
    await flushPromises();
    mocks.linkMember.mockResolvedValue({
      ...member,
      id: 8,
      first_name: "Alex",
      member_type: "insured",
      account_version: 4,
    });
    await click("Create and link member");
    expect(mocks.linkMember).toHaveBeenCalledWith(
      "100001",
      expect.objectContaining({ first_name: "Alex", member_type: "insured" }),
    );
  });

  it("defaults appended unmatched drivers to contacts", async () => {
    await open(existingQuote());
    const result = pdfResult();
    result.schema_version = 2;
    result.drivers[0].first_name = "Alex";
    await uploadPdf(result);
    expect(wrapper.findComponent(AutoQuoteImportPreview).exists(), wrapper.text()).toBe(true);
    wrapper.findComponent(AutoQuoteImportPreview).vm.$emit("apply", "append");
    await flushPromises();
    await tab("drivers");
    const role = wrapper
      .findAllComponents(Select)
      .find((select) => select.props("inputId")?.startsWith("import-driver-role-"));
    expect(role?.props("modelValue")).toBe("contact");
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
    expect(mocks.create.mock.calls[0][1].contract_data.drivers[0].member_id).toBe(2);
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
    await tab("vehicles");
    expect(wrapper.find('input[aria-label="Vehicle model"]').element).toHaveProperty(
      "value",
      "Civic",
    );
    expect(input.element.value).toBe("");
  });

  it("does not submit obsolete billing metadata when editing a quote", async () => {
    const quote = existingQuote();
    await open(quote);
    await click("Save changes");
    expect(mocks.update.mock.calls[0][2]).not.toHaveProperty("billing_type");
    expect(wrapper.text()).not.toContain("Billing Type");
  });
  it("edits per-vehicle roles and suspensions without requiring a principal or changing coverage", async () => {
    const quote = existingQuote();
    quote.contract_data.drivers[0]!.vehicle_assignments = [];
    quote.contract_data.drivers[0]!.suspensions = [
      {
        description: "Administrative",
        date: "2025-01-01",
        duration_months: 0,
        reinstate_date: null,
      },
    ];
    await open(quote);
    await tab("drivers");
    const card = wrapper.findComponent(DriverCard);
    const role = card
      .findAllComponents(Select)
      .find((select) => select.props().ariaLabel === "Role for vehicle 1")!;
    expect(role.props().modelValue).toBeNull();
    role.vm.$emit("update:modelValue", "excluded");
    await flushPromises();
    expect(card.text()).toContain("OPCF 28A");
    const months = card
      .findAllComponents(InputNumber)
      .find((input) => input.props().modelValue === 0)!;
    expect(months.exists()).toBe(true);
    await tab("vehicles");
    expect(wrapper.findComponent(VehicleCoverageGrid).text()).toContain(
      "OPCF 28A — excluded from this vehicle: Jane Doe",
    );
    await click("Save changes");
    const payload = mocks.update.mock.calls[0]![2].contract_data.drivers[0];
    expect(payload.vehicle_assignments).toEqual([{ vehicle_key: "vehicle-one", role: "excluded" }]);
    expect(payload.suspensions[0].duration_months).toBe(0);
    expect(payload.lapses).toEqual([]);
    expect(mocks.toast.mock.calls.map((call) => call[0].detail).join(" ")).not.toMatch(
      /suspension/i,
    );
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
