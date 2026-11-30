import { api } from "@/services/api";
import type { components } from "@/api/generated/schema";
import {
  COVERAGE_META,
  defaultCoverages,
  defaultAccidentBenefits,
  normalizeCoverages,
  type AutoVehicleCoverage,
  type AppliedQuoteResult,
} from "@/modules/policy-rewrite/services/autoEditor";
import { autoReferenceApi } from "@/modules/policy-rewrite/services/autoReferenceApi";
import type { AccountMember } from "@/services/accountsApi";
import {
  DRIVER_ROLE_OPTIONS,
  validateDriverAssignments,
} from "@/modules/policy-rewrite/services/autoDriverAssignments";
import type { SourceContext } from "@/modules/coverage-builder-rewrite/services/coverageBuilderApi";
import type { PreviewPage } from "@/modules/coverage-builder-rewrite/services/formDefinition";
import type { PageAnswers } from "@/modules/coverage-builder-rewrite/services/pageDefinition";

export type PolicyRewriteAgreementOption =
  components["schemas"]["RewriteQuoteOptionAgreementResponse"];

export interface PolicyRewriteQuoteOptions {
  start_date: string;
  agreements: PolicyRewriteAgreementOption[];
  lines_of_business: components["schemas"]["RewriteQuoteOptionLineResponse"][];
  broker_information?: RewriteBrokerInformation;
}

export interface RewriteBrokerInformation {
  branch_name: string | null;
  broker_name: string | null;
  broker_phone: string | null;
}

export interface RewriteCommercialAddress {
  address1: string | null;
  address2: string | null;
  city: string | null;
  province: string | null;
  postal_code: string | null;
}

export type RewriteCommercialLocationCoverageKey =
  | "broad_form"
  | "named_perils"
  | "building"
  | "contents"
  | "equipment"
  | "tenants_improvements"
  | "stock"
  | "customers_goods"
  | "actual_cash_value"
  | "replacement_cost"
  | "delete_same_site_clause"
  | "sewer_backup"
  | "flood"
  | "earthquake"
  | "blanket_coverage"
  | "stated_amount"
  | "bylaws"
  | "extension_endorsement"
  | "condo_unit_owners"
  | "condo_contingent_unit"
  | "condo_loss_assessments"
  | "condo_betterments"
  | "electronic_data_processing"
  | "off_premises_laptops"
  | "sign_floater";

export interface RewriteCommercialLocationCoverage {
  included?: boolean;
  deductible?: number | null;
  co_insurance?: string | null;
  limit?: number | null;
}

export interface RewriteCommercialLocationCoverages {
  coverages: Partial<
    Record<RewriteCommercialLocationCoverageKey, RewriteCommercialLocationCoverage>
  >;
  laptop_count: number | null;
  laptop_value: number | null;
}

export function defaultCommercialLocationCoverages(): RewriteCommercialLocationCoverages {
  return { coverages: {}, laptop_count: null, laptop_value: null };
}

export interface RewriteCommercialLocationInformation {
  broker_visited: boolean | null;
  visit_areas: Array<"inside" | "outside">;
  visit_date: string | null;
  broker_assessment: string | null;
  operational_on_effective_date: boolean | null;
  not_operational_explanation: string | null;
  stories?: string | null;
  year_built?: string | null;
  total_building_square_feet?: string | null;
  exterior_walls: string | null;
  floors: string | null;
  basement: string | null;
  roof_construction: string | null;
  roof_covering: string | null;
  updates_none_known?: boolean;
  roof_update_year: string | null;
  roof_update_details: string | null;
  electrical_system: string | null;
  electrical_update_year: string | null;
  electrical_update_details: string | null;
  plumbing: string | null;
  plumbing_update_year: string | null;
  plumbing_update_details: string | null;
  primary_heating: string | null;
  heating_fuel: string | null;
  heating_update_year: string | null;
  heating_update_details: string | null;
  other_protection: string | null;
  hydrant_distance: string | null;
  fire_hall_distance: string | null;
  portable_extinguishers: boolean | null;
  extinguishing_agent: string | null;
  sprinkler_system: boolean | null;
  sprinkler_coverage_percent?: string | null;
  sprinkler_design: string | null;
  fire_alarm_type: string | null;
  standpipe_hose: boolean | null;
  burglar_alarm_type: string | null;
  burglar_alarm_other?: string | null;
  safe_type: string | null;
  safe_class_rating: string | null;
  insured_square_feet: string | null;
  occupied_as: string | null;
  annual_revenue?: string | null;
  others_square_feet: string | null;
  other_occupants: string | null;
  building_vacant: boolean | null;
  vacant_square_feet: string | null;
  vacancy_reason: string | null;
  vacancy_duration: string | null;
  left_distance: string | null;
  left_occupancy: string | null;
  right_distance: string | null;
  right_occupancy: string | null;
  behind_distance: string | null;
  behind_occupancy: string | null;
  front_description: string | null;
  front_distance: string | null;
  front_occupancy: string | null;
  exposures_clear_all_directions?: boolean;
  exposures_unknown?: boolean;
  renovations_planned: boolean | null;
  renovation_start_date: string | null;
  renovation_completion_date: string | null;
  renovation_description: string | null;
  structural_work: boolean | null;
  structural_work_details: string | null;
  renovation_value: string | null;
  occupied_during_renovations: boolean | null;
  renovation_occupancy_explanation: string | null;
  renovation_performer: string | null;
  insured_renovation_experience: string | null;
  contractor_cgl: boolean | null;
}

export interface RewriteCommercialLocation {
  location_id: string;
  address: RewriteCommercialAddress;
  information: RewriteCommercialLocationInformation;
  coverages: RewriteCommercialLocationCoverages;
}

export function defaultCommercialLocation(): RewriteCommercialLocation {
  return {
    location_id: crypto.randomUUID(),
    address: { address1: null, address2: null, city: null, province: "ON", postal_code: null },
    information: {
      broker_visited: null,
      visit_areas: [],
      visit_date: null,
      broker_assessment: null,
      operational_on_effective_date: null,
      not_operational_explanation: null,
      stories: null,
      year_built: null,
      total_building_square_feet: null,
      exterior_walls: null,
      floors: null,
      basement: null,
      roof_construction: null,
      roof_covering: null,
      updates_none_known: false,
      roof_update_year: null,
      roof_update_details: null,
      electrical_system: null,
      electrical_update_year: null,
      electrical_update_details: null,
      plumbing: null,
      plumbing_update_year: null,
      plumbing_update_details: null,
      primary_heating: null,
      heating_fuel: null,
      heating_update_year: null,
      heating_update_details: null,
      other_protection: null,
      hydrant_distance: null,
      fire_hall_distance: null,
      portable_extinguishers: null,
      extinguishing_agent: null,
      sprinkler_system: null,
      sprinkler_coverage_percent: null,
      sprinkler_design: null,
      fire_alarm_type: null,
      standpipe_hose: null,
      burglar_alarm_type: null,
      burglar_alarm_other: null,
      safe_type: null,
      safe_class_rating: null,
      insured_square_feet: null,
      occupied_as: null,
      annual_revenue: null,
      others_square_feet: null,
      other_occupants: null,
      building_vacant: null,
      vacant_square_feet: null,
      vacancy_reason: null,
      vacancy_duration: null,
      left_distance: null,
      left_occupancy: null,
      right_distance: null,
      right_occupancy: null,
      behind_distance: null,
      behind_occupancy: null,
      front_description: null,
      front_distance: null,
      front_occupancy: null,
      exposures_clear_all_directions: false,
      exposures_unknown: false,
      renovations_planned: null,
      renovation_start_date: null,
      renovation_completion_date: null,
      renovation_description: null,
      structural_work: null,
      structural_work_details: null,
      renovation_value: null,
      occupied_during_renovations: null,
      renovation_occupancy_explanation: null,
      renovation_performer: null,
      insured_renovation_experience: null,
      contractor_cgl: null,
    },
    coverages: defaultCommercialLocationCoverages(),
  };
}

export interface RewriteCommercialAmountCoverage {
  included?: boolean;
  deductible?: number | null;
  limit?: number | null;
}

export type RewriteCommercialMultiPerilKey =
  | "contractors_equipment"
  | "equipment_replacement_cost"
  | "rented_borrowed_equipment"
  | "rental_charge_reimbursement"
  | "contractors_loss_of_income"
  | "permission_to_rent"
  | "tool_floater"
  | "tools_up_to_1000"
  | "tools_over_1000"
  | "tools_replacement_cost"
  | "installation_floater"
  | "project_site"
  | "transit"
  | "other_location";

export type RewriteCommercialCrimeKey =
  | "comprehensive_3d"
  | "employee_dishonesty"
  | "form_a"
  | "form_b"
  | "third_party_extension"
  | "inside_premises"
  | "outside_premises"
  | "money_orders_counterfeit"
  | "depositors_forgery"
  | "social_engineering";

export interface RewriteCommercialScheduledItem {
  id: string;
  year: string | null;
  description: string | null;
  serial_number: string | null;
  limit: number | null;
}

export interface RewriteCommercialNonLocationCoverages {
  multi_peril: Partial<Record<RewriteCommercialMultiPerilKey, RewriteCommercialAmountCoverage>>;
  crime: Partial<Record<RewriteCommercialCrimeKey, RewriteCommercialAmountCoverage>>;
  equipment_schedule?: RewriteCommercialScheduledItem[];
  tool_schedule?: RewriteCommercialScheduledItem[];
  business_interruption?: RewriteCommercialBusinessInterruption;
  equipment_breakdown?: RewriteCommercialEquipmentBreakdown;
}

export interface RewriteCommercialInterruptionExtension {
  included: boolean;
  limit: number | null;
}

export interface RewriteCommercialProfitForm {
  indemnity_months: 12 | 18 | 24 | null;
  ordinary_payroll: boolean;
  payroll_days: 90 | 180 | null;
  off_premises: RewriteCommercialInterruptionExtension;
  recipient_properties: RewriteCommercialInterruptionExtension;
  contributing_properties: RewriteCommercialInterruptionExtension;
}

export interface RewriteCommercialBusinessInterruption {
  basis: "actual_loss_sustained" | "specified_limit" | null;
  actual_loss_sustained: RewriteCommercialProfitForm;
  specified_limit: RewriteCommercialProfitForm & {
    limit: number | null;
    payroll_90_limit: number | null;
    payroll_180_limit: number | null;
  };
  gross_rent: RewriteCommercialInterruptionExtension;
  extra_expense: RewriteCommercialInterruptionExtension;
  other: RewriteCommercialInterruptionExtension & {
    description: string | null;
    co_insurance: string | null;
  };
}

export function defaultCommercialBusinessInterruption(): RewriteCommercialBusinessInterruption {
  const extension = (): RewriteCommercialInterruptionExtension => ({
    included: false,
    limit: null,
  });
  const profit = (): RewriteCommercialProfitForm => ({
    indemnity_months: null,
    ordinary_payroll: false,
    payroll_days: null,
    off_premises: extension(),
    recipient_properties: extension(),
    contributing_properties: extension(),
  });
  return {
    basis: null,
    actual_loss_sustained: profit(),
    specified_limit: { ...profit(), limit: null, payroll_90_limit: null, payroll_180_limit: null },
    gross_rent: extension(),
    extra_expense: extension(),
    other: { ...extension(), description: null, co_insurance: null },
  };
}

export interface RewriteCommercialEquipmentBreakdown {
  included: boolean;
  deductible: number | null;
  limit: number | null;
  production_machinery: boolean;
  consequential_loss: boolean;
  spoilage_limit: number | null;
  temperature_rise_alarms: boolean | null;
  alarms_monitored: boolean | null;
  backup_power: boolean | null;
  business_interruption_follows_forms: boolean;
}

