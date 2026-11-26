import type { components } from "@/api/generated/schema";
import { api } from "@/services/api";

type ApiSchemas = components["schemas"];

export type RewriteEarningsSummary = ApiSchemas["RewriteEarningsSummary"];
export type RewriteEarningsMonthly = ApiSchemas["RewriteEarningsMonthly"];
export type RewriteEarningsBreakdown = ApiSchemas["RewriteEarningsBreakdown"];
export type RewriteEarningsResponse = ApiSchemas["RewriteEarningsResponse"] & {
  available_fiscal_years?: number[];
};
export type RewriteEarningsTransaction = ApiSchemas["RewriteEarningsTransaction"] & {
  client_sort_name?: string | null;
};
export type RewriteEarningsAdjustmentLine = ApiSchemas["RewriteEarningsAdjustmentLine"];
export type RewriteReconciliationResult = ApiSchemas["RewriteReconciliationResult"];
/** Dashboard totals for one statement month (payment arrives the following month). */
export type RewriteDashboardMonthStats = ApiSchemas["RewriteDashboardMonthStats"];
export type RewritePolicyCounts = ApiSchemas["RewritePolicyCounts"];
export type RewriteCommissionTrendPoint = ApiSchemas["RewriteCommissionTrendPoint"];
export type RewriteEarningsMonthDetail = ApiSchemas["RewriteEarningsMonthDetail"];
export type RewriteBookSegment = ApiSchemas["RewriteBookSegment"];
export type RewriteBookSummary = ApiSchemas["RewriteBookSummary"];
export type RewriteBookLob = ApiSchemas["RewriteBookLob"];
export type RewriteBookCompany = ApiSchemas["RewriteBookCompany"];
export type RewriteBookOfBusinessResponse = ApiSchemas["RewriteBookOfBusinessResponse"];

/** Manual payment-month adjustment (shared `/earnings-adjustments` records — still on Flask). */
export interface RewriteEarningsAdjustment {
  id: number;
  payment_month: string;
  amount: number;
  description: string | null;
  created_by: string | null;
  created_at: string | null;
  updated_at: string | null;
}

export const policyRewriteAnalyticsApi = {
  async getEarnings(fiscalYear: number): Promise<RewriteEarningsResponse> {
    const response = await api.get("/policy-rewrite/analytics/earnings", {
      params: { fiscal_year: fiscalYear },
    });
    return response.data.data as RewriteEarningsResponse;
  },

  async getEarningsMonthDetail(month: string): Promise<RewriteEarningsMonthDetail> {
    const response = await api.get("/policy-rewrite/analytics/earnings/month-details", {
      params: { month },
    });
    return response.data.data as RewriteEarningsMonthDetail;
  },

  async getBookOfBusiness(
    params: { active_only?: boolean } = {},
  ): Promise<RewriteBookOfBusinessResponse> {
    const response = await api.get("/policy-rewrite/analytics/book-of-business", { params });
    return response.data.data as RewriteBookOfBusinessResponse;
  },

  async setTransactionReconciled(
    ledger: RewriteEarningsTransaction["ledger"],
    id: number,
    reconciled: boolean,
  ): Promise<RewriteReconciliationResult> {
    const response = await api.patch(
      `/policy-rewrite/analytics/earnings/transactions/${ledger}/${id}/reconcile`,
      { reconciled },
    );
    return response.data.data as RewriteReconciliationResult;
  },

  async getDashboardStats(
    statementMonths: string[],
  ): Promise<Record<string, RewriteDashboardMonthStats>> {
    const response = await api.get("/policy-rewrite/analytics/dashboard/stats", {
      params: { months: statementMonths.join(",") },
    });
    return response.data.data as Record<string, RewriteDashboardMonthStats>;
  },

  async getPolicyCounts(): Promise<RewritePolicyCounts> {
    const response = await api.get("/policy-rewrite/analytics/dashboard/policy-counts");
    return response.data.data as RewritePolicyCounts;
  },

  async getCommissionTrend(months = 6): Promise<RewriteCommissionTrendPoint[]> {
    const response = await api.get("/policy-rewrite/analytics/commission-trend", {
      params: { months },
    });
    return response.data.data as RewriteCommissionTrendPoint[];
  },

  async getAdjustments(fiscalYear: number): Promise<RewriteEarningsAdjustment[]> {
    const response = await api.get("/earnings-adjustments", {
      params: { fiscal_year: fiscalYear },
    });
    return response.data.data as RewriteEarningsAdjustment[];
  },

  async saveAdjustment(
    paymentMonth: string,
    amount: number,
    description: string,
    existingId?: number,
  ): Promise<RewriteEarningsAdjustment> {
    const response = existingId
      ? await api.put(`/earnings-adjustments/${existingId}`, { amount, description })
      : await api.post("/earnings-adjustments", {
          payment_month: paymentMonth,
          amount,
          description,
        });
    return response.data.data as RewriteEarningsAdjustment;
  },

  async deleteAdjustment(id: number): Promise<void> {
    await api.delete(`/earnings-adjustments/${id}`);
  },
};
