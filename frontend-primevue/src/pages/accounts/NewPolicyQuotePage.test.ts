import { beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount } from "@vue/test-utils";
import NewPolicyQuotePage from "./NewPolicyQuotePage.vue";

const mocks = vi.hoisted(() => ({
  accountGet: vi.fn(),
  membersList: vi.fn(),
  getLinesOfBusiness: vi.fn(),
  getAgreements: vi.fn(),
  createPolicy: vi.fn(),
  push: vi.fn(),
  closeTab: vi.fn(),
  toast: vi.fn(),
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
vi.mock("@/stores/tabs", () => ({ useTabStore: () => ({ setTitle: vi.fn(), close: mocks.closeTab }) }));
vi.mock("primevue/usetoast", () => ({ useToast: () => ({ add: mocks.toast }) }));
vi.mock("@/services/accountsApi", () => ({ accountsApi: { get: mocks.accountGet } }));
vi.mock("@/services/membersApi", () => ({ membersApi: { listForAccount: mocks.membersList } }));
vi.mock("@/services/commissionsApi", () => ({
  commissionsApi: { getLinesOfBusiness: mocks.getLinesOfBusiness, getAgreements: mocks.getAgreements },
}));
vi.mock("@/services/policiesApi", () => ({ policiesApi: { create: mocks.createPolicy } }));

const account = {
  customer_code: "ABC123", name: "Sample Account", version: 3,
  address1: "1 Main Street", address2: null, city: "Milton", province: "ON", postal_code: "L9T 1A1",
};
const member = {
  id: 21, customer_code: "ABC123", member_type: "insured", company_name: null,
  first_name: "Casey", last_name: "Example", is_primary: true,
};
const agreement = {
  id: 77, insurance_company_id: 42, line_of_business_id: 1, label: "Personal Auto",
  commission_rate: 0.1, effective_date: "2026-01-01", end_date: null,
};

describe("NewPolicyQuotePage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mocks.accountGet.mockResolvedValue(account);
    mocks.membersList.mockResolvedValue([member]);
    mocks.getLinesOfBusiness.mockResolvedValue([{ id: 1, name: "Personal Auto", is_active: true }]);
    mocks.getAgreements.mockResolvedValue([agreement]);
    mocks.createPolicy.mockResolvedValue({ id: 99 });
  });

  it("creates the quote only when Policy Information is saved", async () => {
    const wrapper = mount(NewPolicyQuotePage, {
      props: { customerCode: "ABC123", lineOfBusinessId: "1" },
      global: {
        stubs: {
          Skeleton: true,
          Select: true,
          Message: true,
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
      expect(mocks.createPolicy).not.toHaveBeenCalled();

      await wrapper.find('[data-test="fill"]').trigger("click");
      await flushPromises();
      expect(mocks.getAgreements).toHaveBeenCalledWith(expect.objectContaining({
        insurance_company_id: 42,
        line_of_business_id: 1,
      }));

      await wrapper.find('[data-test="save"]').trigger("click");
      await flushPromises();
      expect(mocks.createPolicy).toHaveBeenCalledWith(expect.objectContaining({
        client_customer_code: "ABC123",
        line_of_business_id: 1,
        insurance_company_id: 42,
        policy_number: "AUTO-100",
        commission_agreement_id: 77,
        named_insured_ids: [21],
        mailing_same_as_account: true,
        risk_same_as_mailing: true,
      }));
      expect(mocks.push).toHaveBeenCalledWith("/accounts/ABC123?tab=quotes");
      expect(mocks.closeTab).toHaveBeenCalled();
    } finally {
      wrapper.unmount();
    }
  });
});