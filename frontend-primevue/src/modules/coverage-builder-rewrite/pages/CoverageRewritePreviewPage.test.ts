import { afterEach, beforeEach, expect, it, vi } from "vite-plus/test";
import { reactive } from "vue";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Button from "primevue/button";
import PreviewPage from "./CoverageRewritePreviewPage.vue";
import Renderer from "../components/CoverageRewriteRenderer.vue";
import { blankDraft, newField, newGroup, newSection } from "../services/definition";
import type {
  Answers,
  CoverageDefinition,
  CoverageField,
  SourceContext,
} from "../services/coverageBuilderApi";
import type { PreviewBlock } from "../services/pageDefinition";

let wrapper: VueWrapper;
let host: HTMLIFrameElement;
let parentWindow: Window;
let post: ReturnType<typeof vi.spyOn>;
beforeEach(() => {
  let time = Date.now();
  vi.spyOn(Date, "now").mockImplementation(() => ++time);
  host = document.createElement("iframe");
  document.body.append(host);
  parentWindow = host.contentWindow!;
  post = vi.spyOn(parentWindow, "postMessage").mockImplementation(() => {});
  vi.stubGlobal("parent", parentWindow);
  vi.stubGlobal("matchMedia", () => ({
    matches: false,
    addEventListener() {},
    removeEventListener() {},
  }));
});
afterEach(() => {
  wrapper?.unmount();
  host.remove();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});
function definition() {
  const draft = blankDraft(),
    section = newSection(),
    group = newGroup();
  const name: CoverageField = {
    ...newField(),
    key: "account_name",
    label: "Account name",
    source: { entity: "account", attribute: "name", picker_field_id: null, address_type: null },
  };
  group.fields.push(name);
  section.groups.push(group);
  draft.definition.sections.push(section);
  return draft.definition;
}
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
async function render(extra: Record<string, unknown>) {
  window.dispatchEvent(
    new MessageEvent("message", {
      origin: location.origin,
      source: parentWindow,
      data: {
        type: "coverage-builder-rewrite:render",
        definition: definition(),
        answers: {},
        ...extra,
      },
    }),
  );
  await flushPromises();
}
it("renders locked values from a valid account context and includes them in checked output", async () => {
  wrapper = mount(PreviewPage, { global: { plugins: [PrimeVue] } });
  expect(post).toHaveBeenCalledWith({ type: "coverage-builder-rewrite:ready" }, location.origin);
  await render({ context });
  expect(wrapper.findComponent(Renderer).props()).toEqual(expect.objectContaining({ context }));
  expect(wrapper.get("input[readonly]").element).toHaveProperty("value", "John Doe");
  await wrapper
    .findAllComponents(Button)
    .find((button) => button.props("label") === "Check answers")!
    .trigger("click");
  await flushPromises();
  expect(wrapper.find("pre").text()).toContain('"account_name": "John Doe"');
});
it("ignores a malformed context instead of rendering untrusted data", async () => {
  wrapper = mount(PreviewPage, { global: { plugins: [PrimeVue] } });
  await render({ context: { account: "John Doe", members: "none" } });
  expect(wrapper.findComponent(Renderer).props()).toEqual(
    expect.objectContaining({ context: null }),
  );
  expect(wrapper.text()).not.toContain("John Doe");
});

function textDefinition(id: string, key: string, label: string) {
  const draft = blankDraft(),
    section = newSection(),
    group = newGroup();
  group.fields.push({ ...newField(), id, key, label });
  section.groups.push(group);
  draft.definition.sections.push(section);
  return draft.definition;
}
const dwelling: PreviewBlock = {
  id: "block-a",
  key: "dwelling",
  title: "Dwelling",
  definition: textDefinition("field-a", "limit", "Limit"),
};
const liability: PreviewBlock = {
  id: "block-b",
  key: "liability",
  title: "Liability",
  definition: textDefinition("field-b", "carrier", "Carrier"),
};
async function renderBlocks(blocks: unknown, answers: unknown = {}, extra = {}) {
  window.dispatchEvent(
    new MessageEvent("message", {
      origin: location.origin,
      source: parentWindow,
      data: { type: "coverage-builder-rewrite:render", blocks, answers, ...extra },
    }),
  );
  await flushPromises();
}
const renderers = () => wrapper.findAllComponents(Renderer);
const propsOf = <T>(found: { props(): unknown }) => found.props() as T;
const definitions = () =>
  renderers().map((item) => propsOf<{ definition: CoverageDefinition }>(item).definition);
