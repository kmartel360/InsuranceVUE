import axios, { type AxiosInstance } from 'axios'
import { API_BASE_URL } from '@/config/api'
import type { 
  Brokerage, 
  Branch, 
  PaginationParams 
} from '@/types'

const api: AxiosInstance = axios.create({
  baseURL: API_BASE_URL ? `${API_BASE_URL}/api/organizations` : '/api/organizations',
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

export interface BrokerageSearchParams extends PaginationParams {
  search?: string
  is_active?: boolean
}

export interface BranchSearchParams extends PaginationParams {
  search?: string
  is_active?: boolean
  brokerage_id?: number
}

export interface CreateBrokerageRequest {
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
  is_active?: boolean
  default_commission_brokerage_percentage?: number
  default_commission_branch_percentage?: number
  default_commission_user_percentage?: number
}

export interface UpdateBrokerageRequest {
  name?: string
  code?: string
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
  is_active?: boolean
  default_commission_brokerage_percentage?: number
  default_commission_branch_percentage?: number
  default_commission_user_percentage?: number
}

export interface CreateBranchRequest {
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
  is_active?: boolean
  commission_brokerage_percentage?: number
  commission_branch_percentage?: number
  commission_user_percentage?: number
}

export interface UpdateBranchRequest {
  brokerage_id?: number
  name?: string
  code?: string
  office_code?: string
  manager_user_id?: number
  parent_branch_id?: number
  address1?: string
  address2?: string
  city?: string
  province?: string
  postal_code?: string
  phone?: string
  email?: string
  is_active?: boolean
  commission_brokerage_percentage?: number
  commission_branch_percentage?: number
  commission_user_percentage?: number
}

export interface BrokerageStats {
  total_branches: number
  active_branches: number
  total_users: number
  active_users: number
}

export interface BranchStats {
  total_users: number
  active_users: number
  total_policies_this_month: number
  total_premium_this_month: number
}

export interface BranchPerformance {
  branch: Branch
  period_start: string
  period_end: string
  metrics: {
    total_policies: number
    new_business: number
    renewals: number
    cancellations: number
    endorsements: number
    total_premium: number
    total_commission: number
    brokerage_share: number
    branch_share: number
    agents_share: number
  }
  top_agents: Array<{
    user_id: number
    username: string
    email: string
    policies: number
    premium: number
    commission: number
  }>
}

// ==================== API METHODS ====================

const organizationsApi = {
  // ==================== BROKERAGES ====================
  
  /**
   * Get all brokerages with optional filtering
   */
  async getBrokerages(params: BrokerageSearchParams = {}): Promise<{ brokerages: Brokerage[]; count: number; success: boolean }> {
    const response = await api.get('/brokerages', { params })
    return response.data
  },

  /**
   * Get a single brokerage by ID with statistics
   */
  async getBrokerage(id: number): Promise<{ brokerage: Brokerage; stats: BrokerageStats; success: boolean }> {
    const response = await api.get(`/brokerages/${id}`)
    return response.data
  },

  /**
   * Create a new brokerage
   */
  async createBrokerage(data: CreateBrokerageRequest): Promise<{ brokerage: Brokerage; success: boolean; message: string }> {
    const response = await api.post('/brokerages', data)
    return response.data
  },

  /**
   * Update an existing brokerage
   */
  async updateBrokerage(id: number, data: UpdateBrokerageRequest): Promise<{ brokerage: Brokerage; success: boolean; message: string }> {
    const response = await api.put(`/brokerages/${id}`, data)
    return response.data
  },

  /**
   * Delete a brokerage
   */
  async deleteBrokerage(id: number): Promise<{ success: boolean; message: string }> {
    const response = await api.delete(`/brokerages/${id}`)
    return response.data
  },

  // ==================== BRANCHES ====================
  
  /**
   * Get all branches with optional filtering
   */
  async getBranches(params: BranchSearchParams = {}): Promise<{ branches: Branch[]; count: number; success: boolean }> {
    const response = await api.get('/branches', { params })
    return response.data
  },

  /**
   * Get a single branch by ID with statistics
   */
  async getBranch(id: number): Promise<{ 
    branch: Branch; 
    brokerage: Brokerage; 
    users: any[]; 
    stats: BranchStats; 
    brokerage_agreements: any[];
    user_agreements: any[];
    success: boolean 
  }> {
    const response = await api.get(`/branches/${id}`)
    return response.data
  },

  /**
   * Create a new branch
   */
  async createBranch(data: CreateBranchRequest): Promise<{ branch: Branch; success: boolean; message: string }> {
    const response = await api.post('/branches', data)
    return response.data
  },

  /**
   * Update an existing branch
   */
  async updateBranch(id: number, data: UpdateBranchRequest): Promise<{ branch: Branch; success: boolean; message: string; error?: string }> {
    const response = await api.put(`/branches/${id}`, data)
    return response.data
  },

  /**
   * Delete a branch
   */
  async deleteBranch(id: number): Promise<{ success: boolean; message: string; error?: string }> {
    const response = await api.delete(`/branches/${id}`)
    return response.data
  },

  /**
   * Get branch performance metrics
   */
  async getBranchPerformance(
    id: number, 
    startDate?: string, 
    endDate?: string
  ): Promise<BranchPerformance> {
    const params: any = {}
    if (startDate) params.start_date = startDate
    if (endDate) params.end_date = endDate
    
    const response = await api.get(`/branches/${id}/performance`, { params })
    return response.data.data
  },

  // -------------------------------------------------------------------------
  // BROKERAGE-BRANCH AGREEMENT METHODS
  // -------------------------------------------------------------------------

  async getBranchBrokerageAgreements(branchId: number, includeInactive = false) {
    const response = await api.get(`/branches/${branchId}/agreements/brokerage`, {
      params: { include_inactive: includeInactive },
    })
    return response.data
  },

  async createBranchBrokerageAgreement(branchId: number, data: {
    transaction_type: 'NBS' | 'RWL'
    brokerage_percentage: number
    effective_date: string
    end_date?: string | null
    notes?: string
  }) {
    const response = await api.post(`/branches/${branchId}/agreements/brokerage`, data)
    return response.data
  },

  async updateBranchBrokerageAgreement(branchId: number, agrId: number, data: Record<string, any>) {
    const response = await api.put(`/branches/${branchId}/agreements/brokerage/${agrId}`, data)
    return response.data
  },

  async deleteBranchBrokerageAgreement(branchId: number, agrId: number) {
    const response = await api.delete(`/branches/${branchId}/agreements/brokerage/${agrId}`)
    return response.data
  },

  // -------------------------------------------------------------------------
  // USER COMMISSION AGREEMENT METHODS
  // -------------------------------------------------------------------------

  async getBranchUserAgreements(branchId: number, includeInactive = false) {
    const response = await api.get(`/branches/${branchId}/agreements/users`, {
      params: { include_inactive: includeInactive },
    })
    return response.data
  },

  async createUserAgreement(branchId: number, data: {
    user_id: number
    transaction_type: 'NBS' | 'RWL'
    user_percentage: number
    effective_date: string
    end_date?: string | null
    notes?: string
  }) {
    const response = await api.post(`/branches/${branchId}/agreements/users`, data)
    return response.data
  },

  async updateUserAgreement(branchId: number, agrId: number, data: Record<string, any>) {
    const response = await api.put(`/branches/${branchId}/agreements/users/${agrId}`, data)
    return response.data
  },

  async deleteUserAgreement(branchId: number, agrId: number) {
    const response = await api.delete(`/branches/${branchId}/agreements/users/${agrId}`)
    return response.data
  },

  // -------------------------------------------------------------------------
  // USER-BRANCH ASSIGNMENT METHODS
  // -------------------------------------------------------------------------

  async getUnassignedUsers() {
    const response = await api.get('/users/unassigned')
    return response.data
  },

  async assignUserToBranch(branchId: number, userId: number) {
    const response = await api.post(`/branches/${branchId}/users/${userId}/assign`)
    return response.data
  },

  async removeUserFromBranch(branchId: number, userId: number) {
    const response = await api.delete(`/branches/${branchId}/users/${userId}/remove`)
    return response.data
  },

  async getUserCommissionAgreements(userId: number, includeInactive = false) {
    const response = await api.get(`/users/${userId}/commission-agreements`, {
      params: { include_inactive: includeInactive }
    })
    return response.data
  },
}

export default organizationsApi
