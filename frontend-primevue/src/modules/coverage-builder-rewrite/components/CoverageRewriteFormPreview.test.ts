import { afterEach, beforeEach, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Button from "primevue/button";
import Select from "primevue/select";
import Preview from "./CoverageRewriteFormPreview.vue";
import PagePreview from "./CoverageRewritePagePreview.vue";
import { blankDraft, newField, newGroup, newSection } from "../services/definition";
import type { PreviewPage } from "../services/formDefinition";
import type { FormVisibilityRule } from "../services/formsApi";
import type { PageAnswers, PreviewBlock } from "../services/pageDefinition";

vi.mock("vue-router", () => ({
  useRouter: () => ({ resolve: () => ({ href: "/coverage-builder-rewrite/preview" }) }),
}));

const block = (id: string, title: string): PreviewBlock => ({
  id,
  key: id,
  title,
  definition: blankDraft().definition,
});
const page = (id: string, name: string, overrides: Partial<PreviewPage> = {}): PreviewPage => ({
  id,
  name,
  blocks: [block(`${id}-block`, name)],
  error: "",
  ...overrides,
});
const A = page("a", "Property");
const B = page("b", "Liability");
const S = page("s", "Water damage");
const T = page("t", "Flood");

let wrapper: VueWrapper;
beforeEach(() => {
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
});
afterEach(() => {
  wrapper?.unmount();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

function open(
  props: {
    pages?: PreviewPage[];
    specialty?: PreviewPage[];
    modelValue?: Record<string, PageAnswers>;
  },
  attachTo?: HTMLElement,
) {
  wrapper = mount(Preview, {
    ...(attachTo ? { attachTo } : {}),
    props: { pages: [], specialty: [], modelValue: {}, ...props },
    global: { plugins: [PrimeVue] },
  });
}
const tabs = () => wrapper.findAll('[role="tab"]').map((item) => item.text());
const tab = (label: string) =>
  wrapper.findAll('[role="tab"]').find((item) => item.text() === label)!;
const frame = () => wrapper.findComponent(PagePreview);
const frameProps = () =>
  frame().props() as {
    blocks: PreviewBlock[];
    modelValue: PageAnswers;
    scope: string;
    note: string;
    failureAction: string;
  };
const titles = () => frameProps().blocks.map((item) => item.title);
const hidden = () => (frame().element as HTMLElement).style.display === "none";
const picker = () => wrapper.findComponent(Select);
const pickerNames = () => (picker().props("options") as PreviewPage[]).map((item) => item.name);
const button = (label: string) =>
  wrapper.findAllComponents(Button).find((item) => item.props("label") === label);
async function chooseSpecialty(id: string) {
  picker().vm.$emit("update:modelValue", id);
  await flushPromises();
}

it("asks for a regular page when there is nothing to preview", () => {
  open({});
  expect(wrapper.text()).toContain("Add a regular page to preview the form.");
  expect(tabs()).toEqual([]);
  expect(frame().exists()).toBe(false);
  expect(picker().exists()).toBe(false);
  expect(wrapper.emitted("activate")).toBeUndefined();
});

it("shows the first page and reports which page is active", async () => {
  open({ pages: [A, B] });
  expect(tabs()).toEqual(["Property", "Liability"]);
  expect(wrapper.emitted("activate")).toEqual([["a"]]);
  expect(titles()).toEqual(["Property"]);
  expect(frameProps().scope).toBe("a");
  expect(frameProps().note).toContain("never saved with the form");
  expect(frameProps().failureAction).toBe("reload this form");
  expect(hidden()).toBe(false);

  await tab("Liability").trigger("click");
  await flushPromises();
  expect(wrapper.emitted("activate")).toEqual([["a"], ["b"]]);
  expect(titles()).toEqual(["Liability"]);
  expect(frameProps().scope).toBe("b");
  expect(wrapper.findAllComponents(PagePreview)).toHaveLength(1);
});

it("keeps each page's test answers apart", async () => {
  const mine: Record<string, PageAnswers> = { a: { "a-block": { limit: 5 } } };
  open({ pages: [A, B], modelValue: mine });
  expect(frameProps().modelValue).toEqual({ "a-block": { limit: 5 } });

  await tab("Liability").trigger("click");
  await flushPromises();
  expect(frameProps().modelValue).toEqual({});

  frame().vm.$emit("update:modelValue", { "b-block": { driver: 4 } });
  expect(wrapper.emitted("update:modelValue")).toEqual([
    [{ a: { "a-block": { limit: 5 } }, b: { "b-block": { driver: 4 } } }],
  ]);
});

it("says when a page is still loading and offers a retry when it failed", async () => {
  open({
    pages: [
      page("a", "Property", { blocks: null }),
      page("b", "Liability", { blocks: null, error: "That version is gone." }),
    ],
  });
  expect(wrapper.find('[role="status"]').text()).toBe("Loading page…");
  expect(hidden()).toBe(true);
  expect(titles()).toEqual([]);

  await tab("Liability").trigger("click");
  await flushPromises();
  expect(wrapper.text()).toContain("This page version could not be loaded: That version is gone.");
  expect(wrapper.text()).not.toContain("Loading page…");
  await button("Retry")!.trigger("click");
  expect(wrapper.emitted("retry")).toEqual([["b"]]);
});

it("shows a page as soon as its components arrive", async () => {
  open({ pages: [page("a", "Property", { blocks: null })] });
  expect(hidden()).toBe(true);
  await wrapper.setProps({ pages: [A] });
  expect(hidden()).toBe(false);
  expect(titles()).toEqual(["Property"]);
  expect(wrapper.find('[role="status"]').exists()).toBe(false);
});

it("adds a specialty page to the preview from the list and removes it again", async () => {
  const host = document.createElement("div");
  document.body.append(host);
  open(
    {
      pages: [A, B],
      specialty: [S, T],
      modelValue: { a: { "a-block": { limit: 1 } }, s: { "s-block": { water: 2 } } },
    },
    host,
  );
  expect(pickerNames()).toEqual(["Water damage", "Flood"]);
  const pickerId = picker().props("inputId") as string;
  expect(pickerId).toMatch(/^form-preview-add-specialty-/);
  expect(wrapper.find(`label[for="${pickerId}"]`).exists()).toBe(true);
  expect(button("Remove from preview")).toBeUndefined();

  await chooseSpecialty("s");
  expect(tabs()).toEqual(["Property", "Liability", "Water damage · specialty"]);
  expect(wrapper.emitted("activate")).toEqual([["a"], ["s"]]);
  expect(titles()).toEqual(["Water damage"]);
  expect(frameProps().modelValue).toEqual({ "s-block": { water: 2 } });
  expect(picker().props("modelValue")).toBeNull();
  expect(pickerNames()).toEqual(["Flood"]);

  await button("Remove from preview")!.trigger("click");
  await flushPromises();
  expect(tabs()).toEqual(["Property", "Liability"]);
  expect(wrapper.emitted("update:modelValue")).toEqual([[{ a: { "a-block": { limit: 1 } } }]]);
  expect(frameProps().scope).toBe("b");
  expect(pickerNames()).toEqual(["Water damage", "Flood"]);
  expect(button("Remove from preview")).toBeUndefined();
  expect(document.activeElement?.id).toBe(pickerId);
  host.remove();
});

it("keeps showing the same page when the form's pages are reordered", async () => {
  open({ pages: [A, B] });
  await wrapper.setProps({ pages: [B, A] });
  expect(tabs()).toEqual(["Liability", "Property"]);
  expect(frameProps().scope).toBe("a");

  await tab("Liability").trigger("click");
  await flushPromises();
  await wrapper.setProps({ pages: [A, B] });
  expect(tabs()).toEqual(["Property", "Liability"]);
  expect(frameProps().scope).toBe("b");
  expect(wrapper.emitted("activate")).toEqual([["a"], ["b"]]);
});

it("falls back to the first page when the page being shown leaves the form", async () => {
  open({ pages: [A, B], specialty: [S] });
  await chooseSpecialty("s");
  expect(frameProps().scope).toBe("s");

  await wrapper.setProps({ specialty: [T] });
  expect(tabs()).toEqual(["Property", "Liability"]);
  expect(frameProps().scope).toBe("a");
  expect(wrapper.emitted("activate")).toEqual([["a"], ["s"], ["a"]]);

  await tab("Liability").trigger("click");
  await flushPromises();
  await wrapper.setProps({ pages: [A] });
  expect(tabs()).toEqual(["Property"]);
  expect(frameProps().scope).toBe("a");
});

it("hides regular pages until an earlier controller answer matches", async () => {
  const controller = { ...newField(), id: "in-flood-zone", type: "checkbox" as const };
  const definition = blankDraft().definition;
  const section = newSection();
  const group = newGroup();
  group.fields.push(controller);
  section.groups.push(group);
  definition.sections.push(section);
  const source = page("location", "Location", {
    blocks: [{ ...block("location-block", "Location"), definition }],
  });
  const showWhen: FormVisibilityRule = {
    page_placement_id: source.id,
    component_placement_id: "location-block",
    field_id: controller.id,
    operator: "equals",
    value: true,
  };
  const conditional = page("flood", "Flood", { show_when: showWhen });
  open({ pages: [source, conditional] });
  expect(tabs()).toEqual(["Location"]);

  await wrapper.setProps({
    modelValue: { location: { "location-block": { [controller.id]: true } } },
  });
  expect(tabs()).toEqual(["Location", "Flood"]);
});
