import { api } from "@/services/api";

export interface RewriteEarningsSummary {
  new_business: number;
  renewal: number;
  transaction_commission: number;
  adjustment: number;
  total: number;
  policy_count: number;
}

export interface RewriteEarningsMonthly {
  month: string;
  new_business: number;
  renewal: number;
  total: number;
  policy_count: number;
  adjustment: number;
}

export interface RewriteEarningsBreakdown {
  name: string;
  new_business: number;
  renewal: number;
  total: number;
  count: number;
}

export interface RewriteEarningsResponse {
  fiscal_year: number;
  period: string;
  summary: RewriteEarningsSummary;
  monthly: RewriteEarningsMonthly[];
  by_line_of_business: RewriteEarningsBreakdown[];
  by_company: RewriteEarningsBreakdown[];
}

export interface RewriteEarningsTransaction {
  id: number;
  ledger: "policy" | "lifecycle";
  policy_number: string | null;
  client_customer_code: string;
  client_name: string | null;
  company_name: string | null;
  lob_name: string | null;
  transaction_type: string;
  is_renewal: boolean;
  effective_date: string;
  statement_month: string;
  premium: number;
  commission_rate: number | null;
  commission: number;
  reconciled: boolean;
  reconciled_at: string | null;
  reconciled_by: string | null;
}

export interface RewriteEarningsAdjustmentLine {
  id: number;
  amount: number;
  description: string | null;
}

/** Manual payment-month adjustment (shared `/earnings-adjustments` records). */
export interface RewriteEarningsAdjustment {
  id: number;
  payment_month: string;
  amount: number;
  description: string | null;
  created_by: string | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface RewriteReconciliationResult {
  id: number;
  ledger: RewriteEarningsTransaction["ledger"];
  reconciled: boolean;
  reconciled_at: string | null;
  reconciled_by: string | null;
}

/** Dashboard totals for one statement month (payment arrives the following month). */
export interface RewriteDashboardMonthStats {
  period: string;
  newbusinesspremium: number;
  newbusinesscommission: number;
  renewalpremium: number;
  renewalcommission: number;
  totalpremium: number;
  totalcommission: number;
  adjustment: number;
  adjustedcommission: number;
}

export interface RewritePolicyCounts {
  total: number;
  active: number;
}

export interface RewriteCommissionTrendPoint {
  month: string;
  label: string;
  commission: number;
}

export interface RewriteEarningsMonthDetail {
  month: string;
  statement_month: string;
  transactions: RewriteEarningsTransaction[];
  adjustments: RewriteEarningsAdjustmentLine[];
  transaction_commission: number;
  adjustment: number;
  total_commission: number;
}

export interface RewriteBookSegment {
  count: number;
  premium: number;
  commission: number;
}

export interface RewriteBookSummary {
  total_policies: number;
  total_premium: number;
  total_commission: number;
  company_count: number;
  personal: RewriteBookSegment;
  commercial: RewriteBookSegment;
}

export interface RewriteBookLob {
  name: string;
  policy_count: number;
  total_premium: number;
  total_commission: number;
}

export interface RewriteBookCompany {
  id: number | null;
  name: string;
  policy_count: number;
  total_premium: number;
  total_commission: number;
  lines_of_business: RewriteBookLob[];
}

export interface RewriteBookOfBusinessResponse {
  date_range: { from: string; to: string };
  agent: { id: number; name: string | null } | null;
  summary: RewriteBookSummary;
  companies: RewriteBookCompany[];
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
