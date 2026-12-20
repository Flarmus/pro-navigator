import { useQuery } from '@tanstack/react-query'
import { ArrowLeft, Loader2 } from 'lucide-react'
import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'

import { api } from '../../lib/api'
import type { StudentDetail as Detail } from '../../lib/types'

import { HypothesisEditor } from './RouteEditor'
import { Journal, Profile } from './StudentPanels'

type Tab = 'routes' | 'profile' | 'journal'

export default function StudentDetail() {
  const { id = '' } = useParams()
  const [tab, setTab] = useState<Tab>('routes')
  const [current, setCurrent] = useState<string | null>(null)
  const detail = useQuery({ queryKey: ['student', id], queryFn: () => api<Detail>(`/counselor/students/${id}`) })

  if (detail.isLoading) return <Loader2 className="mx-auto size-6 animate-spin text-slate-400" aria-label="Загрузка" />
  if (detail.isError || !detail.data) return <p role="alert">Не удалось загрузить карточку ученика.</p>
  const { student, routes, diagnostic, journal } = detail.data
  const route = routes.find((r) => r.hypothesis.id === current) ?? routes[0]

  return (
    <div className="space-y-4">
      <Link to="/app" className="inline-flex min-h-11 items-center gap-1.5 text-sm font-medium text-slate-500 transition-colors hover:text-slate-900">
        <ArrowLeft className="size-4" aria-hidden /> Все ученики
      </Link>
      <header>
        <h1 className="display text-[2rem] leading-[1.1] sm:text-[2.5rem]">{student.full_name}</h1>
        <p className="muted mt-3 text-[0.9375rem]">
          {[student.grade && `${student.grade} класс`, student.school, student.municipality].filter(Boolean).join(' · ')}
        </p>
      </header>

      <div role="tablist" className="seg grid w-full grid-cols-3 text-sm">
        {(
          [
            ['routes', 'Маршруты'],
            ['profile', 'Диагностика'],
            ['journal', `Журнал (${journal.length})`],
          ] as const
        ).map(([key, label]) => (
          <button
            key={key}
            type="button"
            role="tab"
            aria-selected={tab === key}
            onClick={() => setTab(key)}
            className="seg-item px-1"
          >
            {label}
          </button>
        ))}
      </div>

      {tab === 'routes' &&
        (route ? (
          <>
            <div className="-mx-4 flex gap-2 overflow-x-auto px-4 pb-1">
              {routes.map((r) => (
                <button
                  key={r.hypothesis.id}
                  type="button"
                  onClick={() => setCurrent(r.hypothesis.id)}
                  aria-pressed={r.hypothesis.id === route.hypothesis.id}
                  className="pill min-h-11 shrink-0"
                >
                  {r.hypothesis.rank}. {r.hypothesis.profession.name}
                </button>
              ))}
            </div>
            <HypothesisEditor key={route.hypothesis.id} route={route} studentId={id} grade={student.grade} />
          </>
        ) : (
          <p className="text-sm text-slate-500">Маршрутов нет: ученик ещё не прошёл диагностику.</p>
        ))}
      {tab === 'profile' && <Profile diagnostic={diagnostic} />}
      {tab === 'journal' && <Journal entries={journal} />}
    </div>
  )
}
