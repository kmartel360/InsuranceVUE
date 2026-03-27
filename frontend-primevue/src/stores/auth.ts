import { defineStore } from 'pinia'
import { api } from '@/services/api'

interface User {
  id: number
  email: string
  username: string
  is_admin: boolean
  brokerage_id: number | null
  branch_id: number | null
  roles: { id: number; name: string }[]
}

interface AuthState {
  user: User | null
  token: string | null
  refreshToken: string | null
  _initPromise: Promise<void> | null
}

export const useAuthStore = defineStore('auth', {
  state: (): AuthState => ({
    user: null,
    token: localStorage.getItem('auth_token'),
    refreshToken: localStorage.getItem('refresh_token'),
    _initPromise: null,
  }),

  getters: {
    isAuthenticated: (state) => !!state.token && !!state.user,
    isAdmin: (state) => state.user?.is_admin ?? false,
  },

  actions: {
    /**
     * Called once on first navigation. Verifies the stored token against the
     * backend and loads the user object. Subsequent calls return the same
     * cached promise so only one request is ever made.
     */
    init(): Promise<void> {
      if (!this._initPromise) {
        this._initPromise = this._verify()
      }
      return this._initPromise
    },

    async _verify(): Promise<void> {
      if (!this.token) return
      try {
        const { data } = await api.get('/auth/verify')
        this.user = data.user
      } catch {
        // Token is invalid or expired — clear it silently
        this.clearAuth()
      }
    },

    async login(email: string, password: string) {
      const { data } = await api.post('/auth/login', { email, password })
      this.token = data.access_token
      this.refreshToken = data.refresh_token
      this.user = data.user
      localStorage.setItem('auth_token', data.access_token)
      localStorage.setItem('refresh_token', data.refresh_token)
      localStorage.setItem('operator', data.user.email)
    },

    async logout() {
      try {
        await api.post('/auth/logout', {
          refresh_token: this.refreshToken ?? localStorage.getItem('refresh_token'),
        })
      } catch {
        // Ignore — clear locally regardless
      } finally {
        this.clearAuth()
      }
    },

    /** Exchange the stored refresh token for a new access + refresh token pair. */
    async refreshAccessToken(): Promise<string> {
      const storedRefresh = this.refreshToken ?? localStorage.getItem('refresh_token') ?? ''
      if (!storedRefresh) throw new Error('No refresh token available')

      const { data } = await api.post('/auth/refresh', { refresh_token: storedRefresh })
      this.token = data.access_token
      this.refreshToken = data.refresh_token
      localStorage.setItem('auth_token', data.access_token)
      localStorage.setItem('refresh_token', data.refresh_token)
      return data.access_token
    },

    clearAuth() {
      this.token = null
      this.refreshToken = null
      this.user = null
      this._initPromise = null
      localStorage.removeItem('auth_token')
      localStorage.removeItem('refresh_token')
      localStorage.removeItem('operator')
    },
  },
})
