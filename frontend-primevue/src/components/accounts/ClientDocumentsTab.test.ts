import { afterEach, expect, it, vi } from "vite-plus/test";
import { flushPromises, shallowMount, type VueWrapper } from "@vue/test-utils";
import { defineComponent } from "vue";
import ClientDocumentsTab from "./ClientDocumentsTab.vue";
import GenerateDocumentDialog from "@/components/documents/GenerateDocumentDialog.vue";
import ImportDocumentsDialog from "@/components/documents/ImportDocumentsDialog.vue";
import TemplateWizardDialog from "@/components/templates/TemplateWizardDialog.vue";
import TemplateFieldMappingPage from "@/modules/document-templates/pages/TemplateFieldMappingPage.vue";
import DocumentTemplatesPage from "@/modules/document-templates/pages/DocumentTemplatesPage.vue";
import type { DocumentTemplate } from "@/services/templateApi";

const mocks = vi.hoisted(() => ({
  list: vi.fn(),
  scan: vi.fn(),
  template: vi.fn(),
  templates: vi.fn(),
  tables: vi.fn(),
  fields: vi.fn(),
  categories: vi.fn(),
  upload: vi.fn(),
  replace: vi.fn(),
  push: vi.fn(),
}));
vi.mock("@/services/documentsApi", () => ({
  documentsApi: { list: mocks.list, scan: mocks.scan },
}));
vi.mock("primevue/usetoast", () => ({ useToast: () => ({ add: vi.fn() }) }));
vi.mock("primevue/useconfirm", () => ({ useConfirm: () => ({ require: vi.fn() }) }));
vi.mock("vue-router", () => ({
  useRoute: () => ({ params: { id: "9" } }),
  useRouter: () => ({ replace: mocks.replace, push: mocks.push }),
}));
vi.mock("@/services/templateApi", async (importOriginal) => {
  const original = await importOriginal<typeof import("@/services/templateApi")>();
  return {
    ...original,
    templateApi: {
      ...original.templateApi,
      get: mocks.template,
      list: mocks.templates,
      getAvailableTables: mocks.tables,
      getTableFields: mocks.fields,
      upload: mocks.upload,
    },
  };
});
vi.mock("@/services/documentCategoriesApi", () => ({
  getAllCategories: mocks.categories,
}));

let wrapper: VueWrapper | undefined;
afterEach(() => {
  wrapper?.unmount();
  vi.resetAllMocks();
});

it("retains account document actions without passing legacy policies into their dialogs", async () => {
  mocks.list.mockResolvedValue([]);
  wrapper = shallowMount(ClientDocumentsTab, {
    props: { customerCode: "123456" },
    global: {
      directives: { tooltip: () => {} },
      stubs: { DataTable: defineComponent({ template: "<div><slot /></div>" }) },
    },
  });
  await flushPromises();
  expect(mocks.list).toHaveBeenCalledExactlyOnceWith("123456");
  const generation = wrapper.findComponent(GenerateDocumentDialog);
  expect(generation.props()).toMatchObject({ clientCode: "123456", policies: [] });
  expect(wrapper.findComponent(ImportDocumentsDialog).props()).toMatchObject({ policies: [] });
  expect(
    wrapper
      .findAllComponents({ name: "Column" })
      .some((column) => (column.props() as { header?: string }).header === "Policy"),
  ).toBe(false);
});

it("offers account templates but not templates that require a legacy policy", () => {
  wrapper = shallowMount(GenerateDocumentDialog, { props: { clientCode: "123456" } });
  const vm = wrapper.vm as typeof wrapper.vm & {
    templates: DocumentTemplate[];
    filteredTemplates: DocumentTemplate[];
  };
  vm.templates = [
    { id: 1, name: "Account letter", requires_policy: false } as DocumentTemplate,
    { id: 2, name: "Policy letter", requires_policy: true } as DocumentTemplate,
    {
      id: 3,
      name: "Old coverage letter",
      requires_policy: false,
      coverage_template_id: 4,
    } as DocumentTemplate,
    {
      id: 4,
      name: "Unflagged policy letter",
      requires_policy: false,
      field_mappings: { database_fields: [{ source_table: "policy" }] },
    } as DocumentTemplate,
  ];
  expect(vm.filteredTemplates.map((template) => template.id)).toEqual([1]);
});

