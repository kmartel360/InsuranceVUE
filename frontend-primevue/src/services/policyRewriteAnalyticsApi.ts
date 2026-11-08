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
}

export interface RewriteEarningsMonthDetail {
  month: string;
  statement_month: string;
  transactions: RewriteEarningsTransaction[];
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
};
