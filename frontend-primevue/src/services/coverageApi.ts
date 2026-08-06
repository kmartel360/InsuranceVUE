import { api } from "./api";

// ─── Auto Coverage Types ──────────────────────────────────────────────────────

/** Ontario-specific vehicle record — stored as JSON array in AutoCoverage.vehicles */
export interface OntarioVehicle {
  id: string;
  // Auto Details
  year: number | null;
  make: string;
  model: string;
  vin: string;
  // Purchase Details
  purchase_date: string | null;
  purchase_condition: "new" | "used" | "demo" | null;
  km_at_purchase: number | null;
  // Ownership
  ownership: "owned" | "leased" | "financed" | null;
  lienholder_id: number | null;
  lienholder_name: string | null;
  lienholder_address1: string | null;
  lienholder_address2: string | null;
  lienholder_city: string | null;
  lienholder_province: string | null;
  lienholder_postal_code: string | null;
  // Coverages (null = not set, 'none' = declined)
  liability_limit: number | null; // 1M|2M|3M|4M|5M
  dcpd_deductible: number | "none" | null; // 0|500|1000|none
  collision_all_perils_type: "none" | "collision" | "all_perils" | null;
  collision_all_perils_deductible: number | null; // 500-5000
  comp_specified_type: "none" | "comprehensive" | "specified_perils" | null;
  comp_specified_deductible: number | null; // 500-5000
  // Endorsements
  opcf_5a: boolean;
  opcf_20: boolean;
  opcf_20_limit: number | null; // 1000+ in 500 steps
  opcf_23a: boolean;
  opcf_43: boolean;
  opcf_43_months: number | null; // 24|36|48|60
  opcf_44: boolean;
  accident_waiver: boolean;
  minor_conviction_protection: boolean;
  // Accident Benefits (SABS, O.Reg 34/10 as amended by O.Reg 383/24, effective Jul 1 2026)
  accident_benefits: OntarioAccidentBenefits;
}

/**
 * Statutory Accident Benefits Schedule optional-benefit selections.
 * As of Jul 1 2026 only Medical/Rehab/Attendant Care (standard $65,000) remains
 * mandatory — every field below is an optional benefit the insured may purchase.
 */
export interface OntarioAccidentBenefits {
  // Medical, Rehabilitation & Attendant Care top-up (s.28(1) paras 3-4)
  medical_rehab_optional_tier: "none" | "130k" | "1m_2m" | null;
  catastrophic_impairment_benefit: boolean; // +$1,000,000, s.28(1) para 5
  // Income Replacement, Non-Earner & Caregiver (Part II)
  income_replacement_benefit: boolean;
  income_replacement_weekly_amount: number | null;
  non_earner_benefit: boolean;
  non_earner_benefit_weekly_amount: number | null;
  caregiver_benefit: boolean;
  caregiver_benefit_weekly_amount: number | null;
  dependant_care_benefit: boolean;
  dependant_care_benefit_weekly_amount: number | null;
  // Death & Funeral (Part V)
  death_benefit: boolean;
  death_benefit_amount: number | null;
  funeral_benefit: boolean;
  funeral_benefit_amount: number | null;
  // Other Expenses (Part IV)
  lost_educational_expenses_benefit: boolean;
  lost_educational_expenses_amount: number | null;
  visitor_expenses_benefit: boolean;
  housekeeping_home_maintenance_benefit: boolean;
  housekeeping_home_maintenance_weekly_amount: number | null;
  damage_to_clothing_benefit: boolean;
  // Indexation (Part VI)
  indexation_benefit: boolean;
}

/** Ontario-specific driver record — stored as JSON array in AutoCoverage.drivers */
export interface OntarioDriverClaim {
  id: string;
  date: string;
  at_fault: boolean;
  description: string;
}

export interface OntarioDriverConviction {
  id: string;
  date: string;
  conviction_type: string;
  severity: "MINOR" | "MAJOR" | "CRIMINAL" | null;
}

/**
 * A driver on this policy — a flattened view merging:
 *   PolicyDriver       (policy linkage: role, principal_vehicle_id)
 *   AccountMember      (identity: name, DOB, relationship)
 *   MemberAutoProfile  (driving record: license, G-dates, claims, convictions)
 *
 * GET /policies/:id/auto-coverage returns this merged shape.
 * POST /policies/:id/auto-coverage accepts the same shape.
 */
