import { useQuery, useQueryClient } from '@tanstack/react-query'
import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from 'react'
import { useNavigate } from 'react-router-dom'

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
  const navigate = useNavigate()
  // Токен — источник истины о сессии: без него пользователь не считается вошедшим,
  // даже если в кеше запросов ещё лежит старый ответ /auth/me.
  const [token, setToken] = useState(tokenStore.get)
  const me = useQuery({
    queryKey: ['me', token],
    queryFn: () => api<User>('/auth/me'),
    enabled: token !== null,
    retry: false,
  })

  const demoLogin = useCallback(
    async (role: Role) => {
      const { access_token } = await api<{ access_token: string }>(`/auth/demo/${role}`, {
        method: 'POST',
      })
      tokenStore.set(access_token)
      await qc.fetchQuery({ queryKey: ['me', access_token], queryFn: () => api<User>('/auth/me') })
      setToken(access_token)
    },
    [qc],
  )

  const logout = useCallback(() => {
    tokenStore.set(null)
    setToken(null)
    qc.clear()
    navigate('/', { replace: true })
  }, [qc, navigate])

  const value = useMemo<AuthState>(
    () => ({
      user: token === null || me.isError ? null : (me.data ?? null),
      loading: token !== null && me.isLoading,
      demoLogin,
      logout,
    }),
    [token, me.data, me.isError, me.isLoading, demoLogin, logout],
  )
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

// eslint-disable-next-line react-refresh/only-export-components
export function useAuth(): AuthState {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth вне AuthProvider')
  return ctx
}
