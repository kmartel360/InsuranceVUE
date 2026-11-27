import { api } from "@/services/api";
import type { components } from "@/api/generated/schema";

// ─── Types (sourced from generated OpenAPI schema) ───────────────────────────

export type PhoneEntry = components["schemas"]["PhoneEntry"];
export type EmailEntry = components["schemas"]["EmailEntry"];
export type InsuranceCompany = Omit<
  components["schemas"]["InsuranceCompanyResponse"],
  "phones" | "emails" | "active_agreements_count" | "short_rate_tables_count" | "auto_offerings_configured"
> & {
  phones: PhoneEntry[];
  emails: EmailEntry[];
  active_agreements_count?: number;
  short_rate_tables_count?: number;
  auto_offerings_configured?: boolean;
};
export type InsuranceCompanyForm = components["schemas"]["InsuranceCompanyCreateRequest"];

// ─── API ─────────────────────────────────────────────────────────────────────

export const insuranceCompaniesApi = {
  async list(params?: { search?: string; page?: number; per_page?: number }): Promise<InsuranceCompany[]> {
    const res = await api.get<components["schemas"]["InsuranceCompaniesListResponse"]>(
      "/insurance-companies",
      { params: { per_page: 500, ...params } },
    );
    const arr = (res.data.data ?? []) as InsuranceCompany[];
    return arr.sort((a, b) => a.name.localeCompare(b.name));
  },

  async get(id: number): Promise<InsuranceCompany> {
    const res = await api.get<InsuranceCompany>(`/insurance-companies/${id}`);
    return res.data;
  },

  async create(form: InsuranceCompanyForm): Promise<InsuranceCompany> {
    const res = await api.post<InsuranceCompany>("/insurance-companies", form);
    return res.data;
  },

  async update(
    id: number,
    form: components["schemas"]["InsuranceCompanyUpdateRequest"],
  ): Promise<InsuranceCompany> {
    const res = await api.put<InsuranceCompany>(`/insurance-companies/${id}`, form);
    return res.data;
  },

  async delete(id: number): Promise<void> {
    await api.delete(`/insurance-companies/${id}`);
  },
};
