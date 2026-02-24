/**
 * Core Type Definitions for Insurance Client Management System
 * 
 * This file contains all the main data model interfaces that map to backend models
 */

// ==================== Client Types ====================

export interface PhoneContact {
  type: string
  number: string
}

export interface EmailContact {
  type: string
  email: string
}

export interface Client {
  id: number
  customer_code: string
  customer_type?: string  // 'personal' or 'commercial'
  name?: string  // Display name
  first_name: string
  last_name: string
  middle_name?: string
  first_name_2?: string  // For joint clients
  last_name_2?: string   // For joint clients
  company_name?: string  // For commercial clients
  contact?: string  // Contact person for commercial
  email?: string  // Legacy field
  phone?: string  // Legacy field
  secondary_phone?: string
  phones?: PhoneContact[]  // Structured phone numbers
  emails?: EmailContact[]   // Structured email addresses
  address?: string  // Legacy field
  address1?: string
  address2?: string
  city?: string
  province?: string
  postal_code?: string
  date_of_birth?: string
  notes?: string
  active?: boolean
  total_premium?: number  // Calculated total premium from policies
  total_premium_formatted?: string  // Formatted total premium
  total_commission?: number  // Calculated total commission from policies
  total_commission_formatted?: string  // Formatted total commission
  created_at: string
  updated_at: string
  version?: number
  policies?: Policy[]  // Included when using 'include' param
}

export interface ClientFormData extends Partial<Omit<Client, 'id' | 'created_at' | 'updated_at'>> {
  id?: number
}

// ==================== Policy Types ====================

export interface Policy {
  id: number
  policy_number: string
  client_id: number
  carrier: string
  policy_type: string
  effective_date: string
  expiry_date: string
  premium: number
  latest_premium?: number  // Most recent premium from events
  actual_commission?: number  // Actual commission amount
  commission_rate?: number
  commission_amount?: number
  commission_agreement_id?: number | null
  status: PolicyStatus
  notes?: string
  is_active?: boolean  // Active/inactive status (can be number for legacy compatibility)
  line_of_business?: string  // Line of business name (e.g., 'AUTO', 'COMMERCIAL')
  line_of_business_id?: number  // Line of business ID
  lob_coverage_type?: 'auto' | 'commercial' | null  // Coverage form type from LOB
  insurance_company?: string  // Insurance company name
  insurance_company_id?: number  // Insurance company ID
  client_customer_code?: string  // Client's customer code (for navigation)
  start_date?: string  // Start date (alternative to effective_date)
  events?: any[]  // Policy events/transactions
  created_at: string
  updated_at: string
  issued_at?: string | null  // NULL = unissued quote; SET = formally issued
  version?: number
  // Relationships
  client?: Client
}

export type PolicyStatus = 'active' | 'pending' | 'cancelled' | 'expired'

export interface PolicyFormData extends Partial<Omit<Policy, 'id' | 'created_at' | 'updated_at'>> {
  id?: number
}

// ==================== Insurance Company Types ====================

export interface InsuranceCompany {
  id: number
  name: string
  code?: string
  is_active: boolean
}

// ==================== Document Types ====================

export interface Document {
  id: number
  filename: string
  stored_filename: string
  file_path: string
  file_size: number
  mime_type: string
  document_type: DocumentType
  document_category_id: number
  // Client documents
  client_customer_code?: string
  policy_id?: number
  // Business/tax documents
  user_id?: number
  tax_category_id?: number
  expense_date?: string
  expense_amount?: number
  // Template system
  template_id?: number
  pdf_version_path?: string
  pdf_version_filename?: string
  // Common fields
  notes?: string
  metadata_json?: string
  uploaded_by?: string
  uploaded_at: string
  // Relationships
  category?: DocumentCategory
  policy?: Policy
}

export type DocumentType = 'client' | 'tax' | 'general'

export interface DocumentCategory {
  id: number
  name: string
  description?: string
  category_type?: string
  requires_policy?: boolean
  sort_order?: number
  is_active?: boolean
  created_at?: string
  updated_at?: string
}

// ==================== Auto Coverage Types ====================

export interface AutoCoverage {
  id: number
  policy_id: number
  drivers: Driver[]
  vehicles: Vehicle[]
  created_at: string
  updated_at: string
}

export interface Driver {
  id: string  // Client-generated ID
  name: string
  date_of_birth?: string
  license_number?: string
  license_class?: string
  years_licensed?: number
  is_principal: boolean
  relationship: DriverRelationship
  gender?: Gender
  marital_status?: string
  occupation?: string
  claims_history?: ClaimConviction[]
  notes?: string
}

