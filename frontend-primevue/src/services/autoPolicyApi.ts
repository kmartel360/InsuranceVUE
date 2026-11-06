import { api } from "@/services/api";
import type { AddressEntry, EmailEntry, PhoneEntry } from "@/services/accountsApi";
import { validateDriverAssignments } from "./autoDriverAssignments";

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
  /** Editor-only distinction; rewrite adapters strip this from persisted coverage. */
  is_unrecorded?: boolean;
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
  km_one_way?: number | null;
  business_km?: number | null;
  ownership?: string | null; // owned | leased | financed
  is_commercial?: boolean;
  use_class?: number | null; // 35 | 36 | 44
  pleasure_pct?: number | null;
  business_pct?: number | null;
  normal_radius?: number | null;
  max_radius?: number | null;
  gvw?: number | null;
  purchase_price?: number | null;
  purchase_date?: string | null;
  purchase_condition?: string | null; // new | used
  km_at_purchase?: number | null;
  lienholder_name?: string | null;
  lienholder_address?: string | null;
  lienholder_city?: string | null;
  lienholder_province?: string | null;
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

export type AutoDriverRole = "principal" | "secondary" | "occasional" | "excluded";
export interface AutoDriverAssignment {
  vehicle_key: string;
  role: AutoDriverRole;
}
export interface AutoDriverSuspension {
  date?: string | null;
  description?: string | null;
  duration_months?: number | null;
  reinstate_date?: string | null;
}

export interface AutoDriver {
  vehicle_assignments?: AutoDriverAssignment[] | null;
  suspensions?: AutoDriverSuspension[];
  full_name?: string;
  removed_date?: string | null;
  id?: number;
  auto_policy_id?: number;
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
  /** Link to AccountMember.id — every driver must resolve to a Member (via MemberFinderDialog)
   * before it can be saved. Optional only in-memory while the row is still being created. */
  member_id?: number | null;
  // background
  occupation?: string | null;
  relationship?: string | null;
  retired?: boolean;
  continuously_insured_since?: string | null;
  current_company_since?: string | null;
  current_carrier?: string | null;
  convictions?: Array<{
    id?: string;
    date?: string | null;
    conviction_type?: string | null;
    speed_kmh?: number | null;
    severity?: string | null;
  }>;
  claims?: Array<{
    id?: string;
    date?: string | null;
    at_fault?: boolean | null;
    description?: string | null;
    source_charge?: "Yes" | "No" | null;
    vehicle_involved?: string | null;
    payments?: Record<string, number | null>;
  }>;
  lapses?: Array<{
    id?: string;
    date?: string | null;
    duration_months?: number | null;
    description?: string | null;
    reinstate_date?: string | null;
  }>;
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
  branch_id?: number | null;
  version?: number;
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
  /** Required for optimistic-locking conflict detection on updates — omit on create. */
  version?: number;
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
  /** Set only when document generation was attempted and failed — show a toast. */
  document_generation_error?: string | null;
}

export const PREMIUM_TYPES = [
  { label: "Endorsement", value: "endorsement" },
  { label: "Renewal", value: "renewal" },
  { label: "New Business", value: "new_business" },
  { label: "Discount", value: "discount" },
  { label: "Surcharge", value: "surcharge" },
  { label: "Correction", value: "correction" },
] as const;

export type PremiumType = (typeof PREMIUM_TYPES)[number]["value"];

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
  death_benefit: "none" | "20k_10k" | "50k_10k" | "25k_10k" | "50k_20k";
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

const ACCIDENT_BENEFIT_CONDITION_LABELS: Record<string, string> = {
  catastrophic_only: "Catastrophic Only",
  impairment: "All Impairment",
};

