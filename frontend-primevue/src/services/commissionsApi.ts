import { api } from "@/services/api";

// ─── Types ────────────────────────────────────────────────────────────────────

export interface LineOfBusiness {
  id: number;
  name: string;
  is_active: boolean;
  commission_rate?: number | null;
  business_segment?: "personal" | "commercial" | null;
  coverage_type?: "auto" | "home" | "commercial" | null;
}

export interface CompanyAgreement {
  id: number;
  insurance_company_id: number;
  line_of_business_id: number;
  label?: string;
  commission_rate: number; // stored as decimal (0.125 = 12.5%)
  effective_date: string;
  end_date?: string;
  transaction_types?: string;
  notes?: string;
  priority?: number;
  created_at: string;
  updated_at: string;
  line_of_business?: LineOfBusiness;
}

export interface CreateAgreementRequest {
  insurance_company_id: number;
  line_of_business_id: number;
  label?: string;
  commission_rate: number; // decimal
  effective_date: string;
  end_date?: string;
  transaction_types?: string;
  notes?: string;
  check_conflicts?: boolean;
}

export interface ConflictCheckRequest {
  insurance_company_id: number;
  line_of_business_id: number;
  effective_date: string;
  end_date?: string;
  transaction_types?: string;
  exclude_agreement_id?: number;
}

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
    return res.data.data ?? res.data;
  },

  async updateAgreement(
    id: number,
    data: Partial<CreateAgreementRequest>,
  ): Promise<CompanyAgreement> {
    const res = await api.put(`/commissions/agreements/${id}`, data);
    return res.data.data ?? res.data;
  },

  async endAgreement(id: number, end_date: string, notes?: string): Promise<CompanyAgreement> {
    const res = await api.put(`/commissions/agreements/${id}/end`, { end_date, notes });
    return res.data.data ?? res.data;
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

  // ── Structures ─────────────────────────────────────────────────────────────

  async getStructures(
    params: { is_active?: boolean; user_id?: number; branch_id?: number; search?: string } = {},
  ): Promise<CommissionStructure[]> {
    const res = await api.get("/commissions/structures", { params });
    return res.data.data ?? res.data ?? [];
  },

  async getStructure(id: number): Promise<CommissionStructure> {
    const res = await api.get(`/commissions/structures/${id}`);
    return res.data.data ?? res.data;
  },

  async createStructure(data: CreateStructureRequest): Promise<CommissionStructure> {
    const res = await api.post("/commissions/structures", data);
    return res.data.data ?? res.data;
  },

  async updateStructure(
    id: number,
    data: Partial<CreateStructureRequest>,
  ): Promise<CommissionStructure> {
    const res = await api.put(`/commissions/structures/${id}`, data);
    return res.data.data ?? res.data;
  },

  async deleteStructure(id: number): Promise<void> {
    await api.delete(`/commissions/structures/${id}`);
  },

  async previewStructure(
    premium: number,
    commission_rate: number,
    structure: Pick<
      CommissionStructure,
      "brokerage_percentage" | "branch_percentage" | "user_percentage"
    >,
  ): Promise<StructurePreviewResult> {
    const res = await api.post("/commissions/structures/preview", {
      premium,
      commission_rate,
      ...structure,
    });
    return res.data.data ?? res.data;
  },

  // ── Calculations ───────────────────────────────────────────────────────────

  async calculate(transaction_id: number, user_id?: number): Promise<TransactionCalculation> {
    const res = await api.post("/commissions/calculate", { transaction_id, user_id });
    return res.data.calculation ?? res.data.data ?? res.data;
  },

  async recalculate(params: {
    start_date: string;
    end_date: string;
    user_id?: number;
    branch_id?: number;
    force?: boolean;
  }): Promise<RecalculationResult> {
    const res = await api.post("/commissions/recalculate", params);
    return res.data.data ?? res.data;
  },

  async getCalculation(id: number): Promise<TransactionCalculation> {
    const res = await api.get(`/commissions/calculations/${id}`);
    return res.data.calculation ?? res.data.data ?? res.data;
  },

  async getCalculationsByUser(
    userId: number,
    params: { start_date?: string; end_date?: string } = {},
  ): Promise<{ calculations: CommissionAllocation[]; summary: CalculationSummary }> {
    const res = await api.get(`/commissions/calculations/by-user/${userId}`, { params });
    return res.data.data ?? res.data;
  },

  async getCalculationsByBranch(
    branchId: number,
    params: { period?: string } = {},
  ): Promise<{ calculations: TransactionCalculation[]; summary: CalculationSummary }> {
    const res = await api.get(`/commissions/calculations/by-branch/${branchId}`, { params });
    return res.data.data ?? res.data;
  },

  // ── Lines of Business ──────────────────────────────────────────────────────

  async getLinesOfBusiness(): Promise<LineOfBusiness[]> {
    const res = await api.get("/line-of-business");
    const raw = res.data;
    const arr: LineOfBusiness[] = Array.isArray(raw) ? raw : (raw.data ?? []);
    return arr.filter((l) => l.is_active).sort((a, b) => a.name.localeCompare(b.name));
  },
};