export type DriverRelationship = 'self' | 'spouse' | 'child' | 'parent' | 'sibling' | 'other'
export type Gender = 'M' | 'F' | 'X' | 'prefer_not_to_say'

export interface ClaimConviction {
  id?: string
  type: 'claim' | 'conviction'
  date: string
  description: string
  amount?: number
  at_fault?: boolean
}

export interface Vehicle {
  id: string  // Client-generated ID
  vin?: string
  year: number
  make: string
  model: string
  trim?: string
  vehicle_type: VehicleType
  usage: VehicleUsage
  annual_kilometers?: number
  commute_distance?: number
  purchase_date?: string
  purchase_price?: number
  current_value?: number
  ownership: VehicleOwnership
  lienholder_name?: string
  primary_driver_id?: string
  occasional_driver_ids?: string[]
  // Coverages
  physical_damage_coverages?: VehicleCoverage[]
  liability?: LiabilityCoverage
  accident_benefits?: AccidentBenefitsCoverage
  dcpd?: DCPDCoverage
  uninsured_auto?: UninsuredAutoCoverage
  family_protection?: FamilyProtectionCoverage
  // Endorsements
  endorsements?: Endorsement[]
  notes?: string
}

export type VehicleType = 'private_passenger' | 'commercial' | 'motorcycle' | 'trailer' | 'other'
export type VehicleUsage = 'pleasure' | 'commute' | 'business'
export type VehicleOwnership = 'owned' | 'leased' | 'financed'

export interface VehicleCoverage {
  code: string
  name: string
  included: boolean
  limit?: number
  deductible?: number
  premium?: number
  options?: Record<string, any>
}

export interface LiabilityCoverage {
  limit: number  // 200000, 500000, 1000000, etc.
  premium?: number
}

export interface AccidentBenefitsCoverage {
  type: 'standard' | 'increased_medical' | 'optional_enhanced'
  medical_limit?: number
  income_replacement?: boolean
  premium?: number
}

export interface DCPDCoverage {
  included: boolean
  deductible?: number
  premium?: number
}

export interface UninsuredAutoCoverage {
  included: boolean
  limit?: number
  premium?: number
}

export interface FamilyProtectionCoverage {
  included: boolean
  limit?: number
  premium?: number
}

export interface Endorsement {
  id: string  // Client-generated ID
  code?: string
  opcf_code?: string
  name: string
  description?: string
  premium?: number
  limit?: number
  included: boolean
  details?: Record<string, any>
}

// ==================== Policy Type / Line of Business ====================

export interface LineOfBusiness {
  id: number
  name: string
  commission_rate?: number | null  // Nullable — preferred rate lives on CommissionCompanyAgreement
  raw_lobs?: string                // Comma-separated import aliases
  is_active: boolean
  business_segment?: 'personal' | 'commercial' | null  // Personal lines vs commercial lines
  coverage_type?: 'auto' | 'commercial' | null  // Which coverage form applies
}

/** @deprecated Use LineOfBusiness */
export type PolicyType = LineOfBusiness
/** @deprecated Use LineOfBusiness */
export type Policy_Type = LineOfBusiness

// Common carriers from seed data
export const INSURANCE_CARRIERS = [
  'Aviva',
  'Heartland',
  'Intact',
  'SGI',
  'Coachman',
  'CAA',
  'Gore Mutual',
  'Pembridge',
  'Economical Insurance',
  'Echelon',
  'Pafco',
  'Wawanesa',
  'Totten',
  'Unique Underwriting',
  'Max Insurance',
  'SWG Insurance',
  'Wynward Insurance',
  'SRIM Insurance Managers',
  'Forward Insurance',
  'Premier Marine',
  'Chutter',
  'PMU Speciality',
  'Excess Underwriting',
  'Vailo',
] as const

export type Carrier = typeof INSURANCE_CARRIERS[number] | string

// ==================== Budget & Tax Types ====================

export interface Budget {
  id: number
  user_id: number
  category: string
  tax_category_id?: number
  tax_category_value?: string
  tax_category_label?: string
  year: number
  is_deductible: boolean
  description?: string
  created_at: string
  updated_at: string
  // Relationships
  tax_category?: TaxCategory
  monthly?: BudgetMonth[]
}

