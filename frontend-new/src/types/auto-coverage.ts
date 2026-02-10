/**
 * Auto Coverage Type Definitions
 * 
 * Defines the structure for Ontario auto insurance coverage data.
 * This matches the backend AutoCoverage model JSON structure.
 */

// ============================================================================
// DRIVERS
// ============================================================================

export interface Driver {
  /** Unique identifier (generated client-side, used for referencing) */
  id?: string
  
  /** Full legal name */
  name: string
  
  /** Date of birth (YYYY-MM-DD) */
  date_of_birth: string
  
  /** Ontario driver's license number */
  license_number: string
  
  /** License class (G, G2, G1, M, M2, M1, etc.) */
  license_class: string
  
  /** Number of years licensed */
  years_licensed: number
  
  /** Whether this is the primary/principal driver */
  is_principal: boolean
  
  /** Relationship to policyholder (self, spouse, child, other) */
  relationship?: string
  
  /** Gender (M, F, X, prefer not to say) */
  gender?: string
  
  /** Marital status */
  marital_status?: string
  
  /** Occupation */
  occupation?: string
  
  /** Claims/convictions history (last 6 years) */
  claims_history?: ClaimConviction[]
  
  /** Additional notes about this driver */
  notes?: string
}

export interface ClaimConviction {
  /** Date of incident (YYYY-MM-DD) */
  date: string
  
  /** Type: 'claim' or 'conviction' */
  type: 'claim' | 'conviction'
  
  /** Description of the incident */
  description: string
  
  /** Claim amount (if applicable) */
  amount?: number
  
  /** At-fault percentage (if claim) */
  at_fault_percentage?: number
}

// ============================================================================
// VEHICLES
// ============================================================================

export interface Vehicle {
  /** Unique identifier */
  id?: string
  
  /** Vehicle Identification Number (17 characters) */
  vin: string
  
  /** Year of manufacture */
  year: number
  
  /** Manufacturer (e.g., "Honda", "Ford") */
  make: string
  
  /** Model name (e.g., "Civic", "F-150") */
  model: string
  
  /** Trim/style (e.g., "EX", "Sport", "Limited") */
  trim?: string
  
  /** Vehicle type */
  vehicle_type: 'private_passenger' | 'commercial' | 'motorcycle' | 'trailer' | 'other'
  
  /** Primary use of vehicle */
  usage: 'pleasure' | 'commute' | 'business'
  
  /** Annual kilometers driven */
  annual_kilometers: number
  
  /** One-way commute distance (km) */
  commute_distance?: number
  
  /** Purchase date (YYYY-MM-DD) */
  purchase_date?: string
  
  /** Purchase price */
  purchase_price?: number
  
  /** Current market value */
  current_value?: number
  
  /** Ownership status */
  ownership: 'owned' | 'leased' | 'financed'
  
  /** Lienholder/lessor name (if leased/financed) */
  lienholder_name?: string
  
  /** ID of primary driver (references Driver.id) */
  primary_driver_id?: string
  
  /** IDs of occasional drivers (references Driver.id) */
  occasional_driver_ids?: string[]
  
  /** Physical damage coverages for this vehicle */
  physical_damage_coverages: VehicleCoverage[]
  
  /** Liability and statutory coverages for this vehicle */
  liability: LiabilityCoverage
  
  /** Accident Benefits coverage for this vehicle */
  accident_benefits: AccidentBenefitsCoverage
  
  /** Direct Compensation Property Damage for this vehicle */
  dcpd: DCPDCoverage
  
  /** Uninsured Automobile coverage for this vehicle */
  uninsured_auto?: UninsuredAutoCoverage
  
  /** Family Protection coverage (SEF 44) for this vehicle */
  family_protection?: FamilyProtectionCoverage
  
  /** Endorsements (OPCF forms) for this vehicle */
  endorsements: Endorsement[]
  
  /** Additional notes */
  notes?: string
}

export interface VehicleCoverage {
  /** Coverage type code */
  code: string
  
  /** Coverage name */
  name: string
  
  /** Whether this coverage is included */
  included: boolean
  
  /** Coverage limit (dollar amount) */
  limit?: number
  
  /** Deductible amount */
  deductible?: number
  
  /** Premium for this coverage */
  premium?: number
  
  /** Additional options/details */
  options?: Record<string, any>
}

// ============================================================================
// VEHICLE-LEVEL COVERAGES
// ============================================================================

// Note: These coverage interfaces are now used at the vehicle level
// Each vehicle has its own liability, accident benefits, DCPD, etc.

export interface PolicyCoverages {
  /** Third Party Liability limit */
  liability: LiabilityCoverage
  
  /** Accident Benefits coverage */
  accident_benefits: AccidentBenefitsCoverage
  
  /** Direct Compensation Property Damage (required in Ontario) */
  dcpd: DCPDCoverage
  
  /** Uninsured Automobile coverage */
  uninsured_auto?: UninsuredAutoCoverage
  
  /** Family Protection coverage (SEF 44) */
  family_protection?: FamilyProtectionCoverage
  
  /** Additional coverages */
  additional?: AdditionalCoverage[]
}

export interface LiabilityCoverage {
  /** Liability limit */
  limit: 200000 | 300000 | 500000 | 1000000 | 2000000 | 5000000
  
  /** Premium */
  premium?: number
}

export interface AccidentBenefitsCoverage {
  /** Coverage type */
  type: 'standard' | 'increased_medical' | 'optional_enhanced'
  
  /** Medical/rehabilitation limit */
  medical_limit: number
  
  /** Income replacement benefits */
  income_replacement: boolean
  
  /** Premium */
  premium?: number
}

export interface DCPDCoverage {
  /** Whether included (required in Ontario) */
  included: boolean
  
