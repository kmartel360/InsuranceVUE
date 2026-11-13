import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Button from "primevue/button";
import Select from "primevue/select";
import Tab from "primevue/tab";
import Tabs from "primevue/tabs";
import Tag from "primevue/tag";
import type { DocumentCategory } from "@/services/documentCategoriesApi";
import type { LineOfBusiness } from "@/services/organizationsApi";
import type {
  RewriteDocumentCatalogueField,
  RewriteDocumentFieldCatalogue,
  RewriteDocumentFieldCatalogueQuery,
  RewriteDocumentInputField,
  RewriteDocumentTemplateDetail,
} from "@/services/policyRewriteDocumentsApi";
import type { MappingRow } from "../services/documentTemplateEditor";
import RewriteTemplateInputFieldsEditor from "../components/RewriteTemplateInputFieldsEditor.vue";
import RewriteTemplateMappingEditor from "../components/RewriteTemplateMappingEditor.vue";
import PolicyRewriteDocumentTemplatePage from "./PolicyRewriteDocumentTemplatePage.vue";

const mocks = vi.hoisted(() => ({
  getTemplate: vi.fn(),
  updateTemplate: vi.fn(),
  getFieldCatalogue: vi.fn(),
  downloadTemplateFile: vi.fn(),
  getAllCategories: vi.fn(),
  listLines: vi.fn(),
  listForms: vi.fn(),
  downloadNative: vi.fn(),
  toast: vi.fn(),
  push: vi.fn(),
  setTitle: vi.fn(),
}));

vi.mock("@/services/policyRewriteDocumentsApi", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/services/policyRewriteDocumentsApi")>()),
  policyRewriteDocumentsApi: {
    getTemplate: mocks.getTemplate,
    updateTemplate: mocks.updateTemplate,
    getFieldCatalogue: mocks.getFieldCatalogue,
    downloadTemplateFile: mocks.downloadTemplateFile,
  },
}));
vi.mock("@/services/documentCategoriesApi", () => ({
  getAllCategories: mocks.getAllCategories,
}));
vi.mock("@/services/organizationsApi", () => ({ lobApi: { list: mocks.listLines } }));
vi.mock("@/modules/coverage-builder-rewrite/services/formsApi", () => ({
  formsApi: { list: mocks.listForms },
}));
vi.mock("@/utils/native", () => ({ downloadNative: mocks.downloadNative }));
vi.mock("primevue/usetoast", () => ({ useToast: () => ({ add: mocks.toast }) }));
vi.mock("@/stores/tabs", () => ({ useTabStore: () => ({ setTitle: mocks.setTitle }) }));
vi.mock("vue-router", () => ({
  useRouter: () => ({
    push: mocks.push,
    currentRoute: { value: { fullPath: "/admin/policy-rewrite/document-templates/7" } },
  }),
}));

const PAGE_PATH = "/admin/policy-rewrite/document-templates/7";

const category = (
  id: number,
  name: string,
  type: DocumentCategory["category_type"],
  active = true,
): DocumentCategory => ({
  id,
  name,
  description: null,
  category_type: type,
  requires_policy: false,
  sort_order: id,
  is_active: active,
  document_count: 0,
  created_at: null,
  updated_at: null,
});
const categories = [
  category(1, "Policy documents", "client_document"),
  category(2, "Tax receipts", "tax_document"),
  category(3, "Archived forms", "client_document", false),
  category(4, "Client letters", "client_document"),
];

const line = (
  id: number,
  name: string,
  coverageType: string | null,
  templateId: number | null = null,
) =>
  ({
    id,
    name,
    commission_rate: null,
    raw_lobs: null,
    is_active: true,
    business_segment: null,
    coverage_type: coverageType,
    coverage_template_id: templateId,
  }) as LineOfBusiness;
const lines = [
  line(3, "Personal Auto", "auto"),
  line(4, "Homeowners", "home"),
  line(5, "Cargo", null, 9),
  line(6, "Marine", null),
];

const field = (
  path: string,
  label: string,
  type: RewriteDocumentCatalogueField["type"] = "string",
): RewriteDocumentCatalogueField => ({ path, label, type, scope: "policy" });
const commonFields = [
  field("policy.policy_number", "Policy Number"),
  field("policy.effective_date", "Effective Date", "date"),
];
const autoFields = [...commonFields, field("contract.drivers[].first_name", "First Name")];
const homeFields = [...commonFields, field("contract.properties[].year_built", "Year Built")];

function catalogueFor(
  params: RewriteDocumentFieldCatalogueQuery = {},
): Promise<RewriteDocumentFieldCatalogue> {
  const auto = params.contract_type === "auto" || params.line_of_business_id === 3;
  const home = params.contract_type === "home" || params.line_of_business_id === 4;
  return Promise.resolve({
    contract_type: auto ? "auto" : home ? "home" : null,
    line_of_business_id: params.line_of_business_id ?? null,
    fields: auto ? autoFields : home ? homeFields : commonFields,
  });
}

