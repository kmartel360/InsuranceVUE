import { flushPromises, mount } from "@vue/test-utils";
import { beforeEach, describe, expect, it, vi } from "vitest";
import RewritePolicyChangeLetterDialog from "./RewritePolicyChangeLetterDialog.vue";

const mocks = vi.hoisted(() => ({
  listChanges: vi.fn(),
  generatePolicyChangeLetter: vi.fn(),
  downloadDocument: vi.fn(),
  viewDocument: vi.fn(),
  downloadNative: vi.fn(),
  viewNative: vi.fn(),
}));

vi.mock("@/services/policyRewriteApi", () => ({
  policyRewriteApi: {
    listChanges: mocks.listChanges,
  },
}));

vi.mock("@/services/policyRewriteDocumentsApi", () => ({
  rewriteDocumentDisplayName: (name: string) => name,
  policyRewriteDocumentsApi: {
    generatePolicyChangeLetter: mocks.generatePolicyChangeLetter,
    downloadDocument: mocks.downloadDocument,
    viewDocument: mocks.viewDocument,
  },
}));

vi.mock("@/utils/native", () => ({
  downloadNative: mocks.downloadNative,
  viewNative: mocks.viewNative,
}));

const stubs = {
  Dialog: {
    props: ["visible", "header"],
    template: `<div v-if="visible" data-testid="dialog"><h3>{{ header }}</h3><slot /><slot name="footer" /></div>`,
  },
  Button: {
    props: ["label", "disabled", "loading"],
    emits: ["click"],
    template: `<button :disabled="disabled || loading" @click="$emit('click')">{{ label }}</button>`,
  },
  InputText: {
    props: ["modelValue", "placeholder", "disabled"],
    emits: ["update:modelValue"],
    template: `<input :value="modelValue" :placeholder="placeholder" :disabled="disabled" @input="$emit('update:modelValue', $event.target.value)" />`,
  },
  Select: {
    props: ["modelValue", "options", "disabled"],
    emits: ["update:modelValue"],
    template: `<select :value="modelValue" :disabled="disabled" @change="$emit('update:modelValue', $event.target.value)"><option v-for="o in options" :key="o.value" :value="o.value">{{ o.label }}</option></select>`,
  },
  Message: { template: `<div data-testid="msg"><slot /></div>` },
  Skeleton: { template: `<div data-testid="skeleton" />` },
  Tag: { props: ["value"], template: `<span>{{ value }}</span>` },
};

