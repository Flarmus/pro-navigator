import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { clsx } from 'clsx'
import { FileUp, Loader2, ListChecks, SlidersHorizontal, Sparkles } from 'lucide-react'
import { useState } from 'react'

import { api, ApiError } from '../../lib/api'
import { parseImport } from '../../lib/importDiagnostic'
import type { Diagnostic, DiagnosticInput, Question, Subject } from '../../lib/types'
import { KLIMOV_LABEL, RIASEC_LABEL } from '../../lib/types'

type Mode = 'questionnaire' | 'manual' | 'import'

const MODES: { id: Mode; label: string; icon: typeof ListChecks }[] = [
  { id: 'questionnaire', label: 'Пройти тест', icon: ListChecks },
  { id: 'manual', label: 'Ввести баллы', icon: SlidersHorizontal },
  { id: 'import', label: 'Загрузить файл', icon: FileUp },
]

const ANSWERS = [
  { value: 0, label: 'Не про меня' },
  { value: 1, label: 'Иногда' },
  { value: 2, label: 'Точно про меня' },
]

function Scales({ labels, values, onChange }: { labels: string[]; values: number[]; onChange: (v: number[]) => void }) {
  return (
    <div className="space-y-3">
      {labels.map((label, i) => (
        <label key={label} className="block">
          <span className="mb-1 flex justify-between text-sm">
            {label}
            <span className="tabular-nums text-slate-500">{Math.round(values[i] * 100)}</span>
          </span>
          <input
            type="range"
            min={0}
            max={100}
            value={Math.round(values[i] * 100)}
            onChange={(e) => onChange(values.map((v, j) => (j === i ? Number(e.target.value) / 100 : v)))}
            className="h-11 w-full accent-brand-600"
          />
        </label>
      ))}
    </div>
  )
}

