import axios, { type AxiosInstance } from 'axios'
import { API_BASE_URL } from '@/config/api'
import type { User, Role, PaginationParams, PaginatedResponse } from '@/types'

const api: AxiosInstance = axios.create({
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

interface UserSearchParams extends PaginationParams {
  search?: string
  active?: boolean
  role?: string
  brokerage_id?: number
}

interface CreateUserRequest {
  email: string
  password: string
  username?: string
  active?: boolean
  is_admin?: boolean
  role_ids?: number[]
  confirmed?: boolean
  first_name?: string
  last_name?: string
  brokerage_id?: number | null
  branch_id?: number | null
  user_level?: string
  department?: string
  employment_type?: string
  employee_number?: string
  hire_date?: string | null
  license_number?: string
  license_expiry?: string | null
  license_province?: string
}

interface UpdateUserRequest {
  username?: string
  email?: string
  active?: boolean
  is_admin?: boolean
  role_ids?: number[]
  first_name?: string
  last_name?: string
  brokerage_id?: number | null
  branch_id?: number | null
  user_level?: string
  department?: string
  employment_type?: string
  employee_number?: string
  hire_date?: string | null
  license_number?: string
  license_expiry?: string | null
  license_province?: string
}

const userManagementApi = {
  /**
   * Get all users with optional filtering
   */
  async getUsers(params: UserSearchParams = {}): Promise<PaginatedResponse<User>> {
    const response = await api.get<PaginatedResponse<User>>('/users', { params })
    return response.data
  },

  /**
   * Get a single user by ID
   */
  async getUser(userId: number): Promise<User> {
    const response = await api.get<{ data: User }>(`/users/${userId}`)
    return response.data.data
  },

  /**
   * Create a new user
   */
  async createUser(userData: CreateUserRequest): Promise<User> {
    const response = await api.post<{ message: string; data: User }>('/users', userData)
    return response.data.data
  },

  /**
   * Update an existing user
   */
  async updateUser(userId: number, userData: UpdateUserRequest): Promise<User> {
    const response = await api.put<{ message: string; data: User }>(`/users/${userId}`, userData)
    return response.data.data
  },

  /**
   * Delete (deactivate) a user
   */
  async deleteUser(userId: number): Promise<{ message: string }> {
    const response = await api.delete<{ message: string }>(`/users/${userId}`)
    return response.data
  },

  /**
   * Reset a user's password
   */
  async resetPassword(userId: number, newPassword: string): Promise<{ message: string }> {
    const response = await api.post<{ message: string }>(`/users/${userId}/reset-password`, {
      new_password: newPassword,
    })
    return response.data
  },

  /**
   * Get all available roles
   */
  async getRoles(): Promise<{ data: Role[] }> {
    const response = await api.get<{ data: Role[] }>('/users/roles')
    return response.data
  },
}

export default userManagementApi