/** Human-readable list of every non-default Accident Benefits sub-option selected — empty array means standard benefits only (base $65,000 / $1,000,000 catastrophic, always included). */
export function formatAccidentBenefits(opts: AccidentBenefitsOptions): string[] {
  const lines: string[] = [];
  if (opts.med_rehab_upgrade === "130k")
    lines.push("Medical, Rehab & Attendant Care: $130,000 Non-Catastrophic");
  if (opts.med_rehab_upgrade === "1m")
    lines.push("Medical, Rehab & Attendant Care: $1,000,000 All-Injuries");
  if (opts.med_rehab_catastrophic) lines.push("Additional Catastrophic Impairment Upgrade");
  if (opts.income_replacement !== "none")
    lines.push(`Income Replacement: $${opts.income_replacement} / week`);
  if (opts.non_earner !== "none") lines.push(`Non-Earner Benefit: $${opts.non_earner} / week`);
  if (opts.caregiver !== "none") {
    const cond = opts.caregiver_condition
      ? ` — ${ACCIDENT_BENEFIT_CONDITION_LABELS[opts.caregiver_condition] ?? opts.caregiver_condition}`
      : "";
    lines.push(`Caregiver Benefit: $250 / week (+ $50 per dependant)${cond}`);
  }
  if (opts.lost_education !== "none") lines.push("Lost Education Expense: $15,000");
  if (opts.visitors_expenses) lines.push("Expense of Visitors");
  if (opts.housekeeping !== "none") {
    const cond = opts.housekeeping_condition
      ? ` — ${ACCIDENT_BENEFIT_CONDITION_LABELS[opts.housekeeping_condition] ?? opts.housekeeping_condition}`
      : "";
    lines.push(`Housekeeping & Home Maintenance: $100 / week${cond}`);
  }
  if (opts.personal_items) lines.push("Damage to Personal Items");
  if (opts.death_benefit === "20k_10k") lines.push("Death Benefit: $20,000 / $10,000");
  if (opts.death_benefit === "50k_10k") lines.push("Death Benefit: $50,000 / $10,000");
  if (opts.death_benefit === "25k_10k") lines.push("Death Benefit: $25,000 / $10,000");
  if (opts.death_benefit === "50k_20k") lines.push("Death Benefit: $50,000 / $20,000");
  if (opts.funeral === "6000") lines.push("Funeral Expense: $6,000");
  if (opts.funeral === "8000") lines.push("Funeral Expense: $8,000");
  if (opts.dependant_care !== "none")
    lines.push("Dependant Care: $75 first + $25 additional dependant (up to $150 / week)");
  if (opts.indexation) lines.push("Indexation Benefits");
  if (opts.opcf48) lines.push("OPCF 48 — Offset Tort Deductibles");
  return lines;
}

// ─── Coverage metadata (shared across components) ─────────────────────────────

export interface CoverageMeta {
  code: string;
  label: string;
  hasLimit: boolean;
  hasDeductible: boolean;
  mandatory: boolean;
  limitOptions?: number[];
  deductibleOptions?: number[];
  group?: string;
  endorsement?: boolean;
  autoRequiredWhen?: string; // ownership value that auto-enables (e.g. 'leased')
  monthsOptions?: number[]; // OPCF 43 months selector
}

const DEDUCTIBLE_OPTIONS = [0, 500, 1000, 2000, 2500, 5000];

