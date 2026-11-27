import { afterEach, beforeEach, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import { KeepAlive, defineComponent, h, nextTick } from "vue";
import { AxiosError } from "axios";
import PrimeVue from "primevue/config";
import Button from "primevue/button";
import Select from "primevue/select";
import type { ConfirmationOptions } from "primevue/confirmationoptions";
import Editor from "./CoverageRewriteFormEditorPage.vue";
import FormPreview from "../components/CoverageRewriteFormPreview.vue";
import PagePreview from "../components/CoverageRewritePagePreview.vue";
import TestAccount from "../components/CoverageRewriteTestAccount.vue";
import type {
  CoverageDefinition,
  CoverageField,
  SourceContext,
} from "../services/coverageBuilderApi";
import { blankDraft, fieldsOf, newField, newGroup, newSection } from "../services/definition";
import type {
  FormDefinition,
  FormDraft,
  FormPlacement,
  PublishedForm,
  ResolvedPage,
  RewriteForm,
} from "../services/formsApi";
import type { PageAnswers, PreviewBlock } from "../services/pageDefinition";
import type { PageKind, PageSummary, PublishedPage } from "../services/pagesApi";

const mocks = vi.hoisted(() => ({
  route: { params: { id: "7" } },
  get: vi.fn(),
  create: vi.fn(),
  save: vi.fn(),
  publish: vi.fn(),
  formVersion: vi.fn(),
  pages: vi.fn(),
  pageVersion: vi.fn(),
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
vi.mock("../services/formsApi", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../services/formsApi")>()),
  formsApi: {
    get: mocks.get,
    create: mocks.create,
    save: mocks.save,
    publish: mocks.publish,
    published: mocks.formVersion,
  },
}));
vi.mock("../services/pagesApi", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../services/pagesApi")>()),
  pagesApi: { list: mocks.pages, published: mocks.pageVersion },
}));
vi.mock("../services/coverageBuilderApi", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../services/coverageBuilderApi")>()),
  coverageBuilderApi: { sourceContext: mocks.sourceContext },
}));
vi.mock("@/services/accountsApi", () => ({ accountsApi: { search: mocks.search } }));

const uuid = (n: number) => `00000000-0000-4000-8000-${String(n).padStart(12, "0")}`;
const F1 = uuid(1);
const F2 = uuid(2);
const S1 = uuid(3);
const S2 = uuid(4);
const AUDIT = { published_at: "2026-11-10", published_by: "Admin" };
const PAGES = "form-pages-heading";
const SPECIALTY = "form-specialty-heading";
const PAGE_PICKER = "form-add-page";
const SPECIALTY_PICKER = "form-add-specialty";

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

// The components each page version holds. Property and Flood share Dwelling on purpose.
interface Piece {
  componentId: number;
  name: string;
  fields: Partial<CoverageField>[];
}
const dwelling: Piece = {
  componentId: 1,
  name: "Dwelling",
  fields: [{ id: "limit-id", key: "limit", label: "Limit" }],
};
const outbuildings: Piece = {
  componentId: 4,
  name: "Outbuildings",
  fields: [{ id: "shed-id", key: "shed", label: "Shed" }],
};
const driver: Piece = {
  componentId: 2,
  name: "Driver",
  fields: [{ id: "driver-id", key: "driver", label: "Driver", type: "member" }],
};
const water: Piece = {
  componentId: 5,
  name: "Water",
  fields: [{ id: "water-id", key: "water", label: "Water" }],
};
const pageVersions: Record<string, { name: string; kind: PageKind; pieces: Piece[] }> = {
  "1@1": { name: "Property", kind: "standard", pieces: [dwelling] },
  "1@2": { name: "Property", kind: "standard", pieces: [dwelling, outbuildings] },
  "2@1": { name: "Liability", kind: "standard", pieces: [driver] },
  "3@1": { name: "Water damage", kind: "specialty", pieces: [water] },
  "4@1": { name: "Flood", kind: "specialty", pieces: [dwelling] },
};
const latestOf: Record<number, number> = { 1: 2, 2: 1, 3: 1, 4: 1 };
const entries: { id: number; name: string; kind: PageKind; published_version: number }[] = [
  { id: 1, name: "Property", kind: "standard", published_version: 2 },
  { id: 2, name: "Liability", kind: "standard", published_version: 1 },
  { id: 3, name: "Water damage", kind: "specialty", published_version: 1 },
  { id: 4, name: "Flood", kind: "specialty", published_version: 1 },
  { id: 5, name: "Unfinished", kind: "standard", published_version: 0 },
];
const library: PageSummary[] = entries.map((item) => ({
  description: "",
  version: item.published_version + 1,
  has_unpublished_changes: false,
  placement_count: 1,
  updated_at: "2026-11-10",
  updated_by: "Test",
  versions: [],
  ...item,
}));

