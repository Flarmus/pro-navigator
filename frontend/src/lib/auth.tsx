import { useQuery, useQueryClient } from '@tanstack/react-query'
import { createContext, startTransition, useCallback, useContext, useMemo, useState, type ReactNode } from 'react'
import { useNavigate } from 'react-router-dom'

import { api, tokenStore, type RegisterBody, type RegisterResult, type User } from './api'

interface AuthState {
  user: User | null
  loading: boolean
  login: (email: string, password: string) => Promise<void>
  /** Регистрация. Школьник сразу входит; заявка профориентолога или партнёра ждёт одобрения. */
  register: (body: RegisterBody) => Promise<RegisterResult>
  logout: () => void
  /** Принять новый токен (после «выйти на всех устройствах» или смены пароля). */
  acceptToken: (token: string) => Promise<void>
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

  const acceptToken = useCallback(
    async (access_token: string) => {
      tokenStore.set(access_token)
      await qc.fetchQuery({ queryKey: ['me', access_token], queryFn: () => api<User>('/auth/me') })
      setToken(access_token)
    },
    [qc],
  )

  const signIn = useCallback(
    async (path: string, body?: object) => {
      const { access_token } = await api<{ access_token: string }>(path, {
        method: 'POST',
        body: body ? JSON.stringify(body) : undefined,
      })
      await acceptToken(access_token)
    },
    [acceptToken],
  )

  const register = useCallback(
    async (body: RegisterBody) => {
      const result = await api<RegisterResult>('/auth/register', { method: 'POST', body: JSON.stringify(body) })
      if (result.access_token) await acceptToken(result.access_token)
      return result
    },
    [acceptToken],
  )

  const login = useCallback(
    (email: string, password: string) => signIn('/auth/login', { email, password }),
    [signIn],
  )

  const logout = useCallback(() => {
    // Роутер меняет адрес в переходе (startTransition). Сброс токена кладём в тот же переход,
    // иначе защищённый маршрут успеет перерисоваться без пользователя и уведёт на экран входа.
    tokenStore.set(null)
    startTransition(() => {
      navigate('/', { replace: true })
      setToken(null)
    })
    qc.clear()
  }, [qc, navigate])

  const value = useMemo<AuthState>(
    () => ({
      user: token === null || me.isError ? null : (me.data ?? null),
      loading: token !== null && me.isLoading,
      login,
      register,
      logout,
      acceptToken,
    }),
    [token, me.data, me.isError, me.isLoading, login, register, logout, acceptToken],
  )
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

// eslint-disable-next-line react-refresh/only-export-components
export function useAuth(): AuthState {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth вне AuthProvider')
  return ctx
}