const bankInput: RewriteDocumentInputField = {
  key: "bank",
  label: "Bank",
  type: "text",
  required: false,
  sensitive: false,
  entity_type: null,
  multiple: false,
};

const template = (
  overrides: Partial<RewriteDocumentTemplateDetail> = {},
): RewriteDocumentTemplateDetail => ({
  id: 7,
  name: "Policy declarations",
  description: "Declarations page for auto policies.",
  purpose: "declarations",
  contract_type: "auto",
  line_of_business_id: null,
  line_of_business_name: null,
  document_category_id: 1,
  document_category_name: "Policy documents",
  original_filename: "declarations.docx",
  file_type: "docx",
  field_mappings: { PolicyNo: "policy.policy_number" },
  input_fields: [],
  is_builtin: false,
  replaces_template_id: null,
  is_active: true,
  uploaded_by: "admin",
  created_at: "2026-01-01T10:00:00",
  updated_at: null,
  template_fields: ["PolicyNo", "FirstDriver"],
  ...overrides,
});
// The update endpoint returns the template without its file fields.
const serialized = (overrides: Partial<RewriteDocumentTemplateDetail> = {}) => {
  const saved: Partial<RewriteDocumentTemplateDetail> = template(overrides);
  delete saved.template_fields;
  return saved;
};

function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason: unknown) => void;
  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

let wrapper: VueWrapper;
beforeEach(() => {
  vi.resetAllMocks();
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  );
  vi.stubGlobal("matchMedia", () => ({
    matches: false,
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  }));
  mocks.getTemplate.mockResolvedValue(template());
  mocks.getAllCategories.mockResolvedValue(categories);
  mocks.listLines.mockResolvedValue(lines);
  mocks.listForms.mockResolvedValue([]);
  mocks.getFieldCatalogue.mockImplementation(catalogueFor);
  mocks.updateTemplate.mockImplementation((_id: number, update: object) =>
    Promise.resolve(serialized(update)),
  );
});
afterEach(() => {
  wrapper?.unmount();
  vi.unstubAllGlobals();
});

async function open(props: { templateId?: string; tab?: string } = {}) {
  wrapper = mount(PolicyRewriteDocumentTemplatePage, {
    props: { templateId: "7", ...props },
    global: { plugins: [PrimeVue], directives: { tooltip: {} } },
  });
  await flushPromises();
}

const buttonByLabel = (label: string) =>
  wrapper.findAllComponents(Button).find((button) => button.props("label") === label)!;
const selectById = (id: string) =>
  wrapper.findAllComponents(Select).find((select) => select.props("inputId") === id)!;
const mappingEditor = () => wrapper.findComponent(RewriteTemplateMappingEditor);
const inputsEditor = () => wrapper.findComponent(RewriteTemplateInputFieldsEditor);
// The lint pass cannot see the props of .vue imports, so read them as a plain record.
const mappingProps = () => mappingEditor().props() as unknown as Record<string, unknown>;
const inputsProps = () => inputsEditor().props() as unknown as Record<string, unknown>;
const saveButton = () => buttonByLabel("Save changes");
const isDisabled = (button: ReturnType<typeof buttonByLabel>) =>
  button.attributes("disabled") !== undefined;
const inputValue = (selector: string) =>
  (wrapper.find(selector).element as HTMLInputElement | HTMLTextAreaElement).value;
const tagValues = () => wrapper.findAllComponents(Tag).map((tag) => tag.props("value"));
const activeTab = () => wrapper.findComponent(Tabs).props("value");

async function setName(value: string) {
  await wrapper.find("#rewrite-template-name").setValue(value);
}
async function chooseScope(value: string) {
  selectById("rewrite-template-scope").vm.$emit("update:modelValue", value);
  await flushPromises();
}
async function editRows(edit: (rows: MappingRow[]) => MappingRow[]) {
  mappingEditor().vm.$emit("update:rows", edit(mappingProps().rows as MappingRow[]));
  await flushPromises();
}
async function editInputs(fields: RewriteDocumentInputField[]) {
  inputsEditor().vm.$emit("update:modelValue", fields);
  await flushPromises();
}
async function save() {
  await saveButton().trigger("click");
  await flushPromises();
}
const mapDriver = (items: (number | null)[]) => (rows: MappingRow[]) =>
  rows.map((row) =>
    row.target === "FirstDriver" ? { ...row, source: "contract.drivers[].first_name", items } : row,
  );

