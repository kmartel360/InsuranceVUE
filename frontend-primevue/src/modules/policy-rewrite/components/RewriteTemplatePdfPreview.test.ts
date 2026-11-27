import { afterEach, beforeEach, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Button from "primevue/button";
import Preview from "./RewriteTemplatePdfPreview.vue";

const mocks = vi.hoisted(() => ({
  getDocument: vi.fn(),
  getPage: vi.fn(),
  render: vi.fn(),
  destroy: vi.fn(),
  cancel: vi.fn(),
}));
vi.mock("pdfjs-dist", () => ({ GlobalWorkerOptions: {}, getDocument: mocks.getDocument }));
let wrapper: VueWrapper;
beforeEach(() => {
  vi.resetAllMocks();
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      disconnect() {}
    },
  );
  mocks.render.mockReturnValue({ promise: Promise.resolve(), cancel: mocks.cancel });
  mocks.getPage.mockResolvedValue({
    getViewport: ({ scale }: { scale: number }) => ({ width: 612 * scale, height: 792 * scale }),
    render: mocks.render,
  });
  mocks.getDocument.mockReturnValue({
    promise: Promise.resolve({ numPages: 2, getPage: mocks.getPage }),
    destroy: mocks.destroy,
  });
});
afterEach(() => {
  wrapper?.unmount();
  vi.unstubAllGlobals();
});

it("sizes the actual canvas before rendering and supports multiple PDF pages", async () => {
  wrapper = mount(Preview, {
    props: { src: "blob:local-source" },
    global: { plugins: [PrimeVue] },
  });
  await flushPromises();
  const canvas = wrapper.find("canvas").element;
  expect(canvas.width).toBeGreaterThan(300);
  expect(canvas.height / canvas.width).toBeCloseTo(792 / 612, 2);
  expect(mocks.render).toHaveBeenCalledWith(expect.objectContaining({ canvas }));
  expect(wrapper.text()).toContain("Page 1 of 2");
  wrapper
    .findAllComponents(Button)
    .find((button) => button.attributes("aria-label") === "Next PDF page")!
    .vm.$emit("click");
  await flushPromises();
  expect(mocks.getPage).toHaveBeenLastCalledWith(2);
  expect(wrapper.text()).toContain("Page 2 of 2");
  wrapper.unmount();
  expect(mocks.destroy).toHaveBeenCalledOnce();
});

it("shows a clear failure when a PDF cannot be opened", async () => {
  mocks.getDocument.mockReturnValue({
    promise: Promise.reject(new Error("Invalid PDF")),
    destroy: mocks.destroy,
  });
  wrapper = mount(Preview, { props: { src: "blob:invalid" }, global: { plugins: [PrimeVue] } });
  await flushPromises();
  expect(wrapper.text()).toContain("Invalid PDF");
  expect(mocks.render).not.toHaveBeenCalled();
});

it("disposes the previous PDF and ignores its late result after the source changes", async () => {
  let resolve!: (pdf: { numPages: number }) => void;
  const pending = new Promise<{ numPages: number }>((done) => {
    resolve = done;
  });
  const destroyOld = vi.fn();
  mocks.getDocument.mockReturnValueOnce({ promise: pending, destroy: destroyOld });
  wrapper = mount(Preview, { props: { src: "blob:old" }, global: { plugins: [PrimeVue] } });
  await flushPromises();
  await wrapper.setProps({ src: "blob:new" });
  await flushPromises();
  expect(destroyOld).toHaveBeenCalledOnce();
  expect(wrapper.text()).toContain("Page 1 of 2");
  resolve({ numPages: 9 });
  await flushPromises();
  expect(wrapper.text()).toContain("Page 1 of 2");
});

it("renders interactive clickable field overlays from PDF annotations", async () => {
  mocks.getPage.mockResolvedValue({
    getViewport: ({ scale }: { scale: number }) => ({
      width: 612 * scale,
      height: 792 * scale,
      convertToViewportRectangle: (rect: number[]) => [
        rect[0]! * scale,
        (792 - rect[3]!) * scale,
        rect[2]! * scale,
        (792 - rect[1]!) * scale,
      ],
    }),
    render: mocks.render,
    getAnnotations: vi.fn().mockResolvedValue([
      { subtype: "Widget", fieldName: "PolicyNo", rect: [100, 600, 300, 624] },
      { subtype: "Link", rect: [10, 10, 50, 20] },
    ]),
  });
  wrapper = mount(Preview, {
    props: {
      src: "blob:interactive",
      fields: [{ name: "PolicyNo", status: "data", summary: "Policy › Policy Number" }],
    },
    global: { plugins: [PrimeVue] },
  });
  await flushPromises();

  const overlay = wrapper.find('button[aria-label="Select PDF field PolicyNo"]');
  expect(overlay.exists()).toBe(true);
  await overlay.trigger("click");
  expect(wrapper.emitted("select-field")).toEqual([["PolicyNo"]]);
});

it("loads Blob PDFs directly as Uint8Array bytes without fetching a blob: URL", async () => {
  const blob = new Blob(["%PDF-1.4"], { type: "application/pdf" });
  wrapper = mount(Preview, {
    props: { src: blob },
    global: { plugins: [PrimeVue] },
  });
  await flushPromises();
  expect(mocks.getDocument).toHaveBeenCalledWith(
    expect.objectContaining({
      data: expect.any(Uint8Array),
      enableXfa: false,
    }),
  );
  const firstArg = mocks.getDocument.mock.calls[0]?.[0] as Record<string, unknown>;
  expect(firstArg.url).toBeUndefined();
});
