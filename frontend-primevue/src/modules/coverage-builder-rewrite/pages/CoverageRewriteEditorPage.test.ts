import { afterEach, beforeEach, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Button from "primevue/button";
import Select from "primevue/select";
import type { ConfirmationOptions } from "primevue/confirmationoptions";
import Editor from "./CoverageRewriteEditorPage.vue";
import Renderer from "../components/CoverageRewriteRenderer.vue";
import { blankDraft, newField, newGroup, newSection } from "../services/definition";
import type {
  ComponentDraft,
  PublishedComponent,
  RewriteComponent,
} from "../services/coverageBuilderApi";

const mocks = vi.hoisted(() => ({
  route: { params: { id: "7" } },
  get: vi.fn(),
  create: vi.fn(),
  save: vi.fn(),
  publish: vi.fn(),
  published: vi.fn(),
  replace: vi.fn(),
  toast: vi.fn(),
  confirm: vi.fn(),
  leave: vi.fn(),
}));
vi.mock("vue-router", () => ({
  useRoute: () => mocks.route,
  useRouter: () => ({
    replace: mocks.replace,
    resolve: () => ({ href: "/coverage-builder-rewrite/preview" }),
  }),
  onBeforeRouteLeave: mocks.leave,
}));
vi.mock("primevue/usetoast", () => ({ useToast: () => ({ add: mocks.toast }) }));
vi.mock("primevue/useconfirm", () => ({ useConfirm: () => ({ require: mocks.confirm }) }));
vi.mock("../services/coverageBuilderApi", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../services/coverageBuilderApi")>()),
  coverageBuilderApi: {
    get: mocks.get,
    create: mocks.create,
    save: mocks.save,
    publish: mocks.publish,
    published: mocks.published,
  },
}));
let wrapper: VueWrapper;
let stored: RewriteComponent;
let frozen: PublishedComponent;
beforeEach(() => {
  vi.resetAllMocks();
  let time = Date.now();
  vi.spyOn(Date, "now").mockImplementation(() => ++time);
  vi.stubGlobal("matchMedia", () => ({
    matches: false,
    addEventListener() {},
    removeEventListener() {},
  }));
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      disconnect() {}
      unobserve() {}
    },
  );
  mocks.route.params.id = "7";
  const draft = blankDraft(),
    section = newSection(),
    group = newGroup();
  group.title = "Building";
  group.fields.push({ ...newField(), key: "limit", label: "Building value" });
  section.groups.push(group);
  draft.definition.sections.push(section);
  stored = {
    ...draft,
    name: "Property",
    id: 7,
    version: 1,
    published_version: 0,
    has_unpublished_changes: true,
    updated_at: "2026-11-10",
    updated_by: "Test",
    versions: [],
  };
  mocks.get.mockImplementation(async () => structuredClone(stored));
  mocks.save.mockImplementation(async (_id: number, version: number, payload: ComponentDraft) => {
    stored = { ...stored, ...JSON.parse(JSON.stringify(payload)), version: version + 1 };
    return structuredClone(stored);
  });
  mocks.create.mockImplementation(async (payload: ComponentDraft) => ({
    ...stored,
    ...JSON.parse(JSON.stringify(payload)),
  }));
  mocks.publish.mockImplementation(async () => {
    frozen = {
      ...JSON.parse(JSON.stringify(stored)),
      number: 1,
      published_at: "2026-11-10",
      published_by: "Test",
    };
    stored.published_version = 1;
    stored.version++;
    stored.has_unpublished_changes = false;
    stored.versions = [
      { number: 1, name: stored.name, published_at: frozen.published_at, published_by: "Test" },
    ];
    return structuredClone(stored);
  });
  mocks.published.mockImplementation(async () => structuredClone(frozen));
  mocks.confirm.mockImplementation((options: ConfirmationOptions) => options.accept?.());
});
afterEach(() => {
  wrapper?.unmount();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});
