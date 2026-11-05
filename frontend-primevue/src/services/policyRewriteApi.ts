import { api } from "@/services/api";

export interface PolicyRewriteAgreementOption {
  id: number;
  insurance_company_id: number;
  insurance_company_name: string | null;
  line_of_business_id: number;
  line_of_business_name: string | null;
  label: string | null;
  commission_rate: number;
  eligible: boolean;
  eligibility_error: string | null;
}

export interface PolicyRewriteAutoOptions {
  start_date: string;
  agreements: PolicyRewriteAgreementOption[];
  auto_lines_of_business: Array<{ id: number; name: string }>;
}

export interface RewriteAutoCoverage {
  coverage_code: string;
  state: "unknown" | "included" | "excluded";
  limit_amount?: number | string | null;
  deductible?: number | string | null;
  endorsements?: Array<Record<string, string>>;
  notes?: string | null;
}

export interface RewriteAutoVehicle {
  vehicle_key: string;
  year: number;
  make: string;
  model: string;
  trim?: string | null;
  vin?: string | null;
  plate?: string | null;
  use_code?: string | null;
  annual_km?: number | null;
  km_one_way?: number | null;
  ownership?: "owned" | "leased" | "financed" | null;
  purchase_price?: number | string | null;
  purchase_date?: string | null;
  purchase_condition?: "new" | "used" | null;
  km_at_purchase?: number | null;
  lienholder_name?: string | null;
  lienholder_address?: string | null;
  lienholder_city?: string | null;
  lienholder_province?: string | null;
  lienholder_postal?: string | null;
  is_commercial?: boolean;
  use_class?: 35 | 36 | 44 | null;
  pleasure_pct?: number | string | null;
  business_pct?: number | string | null;
  normal_radius?: number | null;
  max_radius?: number | null;
  gvw?: number | null;
  class_rating?: string | null;
  liability_star?: string | null;
  collision_star?: string | null;
  quoted_premium?: number | string | null;
  coverages: RewriteAutoCoverage[];
}

export interface RewriteAutoConviction {
  date?: string | null;
  conviction_type: string;
  severity?: string | null;
}

export interface RewriteAutoClaim {
  date?: string | null;
  at_fault: boolean;
  description: string;
}

export interface RewriteAutoLapse {
  date?: string | null;
  duration_months?: number | null;
  description?: string | null;
  reinstate_date?: string | null;
}

export interface RewriteAutoDriver {
  member_id: number;
  member_snapshot?: {
    company_name: string | null;
    first_name: string | null;
    last_name: string | null;
    date_of_birth: string | null;
  };
  date_of_birth?: string | null;
  gender?: string | null;
  marital_status?: string | null;
  role?: "principal" | "occasional" | "excluded" | null;
  principal_vehicle_key?: string | null;
  licence_number?: string | null;
  licence_province?: string | null;
  licence_class?: "G" | "G2" | "G1" | "M" | null;
  g1_date?: string | null;
  g2_date?: string | null;
  g_date?: string | null;
  years_licensed?: number | null;
  drivers_training?: boolean;
  relationship?: string | null;
  convictions?: RewriteAutoConviction[];
  claims?: RewriteAutoClaim[];
  lapses?: RewriteAutoLapse[];
  occupation?: string | null;
  retired?: boolean;
  continuously_insured_since?: string | null;
  current_company_since?: string | null;
  current_carrier?: string | null;
}

export interface RewriteAutoContract {
  vehicles: RewriteAutoVehicle[];
  drivers: RewriteAutoDriver[];
}

export interface PolicyRewriteQuoteInput {
  insurance_company_id: number;
  line_of_business_id: number;
  commission_agreement_id: number;
  start_date: string;
  expiry_date: string;
  named_insured_ids: number[];
  auto_contract: RewriteAutoContract;
  policy_number?: string | null;
  premium?: number | string | null;
  statement_month?: string | null;
  billing_type?: "company_bill" | "agency_bill";
  notes?: string | null;
}

