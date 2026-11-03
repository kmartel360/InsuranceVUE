import { api } from "@/services/api";
import { analyticsApi } from "@/services/analyticsApi";

export interface CardStats {
  totalClients: number;
  activeClients: number;
  totalPolicies: number;
  activePolicies: number;
  openActivities: number;
  overdueFollowups: number;
}

export interface MonthStats {
  newbusinesspremium: number;
  newbusinesscommission: number;
  renewalpremium: number;
  renewalcommission: number;
  totalpremium: number;
  totalcommission: number;
  adjustment: number;
  adjustedcommission: number;
  period: string;
}

// ─── New types for extra dashboard cards ─────────────────────────────────────

export interface DashClient {
  customer_code: string;
  name: string;
  city: string | null;
  province: string | null;
  customer_type: string | null;
  created_at: string | null;
}

export interface DashPolicy {
  id: number;
  policy_number: string;
  client_customer_code: string;
  client_name?: string;
  line_of_business: string | null;
  insurance_company: string | null;
  expiry_date: string | null;
  premium: string | null;
  latest_premium: string | null;
  is_active: boolean;
}

export interface DashActivity {
  id: number;
  title: string;
  client_customer_code: string;
  client_name?: string;
  activity_type: string | null;
  priority: string | null;
  follow_up_date: string | null;
  status: string;
}

export interface LobBreakdownItem {
  lob: string;
  count: number;
}

export interface TopCompanyItem {
  name: string;
  count: number;
}

export interface YtdEarnings {
  newbusinesscommission: number;
  renewalcommission: number;
  totalcommission: number;
  adjustment: number;
  prev_adjustment: number;
  newbusinesspremium: number;
  renewalpremium: number;
  totalpremium: number;
  // Prior calendar year, same months
  prev_newbusinesscommission: number;
  prev_renewalcommission: number;
  prev_totalcommission: number;
  prev_totalpremium: number;
  months_label: string; // e.g. "Jan–Apr"
  next_payment_label: string;
  next_payment_commission: number;
  next_payment_adjustment: number;
}

export interface BookOfBusiness {
  totalActivePremium: number;
  totalActiveCommission: number;
  activePolicyCount: number;
}

export interface RenewalPipelineStatus {
  status: string;
  count: number;
  total_premium: number;
}

export interface RenewalPipelineSummary {
  month: string;
  statuses: RenewalPipelineStatus[];
  total_count: number;
  total_premium: number;
}

export interface StatementsPending {
  unmatched_count: number;
  total_commission: number;
}

export interface CommissionTrendPoint {
  month: string;
  label: string;
  commission: number;
}

