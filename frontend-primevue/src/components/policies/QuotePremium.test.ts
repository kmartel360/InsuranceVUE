import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Button from "primevue/button";
import InputNumber from "primevue/inputnumber";
import EditQuoteDialog from "./EditQuoteDialog.vue";
import IssueQuoteDialog from "./IssueQuoteDialog.vue";
import PolicyActionDialog from "./PolicyActionDialog.vue";
import type { AccountMember, Policy } from "@/services/accountsApi";

const mocks = vi.hoisted(() => ({
  update: vi.fn(),
  issue: vi.fn(),
  action: vi.fn(),
  get: vi.fn(),
  post: vi.fn(),
}));
vi.mock("@/services/policiesApi", () => ({
  policiesApi: { update: mocks.update, issue: mocks.issue, action: mocks.action },
}));
vi.mock("@/services/api", () => ({ api: { get: mocks.get, post: mocks.post } }));

let wrapper: VueWrapper | undefined;
beforeEach(() => {
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  );
  mocks.get.mockResolvedValue({ data: [] });
  mocks.update.mockResolvedValue({});
  mocks.issue.mockResolvedValue({});
  mocks.action.mockResolvedValue({});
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
  vi.resetAllMocks();
  vi.unstubAllGlobals();
});

function quote(premium: string | null): Policy {
  return {
    id: 1,
    policy_number: "QUOTE-1",
    line_of_business: null,
    line_of_business_id: 2,
    insurance_company: null,
    insurance_company_id: 3,
    lob_coverage_type: null,
    coverage_template_id: null,
    start_date: "2026-01-01",
    expiry_date: "2027-01-01",
    is_renewal: false,
    term_type: "NBS",
    issued_at: null,
    premium,
    latest_premium: premium,
    is_active: true,
    policy_status: "pending",
    cancellation_date: null,
    commission_rate: null,
    actual_commission: null,
    commission_agreement_id: null,
    created_at: null,
    updated_at: null,
    version: 1,
  };
}
const global = { plugins: [PrimeVue], stubs: { teleport: true }, directives: { tooltip: {} } };
async function click(page: VueWrapper, label: string) {
  await page
    .findAllComponents(Button)
    .find((item) => item.props("label") === label)!
    .trigger("click");
  await flushPromises();
}

describe("Quote premium semantics", () => {
  it("saves an unknown quote premium as null", async () => {
    wrapper = mount(EditQuoteDialog, { props: { modelValue: true, quote: quote(null) }, global });
    await flushPromises();
    await click(wrapper, "Save Changes");
    expect(mocks.update).toHaveBeenCalledWith(1, expect.objectContaining({ premium: null }));
    expect(mocks.update.mock.calls[0]![1]).not.toHaveProperty("billing_type");
    expect(wrapper.text()).not.toContain("Billing Type");
  });

  it("requires a known premium before issuing instead of substituting zero", async () => {
    wrapper = mount(IssueQuoteDialog, { props: { modelValue: true, quote: quote(null) }, global });
    await flushPromises();
    await click(wrapper, "Issue Policy");
    expect(wrapper.text()).toContain("Premium is required to issue");
    expect(mocks.update).not.toHaveBeenCalled();
    expect(mocks.issue).not.toHaveBeenCalled();
  });

  it("accepts an explicitly entered zero for issue", async () => {
    wrapper = mount(IssueQuoteDialog, { props: { modelValue: true, quote: quote("0") }, global });
    await flushPromises();
    await click(wrapper, "Issue Policy");
    expect(mocks.update).toHaveBeenCalledWith(1, expect.objectContaining({ premium: 0 }));
    expect(mocks.update.mock.calls[0]![1]).not.toHaveProperty("billing_type");
    expect(wrapper.text()).not.toContain("Billing Type");
    expect(mocks.issue).toHaveBeenCalledWith(
      1,
      expect.objectContaining({ statement_month: expect.any(String) }),
    );
  });

  it("prefills a zero renewal premium without falling back to the original premium", async () => {
    const policy = { ...quote("1000"), latest_premium: "0", issued_at: "2026-01-01" };
    wrapper = mount(PolicyActionDialog, {
      props: { modelValue: true, policy, action: "renewal" },
      global,
    });
    await flushPromises();
    expect(wrapper.findComponent(InputNumber).props("modelValue")).toBe(0);
  });

  it.each([false, true])(
    "preserves insured roles unless the renewal selection is edited (changed=%s)",
    async (changed) => {
      const member: AccountMember = {
        id: 2,
        version: 1,
        customer_code: "100001",
        member_type: "insured",
        relationship: null,
        company_name: null,
        first_name: "Jane",
        last_name: "Doe",
        dob: null,
        phones: [],
        emails: [],
        addresses: [],
        is_primary: false,
        notes: null,
        google_contact_id: null,
        created_at: "",
        updated_at: "",
      };
      const policy: Policy = {
        ...quote("1000"),
        issued_at: "2026-01-01",
        policy_insureds: [{ id: 1, policy_id: 1, member_id: member.id, role: "secondary_insured" }],
      };
      wrapper = mount(PolicyActionDialog, {
        props: { modelValue: true, policy, action: "renewal", members: [member] },
        global,
      });
      await flushPromises();
      if (changed) {
        await wrapper
          .findAllComponents(Button)
          .find((button) => button.props("icon") === "pi pi-check")!
          .trigger("click");
      }
      await click(wrapper, "Renew Policy");
      const payload = mocks.action.mock.calls[0]?.[1];
      expect(mocks.action).toHaveBeenCalledWith(
        1,
        expect.objectContaining({ action: "renewal", premium: 1000 }),
      );
      if (changed) expect(payload.named_insured_ids).toEqual([]);
      else expect(payload).not.toHaveProperty("named_insured_ids");
      expect(wrapper.text()).toContain("prior-term references");
    },
  );
});
