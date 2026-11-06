import { beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount } from "@vue/test-utils";
import NewPolicyQuotePage from "./NewPolicyQuotePage.vue";
import catalogue from "@/services/__fixtures__/autoCoverageCatalogue.json";
import AutoPolicyWorkspace from "@/modules/auto-policy/components/AutoPolicyWorkspace.vue";
import { newVehicle, newDriver } from "@/services/autoPolicyApi";
import { newCatalogueCoverages } from "@/services/autoCoverageCompatibility";
import type { AutoCoverageCatalogue } from "@/services/autoCoverageCatalogueApi";

const mocks = vi.hoisted(() => ({
  accountGet: vi.fn(),
  membersList: vi.fn(),
  getLinesOfBusiness: vi.fn(),
  getAgreements: vi.fn(),
  createPolicy: vi.fn(),
  push: vi.fn(),
  closeTab: vi.fn(),
  toast: vi.fn(),
  updateAssets: vi.fn(),
  convertLegacy: vi.fn(),
  catalogueGet: vi.fn(),
}));

vi.mock("vue-router", () => ({
  useRoute: () => ({
    fullPath: "/accounts/ABC123/quotes/new/1?returnTo=%2Faccounts%2FABC123%3Ftab%3Dquotes",
    query: { returnTo: "/accounts/ABC123?tab=quotes" },
  }),
  useRouter: () => ({
    resolve: () => ({ name: "account-detail", params: { id: "ABC123" } }),
    push: mocks.push,
  }),
}));
vi.mock("@/stores/tabs", () => ({
  useTabStore: () => ({ setTitle: vi.fn(), close: mocks.closeTab }),
}));
vi.mock("primevue/usetoast", () => ({ useToast: () => ({ add: mocks.toast }) }));
vi.mock("@/services/accountsApi", () => ({ accountsApi: { get: mocks.accountGet } }));
vi.mock("@/services/membersApi", () => ({ membersApi: { listForAccount: mocks.membersList } }));
vi.mock("@/services/commissionsApi", () => ({
  commissionsApi: {
    getLinesOfBusiness: mocks.getLinesOfBusiness,
    getAgreements: mocks.getAgreements,
  },
}));
vi.mock("@/services/policiesApi", () => ({ policiesApi: { create: mocks.createPolicy } }));
vi.mock("@/services/autoCoverageCatalogueApi", () => ({
  autoCoverageCatalogueApi: { get: mocks.catalogueGet },
}));
vi.mock("@/services/autoPolicyApi", async (importOriginal) => {
  const original = await importOriginal<typeof import("@/services/autoPolicyApi")>();
  return {
    ...original,
    autoApi: {
      ...original.autoApi,
      updateAssets: mocks.updateAssets,
      convertLegacy: mocks.convertLegacy,
    },
  };
});

const account = {
  customer_code: "ABC123",
  name: "Sample Account",
  version: 3,
  address1: "1 Main Street",
  address2: null,
  city: "Milton",
  province: "ON",
  postal_code: "L9T 1A1",
};
const member = {
  id: 21,
  customer_code: "ABC123",
  member_type: "insured",
  company_name: null,
  first_name: "Casey",
  last_name: "Example",
  is_primary: true,
};
const agreement = {
  id: 77,
  insurance_company_id: 42,
  line_of_business_id: 1,
  label: "Personal Auto",
  commission_rate: 0.1,
  effective_date: "2026-01-01",
  end_date: null,
};