describe("loading the template", () => {
  it("shows the template once it has loaded", async () => {
    await open();

    expect(mocks.getTemplate).toHaveBeenCalledExactlyOnceWith(7);
    expect(wrapper.find("h2").text()).toBe("Policy declarations");
    expect(wrapper.text()).toContain("Declarations · Word document · declarations.docx");
    expect(tagValues()).toEqual(["Active"]);
  });

  it("shows a loading state while the template loads", async () => {
    mocks.getTemplate.mockReturnValue(new Promise(() => {}));
    await open();

    expect(wrapper.find('[role="status"]').exists()).toBe(true);
    expect(wrapper.find("h2").exists()).toBe(false);
  });

  it("reports an invalid link without asking the server", async () => {
    await open({ templateId: "abc" });

    expect(wrapper.text()).toContain("This template link is invalid.");
    expect(mocks.getTemplate).not.toHaveBeenCalled();
  });

  it("says why the template could not load, and retries", async () => {
    mocks.getTemplate.mockRejectedValueOnce({
      response: { data: { message: "Document template not found." } },
    });
    await open();

    expect(wrapper.text()).toContain("Document template not found.");
    expect(wrapper.find("h2").exists()).toBe(false);

    await buttonByLabel("Retry").trigger("click");
    await flushPromises();

    expect(wrapper.find("h2").text()).toBe("Policy declarations");
    expect(wrapper.text()).not.toContain("Document template not found.");
  });

  it("returns to the template list", async () => {
    await open();
    await wrapper.find('[aria-label="Back to document templates"]').trigger("click");

    expect(mocks.push).toHaveBeenCalledExactlyOnceWith("/admin/policy-rewrite/document-templates");
  });

  it("titles the app tab after the template", async () => {
    await open();

    expect(mocks.setTitle).toHaveBeenCalledExactlyOnceWith(
      PAGE_PATH,
      "Policy declarations · Template",
    );
  });

  it("flags a built-in and an inactive template", async () => {
    mocks.getTemplate.mockResolvedValue(template({ is_builtin: true, is_active: false }));
    await open();

    expect(tagValues()).toEqual(["Built-in", "Inactive"]);
  });

  it("still opens when the category and line lists cannot load", async () => {
    mocks.getAllCategories.mockRejectedValue(new Error("offline"));
    mocks.listLines.mockRejectedValue(new Error("offline"));
    await open();

    expect(wrapper.find("h2").text()).toBe("Policy declarations");
    expect(selectById("rewrite-template-category").props("options")).toEqual([
      { id: 1, name: "Policy documents" },
    ]);
  });
});

describe("tabs", () => {
  it("opens on settings", async () => {
    await open();

    expect(activeTab()).toBe("settings");
  });

  it("opens on the requested tab", async () => {
    await open({ tab: "mappings" });

    expect(activeTab()).toBe("mappings");
  });

  it("ignores a tab that does not exist", async () => {
    await open({ tab: "elsewhere" });

    expect(activeTab()).toBe("settings");
  });

  it("counts the variables to map and the one-off inputs", async () => {
    mocks.getTemplate.mockResolvedValue(
      template({ input_fields: [bankInput], field_mappings: { PolicyNo: "policy.policy_number" } }),
    );
    await open();

    const labels = wrapper.findAllComponents(Tab).map((tab) => tab.text());
    expect(labels).toEqual(["Settings", "Field mappings (2)", "One-off inputs (1)"]);
  });
});

