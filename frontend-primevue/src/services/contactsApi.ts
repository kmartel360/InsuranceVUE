import { api } from "@/services/api";

// ─── Types ───────────────────────────────────────────────────────────────────

export interface AdditionalInterest {
  id: number;
  name: string;
  address1: string | null;
  address2: string | null;
  city: string | null;
  province: string | null; // max 2 chars (e.g. "ON")
  postal_code: string | null;
  created_at: string | null;
}

export interface AdditionalInterestsPage {
  data: AdditionalInterest[];
  pagination: {
    page: number;
    per_page: number;
    total: number;
    pages: number;
  };
}

export type AdditionalInterestPayload = Omit<AdditionalInterest, "id" | "created_at">;

// ─── API ─────────────────────────────────────────────────────────────────────

export const additionalInterestsApi = {
  /**
   * Fetch a paginated list of contacts.
   * Optionally pass `search` to filter server-side (if supported),
   * or filter client-side after fetching with a large per_page.
   */
  async list(
    params: { page?: number; per_page?: number; search?: string } = {},
  ): Promise<AdditionalInterestsPage> {
    const res = await api.get("/additional-interests", {
      params: { ...params, page: params.page ?? 1, per_page: params.per_page ?? 50 },
    });
    return res.data as AdditionalInterestsPage;
  },

  async get(id: number): Promise<AdditionalInterest> {
    const res = await api.get(`/additional-interests/${id}`);
    return res.data as AdditionalInterest;
  },

  async create(payload: AdditionalInterestPayload): Promise<AdditionalInterest> {
    const res = await api.post("/additional-interests", payload);
    return res.data as AdditionalInterest;
  },

  async update(
    id: number,
    payload: Partial<AdditionalInterestPayload>,
  ): Promise<AdditionalInterest> {
    const res = await api.put(`/additional-interests/${id}`, payload);
    return res.data as AdditionalInterest;
  },

  async delete(id: number): Promise<void> {
    await api.delete(`/additional-interests/${id}`);
  },
};
