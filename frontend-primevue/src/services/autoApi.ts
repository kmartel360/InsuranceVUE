import { api } from "@/services/api";

// ─── Types ────────────────────────────────────────────────────────────────────

export interface OpcfEndorsement {
  code: string;
  label: string;
  lienholder?: string;
}

export interface AutoVehicleCoverage {
  id?: number;
  coverage_code: string;
  limit_amount: number | null;
  deductible: number | null;
  is_waived: boolean;
  endorsements: OpcfEndorsement[];
  notes?: string | null;
}

export interface AutoVehicle {
  id?: number;
  vehicle_uuid?: string;
  year: number | null;
  make: string;
  model: string;
  trim?: string | null;
  vin?: string | null;
  plate?: string | null;
  use_code?: string | null;
  annual_km?: number | null;
  purchase_price?: number | null;
  lienholder_name?: string | null;
  lienholder_address?: string | null;
  lienholder_postal?: string | null;
  added_date?: string | null;
  removed_date?: string | null;
  // Applied Rating Services class/star rating
  class_rating?: string | null;
  liability_star?: string | null;
  collision_star?: string | null;
  quoted_premium?: number | null;
  coverages: AutoVehicleCoverage[];
}

export interface AutoDriver {
  id?: number;
  first_name: string;
  last_name: string;
  date_of_birth?: string | null;
  gender?: string | null;
  marital_status?: string | null;
  licence_number?: string | null;
  licence_province?: string | null;
  licence_class?: string | null;
  g1_date?: string | null;
  g2_date?: string | null;
  g_date?: string | null;
  drivers_training?: boolean;
  years_licensed?: number | null;
  role?: string | null;
  principal_vehicle_id?: number | null;
  added_date?: string | null;
}

export interface AutoPolicy {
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
  created_at: string;
  updated_at: string;
  vehicles?: AutoVehicle[];
  drivers?: AutoDriver[];
}

export interface AutoPolicyPayload {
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
}

export interface AutoChangeLog {
  id: number;
  auto_policy_id: number;
  effective_date: string;
  change_types: string[];
  change_summary: Array<{ section: string; field: string; before: string; after: string }>;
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
}

export const PREMIUM_TYPES = [
  { label: "Endorsement", value: "endorsement" },
  { label: "Renewal", value: "renewal" },
  { label: "New Business", value: "new_business" },
  { label: "Discount", value: "discount" },
  { label: "Surcharge", value: "surcharge" },
  { label: "Correction", value: "correction" },
] as const;

export type PremiumType = typeof PREMIUM_TYPES[number]["value"];

// ─── Accident Benefits sub-options ───────────────────────────────────────────

export interface AccidentBenefitsOptions {
  med_rehab_upgrade: "none" | "130k" | "1m";
  med_rehab_catastrophic: boolean;
  income_replacement: "none" | "400" | "600" | "800" | "1000";
  non_earner: "none" | "185";
  caregiver: "none" | "250_50";
  caregiver_condition: "catastrophic_only" | "impairment" | null;
  lost_education: "none" | "15k";
  visitors_expenses: boolean;
  housekeeping: "none" | "100";
  housekeeping_condition: "catastrophic_only" | "impairment" | null;
  personal_items: boolean;
  death_benefit: "none" | "20k_10k" | "50k_10k";
  funeral: "none" | "6000" | "8000";
  dependant_care: "none" | "150";
  indexation: boolean;
  opcf48: boolean;
}

export function defaultAccidentBenefits(): AccidentBenefitsOptions {
  return {
    med_rehab_upgrade: "none",
    med_rehab_catastrophic: false,
    income_replacement: "400",
    non_earner: "none",
    caregiver: "none",
    caregiver_condition: null,
    lost_education: "none",
    visitors_expenses: false,
    housekeeping: "none",
    housekeeping_condition: null,
    personal_items: false,
    death_benefit: "20k_10k",
    funeral: "6000",
    dependant_care: "none",
    indexation: false,
    opcf48: false,
  };
}

// ─── Coverage metadata (shared across components) ─────────────────────────────

