import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import Button from "primevue/button";
import PrimeVue from "primevue/config";
import { defineComponent, h } from "vue";
import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import type { RewriteGeneratedDocument } from "@/services/policyRewriteDocumentsApi";
import { formatDate } from "@/utils/formatters";
import RewritePolicyDocumentsPanel from "./RewritePolicyDocumentsPanel.vue";

const mocks = vi.hoisted(() => ({
  list: vi.fn(),
  view: vi.fn(),
  download: vi.fn(),
  deleteDocument: vi.fn(),
  viewNative: vi.fn(),
  downloadNative: vi.fn(),
  toastAdd: vi.fn(),
  confirmRequire: vi.fn(),
}));

vi.mock("@/services/policyRewriteDocumentsApi", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/services/policyRewriteDocumentsApi")>()),
  policyRewriteDocumentsApi: {
    listPolicyDocuments: mocks.list,
    viewDocument: mocks.view,
    downloadDocument: mocks.download,
    deleteDocument: mocks.deleteDocument,
  },
}));
vi.mock("@/utils/native", () => ({
  viewNative: mocks.viewNative,
  downloadNative: mocks.downloadNative,
}));
vi.mock("primevue/usetoast", () => ({ useToast: () => ({ add: mocks.toastAdd }) }));
vi.mock("primevue/useconfirm", () => ({ useConfirm: () => ({ require: mocks.confirmRequire }) }));

const generated = (overrides: Partial<RewriteGeneratedDocument>): RewriteGeneratedDocument => ({
  id: 1,
  filename: "Declarations_POL-9_0123456789ab.pdf",
  mime_type: "application/pdf",
  file_size: 1024,
  uploaded_by: "agent@example.com",
  uploaded_at: "2026-03-02",
  notes: null,
  policy_number: "POL-9",
  policy_rewrite_quote_id: 9,
  policy_rewrite_revision_id: 11,
  policy_rewrite_cancellation_id: null,
  policy_rewrite_document_template_id: 1,
  document_category_id: 3,
  category_name: "Policy Documents",
  ...overrides,
});

const declarations = generated({ id: 1 });
const changeLetter = generated({
  id: 2,
  filename: "Change_letter_POL-9_abcdef012345.docx",
  uploaded_by: null,
  uploaded_at: null,
  category_name: null,
});
const pinkCard = generated({ id: 3, filename: "Pink_card_POL-9_aaaaaaaaaaaa.pdf" });

const DialogStub = defineComponent({
  name: "RewriteGenerateDocumentDialog",
  props: {
    modelValue: { type: Boolean, default: false },
    customerCode: { type: String, default: "" },
    quoteId: { type: Number, default: 0 },
    contractType: { type: String, default: "" },
    lineOfBusinessId: { type: Number, default: 0 },
    formId: Number,
    formVersion: Number,
  },
  emits: ["update:modelValue", "generated"],
  setup: () => () => h("div", { class: "dialog-stub" }),
});

const ImportDialogStub = defineComponent({
  name: "ImportDocumentsDialog",
  props: {
    modelValue: { type: Boolean, default: false },
    clientCode: { type: String, default: "" },
    quoteId: Number,
  },
  emits: ["update:modelValue", "imported"],
  setup: () => () => h("div", { class: "import-dialog-stub" }),
});

const MergeDialogStub = defineComponent({
  name: "MergeDocumentsDialog",
  props: {
    modelValue: { type: Boolean, default: false },
    clientCode: { type: String, default: "" },
    quoteId: Number,
  },
  emits: ["update:modelValue", "merged"],
  setup: () => () => h("div", { class: "merge-dialog-stub" }),
});

const UploadDialogStub = defineComponent({
  name: "UploadDocumentDialog",
  props: {
    modelValue: { type: Boolean, default: false },
    clientCode: { type: String, default: "" },
    fixedPolicyId: { type: Number, default: null },
    initialFiles: { type: Array, default: () => [] },
  },
  emits: ["update:modelValue", "uploaded"],
  setup: () => () => h("div", { class: "upload-dialog-stub" }),
});

let wrapper: VueWrapper;
beforeEach(() => {
  vi.resetAllMocks();
  mocks.list.mockResolvedValue([declarations, changeLetter]);
  mocks.view.mockResolvedValue(new Blob(["view"]));
  mocks.download.mockResolvedValue(new Blob(["download"]));
  mocks.deleteDocument.mockResolvedValue(undefined);
  mocks.viewNative.mockResolvedValue(undefined);
  mocks.downloadNative.mockResolvedValue(null);
});
afterEach(() => {
  wrapper?.unmount();
});

