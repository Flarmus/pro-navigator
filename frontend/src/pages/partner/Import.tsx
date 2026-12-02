import { useMutation, useQueryClient } from '@tanstack/react-query'
import { clsx } from 'clsx'
import { ArrowLeft, CheckCircle2, Copy, Download, FileUp, Loader2, Sparkles, XCircle } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'

import { api, ApiError } from '../../lib/api'
import type { ImportRow } from '../../lib/types'

const TEMPLATE = `title;description;format;grade_min;grade_max;municipality;online;starts_on;ends_on;schedule;seats;professions
Профпроба «Собери дрон»;Собираем квадрокоптер и учимся им управлять на полигоне;профпроба;7;11;Екатеринбург;нет;2027-02-14;;;12;
Лекция «Как работает нейросеть»;Простыми словами о машинном обучении и профессии аналитика данных;лекция;8;11;Екатеринбург;да;2027-02-20;;;;Аналитик данных и специалист по машинному обучению
`

const STATUS_ICON = {
  ok: { icon: CheckCircle2, tone: 'text-emerald-600', label: 'Готово к загрузке' },
  duplicate: { icon: Copy, tone: 'text-amber-500', label: 'Дубль' },
  error: { icon: XCircle, tone: 'text-red-600', label: 'Ошибка' },
}

export default function Import() {
  const qc = useQueryClient()
  const [text, setText] = useState('')
  const run = useMutation({
    mutationFn: (dryRun: boolean) =>
      api<ImportRow[]>('/partner/import', { method: 'POST', body: JSON.stringify({ csv: text, dry_run: dryRun }) }),
    onSuccess: (_, dryRun) => {
      if (!dryRun) {
        qc.invalidateQueries({ queryKey: ['partner-opps'] })
        qc.invalidateQueries({ queryKey: ['partner-me'] })
      }
    },
  })
  const rows = run.data
  const committed = rows?.some((r) => r.opportunity_id)
  const okCount = rows?.filter((r) => r.status === 'ok').length ?? 0

  return (
    <div className="space-y-4">
      <Link to="/app" className="inline-flex min-h-11 items-center gap-1 text-sm font-medium text-brand-700 dark:text-brand-500">
        <ArrowLeft className="size-4" aria-hidden /> К событиям
      </Link>
      <header>
        <h1 className="text-xl font-bold">Импорт из таблицы</h1>
        <p className="mt-1 text-sm text-slate-500">
          Выгрузите события из Excel в CSV. Профессии можно не заполнять — ИИ привяжет события к графу сам. Дубли и
          ошибки покажем до загрузки.
        </p>
      </header>

      <div className="flex flex-wrap gap-2">
        <label className="flex min-h-11 cursor-pointer items-center gap-2 rounded-xl border border-slate-300 px-4 text-sm font-medium dark:border-slate-700">
          <FileUp className="size-4" aria-hidden /> Выбрать файл
          <input
            type="file"
            accept=".csv,text/csv,.txt"
            className="sr-only"
            onChange={async (e) => {
              const file = e.target.files?.[0]
              if (file) {
                setText(await file.text())
                run.reset()
              }
            }}
          />
        </label>
        <a
          href={`data:text/csv;charset=utf-8,${encodeURIComponent(TEMPLATE)}`}
          download="shablon-sobytiy.csv"
          className="flex min-h-11 items-center gap-2 rounded-xl px-3 text-sm text-brand-700 dark:text-brand-500"
        >
          <Download className="size-4" aria-hidden /> Шаблон
        </a>
      </div>

      <textarea
        value={text}
        onChange={(e) => {
          setText(e.target.value)
          run.reset()
        }}
        rows={7}
        placeholder="…или вставьте содержимое CSV сюда"
        className="w-full rounded-xl border border-slate-300 bg-white p-3 font-mono text-xs dark:border-slate-700 dark:bg-slate-900"
        aria-label="Содержимое CSV"
      />

      {run.isError && (
        <p role="alert" className="text-sm text-red-600">
          {run.error instanceof ApiError ? run.error.message : 'Не удалось разобрать таблицу'}
        </p>
      )}

      {!rows && (
        <button
          type="button"
          disabled={text.trim().length < 10 || run.isPending}
          onClick={() => run.mutate(true)}
          className="flex min-h-12 w-full items-center justify-center gap-2 rounded-xl bg-brand-700 font-semibold text-white disabled:opacity-40"
        >
          {run.isPending ? <Loader2 className="size-5 animate-spin" aria-hidden /> : <Sparkles className="size-5" aria-hidden />}
          Проверить таблицу
        </button>
      )}

      {rows && (
        <section className="space-y-2" aria-label="Результат проверки">
          <ul className="space-y-2">
            {rows.map((r) => {
              const s = STATUS_ICON[r.status]
              return (
                <li key={r.line} className="flex gap-3 rounded-xl border border-slate-200 bg-white p-3 text-sm dark:border-slate-800 dark:bg-slate-900">
                  <s.icon className={clsx('mt-0.5 size-5 shrink-0', s.tone)} aria-label={s.label} />
                  <div className="min-w-0">
                    <p className="font-medium">
                      <span className="text-slate-400">стр. {r.line} · </span>
                      {r.title || 'без названия'}
                    </p>
                    {r.message && <p className="text-xs text-slate-500">{r.message}</p>}
                    {r.professions.length > 0 && (
                      <p className="text-xs text-slate-500">
                        {r.auto_linked && <Sparkles className="mr-1 inline size-3 text-brand-600" aria-label="подобрано ИИ" />}
                        {r.professions.join(', ')}
                      </p>
                    )}
                  </div>
                </li>
              )
            })}
          </ul>
          {committed ? (
            <p className="rounded-xl bg-emerald-50 p-3 text-sm text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200">
              Загружено событий: {rows.filter((r) => r.opportunity_id).length}. Они появятся в маршрутах после модерации.
            </p>
          ) : (
            <button
              type="button"
              disabled={!okCount || run.isPending}
              onClick={() => run.mutate(false)}
              className="flex min-h-12 w-full items-center justify-center gap-2 rounded-xl bg-brand-700 font-semibold text-white disabled:opacity-40"
            >
              {run.isPending && <Loader2 className="size-5 animate-spin" aria-hidden />}
              Загрузить {okCount} из {rows.length}
            </button>
          )}
        </section>
      )}
    </div>
  )
}
