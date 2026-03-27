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

// ---------------------------------------------------------------------------
// 401 response interceptor — transparent access-token refresh
// ---------------------------------------------------------------------------
// Requests that arrive while a refresh is already in-flight are queued and
// retried with the new token once the refresh completes.
type QueueEntry = { resolve: (token: string) => void; reject: (err: unknown) => void }
let _isRefreshing = false
let _failedQueue: QueueEntry[] = []

function _drainQueue(err: unknown, token: string | null) {
  _failedQueue.forEach(({ resolve, reject }) => (err ? reject(err) : resolve(token!)))
  _failedQueue = []
}

type RetryConfig = InternalAxiosRequestConfig & { _retry?: boolean }

api.interceptors.response.use(
  (res) => res,
  async (error: AxiosError<{ error?: string; message?: string }>) => {
    if (error.response?.status === 409) {
      return Promise.reject({ type: 'VERSION_CONFLICT', ...error.response.data })
    }

    const originalRequest = error.config as RetryConfig
    const url = originalRequest?.url ?? ''

    // Don't attempt refresh for login/refresh endpoints or already-retried requests
    const skipRefresh =
      !error.response ||
      error.response.status !== 401 ||
      originalRequest?._retry ||
      url.includes('/auth/login') ||
      url.includes('/auth/refresh')

    if (skipRefresh) return Promise.reject(error)

    // Another refresh is already in-flight — queue this request
    if (_isRefreshing) {
      return new Promise<string>((resolve, reject) => {
        _failedQueue.push({ resolve, reject })
      }).then((token) => {
        originalRequest.headers = originalRequest.headers ?? {}
        originalRequest.headers.Authorization = `Bearer ${token}`
        return api(originalRequest)
      })
    }

    originalRequest._retry = true
    _isRefreshing = true

    try {
      // Dynamic import avoids circular module dependency (auth.ts → api.ts → auth.ts)
      const { useAuthStore } = await import('@/stores/auth')
      const auth = useAuthStore()
      const newToken = await auth.refreshAccessToken()
      _drainQueue(null, newToken)
      originalRequest.headers = originalRequest.headers ?? {}
      originalRequest.headers.Authorization = `Bearer ${newToken}`
      return api(originalRequest)
    } catch (refreshErr) {
      const { useAuthStore } = await import('@/stores/auth')
      useAuthStore().clearAuth()
      _drainQueue(refreshErr, null)
      return Promise.reject(refreshErr)
    } finally {
      _isRefreshing = false
    }
  },
)