export function defaultCommercialEquipmentBreakdown(): RewriteCommercialEquipmentBreakdown {
  return {
    included: false,
    deductible: null,
    limit: null,
    production_machinery: false,
    consequential_loss: false,
    spoilage_limit: null,
    temperature_rise_alarms: null,
    alarms_monitored: null,
    backup_power: null,
    business_interruption_follows_forms: false,
  };
}

export type RewriteCommercialLiabilityCoverageKey =
  | "general_aggregate"
  | "each_occurrence"
  | "products_completed_operations"
  | "personal_injury"
  | "personal_advertising_injury"
  | "medical_payments"
  | "tenants_legal_liability"
  | "pollution_extension"
  | "non_owned_automobiles"
  | "hired_automobiles"
  | "sef_94_hired_autos"
  | "contractors_pollution_liability"
  | "umbrella_liability";

export type RewriteCommercialLiabilityOption =
  | "products_completed_operations"
  | "employers_liability"
  | "cross_liability"
  | "waiver_of_subrogation"
  | "tenants_legal_liability"
  | "pollution_extension"
  | "non_owned_automobiles"
  | "hired_automobiles"
  | "notice_30_days"
  | "notice_60_days"
  | "hold_harmless"
  | "waiver_in_favour"
  | "employers_bodily_injury"
  | "voluntary_compensation"
  | "employee_benefits_eo"
  | "crane_hoist"
  | "removal_of_xcu"
  | "rip_and_tear"
  | "broad_form_completed_operations"
  | "limited_pollution_liability"
  | "cyber_privacy_breach"
  | "legal_advice"
  | "legal_expense";

export type RewriteCommercialAutoInsuranceCoverageKey =
  | "combined_liability"
  | "bodily_injury_per_person"
  | "bodily_injury_per_accident"
  | "property_damage";
export type RewriteCommercialAutoInsuranceOption =
  | "described_automobiles"
  | "all_owned_automobiles"
  | "leased_automobiles";
export interface RewriteCommercialOtherLiabilityPolicy<K extends string> {
  included: boolean;
  insurer: string | null;
  policy_number: string | null;
  effective_date: string | null;
  expiry_date: string | null;
  coverages: Partial<Record<K, RewriteCommercialAmountCoverage>>;
}
export interface RewriteCommercialAutoInsurance extends RewriteCommercialOtherLiabilityPolicy<RewriteCommercialAutoInsuranceCoverageKey> {
  options: Partial<Record<RewriteCommercialAutoInsuranceOption, boolean>>;
}
export type RewriteCommercialExcessInsurance = RewriteCommercialOtherLiabilityPolicy<
  "each_occurrence" | "aggregate"
>;

export function defaultCommercialOtherLiabilityPolicy<
  K extends string,
>(): RewriteCommercialOtherLiabilityPolicy<K> {
  return {
    included: false,
    insurer: null,
    policy_number: null,
    effective_date: null,
    expiry_date: null,
    coverages: {},
  };
}
export function defaultCommercialAutoInsurance(): RewriteCommercialAutoInsurance {
  return {
    ...defaultCommercialOtherLiabilityPolicy<RewriteCommercialAutoInsuranceCoverageKey>(),
    options: {},
  };
}

export interface RewriteCommercialLiability {
  auto_insurance?: RewriteCommercialAutoInsurance;
  excess_insurance?: RewriteCommercialExcessInsurance;
  description_of_operations: string | null;
  commercial_liability_type: Array<"claims_made" | "occurrence">;
  deductible_basis?: "property_damage_only" | "combined_pd_bi" | null;
  tenants_legal_liability_sqft?: string | null;
  hold_harmless_in_favour_of?: string | null;
  waiver_in_favour_of?: string | null;
  options: Partial<Record<RewriteCommercialLiabilityOption, boolean>>;
  coverages: Partial<
    Record<RewriteCommercialLiabilityCoverageKey, RewriteCommercialAmountCoverage>
  >;
  crane_jobs_per_year: string | null;
  crane_max_limit: string | null;
  crane_average_amount: string | null;
  crane_required_limit: string | null;
  umbrella_cgl_noa_limit?: number | null;
  umbrella_owned_auto_tpl_limit?: number | null;
  umbrella_other_policies?: string | null;
}

export function defaultCommercialNonLocationCoverages(): RewriteCommercialNonLocationCoverages {
  return { multi_peril: {}, crime: {} };
}

export function defaultCommercialLiability(): RewriteCommercialLiability {
  return {
    auto_insurance: defaultCommercialAutoInsurance(),
    excess_insurance: defaultCommercialOtherLiabilityPolicy<"each_occurrence" | "aggregate">(),
    description_of_operations: null,
    commercial_liability_type: [],
    deductible_basis: null,
    tenants_legal_liability_sqft: null,
    hold_harmless_in_favour_of: null,
    waiver_in_favour_of: null,
    options: {},
    coverages: {},
    crane_jobs_per_year: null,
    crane_max_limit: null,
    crane_average_amount: null,
    crane_required_limit: null,
    umbrella_cgl_noa_limit: null,
    umbrella_owned_auto_tpl_limit: null,
    umbrella_other_policies: null,
  };
}

export interface RewriteCommercialPolicyHistoryRow {
  id: string;
  policy_type: string | null;
  broker: string | null;
  insurer: string | null;
  expiry_date: string | null;
}

export interface RewriteCommercialCurrentPolicy extends RewriteCommercialPolicyHistoryRow {
  expiring_premium: number | null;
  target_premium: number | null;
  renewal_offered: boolean | null;
}

export interface RewriteCommercialOtherPolicy extends RewriteCommercialPolicyHistoryRow {
  marketing: boolean | null;
}

export interface RewriteCommercialLossPayee {
  id: string;
  name_address: string | null;
  interest: string | null;
}

export interface RewriteCommercialAdditionalInsured {
  id: string;
  name_address: string | null;
  with_respect_to: string | null;
}

export interface RewriteCommercialClaim {
  id: string;
  loss_date: string | null;
  loss_type: string | null;
  description: string | null;
  amount_paid: number | null;
  status: "open" | "closed" | null;
  reserve: number | null;
}

export interface RewriteCommercialCustomerInformation {
  website: { address: string | null; reviewed: boolean | null };
  experience: {
    related_experience: string | null;
    time_under_insured_name: string | null;
    operated_under_different_name: boolean | null;
    different_name_details: string | null;
  };
  current_policies: {
    rows: RewriteCommercialCurrentPolicy[];
    new_venture: boolean;
    currently_without_insurance: boolean;
    other_explanation: boolean;
    other_explanation_details: string | null;
  };
  other_policies: { rows: RewriteCommercialOtherPolicy[] };
  insurance_history: {
    cancelled_declined_or_refused: boolean | null;
    explanation: string | null;
  };
  claims: {
    rows: RewriteCommercialClaim[];
    new_venture: boolean;
    no_losses: boolean;
    additional_notes: string | null;
  };
  lease_agreements?: {
    is_tenant: boolean | null;
    lease_reviewed: boolean | null;
  };
  mortgagees?: { rows: RewriteCommercialLossPayee[] };
  loss_payees?: { rows: RewriteCommercialLossPayee[] };
  additional_insureds?: { rows: RewriteCommercialAdditionalInsured[] };
}

export function defaultCommercialCustomerInformation(): RewriteCommercialCustomerInformation {
  return {
    website: { address: null, reviewed: null },
    experience: {
      related_experience: null,
      time_under_insured_name: null,
      operated_under_different_name: null,
      different_name_details: null,
    },
    current_policies: {
      rows: [],
      new_venture: false,
      currently_without_insurance: false,
      other_explanation: false,
      other_explanation_details: null,
    },
    other_policies: { rows: [] },
    insurance_history: { cancelled_declined_or_refused: null, explanation: null },
    claims: { rows: [], new_venture: false, no_losses: false, additional_notes: null },
    lease_agreements: { is_tenant: null, lease_reviewed: null },
    mortgagees: { rows: [] },
    loss_payees: { rows: [] },
    additional_insureds: { rows: [] },
  };
}

export type RewriteCommercialHighHazard =
  | "airport"
  | "alarm_systems"
  | "asbestos"
  | "blasting"
  | "bridge_dam"
  | "caisson"
  | "cranes"
  | "demolition"
  | "dock_wharf"
  | "excavation"
  | "explosives"
  | "fire_restoration"
  | "gas_oil_field"
  | "hot_tarring"
  | "land_clearing"
  | "mould"
  | "pesticides"
  | "pile_driving"
  | "moving_structures"
  | "shoring"
  | "snow_removal"
  | "sprinkler_systems"
  | "tunnelling"
  | "underpinning"
  | "welding";

export interface RewriteCommercialOperationRevenue {
  id: string;
  description: string | null;
  estimated_gross_revenue: string | null;
}

export interface RewriteCommercialOperations {
  description: string | null;
  other_business_operations: boolean | null;
  other_business_details: string | null;
  revenue_rows: RewriteCommercialOperationRevenue[];
  subcontractors_hired: Array<"yes" | "no">;
  subcontractor_annual_gross_revenue: string | null;
  subcontractor_insurance_required: Array<"yes" | "no">;
  subcontractor_minimum_limit: string | null;
  subcontractor_work: string | null;
  employees?: {
    full_time: string | null;
    part_time: string | null;
    annual_payroll: string | null;
    wsib_covered: boolean | null;
    wsib_not_covered_details: string | null;
  };
  high_hazards: Partial<Record<RewriteCommercialHighHazard, boolean>>;
  hazards_by_others: Array<"yes" | "no">;
  hazards_by_others_details: string | null;
  registered_designer: boolean | null;
  registered_code_agent: boolean | null;
  xcu_exposure: boolean | null;
  xcu_details: string | null;
  usa_operations: boolean | null;
  usa_details: string | null;
  usa_revenue_percent: string | null;
  foreign_operations: string | null;
  foreign_details: string | null;
  foreign_revenue_percent: string | null;
  professional_liability: {
    covered_elsewhere: boolean;
    seeking_coverage: boolean;
    without_coverage: boolean;
  };
  annual_gross_revenue: string | null;
  canada_revenue: string | null;
  usa_revenue: string | null;
  foreign_revenue: string | null;
}

export function defaultCommercialOperations(): RewriteCommercialOperations {
  return {
    description: null,
    other_business_operations: null,
    other_business_details: null,
    revenue_rows: [{ id: "initial-operation", description: null, estimated_gross_revenue: null }],
    subcontractors_hired: [],
    subcontractor_annual_gross_revenue: null,
    subcontractor_insurance_required: [],
    subcontractor_minimum_limit: null,
    subcontractor_work: null,
    employees: {
      full_time: null,
      part_time: null,
      annual_payroll: null,
      wsib_covered: null,
      wsib_not_covered_details: null,
    },
    high_hazards: {},
    hazards_by_others: [],
    hazards_by_others_details: null,
    registered_designer: null,
    registered_code_agent: null,
    xcu_exposure: null,
    xcu_details: null,
    usa_operations: null,
    usa_details: null,
    usa_revenue_percent: null,
    foreign_operations: null,
    foreign_details: null,
    foreign_revenue_percent: null,
    professional_liability: {
      covered_elsewhere: false,
      seeking_coverage: false,
      without_coverage: false,
    },
    annual_gross_revenue: null,
    canada_revenue: null,
    usa_revenue: null,
    foreign_revenue: null,
  };
}

