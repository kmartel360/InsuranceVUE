import { api } from "@/services/api";

// ─── Types ────────────────────────────────────────────────────────────────────
// Mirrors CommercialPolicyCoverage / CommercialPolicyCoverageLocation / CommercialCoverageChangeLog
// in models.py. See COMMERCIAL_COVERAGE_MODULE_PLAN.md for the field inventory per category.

export interface CommercialCoverageLocationV2 {
  id?: number;
  coverage_id?: number;
  order_position?: number;
  address_line1?: string | null;
  city?: string | null;
  province?: string | null;
  postal_code?: string | null;
  broad_form_all_risk?: boolean;
  named_perils?: boolean;
  actual_cash_value?: boolean;
  replacement_cost?: boolean;
  delete_same_site_clause?: boolean;
  sewer_backup?: boolean;
  flood?: boolean;
  earthquake?: boolean;
  blanket_coverage?: boolean;
  stated_amount_waiver?: boolean;
  bylaws?: boolean;
  extension_endorsement?: boolean;
  building_coverage?: boolean;
  building_deductible?: number | null;
  building_coinsurance?: string | null;
  building_limit?: number | null;
  contents_coverage?: boolean;
  contents_deductible?: number | null;
  equipment_limit?: number | null;
  tenants_improvements_limit?: number | null;
  stock_acv_limit?: number | null;
  customers_goods_limit?: number | null;
  contents_total?: number | null;
  condo_coverage?: boolean;
  condo_a_deductible?: number | null;
  condo_a_limit?: number | null;
  condo_b_deductible?: number | null;
  condo_b_limit?: number | null;
  condo_c_deductible?: number | null;
  condo_c_limit?: number | null;
  edp_coverage?: boolean;
  edp_deductible?: number | null;
  edp_limit?: number | null;
  off_premises_laptops?: boolean;
  number_of_laptops?: number | null;
  laptop_value?: number | null;
  sign_floater?: boolean;
  sign_floater_deductible?: number | null;
  sign_floater_limit?: number | null;
  created_at?: string;
  updated_at?: string;
}

export interface CommercialPolicyCoverageV2 {
  id: number;
  policy_id: number | null;
  client_customer_code: string | null;
  status: "draft" | "confirmed";
  description_of_operations: string | null;
  construction_type: string | null;
  year_built: number | null;
  square_footage: number | null;
  number_of_employees: number | null;
  occupancy_type: string | null;
  sprinklered: boolean | null;
  // Flat admin-configurable field store — every FormComponent field across every
  // TemplateSection (standard tab or attached specialty tab) writes here, keyed
  // by its globally-unique field key. Mirrors CommercialApplication.form_data.
  coverage_data: Record<string, any>;
  application_type_id: number | null;
  attached_specialty_steps: Array<{ step_id: number; name: string }>;
  insurance_company_id: number | null;
  version: number;
  created_at: string;
  updated_at: string;
  locations?: CommercialCoverageLocationV2[];
}

export interface CommercialCoverageChangeLogV2 {
  id: number;
  coverage_id: number;
  effective_date: string;
  change_types: string[];
  change_summary: Array<{ section: string; field: string; before: string; after: string }>;
  notes?: string | null;
  requested_by?: string | null;
  change_document_id?: number | null;
  linked_policy_event_id?: number | null;
  created_at: string;
  before_state?: Record<string, any>;
  after_state?: Record<string, any>;
}

export interface CommercialCoverageSnapshotV2 {
  business_profile: Record<string, any>;
  locations: CommercialCoverageLocationV2[];
  attached_specialty_steps: Array<{ step_id: number; name: string }>;
  coverage_data: Record<string, any>;
}

export interface SpecialtyStepCatalogItem {
  id: number;
  code: string;
  name: string;
  description?: string | null;
  icon?: string | null;
}

export interface MissingCoveragePolicyRow {
  id: number;
  policy_number: string | null;
  client_customer_code: string | null;
  client_name: string | null;
  line_of_business: string | null;
  insurance_company: string | null;
  policy_status: string | null;
  term_type: string | null;
  start_date: string | null;
  expiry_date: string | null;
  premium: number | null;
}

export interface MissingCoveragePage {
  policies: MissingCoveragePolicyRow[];
  total: number;
  page: number;
  per_page: number;
}

// ─── Coverage CRUD ──────────────────────────────────────────────────────────

async function getCoverage(id: number): Promise<CommercialPolicyCoverageV2> {
  const { data } = await api.get(`/commercial-coverage-v2/${id}`);
  return data.data;
}

