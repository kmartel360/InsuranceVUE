import { defineStore } from 'pinia'
import { api } from '@/services/api'

interface User {
  id: number
  email: string
  name: string
  is_admin: boolean
}

interface AuthState {
  user: User | null
  token: string | null
}

export const useAuthStore = defineStore('auth', {
  state: (): AuthState => ({
    user: null,
    token: localStorage.getItem('auth_token'),
  }),

  getters: {
    isAuthenticated: (state) => !!state.token,
    isAdmin: (state) => state.user?.is_admin ?? false,
  },

  actions: {
    async login(email: string, password: string) {
      const { data } = await api.post('/auth/login', { email, password })
      this.token = data.token
      this.user = data.user
      localStorage.setItem('auth_token', data.token)
      localStorage.setItem('operator', data.user.email)
    },

    logout() {
      this.token = null
      this.user = null
      localStorage.removeItem('auth_token')
      localStorage.removeItem('operator')
    },

    async fetchCurrentUser() {
      if (!this.token) return
      try {
        const { data } = await api.get('/auth/me')
        this.user = data.user
      } catch {
        this.logout()
      }
    },
  },
})
