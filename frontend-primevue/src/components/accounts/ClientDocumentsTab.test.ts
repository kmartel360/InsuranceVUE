import { afterEach, expect, it, vi } from "vite-plus/test";
import { flushPromises, shallowMount, type VueWrapper } from "@vue/test-utils";
import { defineComponent } from "vue";
import ClientDocumentsTab from "./ClientDocumentsTab.vue";
import ImportDocumentsDialog from "@/components/documents/ImportDocumentsDialog.vue";
import UploadDocumentDialog from "@/components/documents/UploadDocumentDialog.vue";
import DocumentCategoriesPage from "@/pages/admin/DocumentCategoriesPage.vue";

const mocks = vi.hoisted(() => ({
  list: vi.fn(),
  scan: vi.fn(),
  categories: vi.fn(),
  clientCategories: vi.fn(),
  push: vi.fn(),
}));
vi.mock("@/services/documentsApi", () => ({
  documentsApi: { list: mocks.list, scan: mocks.scan },
}));
vi.mock("primevue/usetoast", () => ({ useToast: () => ({ add: vi.fn() }) }));
vi.mock("primevue/useconfirm", () => ({ useConfirm: () => ({ require: vi.fn() }) }));
vi.mock("vue-router", () => ({
  useRoute: () => ({ params: {} }),
  useRouter: () => ({ push: mocks.push }),
}));
vi.mock("@/services/documentCategoriesApi", () => ({
  getAllCategories: mocks.categories,
  getClientDocumentCategories: mocks.clientCategories,
  createCategory: vi.fn(),
  updateCategory: vi.fn(),
  deleteCategory: vi.fn(),
  toggleCategoryActive: vi.fn(),
  reorderCategories: vi.fn(),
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
  expect(wrapper.findComponent(ImportDocumentsDialog).props()).toMatchObject({ policies: [] });
  expect(
    wrapper
      .findAllComponents({ name: "Column" })
      .some((column) => (column.props() as { header?: string }).header === "Policy"),
  ).toBe(false);
});

it("shows drop overlay on file drag and opens UploadDocumentDialog with dropped files", async () => {
  mocks.list.mockResolvedValue([]);
  wrapper = shallowMount(ClientDocumentsTab, {
    props: { customerCode: "123456" },
    global: {
      directives: { tooltip: () => {} },
      stubs: { DataTable: defineComponent({ template: "<div><slot /></div>" }) },
    },
  });
  await flushPromises();

  const dropzone = wrapper.find('[data-testid="account-documents-dropzone"]');
  await dropzone.trigger("dragenter", { dataTransfer: { types: ["Files"] } });
  expect(wrapper.find('[data-testid="account-documents-drop-overlay"]').exists()).toBe(true);

  const f1 = new File(["pdf"], "mvr.pdf", { type: "application/pdf" });
  const f2 = new File(["pdf"], "dash.pdf", { type: "application/pdf" });
  await dropzone.trigger("drop", { dataTransfer: { types: ["Files"], files: [f1, f2] } });

  expect(wrapper.find('[data-testid="account-documents-drop-overlay"]').exists()).toBe(false);
  const uploadDialog = wrapper.findComponent(UploadDocumentDialog);
  expect(uploadDialog.props("modelValue")).toBe(true);
  expect(uploadDialog.props("initialFiles")).toEqual([f1, f2]);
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

it("loads and filters document categories on DocumentCategoriesPage", async () => {
  mocks.categories.mockResolvedValue([
    {
      id: 1,
      name: "BINDER",
      description: "Binders",
      category_type: "client_document",
      requires_policy: true,
      sort_order: 1,
      is_active: true,
      document_count: 3,
    },
    {
      id: 2,
      name: "ARCHIVED",
      description: "Old",
      category_type: "general",
      requires_policy: false,
      sort_order: 2,
      is_active: false,
      document_count: 0,
    },
  ]);
  wrapper = shallowMount(DocumentCategoriesPage, {
    global: {
      directives: { tooltip: () => {} },
    },
  });
  await flushPromises();
  const vm = wrapper.vm as typeof wrapper.vm & {
    visibleCategories: Array<{ id: number; name: string }>;
  };
  expect(vm.visibleCategories.map((c) => c.name)).toEqual(["BINDER"]);
});
