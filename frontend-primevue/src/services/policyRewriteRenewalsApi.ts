import { api } from "@/services/api";

export type RewriteRenewalStatus =
  | "pending"
  | "contacted"
  | "quoted"
  | "renewed"
  | "lost"
  | "non_renewed";

export interface RewriteRenewalTerm {
  id: number;
  version: number;
  policy_number: string | null;
  customer_code: string;
  client_name: string | null;
  start_date: string;
  expiry_date: string;
  line_of_business: string | null;
  coverage_type: string | null;
  contract_type?: "auto" | "home" | "template" | "form" | "commercial" | null;
  insurance_company: string | null;
  premium: number | null;
  commission_rate: number | null;
  at_risk_commission: number | null;
  renewal_status: RewriteRenewalStatus;
}

export interface RewriteRenewalsResponse {
  terms: RewriteRenewalTerm[];
  label: string;
  count: number;
  total: number;
  range_start: string;
  range_end: string;
}

type ApiEnvelope<T> = { success: boolean; data: T };

export const policyRewriteRenewalsApi = {
  async list(params: { month: string } | { window: "30" | "60" | "90" }) {
    const response = await api.get<ApiEnvelope<RewriteRenewalsResponse>>(
      "/policy-rewrite/renewals",
      { params },
    );
    return response.data.data;
  },

  async updateStatus(
    quoteId: number,
    payload: { version: number; renewal_status: RewriteRenewalStatus },
  ) {
    const response = await api.patch<
      ApiEnvelope<{ id: number; version: number; renewal_status: RewriteRenewalStatus }>
    >(`/policy-rewrite/renewals/${quoteId}/status`, payload);
    return response.data.data;
  },
};