export interface RewriteCommercialContract {
  commercial_schema_version: 1;
  broker_declaration: {
    applicant_since: string | null;
    new_business_to_office: boolean | null;
    recommend_risk?: boolean | null;
  };
  credit_consent: {
    received: boolean;
    first_name: string | null;
    middle_name: string | null;
    last_name: string | null;
    date_of_birth: string | null;
    phone: string | null;
    home_address: RewriteCommercialAddress;
    prior_address?: string | null;
  };
  postal_address: RewriteCommercialAddress;
  customer_information?: RewriteCommercialCustomerInformation;
  operations?: RewriteCommercialOperations;
  non_location_coverages?: RewriteCommercialNonLocationCoverages;
  liability?: RewriteCommercialLiability;
  locations?: RewriteCommercialLocation[];
}

export function defaultCommercialContract(): RewriteCommercialContract {
  const address = (): RewriteCommercialAddress => ({
    address1: null,
    address2: null,
    city: null,
    province: null,
    postal_code: null,
  });
  return {
    commercial_schema_version: 1,
    broker_declaration: {
      applicant_since: null,
      new_business_to_office: null,
      recommend_risk: null,
    },
    credit_consent: {
      received: false,
      first_name: null,
      middle_name: null,
      last_name: null,
      date_of_birth: null,
      phone: null,
      home_address: address(),
      prior_address: null,
    },
    postal_address: address(),
    customer_information: defaultCommercialCustomerInformation(),
    operations: defaultCommercialOperations(),
    non_location_coverages: defaultCommercialNonLocationCoverages(),
    liability: defaultCommercialLiability(),
    locations: [],
  };
}

export function isCommercialContract(value: unknown): value is RewriteCommercialContract {
  return (
    typeof value === "object" &&
    value !== null &&
    "commercial_schema_version" in value &&
    value.commercial_schema_version === 1
  );
}

export interface PolicyRewriteFormContract {
  schema_version: 1;
  form_id: number;
  form_version: number;
  policy_answers: Record<string, PageAnswers>;
  policy_locked_answers?: Record<string, PageAnswers>;
  policy_specialty_pages: string[];
  locations: Array<{
    location_id: string;
    address: {
      address1: string | null;
      address2: string | null;
      city: string | null;
      province: string | null;
      postal_code: string | null;
    };
    answers: Record<string, PageAnswers>;
    locked_answers?: Record<string, PageAnswers>;
    specialty_pages: string[];
  }>;
}

export interface PolicyRewriteFormPage extends PreviewPage {
  key: string;
  scope: "policy" | "location";
}

export interface PolicyRewriteFormDefinition {
  id: number;
  version: number;
  name: string;
  description: string;
  pages: PolicyRewriteFormPage[];
  specialty_pages: PolicyRewriteFormPage[];
}

export interface PolicyRewriteFormBundle {
  form: PolicyRewriteFormDefinition;
  source_context: SourceContext;
  contract_data: PolicyRewriteFormContract | null;
  quote_version: number | null;
  quote_status: "quote" | "issued" | null;
}

export interface RewriteAutoCoverage {
  coverage_code: string;
  state: "unknown" | "included" | "excluded";
  limit_amount?: number | string | null;
  deductible?: number | string | null;
  quoted_premium?: number | string | null;
  quoted_premium_breakdown?: Record<string, number | string | null> | null;
  endorsements?: Array<Record<string, string>>;
  notes?: string | null;
}

export interface RewriteAutoEndorsementPackage {
  code: string;
  label?: string | null;
  items: string[];
  coverage_codes: string[];
  quoted_premium?: number | string | null;
}

export interface RewriteAutoVehicle {
  vehicle_key: string;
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
  ownership?: "owned" | "leased" | "financed" | null;
  purchase_price?: number | string | null;
  purchase_date?: string | null;
  purchase_condition?: "new" | "used" | null;
  km_at_purchase?: number | null;
  lienholder_name?: string | null;
  lienholder_address?: string | null;
  lienholder_city?: string | null;
  lienholder_province?: string | null;
  lienholder_postal?: string | null;
  is_commercial?: boolean;
  use_class?: 35 | 36 | 44 | null;
  pleasure_pct?: number | string | null;
  business_pct?: number | string | null;
  normal_radius?: number | null;
  max_radius?: number | null;
  gvw?: number | null;
  class_rating?: string | null;
  liability_star?: string | null;
  collision_star?: string | null;
  quoted_premium?: number | string | null;
  coverages: RewriteAutoCoverage[];
  endorsement_packages?: RewriteAutoEndorsementPackage[];
}

export interface RewriteAutoConviction {
  speed_kmh?: number | null;
  date?: string | null;
  conviction_type: string;
  severity?: string | null;
}

export interface RewriteAutoClaim {
  date?: string | null;
  at_fault: boolean | null;
  description: string;
  source_charge?: "Yes" | "No" | null;
  vehicle_involved?: string | null;
  payments?: Record<string, number | null>;
}

export interface RewriteAutoLapse {
  date?: string | null;
  duration_months?: number | null;
  description?: string | null;
  reinstate_date?: string | null;
}

export interface RewriteAutoDriver {
  vehicle_assignments?:
    | import("@/modules/policy-rewrite/services/autoEditor").AutoDriverAssignment[]
    | null;
  suspensions?: import("@/modules/policy-rewrite/services/autoEditor").AutoDriverSuspension[];
  member_id: number;
  first_name?: string | null;
  last_name?: string | null;
  member_snapshot?: {
    company_name: string | null;
    first_name: string | null;
    last_name: string | null;
    date_of_birth: string | null;
  };
  date_of_birth?: string | null;
  gender?: string | null;
  marital_status?: string | null;
  role?: "principal" | "secondary" | "occasional" | "excluded" | null;
  principal_vehicle_key?: string | null;
  licence_number?: string | null;
  licence_province?: string | null;
  licence_class?: "G" | "G2" | "G1" | "M1" | "M2" | "M" | null;
  g1_date?: string | null;
  g2_date?: string | null;
  g_date?: string | null;
  years_licensed?: number | null;
  drivers_training?: boolean;
  relationship?: string | null;
  convictions?: RewriteAutoConviction[];
  claims?: RewriteAutoClaim[];
  lapses?: RewriteAutoLapse[];
  occupation?: string | null;
  retired?: boolean;
  continuously_insured_since?: string | null;
  current_company_since?: string | null;
  current_carrier?: string | null;
}

export type RewriteAutoRemarksApplicability = "applicable" | "not_applicable";
export type RewriteAutoDiscussionAnswer =
  | "applicable"
  | "accepted"
  | "declined"
  | "does_not_qualify";
export type RewriteAutoDiscussionKey =
  | "collision"
  | "comprehensive"
  | "all_perils"
  | "opcf_43"
  | "loss_of_use"
  | "opcf27"
  | "accident_forgiveness"
  | "conviction_protection"
  | "telematics";
export interface RewriteAutoOtherOperator {
  name?: string | null;
  relationship?: string | null;
  licence_number?: string | null;
  insurance_company?: string | null;
  policy_number?: string | null;
  expiry_date?: string | null;
}
export interface RewriteAutoVehicleRemarks {
  vehicle_key: string;
  pleasure_use?: RewriteAutoRemarksApplicability | null;
  pleasure_reason?: string | null;
  business_use?: RewriteAutoRemarksApplicability | null;
  business_percentage?: number | null;
  business_use_type?: string | null;
  coverage_discussions?: Partial<
    Record<RewriteAutoDiscussionKey, RewriteAutoDiscussionAnswer | null>
  >;
}
export interface RewriteAutoApplicationRemarks {
  underwriter_name?: string | null;
  referral_reason?: string | null;
  account_executive?: string | null;
  bound_date?: string | null;
  bound_time?: string | null;
  insured_relationship?: string | null;
  home_cross_file?: RewriteAutoRemarksApplicability | null;
  home_policy_number?: string | null;
  payment_method?: "full_pay" | "monthly" | null;
  ownership_reviewed?: boolean | null;
  company_approval?: "yes" | "no" | "not_applicable" | null;
  company_approval_explanation?: string | null;
  opcf28a?: RewriteAutoRemarksApplicability | null;
  opcf28a_details?: string | null;
  non_payment_history?: RewriteAutoRemarksApplicability | null;
  non_payment_details?: string | null;
  autoplus_other_operators?: RewriteAutoRemarksApplicability | null;
  autoplus_operators?: RewriteAutoOtherOperator[];
  household_other_operators?: RewriteAutoRemarksApplicability | null;
  household_operators?: RewriteAutoOtherOperator[];
  spouse_unlicensed?: RewriteAutoRemarksApplicability | null;
  spouse_unlicensed_reason?: string | null;
  commercial_ridesharing?: RewriteAutoRemarksApplicability | null;
  commercial_ridesharing_details?: string | null;
  vehicle_records?: RewriteAutoVehicleRemarks[];
}
export type RewriteAutoRemarksPrintSource =
  | { saved_quote: true; version: number }
  | { revision_id: number };

export type RewriteAutoQuoteProposalSource =
  | { saved_quote?: true; version?: number }
  | { revision_id: number };

export interface RewriteAutoQuoteEmailDraft {
  to: string;
  subject: string;
  body: string;
  filename: string;
  insured_name: string;
  quote_ref: string;
}

export type RewriteAutoCvsOperationType =
  | "private_carrier"
  | "contract_carrier"
  | "common_carrier"
  | "artisan"
  | "general_contractor"
  | "road_construction"
  | "courier"
  | "wholesale_delivery"
  | "retail_delivery"
  | "towing"
  | "landscaping_snow"
  | "farm"
  | "leased_to_others"
  | "pickup_customer_goods"
  | "other";

export type RewriteAutoCvsSafetyRating =
  | "satisfactory"
  | "satisfactory_unaudited"
  | "conditional"
  | "unsatisfactory"
  | "not_applicable";

export type RewriteAutoCvsTrailerOwnership = "owned" | "non_owned" | "both";
export type RewriteAutoCvsPermittedDrivers = "employees_only" | "employees_and_family" | "other";

export interface RewriteAutoCvsMountedEquipment {
  description?: string | null;
  ownership?: "owned" | "leased" | null;
  value?: number | string | null;
  opcf_30_excluded?: boolean | null;
}

export interface RewriteAutoCvsFiling {
  auto_no?: string | null;
  jurisdiction?: string | null;
  us_dot_number?: string | null;
  docket_number?: string | null;
  filing_type?: string | null;
  filing_name?: string | null;
}

export interface RewriteAutoCvsNonOwnedVehicle {
  vehicle_type?: string | null;
  avg_count?: number | null;
  avg_value?: number | string | null;
  max_count?: number | null;
  most_expensive_value?: number | string | null;
}