export interface OntarioDriver {
  /** "pd-{policy_driver_id}" for existing rows; temp uuid for new unsaved drivers */
  id: string;
  /** PolicyDriver.id — null for drivers not yet saved */
  policy_driver_id: number | null;
  /** AccountMember.id — null until confirm-members is called */
  member_id: number | null;
  /** 'principal' | 'occasional' | 'excluded' */
  role: "principal" | "occasional" | "excluded";
  /** Soft ref to OntarioVehicle.id they primarily drive */
  principal_vehicle_id: string | null;
  // ── From AccountMember ────────────────────────────────────────────────
  first_name: string;
  last_name: string;
  date_of_birth: string | null;
  relationship: string | null;
  // ── From MemberAutoProfile ────────────────────────────────────────────
  license_number: string | null;
  license_province: string | null;
  license_class: string | null;
  g1_date: string | null;
  g2_date: string | null;
  g_date: string | null;
  drivers_training: boolean;
  drivers_training_date: string | null;
  gender: string | null;
  marital_status: string | null;
  occupation: string | null;
  retired: boolean;
  continuously_insured_since: string | null;
  current_carrier: string | null;
  current_company_since: string | null;
  claims: OntarioDriverClaim[];
  convictions: OntarioDriverConviction[];
}

// Legacy types (kept for backward compatibility reference)
export interface ClaimsHistory {
  date?: string;
  description?: string;
  at_fault?: boolean;
  amount?: number;
}

export interface Driver {
  id?: string;
  name: string;
  date_of_birth?: string;
  license_number?: string;
  license_class?: string;
  years_licensed?: number;
  is_principal?: boolean;
  relationship?: string;
  gender?: string;
  marital_status?: string;
  occupation?: string;
  claims_history?: ClaimsHistory[];
  notes?: string;
}

export interface VehicleLiability {
  limit?: number;
  premium?: number;
}

export interface AccidentBenefits {
  type?: "standard" | "enhanced";
  medical_limit?: number;
  income_replacement?: boolean;
  premium?: number;
}

export interface DCPD {
  included?: boolean;
  deductible?: number;
  premium?: number;
}

export interface OptionalCoverage {
  included?: boolean;
  limit?: number;
  premium?: number;
}

export interface VehicleCoverage {
  code?: string;
  name: string;
  included?: boolean;
  limit?: number;
  deductible?: number;
  premium?: number;
}

export interface Endorsement {
  id?: string;
  code?: string;
  name: string;
  included?: boolean;
  limit?: number;
  premium?: number;
}

export interface Vehicle {
  id?: string;
  vin?: string;
  year?: number;
  make?: string;
  model?: string;
  trim?: string;
  vehicle_type?: string;
  usage?: string;
  annual_kilometers?: number;
  ownership?: string;
  current_value?: number;
  primary_driver_id?: string;
  occasional_driver_ids?: string[];
  liability?: VehicleLiability;
  accident_benefits?: AccidentBenefits;
  dcpd?: DCPD;
  uninsured_auto?: OptionalCoverage;
  family_protection?: OptionalCoverage;
  physical_damage_coverages?: VehicleCoverage[];
  endorsements?: Endorsement[];
}

export interface AutoCoverage {
  policy_id?: number;
  drivers: OntarioDriver[];
  vehicles: OntarioVehicle[];
}

// ─── Commercial Coverage Types ────────────────────────────────────────────────
// Field names match exactly what the backend stores in JSON columns.

export interface LiabilityData {
  general_aggregate?: string;
  each_occurrence?: string;
  products_and_completed_operations_aggregate?: string;
  personal_and_advertising_injury_liability?: string;
  medical_payments?: string;
  tenants_legal_liability?: string;
  non_owned_automobiles?: string;
  hired_automobiles?: string;
  pollution_liability?: string;
}

export interface AdditionalCoveragesDeductibles {
  each_occurrence_deductible?: string;
  products_and_completed_operations_aggregate_deductible?: string;
  personal_and_advertising_injury_liability_deductible?: string;
  tenants_legal_liability_deductible?: string;
  non_owned_automobiles_deductible?: string;
  hired_automobiles_deductible?: string;
  pollution_liability_deductible?: string;
}

export interface AdditionalCoveragesCheckboxes {
  chk_products_and_completed_operations_aggregate?: boolean;
  chk_personal_and_advertising_injury_liability?: boolean;
  chk_medical_payments?: boolean;
  chk_tenants_legal_liability?: boolean;
  chk_non_owned_automobiles?: boolean;
  chk_hired_automobiles?: boolean;
  chk_claims_made?: boolean;
  chk_occurrence?: boolean;
  chk_productions_and_completed_operations?: boolean;
  chk_employers_liability?: boolean;
  chk_cross_liability?: boolean;
  chk_waiver_of_subrogation?: boolean;
  chk_excess_liability?: boolean;
  chk_pollution_liability?: boolean;
}

export interface ExcessLiability {
  amount?: string;
  policy_number?: string;
  insurance_company?: string;
  start_date?: string;
  end_date?: string;
}

export interface AdditionalCoverages {
  deductibles: AdditionalCoveragesDeductibles;
  checkboxes: AdditionalCoveragesCheckboxes;
  checkbox_only_fields: Record<string, string>;
  excess_liability?: ExcessLiability;
}

