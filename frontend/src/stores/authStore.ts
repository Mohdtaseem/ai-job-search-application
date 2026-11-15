import { create } from 'zustand'
import { api, setAuthFailureHandler } from '../lib/api'
import type { User } from '../types'

interface AuthState {
  user: User | null
  isAuthenticated: boolean
  isLoading: boolean
  login: (email: string, password: string) => Promise<void>
  register: (email: string, password: string, fullName?: string) => Promise<void>
  logout: () => Promise<void>
  setUser: (user: User) => void
  checkAuth: () => Promise<void>
}

export const useAuthStore = create<AuthState>()(
  (set, get) => ({
    user: null,
    isAuthenticated: false,
    isLoading: true,

    login: async (email: string, password: string) => {
      await api.post('/auth/login', { email, password })
      // Tokens are set via HttpOnly cookies by backend
      const userResponse = await api.get('/auth/me')
      window.sessionStorage.setItem('ai-job-search-authenticated', '1')
      window.sessionStorage.removeItem('ai-job-search-session-expired')
      set({
        user: userResponse.data,
        isAuthenticated: true,
      })
    },

    register: async (email: string, password: string, fullName?: string) => {
      await api.post('/auth/register', { email, password, full_name: fullName })
      // After registration, auto-login
      await get().login(email, password)
    },

    logout: async () => {
      try {
        await api.post('/auth/logout')
      } finally {
        window.sessionStorage.removeItem('ai-job-search-authenticated')
        window.sessionStorage.removeItem('ai-job-search-session-expired')
      }
      set({
        user: null,
        isAuthenticated: false,
      })
    },

    setUser: (user: User) => {
      set({ user })
    },

    checkAuth: async () => {
      try {
        const response = await api.get('/auth/me')
        set({ user: response.data, isAuthenticated: true, isLoading: false })
      } catch {
        // Not authenticated or token expired
        set({ user: null, isAuthenticated: false, isLoading: false })
      }
    },
  })
)

// Register auth failure handler to avoid circular imports
setAuthFailureHandler(() => {
  const hadAuthenticatedSession = window.sessionStorage.getItem('ai-job-search-authenticated') === '1'
  window.sessionStorage.removeItem('ai-job-search-authenticated')
  if (hadAuthenticatedSession) {
    window.sessionStorage.setItem('ai-job-search-session-expired', '1')
  }
  useAuthStore.setState({ user: null, isAuthenticated: false, isLoading: false })
})
