import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Check, Loader2, X } from 'lucide-react'
import { useState } from 'react'

import { api } from '../../lib/api'
import type { PartnerOpportunity } from '../../lib/types'
import { FORMAT_LABEL, STAGE_LABEL } from '../../lib/types'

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
    </div>
  )
}
