import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import ToastService from "primevue/toastservice";
import RewritePolicyRenewButton from "./RewritePolicyRenewButton.vue";
import type { PolicyRewriteLineQuote } from "@/services/policyRewriteApi";

const mocks = vi.hoisted(() => ({
  getQuote: vi.fn(),
  listRenewals: vi.fn(),
  push: vi.fn(),
  canManageOwned: vi.fn(() => true),
}));

vi.mock("@/services/policyRewriteApi", () => ({
  policyRewriteApi: {
    getQuote: mocks.getQuote,
    listRenewals: mocks.listRenewals,
  },
}));

vi.mock("@/stores/auth", () => ({
  useAuthStore: () => ({
    user: { id: 3 },
    canManageOwned: mocks.canManageOwned,
  }),
}));

vi.mock("vue-router", () => ({
  useRouter: () => ({ push: mocks.push }),
}));

vi.mock("./RewritePolicyActionDialog.vue", () => ({
  default: {
    name: "RewritePolicyActionDialog",
    props: ["policy", "customerCode", "action"],
    emits: ["close", "saved", "renewed"],
    template:
      '<div data-testid="renew-dialog" :data-action="action" :data-policy-id="policy.id">' +
      '<button type="button" data-testid="emit-renewed" @click="$emit(\'renewed\', { ...policy, id: 99, status: \'issued\', renewal_of_id: policy.id }); $emit(\'saved\'); $emit(\'close\')">Done</button>' +
      "</div>",
  },
}));

function samplePolicy(overrides: Partial<PolicyRewriteLineQuote> = {}): PolicyRewriteLineQuote {
  return {
    id: 14,
    version: 3,
    client_customer_code: "100123",
    status: "issued",
    recorded_status: "issued",
    policy_number: "HOM-14",
    insurance_company_id: 1,
    insurance_company_name: "Intact",
    line_of_business_id: 2,
    line_of_business_name: "Home",
    coverage_type: "home",
    contract_type: "home",
    commission_agreement_id: 1,
    brokerage_branch_agreement_id: 1,
    user_commission_agreement_id: 1,
    brokerage_id: 1,
    branch_id: 1,
    writing_user_id: 3,
    start_date: "2025-12-01",
    expiry_date: "2026-12-01",
    premium: 1500,
    statement_month: "2025-12",
    named_insureds: [],
    contract_data: {},
    commission_basis: {
      company: { id: 1, name: "Intact", rate: "0.15", label: "Standard" },
      line_of_business: { id: 2, name: "Home" },
      brokerage: { agreement_id: 1, id: 1, percentage: "20" },
      branch: { id: 1, percentage: "30" },
      agent: { agreement_id: 1, id: 1, percentage: "50", allow_chargeback: false },
      transaction_type: "NBS",
      effective_date: "2025-12-01",
    },
    notes: null,
    issued_at: "2025-12-01T00:00:00",
    created_at: "2025-11-20T00:00:00",
    updated_at: "2025-12-01T00:00:00",
    transaction: null,
    ...overrides,
  };
}

let wrapper: VueWrapper | null = null;

function mountButton(props: Record<string, unknown> = {}) {
  wrapper = mount(RewritePolicyRenewButton, {
    props: {
      customerCode: "100123",
      quoteId: 14,
      ...props,
    },
    global: {
      plugins: [PrimeVue, ToastService],
    },
  });
  return wrapper;
}

describe("RewritePolicyRenewButton", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mocks.canManageOwned.mockReturnValue(true);
    mocks.listRenewals.mockResolvedValue({ version: 3, renewals: [] });
  });

  afterEach(() => {
    wrapper?.unmount();
    wrapper = null;
  });

  it("loads the quote, opens the renew dialog, and navigates to the newly issued renewal term", async () => {
    const policy = samplePolicy();
    mocks.getQuote.mockResolvedValue(policy);

    mountButton({ policy });
    await flushPromises();

    const renewBtn = wrapper!.findAll("button").find((b) => b.text().includes("Renew Policy"));
    expect(renewBtn).toBeDefined();
    await renewBtn!.trigger("click");
    await flushPromises();

    expect(mocks.getQuote).toHaveBeenCalledWith("100123", 14);
    expect(wrapper!.find('[data-testid="renew-dialog"]').exists()).toBe(true);

    await wrapper!.find('[data-testid="emit-renewed"]').trigger("click");
    await flushPromises();

    expect(wrapper!.emitted("saved")).toHaveLength(1);
    expect(wrapper!.emitted("renewed")).toHaveLength(1);
    expect(mocks.push).toHaveBeenCalledWith({
      name: "policy-rewrite-home-detail",
      params: { customerCode: "100123", quoteId: 99 },
    });
  });

  it("shows View Renewal instead of Renew Policy when an issued renewal already exists", async () => {
    const issuedSuccessor = samplePolicy({
      id: 42,
      renewal_of_id: 14,
      coverage_type: "commercial",
      contract_type: "commercial",
    });
    mocks.listRenewals.mockResolvedValue({ version: 4, renewals: [issuedSuccessor] });

    mountButton();
    await flushPromises();

    expect(wrapper!.text()).not.toContain("Renew Policy");
    const viewBtn = wrapper!.findAll("button").find((b) => b.text().includes("View Renewal"));
    expect(viewBtn).toBeDefined();
    await viewBtn!.trigger("click");

    expect(mocks.push).toHaveBeenCalledWith({
      name: "policy-rewrite-commercial-detail",
      params: { customerCode: "100123", quoteId: 42 },
    });
  });

  it("hides the Renew Policy button when cancelled or lacking write permission", async () => {
    mountButton({ cancelled: true });
    await flushPromises();
    expect(wrapper!.find("button").exists()).toBe(false);

    wrapper!.unmount();
    mocks.canManageOwned.mockReturnValue(false);
    mountButton();
    await flushPromises();
    expect(wrapper!.find("button").exists()).toBe(false);
  });
});
