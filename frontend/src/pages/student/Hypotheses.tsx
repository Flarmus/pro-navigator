import { useQuery } from '@tanstack/react-query'
import { clsx } from 'clsx'
import { AlertTriangle, Bot, ChevronDown, FlaskConical, Lightbulb, Loader2, Map as MapIcon, RotateCcw, ThumbsDown, ThumbsUp } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'

import { api } from '../../lib/api'
import type { Diagnostic, Hypothesis } from '../../lib/types'
import { COMPONENT_LABEL, HYPOTHESIS_STATUS_LABEL } from '../../lib/types'
import { Mark } from '../../components/ui'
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
    <article className="card">
      <button
        type="button"
        onClick={() => setOpen(!open)}
        aria-expanded={open}
        className="flex w-full items-start gap-4 p-4 text-left sm:p-5"
      >
        <span className="display flex size-10 shrink-0 items-center justify-center rounded-lg bg-slate-900 text-lg text-white">
          {h.rank}
        </span>
        <span className="min-w-0 flex-1">
          <span className="block text-[1.0625rem] font-medium leading-snug tracking-tight">{h.profession.name}</span>
          <span className="mt-0.5 block text-[0.8125rem] text-slate-500">
            {h.profession.sector} · {HYPOTHESIS_STATUS_LABEL[h.status]}
          </span>
          <span className="mt-3 flex items-center gap-3">
            <span className="h-1 flex-1 rounded-full bg-slate-100">
              <span className="block h-1 rounded-full bg-brand-600" style={{ width: `${pct}%` }} />
            </span>
            <span className="text-xs tabular-nums text-slate-500">уверенность {confidenceLabel(h.confidence)}</span>
          </span>
        </span>
        <ChevronDown className={clsx('mt-1 size-5 shrink-0 text-slate-400 transition', open && 'rotate-180')} aria-hidden />
      </button>

      {open && (
        <div className="space-y-5 border-t border-line px-4 pt-4 pb-5 text-[0.9375rem] leading-relaxed sm:px-5">
          <section>
            <h3 className="mb-1.5 flex items-center gap-1.5 font-medium">
              <Lightbulb className="size-4 text-accent-400" aria-hidden /> Почему подходит
            </h3>
            <p className="text-slate-700">{h.explanation.why}</p>
          </section>
          <section>
            <h3 className="mb-1.5 flex items-center gap-1.5 font-medium">
              <AlertTriangle className="size-4 text-amber-500" aria-hidden /> Что может не понравиться
            </h3>
            <p className="text-slate-700">{h.explanation.risks}</p>
          </section>
          <section>
            <h3 className="mb-1.5 flex items-center gap-1.5 font-medium">
              <FlaskConical className="size-4 text-brand-600" aria-hidden /> Как проверить на практике
            </h3>
            <ul className="list-disc space-y-1 pl-5 text-slate-700">
              {h.explanation.how_to_check.map((step) => (
                <li key={step}>{step}</li>
              ))}
            </ul>
          </section>
          <Link
            to={`/app/routes?h=${h.id}`}
            className="btn btn-primary"
          >
            <MapIcon className="size-4" aria-hidden /> Открыть маршрут проверки
          </Link>
          <details className="rounded-lg bg-paper p-3.5">
            <summary className="eyebrow cursor-pointer">Из чего сложилась оценка</summary>
            <dl className="mt-2 space-y-1.5">
              {Object.entries(h.components).map(([key, value]) => (
                <div key={key} className="flex items-center gap-2 text-xs">
                  <dt className="w-40 shrink-0 text-slate-500">{COMPONENT_LABEL[key] ?? key}</dt>
                  <dd className="h-1.5 flex-1 rounded-full bg-slate-200">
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

  if (diagnostic.isLoading) return <Loader2 className="mx-auto size-6 animate-spin text-slate-400" aria-label="Загрузка" />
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
        <h1 className="display text-[2rem] leading-[1.1] sm:text-[2.5rem]">Мои профессиональные гипотезы</h1>
        <p className="muted mt-3 text-[0.9375rem] leading-relaxed">
          Это не приговор, а предположения. Каждую стоит проверить на пробе или экскурсии, после этого гипотезы
          пересчитаются.
        </p>
      </header>

      {(positive.length > 0 || negative.length > 0) && (
        <section aria-label="Что ИИ понял из рассказа" className="card p-4 text-sm sm:p-5">
          <p className="eyebrow mb-3 flex items-center gap-1.5"><Mark className="size-3.5" /> Что мы поняли из твоего рассказа</p>
          <ul className="flex flex-wrap gap-2">
            {positive.map((s) => (
              <li key={s.target_id} className="flex items-center gap-1.5 rounded-full bg-slate-100 px-3 py-1.5">
                <ThumbsUp className="size-3.5 text-emerald-600" aria-label="нравится" />
                {s.target_name}
              </li>
            ))}
            {negative.map((s) => (
              <li key={s.target_id} className="flex items-center gap-1.5 rounded-full bg-slate-100 px-3 py-1.5">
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
        className="btn btn-outline w-full text-sm"
      >
        <RotateCcw className="size-4" aria-hidden />
        Пройти диагностику заново
      </button>
    </div>
  )
}
