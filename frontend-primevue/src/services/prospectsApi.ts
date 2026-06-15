import { api } from "@/services/api";

// ─── Types ────────────────────────────────────────────────────────────────────

export type ProspectStatus = "new" | "contacted" | "quoted" | "won" | "lost";
export type ProspectSource = "referral" | "cold_call" | "web" | "walk_in" | "other";
export type CustomerType = "personal" | "commercial";

export interface Prospect {
  id: number;
  brokerage_id: number | null;
  branch_id: number | null;
  assigned_user_id: number | null;
  assigned_user_name: string | null;
  customer_type: CustomerType;
  first_name: string | null;
  last_name: string | null;
  company_name: string | null;
  display_name: string;
  phones: Array<{ type: string; number: string }>;
  emails: Array<{ type: string; email: string }>;
  address: string | null;
  city: string | null;
  province: string | null;
  postal_code: string | null;
  source: ProspectSource | null;
  status: ProspectStatus;
  lines_of_business_interest: number[];
  estimated_annual_premium: number | null;
  notes: string | null;
  follow_up_date: string | null;
  converted_at: string | null;
  converted_client_code: string | null;
  created_at: string;
  updated_at: string;
}

export interface ProspectInput {
  customer_type?: CustomerType;
  status?: ProspectStatus;
  source?: ProspectSource | null;
  first_name?: string | null;
  last_name?: string | null;
  company_name?: string | null;
  phones?: Array<{ type: string; number: string }>;
  emails?: Array<{ type: string; email: string }>;
  address?: string | null;
  city?: string | null;
  province?: string | null;
  postal_code?: string | null;
  estimated_annual_premium?: number | null;
  notes?: string | null;
  follow_up_date?: string | null;
  lines_of_business_interest?: number[];
  brokerage_id?: number | null;
  branch_id?: number | null;
  assigned_user_id?: number | null;
}

export interface ProspectsListResponse {
  success: boolean;
  data: Prospect[];
  meta?: {
    page: number;
    per_page: number;
    total: number;
    pages: number;
  };
}

// ─── API ──────────────────────────────────────────────────────────────────────

export const prospectsApi = {
  list(
    params: {
      status?: ProspectStatus;
      assigned_user_id?: number;
      brokerage_id?: number;
      branch_id?: number;
      search?: string;
      page?: number;
      per_page?: number;
    } = {},
  ): Promise<ProspectsListResponse> {
    return api.get<ProspectsListResponse>("/prospects", { params }).then((r) => r.data);
  },

  get(id: number): Promise<Prospect> {
    return api
      .get<{ success: boolean; data: Prospect }>(`/prospects/${id}`)
      .then((r) => r.data.data);
  },

  create(data: ProspectInput): Promise<Prospect> {
    return api
      .post<{ success: boolean; data: Prospect }>("/prospects", data)
      .then((r) => r.data.data);
  },

  update(id: number, data: ProspectInput): Promise<Prospect> {
    return api
      .put<{ success: boolean; data: Prospect }>(`/prospects/${id}`, data)
      .then((r) => r.data.data);
  },

  delete(id: number): Promise<void> {
    return api.delete(`/prospects/${id}`).then(() => undefined);
  },

  convert(
    id: number,
    options: { writing_user_id?: number } = {},
  ): Promise<{ customer_code: string }> {
    return api
      .post<{ success: boolean; customer_code: string }>(`/prospects/${id}/convert`, options)
      .then((r) => r.data);
  },
};
