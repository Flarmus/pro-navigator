/** Мини-макеты интерфейса и демо-блоки для лендинга (только визуал, без данных). */
import { clsx } from 'clsx'
import { ArrowRight, Check, Star } from 'lucide-react'
import type { ReactNode } from 'react'

import { Mark } from '../ui'

/* ───────────────────────── мини-макеты интерфейса ───────────────────────── */

/** Бумажная рамка с «окном» приложения, как скриншот продукта. */
function Frame({ side, children }: { side: ReactNode; children: ReactNode }) {
  return (
    <div className="relative overflow-hidden rounded-sm bg-paper px-5 pt-6 sm:px-8 sm:pt-8" aria-hidden>
      <div className="flex gap-0 rounded-t-lg bg-[#f3f2ee] shadow-[0_0_0_1px_rgb(16_15_15/0.04)]">
        <div className="hidden w-32 shrink-0 px-4 pt-5 text-[11px] sm:block">{side}</div>
        <div className="-mb-px min-w-0 flex-1 rounded-tl-lg rounded-tr-lg bg-white p-3 shadow-[0_0_0_1px_rgb(16_15_15/0.05)] sm:mt-3 sm:mr-3 sm:p-4">
          {children}
        </div>
      </div>
    </div>
  )
}

function Side({ title, items, active }: { title: string; items: string[]; active: number }) {
  return (
    <>
      <p className="mb-5 flex items-center gap-1.5 font-medium">
        <Mark className="size-4" /> {title}
      </p>
      <ul className="space-y-2.5">
        {items.map((it, i) => (
          <li key={it} className={clsx('flex items-center gap-1.5', i === active ? 'font-medium' : 'text-slate-400')}>
            <span className={clsx('size-1 rounded-full', i === active ? 'bg-slate-900' : 'bg-transparent')} />
            {it}
          </li>
        ))}
      </ul>
    </>
  )
}

export function StudentMock() {
  const rows = [
    { n: 1, name: 'Инженер-робототехник', meta: 'Машиностроение · проверяется', fit: 'Высокая', w: 82 },
    { n: 2, name: 'Разработчик ПО', meta: 'IT · проверяется', fit: 'Высокая', w: 74 },
    { n: 3, name: 'Инженер-энергетик', meta: 'Энергетика · проверяется', fit: 'Средняя', w: 58 },
  ]
  return (
    <Frame side={<Side title="Навигатор" items={['Гипотезы', 'Маршруты', 'Вопрос', 'Ещё']} active={0} />}>
      <div className="mb-3 flex items-center justify-between text-[11px]">
        <span className="font-medium">Аня, вот твои 5 гипотез</span>
        <span className="text-slate-400">‹ 1 / 5 ›</span>
      </div>
      <ul className="space-y-2.5">
        {rows.map((r) => (
          <li key={r.n} className="flex items-center gap-2.5">
            <span className="display flex size-7 shrink-0 items-center justify-center rounded-md bg-slate-900 text-[13px] text-white">
              {r.n}
            </span>
            <span className="min-w-0 flex-1">
              <span className="block truncate text-[11.5px] font-medium">{r.name}</span>
              <span className="block truncate text-[9.5px] text-slate-400">{r.meta}</span>
            </span>
            <span className="hidden w-16 sm:block">
              <span className="block h-1 rounded-full bg-slate-100">
                <span className="block h-1 rounded-full bg-brand-600" style={{ width: `${r.w}%` }} />
              </span>
            </span>
            <span className="w-12 text-right text-[9.5px] text-slate-400">{r.fit}</span>
          </li>
        ))}
      </ul>
      <div className="mt-3 rounded-md border border-line p-2.5">
        <p className="eyebrow mb-1 flex items-center gap-1 text-[8.5px]">
          <Mark className="size-3" /> Почему подходит
        </p>
        <p className="text-[10.5px] leading-snug text-slate-600">
          Ты сильна в физике и собираешь роботов в кружке: это реалистичный и исследовательский тип интересов, как у
          инженеров.
        </p>
      </div>
      <div className="mt-2.5 flex gap-1.5">
        <span className="rounded-full bg-slate-100 px-2.5 py-1 text-[9.5px]">Открыть маршрут</span>
        <span className="rounded-full bg-slate-100 px-2.5 py-1 text-[9.5px]">Спросить ИИ</span>
      </div>
    </Frame>
  )
}

