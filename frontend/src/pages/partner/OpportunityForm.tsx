import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { clsx } from 'clsx'
import { AlertTriangle, ArrowLeft, Loader2, Sparkles, X } from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'

import { api, ApiError } from '../../lib/api'
import type { MunicipalityRef, PartnerOpportunity, ProfessionBrief, Suggestion } from '../../lib/types'
import { FORMAT_LABEL } from '../../lib/types'

interface FormState {
  title: string
  description: string
  format: string
  grade_min: number
  grade_max: number
  municipality_id: string
  online: boolean
  starts_on: string
  ends_on: string
  schedule: string
  seats: string
  profession_ids: string[]
  skill_ids: string[]
}

const EMPTY: FormState = {
  title: '',
  description: '',
  format: 'trial',
  grade_min: 8,
  grade_max: 11,
  municipality_id: 'ekb',
  online: false,
  starts_on: '',
  ends_on: '',
  schedule: '',
  seats: '',
  profession_ids: [],
  skill_ids: [],
}

const field = 'w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-base dark:border-slate-700 dark:bg-slate-900'

function fromOpportunity(o: PartnerOpportunity): FormState {
  return {
    title: o.title,
    description: o.description,
    format: o.format,
    grade_min: o.grade_min,
    grade_max: o.grade_max,
    municipality_id: o.municipality.id,
    online: o.online,
    starts_on: o.starts_on ?? '',
    ends_on: o.ends_on ?? '',
    schedule: o.schedule ?? '',
    seats: o.seats ? String(o.seats) : '',
    profession_ids: o.professions.map((p) => p.id),
    skill_ids: o.skills.map((s) => s.id),
  }
}