export const COVERAGE_META: CoverageMeta[] = [
  {
    code: "tpl",
    label: "Third Party Liability",
    hasLimit: true,
    hasDeductible: false,
    mandatory: true,
    limitOptions: [1_000_000, 2_000_000, 5_000_000],
  },
  {
    code: "accident_benefits",
    label: "Accident Benefits",
    hasLimit: false,
    hasDeductible: false,
    mandatory: true,
  },
  {
    code: "dcpd",
    label: "Direct Compensation – Property Damage",
    hasLimit: false,
    hasDeductible: true,
    mandatory: true,
    deductibleOptions: DEDUCTIBLE_OPTIONS,
  },
  {
    code: "uninsured",
    label: "Uninsured Automobile",
    hasLimit: false,
    hasDeductible: false,
    mandatory: true,
  },
  // physical damage — all_perils is mutually exclusive with collision/comprehensive/specified
  {
    code: "all_perils",
    label: "All Perils",
    hasLimit: false,
    hasDeductible: true,
    mandatory: false,
    deductibleOptions: DEDUCTIBLE_OPTIONS,
  },
  {
    code: "collision",
    label: "Collision",
    hasLimit: false,
    hasDeductible: true,
    mandatory: false,
    deductibleOptions: DEDUCTIBLE_OPTIONS,
  },
  {
    code: "comprehensive",
    label: "Comprehensive",
    hasLimit: false,
    hasDeductible: true,
    mandatory: false,
    deductibleOptions: DEDUCTIBLE_OPTIONS,
  },
  {
    code: "specified_perils",
    label: "Specified Perils",
    hasLimit: false,
    hasDeductible: true,
    mandatory: false,
    deductibleOptions: DEDUCTIBLE_OPTIONS,
  },
  // endorsements
  {
    code: "loss_of_use",
    label: "Loss of Use (OPCF 20)",
    hasLimit: true,
    hasDeductible: false,
    mandatory: false,
    limitOptions: [1000, 1500, 2500, 3000, 5000],
    endorsement: true,
  },
  {
    code: "opcf27",
    label: "OPCF 27 – Non-Owned Auto Liability",
    hasLimit: true,
    hasDeductible: false,
    mandatory: false,
    limitOptions: [50_000, 75_000, 100_000],
    endorsement: true,
  },
  {
    code: "opcf_44",
    label: "OPCF 44 – Family Protection",
    hasLimit: false,
    hasDeductible: false,
    mandatory: false,
    endorsement: true,
  },
  {
    code: "opcf_5a",
    label: "OPCF 5A – Permission to Rent or Lease",
    hasLimit: false,
    hasDeductible: false,
    mandatory: false,
    endorsement: true,
    autoRequiredWhen: "leased",
  },
  {
    code: "opcf_23a",
    label: "OPCF 23A – Lienholder Protection",
    hasLimit: false,
    hasDeductible: false,
    mandatory: false,
    endorsement: true,
    autoRequiredWhen: "financed",
  },
  {
    code: "opcf_43",
    label: "OPCF 43 – Waiver of Depreciation",
    hasLimit: false,
    hasDeductible: false,
    mandatory: false,
    endorsement: true,
    monthsOptions: [24, 36, 48, 60],
  },
  {
    code: "opcf_28a",
    label: "OPCF 28A – Excluded Driver",
    hasLimit: false,
    hasDeductible: false,
    mandatory: false,
    endorsement: true,
  },
  {
    code: "conviction_protection",
    label: "Conviction Protection",
    hasLimit: false,
    hasDeductible: false,
    mandatory: false,
    endorsement: true,
  },
  {
    code: "accident_forgiveness",
    label: "Accident Forgiveness",
    hasLimit: false,
    hasDeductible: false,
    mandatory: false,
    endorsement: true,
  },
];

export function defaultCoverages(): AutoVehicleCoverage[] {
  return COVERAGE_META.map((m) => ({
    coverage_code: m.code,
    limit_amount:
      m.code === "tpl"
        ? 2_000_000
        : m.code === "loss_of_use"
          ? 1500
          : m.code === "opcf27"
            ? 100_000
            : null,
    deductible: m.code === "dcpd" ? 0 : m.deductibleOptions ? 500 : null,
    // Only mandatory coverages are pre-selected — every optional coverage (including
    // Collision/Comprehensive) starts waived until the agent explicitly turns it on.
    is_waived: !m.mandatory,
    endorsements: [],
    notes: m.code === "accident_benefits" ? JSON.stringify(defaultAccidentBenefits()) : null,
  }));
}

