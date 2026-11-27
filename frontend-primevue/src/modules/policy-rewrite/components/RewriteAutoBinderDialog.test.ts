import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Button from "primevue/button";
import Checkbox from "primevue/checkbox";
import Select from "primevue/select";
import { defineComponent } from "vue";
import RewriteAutoBinderDialog from "./RewriteAutoBinderDialog.vue";

const mocks = vi.hoisted(() => ({
  revisions: vi.fn(),
  assets: vi.fn(),
  generate: vi.fn(),
  view: vi.fn(),
  open: vi.fn(),
}));
vi.mock("@/services/policyRewriteApi", () => ({
  policyRewriteApi: { getRevisions: mocks.revisions },
}));
vi.mock("@/services/policyRewriteDocumentsApi", async (original) => ({
  ...(await original<typeof import("@/services/policyRewriteDocumentsApi")>()),
  policyRewriteDocumentsApi: {
    getSourceAssets: mocks.assets,
    generateAutoBinder: mocks.generate,
    viewDocument: mocks.view,
  },
}));
vi.mock("@/utils/native", () => ({ viewNative: mocks.open }));

const multiAssets = () => ({
  quote_version: 5,
  assets: {
    vehicles: [
      { key: "veh-1", label: "Vehicle 1 - 2025 Toyota RAV4 - 2T3RWRFV5SW184920" },
      { key: "veh-2", label: "Vehicle 2 - 2021 Honda CR-V - 2HKRW2H9XMH210485" },
    ],
    locations: [],
  },
});

const saved = { id: 88, filename: "Auto_Binder_ARIB014247PA_0123456789ab.pdf" };
let wrapper: VueWrapper;
const propsOf = <T>(found: VueWrapper) => found.props() as T;
const button = (label: string) =>
  wrapper
    .findAllComponents(Button)
    .find((found) => propsOf<{ label: string }>(found).label === label)!;

async function open(initialSourceKey?: string) {
  wrapper = mount(RewriteAutoBinderDialog, {
    props: {
      modelValue: true,
      customerCode: "123456",
      quoteId: 9,
      ...(initialSourceKey ? { initialSourceKey } : {}),
    },
    global: {
      plugins: [PrimeVue],
      stubs: {
        Dialog: defineComponent({ template: "<section><slot /><slot name='footer' /></section>" }),
      },
    },
  });
  await flushPromises();
}

beforeEach(() => {
  vi.resetAllMocks();
  vi.stubGlobal("matchMedia", () => ({
    matches: false,
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  }));
  mocks.revisions.mockResolvedValue({
    quote_id: 9,
    version: 5,
    status: "issued",
    revisions: [
      {
        id: 11,
        revision_type: "issue",
        created_at: "2026-11-14T10:00:00",
        contract_snapshot: {},
        change_status: null,
      },
    ],
  });
  mocks.assets.mockResolvedValue(multiAssets());
  mocks.generate.mockResolvedValue({ document: saved, download_url: "/api/documents/88/download" });
  mocks.view.mockResolvedValue(new Blob(["%PDF"]));
  mocks.open.mockResolvedValue(undefined);
});

afterEach(() => {
  wrapper?.unmount();
  vi.unstubAllGlobals();
});

describe("auto-binder generation", () => {
  it("auto-selects a single vehicle and generates a 1-page binder", async () => {
    mocks.assets.mockResolvedValue({
      quote_version: 5,
      assets: {
        vehicles: [{ key: "veh-1", label: "Vehicle 1 - 2025 Toyota RAV4 - 2T3RWRFV5SW184920" }],
        locations: [],
      },
    });
    await open();
    expect(wrapper.text()).toContain("1 of 1 selected");
    expect(wrapper.text()).toContain("1 binder page (1 Letter page per selected vehicle).");
    expect(button("Generate binder").attributes("disabled")).toBeUndefined();
    await button("Generate binder").trigger("click");
    await flushPromises();
    expect(mocks.generate).toHaveBeenCalledWith("123456", 9, {
      vehicle_keys: ["veh-1"],
      saved_quote: true,
      version: 5,
    });
    expect(mocks.view).toHaveBeenCalledWith(88);
    expect(mocks.open).toHaveBeenCalledWith("Auto_Binder_ARIB014247PA.pdf", expect.any(Blob));
    expect(wrapper.emitted("generated")).toEqual([[saved]]);
    expect(wrapper.emitted("update:modelValue")).toEqual([[false]]);
  });

  it("supports selecting multiple vehicles in source order and switching sources", async () => {
    await open();
    expect(button("Generate binder").attributes("disabled")).toBeDefined();
    await button("Select all").trigger("click");
    expect(wrapper.text()).toContain("2 binder pages (1 Letter page per selected vehicle).");

    wrapper.findComponent(Select).vm.$emit("update:modelValue", "revision:11");
    await flushPromises();
    expect(mocks.assets).toHaveBeenLastCalledWith("123456", 9, { revision_id: 11 });
    expect(wrapper.text()).toContain("0 of 2 selected");

    wrapper.findAllComponents(Checkbox)[0]!.vm.$emit("update:modelValue", ["veh-2", "veh-1"]);
    await flushPromises();
    await button("Generate binder").trigger("click");
    await flushPromises();
    expect(mocks.generate).toHaveBeenCalledWith("123456", 9, {
      vehicle_keys: ["veh-1", "veh-2"],
      revision_id: 11,
    });
  });

  it("retries opening a saved PDF without generating a duplicate binder", async () => {
    mocks.view.mockRejectedValueOnce(new Error("Preview unavailable"));
    await open();
    await button("Select all").trigger("click");
    await button("Generate binder").trigger("click");
    await flushPromises();
    expect(wrapper.text()).toContain("The document was saved.");
    expect(button("Generate binder")).toBeUndefined();
    await button("Open PDF").trigger("click");
    await flushPromises();
    expect(mocks.generate).toHaveBeenCalledTimes(1);
    expect(mocks.view).toHaveBeenCalledTimes(2);
  });
});
