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
  _initPromise: Promise<void> | null
}

export const useAuthStore = defineStore('auth', {
  state: (): AuthState => ({
    user: null,
    _initPromise: null,
  }),

  getters: {
    isAuthenticated: (state) => !!state.user,
    isAdmin: (state) => state.user?.is_admin ?? false,
  },

  actions: {
    /**
     * Called once on first navigation. Verifies the stored cookie against the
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
      try {
        const { data } = await api.get('/auth/verify')
        this.user = data.user
        // Sync the CSRF token on every page load / session restore.
        // The server reads it from its own cookie and returns it in the body
        // so cross-origin JS can store it for the double-submit pattern.
        if (data.csrf_token) localStorage.setItem('csrf_token', data.csrf_token)
      } catch {
        // No valid cookie or token — clear state silently
        this.clearAuth()
      }
    },

    async login(email: string, password: string) {
      const { data } = await api.post('/auth/login', { email, password })
      this.user = data.user
      // Tokens are stored in httpOnly cookies set by the server.
      // The CSRF token is stored in localStorage so the api.ts interceptor can
      // read it across origins (document.cookie cannot see api subdomain cookies).
      localStorage.setItem('operator', data.user.email)
      if (data.csrf_token) localStorage.setItem('csrf_token', data.csrf_token)
    },

    async logout() {
      try {
        await api.post('/auth/logout')
      } catch {
        // Ignore — clear locally regardless
      } finally {
        this.clearAuth()
      }
    },

    /** Exchange the stored refresh cookie for a new access + refresh cookie pair. */
    async refreshAccessToken(): Promise<void> {
      // POST to /auth/refresh — browser sends the httpOnly refresh_token cookie
      // automatically (path=/api/auth/refresh, withCredentials=true).
      const { data } = await api.post('/auth/refresh')
      // Rotate the stored CSRF token to match the newly-issued access token.
      if (data.csrf_token) localStorage.setItem('csrf_token', data.csrf_token)
    },

    clearAuth() {
      this.user = null
      this._initPromise = null
      localStorage.removeItem('operator')
      localStorage.removeItem('csrf_token')
    },
  },
})
