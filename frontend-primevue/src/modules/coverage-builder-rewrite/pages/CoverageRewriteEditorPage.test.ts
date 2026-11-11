import { afterEach, beforeEach, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Button from "primevue/button";
import Select from "primevue/select";
import type { ConfirmationOptions } from "primevue/confirmationoptions";
import Editor from "./CoverageRewriteEditorPage.vue";
import Renderer from "../components/CoverageRewriteRenderer.vue";
import Preview from "../components/CoverageRewritePreview.vue";
import AutoComplete from "primevue/autocomplete";
import Checkbox from "primevue/checkbox";
import InputNumber from "primevue/inputnumber";
import {
  blankDraft,
  newColumn,
  newField,
  newGroup,
  newRow,
  newRowInput,
  newSection,
} from "../services/definition";
import type {
  ComponentDraft,
  CoverageField,
  PublishedComponent,
  RewriteComponent,
  SourceContext,
} from "../services/coverageBuilderApi";

const mocks = vi.hoisted(() => ({
  route: { params: { id: "7" } },
  get: vi.fn(),
  create: vi.fn(),
  save: vi.fn(),
  publishReadiness: vi.fn(),
  publish: vi.fn(),
  published: vi.fn(),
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
vi.mock("../services/coverageBuilderApi", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../services/coverageBuilderApi")>()),
  coverageBuilderApi: {
    get: mocks.get,
    create: mocks.create,
    save: mocks.save,
    publishReadiness: mocks.publishReadiness,
    publish: mocks.publish,
    published: mocks.published,
    sourceContext: mocks.sourceContext,
  },
}));
vi.mock("@/services/accountsApi", () => ({ accountsApi: { search: mocks.search } }));
let wrapper: VueWrapper;
let stored: RewriteComponent;
let frozen: PublishedComponent;
let mountPoint: HTMLDivElement;
let resizeObserverCallback: ResizeObserverCallback | null = null;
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
      constructor(callback: ResizeObserverCallback) {
        resizeObserverCallback = callback;
      }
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
  mocks.publishReadiness.mockResolvedValue({ ready: true, issues: [] });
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
  mountPoint?.remove();
  resizeObserverCallback = null;
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});
async function open() {
  mountPoint = document.createElement("div");
  document.body.appendChild(mountPoint);
  wrapper = mount(Editor, {
    attachTo: mountPoint,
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
  expect(wrapper.text()).toContain("Enter a component name before saving.");
  await wrapper.find("#rewrite-name").setValue("New coverage");
  expect(wrapper.text()).not.toContain("Enter a component name before saving.");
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
  expect(wrapper.text()).toContain("Save the draft before publishing.");
  await click("Save draft");
  expect(wrapper.text()).not.toContain("Save the draft before publishing.");
  await click("Publish");
  expect(mocks.publishReadiness).toHaveBeenCalledWith(7, 2);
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
it("shows actionable publish issues and opens the affected field properties", async () => {
  const field = stored.definition.sections[0]!.groups[0]!.fields[0]!;
  mocks.publishReadiness.mockResolvedValue({
    ready: false,
    issues: [
      {
        path: "sections.0.groups.0.fields.0.key",
        message: "A data key is required before publishing.",
        target_id: field.id,
        target_label: "Field: Building value",
      },
    ],
  });
  await open();
  await click("Publish");
  expect(mocks.confirm).not.toHaveBeenCalled();
  expect(mocks.publish).not.toHaveBeenCalled();
  expect(wrapper.text()).toContain("A data key is required before publishing.");
  await wrapper.find(".publish-issue-link").trigger("click");
  await flushPromises();
  expect(wrapper.find("#field-key").exists()).toBe(true);
  expect(document.activeElement).toBe(wrapper.find("#properties-heading").element);
});
it("duplicates unpublished fields with fresh identities, option IDs and scoped keys", async () => {
  const group = stored.definition.sections[0]!.groups[0]!;
  const original = group.fields[0]!;
  original.type = "select";
  original.options = [{ id: crypto.randomUUID(), label: "Basic", value: "basic" }];
  group.fields.push({ ...newField(), key: "limit_copy", label: "Existing copy" });
  const originalOptionId = original.options[0]!.id;
  await open();
  await outline("Building value");
  await click("Duplicate field");
  expect((wrapper.find("#field-key").element as HTMLInputElement).value).toBe("limit_copy_2");
  await click("Save draft");
  const fields = stored.definition.sections[0]!.groups[0]!.fields;
  expect(fields).toHaveLength(3);
  const copy = fields[1]!;
  expect(copy).toMatchObject({
    key: "limit_copy_2",
    label: "Building value (copy)",
  });
  expect(copy.id).not.toBe(original.id);
  expect(copy.options[0]!.id).not.toBe(originalOptionId);
  expect(copy.options[0]).toMatchObject({ label: "Basic", value: "basic" });
  expect(mocks.save.mock.calls[0]![2]).not.toHaveProperty("answers");
});
it("duplicates unpublished rows with fresh row, input and option identities", async () => {
  const { group, form, row } = addTable();
  const groupId = group.id;
  row.na_column_ids = [];
  const input = newRowInput();
  input.key = "square_feet";
  input.label = "Square feet";
  row.inputs.push(input);
  row.option_overrides = [
    {
      column_id: form.id,
      options: [{ id: crypto.randomUUID(), label: "Scheduled", value: "scheduled" }],
    },
  ];
  const optionId = row.option_overrides[0]!.options[0]!.id;
  await open();
  await outline("Water damage");
  await click("Duplicate row");
  expect((wrapper.find("#row-key").element as HTMLInputElement).value).toBe("water_copy");
  await click("Save draft");
  const rows = stored.definition.sections[0]!.groups.find((item) => item.id === groupId)!.table!
    .rows;
  expect(rows).toHaveLength(2);
  const copy = rows[1]!;
  expect(copy).toMatchObject({
    key: "water_copy",
    label: "Water damage (copy)",
    na_column_ids: [],
    inputs: [expect.objectContaining({ key: "square_feet", label: "Square feet" })],
    option_overrides: [
      expect.objectContaining({
        column_id: form.id,
        options: [expect.objectContaining({ value: "scheduled" })],
      }),
    ],
  });
  expect(copy.id).not.toBe(row.id);
  expect(copy.inputs[0]!.id).not.toBe(input.id);
  expect(copy.option_overrides[0]!.options[0]!.id).not.toBe(optionId);
  expect(mocks.save.mock.calls[0]![2]).not.toHaveProperty("answers");
});
it("uses compact editor panel tabs and keyboard navigation in the Structure outline", async () => {
  await open();
  // Desktop keeps the panes as landmarks; tab semantics only apply once the tabs exist.
  expect(wrapper.find("#panel-canvas").element.tagName).toBe("MAIN");
  expect(wrapper.find("#panel-canvas").attributes("role")).toBeUndefined();
  expect(wrapper.find("#panel-structure").attributes("role")).toBeUndefined();
  const entry = {
    target: wrapper.element,
    contentRect: new DOMRect(0, 0, 900, 0),
  } as ResizeObserverEntry;
  resizeObserverCallback?.([entry], {} as ResizeObserver);
  await flushPromises();
  const tabs = wrapper.find('[role="tablist"][aria-label="Editor panels"]');
  expect(tabs.exists()).toBe(true);
  for (const panel of ["structure", "canvas", "properties"]) {
    expect(wrapper.find(`#panel-${panel}`).attributes()).toMatchObject({
      role: "tabpanel",
      "aria-labelledby": `editor-tab-${panel}`,
    });
  }
  await wrapper.find("#editor-tab-structure").trigger("click");
  expect(wrapper.find("#panel-structure").attributes("style") ?? "").not.toContain("display: none");
  expect(wrapper.find("#panel-canvas").attributes("style")).toContain("display: none");
  await wrapper.find("#editor-tab-structure").trigger("keydown", { key: "ArrowRight" });
  await flushPromises();
  expect(wrapper.find("#editor-tab-canvas").attributes("aria-selected")).toBe("true");
  expect(wrapper.find("#panel-canvas").attributes("style") ?? "").not.toContain("display: none");

  await wrapper.find("#editor-tab-structure").trigger("click");
  await click("Field");
  expect(document.activeElement).toBe(wrapper.find("#field-label").element);
  await wrapper.find("#editor-tab-structure").trigger("click");
  await flushPromises();
  const outlineItems = wrapper.findAll("[data-outline-select]");
  await outlineItems[0]!.trigger("keydown", { key: "ArrowDown" });
  await flushPromises();
  expect(outlineItems[1]!.attributes("aria-pressed")).toBe("true");
  expect(document.activeElement).toBe(outlineItems[1]!.element);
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
    .find((s) => s.props("inputId") === "group-placement")!;
  select.vm.$emit("update:modelValue", "2");
  await flushPromises();
  await click("Save draft");
  expect(stored.definition.sections[0]!.groups[0]).toMatchObject({
    column: 2,
    fields: [expect.objectContaining({ key: "limit" })],
  });
});
function selectBy(inputId: string) {
  return wrapper.findAllComponents(Select).find((s) => s.props("inputId") === inputId)!;
}
/** Group kinds the Contents select currently refuses. */
function disabledKinds() {
  return (selectBy("group-kind").props("options") as { value: string; disabled: boolean }[])
    .filter((option) => option.disabled)
    .map((option) => option.value);
}
function checkboxBy(inputId: string) {
  return wrapper.findAllComponents(Checkbox).find((c) => c.props("inputId") === inputId)!;
}
async function choose(inputId: string, value: unknown) {
  selectBy(inputId).vm.$emit("update:modelValue", value);
  await flushPromises();
}
async function outline(text: string) {
  await wrapper
    .findAll(".outline-item")
    .find((b) => b.text().startsWith(text))!
    .trigger("click");
}
function addTable(published = false) {
  const group = newGroup("table");
  group.title = "Extensions";
  const table = group.table!;
  const form = newColumn("Form", "form", "select");
  form.options = [{ id: crypto.randomUUID(), label: "Broad", value: "broad" }];
  table.columns.push(form);
  const row = {
    ...newRow(),
    key: "water",
    label: "Water damage",
    na_column_ids: [form.id],
  };
  table.rows.push(row);
  stored.definition.sections[0]!.groups.push(group);
  if (published) {
    stored.published_version = 1;
    frozen = {
      ...structuredClone(stored),
      number: 1,
      published_at: "2026-11-10",
      published_by: "Test",
    };
  }
  return { group, table, form, row };
}
it("adds, moves, duplicates and removes blank table rows without creating data keys", async () => {
  const { row } = addTable();
  await open();
  await click("Blank row");
  expect(wrapper.find("#table-blank-row").text()).toContain("no inputs or saved values");
  expect(wrapper.find("#row-key").exists()).toBe(false);
  expect(wrapper.find("#row-included").exists()).toBe(false);
  await click("Up");
  await click("Duplicate row");
  await click("Remove from draft");
  await click("Save draft");
  const rows = stored.definition.sections[0]!.groups[1]!.table!.rows;
  expect(rows).toHaveLength(2);
  expect(rows[0]).toMatchObject({
    type: "spacer",
    key: "",
    label: "",
    included_checkbox: false,
    inputs: [],
    na_column_ids: [],
    option_overrides: [],
  });
  expect(rows[1]!.id).toBe(row.id);
});
it("saves per-row Included settings without changing other rows or the legacy table default", async () => {
  const { table, row } = addTable(true);
  table.included_column = false;
  table.rows.push({ ...newRow(), key: "glass", label: "Glass" });
  await open();
  await outline("Water damage");
  expect(checkboxBy("row-included").props("modelValue")).toBe(false);
  checkboxBy("row-included").vm.$emit("update:modelValue", true);
  await flushPromises();
  await outline("Glass");
  expect(checkboxBy("row-included").props("modelValue")).toBe(false);
  await click("Save draft");
  const saved = stored.definition.sections[0]!.groups[1]!.table!;
  expect(saved.included_column).toBe(false);
  expect(saved.rows[0]).toMatchObject({ id: row.id, included_checkbox: true });
  expect(saved.rows[1]!.included_checkbox).toBeUndefined();
});
it("builds a coverage table with one line per coverage and saves its stable structure", async () => {
  mocks.route.params.id = "new";
  await open();
  await wrapper.find("#rewrite-name").setValue("Home extensions");
  await click("Section");
  await click("Table");
  await wrapper.find("#row-label").setValue("Sewer backup");
  await wrapper.find("#row-key").setValue("sewer_backup");
  await click("Column");
  await wrapper.find("#column-label").setValue("Form");
  await wrapper.find("#column-key").setValue("form");
  await choose("column-type", "select");
  await click("Add option");
  await wrapper.find('[aria-label="Option 1 label"]').setValue("Broad");
  await wrapper.find('[aria-label="Option 1 value"]').setValue("broad");
  await outline("Coverages ·");
  await choose("group-tone", "blue");
  expect(disabledKinds()).toEqual(["fields", "repeat"]);
  expect(wrapper.find('[role="table"]').exists()).toBe(true);
  expect(wrapper.find(".rewrite-group--blue").exists()).toBe(true);
  await click("Save draft");
  const group = mocks.create.mock.calls[0]![0].definition.sections[0].groups[0];
  expect(group).toMatchObject({
    kind: "table",
    tone: "blue",
    fields: [],
    table: {
      included_column: true,
      columns: [
        expect.objectContaining({ key: "deductible", type: "currency" }),
        expect.objectContaining({ key: "limit", type: "currency" }),
        expect.objectContaining({
          key: "form",
          type: "select",
          options: [expect.objectContaining({ label: "Broad", value: "broad" })],
        }),
      ],
      rows: [expect.objectContaining({ key: "sewer_backup", label: "Sewer backup" })],
    },
  });
});
it("switches an empty group to a table and gives rows their own N/A and option settings", async () => {
  const { form } = addTable();
  await open();
  await outline("Building ·");
  // Unpublished fields can become repeating items, but only an empty group can become a table.
  expect(disabledKinds()).toEqual(["table"]);
  await click("Group");
  await choose("group-kind", "table");
  expect(wrapper.find("#table-row-header").exists()).toBe(true);
  await outline("Water damage");
  checkboxBy(`row-na-${form.id}`).vm.$emit("update:modelValue", false);
  await flushPromises();
  checkboxBy(`row-options-${form.id}`).vm.$emit("update:modelValue", true);
  await flushPromises();
  await wrapper.find('[aria-label="Form option 1 label"]').setValue("Named perils");
  await click("Save draft");
  const [, extensions, added] = stored.definition.sections[0]!.groups;
  expect(added).toMatchObject({ kind: "table", table: { rows: [] } });
  const row = extensions!.table!.rows[0]!;
  expect(row.na_column_ids).toEqual([]);
  expect(row.option_overrides).toEqual([
    {
      column_id: form.id,
      options: [expect.objectContaining({ label: "Named perils", value: "broad" })],
    },
  ]);
  expect(row.option_overrides[0]!.options[0]!.id).not.toBe(form.options[0]!.id);
});
it("locks published row and column identities but allows presentation edits", async () => {
  addTable(true);
  await open();
  await outline("Water damage");
  expect(wrapper.find("#row-key").attributes("disabled")).toBeDefined();
  expect(wrapper.find("#row-label").attributes("disabled")).toBeUndefined();
  await outline("Form");
  expect(wrapper.find("#column-key").attributes("disabled")).toBeDefined();
  expect(selectBy("column-type").props("disabled")).toBe(true);
  expect(wrapper.find('[aria-label="Option 1 value"]').attributes("disabled")).toBeDefined();
  await click("Column");
  expect(wrapper.find("#column-key").attributes("disabled")).toBeUndefined();
});
it("removes a column with its row references and blocks removing a row controller", async () => {
  const { form, row } = addTable();
  const controllerField = stored.definition.sections[0]!.groups[0]!.fields[0]!;
  row.show_when = { field_id: controllerField.id, operator: "truthy" };
  await open();
  await outline("Building value");
  await click("Remove from draft");
  expect(wrapper.text()).toContain("Another field or row depends on this selection");
  expect(mocks.confirm).not.toHaveBeenCalled();
  await outline("Form");
  await click("Remove from draft");
  await click("Save draft");
  const saved = stored.definition.sections[0]!.groups[1]!.table!;
  expect(saved.columns.map((column) => column.key)).toEqual(["deductible", "limit"]);
  expect(saved.rows[0]!.na_column_ids).not.toContain(form.id);
  expect(stored.definition.sections[0]!.groups[0]!.fields).toHaveLength(1);
});
it("switches a published select to radio buttons, keeping options, and offers option values to rules", async () => {
  const fields = stored.definition.sections[0]!.groups[0]!.fields;
  const occupancy = {
    ...newField(),
    key: "occupancy",
    label: "Occupancy",
    type: "select" as const,
    options: [
      { id: crypto.randomUUID(), label: "Owner", value: "owner" },
      { id: crypto.randomUUID(), label: "Tenant", value: "tenant" },
    ],
  };
  fields.push(occupancy);
  stored.published_version = 1;
  frozen = {
    ...structuredClone(stored),
    number: 1,
    published_at: "2026-11-10",
    published_by: "Test",
  };
  await open();

  await wrapper.find('[aria-label="Edit Building value"]').trigger("click");
  expect(selectBy("field-type").props("disabled")).toBe(true);
  expect(wrapper.text()).toContain("Published field identity and type are locked.");

  await wrapper.find('[aria-label="Edit Occupancy"]').trigger("click");
  expect(selectBy("field-type").props("disabled")).toBe(false);
  const typeOptions = selectBy("field-type").props("options") as { value: string }[];
  expect(typeOptions.map((o) => o.value)).toEqual(["select", "radio"]);
  await choose("field-type", "radio");
  expect(wrapper.find('[aria-label="Option 1 value"]').attributes("disabled")).toBeDefined();
  await choose("field-radio-layout", "vertical");
  expect(wrapper.find(".rewrite-radio--vertical [role=radiogroup]").exists()).toBe(true);

  await wrapper.find('[aria-label="Edit Building value"]').trigger("click");
  await choose("rule-field", occupancy.id);
  const value = wrapper
    .findAllComponents(Select)
    .find((s) => s.props("ariaLabel") === "Condition value")!;
  expect((value.props("options") as { value: string }[]).map((o) => o.value)).toEqual([
    "owner",
    "tenant",
  ]);
  value.vm.$emit("update:modelValue", "tenant");
  await flushPromises();
  await click("Save draft");
  const [limit, saved] = stored.definition.sections[0]!.groups[0]!.fields;
  expect(saved).toMatchObject({
    id: occupancy.id,
    key: "occupancy",
    type: "radio",
    radio_layout: "vertical",
    options: occupancy.options,
  });
  expect(limit!.show_when).toEqual({ field_id: occupancy.id, operator: "equals", value: "tenant" });
});
it("clears options when a draft field changes between choice and non-choice types", async () => {
  await open();
  await wrapper.find('[aria-label="Edit Building value"]').trigger("click");
  await choose("field-type", "radio");
  expect(wrapper.text()).toContain("No options yet.");
  await click("Add option");
  await wrapper.find('[aria-label="Option 1 label"]').setValue("Frame");
  await choose("field-type", "select");
  expect(wrapper.find('[aria-label="Option 1 label"]').element).toHaveProperty("value", "Frame");
  await choose("field-type", "text");
  expect(wrapper.find('[aria-label="Option 1 label"]').exists()).toBe(false);
  await click("Save draft");
  expect(stored.definition.sections[0]!.groups[0]!.fields[0]).toMatchObject({
    type: "text",
    options: [],
  });
});
function addSourceFields() {
  const fields = stored.definition.sections[0]!.groups[0]!.fields;
  const field = (type: CoverageField["type"], key: string, label: string): CoverageField => ({
    ...newField(),
    type,
    key,
    label,
  });
  const picker = field("member", "driver", "Driver");
  const name = field("text", "driver_name", "Driver name");
  const address = field("address", "risk_address", "Risk address");
  fields.push(picker, name, address);
  return { limit: fields[0]!, picker, name, address };
}
const optionValues = (inputId: string) =>
  (selectBy(inputId).props("options") as { value: unknown }[]).map((option) => option.value);
it("locks a text field to the chosen member and keeps the picker it reads from in place", async () => {
  const { picker } = addSourceFields();
  await open();
  await wrapper.find('[aria-label="Edit Driver name"]').trigger("click");
  expect(optionValues("field-source")).toEqual(["account", "member"]);
  await choose("field-source", "member");
  expect(optionValues("field-source-attribute")).toEqual([
    "name",
    "first_name",
    "last_name",
    "relationship",
    "phone",
    "email",
  ]);
  expect(selectBy("field-source-picker").props("modelValue")).toBe(picker.id);
  expect(wrapper.find(".source-preview").text()).toBe("From Driver · Full or company name");
  await choose("field-source-attribute", "first_name");
  expect(wrapper.find(".source-preview").text()).toBe("From Driver · First name");

  await wrapper.find('[aria-label="Edit Driver"]').trigger("click");
  expect(selectBy("field-member-default").props("modelValue")).toBe("primary_insured");
  await click("Remove from draft");
  expect(wrapper.text()).toContain("A locked field reads from this member picker.");
  expect(mocks.confirm).not.toHaveBeenCalled();
  await choose("field-type", "text");
  expect(selectBy("field-type").props("modelValue")).toBe("member");

  await click("Save draft");
  expect(stored.definition.sections[0]!.groups[0]!.fields[2]!.source).toEqual({
    entity: "member",
    attribute: "first_name",
    picker_field_id: picker.id,
    address_type: null,
  });
  await wrapper.find('[aria-label="Edit Driver name"]').trigger("click");
  await choose("field-type", "date");
  expect(selectBy("field-source").props("modelValue")).toBeNull();
  expect(wrapper.find(".source-preview").exists()).toBe(false);
});
it("configures editable addresses and locks member addresses to an address type", async () => {
  const { picker } = addSourceFields();
  await open();
  await wrapper.find('[aria-label="Edit Risk address"]').trigger("click");
  checkboxBy("field-address-line2").vm.$emit("update:modelValue", false);
  await choose("field-default-province", "QC");
  await choose("field-source", "member");
  expect(optionValues("field-source-attribute")).toEqual(["address"]);
  expect(selectBy("field-source-address").props("modelValue")).toBe("primary");
  expect(wrapper.find("#field-address-line2").exists()).toBe(false);
  expect(selectBy("field-default-province")).toBeUndefined();
  await choose("field-source-address", "mailing");
  expect(wrapper.find(".source-preview").text()).toBe("From Driver · Mailing address");
  await click("Save draft");
  expect(stored.definition.sections[0]!.groups[0]!.fields[3]).toMatchObject({
    address_line2: false,
    default_province: "QC",
    source: {
      entity: "member",
      attribute: "address",
      picker_field_id: picker.id,
      address_type: "mailing",
    },
  });

  await choose("field-source", "account");
  expect(selectBy("field-source-picker")).toBeUndefined();
  expect(wrapper.find(".source-preview").text()).toBe("From account · Address");
  await choose("field-source", null);
  expect(wrapper.find(".source-preview").exists()).toBe(false);
  expect(selectBy("field-default-province").props("modelValue")).toBe("QC");
});
it("asks for a member picker before a member source can be published", async () => {
  stored.definition.sections[0]!.groups[0]!.fields.push({
    ...newField(),
    key: "insured_name",
    label: "Insured name",
  });
  await open();
  await wrapper.find('[aria-label="Edit Insured name"]').trigger("click");
  await choose("field-source", "member");
  expect(selectBy("field-source-picker")).toBeUndefined();
  expect(wrapper.text()).toContain("Add a Member picker field first.");
});
it("offers member and province conditions without stale comparison values", async () => {
  const { picker, name, address } = addSourceFields();
  await open();
  await wrapper.find('[aria-label="Edit Building value"]').trigger("click");
  const operator = () =>
    wrapper.findAllComponents(Select).find((s) => s.props("ariaLabel") === "Condition operator")!;
  const value = () =>
    wrapper.findAllComponents(Select).find((s) => s.props("ariaLabel") === "Condition value");
  const setOperator = async (next: string) => {
    operator().vm.$emit("update:modelValue", next);
    await flushPromises();
  };
  const rule = () => stored.definition.sections[0]!.groups[0]!.fields[0]!.show_when;

  await choose("rule-field", picker.id);
  expect(operator().props("options")).toEqual([
    { label: "Member chosen", value: "truthy" },
    { label: "No member chosen", value: "falsy" },
  ]);
  expect(value()).toBeUndefined();
  await setOperator("falsy");
  await click("Save draft");
  expect(rule()).toEqual({ field_id: picker.id, operator: "falsy" });

  await choose("rule-field", address.id);
  expect(value()!.props("options")).toHaveLength(13);
  value()!.vm.$emit("update:modelValue", "BC");
  await flushPromises();
  await setOperator("truthy");
  await click("Save draft");
  expect(rule()).toEqual({ field_id: address.id, operator: "truthy" });
  await setOperator("not_equals");
  await click("Save draft");
  expect(rule()).toEqual({ field_id: address.id, operator: "not_equals", value: "ON" });

  await choose("rule-field", name.id);
  await setOperator("falsy");
  await setOperator("equals");
  await click("Save draft");
  expect(rule()).toEqual({ field_id: name.id, operator: "equals", value: "" });
});
it("loads a test account into the preview and resets member choices to their defaults", async () => {
  await open();
  await click("Test form");
  expect(wrapper.find("#test-account").exists()).toBe(false);
  expect(wrapper.findComponent(Preview).props()).toEqual(
    expect.objectContaining({ context: null }),
  );

  await click("Design");
  await wrapper.find('[aria-label="Edit Building value"]').trigger("click");
  await choose("field-type", "member");
  const pickerId = stored.definition.sections[0]!.groups[0]!.fields[0]!.id;
  await click("Test form");
  const preview = () => wrapper.findComponent(Preview);
  preview().vm.$emit("update:modelValue", { [pickerId]: 8, other: "kept" });
  await flushPromises();

  const account = {
    customer_code: "DOE001",
    customer_type: "personal",
    name: "John Doe",
    email: null,
    phone: null,
    city: "Ottawa",
    province: "ON",
    matching_policy: null,
  };
  const context: SourceContext = {
    account: {
      customer_code: "DOE001",
      name: "John Doe",
      phone: null,
      email: null,
      address: { address1: null, address2: null, city: null, province: null, postal_code: null },
    },
    members: [],
    primary_insured_id: null,
  };
  mocks.search.mockResolvedValue([account]);
  mocks.sourceContext.mockRejectedValueOnce({ message: "Account not found." });
  const search = wrapper.findComponent(AutoComplete);
  search.vm.$emit("complete", { query: " Doe " });
  await flushPromises();
  expect(mocks.search).toHaveBeenCalledWith("Doe", 8);
  expect(search.props("suggestions")).toEqual([account]);

  search.vm.$emit("option-select", { value: account });
  await flushPromises();
  expect(wrapper.text()).toContain("Account not found.");
  expect(preview().props()).toEqual(expect.objectContaining({ context: null }));

  mocks.sourceContext.mockResolvedValue(context);
  search.vm.$emit("option-select", { value: account });
  await flushPromises();
  expect(mocks.sourceContext).toHaveBeenLastCalledWith("DOE001");
  expect(wrapper.text()).not.toContain("Account not found.");
  expect(wrapper.text()).toContain("Locked fields and member pickers use John Doe.");
  expect(preview().props()).toEqual(expect.objectContaining({ context }));
  expect(preview().props()).toEqual(expect.objectContaining({ modelValue: { other: "kept" } }));

  await click("Clear");
  expect(preview().props()).toEqual(expect.objectContaining({ context: null }));
  expect(wrapper.text()).toContain("Load an account to fill locked fields and member pickers.");
});

function numberBy(inputId: string) {
  return wrapper.findAllComponents(InputNumber).find((n) => n.props("inputId") === inputId)!;
}
async function setNumber(inputId: string, value: number | null) {
  numberBy(inputId).vm.$emit("update:modelValue", value);
  await flushPromises();
}
const savedGroups = () => stored.definition.sections[0]!.groups;
it("adds a repeating group with item bounds, layout and title answers", async () => {
  mocks.route.params.id = "new";
  await open();
  await wrapper.find("#rewrite-name").setValue("Vehicles");
  await click("Section");
  await click("Repeating");
  await wrapper.find("#repeat-item-label").setValue("Vehicle");
  await wrapper.find("#repeat-key").setValue("vehicles");
  await setNumber("repeat-max", 2);
  // Raising the minimum past the maximum carries the maximum with it.
  await setNumber("repeat-min", 4);
  expect([
    numberBy("repeat-min").props("modelValue"),
    numberBy("repeat-max").props("modelValue"),
  ]).toEqual([4, 4]);
  await setNumber("repeat-max", 3);
  expect(numberBy("repeat-min").props("modelValue")).toBe(3);
  expect(wrapper.text()).toContain(
    "Add a text, number, currency, date, select or radio field first.",
  );
  await click("Field");
  await wrapper.find("#field-label").setValue("Year");
  await wrapper.find("#field-key").setValue("year");
  await choose("field-type", "number");
  await click("Field");
  await wrapper.find("#field-label").setValue("Make");
  await wrapper.find("#field-key").setValue("make");
  await outline("Repeating items ·");
  const [yearTitle, makeTitle] = wrapper
    .findAllComponents(Checkbox)
    .filter((box) => String(box.props("inputId")).startsWith("repeat-title-"));
  makeTitle!.vm.$emit("update:modelValue", true);
  yearTitle!.vm.$emit("update:modelValue", true);
  await flushPromises();
  await choose("repeat-layout", "line");
  expect(wrapper.find('.rewrite-repeat [role="table"]').exists()).toBe(true);
  expect(selectBy("group-field-columns")).toBeUndefined();
  await click("Save draft");
  const group = mocks.create.mock.calls[0]![0].definition.sections[0].groups[0];
  const [year, make] = group.fields as CoverageField[];
  expect(group).toMatchObject({
    kind: "repeat",
    field_columns: 1,
    repeat: {
      key: "vehicles",
      item_label: "Vehicle",
      min_items: 3,
      max_items: 3,
      layout: "line",
      // Title answers follow field order, not the order they were ticked.
      title_field_ids: [year!.id, make!.id],
    },
  });
  expect(group.table).toBeUndefined();
});
it("saves row capacity, group labels and field width, clamping widths when capacity shrinks", async () => {
  await open();
  await outline("Building ·");
  await choose("group-placement", "span");
  expect(wrapper.findAll(".outline-item")[1]!.text()).toContain("· both");
  await choose("group-field-columns", 4);
  await choose("group-label-placement", "above");
  await wrapper.find('[aria-label="Edit Building value"]').trigger("click");
  await choose("field-cell-span", 3);
  const newLine = wrapper
    .findAllComponents(Checkbox)
    .find((item) => item.props("inputId") === "field-new-line")!;
  newLine.vm.$emit("update:modelValue", true);
  await click("Save draft");
  expect(savedGroups()[0]).toMatchObject({
    span: true,
    column: 1,
    field_columns: 4,
    field_layout: "rows",
    label_placement: "above",
  });
  expect(savedGroups()[0]!.fields[0]).toMatchObject({ cell_span: 3, new_line: true });
  await outline("Building ·");
  await choose("group-placement", "2");
  await choose("group-field-columns", 1);
  await click("Save draft");
  expect(savedGroups()[0]).toMatchObject({ span: false, column: 2, field_columns: 1 });
  expect(savedGroups()[0]!.fields[0]!.column).toBe(1);
  expect(savedGroups()[0]!.fields[0]!.cell_span).toBe(1);
});
it("reflows an old single-column group into equal cells when its capacity is edited", async () => {
  const group = stored.definition.sections[0]!.groups[0]!;
  delete group.field_layout;
  group.fields.push({ ...newField(), key: "year", label: "Year" });
  await open();
  await outline("Building ·");
  await choose("group-field-columns", 2);
  await click("Save draft");
  const saved = savedGroups()[0]!;
  expect(saved.field_layout).toBe("rows");
  expect(saved.fields.map((field) => [field.cell_span, field.new_line])).toEqual([
    [1, false],
    [1, false],
  ]);
});
it("keeps units on numbers only and strips blank rows down to a gap", async () => {
  await open();
  await wrapper.find('[aria-label="Edit Building value"]').trigger("click");
  expect(wrapper.find("#field-unit").exists()).toBe(false);
  await choose("field-type", "number");
  await wrapper.find("#field-unit").setValue("sq ft");
  await choose("field-label-display", "hidden");
  await choose("field-type", "spacer");
  expect(wrapper.find("#field-label").exists()).toBe(false);
  expect(wrapper.find("#field-key").exists()).toBe(false);
  expect(selectBy("field-label-display")).toBeUndefined();
  expect(wrapper.findAll(".outline-item").map((item) => item.text())).toContain("Blank row");
  await click("Save draft");
  expect(savedGroups()[0]!.fields[0]).toMatchObject({
    type: "spacer",
    key: "",
    label: "",
    unit: "",
    required: false,
  });
});
it("authors label-only text without data settings and preserves its cell layout", async () => {
  await open();
  await wrapper.find('[aria-label="Edit Building value"]').trigger("click");
  await choose("field-type", "label");
  await wrapper.find("#field-label").setValue("Building information");
  expect(wrapper.find("#field-key").exists()).toBe(false);
  expect(wrapper.find("#field-required").exists()).toBe(false);
  expect(selectBy("field-label-display")).toBeUndefined();
  expect(selectBy("field-source")).toBeUndefined();
  await choose("field-cell-span", "full");
  await click("Save draft");
  expect(savedGroups()[0]!.fields[0]).toMatchObject({
    type: "label",
    label: "Building information",
    key: "",
    required: false,
    source: null,
    cell_span: "full",
  });
});
it("lets plain number fields opt in to thousands separators", async () => {
  await open();
  await wrapper.find('[aria-label="Edit Building value"]').trigger("click");
  await choose("field-type", "number");
  const grouping = wrapper
    .findAllComponents(Checkbox)
    .find((checkbox) => checkbox.props("inputId") === "field-use-grouping")!;
  expect(grouping.props("modelValue")).toBe(false);
  grouping.vm.$emit("update:modelValue", true);
  await flushPromises();
  await click("Save draft");
  expect(savedGroups()[0]!.fields[0]).toMatchObject({
    type: "number",
    use_grouping: true,
  });
});
it("lets number columns opt in to thousands separators", async () => {
  const { form } = addTable();
  await open();
  await wrapper.find('[aria-label="Edit column Form"]').trigger("click");
  await choose("column-type", "number");
  const grouping = wrapper
    .findAllComponents(Checkbox)
    .find((checkbox) => checkbox.props("inputId") === "column-use-grouping")!;
  expect(grouping.props("modelValue")).toBe(false);
  grouping.vm.$emit("update:modelValue", true);
  await flushPromises();
  await click("Save draft");
  expect(savedGroups()[1]!.table!.columns.find((column) => column.id === form.id)).toMatchObject({
    type: "number",
    use_grouping: true,
  });
});
it("adds up to three row inputs and locks published input keys and types", async () => {
  addTable();
  await open();
  await wrapper.find('[aria-label="Edit row Water damage"]').trigger("click");
  await click("Input (0/3)");
  const id = () => wrapper.findAll('[id^="row-input-label-"]').at(-1)!.attributes("id")!.slice(16);
  const first = id();
  await wrapper.find(`#row-input-label-${first}`).setValue("Area");
  await wrapper.find(`#row-input-key-${first}`).setValue("sq_ft");
  await choose(`row-input-type-${first}`, "number");
  await wrapper.find(`#row-input-unit-${first}`).setValue("sq ft");
  const grouping = wrapper
    .findAllComponents(Checkbox)
    .find((checkbox) => checkbox.props("inputId") === `row-input-grouping-${first}`)!;
  expect(grouping.props("modelValue")).toBe(false);
  grouping.vm.$emit("update:modelValue", true);
  await flushPromises();
  await click("Input (1/3)");
  await click("Input (2/3)");
  const third = id();
  expect(
    wrapper
      .findAllComponents(Button)
      .find((b) => b.props("label") === "Input (3/3)")!
      .attributes("disabled"),
  ).toBeDefined();
  await wrapper.find(`[aria-label="Remove input"]`).trigger("click");
  await flushPromises();
  await outline("Extensions ·");
  expect(selectBy("table-included-side").props("modelValue")).toBe("left");
  await choose("table-included-side", "right");
  await click("Save draft");
  const saved = savedGroups()[1]!;
  expect(saved.table!.included_position).toBe("right");
  expect(saved.table!.rows[0]!.inputs).toEqual([
    expect.objectContaining({
      id: first,
      key: "sq_ft",
      label: "Area",
      type: "number",
      unit: "sq ft",
      use_grouping: true,
    }),
    expect.objectContaining({ id: third }),
  ]);
  await click("Publish");
  await wrapper.find('[aria-label="Edit row Water damage"]').trigger("click");
  expect(wrapper.find(`#row-input-key-${first}`).attributes("disabled")).toBeDefined();
  expect(selectBy(`row-input-type-${first}`).props("disabled")).toBe(true);
});
it("keeps visibility rules and published fields inside their repeating scope", async () => {
  const building = stored.definition.sections[0]!.groups[0]!;
  const limit = building.fields[0]!;
  building.fields.push({
    ...newField(),
    key: "details",
    label: "Details",
    show_when: { field_id: limit.id, operator: "equals", value: "high" },
  });
  const vehicles = newGroup("repeat");
  vehicles.title = "Vehicles";
  vehicles.fields.push({ ...newField(), key: "make", label: "Make" });
  stored.definition.sections[0]!.groups.push(vehicles);
  await open();
  await wrapper.find('[aria-label="Edit Building value"]').trigger("click");
  expect(
    (selectBy("field-group").props("options") as { label: string }[]).map((o) => o.label),
  ).toContain("Section 1 / Vehicles (repeating)");
  await choose("field-group", vehicles.id);
  expect(wrapper.text()).toContain(
    "A visibility rule can't read a field inside a different repeating group.",
  );
  expect(selectBy("field-group").props("modelValue")).toBe(building.id);
  await choose("field-type", "number");
  expect(wrapper.text()).toContain("wouldn't fit the new type");
  expect(selectBy("field-type").props("modelValue")).toBe("text");
  await choose("field-type", "checkbox");
  expect(selectBy("field-type").props("modelValue")).toBe("text");
  // Select still compares text, so the rule keeps working.
  await choose("field-type", "select");
  expect(selectBy("field-type").props("modelValue")).toBe("select");
  await choose("field-type", "text");

  await wrapper.find('[aria-label="Edit Details"]').trigger("click");
  await click("Remove from draft");
  await click("Save draft");
  await click("Publish");
  await wrapper.find('[aria-label="Edit Building value"]').trigger("click");
  await choose("field-group", vehicles.id);
  expect(wrapper.text()).toContain("Published fields can't move into or out of a repeating group");
  expect(selectBy("field-group").props("modelValue")).toBe(building.id);
  await outline("Building ·");
  expect(disabledKinds()).toEqual(["repeat", "table"]);
});
it("turns an unpublished field group into repeating items and back", async () => {
  await open();
  await outline("Building ·");
  await choose("group-kind", "repeat");
  expect(wrapper.find("#repeat-item-label").exists()).toBe(true);
  await click("Save draft");
  expect(savedGroups()[0]).toMatchObject({
    kind: "repeat",
    repeat: expect.objectContaining({ min_items: 1, layout: "stacked" }),
    fields: [expect.objectContaining({ key: "limit" })],
  });
  await choose("group-kind", "fields");
  await click("Save draft");
  expect(savedGroups()[0]!.kind).toBe("fields");
  expect(savedGroups()[0]!.repeat).toBeUndefined();
});
