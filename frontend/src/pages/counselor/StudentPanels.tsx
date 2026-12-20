/** Вкладки «Профиль» и «Журнал» в карточке ученика. */
import { History, MessageSquare, Route as RouteIcon, UserRound } from 'lucide-react'

import { formatDateTime } from '../../lib/format'
import type { Diagnostic, JournalEntry } from '../../lib/types'
import { HYPOTHESIS_STATUS_LABEL, KLIMOV_LABEL, RIASEC_LABEL } from '../../lib/types'

// ---------- профиль и журнал ----------

function Bars({ labels, values }: { labels: string[]; values: number[] }) {
  return (
    <dl className="space-y-1.5">
      {labels.map((label, i) => (
        <div key={label} className="flex items-center gap-2 text-xs">
          <dt className="w-32 shrink-0 text-slate-500">{label}</dt>
          <dd className="h-2 flex-1 rounded-full bg-slate-200">
            <span className="block h-2 rounded-full bg-brand-600" style={{ width: `${values[i] * 100}%` }} />
          </dd>
        </div>
      ))}
    </dl>
  )
}

export function Profile({ diagnostic }: { diagnostic: Diagnostic | null }) {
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
          <p className="rounded-xl bg-slate-100 p-3 italic">«{diagnostic.interests_text}»</p>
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

export function Journal({ entries }: { entries: JournalEntry[] }) {
  if (!entries.length) return <p className="text-sm text-slate-500">Изменений пока нет.</p>
  return (
    <ol className="space-y-3">
      {entries.map((e, i) => {
        const Icon = JOURNAL_ICON[e.kind]
        const ev = e.event
        return (
          <li key={i} className="flex gap-3 text-sm">
            <span className="flex size-8 shrink-0 items-center justify-center rounded-full bg-slate-100 text-slate-500">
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
