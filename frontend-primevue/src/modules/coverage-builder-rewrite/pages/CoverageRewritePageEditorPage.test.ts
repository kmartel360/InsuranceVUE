import { afterEach, beforeEach, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import { KeepAlive, defineComponent, h } from "vue";
import { AxiosError } from "axios";
import PrimeVue from "primevue/config";
import Button from "primevue/button";
import Select from "primevue/select";
import type { ConfirmationOptions } from "primevue/confirmationoptions";
import Editor from "./CoverageRewritePageEditorPage.vue";
import PagePreview from "../components/CoverageRewritePagePreview.vue";
import Renderer from "../components/CoverageRewriteRenderer.vue";
import TestAccount from "../components/CoverageRewriteTestAccount.vue";
import type {
  ComponentSummary,
  CoverageDefinition,
  CoverageField,
  PublishedComponent,
  SourceContext,
} from "../services/coverageBuilderApi";
import { blankDraft, fieldsOf, newField, newGroup, newSection } from "../services/definition";
import type { PageAnswers, PreviewBlock } from "../services/pageDefinition";
import type {
  PageDraft,
  PagePlacement,
  PublishedPage,
  ResolvedComponent,
  RewritePage,
} from "../services/pagesApi";

const mocks = vi.hoisted(() => ({
  route: { params: { id: "7" } },
  get: vi.fn(),
  create: vi.fn(),
  save: vi.fn(),
  publish: vi.fn(),
  published: vi.fn(),
  list: vi.fn(),
  componentPublished: vi.fn(),
  sourceContext: vi.fn(),
  search: vi.fn(),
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
vi.mock("../services/pagesApi", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../services/pagesApi")>()),
  pagesApi: {
    get: mocks.get,
    create: mocks.create,
    save: mocks.save,
    publish: mocks.publish,
    published: mocks.published,
  },
}));
vi.mock("../services/coverageBuilderApi", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../services/coverageBuilderApi")>()),
  coverageBuilderApi: {
    list: mocks.list,
    published: mocks.componentPublished,
    sourceContext: mocks.sourceContext,
  },
}));
vi.mock("@/services/accountsApi", () => ({ accountsApi: { search: mocks.search } }));

const uuid = (n: number) => `00000000-0000-4000-8000-${String(n).padStart(12, "0")}`;
const P1 = uuid(1);
const P2 = uuid(2);
const AUDIT = { published_at: "2026-11-10", published_by: "Admin" };

function definitionOf(title: string, ...fields: Partial<CoverageField>[]): CoverageDefinition {
  const draft = blankDraft();
  const section = newSection();
  const group = newGroup();
  section.title = title;
  group.fields.push(...fields.map((field) => ({ ...newField(), ...field })));
  section.groups.push(group);
  draft.definition.sections.push(section);
  return draft.definition;
}
const catalogue: ComponentSummary[] = [
  { name: "Dwelling", published_version: 2 },
  { name: "Liability", published_version: 1 },
  { name: "Unfinished", published_version: 0 },
].map((item, index) => ({
  id: index + 1,
  description: "",
  version: item.published_version + 1,
  has_unpublished_changes: false,
  updated_at: "2026-11-10",
  updated_by: "Test",
  ...item,
}));
const versions: Record<string, PublishedComponent> = {
  "1@1": {
    number: 1,
    name: "Dwelling",
    description: "",
    ...AUDIT,
    definition: definitionOf("Dwelling v1", { id: "limit-id", key: "limit", label: "Limit" }),
  },
  "1@2": {
    number: 2,
    name: "Dwelling",
    description: "",
    ...AUDIT,
    definition: definitionOf("Dwelling v2", { id: "limit-id", key: "limit", label: "Limit" }),
  },
  "2@1": {
    number: 1,
    name: "Liability",
    description: "",
    ...AUDIT,
    definition: definitionOf("Liability v1", {
      id: "driver-id",
      key: "driver",
      label: "Driver",
      type: "member",
    }),
  },
};
const latestOf: Record<number, number> = { 1: 2, 2: 1 };
const placement = (id: string, key: string, componentId: number, version: number) => ({
  id,
  key,
  component_id: componentId,
  version,
});
function resolve(placements: PagePlacement[]): ResolvedComponent[] {
  return placements.flatMap((item) => {
    const pinned = versions[`${item.component_id}@${item.version}`];
    if (!pinned) return [];
    return [
      {
        placement_id: item.id,
        component_id: item.component_id,
        name: pinned.name,
        version: item.version,
        latest_version: latestOf[item.component_id] ?? item.version,
        update_available: (latestOf[item.component_id] ?? item.version) > item.version,
        definition: structuredClone(pinned.definition),
      },
    ];
  });
}
function pageRecord(overrides: Partial<RewritePage> = {}): RewritePage {
  const components = overrides.definition?.components ?? [placement(P1, "dwelling", 1, 1)];
  return {
    id: 7,
    name: "Property page",
    description: "",
    kind: "standard",
    version: 1,
    published_version: 0,
    has_unpublished_changes: true,
    placement_count: components.length,
    updated_at: "2026-11-10",
    updated_by: "Test",
    versions: [],
    definition: { schema_version: 1, components },
    components: resolve(components),
    published_placements: [],
    ...overrides,
  };
}
function failure(status: number, body: Record<string, unknown>) {
  return new AxiosError("Request failed", "ERR_BAD_REQUEST", undefined, undefined, {
    status,
    statusText: "",
    headers: {},
    config: {} as never,
    data: body,
  });
}
// The shared Axios interceptor rejects every 409 with the response body and a type, not the AxiosError.
function conflict(body: Record<string, unknown>) {
  return { type: "VERSION_CONFLICT", ...body };
}

