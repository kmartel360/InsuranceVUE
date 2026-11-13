import { afterEach, beforeEach, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import { defineComponent } from "vue";
import PrimeVue from "primevue/config";
import Page from "./PolicyRewritePersonalAssetsPage.vue";

const mocks = vi.hoisted(() => ({
  account: vi.fn(),
  members: vi.fn(),
  quote: vi.fn(),
  changes: vi.fn(),
  correct: vi.fn(),
  push: vi.fn(),
  isAdmin: true,
}));
vi.mock("@/services/accountsApi", () => ({ accountsApi: { get: mocks.account } }));
vi.mock("@/services/membersApi", () => ({ membersApi: { listForAccount: mocks.members } }));
vi.mock("@/services/policyRewriteApi", async (original) => ({
  ...(await original<typeof import("@/services/policyRewriteApi")>()),
  policyRewriteApi: {
    getQuote: mocks.quote,
    listChanges: mocks.changes,
    correctAssets: mocks.correct,
  },
}));
vi.mock("@/stores/auth", () => ({
  useAuthStore: () => ({
    get isAdmin() {
      return mocks.isAdmin;
    },
  }),
}));
vi.mock("vue-router", () => ({ useRouter: () => ({ push: mocks.push }) }));

const HomeForm = defineComponent({
  props: { quote: Object, changeDraft: Object, assetCorrection: Boolean },
  emits: ["saved", "reload"],
  template: "<div />",
});
const AutoForm = defineComponent({
  props: { quote: Object, changeDraft: Object, assetCorrection: Boolean },
  emits: ["saved", "reload"],
  template: "<div />",
});
let wrapper: VueWrapper | undefined;
beforeEach(() => {
  vi.resetAllMocks();
  mocks.isAdmin = true;
  mocks.account.mockResolvedValue({ customer_code: "100001" });
  mocks.members.mockResolvedValue([]);
  mocks.correct.mockResolvedValue({});
});
afterEach(() => wrapper?.unmount());

async function open(coverageType: "auto" | "home") {
  wrapper = mount(Page, {
    props: { customerCode: "100001", quoteId: "9", coverageType },
    global: {
      plugins: [PrimeVue],
      stubs: { RewriteHomeQuoteForm: HomeForm, PolicyRewriteAutoQuoteForm: AutoForm },
    },
  });
  await flushPromises();
  return wrapper;
}

it.each(["home", "auto"] as const)(
  "opens the current %s assets and saves only contract data with the loaded version",
  async (coverageType) => {
    const stored = coverageType === "home" ? { locations: [] } : { vehicles: [], drivers: [] };
    const latest =
      coverageType === "home"
        ? { schema_version: 2, locations: [] }
        : { vehicles: [{ vehicle_key: "current" }], drivers: [] };
    mocks.quote.mockResolvedValue({
      id: 9,
      version: 7,
      contract_type: coverageType,
      status: "issued",
      start_date: "2026-01-01",
      contract_data: stored,
    });
    mocks.changes.mockResolvedValue({
      version: 7,
      latest_contract: {
        contract_data: latest,
        named_insureds: [],
        policy_information: {},
      },
    });
    await open(coverageType);
    const form = wrapper!.findComponent(coverageType === "home" ? HomeForm : AutoForm);
    const props = form.props() as {
      quote: { contract_data: unknown };
      assetCorrection: boolean;
      changeDraft: {
        save: (payload: { contract_data: unknown; premium: number }) => Promise<void>;
      };
    };
    expect(props.quote.contract_data).toEqual(latest);
    expect(props.assetCorrection).toBe(true);
    const corrected = { ...latest };
    await props.changeDraft.save({ contract_data: corrected, premium: 99999 });
    expect(mocks.correct).toHaveBeenCalledWith("100001", 9, {
      version: 7,
      contract_data: corrected,
    });
    form.vm.$emit("saved");
    await flushPromises();
    expect(mocks.push).toHaveBeenCalledWith({
      name: `policy-rewrite-${coverageType}-detail`,
      params: { customerCode: "100001", quoteId: "9" },
    });
  },
);

it("blocks non-admin access without loading or saving policy data", async () => {
  mocks.isAdmin = false;
  await open("home");
  expect(wrapper!.text()).toContain("Administrator access is required");
  expect(mocks.quote).not.toHaveBeenCalled();
  expect(mocks.correct).not.toHaveBeenCalled();
});

it.each([
  { version: 8, contract_type: "home", message: "The policy changed while loading" },
  { version: 7, contract_type: "auto", message: "not supported by this asset editor" },
])(
  "does not open a stale or wrong-line policy: %j",
  async ({ version, contract_type, message }) => {
    mocks.quote.mockResolvedValue({ id: 9, version, contract_type, status: "issued" });
    mocks.changes.mockResolvedValue({ version: 7 });
    await open("home");
    expect(wrapper!.text()).toContain(message);
    expect(wrapper!.findComponent(HomeForm).exists()).toBe(false);
    expect(mocks.correct).not.toHaveBeenCalled();
  },
);