function Form({ initial, id }: { initial: FormState; id?: string }) {
  const navigate = useNavigate()
  const qc = useQueryClient()
  const [form, setForm] = useState<FormState>(initial)
  const set = <K extends keyof FormState>(key: K, value: FormState[K]) => setForm((f) => ({ ...f, [key]: value }))

  const professions = useQuery({ queryKey: ['professions'], queryFn: () => api<ProfessionBrief[]>('/graph/professions'), staleTime: Infinity })
  const municipalities = useQuery({ queryKey: ['municipalities'], queryFn: () => api<MunicipalityRef[]>('/graph/municipalities'), staleTime: Infinity })
  const names = new Map(professions.data?.map((p) => [p.id, p.name]))

  const suggest = useMutation({
    mutationFn: () =>
      api<Suggestion>('/partner/suggest', {
        method: 'POST',
        body: JSON.stringify({ title: form.title, description: form.description, exclude_id: id ?? null }),
      }),
    onSuccess: (s) => {
      // Навыки подставляем сразу, профессии партнёр выбирает сам из подсказки
      if (!form.skill_ids.length) set('skill_ids', s.skills.slice(0, 3).map((x) => x.id))
    },
  })

  const save = useMutation({
    mutationFn: () =>
      api<PartnerOpportunity>(id ? `/partner/opportunities/${id}` : '/partner/opportunities', {
        method: id ? 'PUT' : 'POST',
        body: JSON.stringify({
          ...form,
          starts_on: form.starts_on || null,
          ends_on: form.ends_on || null,
          schedule: form.schedule || null,
          seats: form.seats ? Number(form.seats) : null,
        }),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['partner-opps'] })
      qc.invalidateQueries({ queryKey: ['partner-me'] })
      navigate('/app')
    },
  })

  const toggleProfession = (pid: string) =>
    set('profession_ids', form.profession_ids.includes(pid) ? form.profession_ids.filter((x) => x !== pid) : [...form.profession_ids, pid])

  const canSuggest = form.title.trim().length >= 3 && form.description.trim().length >= 20
  const ready = form.title.trim().length >= 5 && form.description.trim().length >= 20 && form.profession_ids.length > 0

  return (
    <form
      className="space-y-4"
      onSubmit={(e) => {
        e.preventDefault()
        if (ready) save.mutate()
      }}
    >
      <label className="block">
        <span className="mb-1 block text-sm font-medium">Название</span>
        <input value={form.title} onChange={(e) => set('title', e.target.value)} maxLength={255} className={field} placeholder="Профпроба «Соберу робота сам»" />
      </label>
      <label className="block">
        <span className="mb-1 block text-sm font-medium">Описание для школьника</span>
        <textarea value={form.description} onChange={(e) => set('description', e.target.value)} rows={4} maxLength={2000} className={field} placeholder="Что будет происходить и чему научится участник" />
      </label>

      <div className="grid grid-cols-2 gap-3">
        <label className="block">
          <span className="mb-1 block text-sm font-medium">Формат</span>
          <select value={form.format} onChange={(e) => set('format', e.target.value)} className={clsx(field, 'min-h-11')}>
            {Object.entries(FORMAT_LABEL).map(([k, v]) => (
              <option key={k} value={k}>
                {v}
              </option>
            ))}
          </select>
        </label>
        <div>
          <span className="mb-1 block text-sm font-medium">Классы</span>
          <div className="flex items-center gap-1">
            <input type="number" min={1} max={11} value={form.grade_min} onChange={(e) => set('grade_min', Number(e.target.value))} className={field} aria-label="С класса" />
            –
            <input type="number" min={1} max={11} value={form.grade_max} onChange={(e) => set('grade_max', Number(e.target.value))} className={field} aria-label="По класс" />
          </div>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3">
        <label className="block">
          <span className="mb-1 block text-sm font-medium">Где</span>
          <select value={form.municipality_id} onChange={(e) => set('municipality_id', e.target.value)} className={clsx(field, 'min-h-11')}>
            {municipalities.data?.map((m) => (
              <option key={m.id} value={m.id}>
                {m.name}
              </option>
            ))}
          </select>
        </label>
        <label className="flex min-h-11 items-end gap-2 pb-2 text-sm">
          <input type="checkbox" checked={form.online} onChange={(e) => set('online', e.target.checked)} className="size-5 accent-brand-600" />
          Онлайн
        </label>
      </div>

      <div className="grid grid-cols-2 gap-3">
        <label className="block">
          <span className="mb-1 block text-sm font-medium">Начало</span>
          <input type="date" value={form.starts_on} onChange={(e) => set('starts_on', e.target.value)} className={clsx(field, 'min-h-11')} />
        </label>
        <label className="block">
          <span className="mb-1 block text-sm font-medium">Окончание</span>
          <input type="date" value={form.ends_on} onChange={(e) => set('ends_on', e.target.value)} className={clsx(field, 'min-h-11')} />
        </label>
        <label className="block">
          <span className="mb-1 block text-sm font-medium">Расписание</span>
          <input value={form.schedule} onChange={(e) => set('schedule', e.target.value)} className={field} placeholder="по субботам" />
        </label>
        <label className="block">
          <span className="mb-1 block text-sm font-medium">Мест</span>
          <input type="number" min={1} value={form.seats} onChange={(e) => set('seats', e.target.value)} className={field} />
        </label>
      </div>

      <section className="space-y-2 rounded-2xl bg-brand-50 p-4 dark:bg-brand-900/30">
        <div className="flex items-center justify-between gap-2">
          <h2 className="font-semibold">Профессии</h2>
          <button
            type="button"
            disabled={!canSuggest || suggest.isPending}
            onClick={() => suggest.mutate()}
            className="flex min-h-11 items-center gap-1.5 rounded-xl bg-white px-3 text-sm font-medium text-brand-700 disabled:opacity-40 dark:bg-slate-900"
          >
            {suggest.isPending ? <Loader2 className="size-4 animate-spin" aria-hidden /> : <Sparkles className="size-4" aria-hidden />}
            Подобрать ИИ
          </button>
        </div>
        {!canSuggest && <p className="text-xs text-slate-500">Заполните название и описание — ИИ предложит профессии и навыки из графа.</p>}

        {suggest.data && (
          <div className="space-y-2">
            {suggest.data.duplicates.length > 0 && (
              <p className="flex gap-2 rounded-xl bg-amber-100 p-3 text-xs text-amber-900 dark:bg-amber-950 dark:text-amber-200">
                <AlertTriangle className="size-4 shrink-0" aria-hidden />
                Похоже на уже опубликованное: {suggest.data.duplicates.map((d) => `«${d.title}» (${d.organization})`).join(', ')}
              </p>
            )}
            <p className="text-xs text-slate-500">Подсказка ИИ — нажмите, чтобы добавить:</p>
            <div className="flex flex-wrap gap-1.5">
              {suggest.data.professions.map((p) => (
                <button
                  key={p.id}
                  type="button"
                  onClick={() => toggleProfession(p.id)}
                  className={clsx(
                    'min-h-9 rounded-full border px-3 text-sm',
                    form.profession_ids.includes(p.id) ? 'border-brand-700 bg-brand-700 text-white' : 'border-brand-500 bg-white dark:bg-slate-900',
                  )}
                >
                  {p.name} <span className="opacity-60">{Math.round(p.similarity * 100)}%</span>
                </button>
              ))}
              {!suggest.data.professions.length && <span className="text-xs text-slate-500">Уверенных совпадений нет — выберите вручную.</span>}
            </div>
          </div>
        )}

        <div className="flex flex-wrap gap-1.5">
          {form.profession_ids.map((pid) => (
            <span key={pid} className="flex items-center gap-1 rounded-full bg-brand-700 py-1 pl-3 pr-1 text-sm text-white">
              {names.get(pid) ?? pid}
              <button type="button" onClick={() => toggleProfession(pid)} aria-label={`Убрать ${names.get(pid)}`} className="flex size-7 items-center justify-center rounded-full">
                <X className="size-3.5" aria-hidden />
              </button>
            </span>
          ))}
        </div>
        <select value="" onChange={(e) => e.target.value && toggleProfession(e.target.value)} className={clsx(field, 'min-h-11')} aria-label="Добавить профессию">
          <option value="">Добавить профессию вручную…</option>
          {professions.data
            ?.filter((p) => !form.profession_ids.includes(p.id))
            .map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
        </select>
      </section>

      {save.isError && (
        <p role="alert" className="text-sm text-red-600">
          {save.error instanceof ApiError ? save.error.message : 'Не удалось сохранить'}
        </p>
      )}
      <p className="text-xs text-slate-500">После сохранения событие проверит модератор. Обычно это занимает один рабочий день.</p>
      <button type="submit" disabled={!ready || save.isPending} className="flex min-h-12 w-full items-center justify-center gap-2 rounded-xl bg-brand-700 font-semibold text-white disabled:opacity-40">
        {save.isPending && <Loader2 className="size-5 animate-spin" aria-hidden />}
        {id ? 'Сохранить и отправить на модерацию' : 'Отправить на модерацию'}
      </button>
    </form>
  )
}

export default function OpportunityForm() {
  const { id } = useParams()
  const opps = useQuery({
    queryKey: ['partner-opps'],
    queryFn: () => api<PartnerOpportunity[]>('/partner/opportunities'),
    enabled: Boolean(id),
  })
  const current = id ? opps.data?.find((o) => o.id === id) : undefined

  return (
    <div className="space-y-4">
      <Link to="/app" className="inline-flex min-h-11 items-center gap-1 text-sm font-medium text-brand-700 dark:text-brand-500">
        <ArrowLeft className="size-4" aria-hidden /> К событиям
      </Link>
      <h1 className="text-xl font-bold">{id ? 'Изменить событие' : 'Новое событие'}</h1>
      {id && opps.isLoading ? (
        <Loader2 className="mx-auto size-6 animate-spin text-brand-700" />
      ) : id && !current ? (
        <p role="alert">Событие не найдено.</p>
      ) : (
        <Form key={id ?? 'new'} id={id} initial={current ? fromOpportunity(current) : EMPTY} />
      )}
    </div>
  )
}
