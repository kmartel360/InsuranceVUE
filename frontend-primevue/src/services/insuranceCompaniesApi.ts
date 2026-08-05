import { api } from "@/services/api";

// ─── Types ────────────────────────────────────────────────────────────────────

export interface PhoneEntry {
  type: string;
  number: string;
}

export interface EmailEntry {
  type: string;
  email: string;
}

export interface InsuranceCompany {
  id: number;
  name: string;
  address1: string | null;
  address2: string | null;
  city: string | null;
  province: string | null;
  postal_code: string | null;
  phone: string | null;
  phones: PhoneEntry[];
  emails: EmailEntry[];
  created_at: string | null;
  google_contact_id: number | null;
}

export interface InsuranceCompanyForm {
  name: string;
  address1?: string;
  address2?: string;
  city?: string;
  province?: string;
  postal_code?: string;
  phones?: PhoneEntry[];
  emails?: EmailEntry[];
}

// ─── API ─────────────────────────────────────────────────────────────────────

export const insuranceCompaniesApi = {
  async list(): Promise<InsuranceCompany[]> {
    const res = await api.get("/insurance-companies", { params: { per_page: 500 } });
    const raw = res.data;
    const arr: InsuranceCompany[] = Array.isArray(raw) ? raw : ((raw as any).data ?? []);
    return arr.sort((a, b) => a.name.localeCompare(b.name));
  },

  async get(id: number): Promise<InsuranceCompany> {
    const res = await api.get(`/insurance-companies/${id}`);
    return res.data as InsuranceCompany;
  },

  async create(form: InsuranceCompanyForm): Promise<InsuranceCompany> {
    const res = await api.post("/insurance-companies", form);
    return res.data as InsuranceCompany;
  },

  async update(id: number, form: InsuranceCompanyForm): Promise<InsuranceCompany> {
    const res = await api.put(`/insurance-companies/${id}`, form);
    return res.data as InsuranceCompany;
  },

  async delete(id: number): Promise<{ message: string }> {
    const res = await api.delete(`/insurance-companies/${id}`);
    return res.data as { message: string };
  },
};
