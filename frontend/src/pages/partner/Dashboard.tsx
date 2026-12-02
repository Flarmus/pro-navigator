import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { clsx } from 'clsx'
import { Archive, CalendarCheck, FileUp, KeyRound, Loader2, Pencil, Plus, Route as RouteIcon } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'

import { api } from '../../lib/api'
import type { PartnerDashboard, PartnerOpportunity, PublicationStatus } from '../../lib/types'
import { FORMAT_LABEL, PUBLICATION_LABEL } from '../../lib/types'

const STATUS_TONE: Record<PublicationStatus, string> = {
  draft: 'bg-slate-100 text-slate-700',
  pending: 'bg-sky-100 text-sky-800 dark:bg-sky-950 dark:text-sky-200',
  published: 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200',
  rejected: 'bg-red-100 text-red-800 dark:bg-red-950 dark:text-red-200',
  archived: 'bg-slate-100 text-slate-500 dark:bg-slate-800',
}

type Filter = 'all' | 'attention' | 'pending' | 'archived'

function formatDate(iso: string) {
  return new Date(iso).toLocaleDateString('ru-RU', { day: 'numeric', month: 'long' })
}

function needsAttention(o: PartnerOpportunity) {
  return (o.status === 'published' && o.freshness !== 'fresh') || o.status === 'rejected'
}

function OpportunityCard({ o }: { o: PartnerOpportunity }) {
  const qc = useQueryClient()
  const refresh = () => {
    qc.invalidateQueries({ queryKey: ['partner-opps'] })
    qc.invalidateQueries({ queryKey: ['partner-me'] })
  }
  const confirm = useMutation({ mutationFn: () => api(`/partner/opportunities/${o.id}/confirm`, { method: 'POST' }), onSuccess: refresh })
  const archive = useMutation({ mutationFn: () => api(`/partner/opportunities/${o.id}/archive`, { method: 'POST' }), onSuccess: refresh })
  const [askArchive, setAskArchive] = useState(false)
  const live = o.status === 'published'

  return (
    <li className="rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
      <div className="flex flex-wrap items-center gap-1.5 text-xs">
        <span className={clsx('rounded-full px-2 py-0.5 font-medium', STATUS_TONE[o.status])}>{PUBLICATION_LABEL[o.status]}</span>
        <span className="text-slate-500">{FORMAT_LABEL[o.format]}</span>
        {o.in_routes > 0 && (
          <span className="flex items-center gap-1 text-brand-700 dark:text-brand-500">
            <RouteIcon className="size-3" aria-hidden /> в маршрутах: {o.in_routes}
          </span>
        )}
      </div>
      <p className="mt-1.5 font-semibold leading-snug">{o.title}</p>
      <p className="mt-0.5 text-xs text-slate-500">
        {o.grade_min}–{o.grade_max} класс · {o.online ? 'онлайн' : o.municipality.name}
        {o.starts_on && ` · с ${formatDate(o.starts_on)}`}
      </p>
      <p className="mt-1 text-xs text-slate-500">{o.professions.map((p) => p.name).join(', ')}</p>

      {live && o.freshness !== 'fresh' && (
        <p
          className={clsx(
            'mt-2 rounded-lg px-3 py-2 text-xs',
            o.freshness === 'stale' ? 'bg-red-50 text-red-800 dark:bg-red-950 dark:text-red-200' : 'bg-amber-50 text-amber-800 dark:bg-amber-950 dark:text-amber-200',
          )}
        >
          {o.freshness === 'stale'
            ? 'Данные устарели — событие не попадает в новые маршруты, пока вы не подтвердите актуальность.'
            : `Данные актуальны до ${formatDate(o.valid_until)} — подтвердите, если всё в силе.`}
        </p>
      )}
      {o.status === 'rejected' && o.moderation_comment && (
        <p className="mt-2 rounded-lg bg-red-50 px-3 py-2 text-xs text-red-800 dark:bg-red-950 dark:text-red-200">
          Модератор: {o.moderation_comment}
        </p>
      )}
      {live && o.freshness === 'fresh' && (
        <p className="mt-2 text-xs text-slate-400">Актуально до {formatDate(o.valid_until)}</p>
      )}

      {o.status !== 'archived' && (
        <div className="mt-3 flex flex-wrap gap-2">
          {live && o.freshness !== 'fresh' && (
            <button
              type="button"
              onClick={() => confirm.mutate()}
              disabled={confirm.isPending}
              className="flex min-h-11 items-center gap-1.5 rounded-xl bg-brand-700 px-4 text-sm font-medium text-white"
            >
              <CalendarCheck className="size-4" aria-hidden /> Данные актуальны
            </button>
          )}
          <Link to={`/app/opportunities/${o.id}`} className="flex min-h-11 items-center gap-1.5 rounded-xl border border-slate-300 px-4 text-sm dark:border-slate-700">
            <Pencil className="size-4" aria-hidden /> Изменить
          </Link>
          {askArchive ? (
            <span className="flex items-center gap-1 text-sm">
              В архив?
              <button type="button" onClick={() => archive.mutate()} className="min-h-11 px-2 font-medium text-red-600">
                Да
              </button>
              <button type="button" onClick={() => setAskArchive(false)} className="min-h-11 px-2">
                Нет
              </button>
            </span>
          ) : (
            <button type="button" onClick={() => setAskArchive(true)} className="flex min-h-11 items-center gap-1.5 rounded-xl px-3 text-sm text-slate-500">
              <Archive className="size-4" aria-hidden /> В архив
            </button>
          )}
        </div>
      )}
    </li>
  )
}

