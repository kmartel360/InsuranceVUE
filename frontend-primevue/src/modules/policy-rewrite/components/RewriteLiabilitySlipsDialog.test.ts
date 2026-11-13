import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Button from "primevue/button";
import Checkbox from "primevue/checkbox";
import Select from "primevue/select";
import { defineComponent } from "vue";
import RewriteLiabilitySlipsDialog from "./RewriteLiabilitySlipsDialog.vue";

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
    generateLiabilitySlips: mocks.generate,
    viewDocument: mocks.view,
  },
}));
vi.mock("@/utils/native", () => ({ viewNative: mocks.open }));

const assets = () => ({
  quote_version: 7,
  assets: {
    vehicles: Array.from({ length: 5 }, (_, index) => ({
      key: `car-${index}`,
      label: `Vehicle ${index + 1} - 2026 Toyota Corolla - VIN${index}`,
    })),
    locations: [],
  },
});
const saved = { id: 77, filename: "Liability_Slips_AUTO-9_0123456789ab.pdf" };
let wrapper: VueWrapper;
const propsOf = <T>(found: VueWrapper) => found.props() as T;
const button = (label: string) =>
  wrapper
    .findAllComponents(Button)
    .find((found) => propsOf<{ label: string }>(found).label === label)!;

async function open(initialSourceKey?: string) {
  wrapper = mount(RewriteLiabilitySlipsDialog, {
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
    version: 7,
    status: "quote",
    revisions: [
      {
        id: 11,
        revision_type: "issue",
        created_at: "2026-01-01T10:00:00",
        contract_snapshot: {},
        change_status: null,
      },
    ],
  });
  mocks.assets.mockResolvedValue(assets());
  mocks.generate.mockResolvedValue({ document: saved, download_url: "/api/documents/77/download" });
  mocks.view.mockResolvedValue(new Blob(["%PDF"]));
  mocks.open.mockResolvedValue(undefined);
});
afterEach(() => {
  wrapper?.unmount();
  vi.unstubAllGlobals();
});

describe("liability-slip generation", () => {
  it("generates all five saved quote vehicles in source order using the loaded version", async () => {
    await open();
    expect(mocks.assets).toHaveBeenCalledWith("123456", 9, { saved_quote: true });
    expect(button("Generate slips").attributes("disabled")).toBeDefined();
    await button("Select all").trigger("click");
    expect(wrapper.text()).toContain("5 slips · 2 Letter pages");
    await button("Generate slips").trigger("click");
    await flushPromises();
    expect(mocks.generate).toHaveBeenCalledWith("123456", 9, {
      vehicle_keys: ["car-0", "car-1", "car-2", "car-3", "car-4"],
      saved_quote: true,
      version: 7,
    });
    expect(mocks.view).toHaveBeenCalledWith(77);
    expect(mocks.open).toHaveBeenCalledWith("Liability_Slips_AUTO-9.pdf", expect.any(Blob));
    expect(wrapper.emitted("generated")).toEqual([[saved]]);
    expect(wrapper.emitted("update:modelValue")).toEqual([[false]]);
  });

  it("supports a subset and clears the old selection when switching to an issued source", async () => {
    await open();
    wrapper.findAllComponents(Checkbox)[0]!.vm.$emit("update:modelValue", ["car-4", "car-1"]);
    await flushPromises();
    expect(wrapper.text()).toContain("2 slips · 1 Letter page");
    wrapper.findComponent(Select).vm.$emit("update:modelValue", "revision:11");
    await flushPromises();
    expect(mocks.assets).toHaveBeenLastCalledWith("123456", 9, { revision_id: 11 });
    expect(wrapper.text()).toContain("0 of 5 selected");
    expect(button("Generate slips").attributes("disabled")).toBeDefined();
    wrapper.findAllComponents(Checkbox)[0]!.vm.$emit("update:modelValue", ["car-4", "car-1"]);
    await flushPromises();
    await button("Generate slips").trigger("click");
    await flushPromises();
    expect(mocks.generate).toHaveBeenCalledWith("123456", 9, {
      vehicle_keys: ["car-1", "car-4"],
      revision_id: 11,
    });
  });

  it("uses the historical source requested by the detail-page toolbar", async () => {
    await open("revision:11");
    expect(mocks.assets).toHaveBeenCalledWith("123456", 9, { revision_id: 11 });
  });

  it("retains the selection on a stale-version error and does not retry automatically", async () => {
    mocks.generate.mockRejectedValue({
      response: { status: 409, data: { message: "Saved source changed. Reload it." } },
    });
    await open();
    wrapper.findAllComponents(Checkbox)[0]!.vm.$emit("update:modelValue", ["car-2"]);
    await flushPromises();
    await button("Generate slips").trigger("click");
    await flushPromises();
    expect(wrapper.text()).toContain("Saved source changed. Reload it.");
    expect(wrapper.text()).toContain("1 of 5 selected");
    expect(mocks.generate).toHaveBeenCalledTimes(1);
    expect(mocks.assets).toHaveBeenCalledTimes(1);
    expect(mocks.view).not.toHaveBeenCalled();
  });

  it("retries opening a saved PDF without generating a duplicate", async () => {
    mocks.view.mockRejectedValueOnce(new Error("Preview unavailable"));
    await open();
    await button("Select all").trigger("click");
    await button("Generate slips").trigger("click");
    await flushPromises();
    expect(wrapper.text()).toContain("The document was saved.");
    expect(button("Generate slips")).toBeUndefined();
    await button("Open PDF").trigger("click");
    await flushPromises();
    expect(mocks.generate).toHaveBeenCalledTimes(1);
    expect(mocks.view).toHaveBeenCalledTimes(2);
  });

  it("ignores an earlier vehicle response after the selected source changes", async () => {
    let release!: (value: ReturnType<typeof assets>) => void;
    mocks.assets.mockImplementationOnce(
      () =>
        new Promise<ReturnType<typeof assets>>((resolve) => {
          release = resolve;
        }),
    );
    await open();
    wrapper.findComponent(Select).vm.$emit("update:modelValue", "revision:11");
    await flushPromises();
    release({
      quote_version: 3,
      assets: { vehicles: [{ key: "old-car", label: "Stale vehicle" }], locations: [] },
    });
    await flushPromises();
    expect(wrapper.text()).not.toContain("Stale vehicle");
    expect(wrapper.findAllComponents(Checkbox)).toHaveLength(5);
  });

  it.each(["sources", "vehicles", "empty"])(
    "shows an explicit %s state without enabling generation",
    async (state) => {
      if (state === "sources") mocks.revisions.mockRejectedValue(new Error("Sources unavailable"));
      if (state === "vehicles") mocks.assets.mockRejectedValue(new Error("Vehicles unavailable"));
      if (state === "empty")
        mocks.assets.mockResolvedValue({
          quote_version: 7,
          assets: { vehicles: [], locations: [] },
        });
      await open();
      expect(wrapper.text()).toContain(
        state === "sources"
          ? "Sources unavailable"
          : state === "vehicles"
            ? "Vehicles unavailable"
            : "This saved source has no vehicles.",
      );
      expect(button("Generate slips").attributes("disabled")).toBeDefined();
      expect(mocks.generate).not.toHaveBeenCalled();
    },
  );
});