export interface RewriteAutoCommercialVehicleSupplement {
  nature_of_business?: string | null;
  years_in_business?: number | null;
  year_business_started?: number | null;
  ibc_industry_code?: string | null;
  operation_types?: RewriteAutoCvsOperationType[];
  other_operation_details?: string | null;
  cvor_number?: string | null;
  nsc_number?: string | null;
  rin_number?: string | null;
  cvor_safety_rating?: RewriteAutoCvsSafetyRating | null;
  cvor_violation_rate_pct?: number | string | null;
  commodities_hauled?: string | null;
  max_cargo_value?: number | string | null;
  hauling_for_others?: boolean | null;
  hauling_for_others_details?: string | null;
  dangerous_goods?: boolean | null;
  dangerous_goods_details?: string | null;
  explosives_or_radioactive?: boolean | null;
  artisan_sites_per_day?: number | null;
  artisan_pleasure_use?: boolean | null;
  snow_removal?: boolean | null;
  snow_removal_details?: string | null;
  leased_or_rented_to_others?: boolean | null;
  leased_or_rented_details?: string | null;
  garaging_locations?: string | null;
  garaging_location_list?: string[];
  normal_radius_km?: number | null;
  max_radius_km?: number | null;
  pct_trips_within_40km?: number | string | null;
  pct_trips_41_to_80km?: number | string | null;
  pct_trips_81_to_160km?: number | string | null;
  pct_trips_over_160km?: number | string | null;
  us_travel?: boolean | null;
  us_destinations?: string | null;
  us_trips_per_year?: number | null;
  us_max_distance_from_border_km?: number | null;
  us_filing_required?: boolean | null;
  us_dot_or_mc_number?: string | null;
  filings?: RewriteAutoCvsFiling[];
  pulls_trailers?: boolean | null;
  trailer_ownership?: RewriteAutoCvsTrailerOwnership | null;
  trailer_max_tonnage?: number | null;
  trailer_beyond_80km?: boolean | null;
  trailer_train?: boolean | null;
  trailer_details?: string | null;
  mounted_equipment?: RewriteAutoCvsMountedEquipment[];
  permitted_drivers?: RewriteAutoCvsPermittedDrivers | null;
  mvr_checks_performed?: boolean | null;
  driver_control_notes?: string | null;
  liability_assumed_under_contract?: boolean | null;
  needs_opcf_27b?: boolean | null;
  non_owned_auto_exposure?: boolean | null;
  non_owned_auto_details?: string | null;
  non_owned_vehicles?: RewriteAutoCvsNonOwnedVehicle[];
  prior_insurer?: string | null;
  years_continuously_insured?: number | null;
  five_year_loss_summary?: string | null;
  public_transportation?: boolean | null;
  carries_passengers_for_hire?: boolean | null;
  emergency_or_municipal_use?: boolean | null;
  driving_school_use?: boolean | null;
  specialty_use_details?: string | null;
  additional_notes?: string | null;
}

export type RewriteAutoFleetEndorsementBasis =
  | "opcf_21b_blanket"
  | "opcf_21a_monthly_reporting"
  | "scheduled";
export type RewriteAutoFleetAdjustmentBasis =
  | "mileage"
  | "gross_receipts"
  | "payroll"
  | "unit_count"
  | "flat";
export type RewriteAutoFleetDriverReviewFrequency =
  | "annual"
  | "semi_annual"
  | "quarterly"
  | "hire_only"
  | "none";

export interface RewriteAutoFleetLossYear {
  policy_year?: string | null;
  insurer?: string | null;
  power_units?: number | null;
  earned_premium?: number | string | null;
  claims_count?: number | null;
  incurred_losses?: number | string | null;
  notes?: string | null;
}

export interface RewriteAutoFleetSchedule {
  endorsement_basis?: RewriteAutoFleetEndorsementBasis | null;
  fleet_rating_applied?: boolean | null;
  annual_adjustment_basis?: RewriteAutoFleetAdjustmentBasis | null;
  estimated_annual_exposure?: number | string | null;
  deposit_premium_pct?: number | string | null;
  automatic_acquisition_limit?: number | string | null;
  automatic_acquisition_days?: number | null;
  blanket_tpl_limit?: number | string | null;
  blanket_all_perils_deductible?: number | string | null;
  blanket_collision_deductible?: number | string | null;
  blanket_comprehensive_deductible?: number | string | null;
  has_written_safety_program?: boolean | null;
  driver_abstract_review_frequency?: RewriteAutoFleetDriverReviewFrequency | null;
  telematics_or_dashcams?: boolean | null;
  telematics_provider?: string | null;
  maintenance_program?: string | null;
  fleet_manager_name?: string | null;
  fleet_manager_contact?: string | null;
  loss_experience?: RewriteAutoFleetLossYear[];
  notes?: string | null;
}

export interface RewriteAutoContract {
  application_remarks?: RewriteAutoApplicationRemarks;
  commercial_vehicle_supplement?: RewriteAutoCommercialVehicleSupplement;
  fleet_schedule?: RewriteAutoFleetSchedule;
  vehicles: RewriteAutoVehicle[];
  drivers: RewriteAutoDriver[];
}

export interface RewriteAutoImportedDriver {
  key: string;
  firstName: string;
  lastName: string;
  memberId: number | null;
  details: Omit<RewriteAutoDriver, "member_id">;
}

export interface RewriteAutoPdfImport {
  insuredName: string | null;
  carrier: string | null;
  effectiveDate: string | null;
  namedInsuredIds: number[];
  premium: number | null;
  vehicles: RewriteAutoVehicle[];
  drivers: RewriteAutoDriver[];
  unmatchedDrivers: RewriteAutoImportedDriver[];
  warnings: string[];
}

export const REWRITE_AUTO_COVERAGES = [
  ["tpl", "Third-party liability"],
  ["accident_benefits", "Accident benefits"],
  ["dcpd", "Direct compensation property damage"],
  ["uninsured", "Uninsured automobile"],
  ["collision", "Collision"],
  ["comprehensive", "Comprehensive"],
  ["all_perils", "All Perils"],
  ["specified_perils", "Specified Perils"],
  ["loss_of_use", "Loss of use"],
  ["opcf27", "OPCF 27"],
  ["opcf_44", "OPCF 44 – Family Protection"],
  ["opcf_5a", "OPCF 5A – Permission to Rent or Lease"],
  ["opcf_23a", "OPCF 23A – Lienholder Protection"],
  ["opcf_43", "OPCF 43 – Waiver of Depreciation"],
  ["opcf_28a", "OPCF 28A – Excluded Driver"],
  ["conviction_protection", "Conviction Protection"],
  ["accident_forgiveness", "Accident Forgiveness"],
  ["opcf48", "OPCF 48 - Offset Tort Deductibles"],
  ["opcf_19", "OPCF 19 – Limiting the Amount Paid for Loss or Damage"],
  ["opcf_19a", "OPCF 19A – Valued Automobile(s)"],
  ["opcf_21a", "OPCF 21A – Monthly Reporting Basis Fleet"],
  ["opcf_21b", "OPCF 21B – Blanket Basis Fleet"],
  ["opcf_23b", "OPCF 23B – Standard Mortgage Endorsement (Commercial)"],
  ["opcf_25a", "OPCF 25A – Alteration"],
  ["opcf_27b", "OPCF 27B – Business Operations (Non-Owned Auto)"],
  ["opcf_30", "OPCF 30 – Removing Coverage for Attached Machinery"],
  ["opcf_40", "OPCF 40 – Fire & Theft Deductible"],
] as const;
export const REWRITE_LICENCE_CLASSES = ["G", "G1", "G2", "M1", "M2", "M"] as const;
export function isRewriteLicenceClass(
  value: string,
): value is NonNullable<RewriteAutoDriver["licence_class"]> {
  return REWRITE_LICENCE_CLASSES.some((item) => item === value);
}
export interface RewritePolicyInformation {
  mailing_same_as_account: boolean;
  mailing_address1: string | null;
  mailing_address2: string | null;
  mailing_city: string | null;
  mailing_province: string | null;
  mailing_postal_code: string | null;
  risk_same_as_mailing: boolean;
  risk_address1: string | null;
  risk_address2: string | null;
  risk_city: string | null;
  risk_province: string | null;
  risk_postal_code: string | null;
}
export interface RewritePolicyInformationDraft extends RewritePolicyInformation {
  policy_number: string;
  insurance_company_id: number | null;
  start_date: string | null;
  expiry_date: string | null;
  premium: number | null;
  named_insured_ids: number[];
}
export function defaultRewritePolicyInformation(): RewritePolicyInformation {
  return {
    mailing_same_as_account: true,
    mailing_address1: null,
    mailing_address2: null,
    mailing_city: null,
    mailing_province: null,
    mailing_postal_code: null,
    risk_same_as_mailing: true,
    risk_address1: null,
    risk_address2: null,
    risk_city: null,
    risk_province: null,
    risk_postal_code: null,
  };
}
export function rewritePolicyInformationFromDraft(
  draft: RewritePolicyInformationDraft,
): RewritePolicyInformation {
  return {
    mailing_same_as_account: draft.mailing_same_as_account,
    mailing_address1: draft.mailing_address1,
    mailing_address2: draft.mailing_address2,
    mailing_city: draft.mailing_city,
    mailing_province: draft.mailing_province,
    mailing_postal_code: draft.mailing_postal_code,
    risk_same_as_mailing: draft.risk_same_as_mailing,
    risk_address1: draft.risk_address1,
    risk_address2: draft.risk_address2,
    risk_city: draft.risk_city,
    risk_province: draft.risk_province,
    risk_postal_code: draft.risk_postal_code,
  };
}
function numericBreakdown(
  breakdown?: Record<string, number | string | null> | null,
): Record<string, number | null> | null {
  if (!breakdown) return null;
  return Object.fromEntries(
    Object.entries(breakdown).map(([key, value]) => [key, value == null ? null : Number(value)]),
  );
}
export function rewriteCoveragesFromEditor(
  coverages: AutoVehicleCoverage[],
  recorded?: RewriteAutoCoverage[],
): RewriteAutoCoverage[] {
  return coverages.map(({ is_waived, is_unrecorded, id: _id, ...coverage }) => ({
    ...coverage,
    quoted_premium: is_waived ? null : (coverage.quoted_premium ?? null),
    quoted_premium_breakdown: is_waived
      ? null
      : (numericBreakdown(coverage.quoted_premium_breakdown) ?? null),
    endorsements: coverage.endorsements.map((entry) => ({ ...entry })),
    state:
      is_waived &&
      (is_unrecorded ||
        (is_unrecorded !== false &&
          recorded?.some(
            (row) => row.coverage_code === coverage.coverage_code && row.state === "unknown",
          )))
        ? "unknown"
        : is_waived
          ? "excluded"
          : "included",
  }));
}
export function recordedRewriteCoveragesForEditor(
  coverages: RewriteAutoCoverage[],
): AutoVehicleCoverage[] {
  return coverages.map((row) => ({
    coverage_code: row.coverage_code,
    is_waived: row.state !== "included",
    is_unrecorded: row.state === "unknown",
    limit_amount: row.limit_amount == null ? null : Number(row.limit_amount),
    deductible: row.deductible == null ? null : Number(row.deductible),
    quoted_premium: row.quoted_premium == null ? null : Number(row.quoted_premium),
    quoted_premium_breakdown: numericBreakdown(row.quoted_premium_breakdown),
    endorsements: (row.endorsements ?? []).map((entry) => ({
      ...entry,
      code: entry.code ?? "",
      label: entry.label ?? "",
    })),
    notes: row.notes ?? null,
  }));
}
export function rewriteCoveragesForEditor(
  coverages: RewriteAutoCoverage[],
  ownership?: string | null,
): AutoVehicleCoverage[] {
  const defaults = defaultCoverages();
  const result = COVERAGE_META.map((meta) => {
    const stored = coverages.find((coverage) => coverage.coverage_code === meta.code);
    const fallback = defaults.find((coverage) => coverage.coverage_code === meta.code)!;
    return {
      coverage_code: meta.code,
      limit_amount:
        stored?.limit_amount == null ? fallback.limit_amount : Number(stored.limit_amount),
      deductible: stored?.deductible == null ? fallback.deductible : Number(stored.deductible),
      quoted_premium: stored?.quoted_premium == null ? null : Number(stored.quoted_premium),
      quoted_premium_breakdown: numericBreakdown(stored?.quoted_premium_breakdown),
      is_waived:
        stored && stored.state !== "unknown" ? stored.state === "excluded" : fallback.is_waived,
      endorsements: (stored?.endorsements ?? []).map((item) => ({
        ...item,
        code: item.code ?? "",
        label: item.label ?? "",
      })),
      notes:
        meta.code === "accident_benefits"
          ? rewriteAccidentBenefitsNotes(stored?.notes)
          : (stored?.notes ?? fallback.notes ?? null),
    };
  });
  // Older rewrite quotes stored named OPCFs on TPL. Move them to the production rows.
  for (const row of result) {
    row.endorsements = row.endorsements.filter((entry) => {
      const code = entry.code.replace(/^opcf_?/i, "").toLowerCase();
      const target = result.find((candidate) => candidate.coverage_code === `opcf_${code}`);
      if (!target || target === row) return true;
      target.is_waived = false;
      target.endorsements.push(entry);
      const months = coverages
        .flatMap((coverage) => coverage.endorsements ?? [])
        .find((original) => original.code === entry.code)?.months;
      if (months) target.notes = months;
      return false;
    });
  }
  return normalizeCoverages(result, ownership);
}
function rewriteAccidentBenefitsNotes(notes?: string | null) {
  if (!notes) return JSON.stringify(defaultAccidentBenefits());
  try {
    const parsed: unknown = JSON.parse(notes);
    if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) {
      return JSON.stringify({ ...defaultAccidentBenefits(), ...parsed });
    }
  } catch {
    // Keep malformed source data for explicit correction in the shared editor.
  }
  return notes;
}
const normalizedName = (value: string) => value.trim().replace(/\s+/g, " ").toLocaleLowerCase();

