import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import {
  flushPromises,
  mount,
  RouterLinkStub,
  type DOMWrapper,
  type VueWrapper,
} from "@vue/test-utils";
import { defineComponent, h, KeepAlive, ref } from "vue";
import PrimeVue from "primevue/config";
import Button from "primevue/button";
import Select from "primevue/select";
import ToggleSwitch from "primevue/toggleswitch";
import {
  REWRITE_DOCUMENT_PURPOSES,
  type RewriteDocumentTemplate,
  type RewriteDocumentTemplateQuery,
} from "@/services/policyRewriteDocumentsApi";
import UploadDialog from "../components/RewriteTemplateUploadDialog.vue";
import PolicyRewriteDocumentTemplatesPage from "./PolicyRewriteDocumentTemplatesPage.vue";

const mocks = vi.hoisted(() => ({
  listTemplates: vi.fn(),
  updateTemplate: vi.fn(),
  downloadTemplateFile: vi.fn(),
  downloadNative: vi.fn(),
  toast: vi.fn(),
  push: vi.fn(),
}));

vi.mock("@/services/policyRewriteDocumentsApi", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/services/policyRewriteDocumentsApi")>()),
  policyRewriteDocumentsApi: {
    listTemplates: mocks.listTemplates,
    updateTemplate: mocks.updateTemplate,
    downloadTemplateFile: mocks.downloadTemplateFile,
  },
}));
vi.mock("@/utils/native", () => ({ downloadNative: mocks.downloadNative }));
vi.mock("primevue/usetoast", () => ({ useToast: () => ({ add: mocks.toast }) }));
vi.mock("vue-router", () => ({ useRouter: () => ({ push: mocks.push }) }));
// The real dialog loads its own lists; its behaviour has its own spec.
vi.mock("../components/RewriteTemplateUploadDialog.vue", async () => {
  const { defineComponent: define, h: render } = await import("vue");
  return {
    default: define({
      name: "RewriteTemplateUploadDialogStub",
      props: { modelValue: { type: Boolean, default: false } },
      emits: ["update:modelValue", "created"],
      setup: (props) => () => render("div", { "data-open": String(props.modelValue) }),
    }),
  };
});

const LIST_PATH = "/admin/policy-rewrite/document-templates";

const template = (overrides: Partial<RewriteDocumentTemplate> = {}): RewriteDocumentTemplate => ({
  id: 1,
  name: "Auto declarations",
  description: "Declarations page for auto policies.",
  purpose: "declarations",
  contract_type: "auto",
  line_of_business_id: null,
  line_of_business_name: null,
  document_category_id: 1,
  document_category_name: "Policy documents",
  original_filename: "auto-declarations.docx",
  file_type: "docx",
  field_mappings: {},
  input_fields: [],
  is_builtin: false,
  replaces_template_id: null,
  is_active: true,
  uploaded_by: "admin",
  created_at: "2026-01-01T10:00:00",
  updated_at: null,
  ...overrides,
});

const autoDeclarations = template();
const cargoChange = template({
  id: 2,
  name: "Cargo change letter",
  description: null,
  purpose: "change_letter",
  contract_type: null,
  line_of_business_id: 5,
  line_of_business_name: "Cargo",
  document_category_id: 4,
  document_category_name: "Client letters",
  original_filename: "cargo-change.pdf",
  file_type: "pdf_form",
});
const standardPinkCard = template({
  id: 3,
  name: "Standard pink card",
  description: null,
  purpose: "pink_card",
  contract_type: null,
  original_filename: "pink-card.docx",
  is_builtin: true,
});
const brandedCancellation = template({
  id: 4,
  name: "Branded cancellation letter",
  description: "Uses the brokerage letterhead.",
  purpose: "cancellation_letter",
  contract_type: null,
  document_category_id: 4,
  document_category_name: "Client letters",
  original_filename: "branded-cancellation.docx",
  replaces_template_id: 6,
});
const homeCertificate = template({
  id: 5,
  name: "Home certificate",
  description: null,
  purpose: "certificate",
  contract_type: "home",
  document_category_name: null,
  original_filename: "home-certificate.docx",
  is_active: false,
});
const standardCancellation = template({
  id: 6,
  name: "Standard cancellation letter",
  description: null,
  purpose: "cancellation_letter",
  contract_type: null,
  document_category_id: 4,
  document_category_name: "Client letters",
  original_filename: "cancellation.docx",
  is_builtin: true,
});

