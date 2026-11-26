import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import Checkbox from "primevue/checkbox";
import InputNumber from "primevue/inputnumber";
import Select from "primevue/select";
import RewriteEarningsPage from "./RewriteEarningsPage.vue";
import RewriteEarningsMonthDetailPage from "./RewriteEarningsMonthDetailPage.vue";
import type {
  RewriteEarningsMonthDetail,
  RewriteEarningsResponse,
  RewriteEarningsTransaction,
} from "@/services/policyRewriteAnalyticsApi";

const mocks = vi.hoisted(() => ({
  get: vi.fn(),
  post: vi.fn(),
  put: vi.fn(),
  patch: vi.fn(),
  delete: vi.fn(),
  toast: vi.fn(),
  downloadNative: vi.fn(),
}));
vi.mock("@/services/api", () => ({
  api: {
    get: mocks.get,
    post: mocks.post,
    put: mocks.put,
    patch: mocks.patch,
    delete: mocks.delete,
  },
}));
vi.mock("@/utils/native", () => ({
  downloadNative: mocks.downloadNative,
}));
vi.mock("primevue/usetoast", () => ({ useToast: () => ({ add: mocks.toast }) }));
vi.mock("vue-router", () => ({
  useRouter: () => ({ push: vi.fn(), back: vi.fn() }),
  useRoute: () => ({ params: { month: "2026-02" }, query: {} }),
  RouterLink: { template: "<a><slot /></a>" },
}));
vi.mock("vue3-apexcharts", () => ({
  default: { name: "ApexChart", props: ["series", "options"], template: "<div />" },
}));

const global = {
  plugins: [PrimeVue],
  directives: { tooltip: {} },
  stubs: {
    Card: { template: "<section><slot name='title'/><slot name='content'/></section>" },
    Dialog: {
      props: ["visible", "header"],
      template:
        "<div v-if='visible' data-test='dialog'><h3>{{ header }}</h3><slot /><slot name='footer' /></div>",
    },
  },
};

let wrapper: VueWrapper | undefined;
beforeEach(() => {
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(new Date(2026, 2, 10));
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  );
  vi.stubGlobal(
    "matchMedia",
    vi
      .fn()
      .mockReturnValue({ matches: false, addEventListener: vi.fn(), removeEventListener: vi.fn() }),
  );
});
afterEach(() => {
  wrapper?.unmount();
  wrapper = undefined;
  vi.useRealTimers();
  vi.resetAllMocks();
  vi.unstubAllGlobals();
});

const ok = (data: unknown) => ({ data: { success: true, data } });

function earnings(fiscalYear: number): RewriteEarningsResponse {
  return {
    fiscal_year: fiscalYear,
    period: `${fiscalYear}`,
    summary: {
      new_business: 100,
      renewal: 0,
      transaction_commission: 100,
      adjustment: 0,
      total: 100,
      policy_count: 1,
    },
    monthly: [
      {
        month: `${fiscalYear}-02`,
        new_business: 100,
        renewal: 0,
        adjustment: 0,
        total: 100,
        policy_count: 1,
      },
    ],
    by_line_of_business: [],
    by_company: [],
  };
}

