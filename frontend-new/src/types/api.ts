/**
 * API Type Definitions
 * 
 * Request parameters, response types, error handling, and filtering
 */

import type { 
  Driver, 
  Vehicle,
  BudgetMonth,
  User
} from './index'

// ==================== Generic API Response Types ====================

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
  status?: number
}

export interface PaginatedResponse<T> {
  data: T[]
  total: number
  page: number
  limit: number
  totalPages: number
}

export interface PaginationParams {
  page?: number
  limit?: number
  sort?: string
  order?: 'asc' | 'desc'
}

// ==================== Search & Filter Parameters ====================

export interface ClientSearchParams extends PaginationParams {
  search?: string
  customer_code?: string
  email?: string
  phone?: string
  province?: string
  'filter[active_eq]'?: boolean
  [key: string]: any  // Allow dynamic filter parameters
}

export interface PolicySearchParams extends PaginationParams {
  search?: string
  policy_number?: string
  client_id?: number
  carrier?: string
  policy_type?: string
  status?: string
  effective_date_from?: string
  effective_date_to?: string
  expiry_date_from?: string
  expiry_date_to?: string
  'filter[is_active_eq]'?: boolean
  [key: string]: any  // Allow dynamic filter parameters
}

export interface DocumentSearchParams extends PaginationParams {
  search?: string
  document_type?: string
  category_id?: number
  client_customer_code?: string
  policy_id?: number
  user_id?: number
  uploaded_from?: string
  uploaded_to?: string
}

export interface TodoSearchParams extends PaginationParams {
  search?: string
  'filter[completed_eq]'?: boolean
  'filter[priority_eq]'?: string
  [key: string]: any  // Allow dynamic filter parameters
  priority?: string
  category?: string
  status?: string
  client_customer_code?: string
  follow_up_from?: string
  follow_up_to?: string
  completed?: boolean
}

export interface ActivitySearchParams extends PaginationParams {
  client_customer_code?: string
  activity_type?: string
  policy_id?: number
  from_date?: string
  to_date?: string
}

export interface BudgetSearchParams extends PaginationParams {
  year?: number
  category?: string
  is_deductible?: boolean
  tax_category_id?: number
}

export interface AuditLogSearchParams extends PaginationParams {
  operator?: string
  operation?: string
  entity_type?: string
  entity_id?: string
  from_date?: string
  to_date?: string
}

// ==================== Request Body Types ====================

export interface LoginRequest {
  email: string
  password: string
}

export interface LoginResponse {
  token: string
  user: User
}

export interface CreateClientRequest {
  customer_code: string
  first_name: string
  last_name: string
  middle_name?: string
  email?: string
  phone?: string
  secondary_phone?: string
  address?: string
  city?: string
  province?: string
  postal_code?: string
  date_of_birth?: string
  notes?: string
}

export interface UpdateClientRequest extends Partial<CreateClientRequest> {
  id: number
  version?: number
}

export interface CreatePolicyRequest {
  policy_number: string
  client_id: number
  carrier: string
  policy_type: string
  effective_date: string
  expiry_date: string
  premium: number
  commission_rate?: number
  status?: string
  notes?: string
}

export interface UpdatePolicyRequest extends Partial<CreatePolicyRequest> {
  id: number
  version?: number
}

export interface UploadDocumentRequest {
  file: File
  document_type: string
  document_category_id: number
  client_customer_code?: string
  policy_id?: number
  user_id?: number
  tax_category_id?: number
  expense_date?: string
  expense_amount?: number
  notes?: string
}

export interface UploadDocumentResponse {
  id: number
  filename: string
  file_path: string
  message: string
}

export interface GenerateDocumentRequest {
  template_id: number
  client_customer_code?: string
  policy_id?: number
  output_format?: 'docx' | 'pdf' | 'both'
  save_to_client?: boolean
  overrides?: Record<string, any>
}

export interface GenerateDocumentResponse {
  document_id?: number
  docx_path?: string
  pdf_path?: string
  filename: string
  message: string
}

export interface CreateAutoCoverageRequest {
  policy_id: number
  drivers: Omit<Driver, 'id'>[]
  vehicles: Omit<Vehicle, 'id'>[]
}

