import { afterEach, expect, it, vi } from "vite-plus/test";
import { flushPromises, shallowMount, type VueWrapper } from "@vue/test-utils";
import { defineComponent } from "vue";
import type { Account } from "@/services/accountsApi";
import PolicyRewriteHomeQuotePage from "./PolicyRewriteHomeQuotePage.vue";

const mocks = vi.hoisted(() => ({
  account: vi.fn(),
  members: vi.fn(),
  quote: vi.fn(),
  push: vi.fn(),
  setTitle: vi.fn(),
  close: vi.fn(),
}));

vi.mock("@/services/accountsApi", () => ({
  accountsApi: { get: mocks.account },
}));
vi.mock("@/services/membersApi", () => ({
  membersApi: { listForAccount: mocks.members },
}));
vi.mock("@/services/policyRewriteApi", () => ({
  policyRewriteApi: { getQuote: mocks.quote },
}));
vi.mock("@/stores/tabs", () => ({
  useTabStore: () => ({ setTitle: mocks.setTitle, close: mocks.close }),
}));
vi.mock("vue-router", () => ({
  useRoute: () => ({
    fullPath: "/accounts/100001/policy-rewrite/home-quotes/9/edit",
    query: { returnTo: "/accounts/100001?tab=quotes" },
  }),
  useRouter: () => ({
    push: mocks.push,
    resolve: () => ({ name: "account-detail", params: { id: "100001" } }),
  }),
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
  prospect_stage: null,
  do_not_solicit: false,
  follow_up_date: null,
  estimated_annual_premium: null,
  created_at: null,
  updated_at: null,
  version: 3,
  policy_rewrite_available: true,
  total_premium: null,
  total_premium_formatted: null,
  total_commission: null,
  total_commission_formatted: null,
};

const formStub = defineComponent({
  name: "RewriteHomeQuoteForm",
  props: ["customerCode", "members", "quote", "account"],
  emits: ["saved", "cancel", "busy", "reload"],
  template: "<div data-test='home-quote-form'>{{ quote?.id ?? 'new' }}</div>",
});

let wrapper: VueWrapper | undefined;

afterEach(() => {
  wrapper?.unmount();
  vi.resetAllMocks();
});

function open(quoteId?: string) {
  wrapper = shallowMount(PolicyRewriteHomeQuotePage, {
    props: { customerCode: "100001", ...(quoteId ? { quoteId } : {}) },
    global: { stubs: { RewriteHomeQuoteForm: formStub } },
  });
  return wrapper;
}

it("loads an account-scoped Home quote and its members through the shared APIs", async () => {
  const quote = { id: 9, coverage_type: "home", status: "quote" };
  mocks.account.mockResolvedValue(account);
  mocks.members.mockResolvedValue([{ id: 2 }]);
  mocks.quote.mockResolvedValue(quote);
  const component = open("9");
  await flushPromises();

  expect(mocks.account).toHaveBeenCalledWith("100001");
  expect(mocks.members).toHaveBeenCalledWith("100001");
  expect(mocks.quote).toHaveBeenCalledWith("100001", 9);
  expect(component.find("[data-test='home-quote-form']").text()).toBe("9");
  expect(component.findComponent(formStub).props()).toMatchObject({
    customerCode: "100001",
    members: [{ id: 2 }],
    quote,
    account,
  });
  expect(mocks.setTitle).toHaveBeenCalledWith(
    "/accounts/100001/policy-rewrite/home-quotes/9/edit",
    "Edit Home Quote · Jane Doe",
  );
});

it("starts a new Home quote only when the account is enrolled and available", async () => {
  mocks.account.mockResolvedValue(account);
  mocks.members.mockResolvedValue([]);
  const component = open();
  await flushPromises();

  expect(mocks.quote).not.toHaveBeenCalled();
  expect(component.find("[data-test='home-quote-form']").text()).toBe("new");
  expect(component.findComponent(formStub).props("quote")).toBeNull();
});
