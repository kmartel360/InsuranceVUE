import { afterEach, beforeEach, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Button from "primevue/button";
import PreviewPage from "./CoverageRewritePreviewPage.vue";
import Renderer from "../components/CoverageRewriteRenderer.vue";
import { blankDraft, newField, newGroup, newSection } from "../services/definition";
import type { CoverageField, SourceContext } from "../services/coverageBuilderApi";

let wrapper: VueWrapper;
let host: HTMLIFrameElement;
let parentWindow: Window;
let post: ReturnType<typeof vi.spyOn>;
beforeEach(() => {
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
  expect(wrapper.text()).toContain("John Doe");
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