describe("Rewrite Earnings adjustments", () => {
  it("creates a payment-month adjustment and reloads rewrite earnings", async () => {
    mocks.get.mockImplementation(
      async (url: string, config: { params: { fiscal_year: number } }) => {
        if (url === "/earnings-adjustments") return ok([]);
        return ok(earnings(config.params.fiscal_year));
      },
    );
    mocks.post.mockResolvedValue(ok({ id: 9, payment_month: "2026-02", amount: -42.5 }));
    wrapper = mount(RewriteEarningsPage, { global });
    await flushPromises();

    await wrapper.find('[aria-label="Edit adjustment for February 2026"]').trigger("click");
    const dialog = wrapper.find("[data-test='dialog']");
    expect(dialog.text()).toContain("Adjustment — February 2026");
    expect(dialog.text()).not.toContain("Remove adjustment");

    wrapper.findComponent(InputNumber).vm.$emit("update:modelValue", -42.5);
    await dialog.find("textarea").setValue("Accounting correction");
    const getsBeforeSave = mocks.get.mock.calls.length;
    await dialog
      .findAll("button")
      .find((b) => b.text() === "Save")!
      .trigger("click");
    await flushPromises();

    expect(mocks.post).toHaveBeenCalledExactlyOnceWith("/earnings-adjustments", {
      payment_month: "2026-02",
      amount: -42.5,
      description: "Accounting correction",
    });
    expect(mocks.get.mock.calls.slice(getsBeforeSave).map((call) => call[0])).toEqual([
      "/policy-rewrite/analytics/earnings",
      "/policy-rewrite/analytics/earnings",
      "/earnings-adjustments",
    ]);
    expect(wrapper.find("[data-test='dialog']").exists()).toBe(false);
  });

  it("edits and removes an existing adjustment by its id", async () => {
    mocks.get.mockImplementation(
      async (url: string, config: { params: { fiscal_year: number } }) => {
        if (url === "/earnings-adjustments") {
          return ok([{ id: 7, payment_month: "2026-02", amount: 25, description: "Old note" }]);
        }
        return ok(earnings(config.params.fiscal_year));
      },
    );
    mocks.delete.mockResolvedValue({ data: { success: true } });
    wrapper = mount(RewriteEarningsPage, { global });
    await flushPromises();

    await wrapper.find('[aria-label="Edit adjustment for February 2026"]').trigger("click");
    const dialog = wrapper.find("[data-test='dialog']");
    expect((dialog.find("textarea").element as HTMLTextAreaElement).value).toBe("Old note");
    await dialog
      .findAll("button")
      .find((b) => b.text() === "Remove adjustment")!
      .trigger("click");
    await flushPromises();

    expect(mocks.delete).toHaveBeenCalledExactlyOnceWith("/earnings-adjustments/7");
    expect(mocks.post).not.toHaveBeenCalled();
  });

  it("exposes upcoming FY 2027 as soon as available_fiscal_years includes it and renders KPIs for it", async () => {
    mocks.get.mockImplementation(
      async (url: string, config: { params: { fiscal_year: number } }) => {
        if (url === "/earnings-adjustments") return ok([]);
        const fy = config.params.fiscal_year;
        return ok({
          ...earnings(fy),
          available_fiscal_years: [2027, 2026],
          monthly: [
            {
              month: `${fy}-01`,
              new_business: 0,
              renewal: 650,
              adjustment: 0,
              total: 650,
              policy_count: 3,
            },
          ],
          summary: {
            new_business: 0,
            renewal: 650,
            transaction_commission: 650,
            adjustment: 0,
            total: 650,
            policy_count: 3,
          },
          by_company: [{ name: "Intact Insurance", new_business: 0, renewal: 650, total: 650, count: 3 }],
          by_line_of_business: [{ name: "Personal Auto", new_business: 0, renewal: 650, total: 650, count: 3 }],
        });
      },
    );

    wrapper = mount(RewriteEarningsPage, { global });
    await flushPromises();

    // Even in March 2026 (system time), FY 2027 must appear in the fiscal year selector!
    const fySelect = wrapper.findComponent(Select);
    const optionValues = (fySelect.props("options") as Array<{ value: number }>).map((o) => o.value);
    expect(optionValues).toContain(2027);
    expect(optionValues[0]).toBe(2027);

    // Switch to FY 2027 and verify upcoming KPIs & revenue mix render cleanly
    fySelect.vm.$emit("update:modelValue", 2027);
    fySelect.vm.$emit("change");
    await flushPromises();

    expect(wrapper.text()).toContain("Upcoming · Jan 2027");
    expect(wrapper.text()).toContain("$650");
    expect(wrapper.text()).toContain("Intact Insurance");

    // Toggle revenue mix to By LOB
    const byLobBtn = wrapper.findAll("button").find((b) => b.text().trim() === "By LOB")!;
    await byLobBtn.trigger("click");
    expect(wrapper.text()).toContain("Personal Auto");
  });

  it("caps long insurer lists to top 8 with an Other rollup, search filter, and show-all toggle", async () => {
    const twentyInsurers = Array.from({ length: 20 }, (_, i) => ({
      name: `Insurer ${String(i + 1).padStart(2, "0")}`,
      new_business: (20 - i) * 100,
      renewal: (20 - i) * 200,
      total: (20 - i) * 300,
      count: 20 - i,
    }));
    mocks.get.mockImplementation(
      async (url: string, config: { params: { fiscal_year: number } }) => {
        if (url === "/earnings-adjustments") return ok([]);
        return ok({
          ...earnings(config.params.fiscal_year),
          by_company: twentyInsurers,
        });
      },
    );

    wrapper = mount(RewriteEarningsPage, { global });
    await flushPromises();

    // Top 8 visible + Other (12 insurers) rollup
    expect(wrapper.text()).toContain("Insurer 01");
    expect(wrapper.text()).toContain("Insurer 08");
    expect(wrapper.text()).not.toContain("Insurer 09");
    expect(wrapper.text()).toContain("Other (12 insurers)");
    expect(wrapper.text()).toContain("Show all 20 insurers");

    // Filter immediately finds insurer #19 across all 20
    await wrapper.find('input[type="search"]').setValue("Insurer 19");
    expect(wrapper.text()).toContain("Insurer 19");
    expect(wrapper.text()).not.toContain("Insurer 01");

    // Clear filter and click Show all 20 insurers
    await wrapper.find('input[type="search"]').setValue("");
    const showAllBtn = wrapper
      .findAll("button")
      .find((b) => b.text().includes("Show all 20 insurers"))!;
    await showAllBtn.trigger("click");
    expect(wrapper.text()).toContain("Insurer 20");
    expect(wrapper.text()).toContain("Show top 8");
  });
});

