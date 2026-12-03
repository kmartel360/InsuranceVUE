import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import ToastService from "primevue/toastservice";
import Button from "primevue/button";
import Checkbox from "primevue/checkbox";
import DatePicker from "primevue/datepicker";
import Dialog from "primevue/dialog";
import InputNumber from "primevue/inputnumber";
import Password from "primevue/password";
import Select from "primevue/select";
import RadioButton from "primevue/radiobutton";
import ContactSelector from "@/components/contacts/ContactSelector.vue";
import type { AdditionalInterest } from "@/services/contactsApi";
import type { PolicyRewriteRevision, RewriteContractSnapshot } from "@/services/policyRewriteApi";
import type {
  RewriteDocumentContractType,
  RewriteDocumentInputField,
  RewriteDocumentTemplate,
  RewriteGeneratedDocument,
} from "@/services/policyRewriteDocumentsApi";
import RewriteGenerateDocumentDialog from "./RewriteGenerateDocumentDialog.vue";

const mocks = vi.hoisted(() => ({
  listTemplates: vi.fn(),
  generateFromRevision: vi.fn(),
  generateFromCancellation: vi.fn(),
  generateFromQuote: vi.fn(),
  getSourceAssets: vi.fn(),
  viewDocument: vi.fn(),
  viewNative: vi.fn(),
  getRevisions: vi.fn(),
  listCancellations: vi.fn(),
}));
vi.mock("@/services/policyRewriteDocumentsApi", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/services/policyRewriteDocumentsApi")>()),
  policyRewriteDocumentsApi: {
    listTemplates: mocks.listTemplates,
    generateFromRevision: mocks.generateFromRevision,
    generateFromCancellation: mocks.generateFromCancellation,
    generateFromQuote: mocks.generateFromQuote,
    getSourceAssets: mocks.getSourceAssets,
    viewDocument: mocks.viewDocument,
  },
}));
vi.mock("@/utils/native", () => ({ viewNative: mocks.viewNative }));
vi.mock("@/services/policyRewriteApi", () => ({
  policyRewriteApi: {
    getRevisions: mocks.getRevisions,
    listAutoCancellations: mocks.listCancellations,
  },
}));

const input = (overrides: Partial<RewriteDocumentInputField>): RewriteDocumentInputField => ({
  key: "value",
  label: "Value",
  type: "text",
  required: false,
  sensitive: false,
  entity_type: null,
  multiple: false,
  ...overrides,
});
const template = (overrides: Partial<RewriteDocumentTemplate>): RewriteDocumentTemplate => ({
  id: 1,
  name: "Template",
  description: null,
  purpose: "declarations",
  contract_type: null,
  line_of_business_id: null,
  line_of_business_name: null,
  document_category_id: 1,
  document_category_name: null,
  original_filename: "form.docx",
  file_type: "docx",
  field_mappings: {},
  input_fields: [],
  is_builtin: false,
  replaces_template_id: null,
  is_active: true,
  uploaded_by: null,
  created_at: null,
  updated_at: null,
  ...overrides,
});

const declarations = template({
  id: 1,
  name: "Declarations",
  description: "The policy declarations page.",
});
const preAuth = template({
  id: 2,
  name: "Pre-authorized debit",
  purpose: "insurer_form",
  input_fields: [
    input({ key: "institution", label: "Institution number", sensitive: true, required: true }),
    input({ key: "account", label: "Account number", sensitive: true, required: true }),
    input({ key: "start", label: "First debit", type: "date", required: true }),
    input({ key: "limit", label: "Maximum amount", type: "number" }),
    input({ key: "agree", label: "Customer signed", type: "checkbox", required: true }),
  ],
});
const certificate = template({
  id: 3,
  name: "Certificate of insurance",
  purpose: "certificate",
  input_fields: [
    input({
      key: "holder",
      label: "Certificate holder",
      type: "entity",
      entity_type: "additional_interest",
      required: true,
    }),
    input({
      key: "insured",
      label: "Additional insured",
      type: "entity",
      entity_type: "additional_interest",
    }),
    input({ key: "project", label: "Project" }),
  ],
});
const cancellationLetter = template({
  id: 4,
  name: "Cancellation letter",
  purpose: "cancellation_letter",
});
const changeLetter = template({ id: 5, name: "Change letter", purpose: "change_letter" });
const allTemplates = [declarations, preAuth, certificate, cancellationLetter, changeLetter];

