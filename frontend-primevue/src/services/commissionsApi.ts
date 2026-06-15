import { api } from "@/services/api";

// ─── Types ────────────────────────────────────────────────────────────────────

export interface LineOfBusiness {
  id: number;
  name: string;
  is_active: boolean;
  commission_rate?: number | null;
  business_segment?: "personal" | "commercial" | null;
  coverage_type?: "auto" | "commercial" | null;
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

// ─── API ─────────────────────────────────────────────────────────────────────

export const commissionsApi = {
  // Agreements ----------------------------------------------------------------

  async getAgreements(
    params: { insurance_company_id?: number; per_page?: number } = {},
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

  async deleteAgreement(id: number): Promise<void> {
    await api.delete(`/commissions/agreements/${id}`);
  },

  async checkConflicts(
    data: ConflictCheckRequest,
  ): Promise<{ has_conflicts: boolean; conflicts: CompanyAgreement[] }> {
    const res = await api.post("/commissions/agreements/conflicts", data);
    return res.data;
  },

  // Lines of Business ---------------------------------------------------------

  async getLinesOfBusiness(): Promise<LineOfBusiness[]> {
    const res = await api.get("/line-of-business");
    const raw = res.data;
    const arr: LineOfBusiness[] = Array.isArray(raw) ? raw : (raw.data ?? []);
    return arr.filter((l) => l.is_active).sort((a, b) => a.name.localeCompare(b.name));
  },
};
