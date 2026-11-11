import { afterEach, beforeEach, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Button from "primevue/button";
import Select from "primevue/select";
import Tag from "primevue/tag";
import Section from "./CoverageRewriteFormPageSection.vue";
import type { FormRow } from "../services/formDefinition";
import type { PageSummary } from "../services/pagesApi";

const option = (id: number, name: string): PageSummary => ({
  id,
  name,
  description: "",
  kind: "standard",
  version: 2,
  published_version: 1,
  has_unpublished_changes: false,
  placement_count: 1,
  updated_at: "2026-11-10",
  updated_by: "Test",
  versions: [],
});
const row = (overrides: Partial<FormRow> = {}): FormRow => ({
  id: "r1",
  key: "property",
  name: "Property",
  version: 1,
  newer: 0,
  components: "Dwelling, Roof",
  loading: false,
  frozen: false,
  error: "",
  warning: "",
  loadError: "",
  previousPageCount: 0,
  ruleSources: [],
  ruleSourcesLoading: false,
  ruleSourcesError: "",
  ...overrides,
});

let wrapper: VueWrapper;
beforeEach(() => {
  let time = Date.now();
  vi.spyOn(Date, "now").mockImplementation(() => ++time);
  vi.stubGlobal("matchMedia", () => ({
    matches: false,
    addEventListener() {},
    removeEventListener() {},
  }));
});
afterEach(() => {
  wrapper?.unmount();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

function open(props: Record<string, unknown> = {}) {
  wrapper = mount(Section, {
    props: {
      headingId: "pages-heading",
      heading: "Pages",
      help: "Always part of the form.",
      pickerId: "add-page",
      label: "Add page",
      placeholder: "Choose a published page",
      options: [option(1, "Property"), option(2, "Liability")],
      pickerEmpty: "No published regular pages yet.",
      hint: "",
      rows: [],
      allowRules: false,
      emptyRows: "No pages yet.",
      atLimit: false,
      limitMessage: "A form holds up to 50 pages.",
      listLabel: "Pages in form order",
      ...props,
    },
    global: { plugins: [PrimeVue], stubs: { RouterLink: { template: "<a><slot /></a>" } } },
  });
}
const button = (label: string) =>
  wrapper.findAllComponents(Button).find((item) => item.props("label") === label)!;
const picker = () => wrapper.findComponent(Select);
const keyInput = (id: string) => wrapper.find<HTMLInputElement>(`#placement-key-${id}`);

it("lists each page in order with its version, components and key", () => {
  open({
    rows: [
      row(),
      row({ id: "r2", key: "liability", name: "Liability", version: 3, components: "Driver" }),
    ],
  });
  const items = wrapper.findAll("ol[aria-label='Pages in form order'] > li");
  expect(items).toHaveLength(2);
  expect(items[0]!.text()).toContain("Property");
  expect(items[0]!.text()).toContain("Dwelling, Roof");
  expect(items[1]!.text()).toContain("Liability");
  expect(wrapper.findAllComponents(Tag).map((item) => item.props("value"))).toEqual(["v1", "v3"]);
  expect(keyInput("r1").element.value).toBe("property");
  expect(keyInput("r2").element.value).toBe("liability");
  expect(wrapper.find("h3").text()).toBe("Pages");
  expect(wrapper.find("section").attributes("aria-labelledby")).toBe("pages-heading");
  expect(wrapper.find("#placement-r1-up").attributes("disabled")).toBeDefined();
  expect(wrapper.find("#placement-r1-down").attributes("disabled")).toBeUndefined();
  expect(wrapper.find("#placement-r2-up").attributes("disabled")).toBeUndefined();
  expect(wrapper.find("#placement-r2-down").attributes("disabled")).toBeDefined();
});

it("explains an empty list instead of drawing one", () => {
  open();
  expect(wrapper.text()).toContain("No pages yet.");
  expect(wrapper.find("ol").exists()).toBe(false);
});

it("reports the chosen page and shows the placeholder again", async () => {
  open();
  expect(wrapper.find("label").attributes("for")).toBe("add-page");
  expect(picker().props("inputId")).toBe("add-page");
  expect(picker().props("options")).toHaveLength(2);
  picker().vm.$emit("update:modelValue", 2);
  await flushPromises();
  expect(wrapper.emitted("add")).toEqual([[2]]);
  expect(picker().props("modelValue")).toBeNull();

  picker().vm.$emit("update:modelValue", 1);
  await flushPromises();
  expect(wrapper.emitted("add")).toEqual([[2], [1]]);
});

it("reports every action with the row it came from", async () => {
  open({
    rows: [
      row({ newer: 2 }),
      row({ id: "r2", key: "liability", name: "Liability", loadError: "That version is gone." }),
    ],
  });
  await wrapper.find("#placement-r2-up").trigger("click");
  await wrapper.find("#placement-r1-down").trigger("click");
  await wrapper.find("#placement-r2-remove").trigger("click");
  await keyInput("r1").setValue("home");
  await button("Update to v2").trigger("click");
  await button("Retry").trigger("click");
  expect(wrapper.emitted("shift")).toEqual([
    ["r2", -1],
    ["r1", 1],
  ]);
  expect(wrapper.emitted("remove")).toEqual([["r2"]]);
  expect(wrapper.emitted("set-key")).toEqual([["r1", "home"]]);
  expect(wrapper.emitted("update-pin")).toEqual([["r1"]]);
  expect(wrapper.emitted("retry")).toEqual([["r2"]]);
});

it("labels the move and remove buttons with the page they act on", () => {
  open({ rows: [row(), row({ id: "r2", name: "Liability", key: "liability" })] });
  for (const label of [
    "Move Property up",
    "Move Property down",
    "Remove Property",
    "Move Liability up",
  ])
    expect(wrapper.find(`[aria-label="${label}"]`).exists()).toBe(true);
});

it("shows what is wrong with a page next to its key", () => {
  open({
    rows: [
      row({ loading: true, components: "", frozen: true, newer: 2 }),
      row({
        id: "r2",
        key: "Bad",
        name: "Liability",
        error: "Start with a lowercase letter.",
        warning: '"Driver" is also on "Flood".',
        loadError: "That version is gone.",
      }),
    ],
  });
  expect(wrapper.text()).toContain("Loading components…");
  expect(wrapper.text()).toContain("Version 2 is available.");
  expect(keyInput("r1").attributes("disabled")).toBeDefined();
  expect(wrapper.text()).toContain("Locked because a published version uses this key.");
  expect(keyInput("r2").attributes("disabled")).toBeUndefined();
  expect(keyInput("r2").attributes("aria-invalid")).toBe("true");
  expect(keyInput("r2").attributes("aria-describedby")).toBe("placement-error-r2");
  expect(wrapper.find("#placement-error-r2").text()).toBe("Start with a lowercase letter.");
  expect(wrapper.find("#placement-error-r2").attributes("role")).toBe("alert");
  expect(wrapper.text()).toContain('"Driver" is also on "Flood".');
  expect(wrapper.text()).toContain("This page version could not be loaded: That version is gone.");
  expect(keyInput("r1").attributes("aria-describedby")).toBeUndefined();
  expect(wrapper.find("#placement-error-r1").exists()).toBe(false);
});

it("points to the pages that are not listed yet, unless the list is full", () => {
  open({ hint: "1 unpublished regular page isn't listed." });
  expect(wrapper.text()).toContain("1 unpublished regular page isn't listed.");
  expect(wrapper.text()).toContain("Open pages");
  expect(picker().props("disabled")).toBe(false);

  wrapper.unmount();
  open({ hint: "1 unpublished regular page isn't listed.", atLimit: true });
  expect(picker().props("disabled")).toBe(true);
  expect(wrapper.text()).toContain("A form holds up to 50 pages.");
  expect(wrapper.text()).not.toContain("Open pages");
});

it("passes the empty-picker message through", () => {
  open({ options: [], pickerEmpty: "Every published regular page is already in this form." });
  expect(picker().props("emptyMessage")).toBe(
    "Every published regular page is already in this form.",
  );
});

it("offers visibility rules only when configured and requests prior page fields on open", async () => {
  open({
    allowRules: true,
    rows: [row({ previousPageCount: 1 })],
  });
  expect(wrapper.text()).toContain("Add visibility rule");
  await button("Add visibility rule")!.trigger("click");
  expect(wrapper.emitted("request-rule-sources")).toEqual([["r1"]]);
  expect(wrapper.text()).toContain(
    "This page is always shown unless an earlier page's answer matches.",
  );

  wrapper.unmount();
  open({ allowRules: false, rows: [row({ previousPageCount: 1 })] });
  expect(wrapper.text()).not.toContain("visibility rule");
});