describe("settings", () => {
  it("fills the form from the template", async () => {
    await open();

    expect(inputValue("#rewrite-template-name")).toBe("Policy declarations");
    expect(inputValue("#rewrite-template-description")).toBe(
      "Declarations page for auto policies.",
    );
    expect(selectById("rewrite-template-purpose").props("modelValue")).toBe("declarations");
    expect(selectById("rewrite-template-scope").props("modelValue")).toBe("type:auto");
    expect(selectById("rewrite-template-category").props("modelValue")).toBe(1);
  });

  it("shows a scope named by a line as that line", async () => {
    mocks.getTemplate.mockResolvedValue(
      template({
        contract_type: "auto",
        line_of_business_id: 3,
        line_of_business_name: "Personal Auto",
      }),
    );
    await open();

    expect(selectById("rewrite-template-scope").props("modelValue")).toBe("type:auto:line:3");
  });

  it("offers only active client-document categories, keeping the template's own", async () => {
    mocks.getTemplate.mockResolvedValue(
      template({ document_category_id: 3, document_category_name: "Archived forms" }),
    );
    await open();

    expect(selectById("rewrite-template-category").props("options")).toEqual([
      { id: 1, name: "Policy documents" },
      { id: 4, name: "Client letters" },
      { id: 3, name: "Archived forms" },
    ]);
  });

  it("offers the lines the rewrite supports, keeping the template's own", async () => {
    mocks.getTemplate.mockResolvedValue(
      template({ line_of_business_id: 8, line_of_business_name: "Retired line" }),
    );
    await open();

    const groups = selectById("rewrite-template-scope").props("options") as {
      label: string;
      items: { label: string; value: string }[];
    }[];
    expect(groups.map((group) => group.label)).toEqual([
      "Shared",
      "Prebuilt sources",
      "Forms · published versions",
      "Legacy source",
      "Line of business",
      "Saved source",
    ]);
    expect(groups[4]!.items).toEqual([
      { label: "Legacy coverage-template lines · Cargo", value: "type:template:line:5" },
      { label: "Home (prebuilt) · Homeowners", value: "type:home:line:4" },
      { label: "Auto (prebuilt) · Personal Auto", value: "type:auto:line:3" },
    ]);
    expect(groups[5]!.items).toEqual([
      { label: "Auto (prebuilt) · Retired line", value: "type:auto:line:8" },
    ]);
  });

  it("explains the file and offers the original for download", async () => {
    mocks.getTemplate.mockResolvedValue(
      template({ original_filename: "debit.pdf", file_type: "pdf_form" }),
    );
    await open();

    expect(wrapper.text()).toContain("debit.pdf");
    expect(wrapper.text()).toContain("Fillable PDF");
    expect(wrapper.text()).toContain("The file cannot be replaced");
    expect(buttonByLabel("Download source")).toBeDefined();
  });

  it("locks purpose and scope on a branded replacement", async () => {
    mocks.getTemplate.mockResolvedValue(template({ replaces_template_id: 2 }));
    await open();

    expect(selectById("rewrite-template-purpose").props("disabled")).toBe(true);
    expect(selectById("rewrite-template-scope").props("disabled")).toBe(true);
    expect(selectById("rewrite-template-category").props("disabled")).toBeFalsy();
    expect(wrapper.text()).toContain("Replaces a built-in template");
  });

  it("leaves purpose and scope editable on other templates", async () => {
    await open();

    expect(selectById("rewrite-template-purpose").props("disabled")).toBeFalsy();
    expect(selectById("rewrite-template-scope").props("disabled")).toBeFalsy();
    expect(wrapper.text()).not.toContain("Replaces a built-in template");
  });
});