export interface PolicyRewriteTransaction {
  id: number;
  transaction_type: "NBS";
  effective_date: string;
  premium: number;
  statement_month: string | null;
  status: "pending" | "confirmed";
  gross_commission: number | null;
  brokerage_amount: number | null;
  branch_amount: number | null;
  agent_amount: number | null;
}

export interface PolicyRewriteQuote {
  id: number;
  version: number;
  client_customer_code: string;
  status: "quote" | "issued";
  policy_number: string | null;
  insurance_company_id: number;
  insurance_company_name: string;
  line_of_business_id: number;
  line_of_business_name: string;
  commission_agreement_id: number;
  brokerage_branch_agreement_id: number;
  user_commission_agreement_id: number;
  brokerage_id: number;
  branch_id: number;
  writing_user_id: number;
  start_date: string;
  expiry_date: string;
  premium: number | null;
  statement_month: string | null;
  billing_type: "company_bill" | "agency_bill";
  named_insureds: Array<{
    member_id: number;
    company_name: string | null;
    first_name: string | null;
    last_name: string | null;
    date_of_birth: string | null;
  }>;
  auto_contract: RewriteAutoContract;
  commission_basis: {
    company: { id: number; name: string; rate: string; label: string | null };
    line_of_business: { id: number; name: string };
    brokerage: { agreement_id: number; id: number; percentage: string };
    branch: { id: number; percentage: string };
    agent: {
      agreement_id: number;
      id: number;
      percentage: string;
      allow_chargeback: boolean;
    };
    transaction_type: "NBS";
    effective_date: string;
  };
  notes: string | null;
  issued_at: string | null;
  created_at: string | null;
  updated_at: string | null;
  transaction: PolicyRewriteTransaction | null;
}

type ApiEnvelope<T> = { success: boolean; data: T };

export const policyRewriteApi = {
  async autoOptions(customerCode: string, startDate: string): Promise<PolicyRewriteAutoOptions> {
    const response = await api.get<ApiEnvelope<PolicyRewriteAutoOptions>>(
      `/accounts/${customerCode}/policy-rewrite/auto-options`,
      { params: { start_date: startDate } },
    );
    return response.data.data;
  },

  async listAutoQuotes(customerCode: string): Promise<PolicyRewriteQuote[]> {
    const response = await api.get<ApiEnvelope<PolicyRewriteQuote[]>>(
      `/accounts/${customerCode}/policy-rewrite/auto-quotes`,
    );
    return response.data.data;
  },

  async getAutoQuote(customerCode: string, quoteId: number): Promise<PolicyRewriteQuote> {
    const response = await api.get<ApiEnvelope<PolicyRewriteQuote>>(
      `/accounts/${customerCode}/policy-rewrite/auto-quotes/${quoteId}`,
    );
    return response.data.data;
  },

  async createAutoQuote(
    customerCode: string,
    payload: PolicyRewriteQuoteInput,
  ): Promise<PolicyRewriteQuote> {
    const response = await api.post<ApiEnvelope<PolicyRewriteQuote>>(
      `/accounts/${customerCode}/policy-rewrite/auto-quotes`,
      payload,
    );
    return response.data.data;
  },

  async updateAutoQuote(
    customerCode: string,
    quoteId: number,
    payload: PolicyRewriteQuoteInput & { version: number },
  ): Promise<PolicyRewriteQuote> {
    const response = await api.put<ApiEnvelope<PolicyRewriteQuote>>(
      `/accounts/${customerCode}/policy-rewrite/auto-quotes/${quoteId}`,
      payload,
    );
    return response.data.data;
  },

  async reviewAutoQuote(
    customerCode: string,
    quoteId: number,
    version: number,
  ): Promise<void> {
    await api.post(
      `/accounts/${customerCode}/policy-rewrite/auto-quotes/${quoteId}/review`,
      { version },
    );
  },

  async issueAutoQuote(
    customerCode: string,
    quoteId: number,
    version: number,
  ): Promise<PolicyRewriteQuote> {
    const response = await api.post<ApiEnvelope<PolicyRewriteQuote>>(
      `/accounts/${customerCode}/policy-rewrite/auto-quotes/${quoteId}/issue`,
      { version },
    );
    return response.data.data;
  },
};
