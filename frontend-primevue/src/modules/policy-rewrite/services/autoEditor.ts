import type { AutoEndorsementPackage } from "./autoEndorsementPackages";
export type { AutoEndorsementPackage };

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
  quoted_premium?: number | null;
  quoted_premium_breakdown?: Record<string, number | null> | null;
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
  endorsement_packages?: AutoEndorsementPackage[];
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
  {
    code: "opcf_19",
    label: "OPCF 19 – Limiting the Amount Paid for Loss or Damage",
    hasLimit: true,
    hasDeductible: false,
    mandatory: false,
    endorsement: true,
  },
  {
    code: "opcf_19a",
    label: "OPCF 19A – Valued Automobile(s)",
    hasLimit: true,
    hasDeductible: false,
    mandatory: false,
    endorsement: true,
  },
  {
    code: "opcf_21a",
    label: "OPCF 21A – Monthly Reporting Basis Fleet",
    hasLimit: false,
    hasDeductible: false,
    mandatory: false,
    endorsement: true,
  },
  {
    code: "opcf_21b",
    label: "OPCF 21B – Blanket Basis Fleet",
    hasLimit: false,
    hasDeductible: false,
    mandatory: false,
    endorsement: true,
  },
  {
    code: "opcf_23b",
    label: "OPCF 23B – Standard Mortgage Endorsement (Commercial)",
    hasLimit: false,
    hasDeductible: false,
    mandatory: false,
    endorsement: true,
  },
  {
    code: "opcf_25a",
    label: "OPCF 25A – Alteration",
    hasLimit: false,
    hasDeductible: false,
    mandatory: false,
    endorsement: true,
  },
  {
    code: "opcf_27b",
    label: "OPCF 27B – Business Operations (Non-Owned Auto)",
    hasLimit: true,
    hasDeductible: false,
    mandatory: false,
    limitOptions: [50_000, 75_000, 100_000, 250_000],
    endorsement: true,
  },
  {
    code: "opcf_30",
    label: "OPCF 30 – Removing Coverage for Attached Machinery",
    hasLimit: false,
    hasDeductible: false,
    mandatory: false,
    endorsement: true,
  },
  {
    code: "opcf_40",
    label: "OPCF 40 – Fire & Theft Deductible",
    hasLimit: false,
    hasDeductible: true,
    mandatory: false,
    deductibleOptions: DEDUCTIBLE_OPTIONS,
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
    endorsement_packages: [],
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

export interface AppliedQuoteCoverage {
  coverage_code: string;
  limit_amount?: number | null;
  deductible?: number | null;
  quoted_premium?: number | null;
  quoted_premium_breakdown?: Record<string, number | null> | null;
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
  endorsement_packages?: AutoEndorsementPackage[];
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

export type AutoQuoteImportMode = "append" | "replace";
import type { AddressEntry, EmailEntry, PhoneEntry } from "@/services/accountsApi";
