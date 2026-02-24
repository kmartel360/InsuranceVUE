import axios, { type AxiosInstance } from 'axios'
import { API_BASE_URL } from '@/config/api'
import type { 
  CommissionStructure, 
  CommissionCalculation, 
  CompanyAgreement,
  PaginatedResponse, 
  PaginationParams 
} from '@/types'

const api: AxiosInstance = axios.create({
  baseURL: API_BASE_URL ? `${API_BASE_URL}/api/commissions` : '/api/commissions',
  headers: {
    'Content-Type': 'application/json',
  },
})

// Add request interceptor to include auth token
api.interceptors.request.use(
  config => {
    const token = localStorage.getItem('auth_token')
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
    
    const operator = localStorage.getItem('operator') || 'system'
    config.headers['X-Operator'] = operator
    return config
  },
  error => Promise.reject(error),
)

// ==================== TYPES ====================

export interface StructureSearchParams extends PaginationParams {
  search?: string
  is_active?: boolean
  is_default?: boolean
  user_id?: number
  branch_id?: number
}

export interface AgreementSearchParams extends PaginationParams {
  insurance_company_id?: number
  line_of_business_id?: number
  is_active?: boolean
  per_page?: number
}

export interface CalculationSearchParams {
  start_date?: string
  end_date?: string
}

export interface CreateStructureRequest {
  code: string
  name: string
  brokerage_percentage: number
  branch_percentage: number
  user_percentage: number
  effective_date?: string
  end_date?: string
  transaction_types?: string[]
  is_active?: boolean
  is_default?: boolean
  user_id?: number
  branch_id?: number
  notes?: string
}

export interface UpdateStructureRequest {
  code?: string
  name?: string
  brokerage_percentage?: number
  branch_percentage?: number
  user_percentage?: number
  effective_date?: string
  end_date?: string
  transaction_types?: string[]
  is_active?: boolean
  is_default?: boolean
  user_id?: number
  branch_id?: number
  notes?: string
}

export interface CreateAgreementRequest {
  insurance_company_id: number
  line_of_business_id: number
  label?: string
  commission_rate: number
  effective_date: string
  end_date?: string
  transaction_types?: string
  notes?: string
  check_conflicts?: boolean
}

export interface UpdateAgreementRequest {
  insurance_company_id?: number
  line_of_business_id?: number
  label?: string
  commission_rate?: number
  effective_date?: string
  end_date?: string
  transaction_types?: string
  notes?: string
  check_conflicts?: boolean
}

export interface CalculateCommissionRequest {
  policy_event_id: number
  user_id?: number
  override_structure_id?: number
  notes?: string
}

export interface RecalculateRequest {
  start_date: string
  end_date: string
  user_id?: number
  branch_id?: number
  force?: boolean
}

export interface PreviewCalculationRequest {
  structure_id: number
  premium: number
  commission_rate: number
}

export interface ConflictCheckRequest {
  insurance_company_id: number
  line_of_business_id: number
  effective_date: string
  end_date?: string
  transaction_types?: string
  exclude_agreement_id?: number
}

export interface StructureUsageStats {
  total_calculations: number
  last_used_date: string | null
  total_commission_calculated: number
}

export interface RecalculationResults {
  success_count: number
  failed_count: number
  skipped_count: number
  errors: Array<{
    event_id: number
    error: string
  }>
}

export interface CommissionSummary {
  total_policies: number
  new_business: number
  renewals: number
  cancellations: number
  endorsements: number
  total_premium: number
  total_commission: number
  agent_share: number
  average_commission: number
}

export interface BranchCommissionReport {
  branch_id: number
  branch_name: string
  period_start: string
  period_end: string
  summary: {
    total_policies: number
    total_premium: number
    total_commission: number
    brokerage_share: number
    branch_share: number
    agents_share: number
  }
  calculations: CommissionCalculation[]
}

// ==================== API METHODS ====================