async function getCoverageByPolicy(
  policyId: number,
): Promise<CommercialPolicyCoverageV2 | null> {
  const { data } = await api.get(`/commercial-coverage-v2/by-policy/${policyId}`);
  return data.data;
}

async function createCoverage(
  payload: Partial<CommercialPolicyCoverageV2>,
): Promise<CommercialPolicyCoverageV2> {
  const { data } = await api.post("/commercial-coverage-v2/", payload);
  return data.data;
}

async function updateCoverage(
  id: number,
  payload: Partial<CommercialPolicyCoverageV2>,
): Promise<CommercialPolicyCoverageV2> {
  const { data } = await api.put(`/commercial-coverage-v2/${id}`, payload);
  return data.data;
}

// ─── Locations ──────────────────────────────────────────────────────────────

async function listLocations(coverageId: number): Promise<CommercialCoverageLocationV2[]> {
  const { data } = await api.get(`/commercial-coverage-v2/${coverageId}/locations`);
  return data.data;
}

async function addLocation(
  coverageId: number,
  payload: Partial<CommercialCoverageLocationV2>,
): Promise<CommercialCoverageLocationV2> {
  const { data } = await api.post(`/commercial-coverage-v2/${coverageId}/locations`, payload);
  return data.data;
}

async function updateLocation(
  coverageId: number,
  locationId: number,
  payload: Partial<CommercialCoverageLocationV2>,
): Promise<CommercialCoverageLocationV2> {
  const { data } = await api.put(
    `/commercial-coverage-v2/${coverageId}/locations/${locationId}`,
    payload,
  );
  return data.data;
}

async function deleteLocation(coverageId: number, locationId: number): Promise<void> {
  await api.delete(`/commercial-coverage-v2/${coverageId}/locations/${locationId}`);
}

// ─── Change workflow ────────────────────────────────────────────────────────

async function startChange(coverageId: number): Promise<CommercialCoverageSnapshotV2> {
  const { data } = await api.post(`/commercial-coverage-v2/${coverageId}/changes/start`);
  return data.data;
}

async function commitChange(
  coverageId: number,
  payload: {
    after_state: CommercialCoverageSnapshotV2;
    effective_date: string;
    notes?: string;
    requested_by?: string;
    generate_document?: boolean;
  },
): Promise<CommercialCoverageChangeLogV2> {
  const { data } = await api.post(`/commercial-coverage-v2/${coverageId}/changes/commit`, payload);
  return data.data;
}

async function listChanges(coverageId: number): Promise<CommercialCoverageChangeLogV2[]> {
  const { data } = await api.get(`/commercial-coverage-v2/${coverageId}/changes`);
  return data.data;
}

async function getChange(
  coverageId: number,
  logId: number,
): Promise<CommercialCoverageChangeLogV2> {
  const { data } = await api.get(`/commercial-coverage-v2/${coverageId}/changes/${logId}`);
  return data.data;
}

// ─── Specialty steps ────────────────────────────────────────────────────────

async function getSpecialtyCatalog(coverageId: number): Promise<SpecialtyStepCatalogItem[]> {
  const { data } = await api.get(`/commercial-coverage-v2/${coverageId}/specialty-catalog`);
  return data.data;
}

async function attachSpecialtyStep(
  coverageId: number,
  stepId: number,
): Promise<Array<{ step_id: number; name: string }>> {
  const { data } = await api.post(`/commercial-coverage-v2/${coverageId}/specialty/${stepId}`);
  return data.data.attached_specialty_steps;
}

async function detachSpecialtyStep(
  coverageId: number,
  stepId: number,
): Promise<Array<{ step_id: number; name: string }>> {
  const { data } = await api.delete(`/commercial-coverage-v2/${coverageId}/specialty/${stepId}`);
  return data.data.attached_specialty_steps;
}

// ─── Admin audit ────────────────────────────────────────────────────────────

async function getPoliciesMissingCoverage(params: {
  page?: number;
  per_page?: number;
}): Promise<MissingCoveragePage> {
  const { data } = await api.get("/commercial-coverage-v2/audit/missing-coverage", { params });
  return data.data;
}

export const commercialCoverageV2Api = {
  getCoverage,
  getCoverageByPolicy,
  createCoverage,
  updateCoverage,
  listLocations,
  addLocation,
  updateLocation,
  deleteLocation,
  startChange,
  commitChange,
  listChanges,
  getChange,
  getSpecialtyCatalog,
  attachSpecialtyStep,
  detachSpecialtyStep,
  getPoliciesMissingCoverage,
};