const baseSnapshot = { quote_id: 9, policy_number: "POL-9" } as unknown as RewriteContractSnapshot;
const issueRevision: PolicyRewriteRevision = {
  id: 11,
  quote_version: 2,
  revision_type: "issue",
  change_id: null,
  change_status: null,
  created_at: "2026-01-01T10:00:00",
  created_by_user_id: 1,
  contract_snapshot: baseSnapshot,
};
const changeRevision: PolicyRewriteRevision = {
  id: 13,
  quote_version: 3,
  revision_type: "change_issue",
  change_id: 4,
  change_status: "issued",
  created_at: "2026-03-02T09:00:00",
  created_by_user_id: 1,
  contract_snapshot: baseSnapshot,
};
const reviewRevision: PolicyRewriteRevision = {
  ...issueRevision,
  id: 10,
  revision_type: "review",
  created_at: "2025-12-31T10:00:00",
};
const cancellation = {
  id: 7,
  cancellation_type: "ordinary",
  effective_at: "2026-05-01",
  bound_at: "2026-04-20",
  reason: null,
  restored_at: null,
  restoration_type: null,
  affected_change_ids: [],
  invalidated_draft_ids: [],
};
const generatedDocument = {
  id: 77,
  filename: "Declarations_POL-9_0123456789ab.pdf",
} as RewriteGeneratedDocument;

let wrapper: VueWrapper;
beforeEach(() => {
  vi.resetAllMocks();
  vi.stubGlobal("matchMedia", () => ({
    matches: false,
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  }));
  mocks.listTemplates.mockResolvedValue(allTemplates);
  mocks.viewDocument.mockResolvedValue(new Blob(["%PDF"], { type: "application/pdf" }));
  mocks.getRevisions.mockResolvedValue({
    quote_id: 9,
    version: 3,
    status: "issued",
    issued_at: "2026-01-01T10:00:00",
    transaction: null,
    revisions: [reviewRevision, issueRevision, changeRevision],
  });
  mocks.listCancellations.mockResolvedValue({ cancellations: [cancellation] });
  mocks.getSourceAssets.mockResolvedValue({
    assets: {
      vehicles: [{ key: "vehicle-8", label: "Vehicle 8 - Toyota Corolla" }],
      locations: [],
    },
  });
  mocks.generateFromQuote.mockResolvedValue({
    document: generatedDocument,
    download_url: "/documents/77/download",
  });
  mocks.generateFromRevision.mockResolvedValue({
    document: generatedDocument,
    download_url: "/documents/77/download",
  });
  mocks.generateFromCancellation.mockResolvedValue({
    document: generatedDocument,
    download_url: "/documents/77/download",
  });
});
afterEach(() => {
  wrapper?.unmount();
  vi.unstubAllGlobals();
});

async function open(
  props: {
    contractType?: RewriteDocumentContractType;
    formId?: number;
    formVersion?: number;
    previewOnSuccess?: boolean;
  } = {},
) {
  wrapper = mount(RewriteGenerateDocumentDialog, {
    props: {
      modelValue: true,
      customerCode: "123456",
      quoteId: 9,
      contractType: "auto",
      lineOfBusinessId: 2,
      ...props,
      "onUpdate:modelValue": (value: boolean) => wrapper.setProps({ modelValue: value }),
    },
    global: {
      plugins: [PrimeVue, ToastService],
      directives: { tooltip: () => {} },
      stubs: { teleport: true },
    },
  });
  await flushPromises();
}
const selectById = (id: string) => {
  const suffix = id.replace(/^rewrite-doc-/, "");
  return wrapper
    .findAllComponents(Select)
    .find((select) => select.props("inputId")?.endsWith(`-${suffix}`))!;
};
async function chooseTemplate(id: number) {
  selectById("rewrite-doc-template").vm.$emit("update:modelValue", id);
  await flushPromises();
}
const generateButton = () =>
  wrapper.findAllComponents(Button).find((button) => button.props("label") === "Generate")!;
