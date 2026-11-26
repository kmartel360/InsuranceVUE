import { afterEach, beforeEach, describe, expect, it, vi } from "vite-plus/test";
import { flushPromises, mount, type VueWrapper } from "@vue/test-utils";
import PrimeVue from "primevue/config";
import ToastService from "primevue/toastservice";
import BudgetWorkspace from "./BudgetWorkspace.vue";
import { budgetApi, type Budget } from "@/services/budgetApi";
import type { RewriteEarningsMonthly } from "@/services/policyRewriteAnalyticsApi";

let wrapper: VueWrapper | null = null;

function sampleBudget(overrides: Partial<Budget> = {}): Budget {
  return {
    id: 1,
    user_id: 1,
    category: "Rent",
    budget_type: "expense",
    budget_group: "Housing",
    year: 2026,
    is_deductible: false,
    monthly_amounts: [
      { id: 10, budget_id: 1, month: 4, amount: 1800, actual_amount: null },
    ],
    created_at: "2026-01-01",
    updated_at: "2026-01-01",
    ...overrides,
  };
}

const sampleEarnings: RewriteEarningsMonthly[] = [
  {
    month: "2026-04",
    new_business: 3000,
    renewal: 1000,
    adjustment: 0,
    total: 4000,
    policy_count: 8,
  },
];

function mountWorkspace(propsOverrides: Record<string, unknown> = {}) {
  wrapper = mount(BudgetWorkspace, {
    props: {
      budgets: [sampleBudget()],
      earningsMonthly: sampleEarnings,
      loading: false,
      year: 2026,
      month: 4,
      periodMode: "month",
      yearOptions: [2025, 2026, 2027],
      taxCategoryOptions: [],
      taxSetAsideEnabled: false,
      taxSetAsidePct: 25,
      ...propsOverrides,
    },
    global: {
      plugins: [PrimeVue, ToastService],
      directives: { tooltip: () => {} },
      stubs: {
        Select: {
          props: ["modelValue", "options"],
          emits: ["update:modelValue"],
          template:
            '<select :value="modelValue" @change="$emit(\'update:modelValue\', Number($event.target.value))"><option v-for="o in options" :key="o" :value="o">{{ o }}</option></select>',
        },
      },
    },
  });
  return wrapper;
}

describe("BudgetWorkspace", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  afterEach(() => {
    wrapper?.unmount();
    wrapper = null;
  });

  it("shows honest unlogged actuals and live commission income without faking spent totals", () => {
    mountWorkspace();
    const text = wrapper!.text();
    expect(text).toContain("Commission Earnings");
    expect(text).toContain("0/1 logged");
    expect(text).toContain("$2,200.00"); // 4000 - 1800 left after budget
    expect(text).toContain("$4,000.00"); // left after spent (0 logged)
    expect(text).toContain("+ Log");
  });

  it("applies optional tax set-aside when enabled", () => {
    mountWorkspace({ taxSetAsideEnabled: true, taxSetAsidePct: 25 });
    const text = wrapper!.text();
    expect(text).toContain("Spendable Income");
    expect(text).toContain("−$1,000.00 reserved");
    expect(text).toContain("$3,000.00"); // spendable after 25% of $4,000
    expect(text).toContain("$1,200.00"); // left after $1,800 budget
  });

  it("saves an inline actual edit directly and emits patched", async () => {
    const updated = sampleBudget({
      monthly_amounts: [
        { id: 10, budget_id: 1, month: 4, amount: 1800, actual_amount: 1750 },
      ],
    });
    const spy = vi.spyOn(budgetApi, "updateActual").mockResolvedValue({ data: updated } as never);

    mountWorkspace();
    const logBtn = wrapper!.findAll("button").find((b) => b.text().trim() === "+ Log");
    expect(logBtn).toBeDefined();
    await logBtn!.trigger("click");
    await flushPromises();

    const input = wrapper!.find('input[type="number"]');
    expect(input.exists()).toBe(true);
    await input.setValue("1750");
    await input.trigger("keyup.enter");
    await flushPromises();

    expect(spy).toHaveBeenCalledWith(1, 4, 1750);
    expect(wrapper!.emitted("patched")?.[0]).toEqual([updated]);
  });

  it("emits open-tax-estimator when clicking the deductible YTD link", async () => {
    mountWorkspace();
    const linkBtn = wrapper!
      .findAll("button")
      .find((b) => b.text().includes("Open Tax Estimator"));
    expect(linkBtn).toBeDefined();
    await linkBtn!.trigger("click");
    expect(wrapper!.emitted("open-tax-estimator")).toHaveLength(1);
  });
});
