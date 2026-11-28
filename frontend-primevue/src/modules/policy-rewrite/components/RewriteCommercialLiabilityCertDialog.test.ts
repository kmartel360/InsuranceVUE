import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Button from "primevue/button";
import Checkbox from "primevue/checkbox";
import { defineComponent } from "vue";
import RewriteCommercialLiabilityCertDialog from "./RewriteCommercialLiabilityCertDialog.vue";

const mocks = vi.hoisted(() => ({
  revisions: vi.fn(),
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
    generateCommercialLiabilityCertificate: mocks.generate,
    viewDocument: mocks.view,
  },
}));
vi.mock("@/utils/native", () => ({ viewNative: mocks.open }));

const saved = { id: 105, filename: "Certificate_of_Liability_Insurance_COMM-99_0123456789ab.pdf" };
const ContactSelectorStub = defineComponent({
  name: "ContactSelector",
  props: ["modelValue", "placeholder", "showFullAddress"],
  emits: ["update:modelValue"],
  template: "<div class='contact-selector-stub' />",
});

let wrapper: VueWrapper;
const propsOf = <T>(found: VueWrapper) => found.props() as T;
const button = (label: string) =>
  wrapper
    .findAllComponents(Button)
    .find((found) => propsOf<{ label: string }>(found).label === label)!;

async function open(initialSourceKey?: string) {
  wrapper = mount(RewriteCommercialLiabilityCertDialog, {
    props: {
      modelValue: true,
      customerCode: "436718",
      quoteId: 19,
      ...(initialSourceKey ? { initialSourceKey } : {}),
    },
    global: {
      plugins: [PrimeVue],
      stubs: {
        Dialog: defineComponent({ template: "<section><slot /><slot name='footer' /></section>" }),
        ContactSelector: ContactSelectorStub,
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
    quote_id: 19,
    version: 3,
    status: "issued",
    revisions: [
      {
        id: 55,
        revision_type: "issue",
        created_at: "2026-11-14T10:00:00",
        contract_snapshot: {},
        change_status: null,
      },
    ],
  });
  mocks.generate.mockResolvedValue({
    document: saved,
    download_url: "/api/documents/105/download",
  });
  mocks.view.mockResolvedValue(new Blob(["%PDF"]));
  mocks.open.mockResolvedValue(undefined);
});

afterEach(() => {
  wrapper?.unmount();
  vi.unstubAllGlobals();
});

describe("commercial-liability-certificate generation", () => {
  it("allows generating immediately with no holder or additional insured for general proof of insurance", async () => {
    await open();
    expect(button("Generate certificate").attributes("disabled")).toBeUndefined();
    await button("Generate certificate").trigger("click");
    await flushPromises();

    expect(mocks.generate).toHaveBeenCalledWith("436718", 19, {
      certificate_holder_id: null,
      additional_insured_same_as_holder: false,
      additional_insured_id: null,
      description_line1: null,
      description_line2: null,
      cancellation_notice_days: null,
      custom_coverages: [],
      saved_quote: true,
      version: 3,
    });
    expect(mocks.view).toHaveBeenCalledWith(105);
    expect(wrapper.emitted("generated")).toEqual([[saved]]);
  });

  it("supports certificate holder + same-as-holder additional insured and opens the saved PDF", async () => {
    await open();

    const selectors = wrapper.findAllComponents(ContactSelectorStub);
    selectors[0]!.vm.$emit("update:modelValue", { id: 42, name: "Town of Milton" });
    await flushPromises();
    wrapper.findComponent(Checkbox).vm.$emit("update:modelValue", true);
    await flushPromises();

    expect(button("Generate certificate").attributes("disabled")).toBeUndefined();
    await button("Generate certificate").trigger("click");
    await flushPromises();

    expect(mocks.generate).toHaveBeenCalledWith("436718", 19, {
      certificate_holder_id: 42,
      additional_insured_same_as_holder: true,
      additional_insured_id: null,
      description_line1: null,
      description_line2: null,
      cancellation_notice_days: null,
      custom_coverages: [],
      saved_quote: true,
      version: 3,
    });
    expect(mocks.view).toHaveBeenCalledWith(105);
    expect(mocks.open).toHaveBeenCalledWith(
      "Certificate_of_Liability_Insurance_COMM-99.pdf",
      expect.any(Blob),
    );
    expect(wrapper.emitted("generated")).toEqual([[saved]]);
    expect(wrapper.emitted("update:modelValue")).toEqual([[false]]);
  });

  it("uses saved_quote + version when opened on a quote source and retries Open PDF without duplicating", async () => {
    mocks.view.mockRejectedValueOnce(new Error("Preview unavailable"));
    await open("quote");
    wrapper.findAllComponents(ContactSelectorStub)[0]!.vm.$emit("update:modelValue", {
      id: 77,
      name: "Region of Halton",
    });
    await flushPromises();
    await button("Generate certificate").trigger("click");
    await flushPromises();

    expect(mocks.generate).toHaveBeenCalledWith(
      "436718",
      19,
      expect.objectContaining({
        certificate_holder_id: 77,
        saved_quote: true,
        version: 3,
      }),
    );
    expect(wrapper.text()).toContain("The document was saved.");
    await button("Open PDF").trigger("click");
    await flushPromises();
    expect(mocks.generate).toHaveBeenCalledTimes(1);
    expect(mocks.view).toHaveBeenCalledTimes(2);
  });
});
