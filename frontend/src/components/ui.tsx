import { clsx } from 'clsx'

import { STAGES, stageColor } from '../lib/stages'

/** Знак «Навигатора»: станция-кольцо на отрезке линии. */
export function Mark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" fill="none" className={clsx('size-6', className)} aria-hidden>
      <path d="M2 16h28" stroke="currentColor" strokeWidth="4" />
      <circle cx="16" cy="16" r="7" fill="var(--color-paper)" stroke="currentColor" strokeWidth="4" />
    </svg>
  )
}

/** Словесный знак. */
export function Wordmark({ className }: { className?: string }) {
  return (
    <span className={clsx('flex items-center gap-2 text-ink', className)}>
      <Mark className="size-6" />
      <span className="text-[1.25rem] leading-none font-extrabold tracking-[-0.03em]">Навигатор</span>
    </span>
  )
}

/* ───────────────────────── этапы маршрута ───────────────────────── */

/** Метка этапа: цветной отрезок и код. */
export function StageTag({ stage, className }: { stage: number; className?: string }) {
  const s = STAGES[stage - 1]
  return (
    <span className={clsx('mono inline-flex items-center gap-1.5 text-[0.6875rem] uppercase', className)}>
      <span className="h-1 w-4" style={{ background: stageColor(stage) }} aria-hidden />
      {s.code} {s.title}
    </span>
  )
}

export type RouteStop = {
  stage: number
  title: string
  place: string
  date: string
  status: 'done' | 'current' | 'next'
}

/**
 * Схема маршрута: станции на линии, цвет отрезка — этап.
 * Вертикальная на всех ширинах: так подписи не обрезаются.
 */
export function RouteLine({ stops, className }: { stops: RouteStop[]; className?: string }) {
  return (
    <ol className={clsx('relative', className)}>
      {stops.map((s, i) => {
        const last = i === stops.length - 1
        return (
          <li key={s.title} className="relative grid grid-cols-[1.5rem_1fr_auto] gap-x-4 pb-7 last:pb-0">
            {!last && (
              <span
                className="absolute top-3 left-[0.6875rem] h-full w-[3px]"
                style={{ background: s.status === 'next' ? 'var(--color-line)' : stageColor(s.stage) }}
                aria-hidden
              />
            )}
            <span className="relative z-10 mt-0.5 flex size-6 items-center justify-center" aria-hidden>
              {s.status === 'current' ? (
                <span className="size-5 rounded-full border-[5px] border-signal bg-paper" />
              ) : (
                <span
                  className="size-4 rounded-full border-[3px] bg-paper"
                  style={{ borderColor: s.status === 'next' ? 'var(--color-slate-300)' : stageColor(s.stage) }}
                />
              )}
            </span>
            <span className="min-w-0">
              <StageTag stage={s.stage} className={s.status === 'next' ? 'text-slate-400' : 'text-graphite'} />
              <span className={clsx('mt-1 block font-semibold leading-snug', s.status === 'next' && 'text-slate-400')}>
                {s.title}
              </span>
              <span className="block text-sm text-graphite">{s.place}</span>
              {s.status === 'current' && (
                <span className="mono mt-1.5 inline-block bg-signal px-1.5 py-0.5 text-[0.6875rem] text-white uppercase">
                  Вы здесь
                </span>
              )}
            </span>
            <span className="mono pt-0.5 text-right text-xs text-graphite tabular-nums">
              {s.status === 'done' ? `✓ ${s.date}` : s.date}
            </span>
          </li>
        )
      })}
    </ol>
  )
}

/** Шкала с делениями и числом. value — от 0 до 1. */
export function Meter({
  value,
  label,
  tone = 'ink',
  dark = false,
}: {
  value: number
  label?: string
  tone?: 'ink' | 'signal'
  /** Шкала на чернильном фоне */
  dark?: boolean
}) {
  const bg = dark ? 'var(--color-ink)' : 'var(--color-paper)'
  const pct = Math.round(value * 100)
  return (
    <span className="flex items-center gap-3">
      <span
        className={clsx('relative h-2 flex-1', dark ? 'bg-slate-700' : 'bg-slate-100')}
        role="meter"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={pct}
        aria-label={label}
      >
        <span
          className={clsx('absolute inset-y-0 left-0', tone === 'signal' ? 'bg-signal' : dark ? 'bg-paper' : 'bg-ink')}
          style={{ width: `${pct}%` }}
        />
        {/* Деления через каждые 10% */}
        <span
          className="absolute inset-0"
          style={{
            backgroundImage: `repeating-linear-gradient(90deg, transparent 0 calc(10% - 2px), ${bg} calc(10% - 2px) 10%)`,
          }}
          aria-hidden
        />
      </span>
      <span className="mono w-10 text-right text-sm tabular-nums">{pct}%</span>
    </span>
  )
}
