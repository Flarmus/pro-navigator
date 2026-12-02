import { useQuery } from '@tanstack/react-query'
import { AlertCircle, ChevronRight, Loader2, Search } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'

import StatusBadge from '../../components/StatusBadge'
import { api } from '../../lib/api'
import type { StudentSummary } from '../../lib/types'

function ago(iso: string | null) {
  if (!iso) return 'нет данных'
  const days = Math.floor((Date.now() - new Date(iso).getTime()) / 86_400_000)
  if (days <= 0) return 'сегодня'
  if (days === 1) return 'вчера'
  return `${days} дн. назад`
}

export default function Students() {
  const [query, setQuery] = useState('')
  const [onlyAttention, setOnlyAttention] = useState(false)
  const students = useQuery({
    queryKey: ['counselor-students'],
    queryFn: () => api<StudentSummary[]>('/counselor/students'),
  })

  if (students.isLoading) return <Loader2 className="mx-auto size-6 animate-spin text-brand-700" aria-label="Загрузка" />
  if (students.isError || !students.data) return <p role="alert">Не удалось загрузить список учеников.</p>

  const q = query.trim().toLowerCase()
  const list = students.data.filter(
    (s) =>
      (!q || s.full_name.toLowerCase().includes(q) || s.hypotheses.some((h) => h.profession.toLowerCase().includes(q))) &&
      (!onlyAttention || s.flags.length > 0),
  )
  const attention = students.data.filter((s) => s.flags.length > 0).length

  return (
    <div className="space-y-4">
      <header>
        <h1 className="text-xl font-bold">Мои подопечные</h1>
        <p className="mt-1 text-sm text-slate-500">
          {students.data.length} учеников · {attention} требуют внимания
        </p>
      </header>

      <div className="flex gap-2">
        <label className="relative flex-1">
          <span className="sr-only">Поиск</span>
          <Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-slate-400" aria-hidden />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Имя или профессия"
            className="min-h-11 w-full rounded-xl border border-slate-300 bg-white pl-9 pr-3 text-base dark:border-slate-700 dark:bg-slate-900"
          />
        </label>
        <button
          type="button"
          aria-pressed={onlyAttention}
          onClick={() => setOnlyAttention(!onlyAttention)}
          className={
            onlyAttention
              ? 'min-h-11 rounded-xl bg-amber-500 px-3 text-sm font-medium text-white'
              : 'min-h-11 rounded-xl border border-slate-300 px-3 text-sm dark:border-slate-700'
          }
        >
          Внимание
        </button>
      </div>

      <ul className="space-y-3">
        {list.map((s) => {
          const pct = s.steps_total ? Math.round((s.steps_done / s.steps_total) * 100) : 0
          return (
            <li key={s.id}>
              <Link
                to={`/app/students/${s.id}`}
                className="block rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900"
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="font-semibold">{s.full_name}</p>
                    <p className="text-xs text-slate-500">
                      {s.grade ? `${s.grade} класс · ` : ''}
                      {s.municipality} · активность {ago(s.last_activity)}
                    </p>
                  </div>
                  <ChevronRight className="mt-1 size-5 shrink-0 text-slate-400" aria-hidden />
                </div>

                {s.flags.length > 0 && (
                  <ul className="mt-2 flex flex-wrap gap-1.5">
                    {s.flags.map((f) => (
                      <li
                        key={f}
                        className="flex items-center gap-1 rounded-full bg-amber-50 px-2 py-0.5 text-xs text-amber-800 dark:bg-amber-950 dark:text-amber-200"
                      >
                        <AlertCircle className="size-3" aria-hidden />
                        {f}
                      </li>
                    ))}
                  </ul>
                )}

                {s.hypotheses.length > 0 && (
                  <>
                    <ul className="mt-3 space-y-1.5">
                      {s.hypotheses.slice(0, 3).map((h) => (
                        <li key={h.id} className="flex items-center justify-between gap-2 text-sm">
                          <span className="truncate">
                            {h.rank}. {h.profession}
                          </span>
                          <span className="flex shrink-0 items-center gap-2">
                            <span className="text-xs tabular-nums text-slate-500">{Math.round(h.confidence * 100)}%</span>
                            <StatusBadge status={h.status} />
                          </span>
                        </li>
                      ))}
                      {s.hypotheses.length > 3 && (
                        <li className="text-xs text-slate-400">и ещё {s.hypotheses.length - 3}</li>
                      )}
                    </ul>
                    <div className="mt-3 flex items-center gap-2 text-xs text-slate-500">
                      <div className="h-1.5 flex-1 rounded-full bg-slate-200 dark:bg-slate-800">
                        <div className="h-1.5 rounded-full bg-brand-600" style={{ width: `${pct}%` }} />
                      </div>
                      <span className="tabular-nums">
                        шагов {s.steps_done}/{s.steps_total} · отзывов {s.feedback_count}
                      </span>
                    </div>
                  </>
                )}
              </Link>
            </li>
          )
        })}
        {list.length === 0 && <li className="py-6 text-center text-sm text-slate-500">Никого не нашлось</li>}
      </ul>
    </div>
  )
}