export interface BudgetMonth {
  id: number
  budget_id: number
  month: number  // 1-12
  amount: number
  notes?: string
  created_at: string
  updated_at: string
}

export interface TaxCategory {
  id: number
  value: string  // 'advertising', 'meals', etc.
  label: string  // 'T2125 - Advertising'
  category_group?: string  // 'T2125', 'vehicle', 'home'
  is_active: boolean
  display_order: number
}

export type TaxCategoryGroup = 'T2125' | 'vehicle' | 'home'

// ==================== Vehicle Expense Types ====================

export interface VehicleExpense {
  id: number
  user_id: number
  year: number
  vehicle_description?: string
  // Purchase/sale
  purchase_date?: string
  purchase_price: number
  sale_date?: string
  sale_price: number
  // Odometer and usage
  odometer_start: number
  odometer_end: number
  business_km: number
  personal_km: number
  total_km: number  // Computed
  business_percent: number  // Computed
  // CCA tracking
  cca_class: string
  cca_rate: number
  ucc_beginning: number
  cca_claimed: number
  ucc_ending: number
  // Operating expenses
  fuel: number
  insurance: number
  license_registration: number
  maintenance_repairs: number
  lease_payments: number
  loan_interest: number
  // Computed totals
  total_expenses: number
  deductible_expenses: number
  deductible_cca: number
  total_deduction: number
  created_at: string
  updated_at: string
}

// ==================== Home Office Expense Types ====================

export interface HomeOfficeExpense {
  id: number
  user_id: number
  year: number
  home_type: 'rent' | 'own'
  total_square_feet: number
  office_square_feet: number
  business_percent: number  // Computed
  // Annual expenses
  rent: number
  mortgage_interest: number
  property_tax: number
  home_insurance: number
  electricity: number
  heat: number
  water: number
  maintenance: number
  other_expenses: number
  // Computed
  total_expenses: number
  deductible_amount: number
  created_at: string
  updated_at: string
}

export interface HomeOfficeSettings {
  id: number
  user_id?: number
  total_rooms: number
  office_rooms: number
  updated_at: string
}

export interface PersonalInfo {
  id: number
  user_id?: number
  full_name?: string
  business_name?: string
  email?: string
  phone?: string
  address?: string
  city?: string
  province?: string
  postal_code?: string
  country?: string
  timezone?: string
  has_spouse: boolean
  num_dependent_children: number
  tax_installments_2024: number
  tax_installments_2025: number
  tax_installments_2026: number
  updated_at: string
}

// ==================== Todo Item Types ====================

export interface TodoItem {
  id: number
  note: string
  description?: string
  follow_up_date?: string
  completed: boolean
  completed_at?: string
  reminder_sent: boolean
  created_at: string
  updated_at: string
  priority: TodoPriority
  category: TodoCategory
  client_customer_code?: string
  completed_by?: string
  status: TodoStatus  // Computed
  days_until_due?: number  // Computed
}

export type TodoPriority = 'low' | 'medium' | 'high' | 'urgent'
export type TodoCategory = 'general' | 'new_business' | 'renewals' | 'claims' | 'policy_change' | 'follow_up'
export type TodoStatus = 'active' | 'overdue' | 'completed'

// ==================== Client Activity Types ====================

export interface ClientActivity {
  id: number
  activity_type: ActivityType
  client_customer_code: string
  policy_id?: number
  user_id?: number
  summary: string
  title?: string  // Alternative to summary
  details?: string
  description?: string  // Alias for details/summary
  status?: 'open' | 'closed'
  priority?: 'low' | 'medium' | 'high' | 'urgent'
  follow_up_date?: string
  related_policy_id?: number | null
  related_document_id?: number | null
  related_policy_number?: string
  related_document_category?: string
  source?: 'manual' | 'system'
  metadata?: Record<string, any>
  created_at: string
  created_by?: string
  updated_at?: string
}

export type ActivityType = 
  | 'manual'
  | 'policy_change'
  | 'policy_renewal'
  | 'policy_cancellation'
  | 'document_generated'
  | 'document_uploaded'
  | 'email_sent'
  | 'certificate_issued'

// ==================== Commission System Types ====================

export interface Brokerage {
  id: number
  name: string
  code: string
  legal_name?: string
  address?: string
  city?: string
  province?: string
  postal_code?: string
  phone?: string
  email?: string
  website?: string
  license_number?: string
  license_province?: string
  is_active: boolean
  default_commission_brokerage_percentage?: number
  default_commission_branch_percentage?: number
  default_commission_user_percentage?: number
  created_at: string
  updated_at: string
}

