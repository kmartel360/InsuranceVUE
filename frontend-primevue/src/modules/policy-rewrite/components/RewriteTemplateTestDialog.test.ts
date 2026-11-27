import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Button from "primevue/button";
import RewriteTemplateTestDialog from "./RewriteTemplateTestDialog.vue";

const mocks = vi.hoisted(() => ({
  listTemplateTestSources: vi.fn(),
  renderTemplateTestPreview: vi.fn(),
  getSourceAssets: vi.fn(),
  downloadNative: vi.fn(),
}));

vi.mock("@/services/policyRewriteDocumentsApi", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/services/policyRewriteDocumentsApi")>()),
  policyRewriteDocumentsApi: {
    listTemplateTestSources: mocks.listTemplateTestSources,
    renderTemplateTestPreview: mocks.renderTemplateTestPreview,
    getSourceAssets: mocks.getSourceAssets,
  },
}));
vi.mock("@/utils/native", () => ({ downloadNative: mocks.downloadNative }));
vi.mock("pdfjs-dist", () => ({
  GlobalWorkerOptions: {},
  getDocument: vi.fn(() => ({
    promise: Promise.resolve({
      numPages: 1,
      getPage: vi.fn().mockResolvedValue({
        getViewport: ({ scale }: { scale: number }) => ({ width: 612 * scale, height: 792 * scale }),
        render: vi.fn(() => ({ promise: Promise.resolve(), cancel: vi.fn() })),
      }),
    }),
    destroy: vi.fn(),
  })),
}));

let wrapper: VueWrapper;
beforeEach(() => {
  vi.resetAllMocks();
  vi.stubGlobal("matchMedia", () => ({
    matches: false,
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  }));
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      disconnect() {}
    },
  );
  vi.stubGlobal("URL", {
    createObjectURL: vi.fn(() => "blob:test-preview"),
    revokeObjectURL: vi.fn(),
  });
  mocks.listTemplateTestSources.mockResolvedValue([
    {
      quote_id: 42,
      customer_code: "123456",
      account_name: "Acme Construction Ltd.",
      policy_number: "POL-999",
      status: "issued",
      line_of_business_name: "Commercial General Liability",
      contract_type: "commercial",
      start_date: "2026-01-01",
      expiry_date: "2027-01-01",
      latest_change_revision_id: null,
      active_cancellation_id: null,
    },
  ]);
  mocks.renderTemplateTestPreview.mockResolvedValue(new Blob(["%PDF-1.4"], { type: "application/pdf" }));
});
afterEach(() => {
  wrapper?.unmount();
  vi.unstubAllGlobals();
});

describe("RewriteTemplateTestDialog", () => {
  it("loads compatible policies and renders a live test preview using draft mappings", async () => {
    wrapper = mount(RewriteTemplateTestDialog, {
      props: {
        modelValue: false,
        templateId: 7,
        templateName: "Certificate of Liability",
        purpose: "certificate",
        selectionType: "policy",
        contractType: "commercial",
        lineOfBusinessId: null,
        fieldMappings: { PolicyNo: "policy.policy_number" },
        inputFields: [],
        blankFields: ["Signature"],
        hasDraftChanges: true,
      },
      global: { plugins: [PrimeVue], stubs: { teleport: true } },
    });

    await wrapper.setProps({ modelValue: true });
    await flushPromises();

    expect(mocks.listTemplateTestSources).toHaveBeenCalledWith(7, {
      contract_type: "commercial",
      line_of_business_id: null,
      use_draft_scope: true,
      limit: 25,
    });
    expect(wrapper.text()).toContain("unsaved edits");

    const generateBtn = wrapper
      .findAllComponents(Button)
      .find((b) => b.props("label") === "Generate test preview")!;
    await generateBtn.trigger("click");
    await flushPromises();

    expect(mocks.renderTemplateTestPreview).toHaveBeenCalledWith(
      7,
      expect.objectContaining({
        customer_code: "123456",
        quote_id: 42,
        saved_quote: true,
        field_mappings: { PolicyNo: "policy.policy_number" },
        blank_fields: ["Signature"],
      }),
    );
    expect(wrapper.find("canvas").exists()).toBe(true);
  });
});