export default function DiagnosticForm({ onDone }: { onDone?: () => void }) {
  const queryClient = useQueryClient()
  const [mode, setMode] = useState<Mode>('questionnaire')
  const [answers, setAnswers] = useState<Record<string, number>>({})
  const [riasec, setRiasec] = useState<number[]>(Array(6).fill(0.5))
  const [klimov, setKlimov] = useState<number[]>(Array(5).fill(0.5))
  const [imported, setImported] = useState<Pick<DiagnosticInput, 'riasec' | 'klimov'> | null>(null)
  const [importError, setImportError] = useState<string | null>(null)
  const [subjects, setSubjects] = useState<string[]>([])
  const [text, setText] = useState('')

  const questions = useQuery({
    queryKey: ['questionnaire'],
    queryFn: () => api<Question[]>('/diagnostics/questionnaire'),
    staleTime: Infinity,
  })
  const subjectList = useQuery({
    queryKey: ['subjects'],
    queryFn: () => api<Subject[]>('/diagnostics/subjects'),
    staleTime: Infinity,
  })

  const submit = useMutation({
    mutationFn: (body: DiagnosticInput) => api<Diagnostic>('/diagnostics', { method: 'POST', body: JSON.stringify(body) }),
    onSuccess: (data) => {
      queryClient.setQueryData(['diagnostic'], data)
      queryClient.invalidateQueries({ queryKey: ['routes'] })
      onDone?.()
      window.scrollTo({ top: 0 })
    },
  })

  const answered = Object.keys(answers).length
  const total = questions.data?.length ?? 0
  const base: Pick<DiagnosticInput, 'strong_subjects' | 'interests_text'> = {
    strong_subjects: subjects,
    interests_text: text.trim() || undefined,
  }
  const body: DiagnosticInput | null =
    mode === 'questionnaire'
      ? answered === total && total > 0
        ? { source: 'questionnaire', answers, ...base }
        : null
      : mode === 'manual'
        ? { source: 'manual', riasec, klimov, ...base }
        : imported
          ? { source: 'import', ...imported, ...base }
          : null

  async function onFile(file: File) {
    setImportError(null)
    try {
      const parsed = parseImport(await file.text())
      if (!parsed.riasec && !parsed.klimov) throw new Error('В файле не найдены шкалы RIASEC или Климова')
      setImported(parsed)
    } catch (e) {
      setImported(null)
      setImportError(e instanceof Error ? e.message : 'Не удалось прочитать файл')
    }
  }

  return (
    <form
      className="space-y-6"
      onSubmit={(e) => {
        e.preventDefault()
        if (body) submit.mutate(body)
      }}
    >
      <header>
        <h1 className="text-xl font-bold">Результаты диагностики</h1>
        <p className="mt-1 text-sm text-slate-500">
          Пройди короткий тест или перенеси результаты методики, которую проходил(а) в школе. На их основе
          предложим 3–5 профессий для проверки на практике.
        </p>
      </header>

      <div role="tablist" aria-label="Способ ввода" className="grid grid-cols-3 gap-2">
        {MODES.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            type="button"
            role="tab"
            aria-selected={mode === id}
            onClick={() => setMode(id)}
            className={clsx(
              'flex min-h-16 flex-col items-center justify-center gap-1 rounded-xl border px-2 text-xs font-medium',
              mode === id
                ? 'border-brand-600 bg-brand-50 text-brand-900 dark:bg-brand-900/30 dark:text-brand-100'
                : 'border-slate-200 bg-white text-slate-600 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300',
            )}
          >
            <Icon className="size-5" aria-hidden />
            {label}
          </button>
        ))}
      </div>

      {mode === 'questionnaire' && (
        <section aria-label="Тест интересов" className="space-y-3">
          <div className="sticky top-16 z-[5] -mx-4 bg-slate-50/95 px-4 py-2 backdrop-blur dark:bg-slate-950/95">
            <div className="mb-1 flex justify-between text-xs text-slate-500">
              <span>Ответов</span>
              <span className="tabular-nums">
                {answered} из {total}
              </span>
            </div>
            <div className="h-1.5 rounded-full bg-slate-200 dark:bg-slate-800">
              <div
                className="h-1.5 rounded-full bg-brand-600 transition-all"
                style={{ width: total ? `${(answered / total) * 100}%` : 0 }}
              />
            </div>
          </div>
          {questions.isLoading && <Loader2 className="mx-auto size-6 animate-spin text-brand-700" />}
          <ol className="space-y-3">
            {questions.data?.map((q, i) => (
              <li key={q.id} className="rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
                <fieldset>
                  <legend className="mb-3 text-sm font-medium">
                    <span className="text-slate-400">{i + 1}. </span>
                    {q.text}
                  </legend>
                  <div className="grid grid-cols-3 gap-2">
                    {ANSWERS.map((a) => (
                      <label
                        key={a.value}
                        className={clsx(
                          'flex min-h-11 cursor-pointer items-center justify-center rounded-lg border px-1 text-center text-xs',
                          answers[q.id] === a.value
                            ? 'border-brand-600 bg-brand-600 text-white'
                            : 'border-slate-200 dark:border-slate-700',
                        )}
                      >
                        <input
                          type="radio"
                          name={q.id}
                          value={a.value}
                          checked={answers[q.id] === a.value}
                          onChange={() => setAnswers((prev) => ({ ...prev, [q.id]: a.value }))}
                          className="sr-only"
                        />
                        {a.label}
                      </label>
                    ))}
                  </div>
                </fieldset>
              </li>
            ))}
          </ol>
        </section>
      )}

      {mode === 'manual' && (
        <section className="space-y-5">
          <p className="text-sm text-slate-500">
            Перенеси баллы из бланка методики: 0 — шкала не выражена, 100 — выражена максимально.
          </p>
          <div className="rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
            <h2 className="mb-3 font-semibold">Типы интересов по Холланду (RIASEC)</h2>
            <Scales labels={RIASEC_LABEL} values={riasec} onChange={setRiasec} />
          </div>
          <div className="rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
            <h2 className="mb-3 font-semibold">Типы профессий по Климову (ДДО)</h2>
            <Scales labels={KLIMOV_LABEL} values={klimov} onChange={setKlimov} />
          </div>
        </section>
      )}

      {mode === 'import' && (
        <section className="space-y-3 rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
          <p className="text-sm text-slate-500">
            Файл JSON вида <code className="text-xs">{'{"riasec": [6 чисел], "klimov": [5 чисел]}'}</code> или CSV со
            строками <code className="text-xs">R;12</code> … <code className="text-xs">C;7</code>,{' '}
            <code className="text-xs">П;4</code> … <code className="text-xs">Х;6</code>. Баллы любой шкалы нормализуются
            автоматически.
          </p>
          <label className="flex min-h-11 cursor-pointer items-center justify-center gap-2 rounded-xl border border-dashed border-slate-300 p-4 text-sm font-medium dark:border-slate-700">
            <FileUp className="size-5" aria-hidden />
            Выбрать файл
            <input
              type="file"
              accept=".json,.csv,.txt,application/json,text/csv"
              className="sr-only"
              onChange={(e) => e.target.files?.[0] && onFile(e.target.files[0])}
            />
          </label>
          {importError && (
            <p role="alert" className="text-sm text-red-600">
              {importError}
            </p>
          )}
          {imported && (
            <p className="text-sm text-emerald-700 dark:text-emerald-400">
              Найдено: {[imported.riasec && 'RIASEC', imported.klimov && 'Климов'].filter(Boolean).join(' и ')}
            </p>
          )}
        </section>
      )}

      <section className="space-y-2">
        <h2 className="font-semibold">Сильные предметы</h2>
        <div className="flex flex-wrap gap-2">
          {subjectList.data?.map((s) => {
            const on = subjects.includes(s.id)
            return (
              <button
                key={s.id}
                type="button"
                aria-pressed={on}
                onClick={() => setSubjects((prev) => (on ? prev.filter((x) => x !== s.id) : [...prev, s.id]))}
                className={clsx(
                  'min-h-11 rounded-full border px-4 text-sm',
                  on
                    ? 'border-brand-600 bg-brand-600 text-white'
                    : 'border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-900',
                )}
              >
                {s.name}
              </button>
            )
          })}
        </div>
      </section>

      <label className="block space-y-2">
        <span className="font-semibold">Расскажи о себе своими словами</span>
        <span className="block text-sm text-slate-500">
          Что нравится, чем занимаешься после школы, что точно не хочется делать. Текст разберёт ИИ.
        </span>
        <textarea
          value={text}
          onChange={(e) => setText(e.target.value)}
          maxLength={2000}
          rows={4}
          placeholder="Например: собираю роботов в кружке, люблю физику, но не люблю писать сочинения"
          className="w-full rounded-xl border border-slate-300 bg-white p-3 text-base dark:border-slate-700 dark:bg-slate-900"
        />
      </label>

      {submit.isError && (
        <p role="alert" className="text-sm text-red-600">
          {submit.error instanceof ApiError ? submit.error.message : 'Не удалось отправить результаты'}
        </p>
      )}

      <button
        type="submit"
        disabled={!body || submit.isPending}
        className="flex min-h-12 w-full items-center justify-center gap-2 rounded-xl bg-brand-700 font-semibold text-white disabled:opacity-40"
      >
        {submit.isPending ? <Loader2 className="size-5 animate-spin" aria-hidden /> : <Sparkles className="size-5" aria-hidden />}
        {submit.isPending ? 'Подбираем профессии…' : 'Сформировать гипотезы'}
      </button>
      {mode === 'questionnaire' && !body && total > 0 && (
        <p className="-mt-4 text-center text-xs text-slate-500">Ответь на все утверждения теста</p>
      )}
    </form>
  )
}
