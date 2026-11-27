import type { components } from "@/api/generated/schema";
import { api } from "@/services/api";

type ApiSchemas = components["schemas"];

export type RewriteRenewalStatus =
  | "pending"
  | "contacted"
  | "quoted"
  | "renewed"
  | "lost"
  | "non_renewed";

export type RewriteRenewalStatusUpdatePayload = Omit<
  ApiSchemas["RewriteRenewalPipelineStatusSchema"],
  "renewal_status"
> & {
  renewal_status: RewriteRenewalStatus;
};

export type RewriteRenewalStatusUpdateResult = Omit<
  ApiSchemas["RewriteRenewalPipelineStatusData"],
  "renewal_status"
> & {
  renewal_status: RewriteRenewalStatus;
};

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
  contract_type?: "auto" | "home" | "template" | "form" | "commercial" | "garage_auto" | null;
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

type ApiEnvelope<T> = Omit<ApiSchemas["RewriteEnvelope"], "data"> & { data: T };

export const policyRewriteRenewalsApi = {
  async list(params: { month: string } | { window: "30" | "60" | "90" }) {
    const response = await api.get<ApiEnvelope<RewriteRenewalsResponse>>(
      "/policy-rewrite/renewals",
      { params },
    );
    return response.data.data;
  },

  async updateStatus(quoteId: number, payload: RewriteRenewalStatusUpdatePayload) {
    const response = await api.patch<ApiEnvelope<RewriteRenewalStatusUpdateResult>>(
      `/policy-rewrite/renewals/${quoteId}/status`,
      payload,
    );
    return response.data.data;
  },
};
