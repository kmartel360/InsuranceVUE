import axios, { type AxiosInstance } from 'axios'
import { API_BASE_URL } from '@/config/api'
import type { User } from '@/types'

const api: AxiosInstance = axios.create({
  baseURL: API_BASE_URL ? `${API_BASE_URL}/api/users` : '/api/users',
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

export interface UpdateUserOrganizationalRequest {
  brokerage_id?: number
  branch_id?: number
  user_level?: number
  department?: string
  employment_type?: string
  hire_date?: string
  termination_date?: string
  employee_number?: string
  reports_to_user_id?: number
  license_number?: string
  license_expiry?: string
  license_province?: string
  base_salary?: number
  default_commission_structure_id?: number
  can_manage_branches?: boolean
  can_view_all_clients?: boolean
  accessible_branch_ids?: number[]
  monthly_target_policies?: number
  monthly_target_revenue?: number
}

export interface CommissionSummaryParams {
  period?: string  // Format: YYYY-MM or YYYY
}

export interface CommissionSummary {
  user_id: number
  username: string
  period: string
  summary: {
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
  ytd_summary: {
    total_policies: number
    total_commission: number
  }
  targets: {
    monthly_target_policies: number | null
    monthly_target_revenue: number | null
    achievement_policies: number | null
    achievement_revenue: number | null
  }
}

export interface MonthlyPerformance {
  month: string
  policies: number
  revenue: number
  target_policies: number | null
  target_revenue: number | null
  achievement_policies: number | null
  achievement_revenue: number | null
}

export interface PerformanceVsTargets {
  user_id: number
  username: string
  year: number
  monthly_performance: MonthlyPerformance[]
  ytd_summary: {
    total_policies: number
    total_revenue: number
    target_policies: number
    target_revenue: number
    achievement_policies: number
    achievement_revenue: number
  }
}

export interface BranchAccessInfo {
  user_id: number
  username: string
  primary_branch_id: number | null
  primary_branch_name: string | null
  can_manage_branches: boolean
  can_view_all_clients: boolean
  accessible_branches: Array<{
    branch_id: number
    branch_name: string
    brokerage_name: string
  }>
}

export interface UpdateBranchAccessRequest {
  accessible_branch_ids: number[]
  can_view_all_clients?: boolean
}

export interface UsersByBranchParams {
  is_active?: boolean
  user_level?: number
}

// ==================== API METHODS ====================

const usersExtendedApi = {
  /**
   * Update user organizational fields
   */
  async updateOrganizationalFields(
    userId: number, 
    data: UpdateUserOrganizationalRequest
  ): Promise<User> {
    const response = await api.put(`/${userId}/organizational`, data)
    return response.data.data
  },

  /**
   * Get user commission summary by period
   */
  async getCommissionSummary(
    userId: number, 
    params: CommissionSummaryParams = {}
  ): Promise<CommissionSummary> {
    const response = await api.get(`/${userId}/commission-summary`, { params })
    return response.data.data
  },

  /**
   * Get user performance vs targets (full year breakdown)
   */
  async getPerformanceVsTargets(userId: number, year?: number): Promise<PerformanceVsTargets> {
    const params = year ? { year } : {}
    const response = await api.get(`/${userId}/targets`, { params })
    return response.data.data
  },

  /**
   * Get user branch access permissions
   */
  async getBranchAccess(userId: number): Promise<BranchAccessInfo> {
    const response = await api.get(`/${userId}/branch-access`)
    return response.data.data
  },

  /**
   * Update user branch access permissions
   */
  async updateBranchAccess(
    userId: number, 
    data: UpdateBranchAccessRequest
  ): Promise<BranchAccessInfo> {
    const response = await api.put(`/${userId}/branch-access`, data)
    return response.data.data
  },

  /**
   * Get all users in a branch
   */
  async getUsersByBranch(
    branchId: number, 
    params: UsersByBranchParams = {}
  ): Promise<User[]> {
    const response = await api.get(`/by-branch/${branchId}`, { params })
    return response.data.data
  },
}

export default usersExtendedApi
