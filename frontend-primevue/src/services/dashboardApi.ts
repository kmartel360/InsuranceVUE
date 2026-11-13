import { api } from "@/services/api";
import {
  policyRewriteAnalyticsApi,
  type RewriteDashboardMonthStats,
} from "@/services/policyRewriteAnalyticsApi";
import {
  policyRewriteRenewalsApi,
  type RewriteRenewalStatus,
} from "@/services/policyRewriteRenewalsApi";

// Policy, earnings, book and renewal figures come from the rewrite ledgers for the
// signed-in writing agent (the same scope as Rewrite Earnings / Book of Business).

export interface CardStats {
  totalClients: number;
  activeClients: number;
  totalPolicies: number;
  activePolicies: number;
  openActivities: number;
  overdueFollowups: number;
}

export type MonthStats = RewriteDashboardMonthStats;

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
  policy_number: string | null;
  client_customer_code: string;
  client_name: string | null;
  line_of_business: string | null;
  insurance_company: string | null;
  expiry_date: string;
  premium: number | null;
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

export interface CommissionTrendPoint {
  month: string;
  label: string;
  commission: number;
}

export const dashboardApi = {
  getCardStats: async (): Promise<CardStats> => {
    // Client and activity counts are shared; policy counts come from rewrite terms.
    const [cards, policies] = await Promise.all([
      api.get<CardStats>("/dashboard/card-stats").then((r) => r.data),
      policyRewriteAnalyticsApi.getPolicyCounts(),
    ]);
    return { ...cards, totalPolicies: policies.total, activePolicies: policies.active };
  },

  getMonthStats: async (month?: string): Promise<MonthStats> => {
    // Default to the current calendar month (statement_month == this month).
    // The Earnings page offsets +1 (statement_month → payment_month), so the
    // same data appears there as the *next* month's payment.
    const param =
      month ??
      (() => {
        const d = new Date();
        return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
      })();
    const stats = await policyRewriteAnalyticsApi.getDashboardStats([param]);
    return stats[param]!;
  },

  getRecentClients: (limit = 5): Promise<DashClient[]> =>
    api
      .get("/accounts", {
        params: { sort: "created_at", order: "desc", per_page: limit },
      })
      .then((r) => (r.data.clients ?? r.data.data ?? r.data) as DashClient[]),

  getUpcomingRenewals: async (limit = 10): Promise<DashPolicy[]> => {
    const { terms } = await policyRewriteRenewalsApi.list({ window: "60" });
    return [...terms]
      .sort((a, b) => a.expiry_date.localeCompare(b.expiry_date))
      .slice(0, limit)
      .map((term) => ({
        id: term.id,
        policy_number: term.policy_number,
        client_customer_code: term.customer_code,
        client_name: term.client_name,
        line_of_business: term.line_of_business,
        insurance_company: term.insurance_company,
        expiry_date: term.expiry_date,
        premium: term.premium,
      }));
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
    policyRewriteAnalyticsApi.getBookOfBusiness({ active_only: true }),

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

    const nextStatement = `${year}-${String(currentMonth).padStart(2, "0")}`;
    return policyRewriteAnalyticsApi
      .getDashboardStats([...months, ...prevMonths, nextStatement])
      .then((stats) => {
        const currResults = months.map((month) => stats[month]!);
        const prevResults = prevMonths.map((month) => stats[month]!);
        const nextPayment = stats[nextStatement]!;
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

  getRenewalPipelineSummary: async (): Promise<RenewalPipelineSummary> => {
    const d = new Date();
    const month = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
    const { terms } = await policyRewriteRenewalsApi.list({ month });
    const statuses = PIPELINE_STATUSES.map((status) => {
      const matching = terms.filter((term) => term.renewal_status === status);
      return {
        status,
        count: matching.length,
        total_premium: matching.reduce((sum, term) => sum + (term.premium ?? 0), 0),
      };
    });
    return {
      month,
      statuses,
      total_count: terms.length,
      total_premium: statuses.reduce((sum, row) => sum + row.total_premium, 0),
    };
  },

  getCommissionTrend: (months = 6): Promise<CommissionTrendPoint[]> =>
    policyRewriteAnalyticsApi.getCommissionTrend(months),
};

const PIPELINE_STATUSES: RewriteRenewalStatus[] = [
  "pending",
  "contacted",
  "quoted",
  "renewed",
  "lost",
  "non_renewed",
];
