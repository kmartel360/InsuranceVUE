import { api } from "@/services/api";
import type { WorkQueueResponse } from "@/services/workQueueApi";
import type { CommissionTrendPoint } from "@/services/dashboardApi";
import type { RewriteRenewalStatus } from "@/services/policyRewriteRenewalsApi";

export interface DeskKpis {
  needs_attention: number;
  pending_financials: number;
  open_activities: number;
  renewals_20d: number;
  x_dates: number;
  active_policies: number;
  total_policies: number;
  active_premium: number;
  active_commission: number;
}

export interface DeskCurrentMonthEarnings {
  statement_month: string;
  new_business_premium: number;
  new_business_commission: number;
  renewal_premium: number;
  renewal_commission: number;
  total_premium: number;
  total_commission: number;
  adjustment: number;
  adjusted_commission: number;
}

export interface DeskYtdEarnings {
  new_business_commission: number;
  renewal_commission: number;
  total_commission: number;
  adjustment: number;
  new_business_premium: number;
  renewal_premium: number;
  total_premium: number;
  prev_total_commission: number;
  prev_total_premium: number;
  months_label: string;
  next_payment_label: string;
  next_payment_commission: number;
  next_payment_adjustment: number;
}

export interface DeskRenewalPulseStatus {
  status: RewriteRenewalStatus;
  count: number;
  total_premium: number;
}

export interface DeskRenewalPulse {
  month: string;
  total_count: number;
  total_premium: number;
  at_risk_commission: number;
  statuses: DeskRenewalPulseStatus[];
}

export interface DeskBookBreakdownRow {
  name: string;
  policy_count: number;
  total_premium: number;
}

export interface DeskDashboardSummary {
  as_of: string;
  work_queue: WorkQueueResponse;
  kpis: DeskKpis;
  earnings: {
    current_month: DeskCurrentMonthEarnings;
    ytd: DeskYtdEarnings;
    trend: CommissionTrendPoint[];
  };
  renewal_pulse: DeskRenewalPulse;
  book_breakdown: {
    by_lob: DeskBookBreakdownRow[];
    by_insurer: DeskBookBreakdownRow[];
  };
}

type ApiEnvelope<T> = { success: boolean; data: T };

export const dashboardDeskApi = {
  async getSummary(): Promise<DeskDashboardSummary> {
    const response = await api.get<ApiEnvelope<DeskDashboardSummary>>(
      "/policy-rewrite/analytics/dashboard/summary",
    );
    return response.data.data;
  },
};
