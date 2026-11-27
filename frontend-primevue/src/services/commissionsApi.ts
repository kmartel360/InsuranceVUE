import type { components } from "@/api/generated/schema";
import { api } from "@/services/api";

type ApiSchemas = components["schemas"];

// ─── Types ────────────────────────────────────────────────────────────────────

export interface LineOfBusiness {
  id: number;
  name: string;
  is_active: boolean;
  commission_rate?: number | null;
  business_segment?: "personal" | "commercial" | null;
  coverage_type?: "auto" | "home" | "commercial" | "garage_auto" | null;
}

export type CompanyAgreement = ApiSchemas["CompanyAgreementResponse"] & {
  line_of_business?: LineOfBusiness;
};

export type CreateAgreementRequest = ApiSchemas["CompanyAgreementCreateRequest"];
export type UpdateAgreementRequest = ApiSchemas["CompanyAgreementUpdateRequest"];
export type ConflictCheckRequest = ApiSchemas["AgreementConflictCheckRequest"];

// ─── Commission Structures ────────────────────────────────────────────────────

export interface CommissionStructure {
  id: number;
  code: string;
  name: string;
  brokerage_percentage: number;
  branch_percentage: number;
  user_percentage: number;
  transaction_types?: string | null;
  effective_date: string;
  end_date?: string | null;
  user_id?: number | null;
  branch_id?: number | null;
  is_active: boolean;
  is_default: boolean;
  created_at: string;
  updated_at: string;
}

export type CreateStructureRequest = {
  code: string;
  name: string;
  brokerage_percentage: number;
  branch_percentage: number;
  user_percentage: number;
  transaction_types?: string | null;
  effective_date: string;
  end_date?: string | null;
  user_id?: number | null;
  branch_id?: number | null;
};

export interface StructurePreviewResult {
  total_commission: number;
  brokerage_amount: number;
  branch_amount: number;
  user_amount: number;
  commission_rate: number;
}

// ─── Commission Calculations (new: 3 allocations per transaction) ────────────

export interface CommissionAllocation {
  id: number;
  transaction_id: number;
  recipient_type: "brokerage" | "branch" | "agent";
  recipient_id: number | null;
  percentage: number;
  amount: number;
  allow_chargeback: boolean;
  agreement_snapshot: Record<string, unknown> | null;
  calculated_at: string;
  calculated_by: number | null;
}

export interface TransactionCalculation {
  transaction_id: number;
  policy_id: number;
  policy_number: string;
  transaction_type: string;
  transaction_date: string | null;
  statement_month: string | null;
  premium: number | null;
  commission_rate: number | null;
  gross_commission: number | null;
  actual_commission: number | null;
  status: string;
  allocations: Record<"brokerage" | "branch" | "agent", CommissionAllocation>;
  brokerage_amount: number | null;
  branch_amount: number | null;
  agent_amount: number | null;
}

/** @deprecated Use TransactionCalculation — kept for components not yet migrated */
export interface CommissionCalculation {
  id: number;
  policy_event_id: number;
  policy_id: number;
  premium: number;
  commission_rate: number;
  total_commission: number;
  brokerage_amount: number;
  branch_amount: number;
  user_amount: number;
  calculated_at: string;
}

export interface CalculationSummary {
  total_policies: number;
  total_premium: number;
  total_commission: number;
  total_agent_share: number;
}

export interface RecalculationResult {
  success: number;
  failed: number;
  skipped: number;
}

// ─── API ─────────────────────────────────────────────────────────────────────

export const commissionsApi = {
  // ── Agreements ─────────────────────────────────────────────────────────────

  async getAgreements(
    params: {
      insurance_company_id?: number;
      line_of_business_id?: number;
      is_active?: boolean;
      per_page?: number;
    } = {},
  ): Promise<CompanyAgreement[]> {
    const res = await api.get("/commissions/agreements", { params: { per_page: 500, ...params } });
    const body = res.data;
    return body.agreements || body.data || [];
  },

  async createAgreement(data: CreateAgreementRequest): Promise<CompanyAgreement> {
    const res = await api.post("/commissions/agreements", data);
    return res.data.agreement ?? res.data.data ?? res.data;
  },

  async updateAgreement(
    id: number,
    data: UpdateAgreementRequest,
  ): Promise<CompanyAgreement> {
    const res = await api.put(`/commissions/agreements/${id}`, data);
    return res.data.agreement ?? res.data.data ?? res.data;
  },

  async endAgreement(id: number, end_date: string, notes?: string): Promise<CompanyAgreement> {
    const res = await api.put(`/commissions/agreements/${id}/end`, { end_date, notes });
    return res.data.agreement ?? res.data.data ?? res.data;
  },

  async deleteAgreement(id: number): Promise<void> {
    await api.delete(`/commissions/agreements/${id}`);
  },

  async checkConflicts(
    data: ConflictCheckRequest,
  ): Promise<{ has_conflicts: boolean; conflicts: CompanyAgreement[] }> {
    const res = await api.post("/commissions/agreements/conflicts", data);
    return res.data;
  },

  // ── Lines of Business ──────────────────────────────────────────────────────

  async getLinesOfBusiness(): Promise<LineOfBusiness[]> {
    const res = await api.get("/line-of-business");
    const raw = res.data;
    const arr: LineOfBusiness[] = Array.isArray(raw) ? raw : (raw.data ?? []);
    return arr.filter((l) => l.is_active).sort((a, b) => a.name.localeCompare(b.name));
  },
};
