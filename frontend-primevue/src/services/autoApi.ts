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
  broker_name?: string | null;
  broker_branch?: string | null;
  start_date: string;
  expiry_date?: string | null;
  premium?: number | null;
  policy_status?: string;
  notes?: string | null;
}

export interface AutoChangeLog {
  id: number;
  auto_policy_id: number;
  effective_date: string;
  change_types: string[];
  change_summary: Array<{ section: string; field: string; before: string; after: string }>;
  notes?: string | null;
  requested_by?: string | null;
  change_document_id?: number | null;
  created_at: string;
  before_state?: object;
  after_state?: object;
}

// ─── Coverage metadata (shared across components) ────────────────────────────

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
  { code: "loss_of_use",       label: "Loss of Use",                              hasLimit: true,  hasDeductible: false, mandatory: false },
  { code: "opcf27",            label: "Liability for Non-Owned Autos (OPCF 27)", hasLimit: true,  hasDeductible: false, mandatory: false },
];

export function defaultCoverages(): AutoVehicleCoverage[] {
  return COVERAGE_META.map((m) => ({
    coverage_code: m.code,
    limit_amount: m.code === "tpl" ? 2000000 : null,
    deductible: m.code === "collision" ? 500 : m.code === "comprehensive" ? 300 : null,
    is_waived: !m.mandatory && !["collision", "comprehensive"].includes(m.code),
    endorsements: [],
    notes: null,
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
  },
): Promise<AutoChangeLog> {
  const { data } = await api.post(`/auto-policy/${policyId}/changes/commit`, payload);
  return data.data;
}

async function listChanges(policyId: number): Promise<AutoChangeLog[]> {
  const { data } = await api.get(`/auto-policy/${policyId}/changes`);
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

export const autoApi = {
  listPolicies,
  createPolicy,
  getPolicy,
  updatePolicy,
  addVehicle,
  replaceCoverages,
  addDriver,
  startChange,
  commitChange,
  listChanges,
  createFull,
};