function ApiKey() {
  const token = useMutation({ mutationFn: () => api<{ token: string; expires_days: number }>('/partner/token', { method: 'POST' }) })
  return (
    <details className="rounded-2xl border border-slate-200 bg-white p-4 text-sm dark:border-slate-800 dark:bg-slate-900">
      <summary className="flex cursor-pointer items-center gap-2 font-medium">
        <KeyRound className="size-4" aria-hidden /> Интеграция по API
      </summary>
      <p className="mt-2 text-slate-500">
        Ключ позволяет выгружать события из вашей системы автоматически: те же методы <code>/api/partner/…</code>, что и в кабинете.
        Документация — на странице <a className="text-brand-700 underline" href="/api/docs" target="_blank" rel="noreferrer">/api/docs</a>.
      </p>
      {token.data ? (
        <>
          <textarea readOnly value={token.data.token} rows={4} className="mt-2 w-full rounded-xl border border-slate-300 bg-slate-50 p-2 font-mono text-xs dark:border-slate-700 dark:bg-slate-950" aria-label="Ключ API" />
          <p className="text-xs text-slate-500">Действует {token.data.expires_days} дней. Сохраните его — повторно ключ не показывается.</p>
        </>
      ) : (
        <button type="button" onClick={() => token.mutate()} className="mt-2 min-h-11 rounded-xl border border-slate-300 px-4 dark:border-slate-700">
          Выпустить ключ
        </button>
      )}
    </details>
  )
}

export default function Dashboard() {
  const [filter, setFilter] = useState<Filter>('all')
  const me = useQuery({ queryKey: ['partner-me'], queryFn: () => api<PartnerDashboard>('/partner/me') })
  const opps = useQuery({ queryKey: ['partner-opps'], queryFn: () => api<PartnerOpportunity[]>('/partner/opportunities') })

  if (me.isLoading || opps.isLoading) return <Loader2 className="mx-auto size-6 animate-spin text-brand-700" aria-label="Загрузка" />
  if (me.isError || opps.isError || !me.data || !opps.data) return <p role="alert">Не удалось загрузить кабинет партнёра.</p>

  const c = me.data.counts
  const tiles = [
    { label: 'Опубликовано', value: c.published },
    { label: 'На модерации', value: c.pending },
    { label: 'Подтвердить', value: c.expiring + c.stale, warn: c.expiring + c.stale > 0 },
    { label: 'В маршрутах школьников', value: c.in_routes },
  ]
  const shown = opps.data.filter((o) =>
    filter === 'all'
      ? o.status !== 'archived'
      : filter === 'attention'
        ? needsAttention(o)
        : filter === 'pending'
          ? o.status === 'pending'
          : o.status === 'archived',
  )

  return (
    <div className="space-y-5">
      <header>
        <p className="text-xs text-slate-500">Кабинет партнёра</p>
        <h1 className="text-xl font-bold">{me.data.organization.short_name}</h1>
        <p className="text-sm text-slate-500">{me.data.organization.name}</p>
      </header>

      <section className="grid grid-cols-2 gap-3">
        {tiles.map((t) => (
          <div
            key={t.label}
            className={clsx(
              'rounded-2xl border p-4',
              t.warn ? 'border-amber-300 bg-amber-50 dark:border-amber-800 dark:bg-amber-950' : 'border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900',
            )}
          >
            <p className="text-2xl font-bold tabular-nums">{t.value}</p>
            <p className="text-xs text-slate-500">{t.label}</p>
          </div>
        ))}
      </section>

      <div className="grid grid-cols-2 gap-2">
        <Link to="/app/opportunities/new" className="flex min-h-12 items-center justify-center gap-2 rounded-xl bg-brand-700 font-medium text-white">
          <Plus className="size-5" aria-hidden /> Новое событие
        </Link>
        <Link to="/app/import" className="flex min-h-12 items-center justify-center gap-2 rounded-xl border border-slate-300 font-medium dark:border-slate-700">
          <FileUp className="size-5" aria-hidden /> Импорт CSV
        </Link>
      </div>

      <div className="-mx-4 flex gap-2 overflow-x-auto px-4">
        {(
          [
            ['all', 'Все'],
            ['attention', 'Требуют действий'],
            ['pending', 'На модерации'],
            ['archived', 'Архив'],
          ] as const
        ).map(([key, label]) => (
          <button
            key={key}
            type="button"
            aria-pressed={filter === key}
            onClick={() => setFilter(key)}
            className={clsx(
              'min-h-11 shrink-0 rounded-full border px-4 text-sm',
              filter === key ? 'border-brand-700 bg-brand-700 text-white' : 'border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-900',
            )}
          >
            {label}
          </button>
        ))}
      </div>

      <ul className="space-y-3">
        {shown.map((o) => (
          <OpportunityCard key={o.id} o={o} />
        ))}
        {!shown.length && <li className="py-6 text-center text-sm text-slate-500">Здесь пусто</li>}
      </ul>

      <ApiKey />
    </div>
  )
}