async function open(props: Partial<{ quoteId: number }> = {}, allowGeneration = true) {
  wrapper = mount(RewritePolicyDocumentsPanel, {
    props: {
      customerCode: "123456",
      quoteId: 9,
      ...(allowGeneration ? { contractType: "auto" as const, lineOfBusinessId: 2 } : {}),
      ...props,
    },
    global: {
      plugins: [PrimeVue],
      directives: { tooltip: {} },
      stubs: {
        RewriteGenerateDocumentDialog: DialogStub,
        ImportDocumentsDialog: ImportDialogStub,
        MergeDocumentsDialog: MergeDialogStub,
        UploadDocumentDialog: UploadDialogStub,
      },
    },
  });
  await flushPromises();
}
const dialog = () => wrapper.findComponent(DialogStub);
const importDialog = () => wrapper.findComponent(ImportDialogStub);
const mergeDialog = () => wrapper.findComponent(MergeDialogStub);
const uploadDialog = () => wrapper.findComponent(UploadDialogStub);
const buttonLabelled = (label: string) =>
  wrapper.findAllComponents(Button).find((button) => button.props("label") === label)!;
const rowButton = (action: "View" | "Download" | "Delete", name: string) =>
  wrapper.find(`button[aria-label="${action} ${name}"]`);
const rows = () => wrapper.findAll("tbody tr");