const modelValues = () =>
  renderers().map((item) => propsOf<{ modelValue: Answers }>(item).modelValue);
const contexts = () =>
  renderers().map((item) => propsOf<{ context: SourceContext | null }>(item).context);
const button = (label: string) =>
  wrapper.findAllComponents(Button).find((item) => item.props("label") === label)!;
const lastPosted = () => post.mock.calls.at(-1)![0] as { type: string; answers: unknown };

it("stacks one headed section per component and keeps each component's answers apart", async () => {
  wrapper = mount(PreviewPage, { global: { plugins: [PrimeVue] } });
  await renderBlocks([dwelling, liability], { "block-a": { "field-a": "250000" } });

  expect(renderers()).toHaveLength(2);
  expect(definitions()).toEqual([dwelling.definition, liability.definition]);
  expect(modelValues()).toEqual([{ "field-a": "250000" }, {}]);
  const sections = wrapper.findAll('section[aria-labelledby^="preview-block-"]');
  expect(sections.map((item) => item.attributes("aria-labelledby"))).toEqual([
    "preview-block-block-a",
    "preview-block-block-b",
  ]);
  expect(wrapper.find("#preview-block-block-a").text()).toBe("Dwelling");
  expect(wrapper.find("#preview-block-block-b").text()).toBe("Liability");

  renderers()[1]!.vm.$emit("update:modelValue", { "field-b": "Acme" });
  await flushPromises();
  expect(post).toHaveBeenLastCalledWith(
    {
      type: "coverage-builder-rewrite:answers",
      answers: { "block-a": { "field-a": "250000" }, "block-b": { "field-b": "Acme" } },
    },
    location.origin,
  );
  expect(modelValues()).toEqual([{ "field-a": "250000" }, { "field-b": "Acme" }]);
});

it("posts plain answers that the host window can structured-clone", async () => {
  wrapper = mount(PreviewPage, { global: { plugins: [PrimeVue] } });
  await renderBlocks([dwelling, liability], { "block-a": { "field-a": "1" } });
  renderers()[1]!.vm.$emit("update:modelValue", { "field-b": "2" });
  await flushPromises();
  expect(lastPosted().answers).toEqual({
    "block-a": { "field-a": "1" },
    "block-b": { "field-b": "2" },
  });
  expect(() => structuredClone(lastPosted())).not.toThrow();
});

it("posts plain answers when a single component's answers hold reactive lists", async () => {
  wrapper = mount(PreviewPage, { global: { plugins: [PrimeVue] } });
  await render({});
  const answers = { features: reactive(["alarm"]), "group:items": reactive(["item-1"]) };
  wrapper.findComponent(Renderer).vm.$emit("update:modelValue", answers);
  await flushPromises();
  expect(() => structuredClone(lastPosted())).not.toThrow();
  expect(lastPosted().answers).toEqual({ features: ["alarm"], "group:items": ["item-1"] });
});

it("shares the loaded account with every component", async () => {
  wrapper = mount(PreviewPage, { global: { plugins: [PrimeVue] } });
  await renderBlocks([dwelling, liability], {}, { context });
  expect(contexts()).toEqual([context, context]);
});

it("ignores blocks or answers that fail validation and keeps what is already shown", async () => {
  wrapper = mount(PreviewPage, { global: { plugins: [PrimeVue] } });
  await renderBlocks([dwelling], { "block-a": { "field-a": "kept" } });
  const broken = { id: "block-x", key: "x", title: "X", definition: { sections: "none" } };

  await renderBlocks([dwelling, broken]);
  await renderBlocks("not blocks");
  await renderBlocks([dwelling, liability], []);
  await renderBlocks([dwelling, liability], { "block-a": "not answers" });
  expect(renderers()).toHaveLength(1);
  expect(modelValues()).toEqual([{ "field-a": "kept" }]);
});