it("does not silently assign filesystem imports to suggested legacy policies", async () => {
  mocks.scan.mockResolvedValue({ files: [{ file_path: "/scanned/file.pdf", policy_id: 42 }] });
  wrapper = shallowMount(ImportDocumentsDialog, { props: { clientCode: "123456" } });
  const vm = wrapper.vm as typeof wrapper.vm & {
    scan: () => Promise<void>;
    assignments: Record<string, { policy_id: number | null }>;
  };
  await vm.scan();
  expect(vm.assignments["/scanned/file.pdf"].policy_id).toBeNull();
});

it("uploads general templates with no legacy policy requirements or hooks", async () => {
  const file = new File(["template"], "account.docx");
  mocks.upload.mockResolvedValue({ id: 9 });
  wrapper = shallowMount(TemplateWizardDialog);
  const vm = wrapper.vm as typeof wrapper.vm & {
    selectedFile: File | null;
    templateName: string;
    category: string;
    handleUpload: () => Promise<void>;
  };
  vm.selectedFile = file;
  vm.templateName = "Account letter";
  vm.category = "General";
  await vm.handleUpload();
  expect(mocks.upload).toHaveBeenCalledExactlyOnceWith(
    file,
    expect.objectContaining({
      requires_policy: false,
      show_coverages: false,
      policy_type: null,
      template_purpose: null,
    }),
  );
  expect(mocks.push).toHaveBeenCalledWith({
    name: "admin-template-field-mapping",
    params: { id: 9 },
  });
});

it("limits general template administration to account templates", async () => {
  mocks.categories.mockResolvedValue([]);
  mocks.templates.mockResolvedValue([
    { id: 1, requires_policy: false },
    { id: 2, requires_policy: true },
  ]);
  wrapper = shallowMount(DocumentTemplatesPage);
  await flushPromises();
  const vm = wrapper.vm as typeof wrapper.vm & { templates: DocumentTemplate[] };
  expect(vm.templates.map((template) => template.id)).toEqual([1]);
});

it("limits account field choices and suggestions to shared sources", async () => {
  mocks.template.mockResolvedValue({
    id: 9,
    requires_policy: false,
    field_mappings: {
      database_fields: [],
      custom_fields: [],
      extracted_variables: ["account_name"],
    },
  });
  mocks.tables.mockResolvedValue([
    { name: "client", label: "Account" },
    { name: "policy", label: "Policy" },
    { name: "home_coverage", label: "Home" },
  ]);
  mocks.fields.mockResolvedValue([{ name: "name", label: "Account name" }]);
  wrapper = shallowMount(TemplateFieldMappingPage);
  await flushPromises();
  const vm = wrapper.vm as typeof wrapper.vm & {
    availableTables: { name: string }[];
    databaseFields: { source_table: string }[];
    suggestAllMappings: () => Promise<void>;
  };
  expect(vm.availableTables.map((table) => table.name)).toEqual(["client"]);
  await vm.suggestAllMappings();
  expect(mocks.fields).toHaveBeenCalledExactlyOnceWith("client", 9);
  expect(vm.databaseFields.map((field) => field.source_table)).toEqual(["client"]);
});

it("redirects old policy-template mappings without treating their IDs as rewrite template IDs", async () => {
  mocks.template.mockResolvedValue({ id: 9, requires_policy: true });
  mocks.tables.mockResolvedValue([]);
  wrapper = shallowMount(TemplateFieldMappingPage);
  await flushPromises();
  expect(mocks.replace).toHaveBeenCalledExactlyOnceWith("/admin/policy-rewrite/document-templates");
  expect(mocks.fields).not.toHaveBeenCalled();
});
