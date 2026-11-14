import { afterEach, expect, it, vi } from "vite-plus/test";
import { shallowMount, type VueWrapper } from "@vue/test-utils";
import BudgetPage from "./budget/BudgetPage.vue";
import TaxEstimatorPage from "./tax/TaxEstimatorPage.vue";
import type { RewriteEarningsMonthly } from "@/services/policyRewriteAnalyticsApi";

const mocks = vi.hoisted(() => ({ get: vi.fn() }));
vi.mock("@/services/api", () => ({ api: { get: mocks.get } }));
vi.mock("primevue/usetoast", () => ({ useToast: () => ({ add: vi.fn() }) }));
vi.mock("vue", async (importOriginal) => ({
  ...(await importOriginal<typeof import("vue")>()),
  onMounted: vi.fn(),
}));

let wrapper: VueWrapper | undefined;
afterEach(() => {
  wrapper?.unmount();
  vi.resetAllMocks();
  vi.useRealTimers();
});

const monthly: RewriteEarningsMonthly[] = [
  {
    month: "2026-01",
    new_business: 80,
    renewal: 10,
    adjustment: 10,
    total: 100,
    policy_count: 2,
  },
];

it("uses rewrite monthly payments for budget income without falling back after an error", async () => {
  mocks.get.mockResolvedValue({ data: { data: { monthly } } });
  wrapper = shallowMount(BudgetPage, { global: { directives: { tooltip: () => {} } } });
  const vm = wrapper.vm as typeof wrapper.vm & {
    selectedYear: number;
    earningsMonthly: RewriteEarningsMonthly[];
    earningsError: string;
    loadEarnings: () => Promise<void>;
  };
  await vm.loadEarnings();
  expect(mocks.get).toHaveBeenCalledExactlyOnceWith("/policy-rewrite/analytics/earnings", {
    params: { fiscal_year: vm.selectedYear },
  });
  expect(vm.earningsMonthly).toEqual(monthly);
  mocks.get.mockRejectedValue(new Error("Unavailable"));
  await vm.loadEarnings();
  expect(mocks.get).toHaveBeenCalledTimes(2);
  expect(vm.earningsError).toContain("Budget actuals may be out of date");
});

it("uses rewrite totals for tax revenue and reports failure instead of reading legacy totals", async () => {
  vi.useFakeTimers();
  mocks.get.mockResolvedValue({ data: { data: { summary: { total: 100 } } } });
  wrapper = shallowMount(TaxEstimatorPage);
  const vm = wrapper.vm as typeof wrapper.vm & {
    taxYear: number;
    grossRevenue: number;
    earningsError: string;
    loadEarningsData: () => Promise<void>;
  };
  await vm.loadEarningsData();
  expect(mocks.get).toHaveBeenCalledExactlyOnceWith("/policy-rewrite/analytics/earnings", {
    params: { fiscal_year: vm.taxYear },
  });
  expect(vm.grossRevenue).toBe(100);
  mocks.get.mockRejectedValue(new Error("Unavailable"));
  await vm.loadEarningsData();
  expect(mocks.get).toHaveBeenCalledTimes(2);
  expect(vm.grossRevenue).toBe(100);
  expect(vm.earningsError).toContain("Review revenue");
});