it("reports active output under each component's key and falls back to the id for a repeated key", async () => {
  wrapper = mount(PreviewPage, { global: { plugins: [PrimeVue] } });
  const repeated: PreviewBlock = { ...liability, key: "dwelling" };
  await renderBlocks([dwelling, repeated], {
    "block-a": { "field-a": "250000" },
    "block-b": { "field-b": "Acme" },
  });
  await button("Check answers").trigger("click");
  await flushPromises();
  expect(JSON.parse(wrapper.find("pre").text())).toEqual({
    dwelling: { limit: "250000" },
    "block-b": { carrier: "Acme" },
  });
});

it("clears every component's test answers and tells the page editor", async () => {
  wrapper = mount(PreviewPage, { global: { plugins: [PrimeVue] } });
  await renderBlocks([dwelling, liability], {
    "block-a": { "field-a": "1" },
    "block-b": { "field-b": "2" },
  });
  await button("Reset test answers").trigger("click");
  await flushPromises();
  expect(lastPosted()).toEqual({ type: "coverage-builder-rewrite:answers", answers: {} });
  expect(modelValues()).toEqual([{}, {}]);
});

it("returns to a single component when the next message carries a definition", async () => {
  wrapper = mount(PreviewPage, { global: { plugins: [PrimeVue] } });
  const single = definition();
  await renderBlocks([dwelling, liability]);
  expect(renderers()).toHaveLength(2);

  await render({ definition: single, context: null });
  expect(renderers()).toHaveLength(1);
  expect(wrapper.findAll('section[aria-labelledby^="preview-block-"]')).toHaveLength(0);
  expect(definitions()).toEqual([single]);
});

const validating = () => propsOf<{ validate: boolean }>(renderers()[0]!).validate;
it("starts a fresh test session when the previewed page changes", async () => {
  const scroll = vi.spyOn(window, "scrollTo").mockImplementation(() => {});
  wrapper = mount(PreviewPage, { global: { plugins: [PrimeVue] } });
  await renderBlocks([dwelling], {}, { scope: "page-a" });
  await button("Check answers").trigger("click");
  await flushPromises();
  expect(wrapper.find("pre").exists()).toBe(true);
  expect(validating()).toBe(true);
  expect(scroll).toHaveBeenCalledTimes(1);

  await renderBlocks([dwelling], { "block-a": { "field-a": "1" } }, { scope: "page-a" });
  expect(wrapper.find("pre").exists()).toBe(true);
  expect(scroll).toHaveBeenCalledTimes(1);

  await renderBlocks([liability], {}, { scope: "page-b" });
  expect(wrapper.find("pre").exists()).toBe(false);
  expect(validating()).toBe(false);
  expect(scroll).toHaveBeenCalledTimes(2);
  expect(scroll).toHaveBeenLastCalledWith({ top: 0 });
});

it("keeps the checked output across renders that name no scope", async () => {
  const scroll = vi.spyOn(window, "scrollTo").mockImplementation(() => {});
  wrapper = mount(PreviewPage, { global: { plugins: [PrimeVue] } });
  await renderBlocks([dwelling]);
  await button("Check answers").trigger("click");
  await flushPromises();
  await renderBlocks([dwelling, liability]);
  expect(wrapper.find("pre").exists()).toBe(true);
  expect(validating()).toBe(true);
  expect(scroll).not.toHaveBeenCalled();
});

it("ignores a scope that is not text", async () => {
  const scroll = vi.spyOn(window, "scrollTo").mockImplementation(() => {});
  wrapper = mount(PreviewPage, { global: { plugins: [PrimeVue] } });
  await renderBlocks([dwelling], {}, { scope: 7 });
  expect(scroll).not.toHaveBeenCalled();
});
