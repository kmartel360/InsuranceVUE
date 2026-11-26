import type { Budget, Debt } from "@/services/budgetApi";
import type { RewriteEarningsMonthly } from "@/services/policyRewriteAnalyticsApi";

export type BudgetPeriodMode = "month" | "ytd";
export type PayoffStrategy = "avalanche" | "snowball";

export const MONTH_SHORT = [
  "Jan",
  "Feb",
  "Mar",
  "Apr",
  "May",
  "Jun",
  "Jul",
  "Aug",
  "Sep",
  "Oct",
  "Nov",
  "Dec",
] as const;

export const MONTH_FULL = [
  "January",
  "February",
  "March",
  "April",
  "May",
  "June",
  "July",
  "August",
  "September",
  "October",
  "November",
  "December",
] as const;

export const EXPENSE_GROUPS = [
  "Housing",
  "Business",
  "Transport",
  "Food",
  "Utilities",
  "Personal",
  "Insurance",
  "Debt",
  "Savings",
  "Other",
] as const;

export const INCOME_GROUPS = [
  "Commission",
  "Employment",
  "Business",
  "Investment",
  "Other",
] as const;

export function monthBudgetAmount(budget: Budget, month: number): number {
  const entry = (budget.monthly_amounts ?? []).find((m) => m.month === month);
  return Number(entry?.amount ?? 0);
}

export function monthActualAmount(budget: Budget, month: number): number | null {
  const entry = (budget.monthly_amounts ?? []).find((m) => m.month === month);
  return entry?.actual_amount !== undefined && entry?.actual_amount !== null
    ? Number(entry.actual_amount)
    : null;
}

export function annualBudgetTotal(budget: Budget): number {
  return (budget.monthly_amounts ?? []).reduce((sum, m) => sum + Number(m.amount ?? 0), 0);
}

export function periodMonths(month: number, mode: BudgetPeriodMode): number[] {
  if (mode === "month") return [month];
  return Array.from({ length: Math.max(1, Math.min(12, month)) }, (_, i) => i + 1);
}

export function periodBudgetTotal(
  budget: Budget,
  month: number,
  mode: BudgetPeriodMode,
): number {
  return periodMonths(month, mode).reduce((sum, m) => sum + monthBudgetAmount(budget, m), 0);
}

export interface PeriodActualSummary {
  /** Sum of recorded actuals only — never substitutes budgeted values for missing months. */
  total: number;
  /** True when at least one month in the period has a recorded actual. */
  hasAny: boolean;
  /** Number of months in the period that have a recorded actual. */
  enteredMonths: number;
  /** Total number of months in the period (1 for month mode, `month` for YTD). */
  totalMonths: number;
}

export function periodActualSummary(
  budget: Budget,
  month: number,
  mode: BudgetPeriodMode,
): PeriodActualSummary {
  const months = periodMonths(month, mode);
  let total = 0;
  let enteredMonths = 0;
  for (const m of months) {
    const actual = monthActualAmount(budget, m);
    if (actual !== null) {
      total += actual;
      enteredMonths++;
    }
  }
  return {
    total,
    hasAny: enteredMonths > 0,
    enteredMonths,
    totalMonths: months.length,
  };
}

export function isCommissionBudgetRow(budget: Budget): boolean {
  return (
    budget.budget_type === "income" &&
    (budget.category.toLowerCase().includes("commission") ||
      (budget.budget_group?.toLowerCase() ?? "") === "commission")
  );
}

export function commissionForMonth(
  earningsMonthly: RewriteEarningsMonthly[],
  year: number,
  month: number,
): number | null {
  const key = `${year}-${String(month).padStart(2, "0")}`;
  const row = earningsMonthly.find((entry) => entry.month === key);
  return row ? Number(row.total ?? 0) : null;
}

export function commissionForPeriod(
  earningsMonthly: RewriteEarningsMonthly[],
  year: number,
  month: number,
  mode: BudgetPeriodMode,
): { total: number; hasData: boolean } {
  const months = periodMonths(month, mode);
  let total = 0;
  let hasData = false;
  for (const m of months) {
    const val = commissionForMonth(earningsMonthly, year, m);
    if (val !== null) {
      total += val;
      hasData = true;
    }
  }
  return { total, hasData };
}