export function isCatalogueDcpdDecline(coverage: AutoVehicleCoverage): boolean {
  if (coverage.coverage_code !== "dcpd" || !coverage.is_waived || !coverage.notes) return false;
  try {
    const notes: unknown = JSON.parse(coverage.notes);
    return (
      !!notes &&
      typeof notes === "object" &&
      "catalogue_dcpd_selection" in notes &&
      notes.catalogue_dcpd_selection === "declined"
    );
  } catch {
    return false;
  }
}

/** Backfill required-but-unset coverage fields (e.g. legacy/imported data with
 * no DCPD deductible chosen yet, or a mandatory coverage incorrectly left waived
 * with no limit/deductible) so they always have a sane, editable default. Pass the
 * vehicle's ownership so ownership-driven endorsements (OPCF 5A for leased, OPCF 23A
 * for financed) get forced active too — covers legacy/migrated vehicles that predate
 * this rule and never had the endorsement flag set. */
export function normalizeCoverages(
  coverages: AutoVehicleCoverage[] | undefined | null,
  ownership?: string | null,
): AutoVehicleCoverage[] {
  const metaByCode = new Map(COVERAGE_META.map((m) => [m.code, m]));
  const base = coverages?.length ? coverages : defaultCoverages();
  return base.map((c) => {
    const meta = metaByCode.get(c.coverage_code);
    const isAutoRequired = !!meta?.autoRequiredWhen && meta.autoRequiredWhen === ownership;
    return {
      ...c,
      // Mandatory coverages (TPL, DCPD, Accident Benefits, Uninsured) can never
      // legally be declined, and ownership-required endorsements can't be declined
      // either — force both active regardless of stale/legacy data.
      is_waived: isCatalogueDcpdDecline(c)
        ? true
        : meta?.mandatory || isAutoRequired
          ? false
          : c.is_waived,
      limit_amount:
        c.coverage_code === "tpl" && c.limit_amount == null ? 1_000_000 : c.limit_amount,
      deductible: c.coverage_code === "dcpd" && c.deductible == null ? 0 : c.deductible,
    };
  });
}

