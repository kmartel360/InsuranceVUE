import type { RouteLocationRaw } from "vue-router";
import type { components } from "@/api/generated/schema";
import { api } from "@/services/api";
import { rewritePolicyRoute } from "@/modules/policy-rewrite/services/navigation";
import type { RewriteRenewalStatus } from "@/services/policyRewriteRenewalsApi";
import { fmtDate } from "@/utils/datetime";

export type WorkQueueKind = components["schemas"]["WorkQueueItemResponse"]["kind"];
export type WorkQueueUrgency = components["schemas"]["WorkQueueItemResponse"]["urgency"];

export interface PendingFinancialMeta {
  ledger: "primary" | "lifecycle";
  transaction_id: number;
  transaction_type: string;
  effective_date: string;
  premium: number | null;
  change_id: number | null;
  cancellation_id: number | null;
  days_pending: number;
}

export interface ActivityQueueMeta {
  activity_id: number;
  activity_type: string | null;
  priority: string | null;
  status: string;
  follow_up_date: string | null;
  description: string | null;
  unscheduled: boolean;
  google_event_id?: string | null;
}

export interface RenewalQueueMeta {
  quote_id: number;
  version: number;
  renewal_status: RewriteRenewalStatus;
  expiry_date: string;
  line_of_business: string | null;
  insurance_company: string | null;
  premium: number | null;
  at_risk_commission: number | null;
}

export interface XDateQueueMeta {
  quote_id: number;
  version: number;
  start_date: string;
  x_date?: string;
  days_remaining: number;
  line_of_business: string | null;
  insurance_company: string | null;
  premium: number | null;
  prospect_status: string | null;
  do_not_solicit: boolean;
}

export interface WorkQueueItemBase {
  id: string;
  kind: WorkQueueKind;
  urgency: WorkQueueUrgency;
  due_date: string | null;
  days_delta: number | null;
  title: string;
  subtitle: string;
  customer_code: string | null;
  client_name: string | null;
  policy_number: string | null;
  quote_id: number | null;
  coverage_type: string | null;
  contract_type: string | null;
}

export type WorkQueueItem =
  | (WorkQueueItemBase & { kind: "pending_financial"; meta: PendingFinancialMeta })
  | (WorkQueueItemBase & { kind: "activity"; meta: ActivityQueueMeta })
  | (WorkQueueItemBase & { kind: "renewal"; meta: RenewalQueueMeta })
  | (WorkQueueItemBase & { kind: "x_date"; meta: XDateQueueMeta });

export type WorkQueueCounts = components["schemas"]["WorkQueueCountsResponse"];

export interface WorkQueueResponse {
  as_of: string;
  rules: {
    renewal_window_days: number;
    pending_financial_overdue_days: number;
    x_date_window_days: number;
  };
  counts: WorkQueueCounts;
  items: WorkQueueItem[];
}

type ApiEnvelope<T> = { success: boolean; data: T };

export const WORK_QUEUE_UPDATED_EVENT = "icm:work-queue-updated";

export function notifyWorkQueueUpdated(counts?: WorkQueueCounts) {
  if (typeof window === "undefined") return;
  window.dispatchEvent(new CustomEvent(WORK_QUEUE_UPDATED_EVENT, { detail: { counts } }));
}

export const WORK_QUEUE_KIND_META: Record<
  WorkQueueKind,
  {
    label: string;
    shortLabel: string;
    icon: string;
    severity: "warn" | "info" | "secondary" | "contrast";
  }
> = {
  pending_financial: {
    label: "Pending Financials",
    shortLabel: "Financials",
    icon: "pi-dollar",
    severity: "warn",
  },
  renewal: {
    label: "Renewals",
    shortLabel: "Renewal",
    icon: "pi-refresh",
    severity: "info",
  },
  activity: {
    label: "Activities",
    shortLabel: "Activity",
    icon: "pi-list-check",
    severity: "secondary",
  },
  x_date: {
    label: "X-Dates",
    shortLabel: "X-Date",
    icon: "pi-calendar",
    severity: "contrast",
  },
};

type RewriteContractType = "auto" | "home" | "form" | "commercial" | "garage_auto";

