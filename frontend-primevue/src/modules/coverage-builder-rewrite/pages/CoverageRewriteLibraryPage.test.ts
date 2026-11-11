import { afterEach, beforeEach, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import { defineComponent, h } from "vue";
import { createMemoryHistory, createRouter, type Router } from "vue-router";
import PrimeVue from "primevue/config";
import LibraryPage from "./CoverageRewriteLibraryPage.vue";
import type { ComponentSummary } from "../services/coverageBuilderApi";

const mocks = vi.hoisted(() => ({ list: vi.fn() }));
vi.mock("../services/coverageBuilderApi", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../services/coverageBuilderApi")>()),
  coverageBuilderApi: { list: mocks.list },
}));

const Blank = defineComponent({ render: () => h("div") });
let router: Router;
let wrapper: VueWrapper;
const component = (overrides: Partial<ComponentSummary>): ComponentSummary => ({
  id: 1,
  name: "Dwelling",
  description: "",
  version: 1,
  published_version: 0,
  has_unpublished_changes: true,
  updated_at: "2026-11-10",
  updated_by: "Admin",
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
        path: "/admin/coverage-builder-rewrite/:id",
        name: "coverage-builder-rewrite-editor",
        component: Blank,
      },
    ],
  });
  await router.push({ name: "coverage-builder-rewrite" });
});
afterEach(() => {
  wrapper?.unmount();
  vi.restoreAllMocks();
});

it("shows the library tabs with Components current and a way to reach the pages library", async () => {
  mocks.list.mockResolvedValue([component({ id: 8, name: "Dwelling" })]);
  wrapper = mount(LibraryPage, { global: { plugins: [PrimeVue, router] } });
  await flushPromises();

  const nav = wrapper.find('nav[aria-label="Coverage Builder Rewrite libraries"]');
  const tab = (label: string) => nav.findAll("a").find((item) => item.text() === label)!;
  expect(tab("Components").attributes("aria-current")).toBe("page");
  expect(tab("Pages").attributes("aria-current")).toBeUndefined();
  expect(wrapper.text()).toContain("Dwelling");

  await tab("Pages").trigger("click");
  await flushPromises();
  expect(router.currentRoute.value.name).toBe("coverage-builder-rewrite-pages");
});
