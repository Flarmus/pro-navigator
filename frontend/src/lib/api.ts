export type Role = 'student' | 'counselor' | 'partner' | 'admin'

export interface User {
  id: string
  email: string
  full_name: string
  role: Role
  grade: number | null
  municipality: string | null
  school: string | null
}

export type OrgKind = 'university' | 'college' | 'extra_education' | 'enterprise'

export const ORG_KIND_LABEL: Record<OrgKind, string> = {
  extra_education: 'Дополнительное образование',
  college: 'Колледж или техникум',
  university: 'Вуз',
  enterprise: 'Предприятие',
}

export interface RegisterBody {
  role: Exclude<Role, 'admin'>
  email: string
  password: string
  full_name: string
  municipality: string
  school?: string
  grade?: number
  class_code?: string
  position?: string
  organization_id?: string
  organization_name?: string
  organization_kind?: OrgKind
  consent_personal_data: boolean
  guardian_consent: boolean
}

export interface RegisterResult {
  status: 'active' | 'pending' | 'rejected'
  message: string
  access_token: string | null
}

const TOKEN_KEY = 'navigator.token'

export const tokenStore = {
  get(): string | null {
    try {
      return localStorage.getItem(TOKEN_KEY)
    } catch {
      return null
    }
  },
  set(token: string | null) {
    try {
      if (token) localStorage.setItem(TOKEN_KEY, token)
      else localStorage.removeItem(TOKEN_KEY)
    } catch {
      /* приватный режим браузера: работаем без сохранения */
    }
  },
}

export class ApiError extends Error {
  status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers)
  if (init.body && !headers.has('Content-Type')) headers.set('Content-Type', 'application/json')
  const token = tokenStore.get()
  if (token) headers.set('Authorization', `Bearer ${token}`)

  const resp = await fetch(`/api${path}`, { ...init, headers })
  if (!resp.ok) {
    let detail = resp.statusText
    try {
      const body = await resp.json()
      if (typeof body.detail === 'string') detail = body.detail
    } catch {
      /* тело без JSON */
    }
    throw new ApiError(resp.status, detail)
  }
  return resp.status === 204 ? (undefined as T) : resp.json()
}
