import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { clsx } from 'clsx'
import {
  ArrowDown,
  ArrowLeft,
  ArrowUp,
  Check,
  History,
  Loader2,
  MessageSquare,
  Pencil,
  Plus,
  Route as RouteIcon,
  Trash2,
  UserRound,
} from 'lucide-react'
import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'

import StatusBadge from '../../components/StatusBadge'
import { api, ApiError } from '../../lib/api'
import type {
  Diagnostic,
  HypothesisStatus,
  JournalEntry,
  OpportunityOption,
  Route,
  RouteStep,
  Stage,
  StudentDetail as Detail,
} from '../../lib/types'
import { HYPOTHESIS_STATUS_LABEL, KLIMOV_LABEL, RIASEC_LABEL, SCALE_QUESTIONS, STAGE_LABEL } from '../../lib/types'

const STAGES: Stage[] = ['discover', 'try', 'deepen', 'choose', 'employer']
const STATUSES: HypothesisStatus[] = ['testing', 'confirmed', 'doubtful', 'rejected']
type Tab = 'routes' | 'profile' | 'journal'

const inputCls =
  'w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-base dark:border-slate-700 dark:bg-slate-900'
const smallBtn =
  'flex size-11 items-center justify-center rounded-xl text-slate-500 hover:bg-slate-100 disabled:opacity-30 dark:hover:bg-slate-800'

function formatDateTime(iso: string) {
  return new Date(iso).toLocaleString('ru-RU', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })
}

function errorText(e: unknown) {
  return e instanceof ApiError ? e.message : 'Не удалось сохранить'
}

/** Общий хук: любая правка перезагружает карточку ученика и список. */
function useEdit<T>(studentId: string, fn: (arg: T) => Promise<unknown>) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['student', studentId] })
      qc.invalidateQueries({ queryKey: ['counselor-students'] })
    },
  })
}

// ---------- шаг маршрута ----------

