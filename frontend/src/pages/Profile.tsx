import { Download, Loader2, LogOut, Trash2 } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'

import { api, ApiError, tokenStore } from '../lib/api'
import { useAuth } from '../lib/auth'

const ROLE_LABEL = {
  student: 'Школьник',
  counselor: 'Профориентолог',
  partner: 'Партнёр',
  admin: 'Администратор',
} as const

async function downloadExport() {
  const resp = await fetch('/api/me/export', { headers: { Authorization: `Bearer ${tokenStore.get()}` } })
  if (!resp.ok) throw new ApiError(resp.status, 'Не удалось выгрузить данные')
  const blob = await resp.blob()
  const name = /filename="([^"]+)"/.exec(resp.headers.get('Content-Disposition') ?? '')?.[1] ?? 'navigator-data.json'
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = name
  a.click()
  URL.revokeObjectURL(url)
}

export default function Profile() {
  const { user, logout, acceptToken } = useAuth()
  const [busy, setBusy] = useState<'export' | 'logout-all' | 'delete' | null>(null)
  const [message, setMessage] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [deleting, setDeleting] = useState(false)
  const [password, setPassword] = useState('')

  if (!user) return null

  async function run(kind: NonNullable<typeof busy>, action: () => Promise<string | null>) {
    setBusy(kind)
    setError(null)
    setMessage(null)
    try {
      setMessage(await action())
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Что-то пошло не так')
    } finally {
      setBusy(null)
    }
  }

  async function deleteAccount(e: FormEvent) {
    e.preventDefault()
    await run('delete', async () => {
      await api('/me', { method: 'DELETE', body: JSON.stringify({ password }) })
      logout()
      return null
    })
  }

  const rows: [string, string | number | null][] = [
    ['Почта', user.email],
    ['Роль', ROLE_LABEL[user.role]],
    ['Муниципалитет', user.municipality],
    ['Школа', user.school],
    ['Класс', user.grade],
  ]

  return (
    <div className="space-y-6">
      <header>
        <h1 className="display text-[2rem] leading-[1.1] sm:text-[2.5rem]">{user.full_name}</h1>
        <p className="muted mt-3 text-[0.9375rem]">Профиль и ваши данные</p>
      </header>

      <dl className="card grid grid-cols-[auto_1fr] gap-x-4 gap-y-2 p-4 text-sm">
        {rows
          .filter(([, v]) => v !== null && v !== '')
          .map(([k, v]) => (
            <div key={k} className="contents">
              <dt className="text-slate-500">{k}</dt>
              <dd className="min-w-0 break-words">{v}</dd>
            </div>
          ))}
      </dl>

      {message && (
        <p role="status" className="rounded-lg bg-emerald-50 p-3 text-sm text-emerald-800">
          {message}
        </p>
      )}
      {error && (
        <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">
          {error}
        </p>
      )}

      <section className="space-y-3" aria-label="Мои данные">
        <h2 className="font-semibold">Мои данные</h2>
        <p className="text-sm text-slate-500">
          Файл со всем, что система знает о вас: профиль, диагностики, гипотезы, маршруты, отзывы и журнал того, кто и когда
          открывал ваши данные. Как мы их обрабатываем, написано в{' '}
          <Link to="/privacy" className="underline underline-offset-4">
            политике
          </Link>
          .
        </p>
        <button
          type="button"
          disabled={busy !== null}
          onClick={() => run('export', async () => (await downloadExport(), 'Файл с данными скачан'))}
          className="btn btn-outline w-full sm:w-auto"
        >
          {busy === 'export' ? <Loader2 className="size-4 animate-spin" aria-hidden /> : <Download className="size-4" aria-hidden />}
          Скачать мои данные
        </button>
      </section>

      <section className="space-y-3" aria-label="Безопасность">
        <h2 className="font-semibold">Безопасность</h2>
        <p className="text-sm text-slate-500">Если вы входили с чужого устройства, закройте все входы. Здесь вы останетесь в системе.</p>
        <button
          type="button"
          disabled={busy !== null}
          onClick={() =>
            run('logout-all', async () => {
              const res = await api<{ access_token: string }>('/auth/logout-all', { method: 'POST' })
              await acceptToken(res.access_token)
              return 'Входы на других устройствах закрыты'
            })
          }
          className="btn btn-outline w-full sm:w-auto"
        >
          {busy === 'logout-all' ? <Loader2 className="size-4 animate-spin" aria-hidden /> : <LogOut className="size-4" aria-hidden />}
          Выйти на всех устройствах
        </button>
      </section>

      {user.role !== 'admin' && (
        <section className="space-y-3" aria-label="Удаление аккаунта">
          <h2 className="font-semibold">Удаление аккаунта</h2>
          <p className="text-sm text-slate-500">
            {user.role === 'student'
              ? 'Удалятся профиль, диагностики, гипотезы, маршруты и отзывы. Восстановить их будет нельзя.'
              : 'Удалится ваш профиль. Данные учеников и события организации останутся.'}
          </p>
          {deleting ? (
            <form onSubmit={deleteAccount} className="panel space-y-3 p-4">
              <label className="block">
                <span className="mb-1 block text-sm font-medium">Введите пароль, чтобы подтвердить</span>
                <input
                  type="password"
                  required
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="field"
                />
              </label>
              <div className="flex gap-2">
                <button type="submit" disabled={busy !== null} className="btn flex-1 bg-red-600 text-white hover:bg-red-700">
                  {busy === 'delete' ? <Loader2 className="size-4 animate-spin" aria-hidden /> : <Trash2 className="size-4" aria-hidden />}
                  Удалить навсегда
                </button>
                <button type="button" onClick={() => setDeleting(false)} className="btn btn-outline flex-1">
                  Отмена
                </button>
              </div>
            </form>
          ) : (
            <button type="button" onClick={() => setDeleting(true)} className="btn btn-outline w-full text-red-700 sm:w-auto">
              <Trash2 className="size-4" aria-hidden />
              Удалить аккаунт
            </button>
          )}
        </section>
      )}
    </div>
  )
}