export interface BudgetCashFlowSummary {
  /** Sum of planned/budgeted income rows. */
  plannedIncome: number;
  /** Live commission earnings for the period (0 when none). */
  commissionIncome: number;
  hasCommissionData: boolean;
  /** Recorded actual income: live commission + recorded actuals for non-commission income rows. */
  actualIncome: number;
  hasActualIncome: boolean;
  /** Income figure used as the top-line basis for cash flow (actual when recorded, else planned). */
  incomeBasis: number;
  incomeBasisSource: "actual" | "planned";
  /** Optional CRA tax set-aside computed as % of commission income (or planned commission when no actual yet). */
  taxSetAside: number;
  /** Spendable cash after optional tax set-aside. */
  spendableIncome: number;
  /** Sum of budgeted expenses for the period. */
  plannedExpenses: number;
  /** Sum of ONLY recorded actual expenses (never fakes unlogged rows as spent). */
  actualExpenses: number;
  /** How many expense categories have at least one recorded actual in the period. */
  loggedExpenseCount: number;
  totalExpenseCount: number;
  /** Number of expense categories whose recorded actual exceeds their budget. */
  overBudgetCount: number;
  /** Spendable income minus total budgeted expenses (how much is left if you hit your budget). */
  remainingAfterBudget: number;
  /** Spendable income minus recorded actual expenses (cash still unspent so far). */
  remainingAfterActuals: number;
  /** Budgeted expenses minus recorded actual expenses (remaining room within your budget). */
  budgetRoomLeft: number;
  /** YTD deductible expenses (recorded actuals + planned). */
  deductibleActualYtd: number;
  deductibleBudgetYtd: number;
}

export function computeBudgetCashFlow(params: {
  budgets: Budget[];
  earningsMonthly: RewriteEarningsMonthly[];
  year: number;
  month: number;
  mode: BudgetPeriodMode;
  taxSetAsideEnabled: boolean;
  taxSetAsidePct: number;
}): BudgetCashFlowSummary {
  const { budgets, earningsMonthly, year, month, mode, taxSetAsideEnabled, taxSetAsidePct } = params;
  const yearBudgets = budgets.filter((b) => b.year === year);
  const incomeRows = yearBudgets.filter((b) => b.budget_type === "income");
  const expenseRows = yearBudgets.filter((b) => b.budget_type !== "income");

  const commissionRows = incomeRows.filter(isCommissionBudgetRow);
  const otherIncomeRows = incomeRows.filter((b) => !isCommissionBudgetRow(b));

  const plannedIncome = incomeRows.reduce((sum, b) => sum + periodBudgetTotal(b, month, mode), 0);
  const plannedCommission = commissionRows.reduce(
    (sum, b) => sum + periodBudgetTotal(b, month, mode),
    0,
  );

  const liveCommission = commissionForPeriod(earningsMonthly, year, month, mode);

  let otherActualIncome = 0;
  let hasOtherActualIncome = false;
  for (const row of otherIncomeRows) {
    const summary = periodActualSummary(row, month, mode);
    if (summary.hasAny) {
      otherActualIncome += summary.total;
      hasOtherActualIncome = true;
    }
  }

  // If the user has manual commission actuals without live earnings, respect them;
  // otherwise prefer live commission earnings from policy-rewrite analytics.
  let commissionActual = liveCommission.total;
  let hasCommissionActual = liveCommission.hasData;
  if (!hasCommissionActual) {
    for (const row of commissionRows) {
      const summary = periodActualSummary(row, month, mode);
      if (summary.hasAny) {
        commissionActual += summary.total;
        hasCommissionActual = true;
      }
    }
  }

  const actualIncome = commissionActual + otherActualIncome;
  const hasActualIncome = hasCommissionActual || hasOtherActualIncome;

  // For the cash-flow basis, use actuals where available; if other income rows are planned
  // without actuals yet while commissions are live, keep other planned income visible only in planned,
  // and base spendable cash cleanly on actualIncome when recorded, else plannedIncome.
  const incomeBasis = hasActualIncome ? actualIncome : plannedIncome;
  const incomeBasisSource: "actual" | "planned" = hasActualIncome ? "actual" : "planned";

  const clampedPct = Math.max(0, Math.min(60, Number.isFinite(taxSetAsidePct) ? taxSetAsidePct : 0));
  const commissionTaxBase = hasCommissionActual ? commissionActual : plannedCommission;
  const taxSetAside = taxSetAsideEnabled ? commissionTaxBase * (clampedPct / 100) : 0;
  const spendableIncome = incomeBasis - taxSetAside;

  let plannedExpenses = 0;
  let actualExpenses = 0;
  let loggedExpenseCount = 0;
  let overBudgetCount = 0;

  for (const row of expenseRows) {
    const planned = periodBudgetTotal(row, month, mode);
    const actual = periodActualSummary(row, month, mode);
    plannedExpenses += planned;
    if (actual.hasAny) {
      actualExpenses += actual.total;
      loggedExpenseCount++;
      if (actual.total > planned) {
        overBudgetCount++;
      }
    }
  }

  let deductibleActualYtd = 0;
  let deductibleBudgetYtd = 0;
  for (const row of expenseRows) {
    if (!row.is_deductible) continue;
    deductibleBudgetYtd += periodBudgetTotal(row, month, "ytd");
    const ytd = periodActualSummary(row, month, "ytd");
    if (ytd.hasAny) {
      deductibleActualYtd += ytd.total;
    }
  }

  return {
    plannedIncome,
    commissionIncome: commissionActual,
    hasCommissionData: hasCommissionActual,
    actualIncome,
    hasActualIncome,
    incomeBasis,
    incomeBasisSource,
    taxSetAside,
    spendableIncome,
    plannedExpenses,
    actualExpenses,
    loggedExpenseCount,
    totalExpenseCount: expenseRows.length,
    overBudgetCount,
    remainingAfterBudget: spendableIncome - plannedExpenses,
    remainingAfterActuals: spendableIncome - actualExpenses,
    budgetRoomLeft: plannedExpenses - actualExpenses,
    deductibleActualYtd,
    deductibleBudgetYtd,
  };
}

