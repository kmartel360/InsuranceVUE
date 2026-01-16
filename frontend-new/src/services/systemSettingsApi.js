import axios from 'axios'
import { API_BASE_URL } from '@/config/api'

const api = axios.create({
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

// System Settings API
export const systemSettingsApi = {
  /**
   * Get all system settings or filter by category
   * @param {Object} params - Query parameters
   * @param {string} params.category - Filter by category (documents, certificates, system, pagination, categories)
   * @param {boolean} params.include_non_editable - Include read-only settings (default: true)
   * @param {string} params.search - Search in key, description
   * @returns {Promise} API response with settings data
   */
  getAll(params = {}) {
    const queryParams = new URLSearchParams()
    
    if (params.category) {
      queryParams.append('category', params.category)
    }
    
    if (params.include_non_editable !== undefined) {
      queryParams.append('include_non_editable', params.include_non_editable)
    }
    
    if (params.search) {
      queryParams.append('search', params.search)
    }
    
    const queryString = queryParams.toString()
    return api.get(`/system-settings${queryString ? '?' + queryString : ''}`)
  },

  /**
   * Get a single system setting by ID
   * @param {number} settingId - Setting ID
   * @returns {Promise} API response with setting data
   */
  getOne(settingId) {
    return api.get(`/system-settings/${settingId}`)
  },

  /**
   * Update a system setting value
   * @param {number} settingId - Setting ID
   * @param {Object} data - Update data
   * @param {*} data.value - New value (will be converted to appropriate type)
   * @returns {Promise} API response with updated setting
   */
  update(settingId, data) {
    return api.put(`/system-settings/${settingId}`, data)
  },

  /**
   * Clear settings cache
   * @returns {Promise} API response
   */
  clearCache() {
    return api.post('/system-settings/cache/clear')
  },

  /**
   * Get list of all setting categories with counts
   * @returns {Promise} API response with categories
   */
  getCategories() {
    return api.get('/system-settings/categories')
  }
}

export default systemSettingsApi