function toRewriteRouteTarget(
  item: Pick<WorkQueueItemBase, "contract_type" | "coverage_type">,
): { coverage_type: string; contract_type?: RewriteContractType } {
  const validContracts: RewriteContractType[] = [
    "auto",
    "home",
    "form",
    "commercial",
    "garage_auto",
  ];
  const contractType = validContracts.find((c) => c === item.contract_type);
  return {
    coverage_type: item.coverage_type ?? "auto",
    ...(contractType ? { contract_type: contractType } : {}),
  };
}

export function resolveWorkQueueTargetRoute(item: WorkQueueItem): RouteLocationRaw {
  const encodedCode = item.customer_code ? encodeURIComponent(item.customer_code) : null;
  if (item.kind === "pending_financial") {
    if (item.quote_id != null && item.customer_code) {
      const routePolicy = toRewriteRouteTarget(item);
      if (item.meta.change_id != null) {
        return {
          name: rewritePolicyRoute(routePolicy, "changes"),
          params: { customerCode: item.customer_code, quoteId: item.quote_id },
          query: { change: String(item.meta.change_id) },
        };
      }
      // Only Auto detail pages embed opening NBS/RWL confirmation; route non-Auto opening
      // and all lifecycle/cancellation pending financials to the account Policies tab.
      const isAutoOpening =
        item.meta.ledger === "primary" &&
        (routePolicy.contract_type === "auto" ||
          (!routePolicy.contract_type && routePolicy.coverage_type === "auto"));
      if (isAutoOpening) {
        return {
          name: rewritePolicyRoute(routePolicy, "detail"),
          params: { customerCode: item.customer_code, quoteId: item.quote_id },
        };
      }
      return `/accounts/${encodedCode}?tab=policies`;
    }
    return encodedCode ? `/accounts/${encodedCode}?tab=policies` : "/dashboard";
  }

  if (item.kind === "renewal") {
    if (item.quote_id != null && item.customer_code) {
      return {
        name: rewritePolicyRoute(toRewriteRouteTarget(item), "detail"),
        params: { customerCode: item.customer_code, quoteId: item.quote_id },
      };
    }
    return "/rewrite-renewals";
  }

  if (item.kind === "x_date") {
    return encodedCode ? `/accounts/${encodedCode}?tab=quotes` : "/prospects?tab=x-dates";
  }

  return encodedCode ? `/accounts/${encodedCode}?tab=activities` : "/activities?view=list";
}

export function formatWorkQueueTiming(item: WorkQueueItem): string {
  if (item.kind === "pending_financial") {
    const days = item.meta.days_pending;
    if (days > 0) return `${days}d pending`;
    if (days === 0) return "Effective today";
    return `Effective ${fmtDate(item.due_date)}`;
  }

  if (item.kind === "renewal") {
    if (item.days_delta == null) return fmtDate(item.due_date);
    const days = item.days_delta;
    if (days === 0) return "Expires today";
    if (days === 1) return "Expires tomorrow";
    if (days > 1) return `Expires in ${days}d`;
    return `Expired ${Math.abs(days)}d ago`;
  }

  if (item.kind === "x_date") {
    const days = item.meta.days_remaining;
    if (days < 0) return `${Math.abs(days)}d overdue`;
    if (days === 0) return "Due today";
    return `In ${days}d`;
  }

  if (item.meta.unscheduled || item.due_date == null) return "Unscheduled";
  const days = item.days_delta ?? 0;
  if (days < 0) return `${Math.abs(days)}d overdue`;
  if (days === 0) return "Due today";
  if (days === 1) return "Due tomorrow";
  return fmtDate(item.due_date);
}

export const workQueueApi = {
  async get(params?: { kind?: WorkQueueKind[]; limit?: number }): Promise<WorkQueueResponse> {
    const query: Record<string, string | number> = {};
    if (params?.kind?.length) query.kind = params.kind.join(",");
    if (params?.limit != null) query.limit = params.limit;
    const response = await api.get<ApiEnvelope<WorkQueueResponse>>("/policy-rewrite/work-queue", {
      params: query,
    });
    return response.data.data;
  },
};