// ─── Debt Payoff Engine (with proper snowball / avalanche rollover) ───────────

export interface DebtPayoffEntry {
  debtId: number;
  months: number;
  interest: number;
}

export interface DebtScheduleRow {
  month: number;
  label: string;
  payment: number;
  principal: number;
  interest: number;
  remaining: number;
  focusDebt: string;
}

export interface DebtPayoffPlan {
  orderedDebts: Debt[];
  entries: DebtPayoffEntry[];
  schedule: DebtScheduleRow[];
  totalMonths: number | null;
  totalInterest: number;
  interestSaved: number;
  monthsSaved: number;
  debtFreeDateLabel: string | null;
}

export function sortDebtsForStrategy(debts: Debt[], strategy: PayoffStrategy): Debt[] {
  const copy = [...debts];
  if (strategy === "snowball") {
    return copy.sort((a, b) => a.balance - b.balance || b.interest_rate - a.interest_rate);
  }
  return copy.sort((a, b) => b.interest_rate - a.interest_rate || a.balance - b.balance);
}

function simulateDebtPayoff(
  ordered: Debt[],
  extraMonthly: number,
  startDate: Date,
): { entries: DebtPayoffEntry[]; schedule: DebtScheduleRow[] } {
  if (!ordered.length) return { entries: [], schedule: [] };

  const state = ordered.map((d) => ({
    id: d.id,
    name: d.name,
    rate: Math.max(0, Number(d.interest_rate) || 0),
    minPmt: Math.max(0, Number(d.minimum_payment) || 0),
    remaining: Math.max(0, Number(d.balance) || 0),
    paid: Number(d.balance) <= 0.01,
  }));

  const results = new Map<number, { months: number; interest: number }>(
    state.map((d) => [d.id, { months: d.paid ? 0 : 0, interest: 0 }]),
  );
  const schedule: DebtScheduleRow[] = [];

  // Total monthly budget committed to debt: all original minimums + extra.
  // As debts get paid off, their freed minimums automatically roll into the focus debt.
  const totalMonthlyPool =
    state.reduce((sum, d) => sum + d.minPmt, 0) + Math.max(0, Number(extraMonthly) || 0);

  for (let month = 1; month <= 600 && state.some((d) => !d.paid); month++) {
    const focusBefore = state.find((d) => !d.paid);
    const focusName = focusBefore?.name ?? "";

    let monthInterest = 0;
    let monthPayment = 0;
    let poolLeft = totalMonthlyPool;

    // 1. Accrue monthly interest and pay required minimums on every unpaid debt
    for (const d of state) {
      if (d.paid) continue;
      const interest = d.remaining * (d.rate / 12);
      d.remaining += interest;
      monthInterest += interest;
      results.get(d.id)!.interest += interest;

      const minPay = Math.min(d.minPmt, d.remaining, poolLeft);
      d.remaining -= minPay;
      poolLeft -= minPay;
      monthPayment += minPay;

      if (d.remaining <= 0.01) {
        d.remaining = 0;
        d.paid = true;
        results.get(d.id)!.months = month;
      }
    }

    // 2. Cascade remaining extra + freed minimums across unpaid debts in priority order
    for (const d of state) {
      if (d.paid || poolLeft <= 0.01) continue;
      const extraPay = Math.min(poolLeft, d.remaining);
      d.remaining -= extraPay;
      poolLeft -= extraPay;
      monthPayment += extraPay;
      if (d.remaining <= 0.01) {
        d.remaining = 0;
        d.paid = true;
        results.get(d.id)!.months = month;
      }
    }

    const totalRemaining = state.reduce((sum, d) => sum + d.remaining, 0);
    const dt = new Date(startDate.getFullYear(), startDate.getMonth() + month - 1, 1);
    schedule.push({
      month,
      label: dt.toLocaleDateString("en-CA", { month: "short", year: "numeric" }),
      payment: monthPayment,
      principal: Math.max(0, monthPayment - monthInterest),
      interest: monthInterest,
      remaining: totalRemaining,
      focusDebt: focusName,
    });

    if (totalRemaining <= 0.01) break;
  }

  for (const d of state) {
    if (!d.paid) {
      results.get(d.id)!.months = 600;
    }
  }

  const entries: DebtPayoffEntry[] = state.map((d) => ({
    debtId: d.id,
    months: results.get(d.id)!.months,
    interest: results.get(d.id)!.interest,
  }));

  return { entries, schedule };
}

