import { api } from './api'

// ─── Auto Coverage Types ──────────────────────────────────────────────────────

export interface ClaimsHistory {
  date?: string
  description?: string
  at_fault?: boolean
  amount?: number
}

export interface Driver {
  id?: string
  name: string
  date_of_birth?: string
  license_number?: string
  license_class?: string
  years_licensed?: number
  is_principal?: boolean
  relationship?: string
  gender?: string
  marital_status?: string
  occupation?: string
  claims_history?: ClaimsHistory[]
  notes?: string
}

export interface VehicleLiability {
  limit?: number
  premium?: number
}

export interface AccidentBenefits {
  type?: 'standard' | 'enhanced'
  medical_limit?: number
  income_replacement?: boolean
  premium?: number
}

export interface DCPD {
  included?: boolean
  deductible?: number
  premium?: number
}

export interface OptionalCoverage {
  included?: boolean
  limit?: number
  premium?: number
}

export interface VehicleCoverage {
  code?: string
  name: string
  included?: boolean
  limit?: number
  deductible?: number
  premium?: number
}

export interface Endorsement {
  id?: string
  code?: string
  name: string
  included?: boolean
  limit?: number
  premium?: number
}

export interface Vehicle {
  id?: string
  vin?: string
  year?: number
  make?: string
  model?: string
  trim?: string
  vehicle_type?: string
  usage?: string
  annual_kilometers?: number
  ownership?: string
  current_value?: number
  primary_driver_id?: string
  occasional_driver_ids?: string[]
  liability?: VehicleLiability
  accident_benefits?: AccidentBenefits
  dcpd?: DCPD
  uninsured_auto?: OptionalCoverage
  family_protection?: OptionalCoverage
  physical_damage_coverages?: VehicleCoverage[]
  endorsements?: Endorsement[]
}

export interface AutoCoverage {
  policy_id?: number
  drivers: Driver[]
  vehicles: Vehicle[]
}

// ─── Commercial Coverage Types ────────────────────────────────────────────────
// Field names match exactly what the backend stores in JSON columns.

export interface LiabilityData {
  general_aggregate?: string
  each_occurrence?: string
  products_and_completed_operations_aggregate?: string
  personal_and_advertising_injury_liability?: string
  medical_payments?: string
  tenants_legal_liability?: string
  non_owned_automobiles?: string
  hired_automobiles?: string
  pollution_liability?: string
}

export interface AdditionalCoveragesDeductibles {
  each_occurrence_deductible?: string
  products_and_completed_operations_aggregate_deductible?: string
  personal_and_advertising_injury_liability_deductible?: string
  tenants_legal_liability_deductible?: string
  non_owned_automobiles_deductible?: string
  hired_automobiles_deductible?: string
  pollution_liability_deductible?: string
}

export interface AdditionalCoveragesCheckboxes {
  chk_products_and_completed_operations_aggregate?: boolean
  chk_personal_and_advertising_injury_liability?: boolean
  chk_medical_payments?: boolean
  chk_tenants_legal_liability?: boolean
  chk_non_owned_automobiles?: boolean
  chk_hired_automobiles?: boolean
  chk_claims_made?: boolean
  chk_occurrence?: boolean
  chk_productions_and_completed_operations?: boolean
  chk_employers_liability?: boolean
  chk_cross_liability?: boolean
  chk_waiver_of_subrogation?: boolean
  chk_excess_liability?: boolean
  chk_pollution_liability?: boolean
}

export interface ExcessLiability {
  amount?: string
  policy_number?: string
  insurance_company?: string
  start_date?: string
  end_date?: string
}

export interface AdditionalCoverages {
  deductibles: AdditionalCoveragesDeductibles
  checkboxes: AdditionalCoveragesCheckboxes
  checkbox_only_fields: Record<string, string>
  excess_liability?: ExcessLiability
}

export interface AutomobileLiabilityData {
  chk_described_automobiles?: boolean
  chk_all_owned_automobiles?: boolean
  chk_leased_automobiles?: boolean
  insurance_company?: string
  policy_number?: string
  effective_date?: string
  expiry_date?: string
  bi_pd_deductible?: string
  bi_pd_limit?: string
}

export interface PropertyData {
  building_limit?: string | null
  business_personal_property?: string | null
  building_deductible?: string | null
  bpp_deductible?: string | null
}

export interface CustomCoverage {
  name?: string
  limit?: string | null
  deductible?: string | null
  checked?: boolean
}

export interface CommercialCoverage {
  id?: number
  policy_id?: number
  description_of_operations?: string
  insurance_company_id?: number
  liability_data?: LiabilityData
  additional_coverages?: AdditionalCoverages
  property_data?: PropertyData
  automobile_liability_data?: AutomobileLiabilityData
  custom_coverages?: { coverages?: CustomCoverage[] }
}

// ─── API ──────────────────────────────────────────────────────────────────────

export const autoCoverageApi = {
  getByPolicy(policyId: number | string) {
    return api.get<AutoCoverage>(`/policies/${policyId}/auto-coverage`)
  },
  save(policyId: number | string, data: Partial<AutoCoverage>) {
    return api.post<AutoCoverage>(`/policies/${policyId}/auto-coverage`, data)
  },
}

export const commercialCoverageApi = {
  getByPolicy(policyId: number | string) {
    return api.get<CommercialCoverage>(`/policies/${policyId}/commercial-coverage`)
  },
  save(policyId: number | string, data: Partial<CommercialCoverage>) {
    return api.post<CommercialCoverage>(`/policies/${policyId}/commercial-coverage`, data)
  },
}