  /** Deductible */
  deductible?: number
  
  /** Premium */
  premium?: number
}

export interface UninsuredAutoCoverage {
  /** Whether included */
  included: boolean
  
  /** Coverage limit */
  limit?: number
  
  /** Premium */
  premium?: number
}

export interface FamilyProtectionCoverage {
  /** Whether SEF 44 is included */
  included: boolean
  
  /** Coverage limit */
  limit?: number
  
  /** Premium */
  premium?: number
}

export interface AdditionalCoverage {
  /** Coverage code */
  code: string
  
  /** Coverage name */
  name: string
  
  /** Whether included */
  included: boolean
  
  /** Limit */
  limit?: number
  
  /** Deductible */
  deductible?: number
  
  /** Premium */
  premium?: number
  
  /** Description */
  description?: string
}

// ============================================================================
// ENDORSEMENTS (OPCF Forms)
// ============================================================================

export interface Endorsement {
  /** Unique identifier for the endorsement */
  id?: string
  
  /** OPCF code or endorsement code (e.g., "OPCF 20", "OPCF 27", "OPCF 43") */
  code?: string
  opcf_code?: string
  
  /** Full name/description of endorsement */
  name: string
  
  /** Brief description */
  description?: string
  
  /** Premium impact */
  premium?: number
  
  /** Limit (if applicable) */
  limit?: number
  
  /** Whether this endorsement is active/included */
  included?: boolean
  active?: boolean
  
  /** Additional details */
  details?: Record<string, any>
}

// Common OPCF codes for reference:
export const COMMON_OPCF_CODES = [
  { code: 'OPCF 20', name: 'Loss or Damage to Newly Acquired Automobiles', description: 'Extends coverage to newly purchased vehicles' },
  { code: 'OPCF 27', name: 'Legal Liability for Damage to Non-Owned Automobiles', description: 'Coverage for rental vehicles and borrowed vehicles' },
  { code: 'OPCF 43', name: 'Removal of Depreciation Deduction', description: 'Waives depreciation on vehicle repairs (limited depreciation waiver)' },
  { code: 'OPCF 44', name: 'Family Protection Coverage', description: 'Additional liability protection when hit by uninsured/underinsured driver' },
  { code: 'OPCF 5', name: 'Vehicle Rental', description: 'Coverage for short-term rental vehicles' },
  { code: 'OPCF 13', name: 'Excluded Driver', description: 'Excludes specific drivers from coverage' },
  { code: 'OPCF 16', name: 'Loss of Use', description: 'Provides rental vehicle coverage after loss' },
  { code: 'OPCF 19', name: 'Liability for Damage to Non-Owned Automobiles', description: 'Extends liability coverage to non-owned vehicles' },
  { code: 'OPCF 23A', name: 'Family Protection Coverage', description: 'Protection against uninsured/underinsured motorists' },
  { code: 'OPCF 28A', name: 'Described Automobile(s) Physical Damage Coverage', description: 'Specific physical damage coverage provisions' }
] as const

// ============================================================================
// COMPLETE AUTO COVERAGE STRUCTURE
// ============================================================================

export interface AutoCoverage {
  /** Auto coverage ID */
  id?: number
  
  /** Policy ID this coverage belongs to */
  policy_id: number
  
  /** List of drivers */
  drivers: Driver[]
  
  /** List of vehicles (each with its own coverages and endorsements) */
  vehicles: Vehicle[]
  
  /** Creation timestamp */
  created_at?: string
  
  /** Last update timestamp */
  updated_at?: string
}

// ============================================================================
// COMMON COVERAGE CODES
// ============================================================================

export const VEHICLE_COVERAGE_CODES = {
  COLLISION: 'collision',
  COMPREHENSIVE: 'comprehensive',
  SPECIFIED_PERILS: 'specified_perils',
  ALL_PERILS: 'all_perils',
  THEFT: 'theft',
  FIRE: 'fire'
} as const

export const LIABILITY_LIMITS = [
  { value: 200000, label: '$200,000' },
  { value: 300000, label: '$300,000' },
  { value: 500000, label: '$500,000' },
  { value: 1000000, label: '$1,000,000' },
  { value: 2000000, label: '$2,000,000' },
  { value: 5000000, label: '$5,000,000' }
] as const

export const LICENSE_CLASSES = [
  { value: 'G', label: 'G - Full License' },
  { value: 'G2', label: 'G2 - Novice' },
  { value: 'G1', label: 'G1 - Learner' },
  { value: 'M', label: 'M - Motorcycle Full' },
  { value: 'M2', label: 'M2 - Motorcycle Novice' },
  { value: 'M1', label: 'M1 - Motorcycle Learner' },
  { value: 'A', label: 'A - Ambulance' },
  { value: 'B', label: 'B - School Bus' },
  { value: 'C', label: 'C - Regular Bus' },
  { value: 'D', label: 'D - Heavy Trucks' },
  { value: 'E', label: 'E - School Bus Ambulance' },
  { value: 'F', label: 'F - Regular Bus Ambulance' }
] as const

export const VEHICLE_USAGE_TYPES = [
  { value: 'pleasure', label: 'Pleasure - Personal use only' },
  { value: 'commute', label: 'Commute - Drive to work/school' },
  { value: 'business', label: 'Business - Work-related driving' }
] as const

export const RELATIONSHIP_TYPES = [
  { value: 'self', label: 'Self (Policyholder)' },
  { value: 'spouse', label: 'Spouse' },
  { value: 'child', label: 'Child' },
  { value: 'parent', label: 'Parent' },
  { value: 'sibling', label: 'Sibling' },
  { value: 'other', label: 'Other' }
] as const