const blockId = (pageId: number, index: number) => uuid(1000 + pageId * 10 + index);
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
function publishedPage(pageId: number, version: number): PublishedPage {
  const found = pageVersions[`${pageId}@${version}`];
  if (!found)
    throw failure(404, { success: false, error: "Not found", message: "That version is gone." });
  return {
    number: version,
    name: found.name,
    description: "",
    kind: found.kind,
    ...AUDIT,
    definition: {
      schema_version: 1,
      components: found.pieces.map((item, index) => ({
        id: blockId(pageId, index),
        key: item.name.toLowerCase(),
        component_id: item.componentId,
        version: 1,
      })),
    },
    components: found.pieces.map((item, index) => ({
      placement_id: blockId(pageId, index),
      component_id: item.componentId,
      name: item.name,
      version: 1,
      latest_version: 1,
      update_available: false,
      definition: definitionOf(item.name, ...item.fields),
    })),
  };
}
function resolvePages(placements: FormPlacement[]): ResolvedPage[] {
  return placements.flatMap((item) => {
    const found = pageVersions[`${item.page_id}@${item.version}`];
    if (!found) return [];
    const latest = latestOf[item.page_id] ?? item.version;
    return [
      {
        placement_id: item.id,
        page_id: item.page_id,
        name: found.name,
        kind: found.kind,
        version: item.version,
        latest_version: latest,
        update_available: latest > item.version,
        components: found.pieces.map(({ componentId, name }) => ({
          component_id: componentId,
          name,
          version: 1,
        })),
      },
    ];
  });
}
const placement = (id: string, key: string, pageId: number, version = 1): FormPlacement => ({
  id,
  key,
  page_id: pageId,
  version,
});
const formDefinition = (
  pages: FormPlacement[] = [],
  specialty: FormPlacement[] = [],
): FormDefinition => ({ schema_version: 1, pages, specialty_pages: specialty });
function formRecord(overrides: Partial<RewriteForm> = {}): RewriteForm {
  const definition = overrides.definition ?? formDefinition([placement(F1, "property", 1)]);
  return {
    id: 7,
    name: "Home form",
    description: "",
    version: 1,
    published_version: 0,
    has_unpublished_changes: true,
    page_count: definition.pages.length,
    specialty_count: definition.specialty_pages.length,
    updated_at: "2026-11-10",
    updated_by: "Test",
    versions: [],
    definition,
    pages: resolvePages([...definition.pages, ...definition.specialty_pages]),
    published_placements: [],
    ...overrides,
  };
}
function publishedRecord(overrides: Partial<RewriteForm> = {}) {
  return formRecord({
    published_version: 1,
    has_unpublished_changes: false,
    versions: [{ number: 1, name: "Home form", ...AUDIT }],
    published_placements: [{ id: F1, key: "property", page_id: 1 }],
    ...overrides,
  });
}