describe("the field catalogue", () => {
  it("saves Print for separately from source and resets incompatible choices", async () => {
    await open();
    selectById("rewrite-template-print-for").vm.$emit("update:modelValue", "vehicle");
    await flushPromises();
    expect(mocks.getFieldCatalogue).toHaveBeenLastCalledWith({
      contract_type: "auto",
      selection_type: "vehicle",
    });
    await save();
    expect(mocks.updateTemplate).toHaveBeenCalledWith(7, { selection_type: "vehicle" });
    await chooseScope("type:home");
    expect(selectById("rewrite-template-print-for").props("modelValue")).toBe("policy");
  });

  it("loads the pinned form catalogue and clears its pin when switching to prebuilt Commercial", async () => {
    mocks.getTemplate.mockResolvedValue(
      template({
        contract_type: "form",
        form_id: 31,
        form_version: 2,
        form_name: "Application",
      }),
    );
    await open();
    expect(mocks.getFieldCatalogue).toHaveBeenLastCalledWith({
      contract_type: "form",
      form_id: 31,
      form_version: 2,
    });
    await chooseScope("type:commercial");
    expect(mocks.getFieldCatalogue).toHaveBeenLastCalledWith({ contract_type: "commercial" });
    await save();
    expect(mocks.updateTemplate).toHaveBeenCalledWith(7, {
      contract_type: "commercial",
      line_of_business_id: null,
      form_id: null,
      form_version: null,
    });
  });

  it.each([
    [
      "a line",
      { contract_type: "auto", line_of_business_id: 3 },
      { contract_type: "auto", line_of_business_id: 3 },
    ],
    [
      "a contract type",
      { contract_type: "home", line_of_business_id: null },
      { contract_type: "home" },
    ],
    ["every policy", { contract_type: null, line_of_business_id: null }, {}],
  ] as const)("is requested for %s", async (_name, scope, expected) => {
    mocks.getTemplate.mockResolvedValue(template({ ...scope, line_of_business_name: null }));
    await open();

    expect(mocks.getFieldCatalogue).toHaveBeenCalledExactlyOnceWith(expected);
  });

  it("feeds the mapping editor a row per variable and the catalogue for the scope", async () => {
    await open();

    const editor = mappingProps();
    expect(editor.fileType).toBe("docx");
    expect(editor.purpose).toBe("declarations");
    expect(editor.catalogue).toEqual(autoFields);
    expect(editor.loading).toBe(false);
    expect(editor.error).toBeNull();
    expect(editor.rows).toEqual([
      { target: "PolicyNo", source: "policy.policy_number", items: [], unused: false },
      { target: "FirstDriver", source: null, items: [], unused: false },
    ]);
  });

  it("hands the editor the purpose and inputs being edited, before they are saved", async () => {
    await open();
    selectById("rewrite-template-purpose").vm.$emit("update:modelValue", "change_letter");
    await editInputs([bankInput]);

    expect(mappingProps().purpose).toBe("change_letter");
    expect(mappingProps().inputFields).toEqual([bankInput]);
  });

  it("is reloaded for a newly chosen scope, with the editor loading meanwhile", async () => {
    await open();
    const pending = deferred<RewriteDocumentFieldCatalogue>();
    mocks.getFieldCatalogue.mockReturnValueOnce(pending.promise);
    await chooseScope("type:home");

    expect(mocks.getFieldCatalogue).toHaveBeenLastCalledWith({ contract_type: "home" });
    expect(mappingProps().loading).toBe(true);
    expect(isDisabled(saveButton())).toBe(true);

    pending.resolve({ contract_type: "home", line_of_business_id: null, fields: homeFields });
    await flushPromises();

    expect(mappingProps().loading).toBe(false);
    expect(mappingProps().catalogue).toEqual(homeFields);
    expect(isDisabled(saveButton())).toBe(false);
  });

  it("keeps the newest catalogue when an older request answers last", async () => {
    await open();
    const older = deferred<RewriteDocumentFieldCatalogue>();
    const newer = deferred<RewriteDocumentFieldCatalogue>();
    mocks.getFieldCatalogue.mockReturnValueOnce(older.promise).mockReturnValueOnce(newer.promise);
    await chooseScope("type:home");
    await chooseScope("all");

    newer.resolve({ contract_type: null, line_of_business_id: null, fields: commonFields });
    await flushPromises();
    older.resolve({ contract_type: "home", line_of_business_id: null, fields: homeFields });
    await flushPromises();

    expect(mappingProps().catalogue).toEqual(commonFields);
    expect(mappingProps().loading).toBe(false);
  });

  it("flags mappings a new scope cannot supply and blocks saving until they are fixed", async () => {
    mocks.getTemplate.mockResolvedValue(
      template({
        field_mappings: {
          PolicyNo: "policy.policy_number",
          FirstDriver: "contract.drivers[0].first_name",
        },
      }),
    );
    await open();
    expect(wrapper.text()).not.toContain("need attention");

    await chooseScope("type:home");

    expect(wrapper.text()).toContain("1 field mapping needs attention.");
    expect(isDisabled(saveButton())).toBe(true);

    await editRows((rows) =>
      rows.map((row) => ({
        ...row,
        source: row.target === "FirstDriver" ? null : row.source,
        items: row.target === "FirstDriver" ? [] : row.items,
      })),
    );

    expect(wrapper.text()).not.toContain("need attention");
    expect(isDisabled(saveButton())).toBe(false);
  });

  it("explains a failed load, retries, and saves other changes without touching mappings", async () => {
    mocks.getFieldCatalogue.mockRejectedValueOnce({
      response: { data: { message: "The fields could not be built." } },
    });
    await open();

    expect(mappingProps().error).toBe("The fields could not be built.");
    expect(mappingProps().catalogue).toEqual([]);

    await setName("Renamed");
    await save();
    expect(mocks.updateTemplate).toHaveBeenCalledExactlyOnceWith(7, { name: "Renamed" });

    await buttonByLabel("Try again").trigger("click");
    await flushPromises();

    expect(mappingProps().error).toBeNull();
    expect(mappingProps().catalogue).toEqual(autoFields);
    expect(
      wrapper.findAllComponents(Button).some((button) => button.props("label") === "Try again"),
    ).toBe(false);
  });

  it("will not save a scope change whose fields could not be checked", async () => {
    await open();
    mocks.getFieldCatalogue.mockRejectedValueOnce(new Error("offline"));
    await chooseScope("type:home");

    expect(isDisabled(saveButton())).toBe(true);
    expect(wrapper.text()).toContain("The fields for this scope could not be loaded.");

    await buttonByLabel("Try again").trigger("click");
    await flushPromises();

    expect(wrapper.text()).not.toContain("The fields for this scope could not be loaded.");
    expect(isDisabled(saveButton())).toBe(false);
  });

  it("will not save mapping edits it could not check, then saves them once it can", async () => {
    await open();
    await editRows(mapDriver([2]));
    mocks.getFieldCatalogue
      .mockRejectedValueOnce(new Error("offline"))
      .mockRejectedValueOnce(new Error("offline"));
    await chooseScope("type:home");
    await chooseScope("type:auto");
    await setName("Renamed");

    expect(wrapper.text()).toContain(
      "Field mapping changes cannot be saved until the field list loads.",
    );
    expect(isDisabled(saveButton())).toBe(true);
    expect(wrapper.text()).toContain("Unsaved changes");

    await buttonByLabel("Try again").trigger("click");
    await flushPromises();
    await save();

    expect(mocks.updateTemplate).toHaveBeenCalledExactlyOnceWith(7, {
      name: "Renamed",
      field_mappings: {
        PolicyNo: "policy.policy_number",
        FirstDriver: "contract.drivers[1].first_name",
      },
    });
  });

  it("lets mapping edits it could not check be discarded", async () => {
    await open();
    await editRows(mapDriver([2]));
    mocks.getFieldCatalogue
      .mockRejectedValueOnce(new Error("offline"))
      .mockRejectedValueOnce(new Error("offline"));
    await chooseScope("type:home");
    await chooseScope("type:auto");

    expect(isDisabled(buttonByLabel("Discard changes"))).toBe(false);
    await buttonByLabel("Discard changes").trigger("click");
    await flushPromises();

    expect(mappingProps().rows).toEqual([
      { target: "PolicyNo", source: "policy.policy_number", items: [], unused: false },
      { target: "FirstDriver", source: null, items: [], unused: false },
    ]);
    expect(wrapper.text()).not.toContain("Field mapping changes cannot be saved");
  });
});

