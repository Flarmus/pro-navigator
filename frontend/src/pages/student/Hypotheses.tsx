import { useQuery } from '@tanstack/react-query'
import { clsx } from 'clsx'
import { AlertTriangle, Bot, ChevronDown, FlaskConical, Lightbulb, Loader2, Map as MapIcon, RotateCcw, ThumbsDown, ThumbsUp } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'

import { api } from '../../lib/api'
import type { Diagnostic, Hypothesis } from '../../lib/types'
import { COMPONENT_LABEL, HYPOTHESIS_STATUS_LABEL } from '../../lib/types'
import DiagnosticForm from './DiagnosticForm'

function confidenceLabel(c: number) {
  if (c >= 0.6) return 'высокая'
  if (c >= 0.45) return 'средняя'
  return 'низкая'
}

function HypothesisCard({ h }: { h: Hypothesis }) {
  const [open, setOpen] = useState(h.rank === 1)
  const pct = Math.round(h.confidence * 100)
  return (
    <article className="rounded-2xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
      <button
        type="button"
        onClick={() => setOpen(!open)}
        aria-expanded={open}
        className="flex w-full items-start gap-3 p-4 text-left"
      >
        <span className="flex size-9 shrink-0 items-center justify-center rounded-xl bg-brand-50 font-bold text-brand-700 dark:bg-brand-900/40 dark:text-brand-100">
          {h.rank}
        </span>
        <span className="min-w-0 flex-1">
          <span className="block font-semibold leading-snug">{h.profession.name}</span>
          <span className="mt-0.5 block text-xs text-slate-500">
            {h.profession.sector} · {HYPOTHESIS_STATUS_LABEL[h.status]}
          </span>
          <span className="mt-2 flex items-center gap-2">
            <span className="h-1.5 flex-1 rounded-full bg-slate-200 dark:bg-slate-800">
              <span className="block h-1.5 rounded-full bg-brand-600" style={{ width: `${pct}%` }} />
            </span>
            <span className="text-xs tabular-nums text-slate-500">уверенность {confidenceLabel(h.confidence)}</span>
          </span>
        </span>
        <ChevronDown className={clsx('mt-1 size-5 shrink-0 text-slate-400 transition', open && 'rotate-180')} aria-hidden />
      </button>

      {open && (
        <div className="space-y-4 border-t border-slate-100 px-4 pb-4 pt-3 text-sm dark:border-slate-800">
          <section>
            <h3 className="mb-1 flex items-center gap-1.5 font-semibold">
              <Lightbulb className="size-4 text-accent-400" aria-hidden /> Почему подходит
            </h3>
            <p className="text-slate-700 dark:text-slate-300">{h.explanation.why}</p>
          </section>
          <section>
            <h3 className="mb-1 flex items-center gap-1.5 font-semibold">
              <AlertTriangle className="size-4 text-amber-500" aria-hidden /> Что может не понравиться
            </h3>
            <p className="text-slate-700 dark:text-slate-300">{h.explanation.risks}</p>
          </section>
          <section>
            <h3 className="mb-1 flex items-center gap-1.5 font-semibold">
              <FlaskConical className="size-4 text-brand-600" aria-hidden /> Как проверить на практике
            </h3>
            <ul className="list-disc space-y-1 pl-5 text-slate-700 dark:text-slate-300">
              {h.explanation.how_to_check.map((step) => (
                <li key={step}>{step}</li>
              ))}
            </ul>
          </section>
          <Link
            to={`/app/routes?h=${h.id}`}
            className="flex min-h-11 items-center justify-center gap-2 rounded-xl bg-brand-700 font-medium text-white"
          >
            <MapIcon className="size-4" aria-hidden /> Открыть маршрут проверки
          </Link>
          <details className="rounded-xl bg-slate-50 p-3 dark:bg-slate-950">
            <summary className="cursor-pointer text-xs font-medium text-slate-500">Из чего сложилась оценка</summary>
            <dl className="mt-2 space-y-1.5">
              {Object.entries(h.components).map(([key, value]) => (
                <div key={key} className="flex items-center gap-2 text-xs">
                  <dt className="w-40 shrink-0 text-slate-500">{COMPONENT_LABEL[key] ?? key}</dt>
                  <dd className="h-1.5 flex-1 rounded-full bg-slate-200 dark:bg-slate-800">
                    <span className="block h-1.5 rounded-full bg-slate-500" style={{ width: `${value * 100}%` }} />
                  </dd>
                  <span className="w-8 text-right tabular-nums">{Math.round(value * 100)}</span>
                </div>
              ))}
            </dl>
            <p className="mt-2 flex items-center gap-1 text-xs text-slate-400">
              <Bot className="size-3.5" aria-hidden />
              {h.explanation_source === 'template'
                ? 'Объяснение собрано по шаблону из данных графа'
                : `Объяснение сформулировала модель ${h.explanation_source}, факты взяты из графа`}
            </p>
          </details>
        </div>
      )}
    </article>
  )
}

