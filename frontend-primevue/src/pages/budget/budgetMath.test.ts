import { describe, expect, it } from "vite-plus/test";
import type { Budget, Debt } from "@/services/budgetApi";
import type { RewriteEarningsMonthly } from "@/services/policyRewriteAnalyticsApi";
import {
  buildDebtPayoffPlan,
  computeBudgetCashFlow,
  periodActualSummary,
} from "./budgetMath";

function makeBudget(overrides: Partial<Budget> & { id: number; category: string }): Budget {
  return {
    user_id: 1,
    budget_type: "expense",
    budget_group: "Housing",
    year: 2026,
    is_deductible: false,
    monthly_amounts: Array.from({ length: 12 }, (_, i) => ({
      id: i + 1,
      budget_id: overrides.id,
      month: i + 1,
      amount: 500,
      actual_amount: null,
    })),
    created_at: "2026-01-01",
    updated_at: "2026-01-01",
    ...overrides,
  };
}

describe("budgetMath", () => {
  it("never fakes unentered actuals as 100% spent", () => {
    const groceries = makeBudget({ id: 1, category: "Groceries", budget_group: "Food" });
    const summary = periodActualSummary(groceries, 3, "month");
    expect(summary.hasAny).toBe(false);
    expect(summary.total).toBe(0);

    const flow = computeBudgetCashFlow({
      budgets: [groceries],
      earningsMonthly: [],
      year: 2026,
      month: 3,
      mode: "month",
      taxSetAsideEnabled: false,
      taxSetAsidePct: 25,
    });

    expect(flow.plannedExpenses).toBe(500);
    expect(flow.actualExpenses).toBe(0);
    expect(flow.loggedExpenseCount).toBe(0);
    expect(flow.totalExpenseCount).toBe(1);
    expect(flow.budgetRoomLeft).toBe(500);
  });

  it("combines live commission earnings with other income rows and applies optional tax set-aside", () => {
    const otherIncome = makeBudget({
      id: 10,
      category: "Spouse Income",
      budget_type: "income",
      budget_group: "Employment",
      monthly_amounts: [
        { id: 1, budget_id: 10, month: 4, amount: 2000, actual_amount: 2100 },
      ],
    });
    const rent = makeBudget({
      id: 11,
      category: "Rent",
      budget_type: "expense",
      budget_group: "Housing",
      is_deductible: true,
      monthly_amounts: [
        { id: 2, budget_id: 11, month: 4, amount: 1800, actual_amount: 1800 },
      ],
    });
    const marketing = makeBudget({
      id: 12,
      category: "Ads",
      budget_type: "expense",
      budget_group: "Business",
      is_deductible: true,
      monthly_amounts: [
        { id: 3, budget_id: 12, month: 4, amount: 400, actual_amount: null },
      ],
    });
    const earnings: RewriteEarningsMonthly[] = [
      {
        month: "2026-04",
        new_business: 3000,
        renewal: 1000,
        adjustment: 0,
        total: 4000,
        policy_count: 10,
      },
    ];

    const withTax = computeBudgetCashFlow({
      budgets: [otherIncome, rent, marketing],
      earningsMonthly: earnings,
      year: 2026,
      month: 4,
      mode: "month",
      taxSetAsideEnabled: true,
      taxSetAsidePct: 25,
    });

    expect(withTax.commissionIncome).toBe(4000);
    expect(withTax.actualIncome).toBe(6100);
    expect(withTax.taxSetAside).toBe(1000); // 25% of $4,000 commission
    expect(withTax.spendableIncome).toBe(5100);
    expect(withTax.plannedExpenses).toBe(2200);
    expect(withTax.actualExpenses).toBe(1800);
    expect(withTax.loggedExpenseCount).toBe(1);
    expect(withTax.remainingAfterBudget).toBe(2900);
    expect(withTax.remainingAfterActuals).toBe(3300);

    const withoutTax = computeBudgetCashFlow({
      budgets: [otherIncome, rent, marketing],
      earningsMonthly: earnings,
      year: 2026,
      month: 4,
      mode: "month",
      taxSetAsideEnabled: false,
      taxSetAsidePct: 25,
    });
    expect(withoutTax.taxSetAside).toBe(0);
    expect(withoutTax.spendableIncome).toBe(6100);
    expect(withoutTax.remainingAfterBudget).toBe(3900);
  });

  it("rolls paid-off minimums forward and compares avalanche vs snowball properly", () => {
    const debts: Debt[] = [
      {
        id: 1,
        user_id: 1,
        name: "Small Card",
        debt_type: "credit_card",
        balance: 1000,
        interest_rate: 0.12,
        minimum_payment: 100,
        credit_limit: 5000,
        notes: null,
        is_active: true,
        created_at: "2026-01-01",
        updated_at: "2026-01-01",
      },
      {
        id: 2,
        user_id: 1,
        name: "High APR Card",
        debt_type: "credit_card",
        balance: 4000,
        interest_rate: 0.24,
        minimum_payment: 150,
        credit_limit: 10000,
        notes: null,
        is_active: true,
        created_at: "2026-01-01",
        updated_at: "2026-01-01",
      },
    ];

    const avalanche = buildDebtPayoffPlan(debts, "avalanche", 250, new Date(2026, 0, 1));
    const snowball = buildDebtPayoffPlan(debts, "snowball", 250, new Date(2026, 0, 1));

    expect(avalanche.orderedDebts[0]!.id).toBe(2);
    expect(snowball.orderedDebts[0]!.id).toBe(1);
    expect(avalanche.totalInterest).toBeLessThan(snowball.totalInterest);
    expect(avalanche.interestSaved).toBeGreaterThan(0);
    expect(avalanche.monthsSaved).toBeGreaterThan(0);
    expect(avalanche.debtFreeDateLabel).toBeTruthy();
  });
});
