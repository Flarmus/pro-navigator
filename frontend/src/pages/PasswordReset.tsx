import { ArrowLeft, CheckCircle2, Loader2 } from 'lucide-react'
import { useState, type FormEvent, type ReactNode } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'

import { Confetti, Wordmark } from '../components/ui'
import { api } from '../lib/api'
import { useAuth } from '../lib/auth'

function Layout({ children }: { children: ReactNode }) {
  return (
    <div className="flex min-h-dvh flex-col bg-white">
      <header className="mx-auto flex h-16 w-full max-w-[90rem] items-center justify-between px-5 sm:h-[4.5rem] sm:px-10 lg:px-20">
        <Link to="/" aria-label="На главную">
          <Wordmark />
        </Link>
        <Link to="/login" className="inline-flex items-center gap-1.5 text-[0.9375rem] text-slate-500 hover:text-slate-900">
          <ArrowLeft className="size-4" aria-hidden />
          Ко входу
        </Link>
      </header>
      <main className="flex flex-1 items-start justify-center px-5 pt-10 pb-16 sm:items-center sm:pt-0">
        <div className="w-full max-w-sm">{children}</div>
      </main>
      <Confetti className="h-16" />
    </div>
  )
}

function ErrorText({ error }: { error: string | null }) {
  if (!error) return null
  return (
    <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">
      {error}
    </p>
  )
}

export function ForgotPassword() {
  const [email, setEmail] = useState('')
  const [pending, setPending] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [sent, setSent] = useState<string | null>(null)

  async function submit(e: FormEvent) {
    e.preventDefault()
    setPending(true)
    setError(null)
    try {
      const res = await api<{ detail: string }>('/auth/password/forgot', {
        method: 'POST',
        body: JSON.stringify({ email: email.trim() }),
      })
      setSent(res.detail)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Не удалось отправить письмо')
    } finally {
      setPending(false)
    }
  }

  return (
    <Layout>
      {sent ? (
        <div role="status">
          <CheckCircle2 className="size-10 text-emerald-600" aria-hidden />
          <h1 className="display mt-4 text-[2rem]">Проверьте почту</h1>
          <p className="muted mt-3 leading-relaxed">{sent}. Ссылка действует один час.</p>
        </div>
      ) : (
        <>
          <h1 className="display text-[2rem] sm:text-[2.5rem]">Восстановление пароля</h1>
          <p className="muted mt-2">Пришлём ссылку, по которой можно задать новый пароль</p>
          <form onSubmit={submit} className="mt-8 space-y-4">
            <label className="block">
              <span className="mb-1 block text-sm font-medium">Почта</span>
              <input
                type="email"
                required
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="field"
                placeholder="name@school.ru"
              />
            </label>
            <ErrorText error={error} />
            <button type="submit" disabled={pending} className="btn btn-primary w-full">
              {pending && <Loader2 className="size-4 animate-spin" aria-hidden />}
              Отправить ссылку
            </button>
          </form>
        </>
      )}
    </Layout>
  )
}

export function ResetPassword() {
  const { acceptToken } = useAuth()
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const token = params.get('token') ?? ''
  const invite = params.get('invite') === '1'
  const [password, setPassword] = useState('')
  const [repeat, setRepeat] = useState('')
  const [pending, setPending] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function submit(e: FormEvent) {
    e.preventDefault()
    if (password !== repeat) {
      setError('Пароли не совпадают')
      return
    }
    setPending(true)
    setError(null)
    try {
      const res = await api<{ access_token: string | null }>('/auth/password/reset', {
        method: 'POST',
        body: JSON.stringify({ token, password }),
      })
      if (res.access_token) {
        await acceptToken(res.access_token)
        navigate('/app', { replace: true })
      } else {
        // Администратор входит заново: пароль, затем код из письма
        navigate('/login?role=admin&notice=password-set', { replace: true })
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Не удалось сменить пароль')
    } finally {
      setPending(false)
    }
  }

  return (
    <Layout>
      <h1 className="display text-[2rem] sm:text-[2.5rem]">{invite ? 'Добро пожаловать' : 'Новый пароль'}</h1>
      <p className="muted mt-2">
        {invite
          ? 'Задайте пароль администратора. Для администратора он должен быть не короче 12 символов'
          : 'После смены пароля входы на других устройствах закроются'}
      </p>
      {!token ? (
        <p role="alert" className="mt-8 rounded-lg bg-red-50 p-3 text-sm text-red-700">
          В ссылке нет кода. Откройте ссылку из письма целиком или{' '}
          <Link to="/forgot-password" className="underline">
            запросите новую
          </Link>
          .
        </p>
      ) : (
        <form onSubmit={submit} className="mt-8 space-y-4">
          <label className="block">
            <span className="mb-1 block text-sm font-medium">Новый пароль</span>
            <input
              type="password"
              required
              minLength={invite ? 12 : 8}
              autoComplete="new-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="field"
            />
            <span className="mt-1 block text-xs text-slate-500">Не короче 8 символов, буквы и цифры</span>
          </label>
          <label className="block">
            <span className="mb-1 block text-sm font-medium">Повторите пароль</span>
            <input
              type="password"
              required
              autoComplete="new-password"
              value={repeat}
              onChange={(e) => setRepeat(e.target.value)}
              className="field"
            />
          </label>
          <ErrorText error={error} />
          <button type="submit" disabled={pending} className="btn btn-primary w-full">
            {pending && <Loader2 className="size-4 animate-spin" aria-hidden />}
            Сохранить пароль
          </button>
        </form>
      )}
    </Layout>
  )
}