async function generate() {
  await generateButton().trigger("click");
  await flushPromises();
}
const drafts = () => (wrapper.vm as unknown as { drafts: Record<string, unknown> }).drafts;
const storedText = (storage: Storage) =>
  Array.from({ length: storage.length }, (_, index) => {
    const key = storage.key(index) ?? "";
    return `${key}=${storage.getItem(key) ?? ""}`;
  }).join("\n");
const sourceKeys = (id = "rewrite-doc-source") =>
  (selectById(id).props("options") as { key: string }[]).map((option) => option.key);

async function fillPreAuth() {
  await wrapper.find('[id$="-input-institution"]').setValue("003");
  await wrapper.find('[id$="-input-account"]').setValue("1234567");
  wrapper.findComponent(DatePicker).vm.$emit("update:modelValue", new Date(2026, 6, 1, 23, 30));
  await flushPromises();
}

describe("generate document dialog", () => {
  it("requires a row-overflow acknowledgement and sends the source-bound confirmation token", async () => {
    mocks.listTemplates.mockResolvedValue([declarations]);
    mocks.generateFromRevision.mockRejectedValueOnce({
      isAxiosError: true,
      response: {
        status: 409,
        data: {
          error: "DOCUMENT_ROW_OVERFLOW",
          details: {
            rows: [{ source: "contract.rows", saved_rows: 5, pdf_slots: 3 }],
            confirmation_token: "a".repeat(64),
          },
        },
      },
    });
    await open();
    await generate();
    expect(wrapper.text()).toContain("5 saved; 3 available slots");
    expect(generateButton().attributes("disabled")).toBeDefined();
    wrapper.findComponent(Checkbox).vm.$emit("update:modelValue", true);
    await flushPromises();
    await generate();
    expect(mocks.generateFromRevision).toHaveBeenLastCalledWith("123456", 9, 13, {
      template_id: 1,
      inputs: {},
      overflow_confirmation: "a".repeat(64),
    });
  });

  it("retries opening a saved PDF without regenerating when preview fails", async () => {
    mocks.listTemplates.mockResolvedValue([declarations]);
    mocks.viewDocument.mockRejectedValueOnce(new Error("preview unavailable"));
    await open({ previewOnSuccess: true });
    await generate();
    expect(wrapper.text()).toContain("The document was saved");
    expect(mocks.generateFromRevision).toHaveBeenCalledTimes(1);
    const retry = wrapper
      .findAllComponents(Button)
      .find((button) => button.props("label") === "Open PDF")!;
    await retry.trigger("click");
    await flushPromises();
    expect(mocks.generateFromRevision).toHaveBeenCalledTimes(1);
    expect(mocks.viewNative).toHaveBeenCalledTimes(1);
    expect(wrapper.emitted("update:modelValue")).toEqual([[false]]);
  });

  it.each(["vehicle", "location"] as const)(
    "requires a selected %s and sends its stable key, never an index",
    async (selectionType) => {
      mocks.listTemplates.mockResolvedValue([{ ...declarations, selection_type: selectionType }]);
      mocks.getSourceAssets.mockResolvedValue({
        assets: {
          vehicles: [{ key: "asset-8", label: "Vehicle 8" }],
          locations: [{ key: "asset-8", label: "Location 8" }],
        },
      });
      await open({ contractType: selectionType === "vehicle" ? "auto" : "home" });
      expect(generateButton().attributes("disabled")).toBeDefined();
      expect(mocks.getSourceAssets).toHaveBeenLastCalledWith("123456", 9, { revision_id: 13 });
      selectById("rewrite-doc-asset").vm.$emit("update:modelValue", "asset-8");
      await flushPromises();
      await generate();
      expect(mocks.generateFromRevision).toHaveBeenCalledExactlyOnceWith("123456", 9, 13, {
        template_id: 1,
        inputs: {},
        selection_key: "asset-8",
      });
    },
  );

  it("generates from a saved unissued quote and explains that unsaved edits are not included", async () => {
    mocks.listTemplates.mockResolvedValue([declarations]);
    mocks.getRevisions.mockResolvedValue({
      quote_id: 9,
      version: 1,
      status: "quote",
      revisions: [],
    });
    mocks.listCancellations.mockResolvedValue({ cancellations: [] });
    await open();
    expect(selectById("rewrite-doc-source").props("modelValue")).toBe("quote");
    expect(wrapper.text()).toContain("Uses saved values only");
    await generate();
    expect(mocks.generateFromQuote).toHaveBeenCalledExactlyOnceWith("123456", 9, {
      template_id: 1,
      inputs: {},
    });
    expect(mocks.generateFromRevision).not.toHaveBeenCalled();
  });

  it("discards a late asset response after changing the saved source", async () => {
    mocks.listTemplates.mockResolvedValue([{ ...declarations, selection_type: "vehicle" }]);
    let finish!: (value: {
      assets: { vehicles: { key: string; label: string }[]; locations: never[] };
    }) => void;
    mocks.getSourceAssets.mockImplementationOnce(
      () =>
        new Promise((resolve) => {
          finish = resolve;
        }),
    );
    mocks.getSourceAssets.mockResolvedValueOnce({
      assets: { vehicles: [{ key: "first", label: "First" }], locations: [] },
    });
    await open();
    selectById("rewrite-doc-source").vm.$emit("update:modelValue", "revision:11");
    await flushPromises();
    finish({ assets: { vehicles: [{ key: "stale", label: "Stale" }], locations: [] } });
    await flushPromises();
    expect(selectById("rewrite-doc-asset").props("options")).toEqual([
      { key: "first", label: "First" },
    ]);
    expect(selectById("rewrite-doc-asset").props("modelValue")).toBeNull();
    expect(generateButton().attributes("disabled")).toBeDefined();
  });

  it("requests only the pinned builder form version and shared templates", async () => {
    await open({ contractType: "form", formId: 31, formVersion: 2 });
    expect(mocks.listTemplates).toHaveBeenCalledExactlyOnceWith({
      contract_type: "form",
      line_of_business_id: 2,
      form_id: 31,
      form_version: 2,
    });
  });

  it("loads this policy's templates and issued snapshots when opened", async () => {
    await open();

    expect(mocks.listTemplates).toHaveBeenCalledExactlyOnceWith({
      contract_type: "auto",
      line_of_business_id: 2,
    });
    expect(mocks.getRevisions).toHaveBeenCalledExactlyOnceWith("123456", 9);
    expect(mocks.listCancellations).toHaveBeenCalledExactlyOnceWith("123456", 9);
    expect(selectById("rewrite-doc-template").props("options")).toEqual([
      { label: "Declarations", items: [{ label: "Declarations", value: 1 }] },
      { label: "Change letter", items: [{ label: "Change letter", value: 5 }] },
      { label: "Cancellation letter", items: [{ label: "Cancellation letter", value: 4 }] },
      { label: "Certificate", items: [{ label: "Certificate of insurance", value: 3 }] },
      { label: "Insurer form", items: [{ label: "Pre-authorized debit", value: 2 }] },
    ]);
    expect(wrapper.findAllComponents(Select)).toHaveLength(1);
    expect(generateButton().attributes("disabled")).toBeDefined();
  });

  it("selects the only template automatically", async () => {
    mocks.listTemplates.mockResolvedValue([declarations]);
    await open();

    expect(selectById("rewrite-doc-template").props("modelValue")).toBe(1);
    expect(wrapper.text()).toContain("The policy declarations page.");
    expect(generateButton().attributes("disabled")).toBeUndefined();
  });

  it("uses grouped choice labels, validates the withdrawal day, and sends PDF choice values", async () => {
    mocks.listTemplates.mockResolvedValue([
      template({
        id: 8,
        name: "Scheduled payments",
        input_fields: [
          input({
            key: "product",
            label: "Product",
            type: "choice",
            required: true,
            section: "Policy details",
            options: [{ label: "Personal auto", value: "Auto" }],
          }),
          input({
            key: "transit",
            label: "Transit number",
            section: "Bank account",
            width: "third",
          }),
          input({
            key: "day",
            label: "Withdrawal day",
            type: "number",
            min: 1,
            max: 31,
            integer: true,
            section: "Bank account",
          }),
        ],
      }),
    ]);
    await open();
    expect(generateButton().attributes("disabled")).toBeDefined();
    expect(wrapper.findAll("fieldset legend").map((legend) => legend.text())).toEqual([
      "Policy details",
      "Bank account",
    ]);
    expect(wrapper.text()).toContain("Personal auto");
    wrapper.findComponent(RadioButton).vm.$emit("update:modelValue", "Auto");
    await wrapper.find('[id$="-input-transit"]').setValue("00123");
    wrapper.findComponent(InputNumber).vm.$emit("update:modelValue", 32);
    await flushPromises();
    expect(wrapper.text()).toContain("Withdrawal day: maximum 31.");
    expect(generateButton().attributes("disabled")).toBeDefined();
    wrapper.findComponent(InputNumber).vm.$emit("update:modelValue", 15);
    await flushPromises();
    await generate();
    expect(mocks.generateFromRevision).toHaveBeenCalledWith("123456", 9, 13, {
      template_id: 8,
      inputs: { product: "Auto", transit: "00123", day: 15 },
    });
  });

  it("bases a document on the newest snapshot still in effect and sends no inputs for a plain template", async () => {
    await open();
    await chooseTemplate(1);

    expect(sourceKeys()).toEqual(["revision:13", "revision:11", "quote"]);
    expect(selectById("rewrite-doc-source").props("modelValue")).toBe("revision:13");
    await generate();

    expect(mocks.generateFromRevision).toHaveBeenCalledExactlyOnceWith("123456", 9, 13, {
      template_id: 1,
      inputs: {},
    });
    expect(mocks.generateFromCancellation).not.toHaveBeenCalled();
    expect(wrapper.emitted("generated")).toEqual([[generatedDocument]]);
    expect(wrapper.emitted("update:modelValue")).toEqual([[false]]);
  });

  it("lets the user pick an earlier snapshot", async () => {
    await open();
    await chooseTemplate(1);
    selectById("rewrite-doc-source").vm.$emit("update:modelValue", "revision:11");
    await flushPromises();
    await generate();

    expect(mocks.generateFromRevision).toHaveBeenCalledExactlyOnceWith("123456", 9, 11, {
      template_id: 1,
      inputs: {},
    });
  });

  it("uses an active cancellation for a cancellation letter", async () => {
    await open();
    await chooseTemplate(4);

    expect(sourceKeys()).toEqual(["cancellation:7", "quote"]);
    await generate();

    expect(mocks.generateFromCancellation).toHaveBeenCalledExactlyOnceWith("123456", 9, 7, {
      template_id: 4,
      inputs: {},
    });
    expect(mocks.generateFromRevision).not.toHaveBeenCalled();
  });

  it("prefers an issued policy change for a change letter", async () => {
    await open();
    await chooseTemplate(5);

    expect(sourceKeys()).toEqual(["revision:13", "quote"]);
    await generate();

    expect(mocks.generateFromRevision).toHaveBeenCalledExactlyOnceWith("123456", 9, 13, {
      template_id: 5,
      inputs: {},
    });
  });

  it("offers saved details for signing even without a cancellation event", async () => {
    mocks.listCancellations.mockResolvedValue({ cancellations: [] });
    await open();
    await chooseTemplate(4);

    expect(wrapper.text()).toContain("Uses saved values only");
    expect(sourceKeys()).toEqual(["quote"]);
    expect(generateButton().attributes("disabled")).toBeUndefined();
  });

  it("keeps other documents available when cancellations cannot be loaded", async () => {
    mocks.listCancellations.mockRejectedValue(new Error("offline"));
    await open();
    await chooseTemplate(1);

    expect(generateButton().attributes("disabled")).toBeUndefined();
    await chooseTemplate(4);
    expect(wrapper.text()).toContain("Cancellation history could not be loaded");
    expect(sourceKeys()).toEqual(["quote"]);
    expect(generateButton().attributes("disabled")).toBeUndefined();
  });

  it("says so when the line has no templates", async () => {
    mocks.listTemplates.mockResolvedValue([]);
    await open();

    expect(wrapper.text()).toContain("No document templates are available");
    expect(wrapper.findAllComponents(Select)).toHaveLength(0);
    expect(generateButton().attributes("disabled")).toBeDefined();
  });

  it("reports when the templates cannot be loaded", async () => {
    mocks.listTemplates.mockRejectedValue({
      response: { data: { message: "Document templates are unavailable." } },
    });
    await open();

    expect(wrapper.text()).toContain("Document templates are unavailable.");
    expect(wrapper.findAllComponents(Select)).toHaveLength(0);
    expect(generateButton().attributes("disabled")).toBeDefined();
  });

  describe("one-off inputs", () => {
    it("asks for each declared input and masks sensitive text", async () => {
      await open();
      await chooseTemplate(2);

      const account = wrapper.find('[id$="-input-account"]');
      expect(account.attributes("type")).toBe("password");
      expect(account.attributes("autocomplete")).toBe("new-password");
      expect(wrapper.findAllComponents(Password)).toHaveLength(2);
      expect(wrapper.findAllComponents(DatePicker)).toHaveLength(1);
      expect(wrapper.findAllComponents(InputNumber)).toHaveLength(1);
      expect(wrapper.findAllComponents(Checkbox)).toHaveLength(1);
      expect(wrapper.text()).toContain("Institution number");
      expect(wrapper.text()).toContain("used only to fill this document and are not saved");
    });

    it("does not mask text that is not sensitive", async () => {
      await open();
      await chooseTemplate(3);

      expect(wrapper.find('[id$="-input-project"]').attributes("type")).not.toBe("password");
      expect(wrapper.findAllComponents(Password)).toHaveLength(0);
    });

    it("cannot be generated until every required input is filled", async () => {
      await open();
      await chooseTemplate(2);

      expect(generateButton().attributes("disabled")).toBeDefined();
      expect(wrapper.text()).toContain("Required: Institution number, Account number, First debit");

      await fillPreAuth();

      expect(generateButton().attributes("disabled")).toBeUndefined();
      expect(wrapper.text()).not.toContain("Required:");
    });

    it("sends only the declared inputs in the form the server validates", async () => {
      await open();
      await chooseTemplate(2);
      await fillPreAuth();
      wrapper.findComponent(InputNumber).vm.$emit("update:modelValue", 1500.5);
      wrapper.findComponent(Checkbox).vm.$emit("update:modelValue", true);
      await flushPromises();
      await generate();

      expect(mocks.generateFromRevision).toHaveBeenCalledExactlyOnceWith("123456", 9, 13, {
        template_id: 2,
        inputs: {
          institution: "003",
          account: "1234567",
          start: "2026-07-01",
          limit: 1500.5,
          agree: true,
        },
      });
    });

    it("shows each contact's full saved address while submitting only contact IDs", async () => {
      await open();
      await chooseTemplate(3);
      const [holder, insured] = wrapper.findAllComponents(ContactSelector);

      expect(generateButton().attributes("disabled")).toBeDefined();
      expect(wrapper.text()).toContain("Required: Certificate holder");
      const holderContact: AdditionalInterest = {
        id: 42,
        name: "Example Certificate Holder Inc.",
        address1: "12 Example Street",
        address2: "Suite 203",
        city: "Ottawa",
        province: "ON",
        postal_code: "K1A 0B1",
        created_at: null,
      };
      holder!.vm.$emit("update:modelValue", holderContact);
      insured!.vm.$emit("update:modelValue", {
        ...holderContact,
        id: 43,
        name: "Example Additional Insured Ltd.",
        address1: null,
        address2: null,
        city: null,
        province: null,
        postal_code: null,
      });
      await flushPromises();
      expect(generateButton().attributes("disabled")).toBeUndefined();
      expect(
        holder!
          .get("[aria-live='polite']")
          .findAll("p")
          .map((line) => line.text()),
      ).toEqual([
        "Example Certificate Holder Inc.",
        "12 Example Street",
        "Suite 203",
        "Ottawa, ON K1A 0B1",
      ]);
      expect(insured!.get("[aria-live='polite']").text()).toContain("No address on file");
      insured!.vm.$emit("update:modelValue", null);
      await flushPromises();
      expect(insured!.find("[aria-live='polite']").exists()).toBe(false);
      insured!.vm.$emit("update:modelValue", {
        ...holderContact,
        id: 43,
        name: "Example Additional Insured Ltd.",
        address1: "55 Other Road",
        address2: null,
      });
      await flushPromises();
      expect(
        insured!
          .get("[aria-live='polite']")
          .findAll("p")
          .map((line) => line.text()),
      ).toEqual(["Example Additional Insured Ltd.", "55 Other Road", "Ottawa, ON K1A 0B1"]);
      await generate();

      expect(mocks.generateFromRevision).toHaveBeenCalledExactlyOnceWith("123456", 9, 13, {
        template_id: 3,
        inputs: { holder: 42, insured: 43, project: null },
      });
    });

    it("does not carry one template's typed values into another", async () => {
      await open();
      await chooseTemplate(2);
      await fillPreAuth();
      expect(Object.keys(drafts())).toContain("account");

      await chooseTemplate(3);
      expect(Object.keys(drafts())).toEqual(["holder", "insured", "project"]);

      await chooseTemplate(2);
      expect(wrapper.find<HTMLInputElement>('[id$="-input-account"]').element.value).toBe("");
    });
  });

  describe("typed values are never kept", () => {
    it("forgets them after a successful generation", async () => {
      await open();
      await chooseTemplate(2);
      await fillPreAuth();
      await generate();

      expect(wrapper.emitted("generated")).toHaveLength(1);
      expect(drafts()).toEqual({});

      await wrapper.setProps({ modelValue: true });
      await flushPromises();
      await chooseTemplate(2);
      expect(wrapper.find<HTMLInputElement>('[id$="-input-account"]').element.value).toBe("");
      expect(wrapper.find<HTMLInputElement>('[id$="-input-institution"]').element.value).toBe(
        "",
      );
    });

    it("drops them as soon as the dialog is closed without generating", async () => {
      await open();
      await chooseTemplate(2);
      await fillPreAuth();
      expect(drafts()).toMatchObject({ account: "1234567" });

      await wrapper.setProps({ modelValue: false });
      await flushPromises();

      expect(drafts()).toEqual({});
    });

    it("keeps them while the user fixes a failed generation, and shows the server's reason", async () => {
      mocks.generateFromRevision.mockRejectedValue({
        response: { status: 422, data: { message: "Invalid inputs: Account number." } },
      });
      await open();
      await chooseTemplate(2);
      await fillPreAuth();
      await generate();

      expect(wrapper.text()).toContain("Invalid inputs: Account number.");
      expect(wrapper.emitted("generated")).toBeUndefined();
      expect(wrapper.emitted("update:modelValue")).toBeUndefined();
      expect(wrapper.find<HTMLInputElement>('[id$="-input-account"]').element.value).toBe(
        "1234567",
      );
      expect(generateButton().attributes("disabled")).toBeUndefined();
    });

    it("never writes them to the page, storage or the console", async () => {
      const logged = vi.spyOn(console, "error").mockImplementation(() => undefined);
      mocks.generateFromRevision.mockRejectedValue(new Error("Request failed"));
      await open();
      await chooseTemplate(2);
      await fillPreAuth();
      await generate();

      const everything = [
        wrapper.text(),
        storedText(localStorage),
        storedText(sessionStorage),
        JSON.stringify(logged.mock.calls),
      ].join("\n");
      expect(everything).not.toContain("1234567");
      logged.mockRestore();
    });
  });

  it("cannot be closed while a document is being generated", async () => {
    let release!: (value: unknown) => void;
    mocks.generateFromRevision.mockReturnValue(
      new Promise((resolve) => {
        release = resolve;
      }),
    );
    await open();
    await chooseTemplate(1);
    await generateButton().trigger("click");

    wrapper.findComponent(Dialog).vm.$emit("update:visible", false);
    await flushPromises();
    expect(wrapper.emitted("update:modelValue")).toBeUndefined();
    expect(mocks.generateFromRevision).toHaveBeenCalledTimes(1);
    await generateButton().trigger("click");
    expect(mocks.generateFromRevision).toHaveBeenCalledTimes(1);

    release({ document: generatedDocument, download_url: "/documents/77/download" });
    await flushPromises();
    expect(wrapper.emitted("update:modelValue")).toEqual([[false]]);
  });

  it("closes with Cancel without generating", async () => {
    await open();
    await wrapper
      .findAllComponents(Button)
      .find((button) => button.props("label") === "Cancel")!
      .trigger("click");

    expect(wrapper.emitted("update:modelValue")).toEqual([[false]]);
    expect(mocks.generateFromRevision).not.toHaveBeenCalled();
  });
});