export function newVehicle(): AutoVehicle {
  return {
    vehicle_uuid: crypto.randomUUID(),
    year: null,
    make: "",
    model: "",
    trim: null,
    vin: null,
    plate: null,
    use_code: "pleasure",
    annual_km: null,
    km_one_way: null,
    business_km: 0,
    ownership: "owned",
    is_commercial: false,
    use_class: null,
    pleasure_pct: null,
    business_pct: null,
    normal_radius: null,
    max_radius: null,
    gvw: null,
    purchase_price: null,
    purchase_date: null,
    purchase_condition: null,
    km_at_purchase: null,
    lienholder_name: null,
    lienholder_address: null,
    lienholder_city: null,
    lienholder_province: null,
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
    role: null,
    principal_vehicle_id: null,
    vehicle_assignments: [],
    suspensions: [],
    occupation: null,
    relationship: "Self",
    retired: false,
    continuously_insured_since: null,
    current_company_since: null,
    current_carrier: null,
    convictions: [],
    claims: [],
    lapses: [],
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

/** One-time, on-demand conversion of a legacy AutoCoverage-backed Policy into this module — idempotent. */
async function convertLegacy(policyId: number): Promise<AutoPolicy> {
  const { data } = await api.post(`/auto-policy/convert-legacy/${policyId}`);
  return data.data;
}

async function updatePolicy(id: number, payload: Partial<AutoPolicyPayload>): Promise<AutoPolicy> {
  const { data } = await api.put(`/auto-policy/${id}`, payload);
  return data.data;
}

async function addVehicle(
  policyId: number,
  payload: Omit<AutoVehicle, "id" | "vehicle_uuid" | "removed_date">,
): Promise<AutoVehicle> {
  const { data } = await api.post(`/auto-policy/${policyId}/vehicles`, {
    ...payload,
    coverages: recordedCoveragesForSave(payload.coverages),
  });
  return data.data;
}

async function replaceCoverages(
  policyId: number,
  vehicleId: number,
  coverages: AutoVehicleCoverage[],
): Promise<AutoVehicle> {
  const { data } = await api.put(`/auto-policy/${policyId}/vehicles/${vehicleId}/coverages`, {
    coverages: recordedCoveragesForSave(coverages),
  });
  return data.data;
}

async function addDriver(policyId: number, payload: Omit<AutoDriver, "id">): Promise<AutoDriver> {
  const { data } = await api.post(`/auto-policy/${policyId}/drivers`, payload);
  return data.data;
}

/** Most recent AutoDriver record linked to this member across all policies (or null).
 * If the member's existing driver rows disagree on identity fields, `data` is null
 * and `candidates` lists every row so the caller can prompt the user to pick one. */
async function getLatestDriverForMember(
  memberId: number,
  excludeId?: number,
): Promise<{ data: AutoDriver | null; candidates?: AutoDriver[] }> {
  const { data } = await api.get(`/auto-policy/members/${memberId}/latest-driver`, {
    params: excludeId ? { exclude_id: excludeId } : undefined,
  });
  return { data: data.data, candidates: data.candidates };
}

export interface DriverDriftEntry {
  auto_policy_id: number;
  driver_id: number;
  updated_at: string | null;
  diffs: Record<string, { this: unknown; other: unknown }>;
}

/** Other active AutoDriver rows for this member whose identity fields differ from `excludeId`'s current values. */
async function getDriverDriftForMember(
  memberId: number,
  excludeId?: number,
): Promise<DriverDriftEntry[]> {
  const { data } = await api.get(`/auto-policy/members/${memberId}/driver-drift`, {
    params: excludeId ? { exclude_id: excludeId } : undefined,
  });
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

async function getChange(policyId: number, logId: number): Promise<AutoChangeLog> {
  const { data } = await api.get(`/auto-policy/${policyId}/changes/${logId}`);
  return data.data;
}

/** Replace an unbound draft's structural change in place — used by "Continue Editing"
 * so re-saving an existing draft doesn't create a duplicate change log entry. */
async function updateChange(
  policyId: number,
  logId: number,
  payload: {
    after_state: { vehicles: AutoVehicle[]; drivers: AutoDriver[] };
    effective_date: string;
    notes?: string;
    requested_by?: string;
    generate_document?: boolean;
  },
): Promise<AutoChangeLog> {
  const { data } = await api.put(`/auto-policy/${policyId}/changes/${logId}`, payload);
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
  payload: {
    premium_change?: number | null;
    premium_type?: string | null;
    premium_notes?: string | null;
    linked_policy_event_id?: number | null;
  },
): Promise<AutoChangeLog> {
  const { data } = await api.patch(`/auto-policy/${policyId}/changes/${logId}/financials`, payload);
  return data.data;
}

async function deleteChange(policyId: number, logId: number): Promise<void> {
  await api.delete(`/auto-policy/${policyId}/changes/${logId}`);
}

export interface BindQuotePayload {
  version: number;
  insurance_company_id?: number | null | undefined;
  line_of_business_id?: number | null | undefined;
  commission_agreement_id?: number | null | undefined;
  premium?: number | null | undefined;
  start_date?: string | undefined;
  expiry_date?: string | undefined;
  transaction_date?: string | undefined;
  statement_month?: string | undefined;
  notes?: string | undefined;
  named_insured_ids?: number[] | undefined;
}

async function bindQuote(policyId: number, payload: BindQuotePayload): Promise<AutoPolicy> {
  const { data } = await api.post(`/auto-policy/${policyId}/bind`, payload);
  return data.data;
}

async function updateAssets(
  policyId: number,
  vehicles: AutoVehicle[],
  drivers: AutoDriver[],
): Promise<AutoPolicy> {
  validateDriverAssignments(vehicles, drivers);
  const { data } = await api.put(`/auto-policy/${policyId}/assets`, {
    vehicles: vehicles.map((vehicle) => ({
      ...vehicle,
      coverages: recordedCoveragesForSave(vehicle.coverages),
    })),
    drivers,
  });
  return data.data;
}

function recordedCoveragesForSave(rows: AutoVehicleCoverage[]): AutoVehicleCoverage[] {
  return rows
    .filter((row) => !row.is_unrecorded)
    .map(({ is_unrecorded: _editorOnly, ...row }) => row);
}

async function regenerateLetter(
  policyId: number,
  logId: number,
): Promise<{ change_document_id: number }> {
  const { data } = await api.post(
    `/auto-policy/${policyId}/changes/${logId}/regenerate-letter`,
    {},
  );
  return data;
}

/** Creates policy then sequentially adds all vehicles (with coverages) and drivers. */
async function createFull(
  policyPayload: AutoPolicyPayload,
  vehicles: AutoVehicle[],
  drivers: AutoDriver[],
): Promise<AutoPolicy> {
  validateDriverAssignments(vehicles, drivers);
  const savedDrivers = drivers.map((driver) => ({
    ...driver,
    vehicle_assignments: driver.vehicle_assignments?.map((entry) => ({ ...entry })) ?? null,
  }));
  const policy = await createPolicy(policyPayload);
  for (const v of vehicles) {
    const saved = await addVehicle(policy.id, v);
    const key = v.vehicle_uuid;
    if (!saved.vehicle_uuid)
      throw new Error("The saved vehicle has no stable reference; drivers were not saved.");
    const savedKey = saved.vehicle_uuid;
    for (const driver of savedDrivers) {
      driver.vehicle_assignments =
        driver.vehicle_assignments?.map((entry) =>
          entry.vehicle_key === key ? { ...entry, vehicle_key: savedKey } : entry,
        ) ?? null;
    }
  }
  for (const d of savedDrivers) {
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
  is_unrecorded?: boolean;
  endorsements: unknown[];
  notes?: string | null;
}

export interface AppliedQuoteDriver extends Pick<
  AutoDriver,
  | "occupation"
  | "retired"
  | "relationship"
  | "drivers_training"
  | "continuously_insured_since"
  | "current_company_since"
  | "current_carrier"
  | "claims"
  | "convictions"
  | "lapses"
> {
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
  role: string | null;
  suspensions?: AutoDriverSuspension[];
}

export interface AppliedQuoteVehicle {
  year: number | null;
  make: string | null;
  model: string | null;
  trim: string | null;
  vin: string | null;
  use_code: string | null;
  annual_km: number | null;
  class_rating: string | null;
  liability_star: string | null;
  collision_star: string | null;
  vehicle_premium: number | null;
  coverages: AppliedQuoteCoverage[];
  driver_roles: Array<{ name: string; role: string }>;
  km_one_way?: number | null;
  business_km?: number | null;
  ownership?: string | null;
  purchase_date?: string | null;
  purchase_condition?: string | null;
  km_at_purchase?: number | null;
  packages?: string[];
  source?: "carrier_detail" | "entered";
  source_vehicle_number?: number;
}

export interface AppliedQuoteResult {
  schema_version?: 2;
  catalogue_version?: string | null;
  insured_name: string | null;
  effective_date: string | null;
  carrier: string | null;
  vehicles: AppliedQuoteVehicle[];
  drivers: AppliedQuoteDriver[];
  premium?: number | null;
  expiry_date?: string | null;
  warnings?: string[];
  applicant_contact?: {
    phones: PhoneEntry[];
    emails: EmailEntry[];
    addresses: AddressEntry[];
  };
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
  convertLegacy,
  updatePolicy,
  addVehicle,
  replaceCoverages,
  addDriver,
  getLatestDriverForMember,
  getDriverDriftForMember,
  startChange,
  commitChange,
  listChanges,
  getChange,
  updateChange,
  recordTransaction,
  patchChangeFinancials,
  deleteChange,
  bindQuote,
  updateAssets,
  createFull,
  parseQuote,
  regenerateLetter,
};