export const COVERAGE_META: Array<{
  code: string;
  label: string;
  hasLimit: boolean;
  hasDeductible: boolean;
  mandatory: boolean;
}> = [
  { code: "tpl",               label: "Third Party Liability",                   hasLimit: true,  hasDeductible: false, mandatory: true  },
  { code: "accident_benefits", label: "Accident Benefits",                        hasLimit: false, hasDeductible: false, mandatory: true  },
  { code: "dcpd",              label: "Direct Compensation – Property Damage",    hasLimit: false, hasDeductible: false, mandatory: true  },
  { code: "uninsured",         label: "Uninsured Automobile",                     hasLimit: false, hasDeductible: false, mandatory: true  },
  { code: "collision",         label: "Collision",                                hasLimit: false, hasDeductible: true,  mandatory: false },
  { code: "comprehensive",     label: "Comprehensive",                            hasLimit: false, hasDeductible: true,  mandatory: false },
  { code: "all_perils",        label: "All Perils",                               hasLimit: false, hasDeductible: true,  mandatory: false },
  { code: "specified_perils",  label: "Specified Perils",                         hasLimit: false, hasDeductible: true,  mandatory: false },
  { code: "loss_of_use",       label: "Loss of Use (OPCF 20)",                   hasLimit: true,  hasDeductible: false, mandatory: false },
  { code: "opcf27",            label: "Liability for Non-Owned Autos (OPCF 27)", hasLimit: true,  hasDeductible: false, mandatory: false },
  { code: "opcf44",            label: "Family Protection (OPCF 44)",             hasLimit: true,  hasDeductible: false, mandatory: false },
];

export function defaultCoverages(): AutoVehicleCoverage[] {
  return COVERAGE_META.map((m) => ({
    coverage_code: m.code,
    limit_amount: m.code === "tpl" ? 2000000 : null,
    deductible: m.code === "collision" ? 500 : m.code === "comprehensive" ? 300 : null,
    is_waived: !m.mandatory && !["collision", "comprehensive"].includes(m.code),
    endorsements: [],
    notes: m.code === "accident_benefits" ? JSON.stringify(defaultAccidentBenefits()) : null,
  }));
}

export function newVehicle(): AutoVehicle {
  return {
    year: null,
    make: "",
    model: "",
    trim: null,
    vin: null,
    plate: null,
    use_code: "pleasure",
    annual_km: null,
    purchase_price: null,
    lienholder_name: null,
    lienholder_address: null,
    lienholder_postal: null,
    added_date: null,
    coverages: defaultCoverages(),
  };
}

export function newDriver(): AutoDriver {
  return {
    first_name: "",
    last_name: "",
    date_of_birth: null,
    gender: null,
    marital_status: null,
    licence_number: null,
    licence_province: "ON",
    licence_class: "G",
    g1_date: null,
    g2_date: null,
    g_date: null,
    drivers_training: false,
    years_licensed: null,
    role: "principal",
    principal_vehicle_id: null,
  };
}

// ─── API calls ────────────────────────────────────────────────────────────────

async function listPolicies(params?: {
  status?: string;
  search?: string;
  page?: number;
  per_page?: number;
  customer_code?: string;
}) {
  const { data } = await api.get("/auto-policy/", { params });
  return data as { data: AutoPolicy[]; total: number; page: number };
}

async function createPolicy(payload: AutoPolicyPayload): Promise<AutoPolicy> {
  const { data } = await api.post("/auto-policy/", payload);
  return data.data;
}

async function getPolicy(id: number): Promise<AutoPolicy> {
  const { data } = await api.get(`/auto-policy/${id}`);
  return data.data;
}

/** Find the AutoPolicy linked to a main Policy.id (via linked_policy_id). Returns null if none. */
async function getByPolicy(policyId: number): Promise<AutoPolicy | null> {
  const { data } = await api.get(`/auto-policy/by-policy/${policyId}`);
  return data.data ?? null;
}

async function updatePolicy(id: number, payload: Partial<AutoPolicyPayload>): Promise<AutoPolicy> {
  const { data } = await api.put(`/auto-policy/${id}`, payload);
  return data.data;
}

async function addVehicle(policyId: number, payload: Omit<AutoVehicle, "id" | "vehicle_uuid" | "removed_date">): Promise<AutoVehicle> {
  const { data } = await api.post(`/auto-policy/${policyId}/vehicles`, payload);
  return data.data;
}