describe("saving", () => {
  it("is not offered until something changes", async () => {
    await open();

    expect(isDisabled(saveButton())).toBe(true);
    expect(isDisabled(buttonByLabel("Discard changes"))).toBe(true);
    expect(wrapper.text()).not.toContain("Unsaved changes");

    await setName("Renamed");

    expect(isDisabled(saveButton())).toBe(false);
    expect(isDisabled(buttonByLabel("Discard changes"))).toBe(false);
    expect(wrapper.text()).toContain("Unsaved changes");
  });

  it("sends only what changed, trimmed", async () => {
    await open();
    await setName("  Renamed  ");
    await save();

    expect(mocks.updateTemplate).toHaveBeenCalledExactlyOnceWith(7, { name: "Renamed" });
  });

  it("clears the description with null", async () => {
    await open();
    await wrapper.find("#rewrite-template-description").setValue("   ");
    await save();

    expect(mocks.updateTemplate).toHaveBeenCalledExactlyOnceWith(7, { description: null });
  });

  it("does not count an empty description as a change", async () => {
    mocks.getTemplate.mockResolvedValue(template({ description: null }));
    await open();

    expect(isDisabled(saveButton())).toBe(true);
  });

  it("sends a changed purpose and category", async () => {
    await open();
    selectById("rewrite-template-purpose").vm.$emit("update:modelValue", "certificate");
    selectById("rewrite-template-category").vm.$emit("update:modelValue", 4);
    await flushPromises();
    await save();

    expect(mocks.updateTemplate).toHaveBeenCalledExactlyOnceWith(7, {
      purpose: "certificate",
      document_category_id: 4,
    });
  });

  it("leaves the scope out unless it was changed, even when both columns are stored", async () => {
    mocks.getTemplate.mockResolvedValue(
      template({
        contract_type: "auto",
        line_of_business_id: 3,
        line_of_business_name: "Personal Auto",
      }),
    );
    await open();
    await setName("Renamed");
    await save();

    expect(mocks.updateTemplate).toHaveBeenCalledExactlyOnceWith(7, { name: "Renamed" });
  });

  it.each([
    ["a line", "line:4", { contract_type: null, line_of_business_id: 4 }],
    ["a contract type", "type:home", { contract_type: "home", line_of_business_id: null }],
    ["every policy", "all", { contract_type: null, line_of_business_id: null }],
  ])("sends %s as the new scope", async (_name, choice, expected) => {
    await open();
    await chooseScope(choice);
    await save();

    expect(mocks.updateTemplate).toHaveBeenCalledExactlyOnceWith(7, expected);
  });

  it("sends changed mappings with zero-based item numbers", async () => {
    await open();
    await editRows(mapDriver([2]));
    await save();

    expect(mocks.updateTemplate).toHaveBeenCalledExactlyOnceWith(7, {
      field_mappings: {
        PolicyNo: "policy.policy_number",
        FirstDriver: "contract.drivers[1].first_name",
      },
    });
  });

  it("does not count a mapping put back as it was", async () => {
    await open();
    const original = mappingProps().rows as MappingRow[];
    await editRows(mapDriver([1]));
    expect(isDisabled(saveButton())).toBe(false);

    mappingEditor().vm.$emit("update:rows", original);
    await flushPromises();

    expect(isDisabled(saveButton())).toBe(true);
  });

  it("lets a variable stay unmapped for later", async () => {
    await open();
    await setName("Renamed");

    expect(isDisabled(saveButton())).toBe(false);
  });

  it("drops saved mappings for variables the file no longer has", async () => {
    mocks.getTemplate.mockResolvedValue(
      template({
        field_mappings: { PolicyNo: "policy.policy_number", OldField: "policy.effective_date" },
      }),
    );
    await open();
    await save();

    expect(mocks.updateTemplate).toHaveBeenCalledExactlyOnceWith(7, {
      field_mappings: { PolicyNo: "policy.policy_number" },
    });
  });

  it("sends changed one-off inputs with trimmed labels", async () => {
    await open();
    await editInputs([{ ...bankInput, label: "  Bank  " }]);
    await save();

    expect(mocks.updateTemplate).toHaveBeenCalledExactlyOnceWith(7, { input_fields: [bankInput] });
  });

  it("will not save without a name", async () => {
    await open();
    await setName("   ");

    expect(isDisabled(saveButton())).toBe(true);
    expect(wrapper.text()).toContain("Enter a name.");
  });

  it("will not save a half-filled mapping", async () => {
    await open();
    await editRows(mapDriver([null]));

    expect(isDisabled(saveButton())).toBe(true);
    expect(wrapper.text()).toContain("1 field mapping needs attention.");
  });

  it("will not save one-off inputs that have problems", async () => {
    await open();
    await editInputs([
      { ...bankInput, key: "", label: "" },
      { ...bankInput, key: "bank 2" },
    ]);

    expect(isDisabled(saveButton())).toBe(true);
    expect(wrapper.text()).toContain("2 one-off inputs need attention.");
  });

  it("flags a mapping to a one-off input that was removed", async () => {
    mocks.getTemplate.mockResolvedValue(
      template({ input_fields: [bankInput], field_mappings: { FirstDriver: "input.bank" } }),
    );
    await open();
    expect(wrapper.text()).not.toContain("need attention");

    await editInputs([]);

    expect(wrapper.text()).toContain("1 field mapping needs attention.");
    expect(isDisabled(saveButton())).toBe(true);
  });

  it("shows the saved template afterwards", async () => {
    await open();
    await setName("Renamed");
    await wrapper.find("#rewrite-template-description").setValue("");
    await save();

    expect(mocks.toast).toHaveBeenCalledExactlyOnceWith(
      expect.objectContaining({ severity: "success", summary: "Template saved" }),
    );
    expect(wrapper.find("h2").text()).toBe("Renamed");
    expect(mocks.setTitle).toHaveBeenLastCalledWith(PAGE_PATH, "Renamed · Template");
    expect(isDisabled(saveButton())).toBe(true);
    expect(wrapper.text()).not.toContain("Unsaved changes");
    expect(mappingProps().rows).toHaveLength(2);
  });

  it("keeps the edits and shows the server's reason when saving fails", async () => {
    mocks.updateTemplate.mockRejectedValue({
      response: { data: { message: "Select an active client-document category." } },
    });
    await open();
    await setName("Renamed");
    await save();

    expect(wrapper.text()).toContain("Select an active client-document category.");
    expect(inputValue("#rewrite-template-name")).toBe("Renamed");
    expect(isDisabled(saveButton())).toBe(false);
    expect(mocks.toast).not.toHaveBeenCalled();
  });

  it("clears the earlier error when saving again", async () => {
    mocks.updateTemplate.mockRejectedValueOnce({ message: "Could not save." });
    await open();
    await setName("Renamed");
    await save();
    expect(wrapper.text()).toContain("Could not save.");

    await save();

    expect(wrapper.text()).not.toContain("Could not save.");
  });

  it("locks the editors while saving", async () => {
    const pending = deferred<Partial<RewriteDocumentTemplateDetail>>();
    mocks.updateTemplate.mockReturnValue(pending.promise);
    await open();
    await setName("Renamed");
    await saveButton().trigger("click");
    await flushPromises();

    expect(mappingProps().disabled).toBe(true);
    expect(inputsProps().disabled).toBe(true);
    expect(wrapper.find("#rewrite-template-name").attributes("disabled")).toBeDefined();
    expect(isDisabled(saveButton())).toBe(true);

    pending.resolve(serialized({ name: "Renamed" }));
    await flushPromises();

    expect(mappingProps().disabled).toBe(false);
    expect(wrapper.find("#rewrite-template-name").attributes("disabled")).toBeUndefined();
  });
});

