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

const ACTIVITIES_BASE = '/activities'

export const activitiesApi = {
  /**
   * Get all activities with pagination and filters
   * @param {Object} params - Query parameters
   * @param {number} params.page - Page number
   * @param {number} params.limit - Items per page
   * @param {string} params.sort - Sort field (created_at, follow_up_date, priority, status)
   * @param {string} params.order - Sort order (asc, desc)
   * @param {string} params.include - Comma-separated includes (client, policy, document, created_by)
   * @param {string} params.filter[field_operator] - Filter by field (e.g., filter[status_eq]=open)
   */
  getAll(params = {}) {
    return api.get(ACTIVITIES_BASE, { params })
  },

  /**
   * Get single activity by ID
   * @param {number} id - Activity ID
   */
  getById(id) {
    return api.get(`${ACTIVITIES_BASE}/${id}`)
  },

  /**
   * Create new activity
   * @param {Object} activityData - Activity data
   * @param {string} activityData.activity_type - Type of activity (manual, policy_change, etc.)
   * @param {string} activityData.title - Activity title
   * @param {string} activityData.client_customer_code - Client customer code
   * @param {string} activityData.description - Optional description
   * @param {string} activityData.status - open or closed (default: open)
   * @param {string} activityData.priority - low, medium, high, urgent (default: medium)
   * @param {number} activityData.related_policy_id - Optional policy ID
   * @param {number} activityData.related_document_id - Optional document ID
   * @param {string} activityData.follow_up_date - Optional follow-up date (YYYY-MM-DD)
   */
  create(activityData) {
    return api.post(ACTIVITIES_BASE, activityData)
  },

  /**
   * Update activity
   * @param {number} id - Activity ID
   * @param {Object} updates - Fields to update
   */
  update(id, updates) {
    return api.put(`${ACTIVITIES_BASE}/${id}`, updates)
  },

  /**
   * Delete activity
   * @param {number} id - Activity ID
   */
  delete(id) {
    return api.delete(`${ACTIVITIES_BASE}/${id}`)
  },

  /**
   * Close multiple activities at once
   * @param {Array<number>} activityIds - Array of activity IDs to close
   */
  bulkClose(activityIds) {
    return api.post(`${ACTIVITIES_BASE}/bulk-close`, {
      activity_ids: activityIds
    })
  },

  /**
   * Reopen multiple closed activities at once
   * @param {Array<number>} activityIds - Array of activity IDs to reopen
   */
  bulkOpen(activityIds) {
    return api.post(`${ACTIVITIES_BASE}/bulk-open`, {
      activity_ids: activityIds
    })
  },

  /**
   * Get activities for a specific client
   * @param {string} customerCode - Client customer code
   * @param {Object} params - Additional query parameters
   */
  getByClient(customerCode, params = {}) {
    return api.get(ACTIVITIES_BASE, {
      params: {
        ...params,
        'filter[client_customer_code_eq]': customerCode
      }
    })
  },

  /**
   * Get activities for a specific policy
   * @param {number} policyId - Policy ID
   * @param {Object} params - Additional query parameters
   */
  getByPolicy(policyId, params = {}) {
    return api.get(ACTIVITIES_BASE, {
      params: {
        ...params,
        'filter[related_policy_id_eq]': policyId
      }
    })
  },

  /**
   * Get open activities with upcoming follow-ups
   * @param {number} daysAhead - Number of days to look ahead (default: 7)
   */
  getUpcomingFollowUps(daysAhead = 7) {
    const today = new Date().toISOString().split('T')[0]
    const futureDate = new Date()
    futureDate.setDate(futureDate.getDate() + daysAhead)
    const futureDateStr = futureDate.toISOString().split('T')[0]
    
    return api.get(ACTIVITIES_BASE, {
      params: {
        'filter[status_eq]': 'open',
        'filter[follow_up_date_gte]': today,
        'filter[follow_up_date_lte]': futureDateStr,
        sort: 'follow_up_date',
        order: 'asc'
      }
    })
  },

  /**
   * Get activity statistics for dashboard
   * @returns {Promise} Statistics data
   */
  getStatistics() {
    return api.get(`${ACTIVITIES_BASE}/statistics`)
  }
}

export default activitiesApi