function tx(
  ledger: RewriteEarningsTransaction["ledger"],
  policy: string,
): RewriteEarningsTransaction {
  return {
    id: 5,
    ledger,
    policy_number: policy,
    client_customer_code: "100001",
    client_name: `Client ${policy}`,
    company_name: "Insurer",
    lob_name: "Auto",
    transaction_type: "NBS",
    is_renewal: false,
    effective_date: "2026-01-05",
    statement_month: "2026-01",
    premium: 1000,
    commission_rate: 0.1,
    commission: 100,
    reconciled: false,
    reconciled_at: null,
    reconciled_by: null,
  };
}

function detail(): RewriteEarningsMonthDetail {
  return {
    month: "2026-02",
    statement_month: "2026-01",
    transactions: [tx("policy", "P-1"), tx("lifecycle", "L-1")],
    transaction_commission: 200,
    adjustment: -10,
    total_commission: 190,
    adjustments: [{ id: 3, amount: -10, description: "Statement short" }],
  };
}

describe("Rewrite Earnings month reconciliation", () => {
  it("reconciles one ledger row when policy and lifecycle ids collide", async () => {
    mocks.get.mockResolvedValue(ok(detail()));
    mocks.patch.mockResolvedValue(
      ok({
        id: 5,
        ledger: "lifecycle",
        reconciled: true,
        reconciled_at: "2026-03-10T12:00:00",
        reconciled_by: "agent@example.com",
      }),
    );
    wrapper = mount(RewriteEarningsMonthDetailPage, { global });
    await flushPromises();

    expect(wrapper.text()).toContain("Statement short");
    expect(wrapper.text()).toContain("0 / 2");
    const boxes = wrapper.findAllComponents(Checkbox);
    const lifecycle = boxes.find((b) => String(b.props("ariaLabel")).includes("L-1"))!;
    lifecycle.vm.$emit("update:modelValue", true);
    await flushPromises();

    expect(mocks.patch).toHaveBeenCalledExactlyOnceWith(
      "/policy-rewrite/analytics/earnings/transactions/lifecycle/5/reconcile",
      { reconciled: true },
    );
    expect(wrapper.text()).toContain("1 / 2");
    const states = wrapper
      .findAllComponents(Checkbox)
      .map((b) => [b.props("ariaLabel"), b.props("modelValue")]);
    expect(states).toContainEqual(["Reconciled P-1 NBS", false]);
    expect(states).toContainEqual(["Reconciled L-1 NBS", true]);
  });

  it("reverts the optimistic check and reports a failed reconcile", async () => {
    mocks.get.mockResolvedValue(ok(detail()));
    mocks.patch.mockRejectedValue(new Error("409"));
    wrapper = mount(RewriteEarningsMonthDetailPage, { global });
    await flushPromises();

    wrapper.findAllComponents(Checkbox)[0]!.vm.$emit("update:modelValue", true);
    await flushPromises();

    expect(wrapper.text()).toContain("0 / 2");
    expect(wrapper.findAllComponents(Checkbox).every((b) => b.props("modelValue") === false)).toBe(
      true,
    );
    expect(mocks.toast).toHaveBeenCalledWith(
      expect.objectContaining({ severity: "error", summary: "Could not update reconciliation" }),
    );
  });

  it("sorts transactions by Last, First for personal accounts and entity name for commercial", async () => {
    mocks.get.mockResolvedValue(
      ok({
        ...detail(),
        transactions: [
          { ...tx("policy", "P-1"), id: 1, client_name: "Sarah Reynolds", client_sort_name: "Reynolds, Sarah" },
          { ...tx("policy", "P-2"), id: 2, client_name: "Zoe Adams", client_sort_name: "Adams, Zoe" },
          {
            ...tx("policy", "P-3"),
            id: 3,
            client_name: "Maple Ridge Contracting Inc.",
            client_sort_name: "Maple Ridge Contracting Inc.",
          },
        ],
      }),
    );
    wrapper = mount(RewriteEarningsMonthDetailPage, { global });
    await flushPromises();

    const txTableBody = wrapper.findAll("tbody")[1]!;
    const rows = txTableBody.findAll("tr").map((tr) => tr.find("td").text().trim());
    expect(rows).toEqual([
      "Adams, Zoe",
      "Maple Ridge Contracting Inc.",
      "Reynolds, Sarah",
    ]);
  });

  it("downloads the monthly commission statement PDF from the month detail header", async () => {
    const pdfBlob = new Blob(["%PDF-1.4"], { type: "application/pdf" });
    mocks.get.mockImplementation(async (url: string) => {
      if (url === "/policy-rewrite/analytics/earnings/statement-pdf") {
        return {
          data: pdfBlob,
          headers: { "content-disposition": 'attachment; filename="Commission_Statement_2026-02.pdf"' },
        };
      }
      return ok(detail());
    });
    mocks.downloadNative.mockResolvedValue(null);

    wrapper = mount(RewriteEarningsMonthDetailPage, { global });
    await flushPromises();

    const pdfBtn = wrapper
      .findAll("button")
      .find((b) => b.text().includes("Download Statement PDF"))!;
    await pdfBtn.trigger("click");
    await flushPromises();

    expect(mocks.get).toHaveBeenCalledWith("/policy-rewrite/analytics/earnings/statement-pdf", {
      params: { month: "2026-02" },
      responseType: "blob",
    });
    expect(mocks.downloadNative).toHaveBeenCalledWith(
      "Commission_Statement_2026-02.pdf",
      pdfBlob,
    );
  });

  it("downloads a monthly commission statement PDF directly from the Earnings overview table", async () => {
    const pdfBlob = new Blob(["%PDF-1.4"], { type: "application/pdf" });
    mocks.get.mockImplementation(
      async (url: string, config?: { params?: { fiscal_year?: number; month?: string } }) => {
        if (url === "/earnings-adjustments") return ok([]);
        if (url === "/policy-rewrite/analytics/earnings/statement-pdf") {
          return {
            data: pdfBlob,
            headers: {
              "content-disposition": `attachment; filename="Commission_Statement_${config?.params?.month}.pdf"`,
            },
          };
        }
        return ok(earnings(config?.params?.fiscal_year ?? 2026));
      },
    );
    mocks.downloadNative.mockResolvedValue(null);

    wrapper = mount(RewriteEarningsPage, { global });
    await flushPromises();

    const rowPdfBtn = wrapper.find('button[aria-label="Download statement PDF for February 2026"]');
    expect(rowPdfBtn.exists()).toBe(true);
    await rowPdfBtn.trigger("click");
    await flushPromises();

    expect(mocks.get).toHaveBeenCalledWith("/policy-rewrite/analytics/earnings/statement-pdf", {
      params: { month: "2026-02" },
      responseType: "blob",
    });
    expect(mocks.downloadNative).toHaveBeenCalledWith(
      "Commission_Statement_2026-02.pdf",
      pdfBlob,
    );
  });
});