export interface AutomobileLiabilityData {
  chk_described_automobiles?: boolean;
  chk_all_owned_automobiles?: boolean;
  chk_leased_automobiles?: boolean;
  insurance_company?: string;
  policy_number?: string;
  effective_date?: string;
  expiry_date?: string;
  bi_pd_deductible?: string;
  bi_pd_limit?: string;
}

export interface PropertyData {
  building_limit?: string | null;
  business_personal_property?: string | null;
  building_deductible?: string | null;
  bpp_deductible?: string | null;
}

export interface CustomCoverage {
  name?: string;
  limit?: string | null;
  deductible?: string | null;
  checked?: boolean;
}

export interface CommercialCoverage {
  id?: number;
  policy_id?: number;
  description_of_operations?: string;
  insurance_company_id?: number;
  liability_data?: LiabilityData;
  additional_coverages?: AdditionalCoverages;
  property_data?: PropertyData;
  automobile_liability_data?: AutomobileLiabilityData;
  custom_coverages?: { coverages?: CustomCoverage[] };
}

// ─── Home / Property Coverage Types ──────────────────────────────────────────

/** A single line item from the carrier quote breakdown. */
export interface HomeCoverageLineItem {
  name: string;
  deductible: number | null;
  amount: number | null;
  premium: number | null;
}

/** Extracted from an Applied Systems homeowners / tenants / condo PDF. */
export interface HomePolicy {
  id: string;
  // Policy identity
  policy_type: "Homeowners" | "Tenants" | "Condo" | null;
  location: string | null;
  // Insured
  insured_name: string | null;
  insured_dob: string | null;
  insured_gender: string | null;
  insured_retired: boolean;
  insured_occupation: string | null;
  co_insured_name: string | null;
  co_insured_dob: string | null;
  co_insured_gender: string | null;
  current_property_insurer: string | null;
  property_insured_since: string | null;
  // Core coverages (requested values from page 2)
  coverage_type: string | null;
  single_limit: boolean;
  rccc_included: boolean;
  /** Replacement value — Homeowners / Condo only */
  dwelling_amount: number | null;
  /** Contents limit — Tenants / Condo */
  contents_amount: number | null;
  deductible: number | null;
  liability_amount: number | null;
  // Dwelling facts (Option A — coverage-focused subset)
  year_built: number | null;
  structure_type: string | null;
  construction: string | null;
  total_living_area_sqft: number | null;
  num_storeys: number | null;
  num_full_baths: number | null;
  num_half_baths: number | null;
  // Security
  burglar_alarm: string | null;
  fire_alarm: string | null;
  dead_bolt_locks: boolean;
  sump_pump: boolean;
  backflow_valve: string | null;
  // Extended water coverages (requested values from page 3)
  sewer_backup_amount: number | null;
  sewer_backup_deductible: number | null;
  overland_water_amount: number | null;
  overland_water_deductible: number | null;
  ground_water_amount: number | null;
  ground_water_deductible: number | null;
  above_ground_water_amount: number | null;
  above_ground_water_deductible: number | null;
  claim_free_protection: boolean;
  // Carrier quote breakdown (actual quoted values from pages 5–6)
  quoted_carrier: string | null;
  quoted_annual_premium: number | null;
  quoted_tax_amount: number | null; // float — e.g. 164.64
  quoted_total_premium: number | null; // float — e.g. 2222.64
  quoted_coverages: HomeCoverageLineItem[];
}

// ─── API ──────────────────────────────────────────────────────────────────────

export const autoCoverageApi = {
  getByPolicy(policyId: number | string) {
    return api.get<AutoCoverage>(`/policies/${policyId}/auto-coverage`);
  },
  save(policyId: number | string, data: Partial<AutoCoverage>) {
    return api.post<AutoCoverage>(`/policies/${policyId}/auto-coverage`, data);
  },
};

export const commercialCoverageApi = {
  getByPolicy(policyId: number | string) {
    return api.get<CommercialCoverage>(`/policies/${policyId}/commercial-coverage`);
  },
  save(policyId: number | string, data: Partial<CommercialCoverage>) {
    return api.post<CommercialCoverage>(`/policies/${policyId}/commercial-coverage`, data);
  },
};

export const homeCoverageApi = {
  getByPolicy(policyId: number | string) {
    return api.get<{ policy_id: number; coverage_data: HomePolicy | null }>(
      `/policies/${policyId}/home-coverage`,
    );
  },
  save(policyId: number | string, coverageData: Partial<HomePolicy>) {
    return api.post<{ success: boolean; policy_id: number; coverage_data: HomePolicy }>(
      `/policies/${policyId}/home-coverage`,
      { coverage_data: coverageData },
    );
  },
  /** Upload an Applied Systems home coverage PDF and extract structured data. */
  extractFromPdf(file: File) {
    const form = new FormData();
    form.append("file", file);
    return api.post<{ success: boolean; data: HomePolicy; message: string }>(
      "/home-coverage/extract-pdf",
      form,
      { headers: { "Content-Type": "multipart/form-data" } },
    );
  },
};
