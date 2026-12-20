import { useInfiniteQuery } from '@tanstack/react-query'
import { Loader2, Search } from 'lucide-react'
import { useDeferredValue, useState } from 'react'

import { api } from '../../lib/api'

interface Entry {
  id: number
  at: string
  actor_email: string | null
  actor_role: string | null
  action: string
  subject_id: string | null
  subject_name: string | null
  ip: string | null
  path: string | null
}

const ACTION_LABEL: Record<string, string> = {
  'student.view': 'Просмотр данных ученика',
  'student.edit': 'Изменение данных ученика',
  'student.list': 'Просмотр списка учеников',
  'auth.login': 'Вход',
  'auth.login_failed': 'Неудачный вход',
  'auth.register': 'Регистрация',
  'auth.password_reset_requested': 'Запрос смены пароля',
  'auth.password_reset': 'Смена пароля',
  'auth.logout_all': 'Выход на всех устройствах',
  'application.approve': 'Заявка одобрена',
  'application.reject': 'Заявка отклонена',
  'account.export': 'Выгрузка своих данных',
  'account.delete': 'Удаление аккаунта',
}

const FILTERS: [string, string][] = [
  ['', 'Все события'],
  ['student.', 'Доступ к данным учеников'],
  ['auth.', 'Входы и пароли'],
  ['application.', 'Заявки'],
  ['account.', 'Выгрузка и удаление'],
]

const PAGE = 50

export default function AuditLog() {
  const [actor, setActor] = useState('')
  const [action, setAction] = useState('')
  const deferredActor = useDeferredValue(actor.trim())

  const log = useInfiniteQuery({
    queryKey: ['audit', deferredActor, action],
    initialPageParam: '',
    queryFn: ({ pageParam }) => {
      const q = new URLSearchParams({ limit: String(PAGE) })
      if (deferredActor) q.set('actor', deferredActor)
      if (action) q.set('action', action)
      if (pageParam) q.set('before', pageParam)
      return api<Entry[]>(`/admin/audit?${q}`)
    },
    getNextPageParam: (last) => (last.length === PAGE ? last[last.length - 1].at : undefined),
  })
  const entries = log.data?.pages.flat() ?? []

  return (
    <div className="space-y-4">
      <header>
        <h1 className="display text-[2rem] leading-[1.1] sm:text-[2.5rem]">Журнал доступа</h1>
        <p className="muted mt-3 text-[0.9375rem] leading-relaxed">
          Кто и когда входил в систему и открывал или менял данные учеников. Записи нельзя изменить или удалить из интерфейса.
        </p>
      </header>

      <div className="flex flex-col gap-2 sm:flex-row">
        <label className="relative flex-1">
          <span className="sr-only">Почта сотрудника</span>
          <Search className="absolute left-4 top-1/2 size-4 -translate-y-1/2 text-slate-400" aria-hidden />
          <input
            value={actor}
            onChange={(e) => setActor(e.target.value)}
            placeholder="Почта сотрудника"
            className="field rounded-full pl-10"
          />
        </label>
        <select value={action} onChange={(e) => setAction(e.target.value)} aria-label="Тип события" className="field sm:w-64">
          {FILTERS.map(([v, l]) => (
            <option key={v} value={v}>
              {l}
            </option>
          ))}
        </select>
      </div>

      {log.isLoading && <Loader2 className="mx-auto size-6 animate-spin text-slate-400" aria-label="Загрузка" />}
      {log.isError && <p role="alert">Не удалось загрузить журнал.</p>}
      {log.isSuccess && entries.length === 0 && <p className="panel p-4 text-sm text-slate-500">Записей нет.</p>}

      <ul className="divide-y divide-line rounded-2xl border border-line bg-white">
        {entries.map((e) => (
          <li key={e.id} className="p-3 text-sm">
            <div className="flex flex-wrap items-baseline justify-between gap-x-3">
              <span className="font-medium">{ACTION_LABEL[e.action] ?? e.action}</span>
              <time dateTime={e.at} className="text-xs text-slate-500">
                {new Date(e.at).toLocaleString('ru-RU', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', second: '2-digit' })}
              </time>
            </div>
            <p className="mt-0.5 break-words text-slate-600">
              {e.actor_email ?? 'система'}
              {e.subject_name && e.action.startsWith('student.') && ` → ${e.subject_name}`}
            </p>
            {e.ip && <p className="text-xs text-slate-400">IP {e.ip}</p>}
          </li>
        ))}
      </ul>

      {log.hasNextPage && (
        <button type="button" disabled={log.isFetchingNextPage} onClick={() => log.fetchNextPage()} className="btn btn-outline w-full">
          {log.isFetchingNextPage && <Loader2 className="size-4 animate-spin" aria-hidden />}
          Показать ещё
        </button>
      )}
    </div>
  )
}