export function mapRewriteAutoPdf(
  result: AppliedQuoteResult,
  members: AccountMember[],
): RewriteAutoPdfImport {
  if (!result.vehicles.length && !result.drivers.length) {
    throw new Error("No vehicles or drivers were found. Use an Applied Rating Services quote PDF.");
  }
  const warnings: string[] = [...(result.warnings ?? [])];
  const vehicles = result.vehicles.map((vehicle): RewriteAutoVehicle => {
    const coverages: RewriteAutoCoverage[] = REWRITE_AUTO_COVERAGES.map(([coverage_code]) => ({
      coverage_code,
      state: "unknown",
      limit_amount: null,
      deductible: null,
      quoted_premium: null,
      quoted_premium_breakdown: null,
      endorsements: [],
      notes: null,
    }));
    for (const coverage of vehicle.coverages) {
      const code = coverage.coverage_code === "opcf44" ? "opcf_44" : coverage.coverage_code;
      const target = coverages.find((item) => item.coverage_code === code);
      if (!target) {
        throw new Error(
          `Unsupported imported coverage: ${coverage.coverage_code}. No changes were applied.`,
        );
      }
      target.state = coverage.is_unrecorded
        ? "unknown"
        : coverage.is_waived
          ? "excluded"
          : "included";
      target.limit_amount = coverage.limit_amount ?? null;
      target.deductible = coverage.deductible ?? null;
      target.quoted_premium = coverage.quoted_premium ?? null;
      target.quoted_premium_breakdown = numericBreakdown(coverage.quoted_premium_breakdown);
      target.notes = coverage.notes ?? null;
      for (const endorsement of coverage.endorsements ?? []) {
        if (
          typeof endorsement !== "object" ||
          endorsement === null ||
          Object.values(endorsement).some((value) => typeof value !== "string")
        ) {
          throw new Error(
            "An imported endorsement has an unsupported format. No changes were applied.",
          );
        }
        target.endorsements ??= [];
        target.endorsements.push(
          Object.fromEntries(
            Object.entries(endorsement).map(([key, value]) => [key, String(value)]),
          ),
        );
      }
    }
    return {
      vehicle_key: `vehicle-${crypto.randomUUID()}`,
      year: vehicle.year ?? 0,
      make: vehicle.make ?? "",
      model: vehicle.model ?? "",
      trim: vehicle.trim,
      vin: vehicle.vin,
      use_code: vehicle.use_code,
      km_one_way: vehicle.km_one_way ?? null,
      business_km: vehicle.business_km ?? 0,
      ownership:
        vehicle.ownership === "owned" ||
        vehicle.ownership === "leased" ||
        vehicle.ownership === "financed"
          ? vehicle.ownership
          : null,
      purchase_date: vehicle.purchase_date ?? null,
      purchase_condition:
        vehicle.purchase_condition === "new" || vehicle.purchase_condition === "used"
          ? vehicle.purchase_condition
          : null,
      km_at_purchase: vehicle.km_at_purchase ?? null,
      annual_km: vehicle.annual_km,
      class_rating: vehicle.class_rating,
      liability_star: vehicle.liability_star,
      collision_star: vehicle.collision_star,
      quoted_premium: vehicle.vehicle_premium,
      coverages,
      endorsement_packages: (vehicle.endorsement_packages ?? []).map((pack) => ({
        code: pack.code,
        label: pack.label ?? null,
        items: [...(pack.items ?? [])],
        coverage_codes: [...(pack.coverage_codes ?? [])],
        quoted_premium: pack.quoted_premium == null ? null : Number(pack.quoted_premium),
      })),
    };
  });
  const drivers: RewriteAutoDriver[] = [];
  const unmatchedDrivers: RewriteAutoImportedDriver[] = [];
  const usedMembers = new Set<number>();
  for (const driver of result.drivers) {
    const name = normalizedName(`${driver.first_name} ${driver.last_name}`);
    const matches = members.filter(
      (member) =>
        member.member_type !== "entity" &&
        normalizedName(`${member.first_name ?? ""} ${member.last_name ?? ""}`) === name &&
        (!driver.date_of_birth || !member.dob || driver.date_of_birth === member.dob),
    );
    if (driver.licence_class && !isRewriteLicenceClass(driver.licence_class)) {
      throw new Error(
        `Unsupported licence class for ${name}: ${driver.licence_class}. No changes were applied.`,
      );
    }
    const role =
      driver.role === "principal" ||
      driver.role === "secondary" ||
      driver.role === "excluded" ||
      driver.role === "occasional"
        ? driver.role
        : null;
    const principalVehicles = result.vehicles.flatMap((vehicle, index) =>
      vehicle.driver_roles.some(
        (entry) => normalizedName(entry.name) === name && entry.role === "principal",
      )
        ? [vehicles[index].vehicle_key]
        : [],
    );
    const licenceClass = driver.licence_class;
    const details: Omit<RewriteAutoDriver, "member_id"> = {
      suspensions: driver.suspensions?.map((entry) => ({ ...entry })) ?? [],
      vehicle_assignments: result.vehicles.flatMap((vehicle, index) =>
        vehicle.driver_roles
          .filter((entry) => normalizedName(entry.name) === name)
          .map((entry) => {
            const option = DRIVER_ROLE_OPTIONS.find((option) => option.value === entry.role);
            if (!option)
              throw new Error(
                `Unsupported imported driver role: ${entry.role}. No changes were applied.`,
              );
            return { vehicle_key: vehicles[index]!.vehicle_key, role: option.value };
          }),
      ),
      date_of_birth: driver.date_of_birth,
      gender: driver.gender,
      marital_status: driver.marital_status,
      licence_number: driver.licence_number,
      licence_province: driver.licence_province,
      licence_class: licenceClass && isRewriteLicenceClass(licenceClass) ? licenceClass : null,
      g_date: driver.g_date,
      g2_date: driver.g2_date,
      g1_date: driver.g1_date,
      role,
      occupation: driver.occupation ?? null,
      relationship: driver.relationship ?? null,
      drivers_training: driver.drivers_training ?? false,
      retired: driver.retired ?? false,
      current_carrier: driver.current_carrier ?? null,
      current_company_since: driver.current_company_since ?? null,
      continuously_insured_since: driver.continuously_insured_since ?? null,
      convictions: (driver.convictions ?? []).map((entry) => ({
        date: entry.date ?? null,
        conviction_type: entry.conviction_type ?? "",
        severity: entry.severity ?? null,
        ...(entry.speed_kmh !== undefined ? { speed_kmh: entry.speed_kmh } : {}),
      })),
      claims: (driver.claims ?? []).map((entry) => ({
        date: entry.date ?? null,
        description: entry.description ?? "",
        at_fault: entry.at_fault ?? null,
        ...(entry.source_charge !== undefined ? { source_charge: entry.source_charge } : {}),
        ...(entry.vehicle_involved !== undefined
          ? { vehicle_involved: entry.vehicle_involved }
          : {}),
        ...(entry.payments !== undefined ? { payments: entry.payments } : {}),
      })),
      lapses: (driver.lapses ?? []).map((entry) => ({
        date: entry.date ?? null,
        description: entry.description ?? "",
        duration_months: entry.duration_months ?? null,
        reinstate_date: entry.reinstate_date ?? null,
      })),
      principal_vehicle_key: principalVehicles.length === 1 ? principalVehicles[0] : null,
    };
    if (matches.length === 1 && !usedMembers.has(matches[0].id)) {
      drivers.push({ ...details, member_id: matches[0].id });
      usedMembers.add(matches[0].id);
    } else {
      unmatchedDrivers.push({
        key: crypto.randomUUID(),
        firstName: driver.first_name,
        lastName: driver.last_name,
        memberId: null,
        details,
      });
    }
  }
  const insuredName = result.insured_name;
  const insuredMatches = insuredName
    ? members.filter(
        (member) =>
          ["insured", "entity"].includes(member.member_type) &&
          normalizedName(
            member.company_name || `${member.first_name ?? ""} ${member.last_name ?? ""}`,
          ) === normalizedName(insuredName),
      )
    : [];
  if (result.insured_name && insuredMatches.length !== 1) {
    warnings.push(
      `Confirm named insureds: PDF applicant "${result.insured_name}" does not uniquely match an insured account member.`,
    );
  }
  validateDriverAssignments(
    vehicles.map((vehicle) => ({ vehicle_uuid: vehicle.vehicle_key })),
    [...drivers, ...unmatchedDrivers.map((driver) => driver.details)],
  );
  const premium =
    result.schema_version === 2
      ? (result.premium ?? null)
      : vehicles.length > 0 && result.vehicles.every((vehicle) => vehicle.vehicle_premium != null)
        ? Math.round(
            result.vehicles.reduce((sum, vehicle) => sum + vehicle.vehicle_premium!, 0) * 100,
          ) / 100
        : null;
  if (premium == null)
    warnings.push("A total premium could not be determined. Confirm the quoted premium manually.");
  return {
    insuredName: result.insured_name,
    carrier: result.carrier,
    effectiveDate: result.effective_date,
    namedInsuredIds: insuredMatches.length === 1 ? [insuredMatches[0].id] : [],
    premium,
    vehicles,
    drivers,
    unmatchedDrivers,
    warnings,
  };
}

export interface PolicyRewriteQuoteInput<TContract = RewriteAutoContract> {
  contract_type?: "commercial";
  insurance_company_id: number;
  line_of_business_id: number;
  commission_agreement_id: number;
  start_date: string;
  expiry_date: string;
  named_insured_ids: number[];
  contract_data: TContract;
  policy_information?: RewritePolicyInformation;
  policy_number?: string | null;
  premium?: number | string | null;
  statement_month?: string | null;
  notes?: string | null;
}

export interface PolicyRewriteTransaction {
  id: number;
  transaction_type: "NBS" | "RWL";
  effective_date: string;
  premium: number;
  statement_month: string | null;
  status: "pending" | "confirmed";
  gross_commission: number | null;
  brokerage_amount: number | null;
  branch_amount: number | null;
  agent_amount: number | null;
  insurer_rate?: string;
  reconciled?: boolean;
}

export interface RewriteCorrectionTransaction {
  id: number;
  ledger: "policy" | "lifecycle";
  transaction_type: string;
  effective_date: string;
  premium: string | null;
  statement_month: string | null;
  status: "pending" | "confirmed";
  agreement_snapshot: PolicyRewriteQuote["commission_basis"];
  gross_commission: string | null;
  brokerage_amount: string | null;
  branch_amount: string | null;
  agent_amount: string | null;
  reconciled: boolean;
  reconciled_at: string | null;
  reconciled_by: number | null;
  source: { ledger: "policy" | "lifecycle"; id: number } | null;
}

export interface RewriteCorrectionAgreementOption {
  id: number;
  insurance_company_id: number;
  insurance_company_name: string | null;
  line_of_business_id: number;
  label: string | null;
  commission_rate: string;
  transaction_types: string | null;
  effective_date: string | null;
  end_date: string | null;
}

