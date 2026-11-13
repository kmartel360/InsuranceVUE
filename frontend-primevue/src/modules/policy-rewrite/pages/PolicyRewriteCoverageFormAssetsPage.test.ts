import { afterEach, beforeEach, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Button from "primevue/button";
import {
  defaultCommercialContract,
  type RewriteCommercialContract,
} from "@/services/policyRewriteApi";
import Page from "./PolicyRewriteCoverageFormAssetsPage.vue";
import RewriteCommercialOperations from "../components/RewriteCommercialOperations.vue";

const mocks = vi.hoisted(() => ({
  quote: vi.fn(),
  changes: vi.fn(),
  form: vi.fn(),
  correct: vi.fn(),
  replace: vi.fn(),
  push: vi.fn(),
}));
vi.mock("@/services/policyRewriteApi", async (original) => ({
  ...(await original<typeof import("@/services/policyRewriteApi")>()),
  policyRewriteApi: {
    getQuote: mocks.quote,
    listChanges: mocks.changes,
    getQuoteCoverageForm: mocks.form,
    correctAssets: mocks.correct,
  },
}));
vi.mock("@/stores/auth", () => ({ useAuthStore: () => ({ isAdmin: true }) }));
vi.mock("vue-router", () => ({
  useRouter: () => ({ push: mocks.push, replace: mocks.replace }),
}));

let wrapper: VueWrapper | undefined;
beforeEach(() => {
  vi.resetAllMocks();
  mocks.quote.mockResolvedValue({
    id: 9,
    version: 7,
    contract_type: "commercial",
    status: "issued",
    contract_data: defaultCommercialContract(),
  });
  mocks.changes.mockResolvedValue({
    version: 7,
    latest_contract: { contract_data: defaultCommercialContract(), named_insureds: [] },
  });
  mocks.correct.mockResolvedValue({});
});
afterEach(() => wrapper?.unmount());

async function open() {
  wrapper = mount(Page, {
    props: { customerCode: "100001", quoteId: "9", commercial: true },
    global: {
      plugins: [PrimeVue],
      stubs: {
        RewriteCommercialBrokerDeclaration: true,
        RewriteCommercialCustomerInformation: true,
        RewriteCommercialOperations: true,
        RewriteCommercialLocations: true,
        RewriteCommercialNonLocationCoverages: true,
        RewriteCommercialLiability: true,
      },
    },
  });
  await flushPromises();
  return wrapper;
}

it.each([false, true])(
  "saves manual coded Commercial assets without builder forms; conflict=%s",
  async (conflict) => {
    await open();
    expect(mocks.form).not.toHaveBeenCalled();
    const operations = wrapper!.findComponent(RewriteCommercialOperations);
    const contract = (operations.props() as { modelValue: RewriteCommercialContract }).modelValue;
    const corrected = {
      ...contract,
      operations: {
        ...contract.operations,
        description: "Manually entered business operations",
      },
    };
    operations.vm.$emit("update:modelValue", corrected);
    if (conflict)
      mocks.correct.mockRejectedValue({
        response: { status: 409, data: { message: "The policy changed. Reload before saving." } },
      });
    await flushPromises();
    wrapper!
      .findAllComponents(Button)
      .find((button) => button.props("label") === "Save correction")!
      .vm.$emit("click");
    await flushPromises();
    expect(mocks.correct).toHaveBeenCalledExactlyOnceWith("100001", 9, {
      version: 7,
      contract_data: corrected,
    });
    if (conflict) {
      expect(mocks.replace).not.toHaveBeenCalled();
      expect(wrapper!.text()).toContain("The policy changed. Reload before saving.");
      expect(wrapper!.findComponent(RewriteCommercialOperations).props()).toMatchObject({
        modelValue: corrected,
        readonly: true,
      });
    } else {
      expect(mocks.replace).toHaveBeenCalledWith({
        name: "policy-rewrite-commercial-detail",
        params: { customerCode: "100001", quoteId: "9" },
      });
    }
  },
);

it("blocks editing when the quote and current snapshot versions differ", async () => {
  mocks.changes.mockResolvedValue({
    version: 8,
    latest_contract: { contract_data: defaultCommercialContract(), named_insureds: [] },
  });
  await open();
  expect(wrapper!.text()).toContain("The policy changed while loading");
  expect(wrapper!.findComponent(RewriteCommercialOperations).exists()).toBe(false);
  expect(mocks.correct).not.toHaveBeenCalled();
});