export default function Hypotheses() {
  const [retake, setRetake] = useState(false)
  const diagnostic = useQuery({
    queryKey: ['diagnostic'],
    queryFn: () => api<Diagnostic | null>('/diagnostics/me'),
  })

  if (diagnostic.isLoading) return <Loader2 className="mx-auto size-6 animate-spin text-brand-700" aria-label="Загрузка" />
  if (diagnostic.isError) return <p role="alert">Не удалось загрузить гипотезы.</p>

  const data = diagnostic.data
  if (!data) return <DiagnosticForm />
  if (retake)
    return (
      <div className="space-y-4">
        <button type="button" onClick={() => setRetake(false)} className="min-h-11 text-sm font-medium text-brand-700">
          ← К текущим гипотезам
        </button>
        <DiagnosticForm onDone={() => setRetake(false)} />
      </div>
    )

  const uniq = (polarity: number) => [
    ...new Map(data.signals.filter((s) => s.polarity === polarity).map((s) => [s.target_id, s])).values(),
  ]
  const positive = uniq(1)
  const negative = uniq(-1)

  return (
    <div className="space-y-5">
      <header>
        <h1 className="text-xl font-bold">Мои профессиональные гипотезы</h1>
        <p className="mt-1 text-sm text-slate-500">
          Это не приговор, а предположения. Каждую стоит проверить на пробе или экскурсии, после этого гипотезы
          пересчитаются.
        </p>
      </header>

      {(positive.length > 0 || negative.length > 0) && (
        <section aria-label="Что ИИ понял из рассказа" className="rounded-2xl bg-brand-50 p-4 text-sm dark:bg-brand-900/30">
          <p className="mb-2 font-semibold text-brand-900 dark:text-brand-100">Что мы поняли из твоего рассказа</p>
          <ul className="flex flex-wrap gap-2">
            {positive.map((s) => (
              <li key={s.target_id} className="flex items-center gap-1 rounded-full bg-white px-3 py-1 dark:bg-slate-900">
                <ThumbsUp className="size-3.5 text-emerald-600" aria-label="нравится" />
                {s.target_name}
              </li>
            ))}
            {negative.map((s) => (
              <li key={s.target_id} className="flex items-center gap-1 rounded-full bg-white px-3 py-1 dark:bg-slate-900">
                <ThumbsDown className="size-3.5 text-red-500" aria-label="не нравится" />
                {s.target_name}
              </li>
            ))}
          </ul>
        </section>
      )}

      <div className="space-y-3">
        {data.hypotheses.map((h) => (
          <HypothesisCard key={h.id} h={h} />
        ))}
      </div>

      <button
        type="button"
        onClick={() => {
          setRetake(true)
          window.scrollTo({ top: 0 })
        }}
        className="flex min-h-11 w-full items-center justify-center gap-2 rounded-xl border border-slate-300 text-sm font-medium dark:border-slate-700"
      >
        <RotateCcw className="size-4" aria-hidden />
        Пройти диагностику заново
      </button>
    </div>
  )
}