describe("NewPolicyQuotePage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mocks.accountGet.mockResolvedValue(account);
    mocks.membersList.mockResolvedValue([member]);
    mocks.getLinesOfBusiness.mockResolvedValue([
      { id: 1, name: "Personal Auto", is_active: true, coverage_type: "auto" },
    ]);
    mocks.getAgreements.mockResolvedValue([agreement]);
    mocks.createPolicy.mockResolvedValue({
      id: 99,
      auto_policy_id: 100,
      policy_number: "AUTO-100",
    });
    mocks.updateAssets.mockResolvedValue({ id: 100 });
    mocks.convertLegacy.mockResolvedValue({ id: 100 });
    mocks.catalogueGet.mockResolvedValue(catalogue);
  });

  it("does not route a non-Auto LOB into the Auto workspace", async () => {
    mocks.getLinesOfBusiness.mockResolvedValue([
      { id: 1, name: "Commercial Property", is_active: true, coverage_type: "commercial" },
    ]);
    const wrapper = mount(NewPolicyQuotePage, {
      props: { customerCode: "ABC123", lineOfBusinessId: "1" },
      global: {
        stubs: {
          Skeleton: true,
          Select: true,
          Message: true,
          MemberFinderDialog: true,
          PolicyInformationPanel: {
            template: '<div data-test="information">Policy Information</div>',
          },
        },
      },
    });
    try {
      await flushPromises();
      expect(wrapper.findComponent(AutoPolicyWorkspace).exists()).toBe(false);
      expect(wrapper.find('[data-test="information"]').exists()).toBe(true);
      expect(mocks.createPolicy).not.toHaveBeenCalled();
      expect(mocks.updateAssets).not.toHaveBeenCalled();
    } finally {
      wrapper.unmount();
    }
  });

  it("retains drafted Auto assets and retries their save without creating a second quote", async () => {
    mocks.updateAssets.mockRejectedValueOnce(new Error("Asset service unavailable"));
    const vehicle = {
      ...newVehicle(),
      year: 2027,
      make: "Honda",
      model: "Civic",
      coverages: newCatalogueCoverages(catalogue as AutoCoverageCatalogue),
    };
    const driver = { ...newDriver(), member_id: 21, first_name: "Casey", last_name: "Example" };
    const wrapper = mount(NewPolicyQuotePage, {
      props: { customerCode: "ABC123", lineOfBusinessId: "1" },
      global: {
        stubs: {
          Skeleton: true,
          Select: true,
          MemberFinderDialog: true,
          Message: { template: "<div><slot /></div>" },
          AutoPolicyWorkspace: {
            props: ["vehicles", "drivers"],
            emits: ["update:vehicles", "update:drivers"],
            data: () => ({ vehicle, driver }),
            template: `<div>
            <slot name="policy-information" />
            <button data-test="assets" @click="$emit('update:vehicles', [vehicle]); $emit('update:drivers', [driver])">Set assets</button>
          </div>`,
          },
          PolicyInformationPanel: {
            name: "PolicyInformationPanel",
            props: ["modelValue", "readonly"],
            emits: ["update:modelValue", "save-draft"],
            template: `<div>
            <button data-test="fill" @click="$emit('update:modelValue', {...modelValue, policy_number:'AUTO-100', insurance_company_id:42})">Fill</button>
            <button data-test="save" @click="$emit('save-draft')">Save</button>
          </div>`,
          },
        },
      },
    });
    try {
      await flushPromises();
      await wrapper.find('[data-test="fill"]').trigger("click");
      await wrapper.find('[data-test="assets"]').trigger("click");
      await flushPromises();
      await wrapper.find('[data-test="save"]').trigger("click");
      await flushPromises();
      expect(mocks.createPolicy).toHaveBeenCalledOnce();
      expect(mocks.push).not.toHaveBeenCalled();
      expect(wrapper.text()).toContain("has been created");
      expect(wrapper.findComponent({ name: "PolicyInformationPanel" }).props("readonly")).toBe(
        true,
      );
      await wrapper.find('[data-test="save"]').trigger("click");
      await flushPromises();
      expect(mocks.createPolicy).toHaveBeenCalledOnce();
      expect(mocks.updateAssets).toHaveBeenCalledTimes(2);
      expect(mocks.updateAssets).toHaveBeenLastCalledWith(100, [vehicle], [driver]);
      expect(mocks.push).toHaveBeenCalledWith("/accounts/ABC123?tab=quotes");
    } finally {
      wrapper.unmount();
    }
  });

  it("creates the quote only when Policy Information is saved", async () => {
    const wrapper = mount(NewPolicyQuotePage, {
      props: { customerCode: "ABC123", lineOfBusinessId: "1" },
      global: {
        stubs: {
          Skeleton: true,
          Select: true,
          Message: true,
          MemberFinderDialog: true,
          Tabs: { template: "<div><slot /></div>" },
          TabList: { template: "<div><slot /></div>" },
          Tab: { template: "<button><slot /></button>" },
          TabPanels: { template: "<div><slot /></div>" },
          TabPanel: { template: "<section><slot /></section>" },
          PolicyInformationPanel: {
            props: ["modelValue", "lineOfBusinessId"],
            emits: ["update:modelValue", "save-draft"],
            template: `
              <div>
                <p data-test="lob">{{ lineOfBusinessId }}</p>
                <slot name="agreement" />
                <button data-test="fill" @click="$emit('update:modelValue', {
                  ...modelValue, policy_number: 'AUTO-100', insurance_company_id: 42,
                  premium: 1250, named_insured_ids: [21]
                })">Fill quote details</button>
                <button data-test="save" @click="$emit('save-draft')">Save Quote</button>
              </div>`,
          },
        },
      },
    });
    try {
      await flushPromises();
      expect(wrapper.find('[data-test="lob"]').text()).toBe("1");
      expect(wrapper.findComponent(AutoPolicyWorkspace).exists()).toBe(true);
      expect(wrapper.text()).toContain("Drivers");
      expect(wrapper.text()).toContain("Vehicles & Coverages");
      expect(mocks.createPolicy).not.toHaveBeenCalled();

      await wrapper.find('[data-test="fill"]').trigger("click");
      await flushPromises();
      expect(mocks.getAgreements).toHaveBeenCalledWith(
        expect.objectContaining({
          insurance_company_id: 42,
          line_of_business_id: 1,
        }),
      );

      await wrapper.find('[data-test="save"]').trigger("click");
      await flushPromises();
      expect(mocks.createPolicy).toHaveBeenCalledWith(
        expect.objectContaining({
          client_customer_code: "ABC123",
          line_of_business_id: 1,
          insurance_company_id: 42,
          policy_number: "AUTO-100",
          commission_agreement_id: 77,
          named_insured_ids: [21],
          mailing_same_as_account: true,
          risk_same_as_mailing: true,
        }),
      );
      expect(mocks.push).toHaveBeenCalledWith("/accounts/ABC123?tab=quotes");
      expect(mocks.updateAssets).toHaveBeenCalledWith(100, [], []);
      expect(mocks.closeTab).toHaveBeenCalled();
    } finally {
      wrapper.unmount();
    }
  });
});
