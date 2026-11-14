import { expect, it, vi } from "vite-plus/test";
import router from "./index";
import { flushPromises, mount } from "@vue/test-utils";
import AppSidebar from "@/components/layout/AppSidebar.vue";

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
  ["/prospects/import-auto-quote", "/prospects/import-quote"],
])("redirects retired URL %s without opening a legacy workspace", async (from, to) => {
  await router.push(from);
  expect(router.currentRoute.value.fullPath).toBe(to);
});
