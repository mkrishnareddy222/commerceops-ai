import {
  createContext,
  type ReactNode,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from 'react'

import { api } from '../api/client'
import type { User } from '../types'

interface AuthContextValue {
  user: User | null
  restoring: boolean
  isApprover: boolean
  login: (email: string, password: string) => Promise<void>
  signup: (email: string, password: string, displayName: string) => Promise<void>
  logout: () => Promise<void>
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [restoring, setRestoring] = useState(true)

  useEffect(() => {
    let cancelled = false

    async function restore() {
      if (!api.getAccessToken()) {
        setRestoring(false)
        return
      }

      try {
        const me = await api.getMe()
        if (!cancelled) setUser(me)
      } catch {
        api.clearTokens()
      } finally {
        if (!cancelled) setRestoring(false)
      }
    }

    void restore()
    return () => {
      cancelled = true
    }
  }, [])

  const login = useCallback(async (email: string, password: string) => {
    const tokens = await api.login(email, password)
    api.setTokens(tokens)
    setUser(await api.getMe())
  }, [])

  const signup = useCallback(
    async (email: string, password: string, displayName: string) => {
      await api.signup({ email, password, display_name: displayName })
      const tokens = await api.login(email, password)
      api.setTokens(tokens)
      setUser(await api.getMe())
    },
    [],
  )

  const logout = useCallback(async () => {
    try {
      await api.logout()
    } catch {
      // Session revocation is best effort; tokens are cleared regardless.
    }
    api.clearTokens()
    setUser(null)
  }, [])

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      restoring,
      isApprover: user !== null && (user.role === 'approver' || user.role === 'admin'),
      login,
      signup,
      logout,
    }),
    [user, restoring, login, signup, logout],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth must be used inside AuthProvider')
  return context
}
