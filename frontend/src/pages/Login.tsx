import { ArrowLeft, Loader2 } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'

import { Confetti, Wordmark } from '../components/ui'
import { ApiError, type Role } from '../lib/api'
import { useAuth } from '../lib/auth'

const ROLES: Record<Role, { title: string; hint: string }> = {
  student: { title: 'Вход для школьника', hint: 'Гипотезы профессий, маршруты и профпробы' },
  counselor: { title: 'Вход для профориентолога', hint: 'Ученики, их маршруты и отзывы после проб' },
  partner: { title: 'Вход для партнёра', hint: 'События и профпробы вашей организации' },
  admin: { title: 'Вход для администратора', hint: 'Качество графа возможностей и модерация' },
}


function isRole(value: string | null): value is Role {
  return value !== null && value in ROLES
}

export default function Login() {
  const { login, verifyCode } = useAuth()
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const role = isRole(params.get('role')) ? (params.get('role') as Role) : null

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [pending, setPending] = useState(false)
  const [error, setError] = useState<string | null>(null)
  // Шаг с кодом из письма (вход администратора)
  const [codeToken, setCodeToken] = useState<string | null>(null)
  const [code, setCode] = useState('')
  const notice = params.get('notice')

  async function submit(e: FormEvent) {
    e.preventDefault()
    setPending(true)
    setError(null)
    try {
      if (codeToken) {
        await verifyCode(codeToken, code)
      } else {
        const step = await login(email.trim(), password)
        if (step) {
          setCodeToken(step.codeToken)
          return
        }
      }
      navigate('/app', { replace: true })
    } catch (err) {
      if (codeToken && err instanceof ApiError && err.message.includes('Войдите заново')) {
        setCodeToken(null)
        setCode('')
      }
      setError(
        err instanceof ApiError && err.status === 422
          ? 'Проверьте адрес почты'
          : err instanceof Error
            ? err.message
            : 'Не удалось войти',
      )
    } finally {
      setPending(false)
    }
  }

  return (
    <div className="flex min-h-dvh flex-col bg-white">
      <header className="mx-auto flex h-16 w-full max-w-[90rem] items-center justify-between px-5 sm:h-[4.5rem] sm:px-10 lg:px-20">
        <Link to="/" aria-label="На главную">
          <Wordmark />
        </Link>
        <Link to="/" className="inline-flex items-center gap-1.5 text-[0.9375rem] text-slate-500 hover:text-slate-900">
          <ArrowLeft className="size-4" aria-hidden />
          На главную
        </Link>
      </header>

      <main className="flex flex-1 items-start justify-center px-5 pt-10 pb-16 sm:items-center sm:pt-0">
        <div className="w-full max-w-sm">
          <h1 className="display text-[2rem] sm:text-[2.5rem]">{role ? ROLES[role].title : 'Вход'}</h1>
          <p className="muted mt-2">{role ? ROLES[role].hint : 'Войдите, чтобы открыть свой кабинет'}</p>

          {notice === 'password-set' && !codeToken && (
            <p role="status" className="mt-6 rounded-lg bg-emerald-50 p-3 text-sm text-emerald-800">
              Пароль сохранён. Войдите с ним, и на почту придёт код подтверждения.
            </p>
          )}
          <form onSubmit={submit} className="mt-8 space-y-4">
            {codeToken ? (
              <label className="block">
                <span className="mb-1 block text-sm font-medium">Код из письма</span>
                <input
                  inputMode="numeric"
                  autoComplete="one-time-code"
                  required
                  maxLength={6}
                  value={code}
                  onChange={(e) => setCode(e.target.value.replace(/\D/g, ''))}
                  className="field text-center font-mono text-xl tracking-[0.5em]"
                />
                <span className="mt-1 block text-xs text-slate-500">
                  Отправили на {email.trim()}. Код действует 10 минут.
                </span>
              </label>
            ) : (
              <>
              <label className="block">
                <span className="mb-1 block text-sm font-medium">Почта</span>
                <input
                  type="email"
                  name="email"
                  autoComplete="username"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="field"
                  placeholder="name@school.ru"
                />
              </label>
              <label className="block">
                <span className="mb-1 block text-sm font-medium">Пароль</span>
                <input
                  type="password"
                  name="password"
                  autoComplete="current-password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="field"
                />
              </label>
              <p className="-mt-1 text-right text-sm">
                <Link to="/forgot-password" className="text-slate-500 underline underline-offset-4 hover:text-slate-900">
                  Забыли пароль?
                </Link>
              </p>
              </>
            )}
            {error && (
              <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">
                {error}
              </p>
            )}
            <button type="submit" disabled={pending} className="btn btn-primary w-full">
              {pending && <Loader2 className="size-4 animate-spin" aria-hidden />}
              {codeToken ? 'Подтвердить' : 'Войти'}
            </button>
            {codeToken && (
              <button
                type="button"
                disabled={pending}
                onClick={async () => {
                  // Пароль ещё в форме: повторный вход отправляет новый код, прежний гаснет
                  setError(null)
                  setCode('')
                  try {
                    const step = await login(email.trim(), password)
                    if (step) setCodeToken(step.codeToken)
                  } catch (err) {
                    setCodeToken(null)
                    setError(err instanceof Error ? err.message : 'Не удалось отправить код')
                  }
                }}
                className="btn btn-outline w-full"
              >
                Отправить код заново
              </button>
            )}
          </form>

          {role !== 'admin' && (
            <p className="mt-6 text-center text-[0.9375rem] text-slate-500">
              Нет аккаунта?{' '}
              <Link
                to={role ? `/register?role=${role}` : '/register'}
                className="font-medium text-slate-900 underline underline-offset-4"
              >
                Зарегистрироваться
              </Link>
            </p>
          )}
        </div>
      </main>
      <Confetti className="h-16" />
    </div>
  )
}
