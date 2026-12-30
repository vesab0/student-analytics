import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react'
import { authApi } from '../api/auth'
import { tokenStore } from '../api/client'
import type { Credentials, User } from '../api/types'

export interface AuthState {
  user: User | null
  loading: boolean
  login: (c: Credentials) => Promise<void>
  logout: () => Promise<void>
}

export const AuthContext = createContext<AuthState | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(() => tokenStore.get() !== null)

  useEffect(() => {
    if (!tokenStore.get()) return
    authApi
      .me()
      .then(setUser)
      // An expired session is cleared by the request itself. Other errors, such as a restarting server, keep the login.
      .catch(() => {})
      .finally(() => setLoading(false))
  }, [])

  // Logged out in another tab.
  useEffect(() => {
    const sync = () => {
      if (!tokenStore.get()) setUser(null)
    }
    window.addEventListener('storage', sync)
    return () => window.removeEventListener('storage', sync)
  }, [])

  const login = useCallback(async (c: Credentials) => {
    const { access_token } = await authApi.login(c)
    tokenStore.set(access_token)
    setUser(await authApi.me())
  }, [])

  const logout = useCallback(async () => {
    try {
      await authApi.logout()
    } finally {
      tokenStore.clear()
      setUser(null)
    }
  }, [])

  return <AuthContext value={{ user, loading, login, logout }}>{children}</AuthContext>
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used within AuthProvider')
  return ctx
}
