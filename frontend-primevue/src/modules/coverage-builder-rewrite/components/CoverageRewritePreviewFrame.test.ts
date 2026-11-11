import { afterEach, beforeEach, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Frame from "./CoverageRewritePreviewFrame.vue";

vi.mock("vue-router", () => ({
  useRouter: () => ({ resolve: () => ({ href: "/coverage-builder-rewrite/preview" }) }),
}));

let wrapper: VueWrapper;
let posted: ReturnType<typeof vi.fn>;
beforeEach(() => {
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      disconnect() {}
    },
  );
});
afterEach(() => {
  wrapper?.unmount();
  vi.unstubAllGlobals();
});

async function mountFrame(message: Record<string, unknown>) {
  wrapper = mount(Frame, {
    props: { message, note: "" },
    attachTo: document.body,
    global: { plugins: [PrimeVue] },
  });
  const preview = wrapper.get("iframe").element.contentWindow!;
  posted = vi.fn();
  preview.postMessage = posted as unknown as Window["postMessage"];
  return preview;
}
async function fromPreview(preview: Window, data: Record<string, unknown>) {
  window.dispatchEvent(
    new MessageEvent("message", { origin: location.origin, source: preview, data }),
  );
  await flushPromises();
}
const renders = () => posted.mock.calls.map(([data]) => data as Record<string, unknown>);

it("does not echo the preview's own answers back, but sends changes made by the host", async () => {
  const definition = { sections: [] };
  const preview = await mountFrame({ definition, answers: {} });
  await fromPreview(preview, { type: "coverage-builder-rewrite:ready" });
  expect(renders()).toEqual([{ type: "coverage-builder-rewrite:render", definition, answers: {} }]);

  // The preview reports two quick changes; the host stores each one as its own answers.
  await fromPreview(preview, { type: "coverage-builder-rewrite:answers", answers: { a: ["1"] } });
  expect(wrapper.emitted("answers")).toEqual([[{ a: ["1"] }]]);
  await wrapper.setProps({ message: { definition, answers: { a: ["1"] } } });
  await fromPreview(preview, {
    type: "coverage-builder-rewrite:answers",
    answers: { a: ["1", "2"] },
  });
  await wrapper.setProps({ message: { definition, answers: { a: ["1", "2"] } } });
  await flushPromises();
  expect(renders()).toHaveLength(1);

  // Answers the host changed itself, a new definition and a reloaded preview are all sent.
  await wrapper.setProps({ message: { definition, answers: {} } });
  await flushPromises();
  expect(renders().at(-1)).toEqual(expect.objectContaining({ answers: {} }));
  const next = { sections: [{ id: "s" }] };
  await wrapper.setProps({ message: { definition: next, answers: {} } });
  await flushPromises();
  expect(renders().at(-1)).toEqual(expect.objectContaining({ definition: next }));
  await fromPreview(preview, { type: "coverage-builder-rewrite:ready" });
  expect(renders()).toHaveLength(4);
});

it("ignores answers from any window other than its own preview", async () => {
  await mountFrame({ answers: {} });
  await fromPreview(window, { type: "coverage-builder-rewrite:answers", answers: { a: "x" } });
  expect(wrapper.emitted("answers")).toBeUndefined();
});
