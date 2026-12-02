import { useMutation, useQueryClient } from '@tanstack/react-query'
import { clsx } from 'clsx'
import { ArrowDownRight, ArrowRight, ArrowUpRight, Loader2, X } from 'lucide-react'
import { useEffect, useState } from 'react'

import { api, ApiError } from '../../lib/api'
import type { FeedbackResult, FeedbackScales, RouteStep } from '../../lib/types'
import { HYPOTHESIS_STATUS_LABEL, SCALE_QUESTIONS } from '../../lib/types'

const pct = (x: number) => `${Math.round(x * 100)}%`

function Changes({ result, onClose }: { result: FeedbackResult; onClose: () => void }) {
  return (
    <div className="space-y-4">
      <h2 className="text-lg font-bold">Спасибо за отзыв!</h2>
      {result.changes.length === 0 ? (
        <p className="text-sm text-slate-500">Отзыв сохранён, оценки гипотез почти не изменились.</p>
      ) : (
        <>
          <p className="text-sm text-slate-500">Вот как он повлиял на твои гипотезы:</p>
          <ul className="space-y-2">
            {result.changes.map((c) => {
              const up = c.confidence_after > c.confidence_before
              const Arrow = up ? ArrowUpRight : ArrowDownRight
              return (
                <li key={c.id} className="rounded-xl border border-slate-200 p-3 text-sm dark:border-slate-800">
                  <div className="flex items-center gap-2 font-medium">
                    <Arrow className={clsx('size-4 shrink-0', up ? 'text-emerald-600' : 'text-red-500')} aria-hidden />
                    {c.profession}
                  </div>
                  <p className="mt-1 flex items-center gap-1.5 tabular-nums text-slate-600 dark:text-slate-300">
                    уверенность {pct(c.confidence_before)} <ArrowRight className="size-3" aria-hidden /> {pct(c.confidence_after)}
                    {c.status_after !== c.status_before && <> · {HYPOTHESIS_STATUS_LABEL[c.status_after]}</>}
                  </p>
                  {c.kind === 'spillover' && <p className="mt-1 text-xs text-slate-500">{c.reason}</p>}
                </li>
              )
            })}
          </ul>
        </>
      )}
      <button type="button" onClick={onClose} className="min-h-12 w-full rounded-xl bg-brand-700 font-semibold text-white">
        Готово
      </button>
    </div>
  )
}

export default function FeedbackSheet({ step, onClose }: { step: RouteStep; onClose: () => void }) {
  const queryClient = useQueryClient()
  const [scales, setScales] = useState<Partial<FeedbackScales>>({})
  const [comment, setComment] = useState('')

  const submit = useMutation({
    mutationFn: () =>
      api<FeedbackResult>(`/route-steps/${step.id}/feedback`, {
        method: 'POST',
        body: JSON.stringify({ ...scales, comment: comment.trim() || null }),
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['routes'] })
      queryClient.invalidateQueries({ queryKey: ['diagnostic'] })
    },
  })

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    document.addEventListener('keydown', onKey)
    document.body.style.overflow = 'hidden'
    return () => {
      document.removeEventListener('keydown', onKey)
      document.body.style.overflow = ''
    }
  }, [onClose])

  const complete = SCALE_QUESTIONS.every((q) => scales[q.key])

  return (
    <div className="fixed inset-0 z-30 flex items-end justify-center bg-slate-900/40 sm:items-center" onClick={onClose}>
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="feedback-title"
        onClick={(e) => e.stopPropagation()}
        className="safe-bottom max-h-[92dvh] w-full max-w-lg overflow-y-auto rounded-t-3xl bg-white p-5 sm:rounded-3xl dark:bg-slate-900"
      >
        {submit.data ? (
          <Changes result={submit.data} onClose={onClose} />
        ) : (
          <form
            className="space-y-5"
            onSubmit={(e) => {
              e.preventDefault()
              if (complete) submit.mutate()
            }}
          >
            <div className="flex items-start justify-between gap-3">
              <div>
                <h2 id="feedback-title" className="text-lg font-bold">
                  Как прошло?
                </h2>
                <p className="text-sm text-slate-500">{step.title}</p>
              </div>
              <button type="button" onClick={onClose} aria-label="Закрыть" className="flex size-11 shrink-0 items-center justify-center rounded-xl">
                <X className="size-5" aria-hidden />
              </button>
            </div>

            {SCALE_QUESTIONS.map((q) => (
              <fieldset key={q.key}>
                <legend className="mb-2 text-sm font-medium">{q.question}</legend>
                <div className="grid grid-cols-5 gap-1.5">
                  {[1, 2, 3, 4, 5].map((v) => (
                    <label
                      key={v}
                      className={clsx(
                        'flex min-h-11 cursor-pointer items-center justify-center rounded-lg border text-sm font-semibold',
                        scales[q.key] === v ? 'border-brand-700 bg-brand-700 text-white' : 'border-slate-200 dark:border-slate-700',
                      )}
                    >
                      <input
                        type="radio"
                        name={q.key}
                        value={v}
                        className="sr-only"
                        checked={scales[q.key] === v}
                        onChange={() => setScales((s) => ({ ...s, [q.key]: v }))}
                      />
                      {v}
                    </label>
                  ))}
                </div>
                <div className="mt-1 flex justify-between text-[11px] text-slate-400">
                  <span>{q.low}</span>
                  <span>{q.high}</span>
                </div>
              </fieldset>
            ))}

            <label className="block">
              <span className="mb-1 block text-sm font-medium">Что запомнилось? (необязательно)</span>
              <textarea
                value={comment}
                onChange={(e) => setComment(e.target.value)}
                maxLength={1000}
                rows={3}
                placeholder="Например: понравилось паять, но было скучно слушать теорию"
                className="w-full rounded-xl border border-slate-300 bg-white p-3 text-base dark:border-slate-700 dark:bg-slate-900"
              />
            </label>

            {submit.isError && (
              <p role="alert" className="text-sm text-red-600">
                {submit.error instanceof ApiError ? submit.error.message : 'Не удалось отправить отзыв'}
              </p>
            )}

            <button
              type="submit"
              disabled={!complete || submit.isPending}
              className="flex min-h-12 w-full items-center justify-center gap-2 rounded-xl bg-brand-700 font-semibold text-white disabled:opacity-40"
            >
              {submit.isPending && <Loader2 className="size-5 animate-spin" aria-hidden />}
              Отправить отзыв
            </button>
          </form>
        )}
      </div>
    </div>
  )
}
