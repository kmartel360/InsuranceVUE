import { afterEach, beforeEach, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Button from "primevue/button";
import Tabs from "primevue/tabs";
import Tab from "primevue/tab";
import {
  defaultCommercialContract,
  defaultRewritePolicyInformation,
  type RewriteCommercialContract,
} from "@/services/policyRewriteApi";
import Page from "./PolicyRewriteCoverageFormAssetsPage.vue";
import RewriteCommercialOperations from "../components/RewriteCommercialOperations.vue";
import RewriteCommercialLocations from "../components/RewriteCommercialLocations.vue";
import RewritePolicyAddressesFields from "../components/RewritePolicyAddressesFields.vue";

const mocks = vi.hoisted(() => ({
  account: vi.fn(),
  quote: vi.fn(),
  changes: vi.fn(),
  form: vi.fn(),
  correct: vi.fn(),
  replace: vi.fn(),
  push: vi.fn(),
}));
vi.mock("@/services/accountsApi", () => ({ accountsApi: { get: mocks.account } }));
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
const propsOf = <T>(found: { props(): unknown }) => found.props() as T;
type LocationProps = { mode: "information" | "coverage" };
beforeEach(() => {
  vi.resetAllMocks();
  vi.stubGlobal("matchMedia", () => ({
    matches: false,
    addEventListener() {},
    removeEventListener() {},
  }));
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  );
  mocks.account.mockResolvedValue({
    customer_code: "100001",
    address1: "50 Updated Account St",
    address2: null,
    city: "Ottawa",
    province: "ON",
    postal_code: "K1A 0B1",
  });
  mocks.quote.mockResolvedValue({
    id: 9,
    version: 7,
    contract_type: "commercial",
    status: "issued",
    contract_data: defaultCommercialContract(),
  });
  mocks.changes.mockResolvedValue({
    version: 7,
    latest_contract: {
      contract_data: defaultCommercialContract(),
      named_insureds: [],
      policy_information: defaultRewritePolicyInformation(),
      resolved_addresses: {
        mailing: {
          address1: "10 Saved Street",
          address2: null,
          city: "Toronto",
          province: "ON",
          postal_code: "M5V 1A1",
        },
        risk: {
          address1: "10 Saved Street",
          address2: null,
          city: "Toronto",
          province: "ON",
          postal_code: "M5V 1A1",
        },
      },
    },
  });
  mocks.correct.mockResolvedValue({});
});
afterEach(() => {
  wrapper?.unmount();
  wrapper = undefined;
  vi.unstubAllGlobals();
});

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

async function selectTab(value: string) {
  wrapper!.findComponent(Tabs).vm.$emit("update:value", value);
  await flushPromises();
}

it("keeps the Commercial sections in tabs and shares the selected location between location tabs", async () => {
  await open();
  expect(wrapper!.findAllComponents(Tab).map((tab) => tab.text())).toEqual([
    "Policy Information",
    "Customer Information",
    "Operations",
    "Location Information",
    "Location Coverage",
    "Non-Location Coverages",
    "Liability",
  ]);
  expect(
    wrapper!
      .findAll('[role="tabpanel"]')
      .filter((panel) => panel.isVisible())
      .map((panel) => panel.attributes("data-p-active")),
  ).toEqual(["true"]);
  await selectTab("location-information");
  const locations = wrapper!.findAllComponents(RewriteCommercialLocations);
  const information = locations.find(
    (component) => propsOf<LocationProps>(component).mode === "information",
  )!;
  information.vm.$emit("update:selection", "selected-building");
  await selectTab("location-coverage");
  const coverage = wrapper!
    .findAllComponents(RewriteCommercialLocations)
    .find((component) => propsOf<LocationProps>(component).mode === "coverage")!;
  expect(coverage.props()).toMatchObject({ selection: "selected-building", readonly: false });
  expect(
    wrapper!
      .findAll('[role="tabpanel"]')
      .filter((panel) => panel.isVisible())
      .map((panel) => propsOf<LocationProps>(panel.findComponent(RewriteCommercialLocations)).mode),
  ).toEqual(["coverage"]);
  expect(mocks.correct).not.toHaveBeenCalled();
});

it.each([false, true])(
  "saves manual coded Commercial assets without builder forms; conflict=%s",
  async (conflict) => {
    await open();
    expect(mocks.form).not.toHaveBeenCalled();
    await selectTab("operations");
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
    await selectTab("liability");
    await selectTab("operations");
    expect(wrapper!.findComponent(RewriteCommercialOperations).props()).toMatchObject({
      modelValue: corrected,
    });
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

it("updates mailing/risk addresses and supports syncing an updated account address on Commercial assets", async () => {
  await open();
  expect(wrapper!.text()).toContain("10 Saved Street");
  expect(wrapper!.text()).toContain("50 Updated Account St");
  const useUpdatedButton = wrapper!
    .findAllComponents(Button)
    .find((button) => button.props("label") === "Use updated account address")!;
  useUpdatedButton.vm.$emit("click");
  await flushPromises();

  const addresses = wrapper!.findComponent(RewritePolicyAddressesFields);
  addresses.vm.$emit("update:modelValue", {
    ...defaultRewritePolicyInformation(),
    risk_same_as_mailing: false,
    risk_address1: "900 Separate Risk Rd",
    risk_city: "Hamilton",
    risk_province: "ON",
    risk_postal_code: "L8P 1A1",
  });
  await flushPromises();

  wrapper!
    .findAllComponents(Button)
    .find((button) => button.props("label") === "Save correction")!
    .vm.$emit("click");
  await flushPromises();

  expect(mocks.correct).toHaveBeenCalledExactlyOnceWith("100001", 9, {
    version: 7,
    contract_data: defaultCommercialContract(),
    policy_information: {
      ...defaultRewritePolicyInformation(),
      risk_same_as_mailing: false,
      risk_address1: "900 Separate Risk Rd",
      risk_city: "Hamilton",
      risk_province: "ON",
      risk_postal_code: "L8P 1A1",
    },
    refresh_account_address: true,
  });
});