async function replaceCoverages(policyId: number, vehicleId: number, coverages: AutoVehicleCoverage[]): Promise<AutoVehicle> {
  const { data } = await api.put(`/auto-policy/${policyId}/vehicles/${vehicleId}/coverages`, { coverages });
  return data.data;
}

async function addDriver(policyId: number, payload: Omit<AutoDriver, "id">): Promise<AutoDriver> {
  const { data } = await api.post(`/auto-policy/${policyId}/drivers`, payload);
  return data.data;
}

async function startChange(policyId: number) {
  const { data } = await api.post(`/auto-policy/${policyId}/changes/start`);
  return data.data as { vehicles: AutoVehicle[]; drivers: AutoDriver[] };
}

async function commitChange(
  policyId: number,
  payload: {
    after_state: { vehicles: AutoVehicle[]; drivers: AutoDriver[] };
    effective_date: string;
    notes?: string;
    requested_by?: string;
    generate_document?: boolean;
    premium_change?: number | null;
    premium_type?: string | null;
    premium_notes?: string | null;
  },
): Promise<AutoChangeLog> {
  const { data } = await api.post(`/auto-policy/${policyId}/changes/commit`, payload);
  return data.data;
}

async function listChanges(policyId: number): Promise<AutoChangeLog[]> {
  const { data } = await api.get(`/auto-policy/${policyId}/changes`);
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
): Promise<AutoChangeLog> {
  const { data } = await api.post(`/auto-policy/${policyId}/transactions`, payload);
  return data.data;
}

async function patchChangeFinancials(
  policyId: number,
  logId: number,
  payload: { premium_change?: number | null; premium_type?: string | null; premium_notes?: string | null; linked_policy_event_id?: number | null },
): Promise<AutoChangeLog> {
  const { data } = await api.patch(`/auto-policy/${policyId}/changes/${logId}/financials`, payload);
  return data.data;
}

/** Creates policy then sequentially adds all vehicles (with coverages) and drivers. */
async function createFull(
  policyPayload: AutoPolicyPayload,
  vehicles: AutoVehicle[],
  drivers: AutoDriver[],
): Promise<AutoPolicy> {
  const policy = await createPolicy(policyPayload);
  for (const v of vehicles) {
    await addVehicle(policy.id, v);
  }
  for (const d of drivers) {
    await addDriver(policy.id, d);
  }
  return getPolicy(policy.id);
}

// ─── Applied quote import ─────────────────────────────────────────────────────

export interface AppliedQuoteCoverage {
  coverage_code: string;
  limit_amount?: number | null;
  deductible?: number | null;
  is_waived: boolean;
  endorsements: unknown[];
  notes?: string | null;
}

export interface AppliedQuoteDriver {
  first_name: string;
  last_name: string;
  date_of_birth: string | null;
  gender: string | null;
  marital_status: string | null;
  licence_number: string | null;
  licence_province: string | null;
  licence_class: string | null;
  g_date: string | null;
  g2_date: string | null;
  g1_date: string | null;
  role: string;
}

export interface AppliedQuoteVehicle {
  year: number | null;
  make: string | null;
  model: string | null;
  trim: string | null;
  vin: string | null;
  use_code: string;
  annual_km: number | null;
  class_rating: string | null;
  liability_star: string | null;
  collision_star: string | null;
  vehicle_premium: number | null;
  coverages: AppliedQuoteCoverage[];
  driver_roles: Array<{ name: string; role: string }>;
}

export interface AppliedQuoteResult {
  insured_name: string | null;
  effective_date: string | null;
  carrier: string | null;
  vehicles: AppliedQuoteVehicle[];
  drivers: AppliedQuoteDriver[];
}

async function parseQuote(file: File): Promise<AppliedQuoteResult> {
  const form = new FormData();
  form.append("file", file);
  const { data } = await api.post("/auto-policy/parse-quote", form, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return data.data as AppliedQuoteResult;
}

export const autoApi = {
  listPolicies,
  createPolicy,
  getPolicy,
  getByPolicy,
  updatePolicy,
  addVehicle,
  replaceCoverages,
  addDriver,
  startChange,
  commitChange,
  listChanges,
  recordTransaction,
  patchChangeFinancials,
  createFull,
  parseQuote,
};