describe("discarding", () => {
  it("restores the saved template", async () => {
    await open();
    await setName("Renamed");
    await editRows(mapDriver([2]));
    await editInputs([bankInput]);

    await buttonByLabel("Discard changes").trigger("click");
    await flushPromises();

    expect(inputValue("#rewrite-template-name")).toBe("Policy declarations");
    expect(mappingProps().rows).toEqual([
      { target: "PolicyNo", source: "policy.policy_number", items: [], unused: false },
      { target: "FirstDriver", source: null, items: [], unused: false },
    ]);
    expect(inputsProps().modelValue).toEqual([]);
    expect(isDisabled(saveButton())).toBe(true);
  });

  it("reloads the saved scope's catalogue after discarding a scope change", async () => {
    await open();
    await chooseScope("type:home");
    expect(mappingProps().catalogue).toEqual(homeFields);

    await buttonByLabel("Discard changes").trigger("click");
    await flushPromises();

    expect(selectById("rewrite-template-scope").props("modelValue")).toBe("type:auto");
    expect(mocks.getFieldCatalogue).toHaveBeenLastCalledWith({ contract_type: "auto" });
    expect(mappingProps().catalogue).toEqual(autoFields);
  });

  it("does not reload the catalogue when the scope was not changed", async () => {
    await open();
    await setName("Renamed");
    await buttonByLabel("Discard changes").trigger("click");
    await flushPromises();

    expect(mocks.getFieldCatalogue).toHaveBeenCalledTimes(1);
  });
});

