import axios, { type AxiosInstance, type AxiosError, type InternalAxiosRequestConfig } from 'axios'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? ''

export const api: AxiosInstance = axios.create({
  baseURL: API_BASE_URL ? `${API_BASE_URL}/api` : '/api',
})

// Attach auth token + operator header on every request
api.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  const token = localStorage.getItem('auth_token')
  if (token) config.headers.Authorization = `Bearer ${token}`

  const operator = localStorage.getItem('operator') ?? 'system'
  config.headers['X-Operator'] = operator

  if (!(config.data instanceof FormData)) {
    config.headers['Content-Type'] = 'application/json'
  }
  return config
})

// Normalise error responses
api.interceptors.response.use(
  (res) => res,
  (error: AxiosError<{ error?: string; message?: string }>) => {
    if (error.response?.status === 409) {
      return Promise.reject({ type: 'VERSION_CONFLICT', ...error.response.data })
    }
    // On 401, clear the stored token so the router guard redirects to /login
    // on the next navigation. Do NOT do a hard window.location redirect here —
    // that bypasses Vue Router and causes flash/loop issues.
    if (error.response?.status === 401) {
      const url = error.config?.url ?? ''
      // Don't clear token if the 401 came from the login or verify endpoint itself
      if (!url.includes('/auth/login') && !url.includes('/auth/verify')) {
        localStorage.removeItem('auth_token')
        localStorage.removeItem('operator')
      }
    }
    return Promise.reject(error)
  },
)
