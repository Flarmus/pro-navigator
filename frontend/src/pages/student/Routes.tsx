import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { clsx } from 'clsx'
import {
  Briefcase,
  Check,
  ExternalLink,
  GraduationCap,
  Loader2,
  MapPin,
  MessageSquareHeart,
  Sparkles,
  Undo2,
  UserRound,
  X,
} from 'lucide-react'
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'

import { api } from '../../lib/api'
import type { Route, RouteStep, Stage, StepStatus } from '../../lib/types'
import { STAGE_HINT, STAGE_LABEL } from '../../lib/types'
import FeedbackSheet from './FeedbackSheet'

const STAGES: Stage[] = ['discover', 'try', 'deepen', 'choose', 'employer']

const KIND_ICON = {
  opportunity: Sparkles,
  program: GraduationCap,
  employer: Briefcase,
  custom: UserRound,
}

function formatDate(iso: string) {
  return new Date(iso).toLocaleDateString('ru-RU', { day: 'numeric', month: 'long' })
}

function StepCard({
  step,
  onStatus,
  onFeedback,
  pending,
}: {
  step: RouteStep
  onStatus: (s: StepStatus) => void
  onFeedback: () => void
  pending: boolean
}) {
  const wantsFeedback = step.kind === 'opportunity' || step.kind === 'custom'
  const Icon = KIND_ICON[step.kind]
  const opp = step.opportunity
  const org = step.organization
  const done = step.status === 'done'
  const skipped = step.status === 'skipped'

  return (
    <li
      className={clsx(
        'rounded-2xl border bg-white p-4 dark:bg-slate-900',
        done ? 'border-emerald-300 dark:border-emerald-800' : 'border-slate-200 dark:border-slate-800',
        skipped && 'opacity-60',
      )}
    >
      <div className="flex gap-3">
        <span
          className={clsx(
            'flex size-9 shrink-0 items-center justify-center rounded-xl',
            done ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-900/50' : 'bg-slate-100 text-slate-600 dark:bg-slate-800',
          )}
        >
          {done ? <Check className="size-5" aria-hidden /> : <Icon className="size-5" aria-hidden />}
        </span>
        <div className="min-w-0 flex-1">
          <p className={clsx('font-medium leading-snug', skipped && 'line-through')}>{step.title}</p>
          {step.note && <p className="mt-0.5 text-xs text-slate-500">{step.note}</p>}
          {opp?.description && <p className="mt-2 text-sm text-slate-600 dark:text-slate-300">{opp.description}</p>}
          <div className="mt-2 flex flex-wrap gap-x-3 gap-y-1 text-xs text-slate-500">
            {org && (
              <span className="flex items-center gap-1">
                <MapPin className="size-3.5" aria-hidden />
                {org.name}
              </span>
            )}
            {opp?.schedule && <span>{opp.schedule}</span>}
            {opp?.seats && <span>мест: {opp.seats}</span>}
            {opp && <span>данные актуальны до {formatDate(opp.valid_until)}</span>}
          </div>
          <div className="mt-2 flex flex-wrap gap-2">
            {step.origin === 'counselor' && (
              <span className="rounded-full bg-indigo-50 px-2 py-0.5 text-xs text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300">
                от профориентолога
              </span>
            )}
            {opp?.is_demo && (
              <span className="rounded-full bg-amber-50 px-2 py-0.5 text-xs text-amber-700 dark:bg-amber-950 dark:text-amber-300">
                демо-дата
              </span>
            )}
            {opp?.source_url && (
              <a
                href={opp.source_url}
                target="_blank"
                rel="noreferrer"
                className="flex items-center gap-1 text-xs font-medium text-brand-700 dark:text-brand-500"
              >
                Источник
                {opp.source_checked_at && `, проверено ${formatDate(opp.source_checked_at)}`}
                <ExternalLink className="size-3" aria-hidden />
              </a>
            )}
            {!opp?.source_url && org?.website && (
              <a
                href={org.website}
                target="_blank"
                rel="noreferrer"
                className="flex items-center gap-1 text-xs font-medium text-brand-700 dark:text-brand-500"
              >
                Сайт <ExternalLink className="size-3" aria-hidden />
              </a>
            )}
          </div>
        </div>
      </div>

      <div className="mt-3 flex gap-2">
        {step.status === 'planned' ? (
          <>
            <button
              type="button"
              disabled={pending}
              onClick={() => (wantsFeedback ? onFeedback() : onStatus('done'))}
              className="flex min-h-11 flex-1 items-center justify-center gap-1.5 rounded-xl bg-brand-700 text-sm font-medium text-white disabled:opacity-50"
            >
              <Check className="size-4" aria-hidden /> {wantsFeedback ? 'Был(а), оставить отзыв' : 'Сделано'}
            </button>
            <button
              type="button"
              disabled={pending}
              onClick={() => onStatus('skipped')}
              className="flex min-h-11 items-center justify-center gap-1.5 rounded-xl border border-slate-300 px-4 text-sm dark:border-slate-700"
            >
              <X className="size-4" aria-hidden /> Пропустить
            </button>
          </>
        ) : step.feedback ? (
          <p className="flex flex-wrap items-center gap-x-3 gap-y-1 rounded-xl bg-emerald-50 px-3 py-2 text-xs text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200">
            <MessageSquareHeart className="size-4" aria-hidden />
            <span>интерес {step.feedback.interest}/5</span>
            <span>получалось {step.feedback.competence}/5</span>
            <span>вижу себя {step.feedback.future}/5</span>
          </p>
        ) : (
          <button
            type="button"
            disabled={pending}
            onClick={() => onStatus('planned')}
            className="flex min-h-11 items-center gap-1.5 rounded-xl px-2 text-sm text-slate-500"
          >
            <Undo2 className="size-4" aria-hidden /> {done ? 'Отменить отметку' : 'Вернуть в план'}
          </button>
        )}
      </div>
    </li>
  )
}