describe("policy documents panel", () => {
  it("passes the exact form version through to document generation", async () => {
    await open();
    await wrapper.setProps({ contractType: "form", formId: 31, formVersion: 2 });
    expect(buttonLabelled("Generate document").exists()).toBe(true);
    expect(dialog().props()).toMatchObject({
      contractType: "form",
      formId: 31,
      formVersion: 2,
      lineOfBusinessId: 2,
    });
    await wrapper.setProps({ formVersion: null });
    expect(dialog().exists()).toBe(false);
  });

  it("lists the documents generated for this policy under their readable names", async () => {
    await open();

    expect(mocks.list).toHaveBeenCalledExactlyOnceWith("123456", 9);
    expect(rows()).toHaveLength(2);
    const [first, second] = rows();
    expect(first!.text()).toContain("Declarations_POL-9.pdf");
    expect(first!.text()).toContain("Policy Documents");
    expect(first!.text()).toContain(formatDate("2026-03-02"));
    expect(first!.text()).toContain("agent@example.com");
    expect(first!.find("i.pi-file-pdf").exists()).toBe(true);
    expect(second!.text()).toContain("Change_letter_POL-9.docx");
    expect(second!.find("i.pi-file-word").exists()).toBe(true);
    expect(wrapper.text()).not.toContain("0123456789ab");
    expect(wrapper.text()).not.toContain("abcdef012345");
  });

  it("shows a dash where a document has no category, date or author", async () => {
    await open();

    const [, second] = rows();
    expect(second!.findAll("span.text-surface-300")).toHaveLength(3);
  });

  it("shows a loading state until the documents arrive", async () => {
    let release!: (value: RewriteGeneratedDocument[]) => void;
    mocks.list.mockReturnValue(
      new Promise((resolve) => {
        release = resolve;
      }),
    );
    await open();

    expect(wrapper.find('[role="status"]').exists()).toBe(true);
    expect(wrapper.find("table").exists()).toBe(false);

    release([declarations]);
    await flushPromises();
    expect(wrapper.find('[role="status"]').exists()).toBe(false);
    expect(rows()).toHaveLength(1);
  });

  it("explains that no documents have been generated yet", async () => {
    mocks.list.mockResolvedValue([]);
    await open();

    expect(wrapper.text()).toContain("No documents have been generated for this policy yet.");
  });

  it("lists documents without generation when the policy source is unresolved", async () => {
    await open({}, false);

    expect(rows()).toHaveLength(2);
    expect(wrapper.text()).toContain("The policy's document source could not be resolved.");
    expect(
      wrapper
        .findAllComponents(Button)
        .some((button) => button.props("label") === "Generate document"),
    ).toBe(false);
    expect(dialog().exists()).toBe(false);
  });

  describe("when the list cannot be loaded", () => {
    it("says so instead of claiming there are no documents, and can try again", async () => {
      mocks.list.mockRejectedValueOnce(new Error("Network down"));
      await open();

      expect(wrapper.text()).toContain("Network down");
      expect(wrapper.text()).not.toContain("No documents have been generated");
      expect(wrapper.find("table").exists()).toBe(false);

      await buttonLabelled("Try again").trigger("click");
      await flushPromises();
      expect(mocks.list).toHaveBeenCalledTimes(2);
      expect(wrapper.text()).not.toContain("Network down");
      expect(rows()).toHaveLength(2);
    });

    it("keeps generating available", async () => {
      mocks.list.mockRejectedValue(new Error("Network down"));
      await open();

      expect(buttonLabelled("Generate document").attributes("disabled")).toBeUndefined();
    });
  });

  describe("generating", () => {
    it("opens the dialog for this policy's line of business", async () => {
      await open();
      expect(dialog().props()).toMatchObject({
        modelValue: false,
        customerCode: "123456",
        quoteId: 9,
        contractType: "auto",
        lineOfBusinessId: 2,
      });

      await buttonLabelled("Generate document").trigger("click");
      expect(dialog().props("modelValue")).toBe(true);

      dialog().vm.$emit("update:modelValue", false);
      await flushPromises();
      expect(dialog().props("modelValue")).toBe(false);
    });

    it("refreshes the list and confirms by name once a document is generated", async () => {
      await open();
      mocks.list.mockResolvedValue([pinkCard, declarations, changeLetter]);

      dialog().vm.$emit("generated", pinkCard);
      await flushPromises();

      expect(mocks.list).toHaveBeenCalledTimes(2);
      expect(rows()).toHaveLength(3);
      expect(rows()[0]!.text()).toContain("Pink_card_POL-9.pdf");
      expect(mocks.toastAdd).toHaveBeenCalledExactlyOnceWith(
        expect.objectContaining({
          severity: "success",
          summary: "Document generated",
          detail: "Pink_card_POL-9.pdf",
        }),
      );
    });

    it("keeps the rows and offers a retry when the refresh fails", async () => {
      await open();
      mocks.list.mockRejectedValueOnce(new Error("Network down"));

      dialog().vm.$emit("generated", pinkCard);
      await flushPromises();

      expect(rows()).toHaveLength(2);
      expect(wrapper.text()).toContain("Network down");
      expect(buttonLabelled("Try again").exists()).toBe(true);
    });
  });

  describe("viewing", () => {
    it("opens the file under its readable name", async () => {
      await open();

      await rowButton("View", "Declarations_POL-9.pdf").trigger("click");
      await flushPromises();

      expect(mocks.view).toHaveBeenCalledExactlyOnceWith(1);
      expect(mocks.viewNative).toHaveBeenCalledExactlyOnceWith(
        "Declarations_POL-9.pdf",
        expect.any(Blob),
      );
    });

    it("tells the user when the file cannot be opened", async () => {
      mocks.view.mockRejectedValue(new Error("gone"));
      await open();

      await rowButton("View", "Declarations_POL-9.pdf").trigger("click");
      await flushPromises();

      expect(mocks.viewNative).not.toHaveBeenCalled();
      expect(mocks.toastAdd).toHaveBeenCalledExactlyOnceWith(
        expect.objectContaining({ severity: "error", detail: "Could not open file" }),
      );
    });
  });

  describe("downloading", () => {
    it("saves the file under its readable name without a message in the browser", async () => {
      await open();

      await rowButton("Download", "Change_letter_POL-9.docx").trigger("click");
      await flushPromises();

      expect(mocks.download).toHaveBeenCalledExactlyOnceWith(2);
      expect(mocks.downloadNative).toHaveBeenCalledExactlyOnceWith(
        "Change_letter_POL-9.docx",
        expect.any(Blob),
      );
      expect(mocks.toastAdd).not.toHaveBeenCalled();
    });

    it("reports where a native app saved the file", async () => {
      mocks.downloadNative.mockResolvedValue("Saved to /Documents/Declarations_POL-9.pdf");
      await open();

      await rowButton("Download", "Declarations_POL-9.pdf").trigger("click");
      await flushPromises();

      expect(mocks.toastAdd).toHaveBeenCalledExactlyOnceWith(
        expect.objectContaining({
          severity: "success",
          detail: "Saved to /Documents/Declarations_POL-9.pdf",
        }),
      );
    });

    it("tells the user when the file cannot be downloaded", async () => {
      mocks.download.mockRejectedValue(new Error("gone"));
      await open();

      await rowButton("Download", "Declarations_POL-9.pdf").trigger("click");
      await flushPromises();

      expect(mocks.downloadNative).not.toHaveBeenCalled();
      expect(mocks.toastAdd).toHaveBeenCalledExactlyOnceWith(
        expect.objectContaining({ severity: "error", detail: "Could not download file" }),
      );
    });
  });

  describe("when the policy changes", () => {
    it("loads the new policy's documents and ignores a slower earlier response", async () => {
      let releaseFirst!: (value: RewriteGeneratedDocument[]) => void;
      mocks.list.mockReturnValueOnce(
        new Promise((resolve) => {
          releaseFirst = resolve;
        }),
      );
      mocks.list.mockResolvedValueOnce([pinkCard]);
      await open();

      await wrapper.setProps({ quoteId: 10 });
      await flushPromises();
      expect(mocks.list).toHaveBeenLastCalledWith("123456", 10);
      expect(rows()).toHaveLength(1);

      releaseFirst([declarations, changeLetter]);
      await flushPromises();
      expect(rows()).toHaveLength(1);
      expect(rows()[0]!.text()).toContain("Pink_card_POL-9.pdf");
    });
  });

  describe("importing, merging, and deleting policy documents", () => {
    it("opens the policy-scoped Import dialog and reloads when files are imported", async () => {
      await open();
      expect(importDialog().props()).toMatchObject({
        modelValue: false,
        clientCode: "123456",
        quoteId: 9,
      });

      await buttonLabelled("Import").trigger("click");
      expect(importDialog().props("modelValue")).toBe(true);

      mocks.list.mockResolvedValue([pinkCard, declarations, changeLetter]);
      importDialog().vm.$emit("imported");
      await flushPromises();

      expect(mocks.list).toHaveBeenCalledTimes(2);
      expect(rows()).toHaveLength(3);
    });

    it("opens the policy-scoped Merge dialog and reloads when documents are merged", async () => {
      await open();
      expect(mergeDialog().props()).toMatchObject({
        modelValue: false,
        clientCode: "123456",
        quoteId: 9,
      });

      await buttonLabelled("Merge").trigger("click");
      expect(mergeDialog().props("modelValue")).toBe(true);

      mocks.list.mockResolvedValue([pinkCard, declarations, changeLetter]);
      mergeDialog().vm.$emit("merged");
      await flushPromises();

      expect(mocks.list).toHaveBeenCalledTimes(2);
      expect(rows()).toHaveLength(3);
    });

    it("confirms before deleting a document and reloads on success", async () => {
      mocks.confirmRequire.mockImplementation((opts: { accept?: () => Promise<void> }) => {
        void opts.accept?.();
      });
      await open();
      mocks.list.mockResolvedValue([changeLetter]);

      await rowButton("Delete", "Declarations_POL-9.pdf").trigger("click");
      await flushPromises();

      expect(mocks.confirmRequire).toHaveBeenCalledOnce();
      expect(mocks.deleteDocument).toHaveBeenCalledExactlyOnceWith(1);
      expect(mocks.toastAdd).toHaveBeenCalledWith(
        expect.objectContaining({
          severity: "success",
          summary: "Deleted",
          detail: "Declarations_POL-9.pdf deleted",
        }),
      );
      expect(rows()).toHaveLength(1);
    });

    it("shows drop overlay on file drag and opens policy-locked Upload dialog with dropped files", async () => {
      await open();
      const dropzone = wrapper.find('[data-testid="policy-documents-dropzone"]');

      await dropzone.trigger("dragenter", { dataTransfer: { types: ["Files"] } });
      expect(wrapper.find('[data-testid="policy-documents-drop-overlay"]').exists()).toBe(true);

      const dropped = new File(["pdf"], "signed_app.pdf", { type: "application/pdf" });
      await dropzone.trigger("drop", { dataTransfer: { types: ["Files"], files: [dropped] } });

      expect(wrapper.find('[data-testid="policy-documents-drop-overlay"]').exists()).toBe(false);
      expect(uploadDialog().props()).toMatchObject({
        modelValue: true,
        clientCode: "123456",
        fixedPolicyId: 9,
        initialFiles: [dropped],
      });

      mocks.list.mockResolvedValue([pinkCard, declarations, changeLetter]);
      uploadDialog().vm.$emit("uploaded");
      await flushPromises();
      expect(mocks.list).toHaveBeenCalledTimes(2);
      expect(rows()).toHaveLength(3);
    });

    it("shows an error toast when deleting fails", async () => {
      mocks.confirmRequire.mockImplementation((opts: { accept?: () => Promise<void> }) => {
        void opts.accept?.();
      });
      mocks.deleteDocument.mockRejectedValue(new Error("forbidden"));
      await open();

      await rowButton("Delete", "Declarations_POL-9.pdf").trigger("click");
      await flushPromises();

      expect(mocks.toastAdd).toHaveBeenCalledWith(
        expect.objectContaining({ severity: "error", detail: "Could not delete file" }),
      );
    });
  });
});
