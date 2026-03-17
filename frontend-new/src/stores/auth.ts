import { defineStore } from 'pinia'
import axios, { type AxiosError } from 'axios'
import { ref, computed, type Ref, type ComputedRef } from 'vue'
import { getApiUrl } from '@/config/api'
import type { User } from '@/types'

// Set up axios interceptors once
let interceptorsSetup = false

const setupInterceptors = (): void => {
  if (interceptorsSetup) return
  
  // Request interceptor to add auth token
  axios.interceptors.request.use(
    (config) => {
      const token = localStorage.getItem('auth_token')
      if (token) {
        config.headers.Authorization = `Bearer ${token}`
      }
      return config
    },
    (error) => {
      return Promise.reject(error)
    }
  )

  // Response interceptor to handle 401 errors
  axios.interceptors.response.use(
    (response) => response,
    (error: AxiosError) => {
      if (error.response?.status === 401) {
        // Clear auth data
        localStorage.removeItem('auth_token')
        localStorage.removeItem('user')
        delete axios.defaults.headers.common['Authorization']
        
        // Redirect to login
        if (window.location.pathname !== '/login') {
          window.location.href = '/login'
        }
      }
      return Promise.reject(error)
    }
  )
  
  interceptorsSetup = true
}

interface AuthResponse {
  access_token: string
  user: User
}

interface AuthError {
  error: string
}

interface AuthResult {
  success: boolean
  error?: string
}

interface RegisterData {
  email: string
  password: string
  username?: string
  first_name?: string
  last_name?: string
}

interface AuthStore {
  token: Ref<string | null>
  user: Ref<User | null>
  isAuthenticated: ComputedRef<boolean>
  login: (email: string, password: string) => Promise<AuthResult>
  register: (userData: RegisterData) => Promise<AuthResult>
  logout: () => Promise<void>
  clearAuth: () => void
}

export const useAuthStore = defineStore('auth', (): AuthStore => {
  // Set up interceptors
  setupInterceptors()
  
  const token = ref<string | null>(localStorage.getItem('auth_token') || null)
  const user = ref<User | null>(JSON.parse(localStorage.getItem('user') || 'null'))

  const isAuthenticated = computed<boolean>(() => !!token.value)

  const setAuth = (authToken: string, userData: User): void => {
    token.value = authToken
    user.value = userData
    localStorage.setItem('auth_token', authToken)
    localStorage.setItem('user', JSON.stringify(userData))
    
    // Set axios default header
    axios.defaults.headers.common['Authorization'] = `Bearer ${authToken}`
  }

  const clearAuth = (): void => {
    token.value = null
    user.value = null
    localStorage.removeItem('auth_token')
    localStorage.removeItem('user')
    delete axios.defaults.headers.common['Authorization']
  }

  const login = async (email: string, password: string): Promise<AuthResult> => {
    try {
      const response = await axios.post<AuthResponse>(getApiUrl('api/auth/login'), {
        email,
        password,
      })
      
      if (response.data.access_token) {
        setAuth(response.data.access_token, response.data.user)
        return { success: true }
      }
      
      return { success: false, error: 'Invalid response from server' }
    } catch (error) {
      console.error('Login error:', error)
      const axiosError = error as AxiosError<AuthError>
      return { 
        success: false, 
        error: axiosError.response?.data?.error || 'Login failed. Please try again.' 
      }
    }
  }

  const register = async (userData: RegisterData): Promise<AuthResult> => {
    try {
      const response = await axios.post<AuthResponse>(getApiUrl('api/auth/register'), userData)
      
      if (response.data.access_token) {
        setAuth(response.data.access_token, response.data.user)
        return { success: true }
      }
      
      return { success: false, error: 'Invalid response from server' }
    } catch (error) {
      console.error('Registration error:', error)
      const axiosError = error as AxiosError<AuthError>
      return { 
        success: false, 
        error: axiosError.response?.data?.error || 'Registration failed. Please try again.' 
      }
    }
  }

  const logout = async (): Promise<void> => {
    try {
      await axios.post(getApiUrl('api/auth/logout'))
    } catch (error) {
      console.error('Logout error:', error)
    } finally {
      clearAuth()
    }
  }

  // Initialize axios header if token exists
  if (token.value) {
    axios.defaults.headers.common['Authorization'] = `Bearer ${token.value}`
  }

  return {
    token,
    user,
    isAuthenticated,
    login,
    register,
    logout,
    clearAuth,
  }
})
