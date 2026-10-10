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
  // Legacy summary fields (kept for backward compatibility with existing data/templates)
  building_limit?: string | null;
  business_personal_property?: string | null;
  building_deductible?: string | null;
  bpp_deductible?: string | null;

  // Coverage form basis
  building_broad_form_all_risk?: boolean;
  building_named_perils?: boolean;
  actual_cash_value?: boolean;
  replacement_cost?: boolean;
  delete_same_site_clause?: boolean;
  sewer_backup?: boolean;
  flood?: boolean;
  earthquake?: boolean;
  blanket_coverage?: boolean;
  stated_amount_waiver?: boolean;
  bylaws_coverage?: boolean;
  broadest_extensions?: boolean;

  // Building
  building_coverage?: boolean;
  building_coinsurance?: string | null;

  // Contents
  contents_coverage?: boolean;
  contents_coinsurance?: string | null;
  contents_equipment?: string | null;
  contents_tenants_improvements?: string | null;
  contents_stock_acv?: string | null;
  contents_customers_goods_bailees?: string | null;

  // Condo
  condo_coverage?: boolean;
  condo_a_deductible?: string | null;
  condo_a_limit?: string | null;
  condo_b_deductible?: string | null;
  condo_b_limit?: string | null;
  condo_c_deductible?: string | null;
  condo_c_limit?: string | null;

  // Electronic Data Processing (EDP)
  edp_coverage?: boolean;
  edp_deductible?: string | null;
  edp_limit?: string | null;
  off_premises_laptops?: boolean;
  number_of_laptops?: number | null;
  value_of_laptops?: string | null;

  // Sign Floater
  sign_floater?: boolean;
  sign_floater_deductible?: string | null;
  sign_floater_limit?: string | null;
}

export interface OtherOccupant {
  name?: string;
}

/** Location & Premises details — matches the commercial application wizard's "Location & Premises" step */
export interface LocationData {
  // Address / broker visit
  location_address?: string | null;
  location_city?: string | null;
  location_province?: string | null;
  location_postal_code?: string | null;
  broker_visited?: "Yes" | "No" | null;
  broker_visit_inside?: boolean;
  broker_visit_outside?: boolean;
  broker_visit_date?: string | null;
  broker_assessment?: string | null;
  operational_on_effective_date?: "Yes" | "No" | null;
  not_operational_reason?: string | null;

  // Construction
  year_built?: number | null;
  total_sq_ft?: number | null;
  number_of_stories?: number | null;
  construction_walls?: string | null;
  construction_floors?: string | null;
  construction_basement?: string | null;
  construction_roof?: string | null;
  roof_covering?: string | null;
  electrical_type?: string | null;
  plumbing_type?: string | null;
  heating_type?: string | null;
  heating_fuel?: string | null;

  // Building updates
  updates_none_known?: boolean;
  electrical_update_year?: number | null;
  electrical_update_extent?: string | null;
  plumbing_update_year?: number | null;
  plumbing_update_extent?: string | null;
  heating_update_year?: number | null;
  heating_update_extent?: string | null;
  roof_update_year?: number | null;
  roof_update_extent?: string | null;

  // Planned renovations
  renovations_planned?: "Yes" | "No" | null;
  renovation_start_date?: string | null;
  renovation_completion_date?: string | null;
  renovation_description?: string | null;
  renovation_value?: string | null;
  renovation_structural_work?: "Yes" | "No" | null;
  renovation_structural_details?: string | null;
  renovation_occupied_during?: "Yes" | "No" | null;
  renovation_occupied_explain?: string | null;
  renovation_performed_by?: "Insured" | "Contractor" | null;
  renovation_insured_experience?: string | null;
  renovation_contractor_cgl?: "Yes" | "No" | null;

  // Fire & crime protection
  hydrants_distance?: string | null;
  fire_dept_distance?: string | null;
  portable_extinguishers?: "Yes" | "No" | null;
  extinguishing_agent?: string | null;
  sprinkler_system?: "Yes" | "No" | null;
  sprinkler_coverage_pct?: number | null;
  sprinkler_design_occupancy?: string | null;
  fire_alarm_type?: string | null;
  standpipe_hose?: "Yes" | "No" | null;
  burglar_alarm_type?: string | null;
  safe_type?: string | null;
  safe_class?: string | null;
  other_protection?: string | null;