export function CounselorMock() {
  return (
    <Frame side={<Side title="Кабинет" items={['Ученики', 'Граф', 'Журнал', 'Ещё']} active={0} />}>
      <div className="mb-3 flex items-center justify-between text-[11px]">
        <span className="text-slate-400">‹ 4 / 28 ›</span>
        <span className="flex gap-3 text-[10px]">
          <span>Комментарий</span>
          <span className="flex items-center gap-1">
            <ArrowRight className="size-3" /> Добавить шаг
          </span>
        </span>
      </div>
      <div className="flex items-center gap-2.5 rounded-md border border-line p-2.5">
        <span className="flex size-7 items-center justify-center rounded-full bg-brand-100 text-[10px] font-medium text-brand-900">
          СЛ
        </span>
        <span className="flex-1 text-[11.5px] font-medium">София Лебедева, 9 класс</span>
        <span className="text-[9.5px] text-slate-400">Екатеринбург</span>
      </div>
      <div className="mt-2.5 rounded-md border border-line p-2.5">
        <p className="eyebrow mb-1.5 text-[8.5px]">Маршрут · Ветеринарный врач</p>
        <ul className="space-y-1 text-[10.5px] text-slate-600">
          <li className="flex items-center gap-1.5">
            <Check className="size-3 text-brand-600" /> Экскурсия в ветклинику
          </li>
          <li className="flex items-center gap-1.5">
            <Check className="size-3 text-brand-600" /> Профпроба «Уход за животными»
          </li>
          <li className="flex items-center gap-1.5 text-slate-400">
            <span className="size-3 rounded-full border border-slate-300" /> Летняя школа УрГАУ
          </li>
        </ul>
      </div>
      <div className="mt-2.5 rounded-md border border-line p-2.5">
        <p className="eyebrow mb-1.5 text-[8.5px]">Отзыв после пробы</p>
        <div className="space-y-1.5">
          {[
            ['Интерес', 92],
            ['Получалось', 70],
          ].map(([k, w]) => (
            <div key={k} className="flex items-center gap-2 text-[9.5px] text-slate-500">
              <span className="w-16">{k}</span>
              <span className="h-1 flex-1 rounded-full bg-slate-100">
                <span className="block h-1 rounded-full bg-slate-300" style={{ width: `${w}%` }} />
              </span>
            </div>
          ))}
        </div>
      </div>
    </Frame>
  )
}

/* ───────────────────────── блоки возможностей ───────────────────────── */

export function FeatureCard({ children }: { children: ReactNode }) {
  return (
    <div className="relative flex min-h-56 items-center justify-center overflow-hidden rounded-sm bg-white px-6 py-12 sm:min-h-64" aria-hidden>
      {children}
    </div>
  )
}

export function ChatDemo() {
  return (
    <div className="flex max-w-md items-start gap-4">
      <Mark className="mt-1 size-9 shrink-0" />
      <div>
        <p className="text-xs text-slate-400">Разобрали 24 ответа теста и твой рассказ</p>
        <p className="mt-1 text-[0.95rem] leading-relaxed sm:text-base">
          Привет, Аня! Нашла пять профессий, которые стоит проверить. Одна из них, похоже, прямо про тебя…
        </p>
        <div className="mt-4 flex h-10 items-center gap-3 rounded-md border border-line px-3">
          <span className="size-5 rounded-sm border border-line" />
          <span className="h-1.5 w-36 rounded-full bg-slate-200" />
          <span className="h-1.5 w-12 rounded-full bg-slate-100" />
        </div>
      </div>
    </div>
  )
}

export function AcceptDemo() {
  return (
    <div className="text-center">
      <p className="mb-5 text-xs text-slate-400">Кванториум ждёт на профпробу в субботу</p>
      <span className="inline-flex items-center gap-3 rounded-full bg-brand-600 px-7 py-4 text-xl font-medium tracking-tight text-white sm:text-2xl">
        Записалась <Check className="size-6" strokeWidth={2.5} />
      </span>
    </div>
  )
}

export function FeedbackDemo() {
  return (
    <div className="w-full max-w-sm">
      <div className="flex items-center justify-between rounded-full border border-line bg-paper py-2 pr-2 pl-4 text-xs text-slate-500">
        <span className="size-1.5 rounded-full bg-slate-300" />
        <span className="flex items-center gap-1.5">
          <Mark className="size-4" /> Отзыв о профпробе
        </span>
        <span className="flex size-6 items-center justify-center rounded-full bg-slate-900 text-white">
          <ArrowRight className="size-3.5" />
        </span>
      </div>
      <div className="mt-3 ml-auto max-w-[85%] rounded-lg bg-paper p-3 text-[13px] leading-snug">
        Собрала манипулятор, было очень интересно. Хочу ещё попробовать программирование…
      </div>
      <div className="mt-3 flex items-center gap-2 pl-1 text-xs text-slate-500">
        Интерес
        <span className="flex gap-0.5 text-slate-900">
          {[0, 1, 2, 3].map((i) => (
            <Star key={i} className="size-3 fill-current" />
          ))}
          <Star className="size-3 text-slate-300" />
        </span>
      </div>
      <p className="mt-2 pl-1 text-xs text-slate-500">
        <Check className="mr-1 inline size-3" /> Гипотеза «Инженер-робототехник» поднялась на первое место
      </p>
    </div>
  )
}