export interface Branch {
  id: number
  brokerage_id: number
  name: string
  code: string
  office_code: string
  manager_user_id?: number
  parent_branch_id?: number
  address1?: string
  address2?: string
  city?: string
  province?: string
  postal_code?: string
  phone?: string
  email?: string
  is_active: boolean
  commission_brokerage_percentage?: number
  commission_branch_percentage?: number
  commission_user_percentage?: number
  created_at: string
  updated_at: string
  // Relationships
  brokerage?: Brokerage
  manager?: User
  parent_branch?: Branch
}

export interface CommissionStructure {
  id: number
  code: string
  name: string
  brokerage_percentage: number
  branch_percentage: number
  user_percentage: number
  effective_date?: string
  end_date?: string
  transaction_types?: string
  is_active: boolean
  is_default: boolean
  user_id?: number
  branch_id?: number
  notes?: string
  created_at: string
  updated_at: string
  // Relationships
  user?: User
  branch?: Branch
}

export interface CompanyAgreement {
  id: number
  insurance_company_id: number
  line_of_business_id: number
  label?: string
  commission_rate: number
  effective_date: string
  end_date?: string
  transaction_types?: string
  notes?: string
  priority?: number
  created_at: string
  updated_at: string
  // Relationships
  insurance_company?: InsuranceCompany
  line_of_business?: LineOfBusiness
}

export interface CommissionCalculation {
  id: number
  policy_event_id: number
  user_id: number
  structure_id: number
  agreement_id?: number
  calculation_date: string
  premium: number
  commission_rate: number
  total_commission: number
  brokerage_percentage: number
  branch_percentage: number
  user_percentage: number
  brokerage_amount: number
  branch_amount: number
  user_amount: number
  notes?: string
  created_at: string
  updated_at: string
  // Relationships
  policy_event?: any
  user?: User
  structure?: CommissionStructure
  agreement?: CompanyAgreement
}

export type TransactionType = 'NBS' | 'RWL' | 'END' | 'CNC' | 'CHG'

// ==================== User, Role & Auth Types ====================

export interface Role {
  id: number
  name: string
  description?: string
}

export interface User {
  id: number
  email: string
  username?: string
  is_admin: boolean
  active: boolean
  created_at: string
  confirmed_at?: string
  brokerage_id?: number | null
  branch_id?: number | null
  // Relationships
  roles?: Role[]
  personal_info?: PersonalInfo
  home_office_settings?: HomeOfficeSettings
}

export interface AuthState {
  user: User | null
  token: string | null
  isAuthenticated: boolean
}

// ==================== Audit Log Types ====================

export interface AuditLog {
  id: number
  operator: string  // User who performed the action
  operation: AuditOperation
  entity_type: string  // 'client', 'policy', etc.
  entity_id: string
  changes?: string  // JSON string of changes
  note?: string
  timestamp: string
}

export type AuditOperation = 'create' | 'update' | 'delete' | 'merge'

// ==================== Pagination Types ====================

export interface PaginationParams {
  page?: number
  limit?: number
  sort?: string
  order?: 'asc' | 'desc'
}

export interface PaginatedResponse<T> {
  data: T[]
  total: number
  page: number
  limit: number
  totalPages: number
}

// ==================== API Response Types ====================

export interface ApiResponse<T = any> {
  data?: T
  error?: string
  message?: string
  success?: boolean
}

export interface ApiError {
  error: string
  details?: string
  message?: string
}

// ==================== Form & UI Types ====================

export interface SelectOption {
  value: string | number
  label: string
  disabled?: boolean
}

export interface FormValidation {
  valid: boolean
  errors: Record<string, string>
}

export interface ConfirmDialogData {
  title: string
  message: string
  confirmText?: string
  cancelText?: string
  color?: string
}

// ==================== Utility Types ====================

/**
 * Make all properties in T optional recursively
 */
export type DeepPartial<T> = {
  [P in keyof T]?: T[P] extends object ? DeepPartial<T[P]> : T[P]
}

/**
 * Extract the data type from a Promise
 */
export type Awaited<T> = T extends Promise<infer U> ? U : T

/**
 * Make specific properties required
 */
export type RequiredFields<T, K extends keyof T> = T & Required<Pick<T, K>>

/**
 * Make specific properties optional
 */
export type OptionalFields<T, K extends keyof T> = Omit<T, K> & Partial<Pick<T, K>>