describe("RewritePolicyChangeLetterDialog", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mocks.generatePolicyChangeLetter.mockResolvedValue({
      document: {
        id: 404,
        filename: "Policy_Change_Request_CA-9048215.pdf",
        mime_type: "application/pdf",
        file_size: 12345,
        uploaded_by: "kevin",
        uploaded_at: "2026-11-30",
        notes: null,
        policy_number: "CA-9048215",
        policy_rewrite_quote_id: 10,
        policy_rewrite_revision_id: 55,
        policy_rewrite_cancellation_id: null,
        policy_rewrite_document_template_id: null,
        document_category_id: 1,
        category_name: "POLICY CHANGE",
      },
      download_url: "/api/documents/404/download",
    });
    mocks.downloadDocument.mockResolvedValue(new Blob(["%PDF"], { type: "application/pdf" }));
    mocks.viewDocument.mockResolvedValue(new Blob(["%PDF"], { type: "application/pdf" }));
    mocks.downloadNative.mockResolvedValue("");
    mocks.viewNative.mockResolvedValue(undefined);
  });

  it("generates and downloads a change letter without driver removal inputs when no driver was removed", async () => {
    const wrapper = mount(RewritePolicyChangeLetterDialog, {
      props: {
        visible: true,
        customerCode: "CUST-1",
        quoteId: 10,
        changeId: 12,
        changeStatus: "issued",
        effectiveAt: "2026-12-01T00:01",
        initialNote: "Bill of sale on file.",
        hasRemovedDriver: false,
      },
      global: { stubs },
    });

    expect(wrapper.text()).not.toContain("Reason for Driver Removal");
    const generateBtn = wrapper
      .findAll("button")
      .find((b) => b.text().includes("Generate & Download PDF"))!;
    await generateBtn.trigger("click");
    await flushPromises();

    expect(mocks.generatePolicyChangeLetter).toHaveBeenCalledWith("CUST-1", 10, 12, {
      note: "Bill of sale on file.",
    });
    expect(mocks.downloadDocument).toHaveBeenCalledWith(404);
    expect(mocks.downloadNative).toHaveBeenCalledWith(
      "Policy_Change_Request_CA-9048215.pdf",
      expect.any(Blob),
    );
    expect(wrapper.emitted("generated")?.[0]?.[0]).toMatchObject({ id: 404 });
    expect(wrapper.emitted("update:visible")?.[0]).toEqual([false]);
  });

  it("shows driver removal reason & OPCF 28A selector when a driver was removed", async () => {
    const wrapper = mount(RewritePolicyChangeLetterDialog, {
      props: {
        visible: true,
        customerCode: "CUST-1",
        quoteId: 10,
        changeId: 15,
        changeStatus: "draft",
        effectiveAt: "2026-12-01T00:01",
        initialNote: null,
        hasRemovedDriver: true,
      },
      global: { stubs },
    });

    expect(wrapper.text()).toContain("Reason for Driver Removal");
    const inputs = wrapper.findAll("input");
    await inputs[1]!.setValue("Employment ended");
    await wrapper.find("select").setValue("no");

    const generateBtn = wrapper
      .findAll("button")
      .find((b) => b.text().includes("Generate & Download PDF"))!;
    await generateBtn.trigger("click");
    await flushPromises();

    expect(mocks.generatePolicyChangeLetter).toHaveBeenCalledWith("CUST-1", 10, 15, {
      note: "",
      driver_removal_reason: "Employment ended",
      opcf_28a_required: false,
    });
  });

  it("loads eligible changes in picker mode and supports Generate & View PDF", async () => {
    mocks.listChanges.mockResolvedValue({
      version: 3,
      latest_change_id: 21,
      opening_contract: { contract_data: { vehicles: [], drivers: [] } },
      changes: [
        {
          id: 21,
          status: "issued",
          source_change_id: null,
          effective_at: "2026-12-01T00:01",
          notes: "Added barber shop location",
          contract_snapshot: { contract_data: { vehicles: [], drivers: [] } },
        },
        {
          id: 19,
          status: "withdrawn",
          source_change_id: null,
          effective_at: "2026-11-20T00:01",
          notes: "Ignored withdrawn",
          contract_snapshot: { contract_data: { vehicles: [], drivers: [] } },
        },
      ],
    });

    const wrapper = mount(RewritePolicyChangeLetterDialog, {
      props: {
        visible: true,
        customerCode: "CUST-1",
        quoteId: 10,
      },
      global: { stubs },
    });
    await flushPromises();

    expect(mocks.listChanges).toHaveBeenCalledWith("CUST-1", 10);
    expect(wrapper.findAll("select option")).toHaveLength(1);

    const viewBtn = wrapper
      .findAll("button")
      .find((b) => b.text().includes("Generate & View PDF"))!;
    await viewBtn.trigger("click");
    await flushPromises();

    expect(mocks.generatePolicyChangeLetter).toHaveBeenCalledWith("CUST-1", 10, 21, {
      note: "Added barber shop location",
    });
    expect(mocks.viewDocument).toHaveBeenCalledWith(404);
    expect(mocks.viewNative).toHaveBeenCalledWith(
      "Policy_Change_Request_CA-9048215.pdf",
      expect.any(Blob),
    );
    expect(wrapper.emitted("generated")?.[0]?.[0]).toMatchObject({ id: 404 });
  });
});