// The server hides a built-in that has an active replacement unless inactive templates are asked for.
let stored: RewriteDocumentTemplate[] = [];
function visible(includeInactive: boolean) {
  const replaced = new Set(
    stored
      .filter((item) => item.is_active && item.replaces_template_id)
      .map((item) => item.replaces_template_id),
  );
  return stored.filter((item) => includeInactive || (item.is_active && !replaced.has(item.id)));
}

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
  vi.stubGlobal("matchMedia", () => ({
    matches: false,
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  }));
  stored = [
    autoDeclarations,
    cargoChange,
    standardPinkCard,
    brandedCancellation,
    homeCertificate,
    standardCancellation,
  ].map((item) => ({ ...item }));
  mocks.listTemplates.mockImplementation((params: RewriteDocumentTemplateQuery = {}) =>
    Promise.resolve(visible(params.include_inactive === true)),
  );
  mocks.updateTemplate.mockImplementation((id: number, update: { is_active: boolean }) => {
    stored = stored.map((item) => (item.id === id ? { ...item, ...update } : item));
    return Promise.resolve(stored.find((item) => item.id === id)!);
  });
});
afterEach(() => {
  wrapper?.unmount();
  vi.unstubAllGlobals();
});

const globalOptions = {
  plugins: [PrimeVue],
  directives: { tooltip: {} },
  stubs: { RouterLink: RouterLinkStub },
};

async function open() {
  wrapper = mount(PolicyRewriteDocumentTemplatesPage, { global: globalOptions });
  await flushPromises();
}

const buttonByLabel = (label: string) =>
  wrapper.findAllComponents(Button).find((button) => button.props("label") === label)!;
const names = () => wrapper.findAllComponents(RouterLinkStub).map((link) => link.text());
const rows = () =>
  wrapper.findAll("tbody tr").filter((row) => !row.classes("p-datatable-empty-message"));
const rowFor = (name: string) => rows().find((row) => row.text().includes(name))!;
const cell = (row: DOMWrapper<Element>, index: number) => row.findAll("td")[index]!.text();
const isDisabled = (button: DOMWrapper<Element>) => button.attributes("disabled") !== undefined;
const downloadButton = (name: string) =>
  wrapper.find(`button[aria-label="Download ${name} source file"]`);
const toggleButton = (verb: "Activate" | "Deactivate", name: string) =>
  wrapper.find(`button[aria-label="${verb} ${name}"]`);
// The lint pass cannot see the props of .vue imports, so read them as a plain record.
const dialogProps = () =>
  wrapper.findComponent(UploadDialog).props() as unknown as Record<string, unknown>;

async function showInactive(value: boolean) {
  wrapper.findComponent(ToggleSwitch).vm.$emit("update:modelValue", value);
  await flushPromises();
}
async function filterPurpose(value: string | null) {
  wrapper.findComponent(Select).vm.$emit("update:modelValue", value);
  await flushPromises();
}
async function download(name: string) {
  await downloadButton(name).trigger("click");
  await flushPromises();
}
async function toggle(verb: "Activate" | "Deactivate", name: string) {
  await toggleButton(verb, name).trigger("click");
  await flushPromises();
}