async function open() {
  wrapper = mount(Editor, {
    global: {
      plugins: [PrimeVue],
      stubs: { RouterLink: { template: "<a><slot /></a>" }, teleport: true },
    },
  });
  await flushPromises();
}
async function click(label: string) {
  const button = wrapper.findAllComponents(Button).find((b) => b.props("label") === label)!;
  expect(button.exists()).toBe(true);
  await button.trigger("click");
  await flushPromises();
}
it("loads a draft and saves label changes without changing field identity or binding", async () => {
  await open();
  const field = stored.definition.sections[0]!.groups[0]!.fields[0]!;
  await wrapper.find(`[aria-label="Edit ${field.label}"]`).trigger("click");
  await wrapper.find("#field-label").setValue("Replacement value");
  expect(wrapper.text()).toContain("Unsaved changes");
  await click("Save draft");
  expect(stored.definition.sections[0]!.groups[0]!.fields[0]).toMatchObject({
    id: field.id,
    key: field.key,
    label: "Replacement value",
  });
  expect(mocks.save).toHaveBeenCalledWith(
    7,
    1,
    expect.not.objectContaining({ answers: expect.anything() }),
  );
});
it("creates a blank independent draft and exposes structured section, group and field controls", async () => {
  mocks.route.params.id = "new";
  await open();
  await wrapper.find("#rewrite-name").setValue("New coverage");
  await click("Section");
  await click("Group");
  await click("Field");
  await wrapper.find("#field-label").setValue("Included");
  await wrapper.find("#field-key").setValue("included");
  await click("Save draft");
  expect(mocks.create).toHaveBeenCalledWith(
    expect.objectContaining({
      name: "New coverage",
      definition: expect.objectContaining({ schema_version: 1 }),
    }),
  );
  expect(mocks.replace).toHaveBeenCalledWith({
    name: "coverage-builder-rewrite-editor",
    params: { id: 7 },
  });
});
it("publishes only a saved draft, confirms publication and preserves a frozen history", async () => {
  await open();
  await wrapper.find("#rewrite-name").setValue("New name");
  expect(
    wrapper
      .findAllComponents(Button)
      .find((b) => b.props("label") === "Publish")!
      .attributes("disabled"),
  ).toBeDefined();
  await click("Save draft");
  await click("Publish");
  expect(mocks.publish).toHaveBeenCalledWith(7, 2);
  expect(mocks.confirm).toHaveBeenCalledWith(
    expect.objectContaining({ header: "Publish this component?" }),
  );
  await wrapper.find("#rewrite-name").setValue("Later name");
  await click("Versions");
  await click("Version 1");
  expect(wrapper.text()).toContain("New name");
  expect(wrapper.findAllComponents(Renderer).at(-1)!.props()).toMatchObject({
    readonly: true,
    design: true,
  });
  expect(frozen.name).toBe("New name");
});
it("keeps user edits visible on optimistic conflict and never silently reloads", async () => {
  await open();
  mocks.save.mockRejectedValue({
    type: "VERSION_CONFLICT",
    message: "Another editor saved changes. Reload before saving.",
  });
  await wrapper.find("#rewrite-name").setValue("My unsaved draft");
  await click("Save draft");
  expect(wrapper.text()).toContain("Another editor saved changes");
  expect((wrapper.find("#rewrite-name").element as HTMLInputElement).value).toBe(
    "My unsaved draft",
  );
  expect(mocks.get).toHaveBeenCalledTimes(1);
});
it("moves groups between columns without changing their field definitions", async () => {
  await open();
  await wrapper
    .findAll("button")
    .find((b) => b.text().startsWith("Building ·"))!
    .trigger("click");
  const select = wrapper
    .findAllComponents(Select)
    .find((s) => s.props("inputId") === "group-column")!;
  select.vm.$emit("update:modelValue", 2);
  await flushPromises();
  await click("Save draft");
  expect(stored.definition.sections[0]!.groups[0]).toMatchObject({
    column: 2,
    fields: [expect.objectContaining({ key: "limit" })],
  });
});