export interface RewriteCorrectionContext {
  version: number;
  policy_number: string | null;
  transactions: RewriteCorrectionTransaction[];
  draft_renewals: Array<{
    id: number;
    version: number;
    policy_number: string | null;
    start_date: string;
  }>;
  insurer_agreements?: RewriteCorrectionAgreementOption[];
}

export interface RewriteTransactionEdit {
  version: number;
  premium: number | null;
  statement_month: string | null;
  commission_agreement_id: number | null;
  reason: string;
  clear_reconciliation: boolean;
}

export interface PolicyRewriteQuote<TContract = RewriteAutoContract> {
  opening_type?: "NBS" | "RWL";
  renewal_of_id?: number | null;
  insurer_issued_at?: string | null;
  import_source?: "legacy_import" | null;
  opening_premium_unrecorded?: boolean;
  assets_unrecorded?: boolean;
  is_historical_stub?: boolean;
  recorded_status?: "quote" | "issued" | "withdrawn" | "cancelled";
  term_state?: "quote" | "withdrawn" | "expired" | "cancelled" | "future" | "in_force";
  in_force?: boolean;
  cancellation_effective_at?: string | null;
  financial_summary?: {
    premium_complete: boolean;
    net_term_premium: number | null;
    pending_transactions: number;
  };
  policy_information?: RewritePolicyInformation;
  id: number;
  version: number;
  client_customer_code: string;
  status: "quote" | "issued" | "withdrawn";
  policy_number: string | null;
  insurance_company_id: number;
  insurance_company_name: string;
  line_of_business_id: number;
  line_of_business_name: string;
  coverage_type?: string;
  contract_type?: "auto" | "home" | "template" | "form" | "commercial" | "garage_auto";
  broker_information?: RewriteBrokerInformation;
  contract_warnings?: string[];
  line_of_business_segment?: "personal" | "commercial" | null;
  commission_agreement_id: number;
  brokerage_branch_agreement_id: number | null;
  user_commission_agreement_id: number | null;
  brokerage_id: number;
  branch_id: number;
  writing_user_id: number;
  start_date: string;
  expiry_date: string;
  premium: number | null;
  statement_month: string | null;
  named_insureds: Array<{
    member_id: number;
    company_name: string | null;
    first_name: string | null;
    last_name: string | null;
    date_of_birth: string | null;
  }>;
  contract_data: TContract;
  commission_basis: {
    company: { id: number; name: string; rate: string; label: string | null };
    line_of_business: { id: number; name: string };
    brokerage: { agreement_id: number | null; id: number; percentage: string };
    branch: { id: number; percentage: string };
    agent: {
      agreement_id: number | null;
      id: number;
      percentage: string;
      allow_chargeback: boolean;
    };
    transaction_type: "NBS" | "RWL";
    effective_date: string;
  };
  notes: string | null;
  issued_at: string | null;
  created_at: string | null;
  updated_at: string | null;
  transaction: PolicyRewriteTransaction | null;
}

export type PolicyRewriteLineQuote = PolicyRewriteQuote<
  RewriteAutoContract | Record<string, unknown>
>;

export interface RewriteContractSnapshot<TContract = RewriteAutoContract> {
  document_details?: {
    account_primary_phone?: string | null;
    broker_information?: RewriteBrokerInformation;
  };
  _change?: {
    id: number;
    effective_at: string;
    premium: string | null;
    notes: string | null;
    source_change_id: number | null;
  };
  quote_id: number;
  policy_number: string | null;
  insurance_company_id: number;
  line_of_business_id: number;
  start_date: string;
  expiry_date: string;
  premium: string | null;
  statement_month: string | null;
  named_insureds: PolicyRewriteQuote["named_insureds"];
  contract_data: TContract;
  policy_information: Partial<RewritePolicyInformation>;
  resolved_addresses?: {
    mailing: Record<string, string | null>;
    risk: Record<string, string | null>;
  };
  commission_basis: PolicyRewriteQuote["commission_basis"];
}

export interface PolicyRewriteRevision<TContract = RewriteAutoContract> {
  id: number;
  quote_version: number;
  revision_type:
    | "review"
    | "issue"
    | "change_review"
    | "change_issue"
    | "asset_baseline"
    | "asset_edit";
  change_id?: number | null;
  change_status?: "draft" | "issued" | "reversed" | "withdrawn" | null;
  created_at: string;
  created_by_user_id: number | null;
  contract_snapshot: RewriteContractSnapshot<TContract>;
}

export interface PolicyRewriteRevisionDetail<TContract = RewriteAutoContract> {
  quote_id: number;
  version: number;
  policy_number?: string | null;
  status: "quote" | "issued" | "withdrawn";
  is_historical_stub?: boolean;
  opening_premium_unrecorded?: boolean;
  issued_at: string | null;
  transaction: PolicyRewriteTransaction | null;
  revisions: PolicyRewriteRevision<TContract>[];
}

export interface PolicyRewriteFinancialResult {
  quote_id: number;
  version: number;
  transaction: PolicyRewriteTransaction;
}

export interface PolicyRewriteIssueFinancials {
  statement_month: string;
}

export interface PolicyRewriteChangeTransaction extends Omit<
  PolicyRewriteTransaction,
  "transaction_type" | "premium"
> {
  transaction_type: "PCH" | "PCH_REV";
  premium: number | null;
  reversal_of_id: number | null;
}
export interface PolicyRewriteChange<TContract = RewriteAutoContract> {
  id: number;
  status: "draft" | "issued" | "reversed" | "withdrawn";
  source_change_id: number | null;
  effective_at: string;
  premium: number | null;
  notes: string | null;
  contract_snapshot: RewriteContractSnapshot<TContract>;
  created_at: string;
  issued_at: string | null;
  bound_at: string | null;
  reversed_at: string | null;
  reviewed: boolean;
  transactions: PolicyRewriteChangeTransaction[];
}
export interface PolicyRewriteChanges<TContract = RewriteAutoContract> {
  quote_id: number;
  version: number;
  latest_change_id: number | null;
  latest_contract: RewriteContractSnapshot<TContract>;
  opening_contract: RewriteContractSnapshot<TContract>;
  applicable_contract: RewriteContractSnapshot<TContract>;
  as_of: string;
  net_term_premium: number | null;
  premium_complete: boolean;
  changes: PolicyRewriteChange<TContract>[];
}
export interface PolicyRewriteChangeInput<TContract = RewriteAutoContract> {
  version: number;
  effective_at: string;
  named_insured_ids: number[];
  contract_data: TContract;
  policy_information: RewritePolicyInformation;
  premium: number | null;
  notes: string | null;
}
export interface PolicyRewriteChangeLetters {
  generated: { template_id: number; name: string; document_id: number }[];
  skipped: { template_id: number; name: string; reason: "requires_inputs" | "time_limit" }[];
  failed: { template_id: number | null; name: string | null; message: string }[];
}
export interface PolicyRewriteChangeResult<TContract = RewriteAutoContract> {
  version: number;
  change: PolicyRewriteChange<TContract>;
  // Present only on an issue that was allowed to generate change letters.
  documents?: PolicyRewriteChangeLetters;
}

export interface RewriteLifecycleTransaction extends Omit<
  PolicyRewriteTransaction,
  "transaction_type" | "premium"
> {
  transaction_type: "XLC" | "XLC_REV" | "PCH_VOID" | "PCH_RESTORE" | "ADJ";
  premium: number | null;
  cancellation_id: number;
  original_change_transaction_id: number | null;
  renewal_transaction_id: number | null;
  inverse_of_id: number | null;
  adjustment_of_id: number | null;
  reason: string | null;
}
export interface RewriteCancellation {
  id: number;
  cancellation_type: "ordinary" | "renewal";
  effective_at: string;
  bound_at: string;
  reason: string | null;
  restored_at: string | null;
  restoration_type: "rescind" | "reinstate" | null;
  affected_change_ids: number[];
  invalidated_draft_ids: number[];
}
export interface RewriteCancellationActiveCertificate {
  id: number;
  holder_name: string;
  additional_insured_name?: string | null;
  cancellation_notice_days?: string | null;
  description_line1?: string | null;
  delivery_email?: string | null;
  sent_at?: string | null;
  issued_at?: string | null;
}
export interface RewriteCancellationHistory {
  quote_id: number;
  version: number;
  recorded_status: "issued" | "cancelled";
  term_state: NonNullable<PolicyRewriteQuote["term_state"]>;
  in_force: boolean;
  net_term_premium: number | null;
  premium_complete: boolean;
  pending_transactions: number;
  cancellations: RewriteCancellation[];
  transactions: RewriteLifecycleTransaction[];
  active_certificates?: RewriteCancellationActiveCertificate[];
}
export interface RewriteCancellationPreview {
  version: number;
  effective_at: string;
  premium?: number;
  opening_transaction?: PolicyRewriteTransaction;
  affected_change_ids: number[];
  financial_impacts: Array<{ change_id: number; transaction: PolicyRewriteChangeTransaction }>;
  active_certificates?: RewriteCancellationActiveCertificate[];
}
export interface RewriteCancellationInput {
  version: number;
  affected_change_ids: number[];
  financials: PolicyRewriteIssueFinancials | null;
  reason?: string | null;
}
export interface RewriteRenewalOptions {
  version?: number;
  selected_agreement_id?: number | null;
  issuance_available_from?: string;
  can_issue?: boolean;
  start_date: string;
  policy_number: string;
  insurer_agreement_date: string;
  agreements: Array<{
    id: number;
    eligible: boolean;
    eligibility_error?: string;
    commission_basis?: PolicyRewriteQuote["commission_basis"];
  }>;
}

type ApiEnvelope<T> = { success: boolean; data: T };

