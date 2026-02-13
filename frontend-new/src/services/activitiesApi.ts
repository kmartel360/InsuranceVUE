import axios, { type AxiosInstance, type AxiosResponse } from 'axios'
import { API_BASE_URL } from '@/config/api'
import type { ClientActivity, PaginationParams, PaginatedResponse } from '@/types'

const api: AxiosInstance = axios.create({
  baseURL: API_BASE_URL ? `${API_BASE_URL}/api` : '/api',
  headers: {
    'Content-Type': 'application/json'
  }
})

// Request interceptor for adding auth headers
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
  error => Promise.reject(error)
)

const ACTIVITIES_BASE = '/activities'

interface ActivitySearchParams extends PaginationParams {
  include?: string
  'filter[status_eq]'?: string
  'filter[priority_eq]'?: string
  'filter[activity_type_eq]'?: string
  'filter[client_customer_code_eq]'?: string
  [key: string]: any
}

interface CreateActivityRequest {
  activity_type: string
  title: string
  client_customer_code: string
  description?: string
  status?: 'open' | 'closed'
  priority?: 'low' | 'medium' | 'high' | 'urgent'
  related_policy_id?: number
  related_document_id?: number
  follow_up_date?: string
}

interface UpdateActivityRequest {
  title?: string
  description?: string
  status?: 'open' | 'closed'
  priority?: 'low' | 'medium' | 'high' | 'urgent'
  follow_up_date?: string
  related_policy_id?: number
  related_document_id?: number
}

export const activitiesApi = {
  /**
   * Get all activities with pagination and filters
   */
  getAll(params: ActivitySearchParams = {}): Promise<AxiosResponse<PaginatedResponse<ClientActivity>>> {
    return api.get(ACTIVITIES_BASE, { params })
  },

  /**
   * Get single activity by ID
   */
  getById(id: number): Promise<AxiosResponse<ClientActivity>> {
    return api.get(`${ACTIVITIES_BASE}/${id}`)
  },

  /**
   * Create new activity
   */
  create(activityData: CreateActivityRequest): Promise<AxiosResponse<ClientActivity>> {
    return api.post(ACTIVITIES_BASE, activityData)
  },

  /**
   * Update activity
   */
  update(id: number, updates: UpdateActivityRequest): Promise<AxiosResponse<ClientActivity>> {
    return api.put(`${ACTIVITIES_BASE}/${id}`, updates)
  },

  /**
   * Delete activity
   */
  delete(id: number): Promise<AxiosResponse<void>> {
    return api.delete(`${ACTIVITIES_BASE}/${id}`)
  },

  /**
   * Mark activity as complete
   */
  markComplete(id: number): Promise<AxiosResponse<ClientActivity>> {
    return api.post(`${ACTIVITIES_BASE}/${id}/complete`)
  },

  /**
   * Reopen completed activity
   */
  reopen(id: number): Promise<AxiosResponse<ClientActivity>> {
    return api.post(`${ACTIVITIES_BASE}/${id}/reopen`)
  },

  /**
   * Get activities for a specific client
   */
  getByClient(customerCode: string, params: ActivitySearchParams = {}): Promise<AxiosResponse<ClientActivity[]>> {
    return api.get(`/clients/${customerCode}/activities`, { params })
  },

  /**
   * Get activities for a specific policy
   */
  getByPolicy(policyId: number, params: ActivitySearchParams = {}): Promise<AxiosResponse<ClientActivity[]>> {
    return api.get(`/policies/${policyId}/activities`, { params })
  }
}

export default activitiesApi
