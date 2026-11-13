import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Button from "primevue/button";
import Dialog from "primevue/dialog";
import Select from "primevue/select";
import type { DocumentCategory } from "@/services/documentCategoriesApi";
import type { LineOfBusiness } from "@/services/organizationsApi";
import type { RewriteDocumentTemplate } from "@/services/policyRewriteDocumentsApi";
import RewriteTemplateUploadDialog from "./RewriteTemplateUploadDialog.vue";

const mocks = vi.hoisted(() => ({
  createTemplate: vi.fn(),
  listTemplates: vi.fn(),
  getAllCategories: vi.fn(),
  listLines: vi.fn(),
  listForms: vi.fn(),
}));

vi.mock("@/services/policyRewriteDocumentsApi", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/services/policyRewriteDocumentsApi")>()),
  policyRewriteDocumentsApi: {
    createTemplate: mocks.createTemplate,
    listTemplates: mocks.listTemplates,
  },
}));
vi.mock("@/services/documentCategoriesApi", () => ({
  getAllCategories: mocks.getAllCategories,
}));
vi.mock("@/services/organizationsApi", () => ({ lobApi: { list: mocks.listLines } }));
vi.mock("@/modules/coverage-builder-rewrite/services/formsApi", () => ({
  formsApi: { list: mocks.listForms },
}));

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

const template = (overrides: Partial<RewriteDocumentTemplate> = {}): RewriteDocumentTemplate => ({
  id: 31,
  name: "Built-in template",
  description: null,
  purpose: "declarations",
  contract_type: null,
  line_of_business_id: null,
  line_of_business_name: null,
  document_category_id: 1,
  document_category_name: "Policy documents",
  original_filename: "built-in.docx",
  file_type: "docx",
  field_mappings: {},
  input_fields: [],
  is_builtin: true,
  replaces_template_id: null,
  is_active: true,
  uploaded_by: "admin",
  created_at: "2026-01-01T10:00:00",
  updated_at: null,
  ...overrides,
});
const created = template({ id: 12, name: "Auto declarations", is_builtin: false });

const autoChangeLetter = template({
  id: 31,
  name: "Change letter",
  purpose: "change_letter",
  contract_type: "auto",
});
const autoLineDeclarations = template({
  id: 33,
  name: "Personal Auto declarations",
  purpose: "declarations",
  contract_type: "auto",
  line_of_business_id: 3,
  line_of_business_name: "Personal Auto",
});
const retiredLineCertificate = template({
  id: 32,
  name: "Cargo certificate",
  purpose: "certificate",
  contract_type: "template",
  line_of_business_id: 99,
  line_of_business_name: "Retired cargo",
});

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((res) => {
    resolve = res;
  });
  return { promise, resolve };
}

const DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document";
const docx = (name = "Auto declarations.docx") => new File(["word"], name, { type: DOCX });
const pdf = (name = "Pre-authorized debit.pdf") =>
  new File(["pdf"], name, { type: "application/pdf" });

let wrapper: VueWrapper;
let restoreClock: () => void;
beforeEach(() => {
  vi.resetAllMocks();
  const wallClock = Date.now.bind(Date);
  let latest = 0;
  const clock = vi.spyOn(Date, "now").mockImplementation(() => {
    latest = Math.max(latest, wallClock());
    return latest;
  });
  restoreClock = () => clock.mockRestore();
  vi.stubGlobal("matchMedia", () => ({
    matches: false,
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  }));
  mocks.getAllCategories.mockResolvedValue(categories);
  mocks.listLines.mockResolvedValue(lines);
  mocks.listForms.mockResolvedValue([]);
  mocks.listTemplates.mockResolvedValue([]);
  mocks.createTemplate.mockResolvedValue(created);
});
afterEach(() => {
  wrapper?.unmount();
  restoreClock();
  vi.unstubAllGlobals();
});

