import { api } from "@/services/api";
import type { WorkQueueResponse } from "@/services/workQueueApi";
export interface CommissionTrendPoint {
  month: string;
  label: string;
  commission: number;
}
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
  next_month: {
    month: string;
    label: string;
    count: number;
    total_premium: number;
    at_risk_commission: number;
  };
  retention_90d: {
    rate: number | null;
    renewed: number;
    lost: number;
    non_renewed: number;
    total_decided: number;
  };
}

export interface DeskWipQuote {
  id: number;
  customer_code: string;
  client_name: string;
  is_prospect: boolean;
  policy_number: string | null;
  line_of_business: string | null;
  insurance_company: string | null;
  coverage_type: string | null;
  contract_type: string | null;
  premium: number | null;
  start_date: string | null;
  days_open: number;
}

export interface DeskWipDraftChange {
  id: number;
  quote_id: number;
  customer_code: string;
  client_name: string;
  policy_number: string | null;
  line_of_business: string | null;
  coverage_type: string | null;
  contract_type: string | null;
  effective_date: string | null;
  premium: number | null;
  days_open: number;
}

export interface DeskWorkInProgress {
  total_quotes: number;
  total_draft_changes: number;
  total_quoted_premium: number;
  quotes: DeskWipQuote[];
  draft_changes: DeskWipDraftChange[];
}

export interface DeskCommissionWatchMonth {
  statement_month: string;
  payment_month: string;
  statement_label: string;
  payment_label: string;
  total_count: number;
  reconciled_count: number;
  unreconciled_count: number;
  total_commission: number;
  unreconciled_commission: number;
}

export interface DeskCommissionWatch {
  months: DeskCommissionWatchMonth[];
  latest_unreconciled_count: number;
  latest_unreconciled_commission: number;
  latest_payment_month: string | null;
  latest_payment_label: string | null;
  total_unreconciled_count: number;
  total_unreconciled_commission: number;
}

export interface DeskRecentActivityItem {
  id: string;
  ledger: "primary" | "lifecycle";
  transaction_type: string;
  status: "pending" | "confirmed";
  effective_date: string;
  created_at: string;
  premium: number | null;
  agent_commission: number | null;
  customer_code: string;
  client_name: string;
  policy_number: string | null;
  quote_id: number;
  change_id: number | null;
  coverage_type: string | null;
  contract_type: string | null;
  line_of_business: string | null;
}

export interface DeskCrossSellItem {
  customer_code: string;
  client_name: string;
  has_line: "Auto" | "Home";
  missing_line: "Auto" | "Home";
  policy_count: number;
  total_premium: number;
  next_expiry_date: string;
  days_to_renewal: number;
}

export interface DeskCrossSell {
  total_count: number;
  items: DeskCrossSellItem[];
}

export interface DeskBookBreakdownRow {
  name: string;
  policy_count: number;
  total_premium: number;
}

export interface DeskBookSegmentSummary {
  count: number;
  premium: number;
  commission: number;
  unique_accounts: number;
  premium_pct: number;
}

export interface DeskBookSnapshot {
  total_premium: number;
  total_commission: number;
  active_policies: number;
  active_clients: number;
  company_count: number;
  avg_premium_per_policy: number;
  policies_per_client: number;
  personal: DeskBookSegmentSummary;
  commercial: DeskBookSegmentSummary;
}

export interface DeskTopAccountItem {
  customer_code: string;
  client_name: string;
  segment: "personal" | "commercial";
  policy_count: number;
  total_premium: number;
  next_expiry_date: string;
  days_to_renewal: number;
}

export interface DeskTopAccounts {
  all: DeskTopAccountItem[];
  personal: DeskTopAccountItem[];
  commercial: DeskTopAccountItem[];
}

export interface DeskBundlingHealth {
  total_personal_clients: number;
  bundled_count: number;
  auto_only_count: number;
  home_only_count: number;
  other_count: number;
  bundled_pct: number;
  policies_per_household: number;
  mono_line_count: number;
  est_cross_sell_premium: number;
}

export interface DeskRenewalWaveMonth {
  month: string;
  label: string;
  count: number;
  total_premium: number;
  at_risk_commission: number;
  is_peak: boolean;
}

export interface DeskRenewalWave {
  months: DeskRenewalWaveMonth[];
  total_count: number;
  total_premium: number;
  total_commission: number;
}

export interface DeskGrowthWindow {
  nbs_count: number;
  nbs_premium: number;
  rwl_count: number;
  rwl_premium: number;
  pch_count: number;
  pch_premium: number;
  xlc_count: number;
  xlc_premium: number;
  net_policy_change: number;
  net_premium_change: number;
}

export interface DeskBookGrowth {
  d30: DeskGrowthWindow;
  d90: DeskGrowthWindow;
  ytd: DeskGrowthWindow;
}

export interface DeskUpcomingXDateItem {
  quote_id: number;
  customer_code: string;
  client_name: string;
  line_of_business: string | null;
  insurance_company: string | null;
  premium: number | null;
  x_date: string;
  days_remaining: number;
  overdue: boolean;
}

export interface DeskProspectPipeline {
  total_active: number;
  new_contacted_count: number;
  new_contacted_premium: number;
  quoted_count: number;
  quoted_premium: number;
  x_dates_45d_count: number;
  x_dates_overdue_count: number;
  upcoming_x_dates: DeskUpcomingXDateItem[];
}

export interface DeskBookHygiene {
  categories_needing_review: number;
  pending_financials_14d: number;
  unreconciled_prior_count: number;
  unreconciled_prior_commission: number;
  latest_payment_month: string | null;
  latest_payment_label: string | null;
  uncontacted_renewals_30d: number;
  opening_premium_unrecorded: number;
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
  work_in_progress: DeskWorkInProgress;
  commission_watch: DeskCommissionWatch;
  recent_activity: DeskRecentActivityItem[];
  cross_sell: DeskCrossSell;
  book_breakdown: {
    by_lob: DeskBookBreakdownRow[];
    by_insurer: DeskBookBreakdownRow[];
  };
  book_snapshot?: DeskBookSnapshot;
  top_accounts?: DeskTopAccounts;
  bundling_health?: DeskBundlingHealth;
  renewal_wave?: DeskRenewalWave;
  book_growth?: DeskBookGrowth;
  prospect_pipeline?: DeskProspectPipeline;
  book_hygiene?: DeskBookHygiene;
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
