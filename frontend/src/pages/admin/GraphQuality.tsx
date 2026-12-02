import { useQuery } from '@tanstack/react-query'
import { AlertTriangle, CheckCircle2, Loader2, XCircle } from 'lucide-react'

import { api } from '../../lib/api'
import type { QualityReport } from '../../lib/types'

const COUNT_LABEL: Record<string, string> = {
  professions: 'Профессии',
  opportunities: 'Возможности',
  organizations: 'Организации',
  programs: 'Программы обучения',
  skills: 'Навыки',
  municipalities: 'Муниципалитеты',
}

const COVERAGE_LABEL: Record<string, string> = {
  full_path: 'Полный путь: проба, обучение, работодатель',
  with_trial: 'Есть профессиональная проба',
  with_program: 'Есть программа обучения в регионе',
  with_employer: 'Есть работодатель в регионе',
}

export default function GraphQuality() {
  const { data, isLoading, isError } = useQuery({
    queryKey: ['graph-quality'],
    queryFn: () => api<QualityReport>('/graph/quality'),
  })

  if (isLoading) return <Loader2 className="mx-auto size-6 animate-spin text-brand-700" />
  if (isError || !data) return <p role="alert">Не удалось загрузить отчёт о качестве.</p>

  return (
    <div className="space-y-5">
      <header>
        <h1 className="text-xl font-bold">Качество графа возможностей</h1>
        <p className="mt-1 text-sm text-slate-500">
          Автоматическая проверка согласованности данных: ссылки, даты, полнота пути к профессии.
        </p>
      </header>

      <div
        className={
          data.ok
            ? 'flex items-center gap-3 rounded-2xl bg-emerald-50 p-4 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200'
            : 'flex items-center gap-3 rounded-2xl bg-red-50 p-4 text-red-800 dark:bg-red-950 dark:text-red-200'
        }
      >
        {data.ok ? <CheckCircle2 className="size-6" aria-hidden /> : <XCircle className="size-6" aria-hidden />}
        <div>
          <p className="font-semibold">{data.ok ? 'Граф согласован' : 'Найдены ошибки'}</p>
          <p className="text-sm">
            Ошибок: {data.errors} · предупреждений: {data.warnings}
          </p>
        </div>
      </div>

      <section aria-label="Объём данных" className="grid grid-cols-2 gap-3 sm:grid-cols-3">
        {Object.entries(data.counts).map(([key, value]) => (
          <div key={key} className="rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
            <p className="text-2xl font-bold tabular-nums">{value}</p>
            <p className="text-sm text-slate-500">{COUNT_LABEL[key] ?? key}</p>
          </div>
        ))}
      </section>

      <section aria-labelledby="cov-title" className="space-y-3">
        <h2 id="cov-title" className="font-semibold">Покрытие профессий</h2>
        {Object.entries(data.coverage).map(([key, value]) => (
          <div key={key}>
            <div className="mb-1 flex justify-between text-sm">
              <span>{COVERAGE_LABEL[key] ?? key}</span>
              <span className="tabular-nums font-medium">{Math.round(value * 100)}%</span>
            </div>
            <div className="h-2 rounded-full bg-slate-200 dark:bg-slate-800">
              <div className="h-2 rounded-full bg-brand-600" style={{ width: `${value * 100}%` }} />
            </div>
          </div>
        ))}
      </section>

      {data.issues.length > 0 && (
        <section aria-labelledby="issues-title">
          <h2 id="issues-title" className="mb-2 font-semibold">
            Замечания
          </h2>
          <ul className="space-y-2">
            {data.issues.map((i) => (
              <li key={`${i.code}-${i.node}`} className="flex gap-2 rounded-xl bg-white p-3 text-sm dark:bg-slate-900">
                {i.level === 'error' ? (
                  <XCircle className="size-4 shrink-0 text-red-600" aria-label="Ошибка" />
                ) : (
                  <AlertTriangle className="size-4 shrink-0 text-amber-500" aria-label="Предупреждение" />
                )}
                {i.message}
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  )
}
