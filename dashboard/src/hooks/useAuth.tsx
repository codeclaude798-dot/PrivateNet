import {
  useState,
  useEffect,
  useCallback,
  createContext,
  useContext,
  type ReactNode,
} from 'react'
import { api, tokenStorage } from '../services/api'
import type { User, LoginRequest } from '../types'

// ----------------------------------------------------------------
// Context shape
// ----------------------------------------------------------------
interface AuthContextValue {
  user: User | null
  isAuthenticated: boolean
  isLoading: boolean
  loading: boolean
  login: (credentials: LoginRequest) => Promise<void>
  logout: () => Promise<void>
}

// ----------------------------------------------------------------
// Context
// ----------------------------------------------------------------
const AuthContext = createContext<AuthContextValue | undefined>(undefined)

// ----------------------------------------------------------------
// Provider
// ----------------------------------------------------------------
export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [isLoading, setIsLoading] = useState<boolean>(true)

  // On mount: restore session from token
  useEffect(() => {
    const token = tokenStorage.get()
    if (!token) {
      setIsLoading(false)
      return
    }

    let cancelled = false
    api.auth
      .me()
      .then((u) => {
        if (!cancelled) setUser(u)
      })
      .catch(() => {
        tokenStorage.remove()
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false)
      })

    return () => {
      cancelled = true
    }
  }, [])

  // Listen for 401 auto-logout event from the axios interceptor
  useEffect(() => {
    const handler = () => {
      setUser(null)
    }
    window.addEventListener('privatenet:unauthorized', handler)
    return () => window.removeEventListener('privatenet:unauthorized', handler)
  }, [])

  const login = useCallback(async (credentials: LoginRequest) => {
    const response = await api.auth.login(credentials)
    setUser(response.user)
  }, [])

  const logout = useCallback(async () => {
    await api.auth.logout()
    setUser(null)
  }, [])

  const value: AuthContextValue = {
    user,
    isAuthenticated: user !== null,
    isLoading,
    loading: isLoading,
    login,
    logout,
  }

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

// ----------------------------------------------------------------
// Hook
// ----------------------------------------------------------------
export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext)
  if (ctx === undefined) {
    throw new Error('useAuth must be used within an AuthProvider')
  }
  return ctx
}

export default useAuth