async function open(visible = true) {
  wrapper = mount(RewriteTemplateUploadDialog, {
    props: {
      modelValue: visible,
      "onUpdate:modelValue": (value: boolean) => wrapper.setProps({ modelValue: value }),
    },
    global: { plugins: [PrimeVue], stubs: { teleport: true } },
  });
  await flushPromises();
}
const findSelect = (id: string) =>
  wrapper.findAllComponents(Select).find((select) => select.props("inputId") === id);
const selectById = (id: string) => findSelect(id)!;
async function choose(id: string, value: unknown) {
  selectById(id).vm.$emit("update:modelValue", value);
  await flushPromises();
}
const field = (id: string) => wrapper.find(`#${id}`);
const nameValue = () => (field("rewrite-template-name").element as HTMLInputElement).value;
const button = (label: string) =>
  wrapper.findAllComponents(Button).find((candidate) => candidate.props("label") === label)!;
async function chooseFile(file: File) {
  const input = wrapper.find('input[type="file"]');
  Object.defineProperty(input.element, "files", { value: [file], configurable: true });
  await input.trigger("change");
  await flushPromises();
}
async function fillValid(file = docx()) {
  await chooseFile(file);
  await choose("rewrite-template-purpose", "declarations");
  await choose("rewrite-template-category", 1);
}
async function upload() {
  await button("Upload").trigger("click");
  await flushPromises();
}
const optionValues = (id: string) =>
  (selectById(id).props("options") as { value: unknown }[]).map((option) => option.value);
// PrimeVue Button does not declare `disabled`; it lands on the DOM element as an attribute.
const isDisabled = (candidate: { attributes: (name: string) => string | undefined }) =>
  candidate.attributes("disabled") !== undefined;