function EditableStep({
  step,
  studentId,
  first,
  last,
}: {
  step: RouteStep
  studentId: string
  first: boolean
  last: boolean
}) {
  const [editing, setEditing] = useState(false)
  const [confirmDelete, setConfirmDelete] = useState(false)
  const [title, setTitle] = useState(step.title)
  const [note, setNote] = useState(step.note ?? '')

  const move = useEdit(studentId, (direction: 'up' | 'down') =>
    api(`/counselor/steps/${step.id}/move`, { method: 'POST', body: JSON.stringify({ direction }) }),
  )
  const save = useEdit(studentId, () =>
    api(`/counselor/steps/${step.id}`, {
      method: 'PATCH',
      body: JSON.stringify(step.kind === 'custom' ? { title, note } : { note }),
    }),
  )
  const remove = useEdit(studentId, () => api(`/counselor/steps/${step.id}`, { method: 'DELETE' }))
  const error = save.error ?? remove.error

  return (
    <li className="rounded-xl border border-slate-200 bg-white p-3 dark:border-slate-800 dark:bg-slate-900">
      {editing ? (
        <form
          className="space-y-2"
          onSubmit={(e) => {
            e.preventDefault()
            save.mutate(undefined, { onSuccess: () => setEditing(false) })
          }}
        >
          {step.kind === 'custom' && (
            <input value={title} onChange={(e) => setTitle(e.target.value)} className={inputCls} aria-label="Название шага" />
          )}
          <textarea
            value={note}
            onChange={(e) => setNote(e.target.value)}
            rows={2}
            placeholder="Пояснение для ученика"
            className={inputCls}
            aria-label="Пояснение"
          />
          <div className="flex gap-2">
            <button type="submit" disabled={save.isPending} className="min-h-11 flex-1 rounded-xl bg-brand-700 text-sm font-medium text-white">
              Сохранить
            </button>
            <button type="button" onClick={() => setEditing(false)} className="min-h-11 rounded-xl border border-slate-300 px-4 text-sm dark:border-slate-700">
              Отмена
            </button>
          </div>
        </form>
      ) : (
        <>
          <div className="flex items-start gap-2">
            <div className="min-w-0 flex-1">
              <p className={clsx('text-sm font-medium', step.status === 'skipped' && 'line-through opacity-60')}>{step.title}</p>
              {step.note && <p className="mt-0.5 text-xs text-slate-500">{step.note}</p>}
              <div className="mt-1.5 flex flex-wrap gap-1.5 text-[11px]">
                {step.status === 'done' && (
                  <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200">пройдено</span>
                )}
                {step.status === 'skipped' && (
                  <span className="rounded-full bg-slate-100 px-2 py-0.5 text-slate-600 dark:bg-slate-800">пропущено</span>
                )}
                {step.origin === 'counselor' && (
                  <span className="rounded-full bg-indigo-50 px-2 py-0.5 text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300">ваш шаг</span>
                )}
              </div>
            </div>
            <div className="-mr-2 -mt-2 flex">
              <button type="button" className={smallBtn} disabled={first || move.isPending} onClick={() => move.mutate('up')} aria-label="Выше">
                <ArrowUp className="size-4" aria-hidden />
              </button>
              <button type="button" className={smallBtn} disabled={last || move.isPending} onClick={() => move.mutate('down')} aria-label="Ниже">
                <ArrowDown className="size-4" aria-hidden />
              </button>
              <button type="button" className={smallBtn} onClick={() => setEditing(true)} aria-label="Изменить">
                <Pencil className="size-4" aria-hidden />
              </button>
              {!step.feedback && (
                <button type="button" className={smallBtn} onClick={() => setConfirmDelete(true)} aria-label="Удалить">
                  <Trash2 className="size-4" aria-hidden />
                </button>
              )}
            </div>
          </div>

          {step.feedback && (
            <div className="mt-2 rounded-lg bg-slate-50 p-2 text-xs dark:bg-slate-950">
              <p className="mb-1 font-medium">Отзыв ученика</p>
              <div className="flex flex-wrap gap-x-3 gap-y-0.5 text-slate-600 dark:text-slate-300">
                {SCALE_QUESTIONS.map((q) => (
                  <span key={q.key}>
                    {q.question.replace('?', '')}: <b>{step.feedback![q.key]}</b>/5
                  </span>
                ))}
              </div>
              {step.feedback.comment && <p className="mt-1 italic">«{step.feedback.comment}»</p>}
            </div>
          )}

          {confirmDelete && (
            <div className="mt-2 flex items-center gap-2 rounded-lg bg-red-50 p-2 text-sm dark:bg-red-950">
              <span className="flex-1">Удалить шаг из маршрута?</span>
              <button type="button" onClick={() => remove.mutate(undefined)} className="min-h-11 rounded-lg bg-red-600 px-3 font-medium text-white">
                Удалить
              </button>
              <button type="button" onClick={() => setConfirmDelete(false)} className="min-h-11 rounded-lg px-3">
                Нет
              </button>
            </div>
          )}
        </>
      )}
      {error && (
        <p role="alert" className="mt-2 text-xs text-red-600">
          {errorText(error)}
        </p>
      )}
    </li>
  )
}

// ---------- добавление шага ----------