export const policyRewriteApi = {
  async correctionContext(
    customerCode: string,
    quoteId: number,
  ): Promise<RewriteCorrectionContext> {
    const response = await api.get<ApiEnvelope<RewriteCorrectionContext>>(
      `/accounts/${customerCode}/policy-rewrite/quotes/${quoteId}/corrections`,
    );
    return response.data.data;
  },

  async editTransaction(
    customerCode: string,
    quoteId: number,
    ledger: "policy" | "lifecycle",
    transactionId: number,
    payload: RewriteTransactionEdit,
  ): Promise<{ version: number }> {
    const response = await api.patch<ApiEnvelope<{ version: number }>>(
      `/accounts/${customerCode}/policy-rewrite/quotes/${quoteId}/transactions/${ledger}/${transactionId}`,
      payload,
    );
    return response.data.data;
  },

  async editPolicyNumber(
    customerCode: string,
    quoteId: number,
    payload: {
      version: number;
      policy_number: string;
      reason: string;
      draft_renewals: Array<{ id: number; version: number }>;
    },
  ): Promise<{ version: number }> {
    const response = await api.patch<ApiEnvelope<{ version: number }>>(
      `/accounts/${customerCode}/policy-rewrite/quotes/${quoteId}/policy-number`,
      payload,
    );
    return response.data.data;
  },

  async downloadAutoRemarks(
    customerCode: string,
    quoteId: number,
    source: RewriteAutoRemarksPrintSource,
  ): Promise<Blob> {
    const response = await api.get<Blob>(
      `/accounts/${encodeURIComponent(customerCode)}/policy-rewrite/quotes/${quoteId}/auto-remarks`,
      { params: source, responseType: "blob" },
    );
    return response.data;
  },

  async downloadAutoQuoteProposal(
    customerCode: string,
    quoteId: number,
    source?: RewriteAutoQuoteProposalSource,
  ): Promise<{ blob: Blob; filename: string }> {
    const response = await api.get<Blob>(
      `/accounts/${encodeURIComponent(customerCode)}/policy-rewrite/quotes/${quoteId}/auto-quote-proposal`,
      { params: source, responseType: "blob" },
    );
    const disposition = String(response.headers?.["content-disposition"] ?? "");
    const match = /filename\*?=(?:UTF-8''|")?([^";\r\n]+)"?/i.exec(disposition);
    let filename = `Auto Quote Proposal - Quote ${quoteId}.pdf`;
    if (match?.[1]) {
      try {
        filename = decodeURIComponent(match[1].trim());
      } catch {
        filename = match[1].trim();
      }
    }
    return { blob: response.data, filename };
  },

  async getAutoQuoteProposalEmailDraft(
    customerCode: string,
    quoteId: number,
    source?: RewriteAutoQuoteProposalSource,
  ): Promise<RewriteAutoQuoteEmailDraft> {
    const response = await api.get<ApiEnvelope<RewriteAutoQuoteEmailDraft>>(
      `/accounts/${encodeURIComponent(customerCode)}/policy-rewrite/quotes/${quoteId}/auto-quote-proposal/email-draft`,
      { params: source },
    );
    return response.data.data;
  },

  async downloadHomeQuoteProposal(
    customerCode: string,
    quoteId: number,
    source?: RewriteAutoQuoteProposalSource,
  ): Promise<{ blob: Blob; filename: string }> {
    const response = await api.get<Blob>(
      `/accounts/${encodeURIComponent(customerCode)}/policy-rewrite/quotes/${quoteId}/home-quote-proposal`,
      { params: source, responseType: "blob" },
    );
    const disposition = String(response.headers?.["content-disposition"] ?? "");
    const match = /filename\*?=(?:UTF-8''|")?([^";\r\n]+)"?/i.exec(disposition);
    let filename = `Home Quote Proposal - Quote ${quoteId}.pdf`;
    if (match?.[1]) {
      try {
        filename = decodeURIComponent(match[1].trim());
      } catch {
        filename = match[1].trim();
      }
    }
    return { blob: response.data, filename };
  },

  async getHomeQuoteProposalEmailDraft(
    customerCode: string,
    quoteId: number,
    source?: RewriteAutoQuoteProposalSource,
  ): Promise<RewriteAutoQuoteEmailDraft> {
    const response = await api.get<ApiEnvelope<RewriteAutoQuoteEmailDraft>>(
      `/accounts/${encodeURIComponent(customerCode)}/policy-rewrite/quotes/${quoteId}/home-quote-proposal/email-draft`,
      { params: source },
    );
    return response.data.data;
  },
  async listChanges<TContract = RewriteAutoContract>(
    customerCode: string,
    quoteId: number,
  ): Promise<PolicyRewriteChanges<TContract>> {
    const response = await api.get<ApiEnvelope<PolicyRewriteChanges<TContract>>>(
      `/accounts/${customerCode}/policy-rewrite/quotes/${quoteId}/changes`,
    );
    return response.data.data;
  },
  async startChange<TContract = RewriteAutoContract>(
    customerCode: string,
    quoteId: number,
    version: number,
    effectiveAt: string,
  ): Promise<PolicyRewriteChangeResult<TContract>> {
    const response = await api.post<ApiEnvelope<PolicyRewriteChangeResult<TContract>>>(
      `/accounts/${customerCode}/policy-rewrite/quotes/${quoteId}/changes`,
      { version, effective_at: effectiveAt },
    );
    return response.data.data;
  },
  async updateChange<TContract = RewriteAutoContract>(
    customerCode: string,
    quoteId: number,
    changeId: number,
    payload: PolicyRewriteChangeInput<TContract>,
  ): Promise<PolicyRewriteChangeResult<TContract>> {
    const response = await api.put<ApiEnvelope<PolicyRewriteChangeResult<TContract>>>(
      `/accounts/${customerCode}/policy-rewrite/quotes/${quoteId}/changes/${changeId}`,
      payload,
    );
    return response.data.data;
  },
  async commandChange<TContract = RewriteAutoContract>(
    customerCode: string,
    quoteId: number,
    changeId: number,
    action: "review" | "issue" | "reverse" | "withdraw",
    payload: {
      version: number;
      financials?: PolicyRewriteIssueFinancials | null;
      bound_at?: string | null;
      generate_change_letter?: boolean;
    },
  ): Promise<PolicyRewriteChangeResult<TContract>> {
    const response = await api.post<ApiEnvelope<PolicyRewriteChangeResult<TContract>>>(
      `/accounts/${customerCode}/policy-rewrite/quotes/${quoteId}/changes/${changeId}/${action}`,
      payload,
    );
    return response.data.data;
  },
  async finalizeChangeTransaction(
    customerCode: string,
    quoteId: number,
    transactionId: number,
    payload: { version: number; premium: number; statement_month: string },
  ): Promise<{ version: number; transaction: PolicyRewriteChangeTransaction }> {
    const response = await api.post<
      ApiEnvelope<{ version: number; transaction: PolicyRewriteChangeTransaction }>
    >(
      `/accounts/${customerCode}/policy-rewrite/quotes/${quoteId}/changes/transactions/${transactionId}/finalize`,
      payload,
    );
    return response.data.data;
  },
  async listRenewals<TContract = RewriteAutoContract | Record<string, unknown>>(
    customerCode: string,
    quoteId: number,
  ): Promise<{
    version: number;
    renewals: Array<PolicyRewriteQuote<TContract> & { source_stale?: boolean }>;
  }> {
    const response = await api.get<
      ApiEnvelope<{
        version: number;
        renewals: Array<PolicyRewriteQuote<TContract> & { source_stale?: boolean }>;
      }>
    >(`/accounts/${customerCode}/policy-rewrite/quotes/${quoteId}/renewals`);
    return response.data.data;
  },
  async renewalOptions(
    customerCode: string,
    quoteId: number,
    insurerIssuedAt?: string,
  ): Promise<RewriteRenewalOptions> {
    const response = await api.get<ApiEnvelope<RewriteRenewalOptions>>(
      `/accounts/${customerCode}/policy-rewrite/quotes/${quoteId}/renewals/options`,
      insurerIssuedAt ? { params: { insurer_issued_at: insurerIssuedAt } } : undefined,
    );
    return response.data.data;
  },
  async createRenewal<TContract = RewriteAutoContract>(
    customerCode: string,
    quoteId: number,
    payload: {
      version: number;
      insurer_issued_at?: string;
      commission_agreement_id?: number;
      expiry_date: string;
      premium: number;
    },
  ): Promise<{ version: number; renewal: PolicyRewriteQuote<TContract> }> {
    const response = await api.post<
      ApiEnvelope<{ version: number; renewal: PolicyRewriteQuote<TContract> }>
    >(`/accounts/${customerCode}/policy-rewrite/quotes/${quoteId}/renewals`, payload);
    return response.data.data;
  },
  async issueRenewal<TContract = RewriteAutoContract>(
    customerCode: string,
    quoteId: number,
    payload: {
      version: number;
      insurer_issued_at?: string;
      commission_agreement_id?: number;
      expiry_date: string;
      premium: number;
      financials: PolicyRewriteIssueFinancials | null;
    },
  ): Promise<{ version: number; renewal: PolicyRewriteQuote<TContract> }> {
    const response = await api.post<
      ApiEnvelope<{ version: number; renewal: PolicyRewriteQuote<TContract> }>
    >(`/accounts/${customerCode}/policy-rewrite/quotes/${quoteId}/renewals/issue`, payload);
    return response.data.data;
  },
  async listAutoCancellations(
    customerCode: string,
    quoteId: number,
  ): Promise<RewriteCancellationHistory> {
    const response = await api.get<ApiEnvelope<RewriteCancellationHistory>>(
      `/accounts/${customerCode}/policy-rewrite/quotes/${quoteId}/cancellations`,
    );
    return response.data.data;
  },
  async previewAutoCancellation(
    customerCode: string,
    quoteId: number,
    payload: { version: number; effective_at?: string },
    renewal: boolean,
  ): Promise<RewriteCancellationPreview> {
    const response = await api.post<ApiEnvelope<RewriteCancellationPreview>>(
      `/accounts/${customerCode}/policy-rewrite/quotes/${quoteId}/${renewal ? "renewal-cancellation" : "cancellations"}/preview`,
      payload,
    );
    return response.data.data;
  },
  async cancelAutoPolicy(
    customerCode: string,
    quoteId: number,
    payload:
      | RewriteCancellationInput
      | (RewriteCancellationInput & { effective_at: string; premium: number | null }),
    renewal: boolean,
  ): Promise<RewriteCancellationHistory> {
    const response = await api.post<ApiEnvelope<RewriteCancellationHistory>>(
      `/accounts/${customerCode}/policy-rewrite/quotes/${quoteId}/${renewal ? "renewal-cancellation" : "cancellations"}`,
      payload,
    );
    return response.data.data;
  },
  async restoreAutoCancellation(
    customerCode: string,
    quoteId: number,
    cancellationId: number,
    payload: {
      version: number;
      action: "rescind" | "reinstate";
      financials: PolicyRewriteIssueFinancials | null;
    },
  ): Promise<RewriteCancellationHistory> {
    const response = await api.post<ApiEnvelope<RewriteCancellationHistory>>(
      `/accounts/${customerCode}/policy-rewrite/quotes/${quoteId}/cancellations/${cancellationId}/restore`,
      payload,
    );
    return response.data.data;
  },
  async finalizeAutoLifecycleTransaction(
    customerCode: string,
    quoteId: number,
    transactionId: number,
    payload: { version: number; premium: number; statement_month: string },
  ): Promise<RewriteCancellationHistory> {
    const response = await api.post<ApiEnvelope<RewriteCancellationHistory>>(
      `/accounts/${customerCode}/policy-rewrite/quotes/${quoteId}/cancellations/transactions/${transactionId}/finalize`,
      payload,
    );
    return response.data.data;
  },
  async adjustAutoLifecycleTransaction(
    customerCode: string,
    quoteId: number,
    transactionId: number,
    payload: {
      version: number;
      premium: number;
      reason: string;
      financials: PolicyRewriteIssueFinancials | null;
    },
  ): Promise<RewriteCancellationHistory> {
    const response = await api.post<ApiEnvelope<RewriteCancellationHistory>>(
      `/accounts/${customerCode}/policy-rewrite/quotes/${quoteId}/cancellations/transactions/${transactionId}/adjust`,
      payload,
    );
    return response.data.data;
  },
  async autoRenewalOptions(
    customerCode: string,
    quoteId: number,
    insurerIssuedAt?: string,
  ): Promise<RewriteRenewalOptions> {
    const response = await api.get<ApiEnvelope<RewriteRenewalOptions>>(
      `/accounts/${customerCode}/policy-rewrite/quotes/${quoteId}/renewals/options`,
      insurerIssuedAt ? { params: { insurer_issued_at: insurerIssuedAt } } : undefined,
    );
    return response.data.data;
  },
  async createAutoRenewal(
    customerCode: string,
    quoteId: number,
    payload: {
      version: number;
      insurer_issued_at?: string;
      commission_agreement_id?: number;
      expiry_date: string;
      premium: number;
    },
  ): Promise<{ version: number; renewal: PolicyRewriteQuote }> {
    const response = await api.post<ApiEnvelope<{ version: number; renewal: PolicyRewriteQuote }>>(
      `/accounts/${customerCode}/policy-rewrite/quotes/${quoteId}/renewals`,
      payload,
    );
    return response.data.data;
  },
  async renewAutoPolicy(
    customerCode: string,
    quoteId: number,
    payload: {
      version: number;
      insurer_issued_at?: string;
      commission_agreement_id?: number;
      expiry_date: string;
      premium: number;
      financials: PolicyRewriteIssueFinancials | null;
    },
  ): Promise<{ version: number; renewal: PolicyRewriteQuote }> {
    const response = await api.post<ApiEnvelope<{ version: number; renewal: PolicyRewriteQuote }>>(
      `/accounts/${customerCode}/policy-rewrite/quotes/${quoteId}/renewals/issue`,
      payload,
    );
    return response.data.data;
  },
  async listAutoChanges(customerCode: string, quoteId: number): Promise<PolicyRewriteChanges> {
    const response = await api.get<ApiEnvelope<PolicyRewriteChanges>>(
      `/accounts/${customerCode}/policy-rewrite/quotes/${quoteId}/changes`,
    );
    return response.data.data;
  },
  async startAutoChange(
    customerCode: string,
    quoteId: number,
    version: number,
    effectiveAt: string,
  ): Promise<PolicyRewriteChangeResult> {
    const response = await api.post<ApiEnvelope<PolicyRewriteChangeResult>>(
      `/accounts/${customerCode}/policy-rewrite/quotes/${quoteId}/changes`,
      { version, effective_at: effectiveAt },
    );
    return response.data.data;
  },
  async updateAutoChange(
    customerCode: string,
    quoteId: number,
    changeId: number,
    payload: PolicyRewriteChangeInput,
  ): Promise<PolicyRewriteChangeResult> {
    const response = await api.put<ApiEnvelope<PolicyRewriteChangeResult>>(
      `/accounts/${customerCode}/policy-rewrite/quotes/${quoteId}/changes/${changeId}`,
      payload,
    );
    return response.data.data;
  },
  async commandAutoChange(
    customerCode: string,
    quoteId: number,
    changeId: number,
    action: "review" | "issue" | "reverse" | "withdraw",
    payload: {
      version: number;
      financials?: PolicyRewriteIssueFinancials | null;
      bound_at?: string | null;
    },
  ): Promise<PolicyRewriteChangeResult> {
    const response = await api.post<ApiEnvelope<PolicyRewriteChangeResult>>(
      `/accounts/${customerCode}/policy-rewrite/quotes/${quoteId}/changes/${changeId}/${action}`,
      payload,
    );
    return response.data.data;
  },
  async finalizeAutoChangeTransaction(
    customerCode: string,
    quoteId: number,
    transactionId: number,
    payload: { version: number; premium: number; statement_month: string },
  ): Promise<{ version: number; transaction: PolicyRewriteChangeTransaction }> {
    const response = await api.post<
      ApiEnvelope<{ version: number; transaction: PolicyRewriteChangeTransaction }>
    >(
      `/accounts/${customerCode}/policy-rewrite/quotes/${quoteId}/changes/transactions/${transactionId}/finalize`,
      payload,
    );
    return response.data.data;
  },
  // The existing endpoint only extracts PDF data; it does not create legacy records.
  parseAutoQuotePdf(file: File): Promise<AppliedQuoteResult> {
    return autoReferenceApi.parseQuote(file);
  },
  async quoteOptions(
    customerCode: string,
    startDate: string,
    coverageType: "auto" | "home" | "template" | "form" | "commercial" | "garage_auto",
  ): Promise<PolicyRewriteQuoteOptions> {
    const response = await api.get<ApiEnvelope<PolicyRewriteQuoteOptions>>(
      `/accounts/${customerCode}/policy-rewrite/quote-options`,
      { params: { start_date: startDate, coverage_type: coverageType } },
    );
    return response.data.data;
  },

  async listQuotes(
    customerCode: string,
    coverageType?: "auto" | "home" | "template" | "form" | "commercial" | "garage_auto",
  ): Promise<PolicyRewriteLineQuote[]> {
    const path = `/accounts/${customerCode}/policy-rewrite/quotes`;
    const response = coverageType
      ? await api.get<ApiEnvelope<PolicyRewriteLineQuote[]>>(path, {
          params: { coverage_type: coverageType },
        })
      : await api.get<ApiEnvelope<PolicyRewriteLineQuote[]>>(path);
    return response.data.data;
  },

  async getQuote<TContract = Record<string, unknown>>(
    customerCode: string,
    quoteId: number,
  ): Promise<PolicyRewriteQuote<TContract>> {
    const response = await api.get<ApiEnvelope<PolicyRewriteQuote<TContract>>>(
      `/accounts/${customerCode}/policy-rewrite/quotes/${quoteId}`,
    );
    return response.data.data;
  },
  async getLineCoverageForm(
    customerCode: string,
    lineOfBusinessId: number,
  ): Promise<PolicyRewriteFormBundle> {
    const response = await api.get<ApiEnvelope<PolicyRewriteFormBundle>>(
      `/accounts/${customerCode}/policy-rewrite/lines/${lineOfBusinessId}/coverage-form`,
    );
    return response.data.data;
  },
  async getQuoteCoverageForm(quoteId: number): Promise<PolicyRewriteFormBundle> {
    const response = await api.get<ApiEnvelope<PolicyRewriteFormBundle>>(
      `/policy-rewrite/quotes/${quoteId}/coverage-form`,
    );
    return response.data.data;
  },
  async correctAssets<TContract = Record<string, unknown>>(
    customerCode: string,
    quoteId: number,
    payload: { version: number; contract_data: TContract },
  ): Promise<{
    quote: PolicyRewriteQuote<TContract>;
    revision_type: "asset_baseline" | "asset_edit";
  }> {
    const response = await api.put<
      ApiEnvelope<{
        quote: PolicyRewriteQuote<TContract>;
        revision_type: "asset_baseline" | "asset_edit";
      }>
    >(`/accounts/${customerCode}/policy-rewrite/quotes/${quoteId}/assets`, payload);
    return response.data.data;
  },
  async convertContractType<TContract = Record<string, unknown>>(
    customerCode: string,
    quoteId: number,
    payload: { version: number; target_contract_type: "garage_auto" },
  ): Promise<{
    quote: PolicyRewriteQuote<TContract>;
    revision_id?: number | null;
  }> {
    const response = await api.post<
      ApiEnvelope<{
        quote: PolicyRewriteQuote<TContract>;
        revision_id?: number | null;
      }>
    >(`/accounts/${customerCode}/policy-rewrite/quotes/${quoteId}/convert-contract-type`, payload);
    return response.data.data;
  },

  async getRevisions<TContract = Record<string, unknown>>(
    customerCode: string,
    quoteId: number,
  ): Promise<PolicyRewriteRevisionDetail<TContract>> {
    const response = await api.get<ApiEnvelope<PolicyRewriteRevisionDetail<TContract>>>(
      `/accounts/${customerCode}/policy-rewrite/quotes/${quoteId}/revisions`,
    );
    return response.data.data;
  },

  async createQuote<TContract>(
    customerCode: string,
    payload: PolicyRewriteQuoteInput<TContract>,
  ): Promise<PolicyRewriteQuote<TContract>> {
    const response = await api.post<ApiEnvelope<PolicyRewriteQuote<TContract>>>(
      `/accounts/${customerCode}/policy-rewrite/quotes`,
      payload,
    );
    return response.data.data;
  },

  async updateQuote<TContract>(
    customerCode: string,
    quoteId: number,
    payload: PolicyRewriteQuoteInput<TContract> & { version: number },
  ): Promise<PolicyRewriteQuote<TContract>> {
    const response = await api.put<ApiEnvelope<PolicyRewriteQuote<TContract>>>(
      `/accounts/${customerCode}/policy-rewrite/quotes/${quoteId}`,
      payload,
    );
    return response.data.data;
  },

  async withdrawQuote(
    customerCode: string,
    quoteId: number,
    version: number,
  ): Promise<PolicyRewriteLineQuote> {
    const response = await api.post<ApiEnvelope<{ quote: PolicyRewriteLineQuote }>>(
      `/accounts/${customerCode}/policy-rewrite/quotes/${quoteId}/withdraw`,
      { version },
    );
    return response.data.data.quote;
  },

  async reviewQuote(customerCode: string, quoteId: number, version: number): Promise<void> {
    await api.post(`/accounts/${customerCode}/policy-rewrite/quotes/${quoteId}/review`, {
      version,
    });
  },

  async issueQuote(
    customerCode: string,
    quoteId: number,
    version: number,
    financials?: PolicyRewriteIssueFinancials | null,
  ): Promise<PolicyRewriteLineQuote> {
    const response = await api.post<ApiEnvelope<PolicyRewriteLineQuote>>(
      `/accounts/${customerCode}/policy-rewrite/quotes/${quoteId}/issue`,
      { version, ...(financials === undefined ? {} : { financials }) },
    );
    return response.data.data;
  },

  async listAutoQuotes(customerCode: string): Promise<PolicyRewriteQuote[]> {
    const response = await api.get<ApiEnvelope<PolicyRewriteQuote[]>>(
      `/accounts/${customerCode}/policy-rewrite/quotes`,
      { params: { coverage_type: "auto" } },
    );
    return response.data.data;
  },

  async getAutoQuote(customerCode: string, quoteId: number): Promise<PolicyRewriteQuote> {
    const response = await api.get<ApiEnvelope<PolicyRewriteQuote>>(
      `/accounts/${customerCode}/policy-rewrite/quotes/${quoteId}`,
    );
    return response.data.data;
  },

  async getAutoRevisions(
    customerCode: string,
    quoteId: number,
  ): Promise<PolicyRewriteRevisionDetail> {
    const response = await api.get<ApiEnvelope<PolicyRewriteRevisionDetail>>(
      `/accounts/${customerCode}/policy-rewrite/quotes/${quoteId}/revisions`,
    );
    return response.data.data;
  },

  async createAutoQuote(
    customerCode: string,
    payload: PolicyRewriteQuoteInput,
  ): Promise<PolicyRewriteQuote> {
    const response = await api.post<ApiEnvelope<PolicyRewriteQuote>>(
      `/accounts/${customerCode}/policy-rewrite/quotes`,
      payload,
    );
    return response.data.data;
  },

  async updateAutoQuote(
    customerCode: string,
    quoteId: number,
    payload: PolicyRewriteQuoteInput & { version: number },
  ): Promise<PolicyRewriteQuote> {
    const response = await api.put<ApiEnvelope<PolicyRewriteQuote>>(
      `/accounts/${customerCode}/policy-rewrite/quotes/${quoteId}`,
      payload,
    );
    return response.data.data;
  },

  async withdrawAutoQuote(
    customerCode: string,
    quoteId: number,
    version: number,
  ): Promise<PolicyRewriteQuote> {
    const response = await api.post<ApiEnvelope<{ quote: PolicyRewriteQuote }>>(
      `/accounts/${customerCode}/policy-rewrite/quotes/${quoteId}/withdraw`,
      { version },
    );
    return response.data.data.quote;
  },

  async reviewAutoQuote(customerCode: string, quoteId: number, version: number): Promise<void> {
    await api.post(`/accounts/${customerCode}/policy-rewrite/quotes/${quoteId}/review`, {
      version,
    });
  },

  async issueAutoQuote(
    customerCode: string,
    quoteId: number,
    version: number,
    financials?: PolicyRewriteIssueFinancials | null,
  ): Promise<PolicyRewriteQuote> {
    const response = await api.post<ApiEnvelope<PolicyRewriteQuote>>(
      `/accounts/${customerCode}/policy-rewrite/quotes/${quoteId}/issue`,
      { version, ...(financials === undefined ? {} : { financials }) },
    );
    return response.data.data;
  },

  async finalizeAutoFinancials(
    customerCode: string,
    quoteId: number,
    payload: { version: number; statement_month: string },
  ): Promise<PolicyRewriteFinancialResult> {
    const response = await api.post<ApiEnvelope<PolicyRewriteFinancialResult>>(
      `/accounts/${customerCode}/policy-rewrite/quotes/${quoteId}/finalize-financials`,
      payload,
    );
    return response.data.data;
  },
};
