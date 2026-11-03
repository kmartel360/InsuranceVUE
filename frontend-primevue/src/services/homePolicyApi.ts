import { api } from "@/services/api";

export interface HomePolicyEndorsement {
  code: string;
  label: string;
  limit?: number | null;
  deductible?: number | null;
}

export interface HomePolicyDetail {
  id?: number;
  home_policy_id: number;
  policy_type: "homeowner" | "condo" | "tenant" | "";
  risk_address?: string | null;
  risk_city?: string | null;
  risk_province?: string | null;
  risk_postal_code?: string | null;
  year_built?: number | null;
  construction_type?: string | null;
  roof_type?: string | null;
  roof_year?: number | null;
  square_footage?: number | null;
  num_stories?: number | null;
  occupancy_type?: string | null;
  dwelling_limit?: number | null;
  detached_structures?: number | null;
  improvements_limit?: number | null;
  loss_assessment?: number | null;
  unit_owners_protection?: boolean | null;
  contents_limit?: number | null;
  contents_deductible?: number | null;
  liability_limit?: number | null;
  additional_living?: number | null;
  all_risk_contents?: boolean;
  all_peril_deductible?: number | null;
  mortgagee_name?: string | null;
  mortgagee_address?: string | null;
  endorsements?: HomePolicyEndorsement[];
  created_at?: string | null;
  updated_at?: string | null;
}

export interface HomePolicy {
  id: number;
  policy_number: string;
  insured_name: string;
  insurer_name?: string | null;
  insurance_company_id?: number | null;
  broker_name?: string | null;
  broker_branch?: string | null;
  start_date: string;
  expiry_date?: string | null;
  premium?: number | null;
  policy_status: string;
  notes?: string | null;
  linked_policy_id?: number | null;
  client_customer_code?: string | null;
  branch_id?: number | null;
  version?: number;
  created_at: string;
  updated_at: string;
  detail?: HomePolicyDetail | null;
}

export interface HomePolicyPayload {
  policy_number: string;
  insured_name: string;
  insurer_name?: string | null;
  insurance_company_id?: number | null;
  broker_name?: string | null;
  broker_branch?: string | null;
  start_date: string;
  expiry_date?: string | null;
  premium?: number | null;
  policy_status?: string;
  notes?: string | null;
  client_customer_code?: string | null;
  /** Required for optimistic-locking conflict detection on updates — omit on create. */
  version?: number;
}

export function newHomePolicyDetail(): Partial<HomePolicyDetail> {
  return {
    policy_type: "",
    all_risk_contents: false,
    endorsements: [],
  };
}

export const POLICY_TYPES = [
  { label: "Homeowner", value: "homeowner" },
  { label: "Condo", value: "condo" },
  { label: "Tenant", value: "tenant" },
];

export const CONSTRUCTION_TYPES = [
  { label: "Frame", value: "frame" },
  { label: "Brick", value: "brick" },
  { label: "Concrete", value: "concrete" },
  { label: "Stone", value: "stone" },
  { label: "Stucco", value: "stucco" },
];

export const ROOF_TYPES = [
  { label: "Asphalt Shingle", value: "asphalt_shingle" },
  { label: "Metal", value: "metal" },
  { label: "Flat / EPDM", value: "flat" },
  { label: "Clay Tile", value: "clay_tile" },
  { label: "Cedar Shake", value: "cedar_shake" },
];

export const OCCUPANCY_TYPES = [
  { label: "Owner Occupied", value: "owner_occupied" },
  { label: "Tenant Occupied", value: "tenant_occupied" },
  { label: "Seasonal / Vacant", value: "seasonal" },
];

export const DEDUCTIBLE_OPTIONS = [
  { label: "$500", value: 500 },
  { label: "$1,000", value: 1_000 },
  { label: "$1,500", value: 1_500 },
  { label: "$2,000", value: 2_000 },
  { label: "$2,500", value: 2_500 },
  { label: "$5,000", value: 5_000 },
];

export const COMMON_ENDORSEMENTS: {
  code: string;
  label: string;
  limitOptions?: number[];
  noLimitDeductible?: boolean;
}[] = [
  { code: "SEWER_BU", label: "Sewer Backup" },
  { code: "OVERLAND", label: "Overland Water" },
  { code: "GROUND_WATER", label: "Ground Water" },
  { code: "ABOVE_GROUND", label: "Above Ground Water Damage" },
  { code: "SERVICE_LINE", label: "Service Line Coverage", limitOptions: [10_000, 15_000, 20_000] },
  { code: "CLAIMS_FORGIVE", label: "Claims Forgiveness", noLimitDeductible: true },
];

export interface BindQuotePayload {
  version: number;
  insurance_company_id?: number | null | undefined;
  line_of_business_id?: number | null | undefined;
  commission_agreement_id?: number | null | undefined;
  billing_type?: string | undefined;
  premium?: number | null | undefined;
  start_date?: string | undefined;
  expiry_date?: string | undefined;
  transaction_date?: string | undefined;
  statement_month?: string | undefined;
  named_insured_ids?: number[] | undefined;
  notes?: string | undefined;
}

export interface HomePolicyChangeLog {
  id: number;
  home_policy_id: number;
  effective_date: string;
  change_summary: Array<{ field: string; before: string; after: string }>;
  notes?: string | null;
  requested_by?: string | null;
  premium_change?: number | null;
  premium_type?: string | null;
  premium_notes?: string | null;
  change_document_id?: number | null;
  linked_policy_event_id?: number | null;
  created_at: string;
  before_state?: object;
  after_state?: object;
  /** Set only when document generation was attempted and failed — show a toast. */
  document_generation_error?: string | null;
}