let wrapper: VueWrapper;
let stored: RewriteForm;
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
  stored = formRecord();
  mocks.pages.mockImplementation(async () => structuredClone(library));
  mocks.pageVersion.mockImplementation(async (pageId: number, version: number) =>
    structuredClone(publishedPage(pageId, version)),
  );
  mocks.get.mockImplementation(async () => structuredClone(stored));
  mocks.save.mockImplementation(async (_id: number, version: number, payload: FormDraft) => {
    const draft = JSON.parse(JSON.stringify(payload)) as FormDraft;
    stored = {
      ...stored,
      ...draft,
      version: version + 1,
      has_unpublished_changes: true,
      page_count: draft.definition.pages.length,
      specialty_count: draft.definition.specialty_pages.length,
      pages: resolvePages([...draft.definition.pages, ...draft.definition.specialty_pages]),
    };
    return structuredClone(stored);
  });
  mocks.create.mockImplementation(async (payload: FormDraft) => {
    const draft = JSON.parse(JSON.stringify(payload)) as FormDraft;
    stored = formRecord({ ...draft, id: 9 });
    return structuredClone(stored);
  });
  mocks.publish.mockImplementation(async () => {
    const number = stored.published_version + 1;
    stored = {
      ...stored,
      version: stored.version + 1,
      published_version: number,
      has_unpublished_changes: false,
      versions: [{ number, name: stored.name, ...AUDIT }, ...stored.versions],
      published_placements: [...stored.definition.pages, ...stored.definition.specialty_pages].map(
        ({ id, key, page_id }) => ({ id, key, page_id }),
      ),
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
const options = (inputId: string) =>
  (select(inputId).props("options") as { name: string }[]).map((item) => item.name);
const propsOf = <T>(found: { props(): unknown }) => found.props() as T;
const preview = () => wrapper.findComponent(FormPreview);
const previewAnswers = () =>
  propsOf<{ modelValue: Record<string, PageAnswers> }>(preview()).modelValue;
const frame = () => wrapper.findComponent(PagePreview);
const frameProps = () =>
  propsOf<{
    blocks: PreviewBlock[];
    modelValue: PageAnswers;
    context: SourceContext | null;
    scope: string;
  }>(frame());
const blocks = () => frameProps().blocks;
const titles = () => blocks().map((item) => item.title);
const section = (heading: string) => wrapper.find(`section[aria-labelledby="${heading}"]`);
const keyInputs = () => wrapper.findAll<HTMLInputElement>('input[id^="placement-key-"]');
const keys = (heading: string) =>
  section(heading)
    .findAll<HTMLInputElement>('input[id^="placement-key-"]')
    .map((input) => input.element.value);
const tabs = () => wrapper.findAll('[role="tab"]').map((item) => item.text());
const tab = (label: string) =>
  wrapper.findAll('[role="tab"]').find((item) => item.text() === label)!;
const status = () => wrapper.find("p.sr-only").text();
const nameInput = () => wrapper.find<HTMLInputElement>("#form-name");
async function offer(inputId: string, pageId: number) {
  select(inputId).vm.$emit("update:modelValue", pageId);
  await flushPromises();
}
async function answer(value: PageAnswers) {
  frame().vm.$emit("update:modelValue", value);
  await flushPromises();
}

it("loads a saved form and fetches only the page being previewed", async () => {
  stored = formRecord({
    definition: formDefinition(
      [placement(F1, "property", 1), placement(F2, "liability", 2)],
      [placement(S1, "water_damage", 3)],
    ),
  });
  await open();
  expect(nameInput().element.value).toBe("Home form");
  expect(keys(PAGES)).toEqual(["property", "liability"]);
  expect(keys(SPECIALTY)).toEqual(["water_damage"]);
  expect(wrapper.text()).toContain("Saved draft");
  expect(wrapper.text()).toContain("Version 2 is available.");
  // Components are named from the form payload, before any page version is fetched.
  expect(section(PAGES).text()).toContain("Driver");
  expect(mocks.get).toHaveBeenCalledWith(7);
  expect(mocks.pages).toHaveBeenCalledOnce();
  expect(mocks.pageVersion.mock.calls).toEqual([[1, 1]]);
  expect(tabs()).toEqual(["Property", "Liability"]);
  expect(frameProps().scope).toBe(F1);
  expect(titles()).toEqual(["Dwelling"]);

  await tab("Liability").trigger("click");
  await flushPromises();
  expect(mocks.pageVersion.mock.calls).toEqual([
    [1, 1],
    [2, 1],
  ]);
  expect(frameProps().scope).toBe(F2);
  expect(titles()).toEqual(["Driver"]);
});

it("adds a rule from an earlier page and uses its test answer to show the dependent page", async () => {
  const source = placement(F1, "property", 1);
  const target = placement(F2, "liability", 2);
  stored = formRecord({ definition: formDefinition([source, target]) });
  await open();
  expect(tabs()).toEqual(["Property", "Liability"]);

  const addRules = section(PAGES)
    .findAll("button")
    .filter((item) => item.text().includes("Add visibility rule"));
  expect(addRules).toHaveLength(2);
  await addRules[1]!.trigger("click");
  await flushPromises();

  const sourceKey = JSON.stringify([F1, blockId(1, 0), "limit-id"]);
  const sourceSelect = select(`page-rule-source-${F2}`);
  expect((sourceSelect.props("options") as { label: string }[]).map((item) => item.label)).toEqual([
    "Property · Dwelling · Limit",
  ]);
  sourceSelect.vm.$emit("update:modelValue", sourceKey);
  await flushPromises();
  select(`page-rule-operator-${F2}`).vm.$emit("update:modelValue", "truthy");
  await flushPromises();

  expect(tabs()).toEqual(["Property"]);
  await answer({ [blockId(1, 0)]: { "limit-id": "present" } });
  expect(tabs()).toEqual(["Property", "Liability"]);

  await click("Save draft");
  const payload = mocks.save.mock.calls[0]![2] as FormDraft;
  expect(payload.definition.pages[1]!.show_when).toEqual({
    page_placement_id: F1,
    component_placement_id: blockId(1, 0),
    field_id: "limit-id",
    operator: "truthy",
  });
});

it("offers only unplaced published pages of the right kind and avoids keys a published version used", async () => {
  stored = formRecord({ published_placements: [{ id: uuid(99), key: "liability", page_id: 2 }] });
  await open();
  expect(options(PAGE_PICKER)).toEqual(["Liability"]);
  expect(options(SPECIALTY_PICKER)).toEqual(["Water damage", "Flood"]);
  expect(wrapper.text()).toContain("1 unpublished regular page isn't listed.");
  expect(wrapper.text()).toContain("Open pages");

  await offer(PAGE_PICKER, 2);
  expect(keys(PAGES)).toEqual(["property", "liability_2"]);
  expect(mocks.pageVersion).toHaveBeenCalledWith(2, 1);
  expect(status()).toBe("Added Liability.");
  expect(select(PAGE_PICKER).props("modelValue")).toBeNull();
  expect(options(PAGE_PICKER)).toEqual([]);
  expect(select(PAGE_PICKER).props("emptyMessage")).toBe(
    "Every published regular page is already in this form.",
  );
  expect(wrapper.text()).toContain("Unsaved changes");
  expect(titles()).toEqual(["Dwelling"]);
});

it("keeps specialty pages in their own list and makes them available to the preview", async () => {
  await open();
  await offer(SPECIALTY_PICKER, 3);
  expect(keys(SPECIALTY)).toEqual(["water_damage"]);
  expect(keys(PAGES)).toEqual(["property"]);
  expect(status()).toBe("Added Water damage.");
  expect(tabs()).toEqual(["Property"]);

  const previewPicker = select("form-preview-add-specialty");
  const [offered] = previewPicker.props("options") as { id: string; name: string }[];
  expect(offered!.name).toBe("Water damage");
  previewPicker.vm.$emit("update:modelValue", offered!.id);
  await flushPromises();
  expect(tabs()).toEqual(["Property", "Water damage · specialty"]);
  expect(titles()).toEqual(["Water"]);
  expect(mocks.pageVersion.mock.calls).toEqual([
    [1, 1],
    [3, 1],
  ]);
});

it("checks keys across both lists while typing and shows the API's reasons beside the page", async () => {
  stored = formRecord({
    definition: formDefinition([placement(F1, "property", 1)], [placement(S1, "water_damage", 3)]),
  });
  await open();
  await keyInputs()[0]!.setValue("Bad Key");
  expect(wrapper.text()).toContain("Start with a lowercase letter");
  expect(disabled("Save draft")).toBe(true);

  await keyInputs()[0]!.setValue("property");
  await keyInputs()[1]!.setValue("property");
  expect(wrapper.find(`#placement-error-${S1}`).text()).toContain("already uses this key");
  expect(disabled("Save draft")).toBe(true);

  await keyInputs()[1]!.setValue("water_damage_2");
  expect(wrapper.find(`#placement-error-${S1}`).exists()).toBe(false);
  expect(disabled("Save draft")).toBe(false);

  mocks.save.mockRejectedValueOnce(
    conflict({
      success: false,
      error: "Conflict",
      message: "Published placements cannot be reassigned.",
      details: { [F1]: "A published placement's key and page are immutable." },
    }),
  );
  await click("Save draft");
  expect(wrapper.text()).toContain(
    "Published placements cannot be reassigned. See the highlighted pages.",
  );
  expect(wrapper.find(`#placement-error-${F1}`).text()).toContain("immutable");
  expect(wrapper.text()).toContain("Unsaved changes");

  await keyInputs()[0]!.setValue("property_2");
  expect(wrapper.find(`#placement-error-${F1}`).exists()).toBe(false);
});

it("locks the key of a placement a published version uses", async () => {
  stored = publishedRecord();
  await open();
  expect(keyInputs()[0]!.attributes("disabled")).toBeDefined();
  expect(wrapper.text()).toContain("Locked because a published version uses this key.");
  expect(disabled("Publish")).toBe(true);
  expect(disabled("Versions")).toBe(false);
});

it("reorders and removes pages while keeping the preview on the same page", async () => {
  stored = formRecord({
    definition: formDefinition([placement(F1, "property", 1), placement(F2, "liability", 2)]),
  });
  const host = document.createElement("div");
  document.body.append(host);
  await open(host);
  expect(wrapper.find(`#placement-${F1}-up`).attributes("disabled")).toBeDefined();
  expect(wrapper.find(`#placement-${F2}-down`).attributes("disabled")).toBeDefined();

  const mine = { [blockId(1, 0)]: { "limit-id": 1 } };
  await answer(mine);
  expect(previewAnswers()).toEqual({ [F1]: mine });

  await wrapper.find(`#placement-${F2}-up`).trigger("click");
  await flushPromises();
  expect(keys(PAGES)).toEqual(["liability", "property"]);
  expect(tabs()).toEqual(["Liability", "Property"]);
  expect(frameProps().scope).toBe(F1);
  expect(status()).toBe("Liability moved to position 1 of 2.");
  expect(document.activeElement?.id).toBe(`placement-${F2}-down`);

  await wrapper.find('[aria-label="Remove Property"]').trigger("click");
  await flushPromises();
  expect(keys(PAGES)).toEqual(["liability"]);
  expect(status()).toBe("Removed Property.");
  expect(document.activeElement?.id).toBe(`placement-${F2}-remove`);
  expect(previewAnswers()).toEqual({});
  expect(frameProps().scope).toBe(F2);
  expect(wrapper.text()).toContain("Unsaved changes");
  host.remove();
});

it("falls back to the previous row, then the picker, when the last pages are removed", async () => {
  stored = formRecord({
    definition: formDefinition([placement(F1, "property", 1), placement(F2, "liability", 2)]),
  });
  const host = document.createElement("div");
  document.body.append(host);
  await open(host);

  await wrapper.find(`#placement-${F2}-remove`).trigger("click");
  await flushPromises();
  expect(document.activeElement?.id).toBe(`placement-${F1}-remove`);

  await wrapper.find(`#placement-${F1}-remove`).trigger("click");
  await flushPromises();
  expect(keys(PAGES)).toEqual([]);
  expect(document.activeElement?.id).toBe(PAGE_PICKER);
  expect(wrapper.text()).toContain("Add a regular page to preview the form.");
  host.remove();
});

it("moves a page to a newer version only when asked and resets its test answers", async () => {
  await open();
  await answer({ [blockId(1, 0)]: { "limit-id": 5000 } });
  expect(previewAnswers()).toEqual({
    [F1]: { [blockId(1, 0)]: { "limit-id": 5000 } },
  });

  await click("Update to v2");
  expect(mocks.pageVersion).toHaveBeenCalledWith(1, 2);
  expect(wrapper.text()).not.toContain("Version 2 is available.");
  expect(wrapper.text()).toContain("Unsaved changes");
  expect(status()).toBe("Property updated to version 2.");
  expect(section(PAGES).text()).toContain("Dwelling, Outbuildings");
  expect(titles()).toEqual(["Dwelling", "Outbuildings"]);
  expect(previewAnswers()).toEqual({});

  await click("Save draft");
  expect(mocks.save).toHaveBeenCalledWith(7, 1, {
    name: "Home form",
    description: "",
    definition: formDefinition([placement(F1, "property", 1, 2)]),
  });
  expect(wrapper.text()).toContain("Saved draft");
});

it("blocks publishing while two pages share a component, until one is removed", async () => {
  stored = formRecord({
    definition: formDefinition([placement(F1, "property", 1)], [placement(S2, "flood", 4)]),
  });
  await open();
  expect(wrapper.text()).toContain("Some pages share a component.");
  expect(section(PAGES).text()).toContain('"Dwelling" is also on "Flood".');
  expect(section(SPECIALTY).text()).toContain('"Dwelling" is also on "Property".');
  expect(disabled("Publish")).toBe(true);

  await wrapper.find('[aria-label="Remove Flood"]').trigger("click");
  await flushPromises();
  expect(wrapper.text()).not.toContain("Some pages share a component.");
  expect(wrapper.text()).not.toContain("is also on");
  expect(disabled("Publish")).toBe(true);

  await click("Save draft");
  expect(disabled("Publish")).toBe(false);
});

it("shows the API's reasons beside the pages when publishing is refused", async () => {
  await open();
  mocks.publish.mockRejectedValueOnce(
    failure(422, {
      success: false,
      error: "Validation failed",
      message: "This form cannot be published yet.",
      details: { [F1]: "Page 1 version 1 is no longer available." },
    }),
  );
  await click("Publish");
  expect(wrapper.text()).toContain("This form cannot be published yet. See the highlighted pages.");
  expect(wrapper.find(`#placement-error-${F1}`).text()).toContain("no longer available");
  expect(mocks.toast).not.toHaveBeenCalled();
  expect(disabled("Publish")).toBe(false);
});

it("needs a regular page before the form can be published", async () => {
  stored = formRecord({ definition: formDefinition([], [placement(S1, "water_damage", 3)]) });
  await open();
  expect(wrapper.text()).toContain("Add a regular page to start the form.");
  expect(disabled("Publish")).toBe(true);

  await offer(PAGE_PICKER, 2);
  await click("Save draft");
  expect(disabled("Publish")).toBe(false);
});

it("creates a new draft with an explicit payload and then opens its editor route", async () => {
  mocks.route.params.id = "new";
  await open();
  expect(wrapper.text()).toContain("New form");
  expect(wrapper.text()).toContain("New draft");
  expect(wrapper.text()).toContain("Add a regular page to preview the form.");
  expect(button("Reload saved")).toBeUndefined();
  expect(disabled("Publish")).toBe(true);
  expect(disabled("Save draft")).toBe(true);

  await nameInput().setValue("Home form");
  await offer(PAGE_PICKER, 1);
  expect(mocks.pageVersion.mock.calls).toEqual([[1, 2]]);
  await click("Save draft");
  expect(mocks.create).toHaveBeenCalledWith({
    name: "Home form",
    description: "",
    definition: {
      schema_version: 1,
      pages: [{ id: expect.any(String), key: "property", page_id: 1, version: 2, scope: "policy" }],
      specialty_pages: [],
    },
  });
  expect(mocks.replace).toHaveBeenCalledWith({
    name: "coverage-builder-rewrite-form-editor",
    params: { id: 9 },
  });
  expect(mocks.toast).toHaveBeenCalledWith(expect.objectContaining({ summary: "Draft saved" }));
});

it("publishes the saved draft after confirmation and then locks its identities", async () => {
  await open();
  expect(disabled("Publish")).toBe(false);
  await nameInput().setValue("Renamed");
  expect(disabled("Publish")).toBe(true);
  await click("Save draft");

  await click("Publish");
  expect(mocks.confirm).toHaveBeenCalledWith(
    expect.objectContaining({
      header: "Publish this form?",
      message: expect.stringContaining("does not attach the form to any policy"),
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

it("locks the editor while a save is in progress", async () => {
  await open();
  let finish!: (form: RewriteForm) => void;
  mocks.save.mockImplementationOnce(
    () =>
      new Promise<RewriteForm>((resolve) => {
        finish = resolve;
      }),
  );
  await nameInput().setValue("Renamed");
  await button("Save draft").trigger("click");
  await nextTick();
  expect(wrapper.find("fieldset").attributes("disabled")).toBeDefined();
  expect(wrapper.find("fieldset").attributes("inert")).toBeDefined();
  expect(disabled("Publish")).toBe(true);

  finish(formRecord({ name: "Renamed", version: 2 }));
  await flushPromises();
  expect(wrapper.find("fieldset").attributes("disabled")).toBeUndefined();
  expect(wrapper.text()).toContain("Saved draft");
});

it("asks staff to reload when the form changed after it was opened", async () => {
  await open();
  await nameInput().setValue("My edit");
  mocks.save.mockRejectedValueOnce(
    conflict({
      success: false,
      error: "Version conflict",
      message: "This form changed in another session. Reload the saved draft before continuing.",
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
  expect(nameInput().element.value).toBe("Home form");
  expect(wrapper.text()).toContain("Saved draft");
});

it("shows a published version's pages read-only with their keys", async () => {
  stored = publishedRecord({
    definition: formDefinition([placement(F1, "property", 1)], [placement(S1, "water_damage", 3)]),
    published_placements: [
      { id: F1, key: "property", page_id: 1 },
      { id: S1, key: "water_damage", page_id: 3 },
    ],
  });
  const snapshot: PublishedForm = {
    number: 1,
    name: "Home form",
    description: "Frozen copy",
    ...AUDIT,
    definition: stored.definition,
    pages: stored.pages,
  };
  mocks.formVersion.mockResolvedValue(snapshot);
  await open();
  await click("Versions");
  await click("Version 1");
  expect(mocks.formVersion).toHaveBeenCalledWith(7, 1);
  const text = wrapper.text();
  expect(text).toContain("Published by Admin · 2026-11-10");
  expect(text).toContain("Frozen copy");
  expect(text).toContain("Pages");
  expect(text).toContain("Specialty pages offered");
  expect(text).toContain("Property · v1 · property");
  expect(text).toContain("Water damage · v1 · water_damage");
});

it("says so when a published version offered no specialty pages or cannot be opened", async () => {
  stored = publishedRecord();
  mocks.formVersion.mockResolvedValueOnce({
    number: 1,
    name: "Home form",
    description: "",
    ...AUDIT,
    definition: stored.definition,
    pages: stored.pages,
  } satisfies PublishedForm);
  await open();
  await click("Versions");
  await click("Version 1");
  expect(wrapper.text()).toContain("None.");

  mocks.formVersion.mockRejectedValueOnce(
    failure(404, { success: false, error: "Not found", message: "That version is gone." }),
  );
  await click("Version 1");
  expect(wrapper.text()).toContain("That version is gone.");
});

it("offers a test account only once a loaded page reads account data", async () => {
  stored = formRecord({
    definition: formDefinition([placement(F1, "property", 1), placement(F2, "liability", 2)]),
  });
  await open();
  expect(wrapper.findComponent(TestAccount).exists()).toBe(false);

  await tab("Liability").trigger("click");
  await flushPromises();
  expect(wrapper.findComponent(TestAccount).exists()).toBe(true);
  const shown = blocks()[0]!;
  const member = fieldsOf(shown.definition).find((field) => field.type === "member")!;
  await answer({ [shown.id]: { [member.id]: 4 } });
  expect(frameProps().modelValue).toEqual({ [shown.id]: { [member.id]: 4 } });

  const context = { account: { customer_code: "C1", name: "Acme" }, members: [] };
  wrapper
    .findComponent(TestAccount)
    .vm.$emit("update:modelValue", context as unknown as SourceContext);
  await flushPromises();
  expect(frameProps().context).toEqual(context);
  expect(frameProps().modelValue).toEqual({ [shown.id]: {} });

  await wrapper.find('[aria-label="Remove Liability"]').trigger("click");
  await flushPromises();
  expect(wrapper.findComponent(TestAccount).exists()).toBe(false);
  expect(frameProps().context).toBeNull();
});

it("explains when a pinned page version cannot be loaded and lets staff retry", async () => {
  mocks.pageVersion.mockRejectedValueOnce(
    failure(404, { success: false, error: "Not found", message: "That version is gone." }),
  );
  await open();
  expect(wrapper.text()).toContain("This page version could not be loaded: That version is gone.");
  expect(section(PAGES).text()).toContain("Dwelling");
  expect(titles()).toEqual([]);

  await click("Retry");
  expect(mocks.pageVersion).toHaveBeenCalledTimes(2);
  expect(wrapper.text()).not.toContain("could not be loaded");
  expect(titles()).toEqual(["Dwelling"]);
});

it("keeps working when the page library cannot be loaded, and retries on request", async () => {
  mocks.pages.mockRejectedValueOnce(
    failure(500, {
      success: false,
      error: "Server error",
      message: "The page library is unavailable.",
    }),
  );
  await open();
  expect(wrapper.text()).toContain("The page library is unavailable.");
  expect(keys(PAGES)).toEqual(["property"]);
  expect(options(PAGE_PICKER)).toEqual([]);

  await click("Retry");
  expect(wrapper.text()).not.toContain("The page library is unavailable.");
  expect(options(PAGE_PICKER)).toEqual(["Liability"]);
});

it("shows why a form could not be opened instead of an empty editor", async () => {
  mocks.get.mockRejectedValueOnce(
    failure(404, { success: false, error: "Not found", message: "That form no longer exists." }),
  );
  await open();
  expect(wrapper.text()).toContain("That form no longer exists.");
  expect(wrapper.find("#form-name").exists()).toBe(false);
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

  await nameInput().setValue("Changed");
  expect(closing()).toBe(true);
  mocks.confirm.mockImplementationOnce((options: ConfirmationOptions) => options.reject?.());
  await expect(guard()).resolves.toBe(false);
  mocks.confirm.mockImplementationOnce((options: ConfirmationOptions) => options.accept?.());
  await expect(guard()).resolves.toBe(true);
});

it("starts blank again when the cached new-form editor is reopened", async () => {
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
  await nameInput().setValue("Home form");
  await offer(PAGE_PICKER, 1);
  await click("Save draft");
  expect(mocks.create).toHaveBeenCalledOnce();
  expect(wrapper.text()).toContain("Saved draft");

  await wrapper.setProps({ show: false });
  await wrapper.setProps({ show: true });
  await flushPromises();
  expect(nameInput().element.value).toBe("");
  expect(keys(PAGES)).toEqual([]);
  expect(wrapper.text()).toContain("New draft");
  expect(mocks.pages).toHaveBeenCalledTimes(2);
});
