import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Bot, Check, ExternalLink, Loader2, X } from 'lucide-react'
import { useState } from 'react'

import { api } from '../../lib/api'
import type { CollectorSource, PartnerOpportunity } from '../../lib/types'
import { FORMAT_LABEL, STAGE_LABEL } from '../../lib/types'

const EVIDENCE_LABEL: Record<string, string> = {
  date: 'Дата',
  grades: 'Классы',
  place: 'Место',
  format: 'Формат',
}

const OUTCOME_LABEL: Record<string, string> = {
  created: 'на модерации',
  duplicate: 'дубль',
  rejected: 'отклонено',
  not_event: 'не анонс',
  error: 'ошибка',
}

function Sources() {
  const sources = useQuery({ queryKey: ['collector-sources'], queryFn: () => api<CollectorSource[]>('/moderation/sources') })
  if (!sources.data) return null
  return (
    <section className="space-y-2" aria-label="Автосбор мероприятий">
      <h2 className="font-semibold">Автосбор мероприятий</h2>
      <p className="text-xs text-slate-500">
        Сборщик раз в день читает сайты организаций и региональные порталы. Каждое поле подтверждено цитатой со страницы, а прошедшие и удалённые события уходят в архив сами.
      </p>
      <ul className="space-y-2">
        {sources.data.map((s) => (
          <li key={s.id} className="rounded-2xl border border-slate-200 bg-white p-3 text-xs dark:border-slate-800 dark:bg-slate-900">
            <p className="text-sm font-medium">{s.name}</p>
            <p className="mt-0.5 text-slate-500">
              {s.last_run
                ? `${new Date(s.last_run.started_at).toLocaleString('ru-RU', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })}: страниц ${s.last_run.pages}, новых ${s.last_run.created}, дублей ${s.last_run.duplicates}, отклонено ${s.last_run.rejected}`
                : 'ещё не запускался'}
            </p>
            {s.last_run?.errors.slice(0, 2).map((e) => (
              <p key={e} className="break-all text-red-600">
                {e}
              </p>
            ))}
            {s.recent.length > 0 && (
              <ul className="mt-1.5 space-y-0.5">
                {s.recent.map((p) => (
                  <li key={p.url} className="truncate text-slate-500">
                    <span className="font-medium text-slate-700 dark:text-slate-300">{OUTCOME_LABEL[p.outcome] ?? p.outcome}</span>
                    {p.reason && ` — ${p.reason}`} · <a href={p.url} target="_blank" rel="noreferrer" className="underline">{new URL(p.url).pathname}</a>
                  </li>
                ))}
              </ul>
            )}
          </li>
        ))}
      </ul>
    </section>
  )
}

function QueueItem({ o }: { o: PartnerOpportunity }) {
  const qc = useQueryClient()
  const [comment, setComment] = useState('')
  const [rejecting, setRejecting] = useState(false)
  const decide = useMutation({
    mutationFn: (approve: boolean) =>
      api(`/moderation/${o.id}`, { method: 'POST', body: JSON.stringify({ approve, comment: comment || null }) }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['moderation'] }),
  })

  return (
    <li className="space-y-2 rounded-2xl border border-slate-200 bg-white p-4 text-sm dark:border-slate-800 dark:bg-slate-900">
      {o.origin === 'collected' && (
        <p className="flex items-center gap-1.5 text-xs font-medium text-indigo-700 dark:text-indigo-300">
          <Bot className="size-4" aria-hidden /> Найдено автоматически
          {o.extracted_by && <span className="font-normal text-slate-500">· {o.extracted_by === 'rules' ? 'по правилам' : 'с помощью ИИ'}</span>}
        </p>
      )}
      <p className="text-xs text-slate-500">
        {o.organization} · {FORMAT_LABEL[o.format]} · стадия «{STAGE_LABEL[o.stage]}»
      </p>
      <p className="font-semibold">{o.title}</p>
      <p className="text-slate-600 dark:text-slate-300">{o.description}</p>
      <p className="text-xs text-slate-500">
        {o.grade_min}–{o.grade_max} класс · {o.online ? 'онлайн' : o.municipality.name}
        {o.starts_on && ` · с ${new Date(o.starts_on).toLocaleDateString('ru-RU')}`}
        {o.seats && ` · мест ${o.seats}`}
      </p>
      <p className="text-xs">
        <span className="text-slate-500">Профессии: </span>
        {o.professions.map((p) => p.name).join(', ')}
      </p>
      {o.source_url && (
        <div className="space-y-1.5 rounded-xl bg-slate-50 p-3 text-xs dark:bg-slate-950">
          <a href={o.source_url} target="_blank" rel="noreferrer" className="flex items-center gap-1 break-all font-medium text-brand-700 dark:text-brand-500">
            {o.source_url} <ExternalLink className="size-3 shrink-0" aria-hidden />
          </a>
          {Object.entries(o.evidence).map(([field, quote]) => (
            <p key={field}>
              <span className="text-slate-500">{EVIDENCE_LABEL[field] ?? field}: </span>«{quote}»
            </p>
          ))}
        </div>
      )}
      {rejecting && (
        <input
          value={comment}
          onChange={(e) => setComment(e.target.value)}
          placeholder="Что исправить партнёру"
          className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-base dark:border-slate-700 dark:bg-slate-900"
          aria-label="Комментарий модератора"
        />
      )}
      <div className="flex gap-2">
        {rejecting ? (
          <button
            type="button"
            onClick={() => setRejecting(false)}
            className="min-h-11 rounded-xl px-3 text-sm text-slate-500"
          >
            Отмена
          </button>
        ) : (
          <button
            type="button"
            disabled={decide.isPending}
            onClick={() => decide.mutate(true)}
            className="flex min-h-11 flex-1 items-center justify-center gap-1.5 rounded-xl bg-brand-700 font-medium text-white"
          >
            <Check className="size-4" aria-hidden /> Опубликовать
          </button>
        )}
        <button
          type="button"
          disabled={decide.isPending || (rejecting && !comment.trim())}
          onClick={() => (rejecting ? decide.mutate(false) : setRejecting(true))}
          className="flex min-h-11 flex-1 items-center justify-center gap-1.5 rounded-xl border border-red-300 font-medium text-red-700 disabled:opacity-40 dark:border-red-800 dark:text-red-300"
        >
          <X className="size-4" aria-hidden /> {rejecting ? 'Отклонить с комментарием' : 'Отклонить'}
        </button>
      </div>
    </li>
  )
}

export default function Moderation() {
  const queue = useQuery({ queryKey: ['moderation'], queryFn: () => api<PartnerOpportunity[]>('/moderation/queue') })
  if (queue.isLoading) return <Loader2 className="mx-auto size-6 animate-spin text-brand-700" aria-label="Загрузка" />
  if (queue.isError || !queue.data) return <p role="alert">Не удалось загрузить очередь.</p>
  return (
    <div className="space-y-4">
      <header>
        <h1 className="text-xl font-bold">Модерация</h1>
        <p className="mt-1 text-sm text-slate-500">
          События партнёров попадают в маршруты школьников только после проверки. В очереди: {queue.data.length}.
        </p>
      </header>
      <ul className="space-y-3">
        {queue.data.map((o) => (
          <QueueItem key={o.id} o={o} />
        ))}
        {!queue.data.length && <li className="py-6 text-center text-sm text-slate-500">Очередь пуста</li>}
      </ul>
      <Sources />
    </div>
  )
}