const commissionsApi = {
  // ==================== COMMISSION STRUCTURES ====================
  
  /**
   * Get all commission structures with optional filtering
   */
  async getStructures(params: StructureSearchParams = {}): Promise<PaginatedResponse<CommissionStructure>> {
    const response = await api.get<PaginatedResponse<CommissionStructure>>('/structures', { params })
    return response.data
  },

  /**
   * Get a single commission structure by ID with usage stats
   */
  async getStructure(id: number): Promise<{ structure: CommissionStructure; stats: StructureUsageStats }> {
    const response = await api.get(`/structures/${id}`)
    return response.data.data
  },

  /**
   * Create a new commission structure
   */
  async createStructure(data: CreateStructureRequest): Promise<CommissionStructure> {
    const response = await api.post('/structures', data)
    return response.data.data
  },

  /**
   * Update an existing commission structure
   */
  async updateStructure(id: number, data: UpdateStructureRequest): Promise<CommissionStructure> {
    const response = await api.put(`/structures/${id}`, data)
    return response.data.data
  },

  /**
   * Deactivate a commission structure (soft delete)
   */
  async deleteStructure(id: number): Promise<void> {
    await api.delete(`/structures/${id}`)
  },

  /**
   * Preview a commission calculation without saving
   */
  async previewCalculation(data: PreviewCalculationRequest): Promise<{
    structure: CommissionStructure
    premium: number
    commission_rate: number
    total_commission: number
    brokerage_amount: number
    branch_amount: number
    user_amount: number
  }> {
    const response = await api.post('/structures/preview', data)
    return response.data.data
  },

  // ==================== COMPANY AGREEMENTS ====================
  
  /**
   * Get all company agreements with optional filtering
   */
  async getAgreements(params: AgreementSearchParams = {}): Promise<PaginatedResponse<CompanyAgreement>> {
    const response = await api.get('/agreements', { params })
    // Backend returns { success, agreements: [...], count } — normalise to PaginatedResponse shape
    const body = response.data
    return {
      data: body.agreements || [],
      total: body.count ?? 0,
      page: 1,
      limit: body.count ?? 0,
      totalPages: 1,
    }
  },

  /**
   * Get a single company agreement by ID
   */
  async getAgreement(id: number): Promise<CompanyAgreement> {
    const response = await api.get(`/agreements/${id}`)
    return response.data.data
  },

  /**
   * Create a new company agreement
   */
  async createAgreement(data: CreateAgreementRequest): Promise<CompanyAgreement> {
    const response = await api.post('/agreements', data)
    return response.data.data
  },

  /**
   * Update an existing company agreement
   */
  async updateAgreement(id: number, data: UpdateAgreementRequest): Promise<CompanyAgreement> {
    const response = await api.put(`/agreements/${id}`, data)
    return response.data.data
  },

  /**
   * End a company agreement (set end_date)
   */
  async endAgreement(id: number, endDate: string): Promise<CompanyAgreement> {
    const response = await api.put(`/agreements/${id}/end`, { end_date: endDate })
    return response.data.data
  },

  async deleteAgreement(id: number): Promise<void> {
    await api.delete(`/agreements/${id}`)
  },

  /**
   * Check for conflicting agreements
   */
  async checkConflicts(data: ConflictCheckRequest): Promise<{ has_conflicts: boolean; conflicts: CompanyAgreement[] }> {
    const response = await api.post('/agreements/conflicts', data)
    // endpoint returns { success, has_conflicts, conflicts } directly (no .data wrapper)
    return response.data
  },

  /**
   * Get active agreements available for a specific policy (company + line of business).
   * Used to populate the agreement selector when creating or editing a policy.
   */
  async getForPolicy(companyId: number, lobId: number): Promise<CompanyAgreement[]> {
    const response = await api.get('/agreements', {
      params: {
        insurance_company_id: companyId,
        line_of_business_id: lobId,
        is_active: 'true',
      },
    })
    return response.data.agreements || []
  },

  // ==================== COMMISSION CALCULATIONS ====================
  
  /**
   * Calculate commission for a policy event
   */
  async calculateCommission(data: CalculateCommissionRequest): Promise<CommissionCalculation> {
    const response = await api.post('/calculate', data)
    return response.data.data
  },

  /**
   * Bulk recalculate commissions for a date range
   */
  async recalculateCommissions(data: RecalculateRequest): Promise<RecalculationResults> {
    const response = await api.post('/recalculate', data)
    return response.data.data
  },

  /**
   * Get a single commission calculation by ID
   */
  async getCalculation(id: number): Promise<CommissionCalculation> {
    const response = await api.get(`/calculations/${id}`)
    return response.data.data
  },

  /**
   * Get commission history for a user
   */
  async getUserCommissions(
    userId: number, 
    params: CalculationSearchParams = {}
  ): Promise<{ summary: CommissionSummary; calculations: CommissionCalculation[] }> {
    const response = await api.get(`/calculations/by-user/${userId}`, { params })
    return response.data.data
  },

  /**
   * Get commission report for a branch
   */
  async getBranchCommissions(
    branchId: number, 
    params: CalculationSearchParams = {}
  ): Promise<BranchCommissionReport> {
    const response = await api.get(`/calculations/by-branch/${branchId}`, { params })
    return response.data.data
  },
}

export default commissionsApi
