import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, shallowMount, type VueWrapper } from "@vue/test-utils";
import PolicyRewriteAutoQuotePage from "./PolicyRewriteAutoQuotePage.vue";
import PolicyRewriteAutoQuoteForm from "@/components/policies/PolicyRewriteAutoQuoteForm.vue";

const mocks = vi.hoisted(() => ({
  getAccount: vi.fn(),
  getMembers: vi.fn(),
  getQuote: vi.fn(),
  push: vi.fn(),
  close: vi.fn(),
  title: vi.fn(),
}));
vi.mock("@/services/accountsApi", () => ({ accountsApi: { get: mocks.getAccount } }));
vi.mock("@/services/membersApi", () => ({ membersApi: { listForAccount: mocks.getMembers } }));
vi.mock("@/services/policyRewriteApi", () => ({
  policyRewriteApi: { getAutoQuote: mocks.getQuote },
}));
vi.mock("@/stores/tabs", () => ({
  useTabStore: () => ({ close: mocks.close, setTitle: mocks.title }),
}));
vi.mock("vue-router", () => ({
  useRoute: () => ({ fullPath: "/quote-workspace", query: {} }),
  useRouter: () => ({ push: mocks.push, resolve: vi.fn() }),
}));

let wrapper: VueWrapper;
beforeEach(() => {
  mocks.getAccount.mockResolvedValue({ name: "Jane Doe", policy_rewrite_global_enabled: true });
  mocks.getMembers.mockResolvedValue([]);
  mocks.push.mockResolvedValue(undefined);
});
afterEach(() => {
  wrapper?.unmount();
  vi.resetAllMocks();
});
async function open(quoteId?: string) {
  wrapper = shallowMount(PolicyRewriteAutoQuotePage, {
    props: { customerCode: "100001", ...(quoteId == null ? {} : { quoteId }) },
    global: { stubs: { Message: { template: "<div><slot /></div>" } } },
  });
  await flushPromises();
}

describe("Routed rewrite Auto workspace", () => {
  it("ignores historical account availability flags when global creation is enabled", async () => {
    mocks.getAccount.mockResolvedValue({
      name: "Jane Doe",
      policy_rewrite_global_enabled: true,
      policy_rewrite_available: false,
      policy_rewrite_enabled: false,
    });
    await open();
    expect(wrapper.findComponent(PolicyRewriteAutoQuoteForm).exists()).toBe(true);
    expect(wrapper.text()).not.toContain("globally paused");
  });
  it("loads the account and linked members and returns to Quotes after saving", async () => {
    await open();
    expect(mocks.getAccount).toHaveBeenCalledWith("100001");
    expect(mocks.getMembers).toHaveBeenCalledWith("100001");
    expect(mocks.getQuote).not.toHaveBeenCalled();
    wrapper.findComponent(PolicyRewriteAutoQuoteForm).vm.$emit("saved");
    await flushPromises();
    expect(mocks.push).toHaveBeenCalledWith("/accounts/100001?tab=quotes");
    expect(mocks.close).toHaveBeenCalledWith("/quote-workspace");
  });

  it("loads existing quotes even when creation is switched off", async () => {
    mocks.getAccount.mockResolvedValue({ name: "Jane Doe", policy_rewrite_global_enabled: false });
    mocks.getQuote.mockResolvedValue({ id: 9, version: 7, status: "quote" });
    await open("9");
    expect(mocks.getQuote).toHaveBeenCalledWith("100001", 9);
    expect(wrapper.findComponent(PolicyRewriteAutoQuoteForm).props()).toEqual(
      expect.objectContaining({ quote: { id: 9, version: 7, status: "quote" } }),
    );
  });

  it("blocks new quotes only when global creation is paused", async () => {
    mocks.getAccount.mockResolvedValue({ name: "Jane Doe", policy_rewrite_global_enabled: false });
    await open();
    expect(wrapper.text()).toContain("globally paused");
    expect(wrapper.findComponent(PolicyRewriteAutoQuoteForm).exists()).toBe(false);
  });

  it("shows account-scoped read errors without opening an empty edit form", async () => {
    mocks.getQuote.mockRejectedValue({ response: { data: { message: "Quote not found." } } });
    await open("9");
    expect(wrapper.text()).toContain("Quote not found.");
    expect(wrapper.findComponent(PolicyRewriteAutoQuoteForm).exists()).toBe(false);
  });

  it("does not edit an issued quote", async () => {
    mocks.getQuote.mockResolvedValue({ status: "issued" });
    await open("9");
    expect(wrapper.text()).toContain("already been issued");
    expect(wrapper.findComponent(PolicyRewriteAutoQuoteForm).exists()).toBe(false);
  });
});