let wrapper: VueWrapper;
let stored: RewritePage;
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
  stored = pageRecord();
  mocks.list.mockImplementation(async () => structuredClone(catalogue));
  mocks.componentPublished.mockImplementation(async (componentId: number, version: number) => {
    const found = versions[`${componentId}@${version}`];
    if (!found) throw failure(404, { success: false, error: "Not found", message: "Missing." });
    return structuredClone(found);
  });
  mocks.get.mockImplementation(async () => structuredClone(stored));
  mocks.save.mockImplementation(async (_id: number, version: number, payload: PageDraft) => {
    const draft = JSON.parse(JSON.stringify(payload)) as PageDraft;
    stored = {
      ...stored,
      ...draft,
      version: version + 1,
      placement_count: draft.definition.components.length,
      components: resolve(draft.definition.components),
    };
    return structuredClone(stored);
  });
  mocks.create.mockImplementation(async (payload: PageDraft) => {
    const draft = JSON.parse(JSON.stringify(payload)) as PageDraft;
    stored = pageRecord({ ...draft, id: 9, definition: draft.definition });
    return structuredClone(stored);
  });
  mocks.publish.mockImplementation(async () => {
    const number = stored.published_version + 1;
    stored = {
      ...stored,
      version: stored.version + 1,
      published_version: number,
      has_unpublished_changes: false,
      versions: [{ number, name: stored.name, ...AUDIT }],
      published_placements: stored.definition.components.map(({ id, key, component_id }) => ({
        id,
        key,
        component_id,
      })),
    };
    return structuredClone(stored);
  });
  mocks.confirm.mockImplementation((options: ConfirmationOptions) => options.accept?.());
});
afterEach(() => {
  wrapper?.unmount();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

async function open(attachTo?: HTMLElement) {
  wrapper = mount(Editor, {
    ...(attachTo ? { attachTo } : {}),
    global: {
      plugins: [PrimeVue],
      stubs: { RouterLink: { template: "<a><slot /></a>" }, teleport: true },
    },
  });
  await flushPromises();
}
const button = (label: string) =>
  wrapper.findAllComponents(Button).find((item) => item.props("label") === label)!;
const disabled = (label: string) => button(label).attributes("disabled") !== undefined;
async function click(label: string) {
  const target = button(label);
  expect(target.exists()).toBe(true);
  await target.trigger("click");
  await flushPromises();
}
const select = (inputId: string) =>
  wrapper.findAllComponents(Select).find((item) => item.props("inputId") === inputId)!;
const picker = () => select("page-add-component");
const preview = () => wrapper.findComponent(PagePreview);
const propsOf = <T>(found: { props(): unknown }) => found.props() as T;
const previewProps = () =>
  propsOf<{ blocks: PreviewBlock[]; modelValue: PageAnswers; context: SourceContext | null }>(
    preview(),
  );
const blocks = () => previewProps().blocks;
const keyInputs = () => wrapper.findAll<HTMLInputElement>('input[id^="placement-key-"]');
const keys = () => keyInputs().map((input) => input.element.value);
async function addComponent(componentId: number) {
  picker().vm.$emit("update:modelValue", componentId);
  await flushPromises();
}

it("loads a saved page with its pinned components and flags newer versions", async () => {
  await open();
  expect((wrapper.find("#page-name").element as HTMLInputElement).value).toBe("Property page");
  expect(keys()).toEqual(["dwelling"]);
  expect(wrapper.text()).toContain("Saved draft");
  expect(wrapper.text()).toContain("v1");
  expect(wrapper.text()).toContain("Version 2 is available.");
  expect(blocks()).toEqual([
    expect.objectContaining({ id: P1, key: "dwelling", title: "Dwelling" }),
  ]);
  expect(blocks()[0]!.definition.sections[0]!.title).toBe("Dwelling v1");
  expect(mocks.get).toHaveBeenCalledWith(7);
  expect(mocks.list).toHaveBeenCalledOnce();
});

it("moves a placement to a newer version only when asked and resets its test answers", async () => {
  await open();
  preview().vm.$emit("update:modelValue", { [P1]: { "limit-id": 5000 } });
  await flushPromises();
  expect(previewProps().modelValue).toEqual({ [P1]: { "limit-id": 5000 } });

  await click("Update to v2");
  expect(mocks.componentPublished).toHaveBeenCalledWith(1, 2);
  expect(wrapper.text()).not.toContain("Version 2 is available.");
  expect(wrapper.text()).toContain("Unsaved changes");
  expect(wrapper.find('[role="status"]').text()).toBe("Dwelling updated to version 2.");
  expect(blocks()[0]!.definition.sections[0]!.title).toBe("Dwelling v2");
  expect(previewProps().modelValue).toEqual({ [P1]: {} });

  await click("Save draft");
  expect(mocks.save).toHaveBeenCalledWith(7, 1, {
    name: "Property page",
    description: "",
    kind: "standard",
    definition: { schema_version: 1, components: [placement(P1, "dwelling", 1, 2)] },
  });
  expect(wrapper.text()).toContain("Saved draft");
});

it("offers only unplaced published components and suggests keys that avoid published ones", async () => {
  stored = pageRecord({
    published_placements: [{ id: uuid(99), key: "liability", component_id: 2 }],
  });
  await open();
  expect((picker().props("options") as ComponentSummary[]).map((item) => item.name)).toEqual([
    "Liability",
  ]);
  expect(wrapper.text()).toContain("1 unpublished component isn't listed.");

  await addComponent(2);
  expect(keys()).toEqual(["dwelling", "liability_2"]);
  expect(mocks.componentPublished).toHaveBeenCalledWith(2, 1);
  expect(wrapper.find('[role="status"]').text()).toBe("Added Liability.");
  expect(picker().props("modelValue")).toBeNull();
  expect(picker().props("options")).toEqual([]);
  expect(blocks().map((block) => block.key)).toEqual(["dwelling", "liability_2"]);
});

it("checks keys while typing and shows server messages beside the placement", async () => {
  await open();
  await keyInputs()[0]!.setValue("Bad Key");
  expect(wrapper.text()).toContain("Start with a lowercase letter");
  expect(disabled("Save draft")).toBe(true);

  await keyInputs()[0]!.setValue("dwelling_v2");
  expect(wrapper.text()).not.toContain("Start with a lowercase letter");
  mocks.save.mockRejectedValueOnce(
    conflict({
      success: false,
      error: "Conflict",
      message: "Published placement identities cannot be reassigned.",
      details: { [P1]: "A published placement's key and component are immutable." },
    }),
  );
  await click("Save draft");
  expect(wrapper.text()).toContain("See the highlighted components.");
  expect(wrapper.find(`#placement-error-${P1}`).text()).toContain("immutable");
  expect(wrapper.text()).toContain("Unsaved changes");

  await keyInputs()[0]!.setValue("dwelling_v3");
  expect(wrapper.find(`#placement-error-${P1}`).exists()).toBe(false);
});

it("rejects a repeated key before it reaches the server", async () => {
  stored = pageRecord({
    definition: {
      schema_version: 1,
      components: [placement(P1, "dwelling", 1, 1), placement(P2, "liability", 2, 1)],
    },
  });
  await open();
  await keyInputs()[1]!.setValue("dwelling");
  expect(wrapper.find(`#placement-error-${P2}`).text()).toContain("already uses this key");
  expect(disabled("Save draft")).toBe(true);
});

it("reorders and removes components while keeping the preview in the same order", async () => {
  stored = pageRecord({
    definition: {
      schema_version: 1,
      components: [placement(P1, "dwelling", 1, 1), placement(P2, "liability", 2, 1)],
    },
  });
  const host = document.createElement("div");
  document.body.append(host);
  await open(host);
  expect(keys()).toEqual(["dwelling", "liability"]);
  expect(wrapper.find(`#placement-${P1}-up`).attributes("disabled")).toBeDefined();
  expect(wrapper.find(`#placement-${P2}-down`).attributes("disabled")).toBeDefined();

  preview().vm.$emit("update:modelValue", { [P1]: { "limit-id": 1 }, [P2]: {} });
  await wrapper.find(`#placement-${P2}-up`).trigger("click");
  await flushPromises();
  expect(keys()).toEqual(["liability", "dwelling"]);
  expect(blocks().map((block) => block.id)).toEqual([P2, P1]);
  expect(wrapper.find('[role="status"]').text()).toBe("Liability moved to position 1 of 2.");
  expect(document.activeElement?.id).toBe(`placement-${P2}-down`);

  await wrapper.find('[aria-label="Remove Dwelling"]').trigger("click");
  expect(keys()).toEqual(["liability"]);
  expect(previewProps().modelValue).toEqual({ [P2]: {} });
  expect(wrapper.text()).toContain("Unsaved changes");
  host.remove();
});

it("moves focus to the next row's remove button when a component is removed", async () => {
  stored = pageRecord({
    definition: {
      schema_version: 1,
      components: [placement(P1, "dwelling", 1, 1), placement(P2, "liability", 2, 1)],
    },
  });
  const host = document.createElement("div");
  document.body.append(host);
  await open(host);

  await wrapper.find(`#placement-${P1}-remove`).trigger("click");
  await flushPromises();
  expect(keys()).toEqual(["liability"]);
  expect(wrapper.find('[role="status"]').text()).toBe("Removed Dwelling.");
  expect(document.activeElement?.id).toBe(`placement-${P2}-remove`);
  host.remove();
});

it("falls back to the previous row, then the picker, when the last rows are removed", async () => {
  stored = pageRecord({
    definition: {
      schema_version: 1,
      components: [placement(P1, "dwelling", 1, 1), placement(P2, "liability", 2, 1)],
    },
  });
  const host = document.createElement("div");
  document.body.append(host);
  await open(host);

  await wrapper.find(`#placement-${P2}-remove`).trigger("click");
  await flushPromises();
  expect(document.activeElement?.id).toBe(`placement-${P1}-remove`);

  await wrapper.find(`#placement-${P1}-remove`).trigger("click");
  await flushPromises();
  expect(keys()).toEqual([]);
  expect(document.activeElement?.id).toBe("page-add-component");
  host.remove();
});

it("locks the key of a published placement and the page type", async () => {
  stored = pageRecord({
    kind: "specialty",
    published_version: 1,
    has_unpublished_changes: false,
    versions: [{ number: 1, name: "Property page", ...AUDIT }],
    published_placements: [{ id: P1, key: "dwelling", component_id: 1 }],
  });
  await open();
  expect(keyInputs()[0]!.attributes("disabled")).toBeDefined();
  expect(wrapper.text()).toContain("Locked because a published version uses this key.");
  expect(select("page-kind").props("disabled")).toBe(true);
  expect(wrapper.text()).toContain("Fixed once published.");
  expect(disabled("Publish")).toBe(true);
});

it("lets staff choose the page type until the first publish", async () => {
  await open();
  expect(select("page-kind").props("disabled")).toBe(false);
  select("page-kind").vm.$emit("update:modelValue", "specialty");
  await flushPromises();
  expect(wrapper.text()).toContain("Offered by forms.");
  await click("Save draft");
  expect(mocks.save).toHaveBeenCalledWith(7, 1, expect.objectContaining({ kind: "specialty" }));
});

it("creates a new draft with an explicit payload and then opens its editor route", async () => {
  mocks.route.params.id = "new";
  await open();
  expect(wrapper.text()).toContain("New draft");
  expect(wrapper.text()).toContain("Add a component to preview the page.");
  expect(disabled("Publish")).toBe(true);
  expect(disabled("Save draft")).toBe(true);

  await wrapper.find("#page-name").setValue("Home page");
  await addComponent(1);
  await click("Save draft");
  expect(mocks.create).toHaveBeenCalledWith({
    name: "Home page",
    description: "",
    kind: "standard",
    definition: {
      schema_version: 1,
      components: [{ id: expect.any(String), key: "dwelling", component_id: 1, version: 2 }],
    },
  });
  expect(mocks.replace).toHaveBeenCalledWith({
    name: "coverage-builder-rewrite-page-editor",
    params: { id: 9 },
  });
});

it("publishes the saved draft after confirmation and then locks its identities", async () => {
  await open();
  expect(disabled("Publish")).toBe(false);
  await wrapper.find("#page-name").setValue("Renamed");
  expect(disabled("Publish")).toBe(true);
  await click("Save draft");

  await click("Publish");
  expect(mocks.confirm).toHaveBeenCalledWith(
    expect.objectContaining({
      header: "Publish this page?",
      message: expect.stringContaining("does not attach the page to any form or policy"),
    }),
  );
  expect(mocks.publish).toHaveBeenCalledWith(7, 2);
  expect(mocks.toast).toHaveBeenCalledWith(
    expect.objectContaining({ summary: "Version 1 published" }),
  );
  expect(keyInputs()[0]!.attributes("disabled")).toBeDefined();
  expect(disabled("Versions")).toBe(false);
  expect(disabled("Publish")).toBe(true);
});

it("asks staff to reload when the page changed after it was opened", async () => {
  await open();
  await wrapper.find("#page-name").setValue("My edit");
  mocks.save.mockRejectedValueOnce(
    conflict({
      success: false,
      error: "Version conflict",
      message: "This page changed in another session. Reload the saved draft before continuing.",
      details: { current_version: 3, provided_version: 1 },
    }),
  );
  await click("Save draft");
  expect(wrapper.text()).toContain("Choose Reload saved");
  expect(wrapper.text()).toContain("Unsaved changes");

  await click("Reload saved");
  expect(mocks.confirm).toHaveBeenCalledWith(
    expect.objectContaining({ header: "Reload saved draft?" }),
  );
  expect(mocks.get).toHaveBeenCalledTimes(2);
  expect((wrapper.find("#page-name").element as HTMLInputElement).value).toBe("Property page");
  expect(wrapper.text()).toContain("Saved draft");
});

it("shows a published version's components read-only with their keys", async () => {
  stored = pageRecord({
    published_version: 1,
    has_unpublished_changes: false,
    versions: [{ number: 1, name: "Property page", ...AUDIT }],
    published_placements: [{ id: P1, key: "dwelling", component_id: 1 }],
  });
  const snapshot: PublishedPage = {
    number: 1,
    name: "Property page",
    description: "Frozen copy",
    kind: "standard",
    ...AUDIT,
    definition: stored.definition,
    components: stored.components,
  };
  mocks.published.mockResolvedValue(snapshot);
  await open();
  await click("Versions");
  await click("Version 1");
  expect(mocks.published).toHaveBeenCalledWith(7, 1);
  const renderer = wrapper
    .findAllComponents(Renderer)
    .find((item) => propsOf<{ readonly: boolean }>(item).readonly)!;
  expect(propsOf<{ definition: CoverageDefinition }>(renderer).definition.sections[0]!.title).toBe(
    "Dwelling v1",
  );
  expect(wrapper.text()).toContain("Dwelling · v1 · dwelling");
  expect(wrapper.text()).toContain("Regular page · Published by Admin");
  expect(wrapper.text()).toContain("Frozen copy");
});

it("offers a test account only while a component reads account data", async () => {
  await open();
  expect(wrapper.findComponent(TestAccount).exists()).toBe(false);

  await addComponent(2);
  expect(wrapper.findComponent(TestAccount).exists()).toBe(true);
  const added = blocks()[1]!;
  const picker = fieldsOf(added.definition).find((field) => field.type === "member")!;
  preview().vm.$emit("update:modelValue", {
    [P1]: { "limit-id": 1 },
    [added.id]: { [picker.id]: 4 },
  });
  await flushPromises();

  const context = { account: { customer_code: "C1", name: "Acme" }, members: [] };
  wrapper
    .findComponent(TestAccount)
    .vm.$emit("update:modelValue", context as unknown as SourceContext);
  await flushPromises();
  expect(previewProps().context).toEqual(context);
  expect(previewProps().modelValue).toEqual({ [P1]: { "limit-id": 1 }, [added.id]: {} });

  await wrapper.find('[aria-label="Remove Liability"]').trigger("click");
  expect(wrapper.findComponent(TestAccount).exists()).toBe(false);
  expect(previewProps().context).toBeNull();
});

it("explains when a pinned version cannot be loaded and lets staff retry", async () => {
  stored = pageRecord({ components: [] });
  mocks.componentPublished.mockRejectedValueOnce(
    failure(404, { success: false, error: "Not found", message: "That version is gone." }),
  );
  await open();
  expect(wrapper.text()).toContain("This component version could not be loaded");
  expect(wrapper.text()).toContain("The preview appears once the components have loaded.");
  expect(preview().exists()).toBe(false);

  await click("Retry");
  expect(wrapper.text()).not.toContain("could not be loaded");
  expect(blocks()).toHaveLength(1);
});

it("asks before leaving or closing with unsaved changes", async () => {
  await open();
  const guard = mocks.leave.mock.calls[0]![0] as () => boolean | Promise<boolean>;
  const closing = () => {
    const event = new Event("beforeunload", { cancelable: true });
    window.dispatchEvent(event);
    return event.defaultPrevented;
  };
  expect(guard()).toBe(true);
  expect(closing()).toBe(false);

  await wrapper.find("#page-name").setValue("Changed");
  expect(closing()).toBe(true);
  mocks.confirm.mockImplementationOnce((options: ConfirmationOptions) => options.reject?.());
  await expect(guard()).resolves.toBe(false);
  mocks.confirm.mockImplementationOnce((options: ConfirmationOptions) => options.accept?.());
  await expect(guard()).resolves.toBe(true);
});

it("starts blank again when the cached new-page editor is reopened", async () => {
  mocks.route.params.id = "new";
  const Host = defineComponent({
    props: { show: { type: Boolean, default: true } },
    setup: (props) => () => h(KeepAlive, null, props.show ? [h(Editor)] : []),
  });
  wrapper = mount(Host, {
    global: {
      plugins: [PrimeVue],
      stubs: { RouterLink: { template: "<a><slot /></a>" }, teleport: true },
    },
  });
  await flushPromises();
  await wrapper.find("#page-name").setValue("Home page");
  await addComponent(1);
  await click("Save draft");
  expect(mocks.create).toHaveBeenCalledOnce();
  expect(wrapper.text()).toContain("Saved draft");

  await wrapper.setProps({ show: false });
  await wrapper.setProps({ show: true });
  await flushPromises();
  expect((wrapper.find("#page-name").element as HTMLInputElement).value).toBe("");
  expect(keys()).toEqual([]);
  expect(wrapper.text()).toContain("New draft");
  expect(mocks.list).toHaveBeenCalledTimes(2);
});
