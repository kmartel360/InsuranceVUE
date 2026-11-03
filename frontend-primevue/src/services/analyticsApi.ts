import { api } from "@/services/api";

// ─── Earnings ─────────────────────────────────────────────────────────────────

export interface EarningsSummary {
  total: number;
  transaction_commission: number;
  adjustment: number;
  new_business: number;
  renewal: number;
  policy_count: number;
  avg_per_policy: number;
}

export interface EarningsMonthly {
  month: string; // YYYY-MM  (payment month = statement_month + 1)
  new_business: number;
  renewal: number;
  total: number;
  policy_count: number;
  adjustment: number; // manual adjustment amount (0 if none)
}

// ─── Earnings Adjustments ─────────────────────────────────────────────────────

export interface EarningsAdjustment {
  id: number;
  payment_month: string; // YYYY-MM
  amount: number;
  description: string | null;
  created_by: string | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface EarningsBreakdown {
  name: string;
  new_business: number;
  renewal: number;
  total: number;
  count: number;
}

export interface EarningsResponse {
  fiscal_year: number;
  period: { start: string; end: string };
  summary: EarningsSummary;
  monthly: EarningsMonthly[];
  by_line_of_business: EarningsBreakdown[];
  by_company: EarningsBreakdown[];
}

export interface EarningsTransaction {
  id: number;
  policy_number: string;
  client_customer_code: string;
  client_name: string;
  company_name: string;
  lob_name: string;
  transaction_type: string;
  is_renewal: boolean;
  premium: number;
  commission_rate: number;
  commission: number;
  reconciled: boolean;
  reconciled_at: string | null;
  reconciled_by: string | null;
}

export interface EarningsMonthDetail {
  month: string; // payment month YYYY-MM
  statement_month: string; // YYYY-MM
  transactions: EarningsTransaction[];
  adjustments: { id: number; amount: number; description: string | null }[];
  transaction_commission: number;
  adjustment: number;
  total_commission: number;
}

// ─── Book of Business ─────────────────────────────────────────────────────────

export interface BookSegment {
  count: number;
  premium: number;
  commission: number;
}

export interface BookSummary {
  total_policies: number;
  total_premium: number;
  total_commission: number;
  company_count: number;
  personal: BookSegment;
  commercial: BookSegment;
}

export interface BookLob {
  name: string;
  policy_count: number;
  total_premium: number;
  total_commission: number;
}

export interface BookCompany {
  id: number;
  name: string;
  policy_count: number;
  total_premium: number;
  total_commission: number;
  lines_of_business: BookLob[];
}

export interface BookOfBusinessResponse {
  date_range: { start: string; end: string };
  agent: { id: number; name: string } | null;
  summary: BookSummary;
  companies: BookCompany[];
}

// ─── API calls ────────────────────────────────────────────────────────────────

export const analyticsApi = {
  async getEarnings(fiscalYear: number): Promise<EarningsResponse> {
    const res = await api.get("/analytics/earnings", { params: { fiscal_year: fiscalYear } });
    return res.data as EarningsResponse;
  },

  async getEarningsMonthDetail(month: string, fiscalYear?: number): Promise<EarningsMonthDetail> {
    const res = await api.get("/analytics/earnings/month-details", {
      params: { month, ...(fiscalYear ? { fiscal_year: fiscalYear } : {}) },
    });
    return res.data as EarningsMonthDetail;
  },

  async setTransactionReconciled(
    eventId: number,
    reconciled: boolean,
  ): Promise<{
    id: number;
    reconciled: boolean;
    reconciled_at: string | null;
    reconciled_by: string | null;
  }> {
    const res = await api.patch(`/analytics/earnings/transactions/${eventId}/reconcile`, {
      reconciled,
    });
    return (
      res.data as {
        data: {
          id: number;
          reconciled: boolean;
          reconciled_at: string | null;
          reconciled_by: string | null;
        };
      }
    ).data;
  },

  // ── Earnings Adjustments ────────────────────────────────────────────────

  async getAdjustments(fiscalYear: number): Promise<EarningsAdjustment[]> {
    const res = await api.get("/earnings-adjustments", { params: { fiscal_year: fiscalYear } });
    return (res.data as { data: EarningsAdjustment[] }).data;
  },

  async saveAdjustment(
    paymentMonth: string,
    amount: number,
    description: string,
    existingId?: number,
  ): Promise<EarningsAdjustment> {
    if (existingId) {
      const res = await api.put(`/earnings-adjustments/${existingId}`, { amount, description });
      return (res.data as { data: EarningsAdjustment }).data;
    }
    const res = await api.post("/earnings-adjustments", {
      payment_month: paymentMonth,
      amount,
      description,
    });
    return (res.data as { data: EarningsAdjustment }).data;
  },

  async deleteAdjustment(id: number): Promise<void> {
    await api.delete(`/earnings-adjustments/${id}`);
  },

  async getBookOfBusiness(
    params: {
      active_only?: boolean;
      include_unassigned?: boolean;
    } = {},
  ): Promise<BookOfBusinessResponse> {
    const res = await api.get("/analytics/book-of-business", { params });
    return res.data as BookOfBusinessResponse;
  },
};