function AddStep({
  route,
  stage,
  grade,
  studentId,
  onClose,
}: {
  route: Route
  stage: Stage
  grade: number | null
  studentId: string
  onClose: () => void
}) {
  const [mode, setMode] = useState<'graph' | 'custom'>('graph')
  const [opportunity, setOpportunity] = useState('')
  const [title, setTitle] = useState('')
  const [note, setNote] = useState('')
  const pid = route.hypothesis.profession.id

  const options = useQuery({
    queryKey: ['opportunities', pid, stage, grade],
    queryFn: () =>
      api<OpportunityOption[]>(
        `/graph/opportunities?profession=${pid}&stage=${stage}${grade ? `&grade=${grade}` : ''}&limit=50`,
      ),
    enabled: mode === 'graph',
  })
  const used = new Set(route.steps.map((s) => s.opportunity?.id).filter(Boolean))
  const available = options.data?.filter((o) => !used.has(o.id)) ?? []

  const add = useEdit(studentId, () =>
    api(`/counselor/hypotheses/${route.hypothesis.id}/steps`, {
      method: 'POST',
      body: JSON.stringify(
        mode === 'graph' ? { stage, opportunity_id: opportunity, note: note || null } : { stage, title, note: note || null },
      ),
    }),
  )
  const ready = mode === 'graph' ? Boolean(opportunity) : title.trim().length > 2

  return (
    <form
      className="space-y-2 rounded-xl border border-dashed border-brand-500 p-3"
      onSubmit={(e) => {
        e.preventDefault()
        if (ready) add.mutate(undefined, { onSuccess: onClose })
      }}
    >
      <div className="grid grid-cols-2 gap-1 rounded-xl bg-slate-100 p-1 text-sm dark:bg-slate-800">
        {(['graph', 'custom'] as const).map((m) => (
          <button
            key={m}
            type="button"
            onClick={() => setMode(m)}
            className={clsx('min-h-10 rounded-lg', mode === m && 'bg-white font-medium shadow-sm dark:bg-slate-900')}
          >
            {m === 'graph' ? 'Из графа' : 'Свой шаг'}
          </button>
        ))}
      </div>
      {mode === 'graph' ? (
        options.isLoading ? (
          <Loader2 className="mx-auto size-5 animate-spin text-brand-700" />
        ) : available.length ? (
          <select value={opportunity} onChange={(e) => setOpportunity(e.target.value)} className={clsx(inputCls, 'min-h-11')} aria-label="Возможность">
            <option value="">Выберите возможность…</option>
            {available.map((o) => (
              <option key={o.id} value={o.id}>
                {o.title} — {o.organization.short_name}, {o.online ? 'онлайн' : o.municipality.name}
              </option>
            ))}
          </select>
        ) : (
          <p className="text-sm text-slate-500">Подходящих возможностей в графе нет — добавьте свой шаг.</p>
        )
      ) : (
        <input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Например: поговорить с выпускником УрФУ" className={inputCls} aria-label="Название шага" />
      )}
      <textarea value={note} onChange={(e) => setNote(e.target.value)} rows={2} placeholder="Пояснение для ученика (необязательно)" className={inputCls} aria-label="Пояснение" />
      {add.isError && (
        <p role="alert" className="text-xs text-red-600">
          {errorText(add.error)}
        </p>
      )}
      <div className="flex gap-2">
        <button type="submit" disabled={!ready || add.isPending} className="min-h-11 flex-1 rounded-xl bg-brand-700 text-sm font-medium text-white disabled:opacity-40">
          Добавить
        </button>
        <button type="button" onClick={onClose} className="min-h-11 rounded-xl border border-slate-300 px-4 text-sm dark:border-slate-700">
          Отмена
        </button>
      </div>
    </form>
  )
}

// ---------- гипотеза: статус, комментарии, маршрут ----------