describe("RewriteTemplateUploadDialog", () => {
  it("uploads a template scoped to a specific published builder form", async () => {
    mocks.listForms.mockResolvedValue([
      { id: 31, name: "Application", versions: [{ number: 2, name: "Published application" }] },
    ]);
    await open();
    const file = docx();
    await fillValid(file);
    await choose("rewrite-template-scope", "form:31:2");
    await upload();
    expect(mocks.createTemplate).toHaveBeenCalledWith(
      file,
      expect.objectContaining({
        contract_type: "form",
        form_id: 31,
        form_version: 2,
        line_of_business_id: null,
      }),
    );
  });

  it("reports unavailable published sources instead of silently omitting Forms", async () => {
    mocks.listForms.mockRejectedValue(new Error("offline"));
    await open();
    expect(wrapper.text()).toContain("offline");
    expect(wrapper.find('input[type="file"]').exists()).toBe(false);
  });

  describe("loading", () => {
    it("loads the categories, lines and built-in templates when opened", async () => {
      await open();

      expect(mocks.getAllCategories).toHaveBeenCalledOnce();
      expect(mocks.listLines).toHaveBeenCalledOnce();
      expect(mocks.listTemplates).toHaveBeenCalledExactlyOnceWith();
    });

    it("loads nothing while closed", async () => {
      await open(false);
      expect(mocks.getAllCategories).not.toHaveBeenCalled();
      expect(mocks.listLines).not.toHaveBeenCalled();
      expect(mocks.listTemplates).not.toHaveBeenCalled();

      await wrapper.setProps({ modelValue: true });
      await flushPromises();
      expect(mocks.getAllCategories).toHaveBeenCalledOnce();
    });

    it("shows a retry when the lists cannot be loaded and keeps uploading off", async () => {
      mocks.getAllCategories.mockRejectedValueOnce({
        response: { data: { message: "Categories are unavailable." } },
      });
      await open();

      expect(wrapper.text()).toContain("Categories are unavailable.");
      expect(findSelect("rewrite-template-purpose")).toBeUndefined();
      expect(isDisabled(button("Upload"))).toBe(true);

      await button("Try again").trigger("click");
      await flushPromises();
      expect(wrapper.text()).not.toContain("Categories are unavailable.");
      expect(findSelect("rewrite-template-purpose")).toBeDefined();
    });

    it("ignores a list that arrives after the dialog was reopened", async () => {
      const stale = deferred<DocumentCategory[]>();
      mocks.getAllCategories.mockReturnValueOnce(stale.promise);
      await open();
      await wrapper.setProps({ modelValue: false });
      await wrapper.setProps({ modelValue: true });
      await flushPromises();

      stale.resolve([category(9, "Stale category", "client_document")]);
      await flushPromises();

      expect(optionValues("rewrite-template-category")).toEqual([1, 4]);
    });
  });

  describe("the form", () => {
    it("offers only active client-document categories", async () => {
      await open();

      const options = selectById("rewrite-template-category").props("options") as {
        label: string;
        value: number;
      }[];
      expect(options).toEqual([
        { label: "Policy documents", value: 1 },
        { label: "Client letters", value: 4 },
      ]);
    });

    it("groups where a template applies by contract type and line", async () => {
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
      ]);
      // Marine has no contract type the rewrite supports, so it cannot be targeted.
      expect(groups[4]!.items).toEqual([
        { label: "Legacy coverage-template lines · Cargo", value: "type:template:line:5" },
        { label: "Home (prebuilt) · Homeowners", value: "type:home:line:4" },
        { label: "Auto (prebuilt) · Personal Auto", value: "type:auto:line:3" },
      ]);
    });

    it("starts with nothing chosen and applying to every policy", async () => {
      await open();

      expect(wrapper.text()).toContain("No file chosen");
      expect(nameValue()).toBe("");
      expect(selectById("rewrite-template-purpose").props("modelValue")).toBeNull();
      expect(selectById("rewrite-template-category").props("modelValue")).toBeNull();
      expect(selectById("rewrite-template-scope").props("modelValue")).toBe("all");
    });

    it("keeps Upload off until a file, name, purpose and category are set", async () => {
      await open();
      expect(isDisabled(button("Upload"))).toBe(true);

      await chooseFile(docx());
      expect(isDisabled(button("Upload"))).toBe(true);

      await choose("rewrite-template-purpose", "declarations");
      expect(isDisabled(button("Upload"))).toBe(true);

      await choose("rewrite-template-category", 1);
      expect(isDisabled(button("Upload"))).toBe(false);

      await field("rewrite-template-name").setValue("   ");
      expect(isDisabled(button("Upload"))).toBe(true);
    });

    it("shows the chosen file", async () => {
      await open();
      await chooseFile(docx("Auto declarations.docx"));

      expect(wrapper.text()).toContain("Auto declarations.docx");
      expect(wrapper.text()).not.toContain("No file chosen");
    });

    it("keeps the current file when the file picker is cancelled", async () => {
      await open();
      await chooseFile(docx("Auto declarations.docx"));
      const input = wrapper.find('input[type="file"]');
      Object.defineProperty(input.element, "files", { value: [], configurable: true });
      await input.trigger("change");

      expect(wrapper.text()).toContain("Auto declarations.docx");
      expect(wrapper.text()).not.toContain("Choose a Word (.docx) or PDF (.pdf) file.");
    });

    it("opens the file picker from Choose file", async () => {
      await open();
      const picker = wrapper.find('input[type="file"]').element as HTMLInputElement;
      const click = vi.spyOn(picker, "click").mockImplementation(() => undefined);
      await button("Choose file").trigger("click");

      expect(click).toHaveBeenCalledOnce();
    });

    it("suggests the name from the file name", async () => {
      await open();
      await chooseFile(docx("Auto declarations.docx"));
      expect(nameValue()).toBe("Auto declarations");

      await chooseFile(docx("Auto.v2.final.DOCX"));
      expect(nameValue()).toBe("Auto.v2.final");
    });

    it("keeps a suggested name inside the length the server accepts", async () => {
      await open();
      await chooseFile(docx(`${"a".repeat(250)}.docx`));

      expect(nameValue()).toBe("a".repeat(200));
    });

    it("keeps a name the admin typed when a file is chosen", async () => {
      await open();
      await field("rewrite-template-name").setValue("Brand declarations");
      await chooseFile(docx("Auto declarations.docx"));

      expect(nameValue()).toBe("Brand declarations");
    });

    it("replaces its own suggestion when another file is chosen", async () => {
      await open();
      await chooseFile(docx("Auto declarations.docx"));
      await chooseFile(pdf("Pre-authorized debit.pdf"));

      expect(nameValue()).toBe("Pre-authorized debit");
    });

    it("accepts a PDF in any letter case", async () => {
      await open();
      await fillValid(pdf("FORM.PDF"));

      expect(wrapper.text()).not.toContain("Choose a Word (.docx) or PDF (.pdf) file.");
      expect(isDisabled(button("Upload"))).toBe(false);
    });

    it("rejects a file that is not a Word document or PDF", async () => {
      await open();
      await choose("rewrite-template-purpose", "declarations");
      await choose("rewrite-template-category", 1);
      await chooseFile(new File(["text"], "notes.txt", { type: "text/plain" }));

      expect(wrapper.text()).toContain("Choose a Word (.docx) or PDF (.pdf) file.");
      expect(wrapper.text()).toContain("No file chosen");
      expect(nameValue()).toBe("");
      expect(isDisabled(button("Upload"))).toBe(true);

      await chooseFile(docx());
      expect(wrapper.text()).not.toContain("Choose a Word (.docx) or PDF (.pdf) file.");
    });

    it("drops the previous file when a wrong one is chosen next", async () => {
      await open();
      await fillValid();
      await chooseFile(new File(["text"], "notes.txt", { type: "text/plain" }));

      expect(wrapper.text()).toContain("Choose a Word (.docx) or PDF (.pdf) file.");
      expect(wrapper.text()).not.toContain("Auto declarations.docx");
      expect(isDisabled(button("Upload"))).toBe(true);
    });
  });

  describe("uploading", () => {
    it("uploads a selected-vehicle template without fixing a vehicle number", async () => {
      await open();
      const file = docx();
      await fillValid(file);
      await choose("rewrite-template-scope", "type:auto");
      await choose("rewrite-upload-print-for", "vehicle");
      await upload();
      expect(mocks.createTemplate).toHaveBeenCalledWith(
        file,
        expect.objectContaining({
          contract_type: "auto",
          selection_type: "vehicle",
        }),
      );
    });

    it("uploads the file with the chosen details and reports the new template", async () => {
      await open();
      const file = docx("Auto declarations.docx");
      await chooseFile(file);
      await field("rewrite-template-description").setValue("Declarations page for auto policies.");
      await choose("rewrite-template-purpose", "declarations");
      await choose("rewrite-template-category", 1);
      await upload();

      expect(mocks.createTemplate).toHaveBeenCalledExactlyOnceWith(file, {
        name: "Auto declarations",
        description: "Declarations page for auto policies.",
        purpose: "declarations",
        contract_type: null,
        line_of_business_id: null,
        document_category_id: 1,
      });
      expect(wrapper.emitted("created")).toEqual([[created]]);
      expect(wrapper.emitted("update:modelValue")).toEqual([[false]]);
    });

    it("trims the name and sends a blank description as null", async () => {
      await open();
      const file = docx();
      await fillValid(file);
      await field("rewrite-template-name").setValue("  Brand declarations  ");
      await field("rewrite-template-description").setValue("   ");
      await upload();

      expect(mocks.createTemplate).toHaveBeenCalledExactlyOnceWith(
        file,
        expect.objectContaining({ name: "Brand declarations", description: null }),
      );
    });

    it("scopes the template to a contract type", async () => {
      await open();
      const file = docx();
      await fillValid(file);
      await choose("rewrite-template-scope", "type:home");
      await upload();

      expect(mocks.createTemplate).toHaveBeenCalledExactlyOnceWith(
        file,
        expect.objectContaining({ contract_type: "home", line_of_business_id: null }),
      );
    });

    it("scopes the template to a line", async () => {
      await open();
      const file = docx();
      await fillValid(file);
      await choose("rewrite-template-scope", "line:5");
      await upload();

      expect(mocks.createTemplate).toHaveBeenCalledExactlyOnceWith(
        file,
        expect.objectContaining({ contract_type: null, line_of_business_id: 5 }),
      );
    });

    it("shows the server's message and stays open when the upload fails", async () => {
      mocks.createTemplate.mockRejectedValue({
        response: { data: { message: "The template is empty or exceeds the upload size limit." } },
      });
      await open();
      await fillValid();
      await upload();

      expect(wrapper.text()).toContain("The template is empty or exceeds the upload size limit.");
      expect(wrapper.emitted("created")).toBeUndefined();
      expect(wrapper.emitted("update:modelValue")).toBeUndefined();
      expect(isDisabled(button("Upload"))).toBe(false);
    });

    it("lets the admin upload again after a failure", async () => {
      mocks.createTemplate
        .mockRejectedValueOnce(new Error("Request failed"))
        .mockResolvedValueOnce(created);
      await open();
      await fillValid();
      await upload();
      expect(wrapper.text()).toContain("Request failed");

      await upload();

      expect(mocks.createTemplate).toHaveBeenCalledTimes(2);
      expect(wrapper.text()).not.toContain("Request failed");
      expect(wrapper.emitted("created")).toEqual([[created]]);
    });

    it("cannot be closed or sent twice while uploading", async () => {
      const pending = deferred<RewriteDocumentTemplate>();
      mocks.createTemplate.mockReturnValue(pending.promise);
      await open();
      await fillValid();
      await button("Upload").trigger("click");

      expect(isDisabled(button("Cancel"))).toBe(true);
      wrapper.findComponent(Dialog).vm.$emit("update:visible", false);
      await flushPromises();
      expect(wrapper.emitted("update:modelValue")).toBeUndefined();
      await button("Upload").trigger("click");
      expect(mocks.createTemplate).toHaveBeenCalledOnce();

      pending.resolve(created);
      await flushPromises();
      expect(wrapper.emitted("created")).toEqual([[created]]);
      expect(wrapper.emitted("update:modelValue")).toEqual([[false]]);
    });

    it("closes with Cancel without uploading", async () => {
      await open();
      await fillValid();
      await button("Cancel").trigger("click");

      expect(wrapper.emitted("update:modelValue")).toEqual([[false]]);
      expect(mocks.createTemplate).not.toHaveBeenCalled();
    });

    it("starts blank again when reopened", async () => {
      mocks.createTemplate.mockRejectedValue(new Error("Request failed"));
      await open();
      await fillValid();
      await choose("rewrite-template-scope", "type:home");
      await upload();
      expect(wrapper.text()).toContain("Request failed");

      await wrapper.setProps({ modelValue: false });
      await wrapper.setProps({ modelValue: true });
      await flushPromises();

      expect(wrapper.text()).toContain("No file chosen");
      expect(wrapper.text()).not.toContain("Request failed");
      expect(nameValue()).toBe("");
      expect(selectById("rewrite-template-purpose").props("modelValue")).toBeNull();
      expect(selectById("rewrite-template-category").props("modelValue")).toBeNull();
      expect(selectById("rewrite-template-scope").props("modelValue")).toBe("all");
    });
  });

  describe("replacing a built-in template", () => {
    it("offers the choice only when a built-in template exists", async () => {
      await open();
      expect(findSelect("rewrite-template-replaces")).toBeUndefined();

      await wrapper.setProps({ modelValue: false });
      mocks.listTemplates.mockResolvedValue([autoChangeLetter]);
      await wrapper.setProps({ modelValue: true });
      await flushPromises();

      expect(findSelect("rewrite-template-replaces")).toBeDefined();
    });

    it("lists only active built-in templates", async () => {
      mocks.listTemplates.mockResolvedValue([
        autoChangeLetter,
        template({ id: 40, name: "Retired built-in", is_active: false }),
        template({ id: 41, name: "Custom letter", is_builtin: false }),
      ]);
      await open();

      expect(
        selectById("rewrite-template-replaces").props("options") as { label: string }[],
      ).toEqual([{ label: "Change letter", value: 31 }]);
    });

    it("takes the built-in's purpose and scope and locks them", async () => {
      mocks.listTemplates.mockResolvedValue([autoChangeLetter]);
      await open();
      await choose("rewrite-template-purpose", "certificate");
      await choose("rewrite-template-scope", "type:home");
      await choose("rewrite-template-replaces", 31);

      expect(selectById("rewrite-template-purpose").props("modelValue")).toBe("change_letter");
      expect(selectById("rewrite-template-purpose").props("disabled")).toBe(true);
      expect(selectById("rewrite-template-scope").props("modelValue")).toBe("type:auto");
      expect(selectById("rewrite-template-scope").props("disabled")).toBe(true);
    });

    it("uploads a replacement that keeps the built-in's purpose and scope", async () => {
      mocks.listTemplates.mockResolvedValue([autoChangeLetter]);
      await open();
      const file = docx();
      await fillValid(file);
      await choose("rewrite-template-replaces", 31);
      await upload();

      expect(mocks.createTemplate).toHaveBeenCalledExactlyOnceWith(file, {
        name: "Auto declarations",
        description: null,
        purpose: "change_letter",
        contract_type: "auto",
        line_of_business_id: null,
        document_category_id: 1,
        replaces_template_id: 31,
      });
    });

    it("sends the built-in's own scope even when it names a type and a line", async () => {
      mocks.listTemplates.mockResolvedValue([autoLineDeclarations]);
      await open();
      const file = docx();
      await fillValid(file);
      await choose("rewrite-template-replaces", 33);
      expect(selectById("rewrite-template-scope").props("modelValue")).toBe("type:auto:line:3");
      await upload();

      expect(mocks.createTemplate).toHaveBeenCalledExactlyOnceWith(
        file,
        expect.objectContaining({
          purpose: "declarations",
          contract_type: "auto",
          line_of_business_id: 3,
          replaces_template_id: 33,
        }),
      );
    });

    it("keeps a built-in's retired line selectable", async () => {
      mocks.listTemplates.mockResolvedValue([retiredLineCertificate]);
      await open();
      await choose("rewrite-template-replaces", 32);

      const groups = selectById("rewrite-template-scope").props("options") as {
        items: { label: string; value: string }[];
      }[];
      expect(groups.flatMap((group) => group.items)).toContainEqual({
        label: "Legacy coverage-template lines · Retired cargo",
        value: "type:template:line:99",
      });
      expect(selectById("rewrite-template-scope").props("modelValue")).toBe(
        "type:template:line:99",
      );
    });

    it("unlocks purpose and scope again when the choice is cleared", async () => {
      mocks.listTemplates.mockResolvedValue([autoChangeLetter]);
      await open();
      const file = docx();
      await fillValid(file);
      await choose("rewrite-template-replaces", 31);
      await choose("rewrite-template-replaces", null);

      expect(selectById("rewrite-template-purpose").props("disabled")).toBe(false);
      expect(selectById("rewrite-template-scope").props("disabled")).toBe(false);

      await choose("rewrite-template-scope", "type:home");
      await upload();
      expect(mocks.createTemplate).toHaveBeenCalledExactlyOnceWith(file, {
        name: "Auto declarations",
        description: null,
        purpose: "change_letter",
        contract_type: "home",
        line_of_business_id: null,
        document_category_id: 1,
      });
    });
  });
});
