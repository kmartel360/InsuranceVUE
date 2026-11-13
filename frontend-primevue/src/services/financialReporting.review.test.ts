// Characterization evidence for design_review/financial_reporting_review.md.
// Includes regressions for the approved reporting fixes.
import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, shallowMount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import { dashboardApi } from "./dashboardApi";
import EarningsMonthDetailPage from "@/pages/analytics/EarningsMonthDetailPage.vue";
import DashboardCardContent from "@/pages/dashboard/DashboardCardContent.vue";
import ClientFinancialsTab from "@/components/accounts/ClientFinancialsTab.vue";
import type { EarningsMonthly } from "./analyticsApi";

const mocks = vi.hoisted(() => ({ get: vi.fn() }));
vi.mock("@/services/api", () => ({ api: { get: mocks.get } }));
vi.mock("vue-router", () => ({
  useRouter: () => ({ push: vi.fn() }),
  useRoute: () => ({ params: { month: "2026-02" }, query: {} }),
  RouterLink: { template: "<a><slot /></a>" },
}));
vi.mock("primevue/usetoast", () => ({ useToast: () => ({ add: vi.fn() }) }));
vi.mock("vue3-apexcharts", () => ({
  default: { name: "ApexChart", props: ["series", "options"], template: "<div />" },
}));

let wrapper: VueWrapper | undefined;
beforeEach(() => {
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(new Date(2026, 10, 3));
  vi.stubGlobal("matchMedia", vi.fn().mockReturnValue({
    matches: false,
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  }));
});
afterEach(() => {
  wrapper?.unmount();
  wrapper = undefined;
  vi.useRealTimers();
  vi.resetAllMocks();
  vi.unstubAllGlobals();
});

function monthRow(month: string, commission: number, adjustment = 0): EarningsMonthly {
  return {
    month, new_business: commission, renewal: 0, adjustment,
    total: commission + adjustment, policy_count: 1,
  };
}

type StatsBody = Record<string, number>;
const STATS_URL = "/policy-rewrite/analytics/dashboard/stats";

/** Answer the batched rewrite dashboard-stats call from a per-statement-month body. */
function statsBatch(body: (month: string) => StatsBody) {
  return async (url: string, config: { params: { months: string } }) => {
    expect(url).toBe(STATS_URL);
    const months = config.params.months.split(",");
    return { data: { success: true, data: Object.fromEntries(months.map((m) => [m, body(m)])) } };
  };
}

function requestedMonths(callIndex = 0): string[] {
  const call = mocks.get.mock.calls[callIndex] as [string, { params: { months: string } }];
  return call[1].params.months.split(",");
}