describe("activating and deactivating", () => {
  it("deactivates without touching unsaved edits", async () => {
    await open();
    await setName("Draft name");
    await buttonByLabel("Deactivate").trigger("click");
    await flushPromises();

    expect(mocks.updateTemplate).toHaveBeenCalledExactlyOnceWith(7, { is_active: false });
    expect(tagValues()).toEqual(["Inactive"]);
    expect(buttonByLabel("Activate")).toBeDefined();
    expect(wrapper.find("h2").text()).toBe("Policy declarations");
    expect(inputValue("#rewrite-template-name")).toBe("Draft name");
    expect(mocks.toast).toHaveBeenCalledExactlyOnceWith(
      expect.objectContaining({ severity: "success", summary: "Template deactivated" }),
    );
  });

  it("activates an inactive template", async () => {
    mocks.getTemplate.mockResolvedValue(template({ is_active: false }));
    await open();
    await buttonByLabel("Activate").trigger("click");
    await flushPromises();

    expect(mocks.updateTemplate).toHaveBeenCalledExactlyOnceWith(7, { is_active: true });
    expect(tagValues()).toEqual(["Active"]);
    expect(mocks.toast).toHaveBeenCalledExactlyOnceWith(
      expect.objectContaining({ summary: "Template activated" }),
    );
  });

  it("shows why a template could not be reactivated", async () => {
    mocks.getTemplate.mockResolvedValue(template({ is_active: false }));
    mocks.updateTemplate.mockRejectedValue({
      type: "VERSION_CONFLICT",
      message: "An active branded replacement already exists.",
    });
    await open();
    await buttonByLabel("Activate").trigger("click");
    await flushPromises();

    expect(wrapper.text()).toContain("An active branded replacement already exists.");
    expect(tagValues()).toEqual(["Inactive"]);
  });
});

describe("downloading the source file", () => {
  it("saves the original file under its own name", async () => {
    const blob = new Blob(["docx"]);
    mocks.downloadTemplateFile.mockResolvedValue(blob);
    await open();
    await buttonByLabel("Download source").trigger("click");
    await flushPromises();

    expect(mocks.downloadTemplateFile).toHaveBeenCalledExactlyOnceWith(7);
    expect(mocks.downloadNative).toHaveBeenCalledExactlyOnceWith("declarations.docx", blob);
    expect(mocks.toast).not.toHaveBeenCalled();
  });

  it("says where a desktop download was saved", async () => {
    mocks.downloadTemplateFile.mockResolvedValue(new Blob(["docx"]));
    mocks.downloadNative.mockResolvedValue("Saved to /home/admin/declarations.docx");
    await open();
    await buttonByLabel("Download source").trigger("click");
    await flushPromises();

    expect(mocks.toast).toHaveBeenCalledExactlyOnceWith(
      expect.objectContaining({
        severity: "success",
        detail: "Saved to /home/admin/declarations.docx",
      }),
    );
  });

  it("tells the admin when the download fails", async () => {
    mocks.downloadTemplateFile.mockRejectedValue(new Error("gone"));
    await open();
    await buttonByLabel("Download source").trigger("click");
    await flushPromises();

    expect(mocks.downloadNative).not.toHaveBeenCalled();
    expect(mocks.toast).toHaveBeenCalledExactlyOnceWith(
      expect.objectContaining({
        severity: "error",
        detail: "Could not download the template file",
      }),
    );
  });
});