describe("PolicyRewriteDocumentTemplatesPage", () => {
  describe("loading", () => {
    it("titles the page", async () => {
      await open();
      expect(wrapper.find("h2").text()).toBe("Policy Document Templates");
    });

    it("lists the active templates when opened", async () => {
      await open();

      expect(mocks.listTemplates).toHaveBeenCalledExactlyOnceWith({});
      expect(names()).toEqual([
        "Auto declarations",
        "Cargo change letter",
        "Standard pink card",
        "Branded cancellation letter",
      ]);
    });

    it("shows a skeleton until the first response arrives", async () => {
      const pending = deferred<RewriteDocumentTemplate[]>();
      mocks.listTemplates.mockReturnValueOnce(pending.promise);
      await open();

      expect(wrapper.find('[aria-label="Loading templates"]').exists()).toBe(true);
      expect(wrapper.find("table").exists()).toBe(false);

      pending.resolve([autoDeclarations]);
      await flushPromises();
      expect(wrapper.find('[aria-label="Loading templates"]').exists()).toBe(false);
      expect(names()).toEqual(["Auto declarations"]);
    });

    it("explains an empty list", async () => {
      mocks.listTemplates.mockResolvedValue([]);
      await open();

      expect(wrapper.text()).toContain("No templates yet.");
      expect(wrapper.text()).not.toContain("No templates match this filter.");
    });

    it("shows the server's reason and a retry instead of an empty table", async () => {
      mocks.listTemplates.mockRejectedValueOnce({
        response: { data: { message: "The server is unavailable." } },
      });
      await open();

      expect(wrapper.text()).toContain("The server is unavailable.");
      expect(wrapper.find("table").exists()).toBe(false);
      expect(wrapper.text()).not.toContain("No templates yet.");

      await buttonByLabel("Try again").trigger("click");
      await flushPromises();
      expect(wrapper.text()).not.toContain("The server is unavailable.");
      expect(names()).toHaveLength(4);
    });

    it("keeps the rows and shows the error when a refresh fails", async () => {
      await open();
      mocks.listTemplates.mockRejectedValueOnce(new Error("Network Error"));
      await showInactive(true);

      expect(wrapper.text()).toContain("Network Error");
      expect(names()).toHaveLength(4);
    });

    it("keeps the rows on screen while the list refreshes", async () => {
      await open();
      const refresh = deferred<RewriteDocumentTemplate[]>();
      mocks.listTemplates.mockReturnValueOnce(refresh.promise);
      await showInactive(true);

      expect(names()).toHaveLength(4);
      expect(wrapper.find('[aria-label="Loading templates"]').exists()).toBe(false);

      refresh.resolve(stored);
      await flushPromises();
      expect(names()).toHaveLength(6);
    });

    it("ignores a response that a newer request has replaced", async () => {
      const slow = deferred<RewriteDocumentTemplate[]>();
      mocks.listTemplates.mockReturnValueOnce(slow.promise);
      await open();
      await showInactive(true);

      slow.resolve([template({ id: 99, name: "Stale template" })]);
      await flushPromises();

      expect(names()).not.toContain("Stale template");
      expect(names()).toContain("Home certificate");
    });
  });

  describe("rows", () => {
    it("describes each template", async () => {
      await open();
      const row = rowFor("Auto declarations");

      expect(cell(row, 0)).toContain("Auto declarations");
      expect(cell(row, 0)).toContain("Declarations page for auto policies.");
      expect(cell(row, 1)).toBe("Declarations");
      expect(cell(row, 2)).toBe("Auto (prebuilt)");
      expect(cell(row, 3)).toBe("Word document");
      expect(cell(row, 4)).toBe("Policy documents");
      expect(cell(row, 5)).toBe("Active");
    });

    it("names where each template applies", async () => {
      await open();

      expect(cell(rowFor("Auto declarations"), 2)).toBe("Auto (prebuilt)");
      expect(cell(rowFor("Cargo change letter"), 2)).toBe("Cargo");
      expect(cell(rowFor("Standard pink card"), 2)).toBe("Shared / all sources");
    });

    it("names the Home contract type and a fillable PDF", async () => {
      await open();
      await showInactive(true);

      expect(cell(rowFor("Home certificate"), 2)).toBe("Home (prebuilt)");
      expect(cell(rowFor("Cargo change letter"), 3)).toBe("Fillable PDF");
    });

    it("shows a dash when a template has no category", async () => {
      await open();
      await showInactive(true);

      expect(cell(rowFor("Home certificate"), 4)).toBe("—");
    });

    it("shows an icon for each file format", async () => {
      await open();

      expect(rowFor("Auto declarations").find("i.pi-file-word").exists()).toBe(true);
      expect(rowFor("Cargo change letter").find("i.pi-file-pdf").exists()).toBe(true);
    });

    it("marks inactive templates", async () => {
      await open();
      await showInactive(true);

      expect(cell(rowFor("Home certificate"), 5)).toBe("Inactive");
      expect(cell(rowFor("Auto declarations"), 5)).toBe("Active");
    });

    it("flags built-in templates and the templates that replace them", async () => {
      await open();

      expect(cell(rowFor("Standard pink card"), 0)).toContain("Built-in");
      expect(cell(rowFor("Standard pink card"), 0)).not.toContain("Replaces built-in");
      expect(cell(rowFor("Branded cancellation letter"), 0)).toContain("Replaces built-in");
      expect(cell(rowFor("Branded cancellation letter"), 0)).not.toContain("Built-in");
      expect(cell(rowFor("Auto declarations"), 0)).not.toContain("uilt-in");
    });

    it("links each name to its template page", async () => {
      await open();

      const targets = wrapper.findAllComponents(RouterLinkStub).map((link) => link.props("to"));
      expect(targets).toEqual([
        `${LIST_PATH}/1`,
        `${LIST_PATH}/2`,
        `${LIST_PATH}/3`,
        `${LIST_PATH}/4`,
      ]);
    });
  });

  describe("filters", () => {
    it("labels the switch for inactive templates", async () => {
      await open();

      const label = wrapper
        .findAll("label")
        .find((el) => el.text().trim() === "Show inactive templates");
      expect(label?.exists()).toBe(true);
      const targetId = label?.attributes("for");
      expect(targetId).toBeTruthy();
      expect(wrapper.find(`#${CSS.escape(targetId!)}`).exists()).toBe(true);
    });

    it("asks for inactive templates only while the switch is on", async () => {
      await open();

      await showInactive(true);
      expect(mocks.listTemplates).toHaveBeenLastCalledWith({ include_inactive: true });
      expect(names()).toHaveLength(6);

      await showInactive(false);
      expect(mocks.listTemplates).toHaveBeenLastCalledWith({});
      expect(names()).toHaveLength(4);
      expect(mocks.listTemplates).toHaveBeenCalledTimes(3);
    });

    it("offers every purpose in the filter", async () => {
      await open();

      expect(wrapper.findComponent(Select).props("options")).toEqual(REWRITE_DOCUMENT_PURPOSES);
    });

    it("filters by purpose without asking the server again", async () => {
      await open();

      await filterPurpose("declarations");
      expect(names()).toEqual(["Auto declarations"]);
      expect(mocks.listTemplates).toHaveBeenCalledOnce();

      await filterPurpose(null);
      expect(names()).toHaveLength(4);
    });

    it("says when the purpose filter hides everything", async () => {
      await open();
      await filterPurpose("renewal_letter");

      expect(wrapper.text()).toContain("No templates match this filter.");
      expect(wrapper.text()).not.toContain("No templates yet.");
    });
  });

  describe("downloading the source file", () => {
    it("downloads the uploaded file", async () => {
      const blob = new Blob(["template"]);
      mocks.downloadTemplateFile.mockResolvedValue(blob);
      mocks.downloadNative.mockResolvedValue(null);
      await open();
      await download("Auto declarations");

      expect(mocks.downloadTemplateFile).toHaveBeenCalledExactlyOnceWith(1);
      expect(mocks.downloadNative).toHaveBeenCalledExactlyOnceWith("auto-declarations.docx", blob);
      expect(mocks.toast).not.toHaveBeenCalled();
    });

    it("tells the admin where a native app saved the file", async () => {
      mocks.downloadTemplateFile.mockResolvedValue(new Blob());
      mocks.downloadNative.mockResolvedValue("Saved to Downloads");
      await open();
      await download("Auto declarations");

      expect(mocks.toast).toHaveBeenCalledExactlyOnceWith({
        severity: "success",
        summary: "Saved",
        detail: "Saved to Downloads",
        life: 4000,
      });
    });

    it("reports a download that fails", async () => {
      mocks.downloadTemplateFile.mockRejectedValue(new Error("Gone"));
      await open();
      await download("Auto declarations");

      expect(mocks.downloadNative).not.toHaveBeenCalled();
      expect(mocks.toast).toHaveBeenCalledExactlyOnceWith({
        severity: "error",
        summary: "Error",
        detail: "Could not download the template file",
        life: 3000,
      });
    });
  });

  describe("activating and deactivating", () => {
    it("deactivates a template and fetches the list again", async () => {
      await open();
      await toggle("Deactivate", "Auto declarations");

      expect(mocks.updateTemplate).toHaveBeenCalledExactlyOnceWith(1, { is_active: false });
      expect(mocks.toast).toHaveBeenCalledExactlyOnceWith({
        severity: "success",
        summary: "Template deactivated",
        detail: "Auto declarations",
        life: 3000,
      });
      expect(mocks.listTemplates).toHaveBeenCalledTimes(2);
      expect(names()).not.toContain("Auto declarations");
    });

    it("activates an inactive template", async () => {
      await open();
      await showInactive(true);
      await toggle("Activate", "Home certificate");

      expect(mocks.updateTemplate).toHaveBeenCalledExactlyOnceWith(5, { is_active: true });
      expect(mocks.toast).toHaveBeenCalledExactlyOnceWith({
        severity: "success",
        summary: "Template activated",
        detail: "Home certificate",
        life: 3000,
      });
      expect(cell(rowFor("Home certificate"), 5)).toBe("Active");
    });

    it("shows a built-in again once the template replacing it is deactivated", async () => {
      await open();
      expect(names()).not.toContain("Standard cancellation letter");

      await toggle("Deactivate", "Branded cancellation letter");

      expect(names()).toContain("Standard cancellation letter");
      expect(names()).not.toContain("Branded cancellation letter");
    });

    it("keeps the list and gives the server's reason when a change is refused", async () => {
      mocks.updateTemplate.mockRejectedValueOnce({
        response: { data: { message: "An active branded replacement already exists." } },
      });
      await open();
      await showInactive(true);
      const requests = mocks.listTemplates.mock.calls.length;
      await toggle("Deactivate", "Standard pink card");

      expect(mocks.toast).toHaveBeenCalledExactlyOnceWith({
        severity: "error",
        summary: "Error",
        detail: "An active branded replacement already exists.",
        life: 5000,
      });
      expect(mocks.listTemplates).toHaveBeenCalledTimes(requests);
      expect(names()).toHaveLength(6);
      expect(isDisabled(toggleButton("Deactivate", "Standard pink card"))).toBe(false);
    });

    it("falls back to a general message when the server gives no reason", async () => {
      mocks.updateTemplate.mockRejectedValueOnce({});
      await open();
      await toggle("Deactivate", "Auto declarations");

      expect(mocks.toast).toHaveBeenCalledExactlyOnceWith({
        severity: "error",
        summary: "Error",
        detail: "Could not update the template.",
        life: 5000,
      });
    });

    it("ignores a second change while one is running", async () => {
      const pending = deferred<RewriteDocumentTemplate>();
      mocks.updateTemplate.mockReturnValueOnce(pending.promise);
      await open();
      await toggleButton("Deactivate", "Auto declarations").trigger("click");

      expect(isDisabled(toggleButton("Deactivate", "Cargo change letter"))).toBe(true);
      // A disabled button swallows real clicks, so emit the click the way a keyboard or script could.
      const other = wrapper
        .findAllComponents(Button)
        .find((button) => button.attributes("aria-label") === "Deactivate Cargo change letter")!;
      other.vm.$emit("click");
      await flushPromises();
      expect(mocks.updateTemplate).toHaveBeenCalledOnce();

      pending.resolve({ ...autoDeclarations, is_active: false });
      await flushPromises();
      expect(isDisabled(toggleButton("Deactivate", "Cargo change letter"))).toBe(false);
    });
  });

  describe("uploading", () => {
    it("opens and closes the upload dialog", async () => {
      await open();
      expect(dialogProps().modelValue).toBe(false);

      await buttonByLabel("Upload template").trigger("click");
      expect(dialogProps().modelValue).toBe(true);

      wrapper.findComponent(UploadDialog).vm.$emit("update:modelValue", false);
      await flushPromises();
      expect(dialogProps().modelValue).toBe(false);
    });

    it("opens the new template to map its fields", async () => {
      await open();
      wrapper
        .findComponent(UploadDialog)
        .vm.$emit("created", template({ id: 12, name: "Fresh template" }));
      await flushPromises();

      expect(mocks.toast).toHaveBeenCalledExactlyOnceWith({
        severity: "success",
        summary: "Template uploaded",
        detail: "Map its fields to finish setting it up.",
        life: 4000,
      });
      expect(mocks.push).toHaveBeenCalledExactlyOnceWith(`${LIST_PATH}/12?tab=mappings`);
    });
  });

  describe("when the page is shown again", () => {
    function openKept() {
      const shown = ref(true);
      const Elsewhere = defineComponent({ render: () => h("p", "Elsewhere") });
      const Host = defineComponent({
        setup: () => () =>
          h(KeepAlive, null, {
            default: () => (shown.value ? h(PolicyRewriteDocumentTemplatesPage) : h(Elsewhere)),
          }),
      });
      wrapper = mount(Host, { global: globalOptions });
      return shown;
    }

    it("loads once on the first visit and again on every return", async () => {
      const shown = openKept();
      await flushPromises();
      expect(mocks.listTemplates).toHaveBeenCalledTimes(1);

      shown.value = false;
      await flushPromises();
      expect(mocks.listTemplates).toHaveBeenCalledTimes(1);

      shown.value = true;
      await flushPromises();
      expect(mocks.listTemplates).toHaveBeenCalledTimes(2);
    });

    it("shows what changed while the admin was away", async () => {
      const shown = openKept();
      await flushPromises();

      shown.value = false;
      await flushPromises();
      stored = [...stored, template({ id: 20, name: "Uploaded elsewhere" })];
      shown.value = true;
      await flushPromises();

      expect(names()).toContain("Uploaded elsewhere");
    });
  });
});
