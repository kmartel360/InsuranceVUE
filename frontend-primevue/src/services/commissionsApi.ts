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