export function buildDebtPayoffPlan(
  debts: Debt[],
  strategy: PayoffStrategy,
  extraMonthly: number,
  startDate = new Date(),
): DebtPayoffPlan {
  const orderedDebts = sortDebtsForStrategy(debts, strategy);
  if (!orderedDebts.length) {
    return {
      orderedDebts: [],
      entries: [],
      schedule: [],
      totalMonths: null,
      totalInterest: 0,
      interestSaved: 0,
      monthsSaved: 0,
      debtFreeDateLabel: null,
    };
  }

  const { entries, schedule } = simulateDebtPayoff(orderedDebts, extraMonthly, startDate);
  const baseline = simulateDebtPayoff(orderedDebts, 0, startDate);

  const totalMonths = entries.length ? Math.max(...entries.map((e) => e.months)) : null;
  const totalInterest = entries.reduce((sum, e) => sum + e.interest, 0);
  const baselineMonths = baseline.entries.length
    ? Math.max(...baseline.entries.map((e) => e.months))
    : 0;
  const baselineInterest = baseline.entries.reduce((sum, e) => sum + e.interest, 0);

  const debtFreeDateLabel =
    totalMonths !== null && totalMonths > 0 && totalMonths < 600
      ? new Date(
          startDate.getFullYear(),
          startDate.getMonth() + totalMonths - 1,
          1,
        ).toLocaleDateString("en-CA", { month: "short", year: "numeric" })
      : null;

  return {
    orderedDebts,
    entries,
    schedule,
    totalMonths,
    totalInterest,
    interestSaved: Math.max(0, baselineInterest - totalInterest),
    monthsSaved: totalMonths !== null ? Math.max(0, baselineMonths - totalMonths) : 0,
    debtFreeDateLabel,
  };
}