export interface CommitHomeChangePayload {
  after_state: Partial<HomePolicyDetail>;
  effective_date: string;
  notes?: string | undefined;
  requested_by?: string | undefined;
  generate_document?: boolean;
  premium_change?: number | null | undefined;
  premium_type?: string | null | undefined;
  premium_notes?: string | null | undefined;
}

export interface BindHomePolicyChangePayload {
  change: CommitHomeChangePayload;
  policy_action: {
    action: "policy_change";
    version: number;
    start_date: string;
    premium: number | null;
    statement_month: string;
    commission_rate?: number | null;
    notes?: string | null;
  };
}

async function listPolicies(params?: {
  status?: string;
  search?: string;
  page?: number;
  per_page?: number;
  customer_code?: string;
}) {
  const { data } = await api.get("/home-policy/", { params });
  return data as { data: HomePolicy[]; total: number; page: number };
}

async function createPolicy(payload: HomePolicyPayload): Promise<HomePolicy> {
  const { data } = await api.post("/home-policy/", payload);
  return data.data;
}

async function getPolicy(id: number): Promise<HomePolicy> {
  const { data } = await api.get(`/home-policy/${id}`);
  return data.data;
}

/** Find the HomePolicy linked to a main Policy.id (via linked_policy_id). Returns null if none. */
async function getByPolicy(policyId: number): Promise<HomePolicy | null> {
  const { data } = await api.get(`/home-policy/by-policy/${policyId}`);
  return data.data ?? null;
}

/** One-time, on-demand conversion of a legacy Policy into this module — idempotent. */
async function convertLegacy(policyId: number): Promise<HomePolicy> {
  const { data } = await api.post(`/home-policy/convert-legacy/${policyId}`);
  return data.data;
}

async function updatePolicy(id: number, payload: Partial<HomePolicyPayload>): Promise<HomePolicy> {
  const { data } = await api.put(`/home-policy/${id}`, payload);
  return data.data;
}

async function updateDetail(
  id: number,
  payload: Partial<HomePolicyDetail>,
): Promise<HomePolicyDetail> {
  const { data } = await api.put(`/home-policy/${id}/detail`, payload);
  return data.data;
}

async function startChange(policyId: number): Promise<HomePolicyDetail> {
  const { data } = await api.post(`/home-policy/${policyId}/changes/start`);
  return data.data;
}

async function commitChange(
  policyId: number,
  payload: CommitHomeChangePayload,
): Promise<HomePolicyChangeLog> {
  const { data } = await api.post(`/home-policy/${policyId}/changes/commit`, payload);
  return data.data;
}

async function bindChange(
  policyId: number,
  payload: BindHomePolicyChangePayload,
): Promise<HomePolicyChangeLog> {
  const { data } = await api.post(`/home-policy/${policyId}/changes/bind`, payload);
  return data.data;
}

async function listChanges(policyId: number): Promise<HomePolicyChangeLog[]> {
  const { data } = await api.get(`/home-policy/${policyId}/changes`);
  return data.data;
}

async function getChange(policyId: number, logId: number): Promise<HomePolicyChangeLog> {
  const { data } = await api.get(`/home-policy/${policyId}/changes/${logId}`);
  return data.data;
}

async function recordTransaction(
  policyId: number,
  payload: {
    effective_date: string;
    premium_change: number;
    premium_type?: string;
    premium_notes?: string;
    notes?: string;
    requested_by?: string;
  },
): Promise<HomePolicyChangeLog> {
  const { data } = await api.post(`/home-policy/${policyId}/transactions`, payload);
  return data.data;
}

async function patchChangeFinancials(
  policyId: number,
  logId: number,
  payload: {
    premium_change?: number | null;
    premium_type?: string | null;
    premium_notes?: string | null;
    linked_policy_event_id?: number | null;
  },
): Promise<HomePolicyChangeLog> {
  const { data } = await api.patch(
    `/home-policy/${policyId}/changes/${logId}/financials`,
    payload,
  );
  return data.data;
}

async function deleteChange(policyId: number, logId: number): Promise<void> {
  await api.delete(`/home-policy/${policyId}/changes/${logId}`);
}

async function bindQuote(policyId: number, payload: BindQuotePayload): Promise<HomePolicy> {
  const { data } = await api.post(`/home-policy/${policyId}/bind`, payload);
  return data.data;
}

async function regenerateLetter(
  policyId: number,
  logId: number,
): Promise<{ change_document_id: number }> {
  const { data } = await api.post(
    `/home-policy/${policyId}/changes/${logId}/regenerate-letter`,
    {},
  );
  return data;
}

/** Creates the policy shell then saves its coverage detail. */
async function createFull(
  policyPayload: HomePolicyPayload,
  detail: Partial<HomePolicyDetail>,
): Promise<HomePolicy> {
  const created = await createPolicy(policyPayload);
  await updateDetail(created.id, detail);
  return getPolicy(created.id);
}

export const homeApi = {
  listPolicies,
  createPolicy,
  getPolicy,
  getByPolicy,
  convertLegacy,
  updatePolicy,
  updateDetail,
  startChange,
  commitChange,
  bindChange,
  listChanges,
  getChange,
  recordTransaction,
  patchChangeFinancials,
  deleteChange,
  bindQuote,
  regenerateLetter,
  createFull,
};
