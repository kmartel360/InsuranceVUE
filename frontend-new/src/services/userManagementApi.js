import axios from 'axios'
import { API_BASE_URL } from '@/config/api'

const api = axios.create({
  baseURL: API_BASE_URL ? `${API_BASE_URL}/api` : '/api',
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

const userManagementApi = {
  /**
   * Get all users with optional filtering
   * @param {Object} params - Query parameters (search, active, role, page, per_page)
   * @returns {Promise} Response with users array and pagination
   */
  async getUsers(params = {}) {
    const response = await api.get('/users', { params })
    return response.data
  },

  /**
   * Get a single user by ID
   * @param {number} userId - User ID
   * @returns {Promise} Response with user object
   */
  async getUser(userId) {
    const response = await api.get(`/users/${userId}`)
    return response.data
  },

  /**
   * Create a new user
   * @param {Object} userData - User data (email, password, username, active, is_admin, role_ids)
   * @returns {Promise} Response with created user
   */
  async createUser(userData) {
    const response = await api.post('/users', userData)
    return response.data
  },

  /**
   * Update an existing user
   * @param {number} userId - User ID
   * @param {Object} userData - Updated user data (username, email, active, is_admin, role_ids)
   * @returns {Promise} Response with updated user
   */
  async updateUser(userId, userData) {
    const response = await api.put(`/users/${userId}`, userData)
    return response.data
  },

  /**
   * Delete (deactivate) a user
   * @param {number} userId - User ID
   * @returns {Promise} Response with success message
   */
  async deleteUser(userId) {
    const response = await api.delete(`/users/${userId}`)
    return response.data
  },

  /**
   * Reset a user's password
   * @param {number} userId - User ID
   * @param {string} newPassword - New password
   * @returns {Promise} Response with success message
   */
  async resetPassword(userId, newPassword) {
    const response = await api.post(`/users/${userId}/reset-password`, {
      new_password: newPassword,
    })
    return response.data
  },

  /**
   * Get all available roles
   * @returns {Promise} Response with roles array
   */
  async getRoles() {
    const response = await api.get('/users/roles')
    return response.data
  },
}

export default userManagementApi