function HypothesisEditor({ route, studentId, grade }: { route: Route; studentId: string; grade: number | null }) {
  const [adding, setAdding] = useState<Stage | null>(null)
  const [statusDraft, setStatusDraft] = useState<HypothesisStatus | null>(null)
  const [statusComment, setStatusComment] = useState('')
  const [comment, setComment] = useState('')
  const h = route.hypothesis

  const setStatus = useEdit(studentId, () =>
    api(`/counselor/hypotheses/${h.id}/status`, {
      method: 'PATCH',
      body: JSON.stringify({ status: statusDraft, comment: statusComment || null }),
    }),
  )
  const addComment = useEdit(studentId, () =>
    api(`/counselor/hypotheses/${h.id}/comments`, { method: 'POST', body: JSON.stringify({ text: comment }) }),
  )

  return (
    <div className="space-y-5">
      <section className="rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
        <div className="flex items-center justify-between gap-2">
          <div>
            <p className="font-semibold">{h.profession.name}</p>
            <p className="text-xs text-slate-500">уверенность {Math.round(h.confidence * 100)}%</p>
          </div>
          <StatusBadge status={h.status} />
        </div>
        <fieldset className="mt-3">
          <legend className="mb-1.5 text-xs font-medium text-slate-500">Изменить статус</legend>
          <div className="grid grid-cols-2 gap-1.5">
            {STATUSES.map((s) => (
              <button
                key={s}
                type="button"
                onClick={() => setStatusDraft(s === h.status ? null : s)}
                className={clsx(
                  'min-h-11 rounded-lg border text-sm',
                  (statusDraft ?? h.status) === s ? 'border-brand-700 bg-brand-50 font-medium dark:bg-brand-900/30' : 'border-slate-200 dark:border-slate-700',
                )}
              >
                {HYPOTHESIS_STATUS_LABEL[s]}
              </button>
            ))}
          </div>
        </fieldset>
        {statusDraft && (
          <form
            className="mt-2 space-y-2"
            onSubmit={(e) => {
              e.preventDefault()
              setStatus.mutate(undefined, {
                onSuccess: () => {
                  setStatusDraft(null)
                  setStatusComment('')
                },
              })
            }}
          >
            <input value={statusComment} onChange={(e) => setStatusComment(e.target.value)} placeholder="Причина (попадёт в журнал)" className={inputCls} aria-label="Причина" />
            <button type="submit" disabled={setStatus.isPending} className="min-h-11 w-full rounded-xl bg-brand-700 text-sm font-medium text-white">
              Сохранить статус «{HYPOTHESIS_STATUS_LABEL[statusDraft]}»
            </button>
          </form>
        )}
      </section>

      <section aria-labelledby="comments-title" className="space-y-2">
        <h3 id="comments-title" className="flex items-center gap-1.5 font-semibold">
          <MessageSquare className="size-4" aria-hidden /> Комментарии для ученика
        </h3>
        {route.comments.map((c) => (
          <p key={c.id} className="rounded-xl bg-indigo-50 p-3 text-sm dark:bg-indigo-950">
            {c.text}
            <span className="mt-1 block text-[11px] text-slate-500">
              {c.author} · {formatDateTime(c.created_at)}
            </span>
          </p>
        ))}
        <form
          className="flex gap-2"
          onSubmit={(e) => {
            e.preventDefault()
            if (comment.trim()) addComment.mutate(undefined, { onSuccess: () => setComment('') })
          }}
        >
          <input value={comment} onChange={(e) => setComment(e.target.value)} placeholder="Совет или вопрос ученику" className={inputCls} aria-label="Комментарий" />
          <button type="submit" disabled={!comment.trim() || addComment.isPending} aria-label="Отправить комментарий" className="flex size-11 shrink-0 items-center justify-center rounded-xl bg-brand-700 text-white disabled:opacity-40">
            <Check className="size-5" aria-hidden />
          </button>
        </form>
      </section>

      <section aria-label="Маршрут" className="space-y-4">
        {STAGES.map((stage) => {
          const steps = route.steps.filter((s) => s.stage === stage)
          return (
            <div key={stage}>
              <div className="mb-2 flex items-center justify-between">
                <h3 className="text-sm font-semibold">{STAGE_LABEL[stage]}</h3>
                {adding !== stage && (
                  <button type="button" onClick={() => setAdding(stage)} className="flex min-h-11 items-center gap-1 px-2 text-sm font-medium text-brand-700 dark:text-brand-500">
                    <Plus className="size-4" aria-hidden /> Шаг
                  </button>
                )}
              </div>
              <ul className="space-y-2">
                {steps.map((step, i) => (
                  <EditableStep key={step.id} step={step} studentId={studentId} first={i === 0} last={i === steps.length - 1} />
                ))}
                {!steps.length && adding !== stage && <li className="text-xs text-slate-400">Пока пусто</li>}
              </ul>
              {adding === stage && (
                <div className="mt-2">
                  <AddStep route={route} stage={stage} grade={grade} studentId={studentId} onClose={() => setAdding(null)} />
                </div>
              )}
            </div>
          )
        })}
      </section>
    </div>
  )
}

// ---------- профиль и журнал ----------

function Bars({ labels, values }: { labels: string[]; values: number[] }) {
  return (
    <dl className="space-y-1.5">
      {labels.map((label, i) => (
        <div key={label} className="flex items-center gap-2 text-xs">
          <dt className="w-32 shrink-0 text-slate-500">{label}</dt>
          <dd className="h-2 flex-1 rounded-full bg-slate-200 dark:bg-slate-800">
            <span className="block h-2 rounded-full bg-brand-600" style={{ width: `${values[i] * 100}%` }} />
          </dd>
        </div>
      ))}
    </dl>
  )
}

