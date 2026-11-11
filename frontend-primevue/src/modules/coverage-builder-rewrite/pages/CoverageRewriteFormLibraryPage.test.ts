import { afterEach, beforeEach, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import { KeepAlive, defineComponent, h } from "vue";
import { createMemoryHistory, createRouter, type Router } from "vue-router";
import { AxiosError } from "axios";
import PrimeVue from "primevue/config";
import Button from "primevue/button";
import Tag from "primevue/tag";
import LibraryPage from "./CoverageRewriteFormLibraryPage.vue";
import type { FormSummary } from "../services/formsApi";

const mocks = vi.hoisted(() => ({ list: vi.fn() }));
vi.mock("../services/formsApi", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../services/formsApi")>()),
  formsApi: { list: mocks.list },
}));

const Blank = defineComponent({ render: () => h("div") });
let router: Router;
let wrapper: VueWrapper;
const row = (overrides: Partial<FormSummary>): FormSummary => ({
  id: 1,
  name: "Home",
  description: "",
  version: 1,
  published_version: 0,
  has_unpublished_changes: true,
  page_count: 0,
  specialty_count: 0,
  updated_at: "2026-11-10",
  updated_by: "Admin",
  versions: [],
  ...overrides,
});
beforeEach(async () => {
  vi.resetAllMocks();
  let time = Date.now();
  vi.spyOn(Date, "now").mockImplementation(() => ++time);
  router = createRouter({
    history: createMemoryHistory(),
    routes: [
      {
        path: "/admin/coverage-builder-rewrite",
        name: "coverage-builder-rewrite",
        component: Blank,
      },
      {
        path: "/admin/coverage-builder-rewrite/pages",
        name: "coverage-builder-rewrite-pages",
        component: Blank,
      },
      {
        path: "/admin/coverage-builder-rewrite/forms",
        name: "coverage-builder-rewrite-forms",
        component: Blank,
      },
      {
        path: "/admin/coverage-builder-rewrite/forms/:id",
        name: "coverage-builder-rewrite-form-editor",
        component: Blank,
      },
    ],
  });
  await router.push({ name: "coverage-builder-rewrite-forms" });
});
afterEach(() => {
  wrapper?.unmount();
  vi.restoreAllMocks();
});

async function open() {
  wrapper = mount(LibraryPage, { global: { plugins: [PrimeVue, router] } });
  await flushPromises();
}
const button = (label: string) =>
  wrapper.findAllComponents(Button).find((item) => item.props("label") === label)!;
const tags = () => wrapper.findAllComponents(Tag).map((tag) => tag.props());

it("lists each form with its page counts, status and published version", async () => {
  mocks.list.mockResolvedValue([
    row({ id: 4, name: "Home draft", page_count: 2 }),
    row({
      id: 5,
      name: "Auto form",
      published_version: 3,
      has_unpublished_changes: false,
      page_count: 6,
      specialty_count: 2,
      updated_by: "Sam",
    }),
    row({ id: 6, name: "Condo", published_version: 1, page_count: 4 }),
  ]);
  await open();

  const rows = wrapper.findAll("tbody tr").map((item) => item.text());
  expect(rows).toHaveLength(3);
  expect(rows[0]).toContain("Home draft");
  expect(rows[0]).toContain("Draft");
  expect(rows[0]).toContain("—");
  expect(rows[1]).toContain("Published");
  expect(rows[1]).toContain("Sam");
  expect(rows[2]).toContain("Unpublished changes");
  expect(tags()).toEqual([
    expect.objectContaining({ value: "Draft", severity: "warn" }),
    expect.objectContaining({ value: "Published", severity: "success" }),
    expect.objectContaining({ value: "Unpublished changes", severity: "warn" }),
  ]);
  const counts = (index: number) =>
    wrapper
      .findAll("tbody tr")
      [index]!.findAll("td")
      .map((cell) => cell.text());
  expect(counts(1).slice(1, 3)).toEqual(["6", "2"]);
  const link = wrapper.findAll("tbody a").find((item) => item.text() === "Auto form")!;
  expect(link.attributes("href")).toBe("/admin/coverage-builder-rewrite/forms/5");
});

it("explains that pages must be published first when no forms exist", async () => {
  mocks.list.mockResolvedValue([]);
  await open();
  expect(wrapper.text()).toContain("No forms yet.");
  expect(wrapper.text()).toContain("Publish at least one page, then create a form");
});

it("shows the failure and loads again when staff choose Retry", async () => {
  mocks.list.mockRejectedValueOnce(
    new AxiosError("Request failed", "ERR_BAD_RESPONSE", undefined, undefined, {
      status: 500,
      statusText: "",
      headers: {},
      config: {} as never,
      data: { success: false, error: "Server error", message: "The library is unavailable." },
    }),
  );
  mocks.list.mockResolvedValueOnce([row({ id: 4, name: "Home draft" })]);
  await open();
  expect(wrapper.text()).toContain("The library is unavailable.");
  expect(wrapper.find("table").exists()).toBe(false);

  await button("Retry").trigger("click");
  await flushPromises();
  expect(mocks.list).toHaveBeenCalledTimes(2);
  expect(wrapper.text()).not.toContain("The library is unavailable.");
  expect(wrapper.text()).toContain("Home draft");
});

it("starts a new form in the editor", async () => {
  mocks.list.mockResolvedValue([]);
  await open();
  await button("New form").trigger("click");
  await flushPromises();
  expect(router.currentRoute.value.name).toBe("coverage-builder-rewrite-form-editor");
  expect(router.currentRoute.value.params.id).toBe("new");
});

it("marks Forms as the current library and lets staff switch to Pages and Components", async () => {
  mocks.list.mockResolvedValue([]);
  await open();
  const nav = wrapper.find('nav[aria-label="Coverage Builder Rewrite libraries"]');
  const tab = (label: string) => nav.findAll("a").find((item) => item.text() === label)!;
  expect(nav.findAll("a").map((item) => item.text())).toEqual(["Components", "Pages", "Forms"]);
  expect(tab("Forms").attributes("aria-current")).toBe("page");
  expect(tab("Pages").attributes("aria-current")).toBeUndefined();
  expect(tab("Pages").attributes("href")).toBe("/admin/coverage-builder-rewrite/pages");

  await tab("Pages").trigger("click");
  await flushPromises();
  expect(router.currentRoute.value.name).toBe("coverage-builder-rewrite-pages");
  expect(tab("Pages").attributes("aria-current")).toBe("page");
  expect(tab("Forms").attributes("aria-current")).toBeUndefined();
});

it("reloads the list when the cached page is shown again", async () => {
  mocks.list.mockResolvedValue([]);
  const Host = defineComponent({
    props: { show: { type: Boolean, default: true } },
    setup: (props) => () => h(KeepAlive, null, props.show ? [h(LibraryPage)] : []),
  });
  wrapper = mount(Host, { global: { plugins: [PrimeVue, router] } });
  await flushPromises();
  expect(mocks.list).toHaveBeenCalledOnce();

  await wrapper.setProps({ show: false });
  await wrapper.setProps({ show: true });
  await flushPromises();
  expect(mocks.list).toHaveBeenCalledTimes(2);
});
