import { expect, it, vi } from "vite-plus/test";
import router from "./index";
import { flushPromises, mount, shallowMount } from "@vue/test-utils";
import { defineComponent } from "vue";
import AppSidebar from "@/components/layout/AppSidebar.vue";
import AdminPage from "@/pages/admin/AdminPage.vue";

vi.mock("@/stores/auth", () => ({
  useAuthStore: () => ({
    init: vi.fn(),
    isAuthenticated: true,
    isAdmin: true,
  }),
}));

vi.mock("@/services/prospectsApi", () => ({
  prospectsApi: { listXDates: vi.fn().mockResolvedValue([]) },
}));

it("shows one rewrite-backed link for each daily policy workflow", async () => {
  await router.push("/dashboard");
  const navigate = vi.spyOn(router, "push");
  const wrapper = mount(AppSidebar, {
    props: { collapsed: false },
    global: { plugins: [router] },
  });
  await flushPromises();
  const labels = wrapper.findAll("nav button").map((button) => button.text());
  for (const label of ["Earnings", "Renewals", "Book of Business"]) {
    expect(labels.filter((text) => text === label)).toHaveLength(1);
  }
  expect(labels).not.toContain("Commercial Coverage Gaps");
  for (const retired of ["Report", "Statements", "Auto Policies", "Home Policies"]) {
    expect(labels).not.toContain(retired);
  }
  expect(labels.some((text) => text.startsWith("Rewrite"))).toBe(false);
  await wrapper
    .findAll("nav button")
    .find((button) => button.text() === "Earnings")!
    .trigger("click");
  expect(navigate).toHaveBeenLastCalledWith("/rewrite-earnings");
  await navigate.mock.results.at(-1)?.value;
  expect(router.currentRoute.value.name).toBe("rewrite-earnings");
  wrapper.unmount();
  navigate.mockRestore();
});

it("removes legacy policy maintenance and report links from Admin", () => {
  const wrapper = shallowMount(AdminPage, {
    global: {
      plugins: [router],
      stubs: {
        Card: defineComponent({ template: "<div><slot name='content' /></div>" }),
        RouterLink: defineComponent({
          props: ["to"],
          template: "<a :href='to'><slot :navigate='() => {}' :isActive='false' /></a>",
        }),
      },
    },
  });
  const links = wrapper.findAll("a").map((link) => link.attributes("href"));
  expect(links).toContain("/admin/policy-rewrite/document-templates");
  expect(links).toContain("/admin/document-categories");
  expect(links).toContain("/admin/coverage-builder-rewrite");
  for (const retired of [
    "/admin/document-templates",
    "/admin/data-migration",
    "/admin/data-cleanup",
    "/admin/commission-reports",
    "/admin/application-builder",
    "/admin/step-builder",
    "/statements",
  ]) {
    expect(links).not.toContain(retired);
  }
  wrapper.unmount();
});

it.each([
  ["/earnings?fiscal_year=2026", "/rewrite-earnings?fiscal_year=2026"],
  ["/earnings/2026-02?fiscal_year=2026", "/rewrite-earnings/2026-02?fiscal_year=2026"],
  ["/book-of-business?active_only=true", "/rewrite-book-of-business?active_only=true"],
  ["/renewals?window=60", "/rewrite-renewals?window=60"],
  ["/accounts/123456/quotes/new/2", "/accounts/123456?tab=quotes"],
  ["/auto-policies/42/assets", "/rewrite-book-of-business"],
  ["/home-policies/42/change", "/rewrite-book-of-business"],
  ["/commercial-coverage-v2/42", "/rewrite-book-of-business"],
  ["/admin/step-builder/3", "/admin/coverage-builder-rewrite"],
  ["/admin/application-builder", "/admin/coverage-builder-rewrite"],
  ["/admin/commercial-coverage-gaps", "/admin/coverage-builder-rewrite"],
  ["/admin/document-templates", "/admin/policy-rewrite/document-templates"],
  ["/admin/document-templates/9/field-mapping", "/admin/policy-rewrite/document-templates"],
  ["/admin/template-management", "/admin/coverage-builder-rewrite"],
  ["/admin/legacy-coverage-sections", "/admin/coverage-builder-rewrite"],
  ["/admin/data-cleanup", "/admin"],
  ["/admin/data-migration", "/admin"],
  ["/admin/commission-reports", "/rewrite-earnings"],
  ["/reports", "/rewrite-book-of-business"],
  ["/prospects/import-auto-quote", "/prospects/import-quote"],
])("redirects retired URL %s without opening a legacy workspace", async (from, to) => {
  await router.push(from);
  expect(router.currentRoute.value.fullPath).toBe(to);
});