describe("Financial reporting review evidence", () => {
  it("shows a real financial-history error and allows retry without showing empty success", async () => {
    mocks.get.mockRejectedValueOnce({
      isAxiosError: true,
      response: { data: { message: "Recorded agent commission is missing for transaction 42." } },
    });
    wrapper = mount(ClientFinancialsTab, {
      props: { customerCode: "123456" },
      global: { plugins: [PrimeVue] },
    });
    await flushPromises();
    expect(wrapper.text()).toContain("Recorded agent commission is missing for transaction 42.");
    expect(wrapper.text()).not.toContain("No financial data available.");
    expect(wrapper.text()).not.toContain("Lifetime Agent Commission");
    mocks.get.mockResolvedValueOnce({ data: { success: true, data: {
      lifetime_commission: 0, lifetime_premium: 1000,
      transactions: [], policy_summary: [], yearly_summary: [],
    } } });
    await wrapper.find("button").trigger("click");
    await flushPromises();
    expect(mocks.get).toHaveBeenCalledTimes(2);
    expect(mocks.get).toHaveBeenLastCalledWith("/accounts/123456/financials");
    expect(wrapper.text()).toContain("Lifetime Agent Commission");
    expect(wrapper.text()).toContain("$0.00");
    expect(wrapper.text()).toContain("Quotes, pending transactions and insurer gross estimates are excluded.");
    expect(wrapper.text()).not.toContain("Recorded agent commission is missing");
  });

  it("keeps November production separate from January–November payment YTD", async () => {
    mocks.get.mockImplementation(statsBatch(() => ({
      newbusinesscommission: 1, renewalcommission: 0, totalcommission: 1,
      adjustment: 0, adjustedcommission: 1,
      newbusinesspremium: 10, renewalpremium: 0, totalpremium: 10,
    })));
    expect((await dashboardApi.getMonthStats()).totalpremium).toBe(10);
    expect(mocks.get).toHaveBeenLastCalledWith(STATS_URL, { params: { months: "2026-11" } });
    mocks.get.mockClear();
    const result = await dashboardApi.getYtdEarnings();
    expect(mocks.get).toHaveBeenCalledTimes(1);
    const months = requestedMonths().slice(0, 11);
    expect(months).toEqual(["2025-12", ...Array.from({ length: 10 }, (_, i) =>
      `2026-${String(i + 1).padStart(2, "0")}`)]);
    expect(result.totalcommission).toBe(11);
    expect(result.months_label).toBe("Jan–Nov");
    expect(result.next_payment_label).toBe("Dec 2026");
    expect(result.next_payment_commission).toBe(1);
  });

  it("limits December YTD to twelve payments and separates next January", async () => {
    vi.setSystemTime(new Date(2026, 11, 3));
    mocks.get.mockImplementation(statsBatch(() => ({
      newbusinesscommission: 1, renewalcommission: 0, totalcommission: 1,
      adjustment: 0, adjustedcommission: 1,
      newbusinesspremium: 10, renewalpremium: 0, totalpremium: 10,
    })));
    const result = await dashboardApi.getYtdEarnings();
    expect(mocks.get).toHaveBeenCalledTimes(1);
    const months = requestedMonths();
    expect(months).toHaveLength(25);
    expect(result.totalcommission).toBe(12);
    expect(result.prev_totalcommission).toBe(12);
    expect(result.months_label).toBe("Jan–Dec");
    expect(months[0]).toBe("2025-12");
    expect(months[11]).toBe("2026-11");
    expect(months[12]).toBe("2024-12");
    expect(months[24]).toBe("2026-12");
    expect(result.next_payment_label).toBe("Jan 2027");
  });

  it.each(Array.from({ length: 12 }, (_, i) => i + 1))(
    "uses exactly %i payment months for both YTD years",
    async (currentMonth) => {
      vi.setSystemTime(new Date(2026, currentMonth - 1, 3));
      const currentStatement = `2026-${String(currentMonth).padStart(2, "0")}`;
      mocks.get.mockImplementation(statsBatch((month) => {
        const isNext = month === currentStatement;
        const adjustment = isNext ? -25 : month === "2025-12" ? -5 : month === "2024-12" ? 7 : 0;
        const transaction = isNext ? 1000 : 10;
        return {
          newbusinesscommission: transaction, renewalcommission: 0,
          totalcommission: transaction, adjustment, adjustedcommission: transaction + adjustment,
          newbusinesspremium: transaction * 10, renewalpremium: 0, totalpremium: transaction * 10,
        };
      }));
      const result = await dashboardApi.getYtdEarnings();
      const expected = ["2025-12", ...Array.from({ length: currentMonth - 1 }, (_, i) =>
        `2026-${String(i + 1).padStart(2, "0")}`)];
      expect(mocks.get).toHaveBeenCalledTimes(1);
      expect(requestedMonths()).toEqual([
        ...expected,
        ...expected.map((month) => `${Number(month.slice(0, 4)) - 1}${month.slice(4)}`),
        currentStatement,
      ]);
      expect(result.totalcommission).toBe(currentMonth * 10 - 5);
      expect(result.prev_totalcommission).toBe(currentMonth * 10 + 7);
      expect(result.totalpremium).toBe(currentMonth * 100);
      expect(result.prev_totalpremium).toBe(currentMonth * 100);
      expect(result.adjustment).toBe(-5);
      expect(result.prev_adjustment).toBe(7);
      expect(result.next_payment_commission).toBe(975);
      expect(result.next_payment_adjustment).toBe(-25);
      if (currentMonth === 1) expect(result.months_label).toBe("Jan");
    },
  );

  it("renders next month's adjusted expectation outside the YTD comparison", async () => {
    mocks.get.mockImplementation(statsBatch(() => ({
      newbusinesscommission: 100, renewalcommission: 0, totalcommission: 100,
      adjustment: -25, adjustedcommission: 75,
      newbusinesspremium: 1000, renewalpremium: 0, totalpremium: 1000,
    })));
    const ytdEarnings = await dashboardApi.getYtdEarnings();
    wrapper = mount(DashboardCardContent, {
      props: { cardId: "ytd-earnings" },
      global: {
        plugins: [PrimeVue],
        provide: { dashCtx: {
          ytdEarnings, currentYear: 2026, loadingYtd: false, ytdError: null,
          loadYtdEarnings: vi.fn(), commissionTrend: [],
          fmtDash: (value: number) => `$${value}`,
          ytdDelta: () => "0%", ytdDeltaClass: () => "",
        } },
        stubs: { Card: { template: "<section><slot name='title'/><slot name='content'/></section>" } },
      },
    });
    expect(wrapper.text()).toContain("Jan–Nov 2026 vs 2025");
    expect(wrapper.text()).toContain("Next expected payment · Dec 2026");
    expect(wrapper.text()).toContain("$75");
    expect(wrapper.text()).toContain("Excluded from YTD. Includes $-25 in adjustments.");
    expect(wrapper.text()).toContain("Expected amounts are not confirmed receipts.");
  });

  it("includes prior-only months in matching, zero-filled YTD and YoY calendars", async () => {
    const { default: EarningsPage } = await import("@/pages/analytics/EarningsPage.vue");
    mocks.get.mockImplementation(async (url: string, config?: { params: { fiscal_year: number } }) => {
      if (url === "/earnings-adjustments") return { data: { data: [] } };
      const current = config?.params.fiscal_year === 2026;
      return {
        data: {
          fiscal_year: current ? 2026 : 2025,
          monthly: current
            ? [monthRow("2026-02", 100, 25)]
            : [monthRow("2025-01", 200), monthRow("2025-02", 50)],
          summary: { total: current ? 125 : 250, new_business: current ? 100 : 250,
            renewal: 0, policy_count: current ? 1 : 2 },
          by_line_of_business: [], by_company: [],
        },
      };
    });
    wrapper = shallowMount(EarningsPage, {
      global: {
        stubs: {
          Card: { template: "<section><slot name='title'/><slot name='content'/></section>" },
          ApexChart: false,
        },
        directives: { tooltip: {} },
      },
    });
    await flushPromises();
    const ytd = wrapper.findAll("section").find((section) => section.text().includes("YTD Comparison"))!;
    expect(ytd.text()).toContain("prior: $250");
    expect(ytd.text()).toContain("Jan–Nov 2026");
    expect(ytd.text()).toContain("11 months");
    const monthlyChart = wrapper.findAllComponents({ name: "ApexChart" })[0]!;
    expect(monthlyChart.props("series")).toEqual([
      { name: "New Business", data: [100] }, { name: "Renewal", data: [0] },
      { name: "Adjustments", data: [25] },
    ]);
    expect(ytd.text()).toContain("$125");
    const yoyChart = wrapper.findAllComponents({ name: "ApexChart" })[2]!;
    expect(yoyChart.props("series")).toEqual([
      { name: "FY 2026", data: [0, 125, ...Array(9).fill(0)] },
      { name: "FY 2025", data: [200, 50, ...Array(9).fill(0)] },
    ]);
    expect(yoyChart.props("options").xaxis.categories).toHaveLength(11);
  });

  it.each([
    { month: 1, selectedYear: 2026, emptyCurrent: false, count: 1, total: 15, prior: 25 },
    { month: 11, selectedYear: 2026, emptyCurrent: false, count: 11, total: 15, prior: 25 },
    { month: 12, selectedYear: 2026, emptyCurrent: false, count: 12, total: 1014, prior: 802 },
    { month: 11, selectedYear: 2026, emptyCurrent: true, count: 11, total: 0, prior: 25 },
    { month: 1, selectedYear: 2025, emptyCurrent: false, count: 12, total: 1014, prior: 802 },
  ])("aligns comparisons for $month/2026, selected $selectedYear, empty=$emptyCurrent",
    async ({ month, selectedYear, emptyCurrent, count, total, prior }) => {
      vi.setSystemTime(new Date(2026, month - 1, 3));
      const { default: EarningsPage } = await import("@/pages/analytics/EarningsPage.vue");
      mocks.get.mockImplementation(async (url: string, config?: { params: { fiscal_year: number } }) => {
        if (url === "/earnings-adjustments") return { data: { data: [] } };
        const year = config!.params.fiscal_year;
        const current = year === selectedYear;
        return { data: {
          fiscal_year: year,
          monthly: current
            ? emptyCurrent ? [] : [monthRow(`${year}-01`, 20, -5), monthRow(`${year}-12`, 999)]
            : [monthRow(`${year}-01`, 0, 25), monthRow(`${year}-12`, 777)],
          summary: { total: 0, new_business: 0, renewal: 0, policy_count: 0 },
          by_line_of_business: [], by_company: [],
        } };
      });
      wrapper = shallowMount(EarningsPage, { global: {
        stubs: {
          Card: { template: "<section><slot name='title'/><slot name='content'/></section>" },
          ApexChart: false,
        },
        directives: { tooltip: {} },
      } });
      await flushPromises();
      expect(mocks.get.mock.calls[0]?.[1].params.fiscal_year).toBe(2026);
      if (selectedYear !== 2026) {
        const select = wrapper.findComponent({ name: "Select" });
        select.vm.$emit("update:modelValue", selectedYear);
        select.vm.$emit("change");
        await flushPromises();
      }
      const comparison = wrapper.findAll("section").find((section) =>
        section.text().includes(selectedYear === 2026 ? "YTD Comparison" : "Full Year Comparison"))!;
      expect(comparison.text()).toContain(`${count} month${count === 1 ? "" : "s"}`);
      expect(comparison.text()).toContain(`prior: $${prior}`);
      const chart = wrapper.findAllComponents({ name: "ApexChart" })[2]!;
      const series = chart.props("series");
      expect(series[0].data).toHaveLength(count);
      expect(series[1].data).toHaveLength(count);
      expect(series[0].data.reduce((sum: number, value: number) => sum + value, 0)).toBe(total);
      expect(series[1].data.reduce((sum: number, value: number) => sum + value, 0)).toBe(prior);
      expect(comparison.text()).toContain(`$${total.toLocaleString("en-CA")}`);
    },
  );

  it.each([
    { rate: 0.1, expected: "10.00%" },
    { rate: 0.125, expected: "12.50%" },
    { rate: 0, expected: "0.00%" },
    { rate: null, expected: "—" },
  ])("renders fractional insurer rate $rate as $expected and preserves cents", async ({ rate, expected }) => {
    mocks.get.mockResolvedValue({
      data: {
        month: "2026-02", statement_month: "2026-01",
        transaction_commission: 12.34, adjustment: -2.01, total_commission: 10.33,
        adjustments: [{ id: 2, amount: -2.01, description: "Synthetic correction" }],
        transactions: [{
          id: 1, policy_number: "REVIEW-1", client_customer_code: "123456",
          client_name: "Synthetic account", company_name: "Synthetic insurer",
          lob_name: "Auto", transaction_type: "NBS", is_renewal: false,
          premium: 1234.56, commission_rate: rate, commission: 12.34,
          reconciled: false, reconciled_at: null, reconciled_by: null,
        }],
      },
    });
    wrapper = mount(EarningsMonthDetailPage, {
      global: {
        plugins: [PrimeVue],
        stubs: {
          Card: { template: "<section><slot name='title'/><slot name='content'/></section>" },
          DataTable: false,
          Column: false,
        },
      },
    });
    await flushPromises();
    expect(wrapper.text()).toContain("Insurer Rate");
    expect(wrapper.text()).toContain(expected);
    expect(wrapper.text()).not.toContain("0.1%");
    expect(wrapper.text()).toContain("$12.34");
    expect(wrapper.text()).toContain("$10.33");
    expect(wrapper.text()).toContain("-$2.01");
    expect(wrapper.text()).toContain("Synthetic correction");
    expect(wrapper.text()).toContain("Adjusted Commission");
  });

  it("uses the complete rewrite Book of Business aggregate rather than a policy page", async () => {
    const book = {
      summary: { total_policies: 305, total_premium: 1234567.89, total_commission: 98765.43 },
      companies: [],
    };
    mocks.get.mockResolvedValue({ data: { success: true, data: book } });
    expect(await dashboardApi.getActivePoliciesSummary()).toEqual(book);
    expect(mocks.get).toHaveBeenCalledExactlyOnceWith(
      "/policy-rewrite/analytics/book-of-business",
      { params: { active_only: true } },
    );
  });

  it("keeps YTD adjustments separate and includes them in both comparison totals", async () => {
    mocks.get.mockImplementation(statsBatch((month) => {
      const adjustment = month === "2026-04" ? -248 : month === "2025-04" ? 25 : 0;
      return {
        newbusinesscommission: 60, renewalcommission: -10, totalcommission: 50,
        adjustment, adjustedcommission: 50 + adjustment,
        newbusinesspremium: 1000, renewalpremium: 0, totalpremium: 1000,
      };
    }));
    const result = await dashboardApi.getYtdEarnings();
    expect(result.newbusinesscommission).toBe(660);
    expect(result.renewalcommission).toBe(-110);
    expect(result.adjustment).toBe(-248);
    expect(result.totalcommission).toBe(302);
    expect(result.prev_adjustment).toBe(25);
    expect(result.prev_totalcommission).toBe(575);
    expect(result.months_label).toBe("Jan–Nov");
  });

  it.each([0, 25.10, -25.10])("renders an adjustment-only month with amount %s", async (amount) => {
    mocks.get.mockResolvedValue({
      data: {
        month: "2026-02", statement_month: "2026-01", transactions: [],
        transaction_commission: 0, adjustment: amount, total_commission: amount,
        adjustments: [{ id: 1, amount, description: "Adjustment-only month" }],
      },
    });
    wrapper = mount(EarningsMonthDetailPage, {
      global: {
        plugins: [PrimeVue],
        stubs: { Card: { template: "<section><slot name='title'/><slot name='content'/></section>" } },
      },
    });
    await flushPromises();
    expect(wrapper.text()).toContain("Adjustment-only month");
    expect(wrapper.text()).toContain("No transactions for this month.");
    expect(wrapper.text()).toContain(new Intl.NumberFormat("en-CA", {
      style: "currency", currency: "CAD", minimumFractionDigits: 2, maximumFractionDigits: 2,
    }).format(amount));
    expect(wrapper.text()).not.toContain("No manual adjustments");
  });

  it("propagates adjustment load failures rather than returning an unadjusted YTD success", async () => {
    mocks.get.mockRejectedValue(new Error("Adjustment query failed"));
    await expect(dashboardApi.getYtdEarnings()).rejects.toThrow("Adjustment query failed");
  });
});
