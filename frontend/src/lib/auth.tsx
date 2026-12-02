import { useQuery, useQueryClient } from '@tanstack/react-query'
import { createContext, useCallback, useContext, useMemo, type ReactNode } from 'react'

import { api, tokenStore, type Role, type User } from './api'

interface AuthState {
  user: User | null
  loading: boolean
  demoLogin: (role: Role) => Promise<void>
  logout: () => void
}

const AuthContext = createContext<AuthState | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const qc = useQueryClient()
  const me = useQuery({
    queryKey: ['me'],
    queryFn: () => api<User>('/auth/me'),
    enabled: tokenStore.get() !== null,
    retry: false,
  })

  const demoLogin = useCallback(
    async (role: Role) => {
      const { access_token } = await api<{ access_token: string }>(`/auth/demo/${role}`, {
        method: 'POST',
      })
      tokenStore.set(access_token)
      await qc.fetchQuery({ queryKey: ['me'], queryFn: () => api<User>('/auth/me') })
    },
    [qc],
  )

  const logout = useCallback(() => {
    tokenStore.set(null)
    qc.clear()
    qc.setQueryData(['me'], null)
  }, [qc])

  const value = useMemo<AuthState>(
    () => ({
      user: me.isError ? null : (me.data ?? null),
      loading: me.isLoading,
      demoLogin,
      logout,
    }),
    [me.data, me.isError, me.isLoading, demoLogin, logout],
  )
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

// eslint-disable-next-line react-refresh/only-export-components
export function useAuth(): AuthState {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth вне AuthProvider')
  return ctx
}