function Profile({ diagnostic }: { diagnostic: Diagnostic | null }) {
  if (!diagnostic) return <p className="text-sm text-slate-500">Ученик ещё не проходил диагностику.</p>
  return (
    <div className="space-y-4 text-sm">
      <p className="text-xs text-slate-500">Диагностика от {formatDateTime(diagnostic.created_at)}</p>
      {diagnostic.riasec && (
        <section>
          <h3 className="mb-2 font-semibold">Интересы (RIASEC)</h3>
          <Bars labels={RIASEC_LABEL} values={diagnostic.riasec} />
        </section>
      )}
      {diagnostic.klimov && (
        <section>
          <h3 className="mb-2 font-semibold">Типы профессий (Климов)</h3>
          <Bars labels={KLIMOV_LABEL} values={diagnostic.klimov} />
        </section>
      )}
      {diagnostic.interests_text && (
        <section>
          <h3 className="mb-1 font-semibold">Рассказ о себе</h3>
          <p className="rounded-xl bg-slate-100 p-3 italic dark:bg-slate-800">«{diagnostic.interests_text}»</p>
        </section>
      )}
      {diagnostic.signals.length > 0 && (
        <section>
          <h3 className="mb-1 font-semibold">Что выделил ИИ</h3>
          <ul className="space-y-1">
            {diagnostic.signals.map((s) => (
              <li key={`${s.phrase}-${s.target_id}`} className="text-xs">
                <span className={s.polarity < 0 ? 'text-red-600' : 'text-emerald-700'}>{s.polarity < 0 ? '−' : '+'}</span>{' '}
                {s.target_name} <span className="text-slate-400">← «{s.phrase}»</span>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  )
}

const JOURNAL_ICON = { event: History, route: RouteIcon, comment: MessageSquare }

function Journal({ entries }: { entries: JournalEntry[] }) {
  if (!entries.length) return <p className="text-sm text-slate-500">Изменений пока нет.</p>
  return (
    <ol className="space-y-3">
      {entries.map((e, i) => {
        const Icon = JOURNAL_ICON[e.kind]
        const ev = e.event
        return (
          <li key={i} className="flex gap-3 text-sm">
            <span className="flex size-8 shrink-0 items-center justify-center rounded-full bg-slate-100 text-slate-500 dark:bg-slate-800">
              <Icon className="size-4" aria-hidden />
            </span>
            <div className="min-w-0">
              <p className="text-xs text-slate-500">
                {formatDateTime(e.at)} · {e.profession}
              </p>
              <p>{e.text}</p>
              {ev && ev.kind !== 'created' && (
                <p className="text-xs tabular-nums text-slate-500">
                  {Math.round(ev.confidence_before * 100)}% → {Math.round(ev.confidence_after * 100)}%
                  {ev.status_before !== ev.status_after && ` · ${HYPOTHESIS_STATUS_LABEL[ev.status_after]}`}
                </p>
              )}
              {e.actor && (
                <p className="flex items-center gap-1 text-[11px] text-slate-400">
                  <UserRound className="size-3" aria-hidden />
                  {e.actor}
                </p>
              )}
            </div>
          </li>
        )
      })}
    </ol>
  )
}

// ---------- страница ----------

export default function StudentDetail() {
  const { id = '' } = useParams()
  const [tab, setTab] = useState<Tab>('routes')
  const [current, setCurrent] = useState<string | null>(null)
  const detail = useQuery({ queryKey: ['student', id], queryFn: () => api<Detail>(`/counselor/students/${id}`) })

  if (detail.isLoading) return <Loader2 className="mx-auto size-6 animate-spin text-brand-700" aria-label="Загрузка" />
  if (detail.isError || !detail.data) return <p role="alert">Не удалось загрузить карточку ученика.</p>
  const { student, routes, diagnostic, journal } = detail.data
  const route = routes.find((r) => r.hypothesis.id === current) ?? routes[0]

  return (
    <div className="space-y-4">
      <Link to="/app" className="inline-flex min-h-11 items-center gap-1 text-sm font-medium text-brand-700 dark:text-brand-500">
        <ArrowLeft className="size-4" aria-hidden /> Все ученики
      </Link>
      <header>
        <h1 className="text-xl font-bold">{student.full_name}</h1>
        <p className="text-sm text-slate-500">
          {[student.grade && `${student.grade} класс`, student.school, student.municipality].filter(Boolean).join(' · ')}
        </p>
      </header>

      <div role="tablist" className="grid grid-cols-3 gap-1 rounded-xl bg-slate-100 p-1 text-sm dark:bg-slate-800">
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
            className={clsx('min-h-10 rounded-lg', tab === key && 'bg-white font-medium shadow-sm dark:bg-slate-900')}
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
                  className={clsx(
                    'min-h-11 shrink-0 rounded-full border px-4 text-sm',
                    r.hypothesis.id === route.hypothesis.id
                      ? 'border-brand-700 bg-brand-700 text-white'
                      : 'border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-900',
                  )}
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
