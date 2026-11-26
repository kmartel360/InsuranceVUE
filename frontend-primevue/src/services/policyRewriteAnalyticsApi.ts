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
export type RewriteBookSegment = ApiSchemas["RewriteBookSegment"] & {
  unique_accounts?: number;
};
export type RewriteBookSummary = Omit<
  ApiSchemas["RewriteBookSummary"],
  "personal" | "commercial"
> & {
  unique_accounts?: number;
  personal: RewriteBookSegment;
  commercial: RewriteBookSegment;
};
export type RewriteBookRenewalWindow = {
  policy_count: number;
  premium: number;
};
export type RewriteBookRenewalExposure = {
  days_0_30: RewriteBookRenewalWindow;
  days_31_60: RewriteBookRenewalWindow;
  days_61_90: RewriteBookRenewalWindow;
};
export type RewriteBookLob = ApiSchemas["RewriteBookLob"] & {
  business_segment?: string | null;
};
export type RewriteBookCompany = Omit<ApiSchemas["RewriteBookCompany"], "lines_of_business"> & {
  lines_of_business: RewriteBookLob[];
};
export type RewriteBookOfBusinessResponse = Omit<
  ApiSchemas["RewriteBookOfBusinessResponse"],
  "summary" | "companies"
> & {
  summary: RewriteBookSummary;
  renewal_exposure?: RewriteBookRenewalExposure | null;
  companies: RewriteBookCompany[];
};

/** Manual payment-month adjustment served by FastAPI `/api/earnings-adjustments`. */
export type RewriteEarningsAdjustment = ApiSchemas["EarningsAdjustmentResponse"];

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

  async downloadEarningsStatementPdf(month: string): Promise<{ blob: Blob; filename: string }> {
    const response = await api.get("/policy-rewrite/analytics/earnings/statement-pdf", {
      params: { month },
      responseType: "blob",
    });
    const disposition = String(response.headers?.["content-disposition"] ?? "");
    const match = disposition.match(/filename="?([^"]+)"?/i);
    const filename = match?.[1] ?? `Commission_Statement_${month}.pdf`;
    return {
      blob: response.data as Blob,
      filename,
    };
  },

  async getBookOfBusiness(
    params: { active_only?: boolean } = {},
  ): Promise<RewriteBookOfBusinessResponse> {
    const response = await api.get("/policy-rewrite/analytics/book-of-business", { params });
    return response.data.data as RewriteBookOfBusinessResponse;
  },

  async downloadBookOfBusinessPdf(
    params: { active_only?: boolean; segment?: "all" | "personal" | "commercial" } = {},
  ): Promise<{ blob: Blob; filename: string }> {
    const response = await api.get("/policy-rewrite/analytics/book-of-business/pdf", {
      params,
      responseType: "blob",
    });
    const disposition = String(response.headers?.["content-disposition"] ?? "");
    const match = disposition.match(/filename="?([^"]+)"?/i);
    const fallbackDate = new Date().toISOString().slice(0, 10);
    const filename = match?.[1] ?? `Book_of_Business_Report_${fallbackDate}.pdf`;
    return {
      blob: response.data as Blob,
      filename,
    };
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
