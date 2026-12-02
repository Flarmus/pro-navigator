import { useMutation } from '@tanstack/react-query'
import { clsx } from 'clsx'
import { Bot, Briefcase, GraduationCap, Loader2, SendHorizontal, Sparkles } from 'lucide-react'
import { Fragment, useEffect, useRef, useState } from 'react'

import { api, ApiError } from '../../lib/api'
import type { AssistantAnswer, AssistantSource } from '../../lib/types'

const SUGGESTIONS = [
  'Где попробовать себя в робототехнике?',
  'Сколько зарабатывает медсестра и где на неё учиться?',
  'Хочу работать с животными',
  'Что делает специалист по кибербезопасности?',
]

const SOURCE_ICON = { profession: Briefcase, program: GraduationCap, opportunity: Sparkles }

interface Turn {
  question: string
  answer?: AssistantAnswer
  error?: string
}

/** Подсвечивает ссылки [n] в ответе как сноски на источники. */
function AnswerText({ text }: { text: string }) {
  const parts = text.split(/(\[\d+\])/)
  return (
    <p className="whitespace-pre-line">
      {parts.map((part, i) =>
        /^\[\d+\]$/.test(part) ? (
          <sup key={i} className="mx-0.5 rounded bg-brand-100 px-1 text-[10px] font-semibold text-brand-900">
            {part.slice(1, -1)}
          </sup>
        ) : (
          <Fragment key={i}>{part}</Fragment>
        ),
      )}
    </p>
  )
}

function Sources({ sources }: { sources: AssistantSource[] }) {
  const cited = sources.filter((s) => s.cited)
  if (!cited.length) return null
  return (
    <details className="mt-3 text-xs">
      <summary className="cursor-pointer font-medium text-slate-500">Источники из графа ({cited.length})</summary>
      <ul className="mt-2 space-y-1.5">
        {cited.map((s) => {
          const Icon = SOURCE_ICON[s.kind]
          return (
            <li key={s.n} className="flex gap-2">
              <span className="w-4 shrink-0 text-right font-semibold text-brand-700">{s.n}</span>
              <Icon className="mt-0.5 size-3.5 shrink-0 text-slate-400" aria-hidden />
              <span>
                <span className="font-medium">{s.title}</span>
                <span className="block text-slate-500">{s.subtitle}</span>
              </span>
            </li>
          )
        })}
      </ul>
    </details>
  )
}

export default function Assistant() {
  const [turns, setTurns] = useState<Turn[]>([])
  const [question, setQuestion] = useState('')
  const bottom = useRef<HTMLDivElement>(null)

  const ask = useMutation({
    mutationFn: (q: string) => api<AssistantAnswer>('/assistant/ask', { method: 'POST', body: JSON.stringify({ question: q }) }),
    onMutate: (q) => setTurns((t) => [...t, { question: q }]),
    onSuccess: (answer) => setTurns((t) => t.map((turn, i) => (i === t.length - 1 ? { ...turn, answer } : turn))),
    onError: (e) =>
      setTurns((t) =>
        t.map((turn, i) =>
          i === t.length - 1 ? { ...turn, error: e instanceof ApiError ? e.message : 'Не удалось получить ответ' } : turn,
        ),
      ),
  })

  useEffect(() => {
    // В новых браузерах scrollIntoView возвращает Promise — не отдаём его React как cleanup.
    bottom.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [turns])

  function send(q: string) {
    const text = q.trim()
    if (text.length < 3 || ask.isPending) return
    setQuestion('')
    ask.mutate(text)
  }

  return (
    <div className="flex min-h-[calc(100dvh-12rem)] flex-col">
      <header className="mb-4">
        <h1 className="text-xl font-bold">Спроси про профессию</h1>
        <p className="mt-1 text-sm text-slate-500">
          Ассистент отвечает только по данным графа возможностей области и показывает источники.
        </p>
      </header>

      <div className="flex-1 space-y-4">
        {turns.length === 0 && (
          <div className="space-y-2">
            <p className="text-sm font-medium">Например:</p>
            {SUGGESTIONS.map((s) => (
              <button
                key={s}
                type="button"
                onClick={() => send(s)}
                className="block min-h-11 w-full rounded-xl border border-slate-200 bg-white px-4 text-left text-sm dark:border-slate-800 dark:bg-slate-900"
              >
                {s}
              </button>
            ))}
          </div>
        )}

        {turns.map((turn, i) => (
          <div key={i} className="space-y-2">
            <p className="ml-auto w-fit max-w-[85%] rounded-2xl rounded-br-md bg-brand-700 px-4 py-2 text-sm text-white">
              {turn.question}
            </p>
            <div
              className={clsx(
                'max-w-[92%] rounded-2xl rounded-bl-md border bg-white px-4 py-3 text-sm dark:bg-slate-900',
                turn.error ? 'border-red-200 text-red-700' : 'border-slate-200 dark:border-slate-800',
              )}
              aria-live="polite"
            >
              {turn.answer ? (
                <>
                  <AnswerText text={turn.answer.answer} />
                  <Sources sources={turn.answer.sources} />
                  <p className="mt-2 flex items-center gap-1 text-[11px] text-slate-400">
                    <Bot className="size-3" aria-hidden />
                    {turn.answer.origin === 'template'
                      ? 'Ответ собран из графа без языковой модели'
                      : `Сформулировала модель ${turn.answer.origin}`}
                  </p>
                </>
              ) : turn.error ? (
                turn.error
              ) : (
                <span className="flex items-center gap-2 text-slate-500">
                  <Loader2 className="size-4 animate-spin" aria-hidden /> Ищу в графе возможностей…
                </span>
              )}
            </div>
          </div>
        ))}
        <div ref={bottom} />
      </div>

      <form
        className="sticky bottom-20 mt-4 flex gap-2 rounded-2xl bg-slate-50 py-2 dark:bg-slate-950"
        onSubmit={(e) => {
          e.preventDefault()
          send(question)
        }}
      >
        <label className="sr-only" htmlFor="question">
          Вопрос
        </label>
        <input
          id="question"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          maxLength={500}
          placeholder="Задай вопрос о профессии"
          className="min-h-12 flex-1 rounded-xl border border-slate-300 bg-white px-4 text-base dark:border-slate-700 dark:bg-slate-900"
        />
        <button
          type="submit"
          disabled={question.trim().length < 3 || ask.isPending}
          aria-label="Отправить"
          className="flex size-12 items-center justify-center rounded-xl bg-brand-700 text-white disabled:opacity-40"
        >
          <SendHorizontal className="size-5" aria-hidden />
        </button>
      </form>
    </div>
  )
}
