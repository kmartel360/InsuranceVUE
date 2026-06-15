import { api } from "./api";

// ─── Field & Section Definitions ─────────────────────────────────────────────

export type FieldType =
  | "text"
  | "number"
  | "currency"
  | "date"
  | "checkbox"
  | "select"
  | "textarea"
  | "radio"
  | "heading"
  | "divider";
export type FieldWidth = "full" | "half" | "third" | "quarter";

/**
 * How sections are presented to the end user when filling the form.
 *   sections — stacked vertically (default, original behaviour)
 *   tabs     — each section becomes a PrimeVue Tab
 *   pages    — multi-page wizard with Prev / Next navigation; sections with the
 *              same `page` number are displayed together on that page
 */
export type LayoutMode = "sections" | "tabs" | "pages";

export interface ShowIfCondition {
  field: string; // key of another field in the same section
  value: unknown; // equality check
}

export interface CoverageFieldDef {
  key: string;
  label: string;
  type: FieldType;
  width?: FieldWidth;
  placeholder?: string;
  options?: string[]; // for type === 'select'
  show_if?: ShowIfCondition;
  required?: boolean;
}

export interface CoverageSectionDef {
  key: string;
  label: string;
  collapsible?: boolean;
  /** Page number (1-based) — only used when schema layout_mode === 'pages' */
  page?: number;
  fields: CoverageFieldDef[];
}

export interface CoverageSchemaRecord {
  id: number;
  name: string;
  slug: string;
  description: string | null;
  icon: string | null;
  /** How sections are presented in the form renderer */
  layout_mode?: LayoutMode;
  sections: CoverageSectionDef[];
  is_active: boolean;
  sort_order: number;
  created_at: string | null;
  updated_at: string | null;
}

// ─── Policy Coverage Types ────────────────────────────────────────────────────

export interface PolicyCoverageRecord {
  id: number;
  policy_id: number;
  coverage_schema_id: number;
  form_data: Record<string, unknown>;
  insurance_company_id: number | null;
  created_at: string | null;
  updated_at: string | null;
  schema?: CoverageSchemaRecord;
}

// ─── Schema CRUD ─────────────────────────────────────────────────────────────

export async function listCoverageSchemas(activeOnly = false): Promise<CoverageSchemaRecord[]> {
  const res = await api.get("/coverage-schemas", {
    params: activeOnly ? { active_only: "true" } : {},
  });
  return res.data.data;
}

export async function getCoverageSchema(id: number): Promise<CoverageSchemaRecord> {
  const res = await api.get(`/coverage-schemas/${id}`);
  return res.data;
}

export async function createCoverageSchema(
  data: Partial<CoverageSchemaRecord>,
): Promise<CoverageSchemaRecord> {
  const res = await api.post("/coverage-schemas", data);
  return res.data;
}

export async function updateCoverageSchema(
  id: number,
  data: Partial<CoverageSchemaRecord>,
): Promise<CoverageSchemaRecord> {
  const res = await api.put(`/coverage-schemas/${id}`, data);
  return res.data;
}

export async function deleteCoverageSchema(id: number): Promise<void> {
  await api.delete(`/coverage-schemas/${id}`);
}

// ─── Policy Coverage ─────────────────────────────────────────────────────────

export async function listPolicyCoverages(policyId: number): Promise<PolicyCoverageRecord[]> {
  const res = await api.get(`/policies/${policyId}/coverages`);
  return res.data.data;
}

export async function getPolicyCoverage(
  policyId: number,
  slug: string,
): Promise<PolicyCoverageRecord | null> {
  const res = await api.get(`/policies/${policyId}/coverages/${slug}`);
  return Object.keys(res.data).length === 0 ? null : res.data;
}

export async function upsertPolicyCoverage(
  policyId: number,
  slug: string,
  data: Partial<PolicyCoverageRecord>,
): Promise<PolicyCoverageRecord> {
  const res = await api.put(`/policies/${policyId}/coverages/${slug}`, data);
  return res.data;
}

export async function deletePolicyCoverage(policyId: number, slug: string): Promise<void> {
  await api.delete(`/policies/${policyId}/coverages/${slug}`);
}