export default function Routes() {
  const queryClient = useQueryClient()
  const [params, setParams] = useSearchParams()
  const routes = useQuery({ queryKey: ['routes'], queryFn: () => api<Route[]>('/routes/me') })
  const [feedbackFor, setFeedbackFor] = useState<RouteStep | null>(null)

  const setStatus = useMutation({
    mutationFn: ({ id, status }: { id: string; status: StepStatus }) =>
      api<RouteStep>(`/route-steps/${id}`, { method: 'PATCH', body: JSON.stringify({ status }) }),
    onSuccess: (step) =>
      queryClient.setQueryData<Route[]>(['routes'], (old) =>
        old?.map((r) => ({ ...r, steps: r.steps.map((s) => (s.id === step.id ? step : s)) })),
      ),
  })

  if (routes.isLoading) return <Loader2 className="mx-auto size-6 animate-spin text-brand-700" aria-label="Загрузка" />
  if (routes.isError) return <p role="alert">Не удалось загрузить маршруты.</p>
  if (!routes.data?.length)
    return (
      <section className="rounded-2xl border border-dashed border-slate-300 p-6 text-center dark:border-slate-700">
        <h1 className="text-lg font-semibold">Маршрутов пока нет</h1>
        <p className="mt-1 text-sm text-slate-500">Сначала введи результаты диагностики, и мы построим маршрут для каждой гипотезы.</p>
        <Link to="/app" className="mt-4 inline-flex min-h-11 items-center rounded-xl bg-brand-700 px-5 font-medium text-white">
          К диагностике
        </Link>
      </section>
    )

  const current = routes.data.find((r) => r.hypothesis.id === params.get('h')) ?? routes.data[0]
  const total = current.steps.filter((s) => s.status !== 'skipped').length
  const done = current.steps.filter((s) => s.status === 'done').length

  return (
    <div className="space-y-5">
      <header>
        <h1 className="text-xl font-bold">Маршруты проверки</h1>
        <p className="mt-1 text-sm text-slate-500">
          Для каждой гипотезы — шаги от знакомства с профессией до работодателя, подобранные под твой класс и город.
        </p>
      </header>

      <div role="tablist" aria-label="Гипотезы" className="-mx-4 flex gap-2 overflow-x-auto px-4 pb-1">
        {routes.data.map((r) => {
          const active = r.hypothesis.id === current.hypothesis.id
          return (
            <button
              key={r.hypothesis.id}
              type="button"
              role="tab"
              aria-selected={active}
              onClick={() => setParams({ h: r.hypothesis.id }, { replace: true })}
              className={clsx(
                'min-h-11 shrink-0 rounded-full border px-4 text-sm',
                active
                  ? 'border-brand-700 bg-brand-700 text-white'
                  : 'border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-900',
              )}
            >
              {r.hypothesis.rank}. {r.hypothesis.profession.name}
            </button>
          )
        })}
      </div>

      <div className="rounded-2xl bg-brand-50 p-4 dark:bg-brand-900/30">
        <div className="mb-1.5 flex justify-between text-sm">
          <span className="font-medium">Прогресс</span>
          <span className="tabular-nums">
            {done} из {total}
          </span>
        </div>
        <div className="h-2 rounded-full bg-white dark:bg-slate-800">
          <div className="h-2 rounded-full bg-brand-600 transition-all" style={{ width: total ? `${(done / total) * 100}%` : 0 }} />
        </div>
      </div>

      {current.comments.length > 0 && (
        <section aria-label="Комментарии профориентолога" className="space-y-2">
          {current.comments.map((c) => (
            <div key={c.id} className="rounded-2xl bg-indigo-50 p-4 text-sm dark:bg-indigo-950">
              <p className="mb-1 flex items-center gap-1.5 text-xs font-medium text-indigo-700 dark:text-indigo-300">
                <UserRound className="size-3.5" aria-hidden /> {c.author ?? 'Профориентолог'}
              </p>
              {c.text}
            </div>
          ))}
        </section>
      )}

      <ol className="space-y-6">
        {STAGES.map((stage, i) => {
          const steps = current.steps.filter((s) => s.stage === stage)
          return (
            <li key={stage} className="relative pl-9">
              <span className="absolute left-0 top-0 flex size-7 items-center justify-center rounded-full bg-brand-700 text-xs font-bold text-white">
                {i + 1}
              </span>
              {i < STAGES.length - 1 && (
                <span className="absolute bottom-[-1.5rem] left-[13px] top-8 w-0.5 bg-brand-100 dark:bg-brand-900" aria-hidden />
              )}
              <h2 className="font-semibold leading-7">{STAGE_LABEL[stage]}</h2>
              <p className="mb-3 text-xs text-slate-500">{STAGE_HINT[stage]}</p>
              {steps.length ? (
                <ul className="space-y-3">
                  {steps.map((step) => (
                    <StepCard
                      key={step.id}
                      step={step}
                      pending={setStatus.isPending && setStatus.variables?.id === step.id}
                      onStatus={(status) => setStatus.mutate({ id: step.id, status })}
                      onFeedback={() => setFeedbackFor(step)}
                    />
                  ))}
                </ul>
              ) : (
                <p className="rounded-xl border border-dashed border-slate-300 p-3 text-sm text-slate-500 dark:border-slate-700">
                  Для твоего класса здесь пока ничего нет. Спроси профориентолога о других вариантах.
                </p>
              )}
            </li>
          )
        })}
      </ol>
      {feedbackFor && <FeedbackSheet step={feedbackFor} onClose={() => setFeedbackFor(null)} />}
    </div>
  )
}
