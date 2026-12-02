import { Briefcase, Building2, Compass, GraduationCap, Loader2, ShieldCheck } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'

import type { Role } from '../lib/api'
import { useAuth } from '../lib/auth'

const ROLES: { role: Role; title: string; text: string; icon: typeof Compass }[] = [
  {
    role: 'student',
    title: 'Я школьник',
    text: 'Получить гипотезы и маршрут к профессии',
    icon: GraduationCap,
  },
  {
    role: 'counselor',
    title: 'Я профориентолог',
    text: 'Смотреть и корректировать маршруты учеников',
    icon: Briefcase,
  },
  {
    role: 'partner',
    title: 'Я партнёр',
    text: 'Публиковать пробы, экскурсии и стажировки',
    icon: Building2,
  },
  {
    role: 'admin',
    title: 'Администратор',
    text: 'Качество и согласованность графа данных',
    icon: ShieldCheck,
  },
]

export default function Landing() {
  const { demoLogin } = useAuth()
  const navigate = useNavigate()
  const [pending, setPending] = useState<Role | null>(null)
  const [error, setError] = useState<string | null>(null)

  async function enter(role: Role) {
    setPending(role)
    setError(null)
    try {
      await demoLogin(role)
      navigate('/app')
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Не удалось войти')
    } finally {
      setPending(null)
    }
  }

  return (
    <main className="mx-auto flex min-h-dvh max-w-md flex-col px-4 py-8">
      <header className="mb-8">
        <div className="mb-4 flex size-12 items-center justify-center rounded-2xl bg-brand-700 text-white">
          <Compass className="size-7" aria-hidden />
        </div>
        <h1 className="text-2xl font-bold tracking-tight">Профессиональный навигатор</h1>
        <p className="mt-2 text-slate-600 dark:text-slate-400">
          Превращаем результаты профориентационной диагностики в маршрут к профессии: от
          экскурсии и профпробы до колледжа, вуза и работодателя Свердловской области.
        </p>
      </header>

      <section aria-labelledby="demo-title" className="space-y-3">
        <h2 id="demo-title" className="text-sm font-semibold text-slate-500 uppercase">
          Демо-вход
        </h2>
        {ROLES.map(({ role, title, text, icon: Icon }) => (
          <button
            key={role}
            type="button"
            onClick={() => enter(role)}
            disabled={pending !== null}
            className="flex min-h-16 w-full items-center gap-4 rounded-2xl border border-slate-200 bg-white p-4 text-left shadow-sm transition hover:border-brand-500 active:scale-[0.99] disabled:opacity-60 dark:border-slate-800 dark:bg-slate-900"
          >
            <span className="flex size-11 shrink-0 items-center justify-center rounded-xl bg-brand-50 text-brand-700 dark:bg-brand-900 dark:text-brand-100">
              {pending === role ? (
                <Loader2 className="size-5 animate-spin" aria-hidden />
              ) : (
                <Icon className="size-5" aria-hidden />
              )}
            </span>
            <span>
              <span className="block font-semibold">{title}</span>
              <span className="block text-sm text-slate-500 dark:text-slate-400">{text}</span>
            </span>
          </button>
        ))}
        {error && (
          <p role="alert" className="rounded-xl bg-red-50 p-3 text-sm text-red-700">
            {error}
          </p>
        )}
      </section>

      <footer className="mt-auto pt-10 text-xs text-slate-400">
        Прототип. Данные об организациях собраны из открытых источников, даты событий
        демонстрационные.
      </footer>
    </main>
  )
}