  // Occupancy & exposures
  sq_ft_occupied_by_insured?: number | null;
  occupied_as?: string | null;
  sq_ft_occupied_by_others?: number | null;
  portion_vacant?: "Yes" | "No" | null;
  vacant_sq_ft?: number | null;
  vacancy_reason?: string | null;
  vacancy_duration?: string | null;
  exposure_left_distance?: string | null;
  exposure_left_occupancy?: string | null;
  exposure_right_distance?: string | null;
  exposure_right_occupancy?: string | null;
  exposure_behind_distance?: string | null;
  exposure_behind_occupancy?: string | null;
  exposure_front_distance?: string | null;
  exposure_front_occupancy?: string | null;

  // Other occupants
  other_occupants?: OtherOccupant[];
}

export interface CustomCoverage {
  name?: string;
  limit?: string | null;
  deductible?: string | null;
  checked?: boolean;
}

export interface PrincipalOwner {
  name?: string;
}

/** Business profile details — matches the commercial application wizard's "Business Information" step */
export interface BusinessInformationData {
  website?: string | null;
  website_reviewed?: "Yes" | "No" | null;
  known_since_month?: number | null;
  known_since_year?: number | null;
  new_to_office?: string | null;
  principal_owners?: PrincipalOwner[];
  // Credit check consent
  credit_check_consent_received?: boolean;
  credit_consent_first_name?: string | null;
  credit_consent_middle_name?: string | null;
  credit_consent_last_name?: string | null;
  credit_consent_dob_day?: string | null;
  credit_consent_dob_month?: string | null;
  credit_consent_dob_year?: string | null;
  credit_consent_phone_number?: string | null;
  credit_consent_current_address?: string | null;
  credit_consent_previous_address?: string | null;
}

export interface RevenueLine {
  operation?: string;
  operation_revenue?: number | null;
}

/** Operations & revenue details — matches the commercial application wizard's "Operations & Revenue" step */
export interface OperationsData {
  operations_description?: string | null;
  revenue_breakdown?: RevenueLine[];
  other_business_operations?: "Yes" | "No" | null;
  other_business_operations_details?: string | null;
  professional_liability_exposure?: string | null;
  has_professional_liability_exposure?: "Yes" | "No" | null;
  professional_liability_elsewhere?: boolean;
  professional_liability_quote_requested?: boolean;
  professional_liability_declined?: boolean;
  operations_of_insured?: string | null;
  other_operations_under_insured_name?: "Yes" | "No" | null;
  other_operations_description?: string | null;
  subcontractors_hired?: "Yes" | "No" | null;
  subcontracted_revenue_percentage?: number | null;
  subcontractor_insurance_required?: "Yes" | "No" | null;
  subcontractor_min_limit?: string | null;
  subcontractor_work_type?: string | null;
  years_experience?: number | null;
  years_in_business?: number | null;
  operated_under_different_name?: "Yes" | "No" | null;
  previous_business_names?: string | null;
  related_experience?: string | null;
  employees_full_time?: number | null;
  employees_part_time?: number | null;
  wsib_coverage?: "Yes" | "No" | null;
  wsib_not_covered_details?: string | null;
  insured_is_tenant?: "Yes" | "No" | null;
  lease_agreement_reviewed?: "Yes" | "No" | null;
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
  location_data?: LocationData;
  // Detailed coverage category blobs — field shapes match the commercial-coverage-v2
  // module's section components (MultiPerilSection, BusinessInterruptionSection, etc.)
  multi_peril_data?: Record<string, any>;
  business_interruption_data?: Record<string, any>;
  equipment_breakdown_data?: Record<string, any>;
  crime_data?: Record<string, any>;
  cyber_data?: Record<string, any>;
  legal_data?: Record<string, any>;
  business_information_data?: BusinessInformationData;
  operations_data?: OperationsData;
  custom_coverages?: { coverages?: CustomCoverage[] };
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
