import axios, { type AxiosInstance, type AxiosResponse } from 'axios'
import { API_BASE_URL } from '@/config/api'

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

interface SystemSetting {
  id: number
  key: string
  value: string | number | boolean
  value_type: 'string' | 'integer' | 'boolean' | 'select'
  category: string
  description?: string
  is_editable: boolean
  select_options?: string[]
}

interface SystemSettingSearchParams {
  category?: string
  include_non_editable?: boolean
  search?: string
}

interface SystemSettingCategory {
  category: string
  count: number
}

// System Settings API
export const systemSettingsApi = {
  /**
   * Get all system settings or filter by category
   */
  getAll(params: SystemSettingSearchParams = {}): Promise<AxiosResponse<SystemSetting[]>> {
    const queryParams = new URLSearchParams()
    
    if (params.category) {
      queryParams.append('category', params.category)
    }
    
    if (params.include_non_editable !== undefined) {
      queryParams.append('include_non_editable', String(params.include_non_editable))
    }
    
    if (params.search) {
      queryParams.append('search', params.search)
    }
    
    const queryString = queryParams.toString()
    return api.get(`/system-settings${queryString ? '?' + queryString : ''}`)
  },

  /**
   * Get a single system setting by ID
   */
  getOne(settingId: number): Promise<AxiosResponse<SystemSetting>> {
    return api.get(`/system-settings/${settingId}`)
  },

  /**
   * Update a system setting value
   */
  update(settingId: number, data: { value: string | number | boolean }): Promise<AxiosResponse<SystemSetting>> {
    return api.put(`/system-settings/${settingId}`, data)
  },

  /**
   * Clear settings cache
   */
  clearCache(): Promise<AxiosResponse<{ message: string }>> {
    return api.post('/system-settings/cache/clear')
  },

  /**
   * Get list of all setting categories with counts
   */
  getCategories(): Promise<AxiosResponse<SystemSettingCategory[]>> {
    return api.get('/system-settings/categories')
  }
}

export default systemSettingsApi