export interface UpdateAutoCoverageRequest {
  id: number
  drivers?: Omit<Driver, 'id'>[]
  vehicles?: Omit<Vehicle, 'id'>[]
}

export interface ExtractPDFRequest {
  file: File
}

export interface ExtractPDFResponse {
  drivers: {
    name: string
    date_of_birth?: string
    license_number?: string
    [key: string]: any
  }[]
  vehicles: {
    vin?: string
    year?: number
    make?: string
    model?: string
    [key: string]: any
  }[]
  coverages?: Record<string, any>
  endorsements?: Array<{
    code?: string
    name: string
    [key: string]: any
  }>
  metadata: {
    policy_number?: string
    effective_date?: string
    [key: string]: any
  }
}

export interface CreateBudgetRequest {
  user_id: number
  category: string
  tax_category_id?: number
  year: number
  is_deductible?: boolean
  description?: string
  monthly?: Omit<BudgetMonth, 'id' | 'budget_id' | 'created_at' | 'updated_at'>[]
}

export interface UpdateBudgetRequest extends Partial<CreateBudgetRequest> {
  id: number
}

export interface CreateTodoRequest {
  note: string
  description?: string
  follow_up_date?: string
  priority?: string
  category?: string
  client_customer_code?: string
}

export interface UpdateTodoRequest extends Partial<CreateTodoRequest> {
  id: number
  completed?: boolean
  completed_by?: string
}

export interface CreateActivityRequest {
  activity_type: string
  client_customer_code: string
  policy_id?: number
  summary: string
  details?: string
  metadata?: Record<string, any>
}

export interface CreateVehicleExpenseRequest {
  user_id: number
  year: number
  vehicle_description?: string
  purchase_date?: string
  purchase_price?: number
  sale_date?: string
  sale_price?: number
  odometer_start?: number
  odometer_end?: number
  business_km?: number
  personal_km?: number
  cca_class?: string
  cca_rate?: number
  ucc_beginning?: number
  cca_claimed?: number
  ucc_ending?: number
  fuel?: number
  insurance?: number
  license_registration?: number
  maintenance_repairs?: number
  lease_payments?: number
  loan_interest?: number
}

export interface UpdateVehicleExpenseRequest extends Partial<CreateVehicleExpenseRequest> {
  id: number
}

export interface CreateHomeOfficeExpenseRequest {
  user_id: number
  year: number
  home_type?: 'rent' | 'own'
  total_square_feet?: number
  office_square_feet?: number
  rent?: number
  mortgage_interest?: number
  property_tax?: number
  home_insurance?: number
  electricity?: number
  heat?: number
  water?: number
  maintenance?: number
  other_expenses?: number
}

export interface UpdateHomeOfficeExpenseRequest extends Partial<CreateHomeOfficeExpenseRequest> {
  id: number
}

// ==================== Batch Operations ====================

export interface BatchDeleteRequest {
  ids: number[]
}

export interface BatchDeleteResponse {
  deleted: number
  failed: number
  errors?: string[]
}

export interface BatchUpdateRequest<T> {
  updates: Array<{ id: number } & Partial<T>>
}

export interface BatchUpdateResponse {
  updated: number
  failed: number
  errors?: Array<{ id: number; error: string }>
}

// ==================== File Upload Types ====================

export interface FileUploadProgress {
  loaded: number
  total: number
  percentage: number
}

export interface FileUploadOptions {
  onProgress?: (progress: FileUploadProgress) => void
  signal?: AbortSignal
}

// ==================== Export/Report Types ====================

export interface ExportRequest {
  format: 'csv' | 'excel' | 'pdf'
  filters?: Record<string, any>
  columns?: string[]
}

export interface ExportResponse {
  file_url: string
  filename: string
  expires_at: string
}

export interface ReportParams {
  report_type: string
  year?: number
  from_date?: string
  to_date?: string
  filters?: Record<string, any>
}

// ==================== WebSocket/Real-time Types ====================

export interface WebSocketMessage<T = any> {
  type: string
  data: T
  timestamp: string
}

export interface NotificationMessage {
  id: string
  type: 'info' | 'success' | 'warning' | 'error'
  title: string
  message: string
  action?: {
    label: string
    url: string
  }
}