export const dashboardApi = {
  getCardStats: (): Promise<CardStats> =>
    api.get<CardStats>("/dashboard/card-stats").then((r) => r.data),

  getMonthStats: (month?: string): Promise<MonthStats> => {
    // Default to the current calendar month (statement_month == this month).
    // The Earnings page offsets +1 (statement_month → payment_month), so the
    // same data appears there as the *next* month's payment.
    const param =
      month ??
      (() => {
        const d = new Date();
        return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
      })();
    return api
      .get<MonthStats>("/dashboard/stats", { params: { month: param } })
      .then((r) => r.data);
  },

  getRecentClients: (limit = 5): Promise<DashClient[]> =>
    api
      .get("/accounts", {
        params: { sort: "created_at", order: "desc", per_page: limit },
      })
      .then((r) => (r.data.clients ?? r.data.data ?? r.data) as DashClient[]),

  getUpcomingRenewals: (daysAhead = 60, limit = 10): Promise<DashPolicy[]> => {
    const today = new Date();
    const end = new Date(today);
    end.setDate(end.getDate() + daysAhead);
    return api
      .get("/policies", {
        params: {
          "filter[is_active_eq]": true,
          include: "client",
          sort: "expiry_date",
          order: "asc",
          per_page: 100,
        },
      })
      .then((r) => {
        const all: DashPolicy[] = r.data.policies ?? r.data.data ?? r.data;
        return all
          .filter((p) => {
            if (!p.expiry_date) return false;
            const exp = new Date(p.expiry_date);
            return exp >= today && exp <= end;
          })
          .slice(0, limit);
      });
  },

  getOpenActivities: (limit = 8): Promise<DashActivity[]> =>
    api
      .get("/activities", {
        params: {
          "filter[status_eq]": "open",
          sort: "follow_up_date",
          order: "asc",
          limit,
        },
      })
      .then((r) => (r.data.data ?? r.data) as DashActivity[]),

  getOverdueActivities: (limit = 8): Promise<DashActivity[]> => {
    const today = new Date().toISOString().split("T")[0];
    return api
      .get("/activities", {
        params: {
          "filter[status_eq]": "open",
          "filter[follow_up_date_lt]": today,
          sort: "follow_up_date",
          order: "asc",
          limit,
        },
      })
      .then((r) => (r.data.data ?? r.data) as DashActivity[]);
  },

  getActivePoliciesSummary: () =>
    analyticsApi.getBookOfBusiness({ active_only: true, include_unassigned: true }),

  getYtdEarnings: (): Promise<YtdEarnings> => {
    const current = new Date();
    const year = current.getFullYear();
    const currentMonth = current.getMonth() + 1; // 1-based

    // Payment YTD is January through this month: statements end one month earlier.
    const months: string[] = [];
    months.push(`${year - 1}-12`); // December of prior year
    for (let m = 1; m < currentMonth; m++) {
      months.push(`${year}-${String(m).padStart(2, "0")}`);
    }

    // Same window offset for prior-year comparison
    const prevMonths = months.map((ym) => {
      const [y, mo] = ym.split("-");
      return `${Number(y) - 1}-${mo}`;
    });

    const monthNames = [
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
    ];
    const months_label = currentMonth === 1 ? "Jan" : `Jan–${monthNames[currentMonth - 1]}`;
    const next_payment_label = `${monthNames[currentMonth % 12]} ${year + (currentMonth === 12 ? 1 : 0)}`;

    return Promise.all([
      ...months.map((month) =>
        api.get<MonthStats>("/dashboard/stats", { params: { month } }).then((r) => r.data),
      ),
      ...prevMonths.map((month) =>
        api.get<MonthStats>("/dashboard/stats", { params: { month } }).then((r) => r.data),
      ),
      dashboardApi.getMonthStats(`${year}-${String(currentMonth).padStart(2, "0")}`),
    ]).then((results) => {
      const currResults = results.slice(0, months.length);
      const prevResults = results.slice(months.length, months.length * 2);
      const nextPayment = results[months.length * 2]!;
      const sum = (arr: MonthStats[]) =>
        arr.reduce(
          (acc, r) => ({
            newbusinesscommission: acc.newbusinesscommission + r.newbusinesscommission,
            renewalcommission: acc.renewalcommission + r.renewalcommission,
            totalcommission: acc.totalcommission + r.adjustedcommission,
            adjustment: acc.adjustment + r.adjustment,
            newbusinesspremium: acc.newbusinesspremium + r.newbusinesspremium,
            renewalpremium: acc.renewalpremium + r.renewalpremium,
            totalpremium: acc.totalpremium + r.totalpremium,
          }),
          {
            newbusinesscommission: 0,
            renewalcommission: 0,
            totalcommission: 0,
            adjustment: 0,
            newbusinesspremium: 0,
            renewalpremium: 0,
            totalpremium: 0,
          },
        );
      const curr = sum(currResults);
      const prev = sum(prevResults);
      return {
        ...curr,
        prev_newbusinesscommission: prev.newbusinesscommission,
        prev_renewalcommission: prev.renewalcommission,
        prev_totalcommission: prev.totalcommission,
        prev_adjustment: prev.adjustment,
        prev_totalpremium: prev.totalpremium,
        months_label,
        next_payment_label,
        next_payment_commission: nextPayment.adjustedcommission,
        next_payment_adjustment: nextPayment.adjustment,
      };
    });
  },

  getRenewalPipelineSummary: (): Promise<RenewalPipelineSummary> =>
    api
      .get<{ success: boolean; data: RenewalPipelineSummary }>(
        "/analytics/renewal-pipeline-summary",
      )
      .then((r) => r.data.data),

  getStatementsPending: (): Promise<StatementsPending> =>
    api
      .get<{ success: boolean; data: StatementsPending }>("/analytics/statements-pending")
      .then((r) => r.data.data),

  getCommissionTrend: (months = 6): Promise<CommissionTrendPoint[]> =>
    api
      .get<{ success: boolean; data: CommissionTrendPoint[] }>("/analytics/commission-trend", {
        params: { months },
      })
      .then((r) => r.data.data),
};
