import { api } from "@/services/api";

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

export interface ShortRateLookupTier {
  day_from: number;
  day_to: number;
  retained_pct: number;
}

export interface ShortRateFormulaTier {
  day_from: number;
  day_to: number;
  formula: "pro_rata" | "pro_rata_plus_penalty";
  penalty_pct?: number;
}

export type ShortRateTier = ShortRateLookupTier | ShortRateFormulaTier;

export interface ShortRateTable {
  id: number;
  insurance_company_id: number;
  insurance_company_name?: string;
  line_of_business_id: number | null;
  line_of_business_name?: string | null;
  name: string;
  table_type: "lookup" | "formula";
  tiers: ShortRateTier[];
  is_active: boolean;
  notes?: string | null;
  created_at?: string;
}

export interface ShortRateTablePayload {
  insurance_company_id: number;
  line_of_business_id?: number | null;
  name: string;
  table_type: "lookup" | "formula";
  tiers: ShortRateTier[];
  is_active?: boolean;
  notes?: string | null;
}

export interface ShortRateCalculatePayload {
  table_id: number;
  annual_premium: string;
  start_date: string; // YYYY-MM-DD
  cancellation_date: string; // YYYY-MM-DD
}

export interface ShortRateCalculateResult {
  table_id: number;
  table_name: string;
  table_type: "lookup" | "formula";
  days_in_force: number;
  annual_premium: string;
  tier: ShortRateTier;
  retained_pct: string;
  retained_amount: string;
  refund_amount: string;
  pro_rata_earned?: string | null;
  penalty_pct?: string | null;
  penalty_amount?: string | null;
}

// ---------------------------------------------------------------------------
// API functions
// ---------------------------------------------------------------------------

export async function getShortRateTables(params?: {
  insurance_company_id?: number;
  line_of_business_id?: number | null;
  include_inactive?: boolean;
}): Promise<ShortRateTable[]> {
  const res = await api.get("/short-rate/tables", { params });
  return res.data.data;
}

export async function getShortRateTable(id: number): Promise<ShortRateTable> {
  const res = await api.get(`/short-rate/tables/${id}`);
  return res.data.data;
}

export async function createShortRateTable(
  payload: ShortRateTablePayload,
): Promise<ShortRateTable> {
  const res = await api.post("/short-rate/tables", payload);
  return res.data.data;
}

export async function updateShortRateTable(
  id: number,
  payload: Partial<ShortRateTablePayload>,
): Promise<ShortRateTable> {
  const res = await api.put(`/short-rate/tables/${id}`, payload);
  return res.data.data;
}

export async function deactivateShortRateTable(id: number): Promise<void> {
  await api.delete(`/short-rate/tables/${id}`);
}

export async function calculateShortRate(
  payload: ShortRateCalculatePayload,
): Promise<ShortRateCalculateResult> {
  const res = await api.post("/short-rate/calculate", payload);
  return res.data.data;
}
