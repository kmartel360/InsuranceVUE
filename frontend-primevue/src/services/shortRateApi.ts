import { api } from "@/services/api";
import type { components } from "@/api/generated/schema";

// ---------------------------------------------------------------------------
// Types (sourced from generated OpenAPI schema)
// ---------------------------------------------------------------------------

export type ShortRateLookupTier = components["schemas"]["ShortRateLookupTier"];
export type ShortRateFormulaTier = components["schemas"]["ShortRateFormulaTier"];
export type ShortRateTier = ShortRateLookupTier | ShortRateFormulaTier;

export type ShortRateTable = Omit<components["schemas"]["ShortRateTableResponse"], "tiers"> & {
  tiers: ShortRateTier[];
};

export interface ShortRateTablePayload {
  insurance_company_id: number;
  line_of_business_id?: number | null;
  name: string;
  table_type: "lookup" | "formula";
  tiers: ShortRateTier[];
  is_active?: boolean;
  notes?: string | null;
}

export type ShortRateCalculatePayload = components["schemas"]["ShortRateCalculateRequest"];
export type ShortRateCalculateResult = components["schemas"]["ShortRateCalculateResultResponse"];

// ---------------------------------------------------------------------------
// API functions
// ---------------------------------------------------------------------------

export async function getShortRateTables(params?: {
  insurance_company_id?: number;
  line_of_business_id?: number | null;
  include_inactive?: boolean;
}): Promise<ShortRateTable[]> {
  const res = await api.get<components["schemas"]["ShortRateTablesListResponse"]>(
    "/short-rate/tables",
    { params },
  );
  return (res.data.data ?? []) as ShortRateTable[];
}

export async function getShortRateTable(id: number): Promise<ShortRateTable> {
  const res = await api.get<components["schemas"]["ShortRateTableEnvelope"]>(
    `/short-rate/tables/${id}`,
  );
  return res.data.data as ShortRateTable;
}

export async function createShortRateTable(
  payload: ShortRateTablePayload,
): Promise<ShortRateTable> {
  const res = await api.post<components["schemas"]["ShortRateTableEnvelope"]>(
    "/short-rate/tables",
    payload,
  );
  return res.data.data as ShortRateTable;
}

export async function updateShortRateTable(
  id: number,
  payload: Partial<ShortRateTablePayload>,
): Promise<ShortRateTable> {
  const res = await api.put<components["schemas"]["ShortRateTableEnvelope"]>(
    `/short-rate/tables/${id}`,
    payload,
  );
  return res.data.data as ShortRateTable;
}

export async function deactivateShortRateTable(id: number): Promise<void> {
  await api.delete(`/short-rate/tables/${id}`);
}

export async function calculateShortRate(
  payload: ShortRateCalculatePayload,
): Promise<ShortRateCalculateResult> {
  const res = await api.post<components["schemas"]["ShortRateCalculateEnvelope"]>(
    "/short-rate/calculate",
    payload,
  );
  return res.data.data;
}
