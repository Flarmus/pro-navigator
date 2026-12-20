import { useQuery } from '@tanstack/react-query'
import { clsx } from 'clsx'
import { ArrowRight, Check, ChevronRight, Cpu, Factory, Loader2, MapPin, Plane, Sparkles, Star, Stethoscope } from 'lucide-react'
import { useState, type ReactNode } from 'react'
import { useNavigate } from 'react-router-dom'

import { Confetti, Mark, Wordmark } from '../components/ui'
import { api, type Role } from '../lib/api'
import { useAuth } from '../lib/auth'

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

function StudentMock() {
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

function CounselorMock() {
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

function FeatureCard({ children }: { children: ReactNode }) {
  return (
    <div className="relative flex min-h-56 items-center justify-center overflow-hidden rounded-sm bg-white px-6 py-12 sm:min-h-64" aria-hidden>
      {children}
    </div>
  )
}

function ChatDemo() {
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

function AcceptDemo() {
  return (
    <div className="text-center">
      <p className="mb-5 text-xs text-slate-400">Кванториум ждёт на профпробу в субботу</p>
      <span className="inline-flex items-center gap-3 rounded-full bg-brand-600 px-7 py-4 text-xl font-medium tracking-tight text-white sm:text-2xl">
        Записалась <Check className="size-6" strokeWidth={2.5} />
      </span>
    </div>
  )
}

function FeedbackDemo() {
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

const AUDIENCES = {
  student: {
    tab: 'Школьникам',
    features: [
      {
        demo: <ChatDemo />,
        title: 'Профессии, о которых\nты бы не подумал сам',
        text: 'Навигатор сопоставляет результаты теста, сильные предметы и рассказ о себе с графом из профессий, навыков и организаций региона и предлагает 3–5 гипотез с честным объяснением, почему они подходят.',
      },
      {
        demo: <AcceptDemo />,
        title: 'Не гадай,\nа попробуй',
        text: 'Для каждой гипотезы строится маршрут: экскурсия, профпроба, кружок, колледж или вуз и работодатель. Только реальные организации Свердловской области и события, доступные твоему классу.',
      },
      {
        demo: <FeedbackDemo />,
        title: 'Каждая проба\nделает выбор точнее',
        text: 'После пробы оставь короткий отзыв: было ли интересно, получалось ли, видишь ли себя в этом. Гипотезы пересчитаются, и маршрут подстроится под то, что ты узнал о себе.',
      },
    ],
    cta: 'Хватит гадать. Начни пробовать.',
    role: 'student' as Role,
    button: 'Попробовать как школьник',
    note: 'Навигатор бесплатный для школ. Данные из открытых источников, даты событий демонстрационные.',
  },
  counselor: {
    tab: 'Профориентологам',
    features: [
      {
        demo: <CounselorMock />,
        title: 'Все ученики\nв одном окне',
        text: 'Видно, кто прошёл диагностику, какие гипотезы получил и на каком шаге маршрута находится. Ученики, которым нужна помощь, поднимаются наверх.',
      },
      {
        demo: <AcceptDemo />,
        title: 'Маршрут можно\nпоправить вручную',
        text: 'Добавьте свой шаг, переместите событие, смените статус гипотезы или оставьте комментарий. Ученик сразу увидит изменения, а все правки попадут в журнал.',
      },
      {
        demo: <FeedbackDemo />,
        title: 'Решения\nна основе отзывов',
        text: 'Отзывы после проб собираются в одном месте. Понятно, какие гипотезы подтвердились, а какие стоит заменить, и о чём поговорить на следующей встрече.',
      },
    ],
    cta: 'Меньше таблиц. Больше разговоров.',
    role: 'counselor' as Role,
    button: 'Открыть кабинет профориентолога',
    note: 'В демо-режиме у вас уже есть подопечные с маршрутами и отзывами.',
  },
  partner: {
    tab: 'Партнёрам',
    features: [
      {
        demo: <AcceptDemo />,
        title: 'Ученики приходят\nподготовленными',
        text: 'Ваши экскурсии, профпробы и стажировки попадают в маршруты тех, кому они действительно подходят по интересам, классу и городу.',
      },
      {
        demo: <ChatDemo />,
        title: 'Публикация\nза пару минут',
        text: 'Заполните форму или загрузите CSV. ИИ подскажет, к каким профессиям относится событие, а модератор проверит данные перед публикацией.',
      },
      {
        demo: <FeedbackDemo />,
        title: 'Данные всегда\nактуальны',
        text: 'Навигатор напомнит подтвердить событие перед датой проведения. Устаревшее не показывается ученикам, поэтому граф остаётся согласованным.',
      },
    ],
    cta: 'Расскажите школьникам о своём деле.',
    role: 'partner' as Role,
    button: 'Открыть кабинет партнёра',
    note: 'Подходит колледжам, вузам, предприятиям, кванториумам и центрам допобразования.',
  },
} as const

type Audience = keyof typeof AUDIENCES

const STAGES = [
  ['Узнать', 'Экскурсии, лекции и дни открытых дверей, чтобы увидеть профессию изнутри.'],
  ['Попробовать', 'Профпробы и мастер-классы, где можно сделать что-то руками.'],
  ['Углубиться', 'Кружки, проектные школы и олимпиады по профилю.'],
  ['Выбрать', 'Колледжи и вузы области с подходящими программами.'],
  ['Встретиться', 'Работодатели, стажировки и целевое обучение.'],
]

const SECTORS = ['IT', 'Машиностроение', 'Медицина', 'Металлургия', 'Авиация', 'Энергетика', 'Экология']

/* ───────────────────────── страница ───────────────────────── */

export default function Landing() {
  const { demoLogin } = useAuth()
  const navigate = useNavigate()
  const [pending, setPending] = useState<Role | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [audience, setAudience] = useState<Audience>('student')
  const a = AUDIENCES[audience]

  const stats = useQuery({
    queryKey: ['landing-stats'],
    queryFn: () => api<{ counts: Record<string, number> }>('/graph/quality'),
    staleTime: Infinity,
  })
  const c = stats.data?.counts

  async function enter(role: Role) {
    setPending(role)
    setError(null)
    try {
      await demoLogin(role)
      navigate('/app')
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Не удалось войти')
    } finally {
      setPending(null)
    }
  }

  const RoleButton = ({ role, label, className }: { role: Role; label: string; className?: string }) => (
    <button type="button" onClick={() => enter(role)} disabled={pending !== null} className={clsx('btn shrink-0 whitespace-nowrap', className)}>
      {pending === role && <Loader2 className="size-4 animate-spin" aria-hidden />}
      {label}
    </button>
  )

  return (
    <div className="min-h-dvh bg-white">
      {/* Шапка */}
      <header className="mx-auto flex h-16 max-w-[90rem] items-center justify-between gap-6 px-5 sm:h-[4.5rem] sm:px-10 lg:px-20">
        <Wordmark />
        <nav aria-label="Разделы" className="hidden items-center gap-1 text-[0.9375rem] text-slate-500 lg:flex">
          {[
            ['#for', 'Школьникам'],
            ['#for', 'Профориентологам'],
            ['#how', 'Как это работает'],
            ['#about', 'О проекте'],
          ].map(([href, label]) => (
            <a key={label} href={href} className="rounded-md px-3 py-2 transition-colors hover:text-slate-900">
              {label}
            </a>
          ))}
        </nav>
        <div className="flex items-center gap-2">
          <a href="#demo" className="btn btn-secondary min-h-10 px-4 text-[0.9375rem]">
            Войти
          </a>
          <button
            type="button"
            onClick={() => enter('student')}
            disabled={pending !== null}
            className="btn btn-primary min-h-10 px-4 text-[0.9375rem]"
          >
            Начать
          </button>
        </div>
      </header>

      {/* Герой */}
      <section className="px-5 pt-20 pb-24 text-center sm:pt-32 sm:pb-36">
        <h1 className="display rise mx-auto max-w-5xl text-[2.75rem] leading-[1.08] sm:text-6xl lg:text-[4.5rem]">
          Где интересы школьника превращаются в профессию
        </h1>
      </section>

      {/* Две аудитории */}
      <section id="demo" className="mx-auto grid max-w-[90rem] gap-14 px-5 sm:px-10 lg:grid-cols-2 lg:gap-8 lg:px-20">
        <div>
          <div className="mb-8 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
            <div className="text-[1.375rem] leading-tight font-medium tracking-tight sm:text-2xl">
              <p className="text-slate-500">Для школьников</p>
              <p>Подберём профессию и путь к ней</p>
            </div>
            <RoleButton role="student" label="Я школьник" className="btn-primary self-start sm:self-auto" />
          </div>
          <StudentMock />
        </div>
        <div>
          <div className="mb-8 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
            <div className="text-[1.375rem] leading-tight font-medium tracking-tight sm:text-2xl">
              <p className="text-slate-500">Для профориентологов</p>
              <p>Все маршруты учеников в одном окне</p>
            </div>
            <RoleButton role="counselor" label="Я профориентолог" className="btn-primary self-start sm:self-auto" />
          </div>
          <CounselorMock />
        </div>
        <div className="flex flex-col gap-3 border-t border-line pt-6 sm:flex-row sm:items-center sm:justify-between lg:col-span-2">
          <p className="text-[0.9375rem] text-slate-500">
            Публикуете события для школьников или следите за качеством данных?
          </p>
          <div className="flex flex-wrap gap-2">
            <RoleButton role="partner" label="Я партнёр" className="btn-outline" />
            <RoleButton role="admin" label="Администратор" className="btn-outline" />
          </div>
        </div>
        {error && (
          <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700 lg:col-span-2">
            {error}
          </p>
        )}
      </section>

      {/* Полоса отраслей */}
      <section aria-label="Отрасли в графе" className="mx-auto max-w-[90rem] px-5 py-16 sm:px-10 sm:py-20 lg:px-20">
        <ul className="flex flex-wrap items-center justify-center gap-x-10 gap-y-4 text-[1.375rem] font-medium tracking-tight text-slate-900/80 sm:justify-between sm:text-[1.6rem]">
          {SECTORS.map((s, i) => (
            <li key={s} className={clsx(i % 3 === 1 && 'display text-[1.6rem] sm:text-[1.85rem]')}>
              {s}
            </li>
          ))}
        </ul>
      </section>

      {/* Возможности по аудиториям */}
      <section id="for" className="mx-2 bg-paper sm:mx-8">
        <div className="mx-auto max-w-5xl px-5 pt-20 sm:px-10 sm:pt-28">
          <h2 className="mx-auto max-w-md text-center text-[2rem] leading-[1.1] font-medium tracking-[-0.025em] sm:text-[2.5rem]">
            Для всех, кто помогает выбрать профессию
          </h2>
          <div className="mt-10 flex justify-center">
            <div role="tablist" aria-label="Аудитория" className="seg">
              {(Object.keys(AUDIENCES) as Audience[]).map((k) => (
                <button
                  key={k}
                  type="button"
                  role="tab"
                  aria-selected={audience === k}
                  onClick={() => setAudience(k)}
                  className="seg-item px-2.5 text-[0.8125rem] sm:px-5 sm:text-base"
                >
                  {AUDIENCES[k].tab}
                </button>
              ))}
            </div>
          </div>

          <div className="mx-auto mt-14 max-w-3xl space-y-20 sm:space-y-28" key={audience}>
            {a.features.map((f) => (
              <article key={f.title} className="rise">
                <FeatureCard>{f.demo}</FeatureCard>
                <div className="mt-7 grid gap-4 sm:grid-cols-2 sm:gap-10">
                  <h3 className="text-2xl leading-[1.15] font-medium tracking-[-0.022em] whitespace-pre-line">{f.title}</h3>
                  <p className="muted text-base leading-[1.65]">{f.text}</p>
                </div>
              </article>
            ))}
          </div>

          <div className="pt-24 pb-10 text-center sm:pt-32">
            <p className="text-2xl font-medium tracking-[-0.022em]">{a.cta}</p>
            <RoleButton role={a.role} label={a.button} className="btn-primary mt-6" />
            <p className="mx-auto mt-6 max-w-xs text-xs leading-relaxed text-slate-500">{a.note}</p>
          </div>
        </div>
        <Confetti />
      </section>

      {/* Пять этапов */}
      <section id="how" className="mx-auto max-w-[90rem] px-5 pt-24 pb-10 sm:px-10 sm:pt-32 lg:px-20">
        <div className="flex items-end justify-between gap-6">
          <h2 className="text-[1.75rem] leading-tight font-medium tracking-[-0.022em] sm:text-[2rem]">
            Пять шагов от интереса до работодателя
          </h2>
          <span className="hidden shrink-0 text-sm text-slate-500 sm:block">Маршрут по каждой гипотезе</span>
        </div>
        <ol className="-mx-5 mt-10 flex snap-x scroll-px-5 gap-4 overflow-x-auto px-5 pb-4 sm:mx-0 sm:grid sm:grid-cols-5 sm:overflow-visible sm:px-0">
          {STAGES.map(([title, text], i) => (
            <li key={title} className="w-64 shrink-0 snap-start sm:w-auto">
              <div className="relative flex aspect-[3/4] items-end overflow-hidden rounded-sm bg-[#ebe9e3] p-5">
                <span className="display absolute top-3 left-5 text-[5.5rem] leading-none text-slate-900/85">{i + 1}</span>
                <span
                  className="absolute right-5 bottom-5 h-3.5 w-2.5"
                  style={{
                    background: [
                      'var(--color-confetti-orange)',
                      'var(--color-confetti-cyan)',
                      'var(--color-confetti-green)',
                      'var(--color-confetti-pink)',
                      'var(--color-confetti-violet)',
                    ][i],
                  }}
                  aria-hidden
                />
                <span className="text-lg font-medium tracking-tight">{title}</span>
              </div>
              <p className="mt-4 pr-2 text-[0.9375rem] leading-relaxed text-slate-900/80">{text}</p>
            </li>
          ))}
        </ol>
      </section>

      {/* Цифры */}
      <section aria-label="Граф возможностей в цифрах" className="mx-auto max-w-[90rem] px-5 pt-16 pb-24 sm:px-10 sm:pt-24 lg:px-20">
        {[
          ['Профессий в графе', c?.professions],
          ['Организаций Свердловской области', c?.organizations],
          ['Событий: экскурсий, проб и стажировок', c?.opportunities],
        ].map(([label, value]) => (
          <div
            key={label as string}
            className="grid grid-cols-1 gap-2 border-b border-line py-8 first:pt-0 last:border-0 sm:grid-cols-2 sm:py-10"
          >
            <p className="text-[0.9375rem] text-slate-500">{label as string}</p>
            <p className="display text-6xl tabular-nums sm:text-7xl">
              {value === undefined ? <span className="text-slate-200">—</span> : (value as number).toLocaleString('ru-RU')}
            </p>
          </div>
        ))}
      </section>

      {/* Миссия */}
      <section id="about" className="border-t border-line">
        <div className="mx-auto grid max-w-[90rem] gap-10 px-5 py-20 sm:px-10 sm:py-28 lg:grid-cols-2 lg:px-20">
          <div className="relative">
            <h2 className="display max-w-md text-[2.25rem] sm:text-[2.75rem]">
              Чтобы выбор профессии был опытом, а&nbsp;не&nbsp;догадкой
            </h2>
            <div className="mt-12 hidden items-start gap-5 lg:flex" aria-hidden>
              {[
                { Icon: Cpu, bg: '#1d2a44', h: 'h-32', mt: '' },
                { Icon: Stethoscope, bg: '#c9b48f', h: 'h-36', mt: 'mt-12' },
                { Icon: Factory, bg: '#8fa79a', h: 'h-28', mt: 'mt-4' },
                { Icon: Plane, bg: '#e7a27f', h: 'h-24', mt: 'mt-20' },
              ].map(({ Icon, bg, h, mt }) => (
                <span key={bg} className={clsx('flex w-24 items-end rounded-sm p-3 text-white/90', h, mt)} style={{ background: bg }}>
                  <Icon className="size-6" strokeWidth={1.5} />
                </span>
              ))}
            </div>
          </div>
          <div>
            <p className="text-xl leading-snug text-slate-500 sm:text-[1.4rem]">
              Решение о профессии меняет траекторию жизни. А один удачный день на производстве или в лаборатории может
              изменить это решение.
            </p>
            <p className="muted mt-6 text-[0.9375rem] leading-[1.75]">
              «Профессиональный навигатор» — ИИ-сервис профориентации для школ Свердловской области. Он связывает
              результаты диагностики с реальными возможностями региона: от экскурсии в колледж до стажировки на
              предприятии. Объяснения формулирует языковая модель, а факты берутся только из проверенного графа.
            </p>
            <a
              href="https://github.com/Flarmus/pro-navigator"
              target="_blank"
              rel="noreferrer"
              className="mt-8 inline-flex items-center gap-1 text-[0.9375rem] font-medium hover:underline"
            >
              Исходный код на GitHub <ChevronRight className="size-4" aria-hidden />
            </a>
          </div>
        </div>
      </section>

      {/* Подвал */}
      <footer className="bg-paper">
        <div className="mx-auto max-w-[90rem] px-5 sm:px-10 lg:px-20">
          <div className="flex flex-col gap-5 border-b border-line py-10 sm:flex-row sm:items-center sm:justify-between">
            <p className="text-2xl font-medium tracking-[-0.022em]">Сделай следующий шаг</p>
            <RoleButton role="student" label="Начать бесплатно" className="btn-primary self-start sm:self-auto" />
          </div>
          <div className="grid gap-10 py-10 sm:grid-cols-[1fr_auto_auto_auto] sm:gap-16">
            <div className="flex flex-col justify-between gap-8">
              <Wordmark className="[&_span.display]:text-[1.75rem]" />
              <p className="text-xs leading-relaxed text-slate-500">
                Учебный проект, 2026.
                <br />
                Данные об организациях из открытых источников.
              </p>
            </div>
            {[
              ['Навигатор', ['Гипотезы профессий', 'Маршруты проверки', 'Отзывы после проб', 'ИИ-помощник']],
              ['Кабинеты', ['Для школьников', 'Для профориентологов', 'Для партнёров', 'Для администраторов']],
              ['Данные', ['Граф возможностей', 'Автосбор событий', 'Модерация', 'Качество графа']],
            ].map(([title, links]) => (
              <div key={title as string}>
                <p className="mb-4 text-sm font-medium">{title as string}</p>
                <ul className="space-y-2.5 text-sm text-slate-500">
                  {(links as string[]).map((l) => (
                    <li key={l}>{l}</li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
          <p className="flex items-center gap-1.5 pb-2 text-xs text-slate-400">
            <MapPin className="size-3.5" aria-hidden /> Свердловская область
            <Sparkles className="ml-3 size-3.5" aria-hidden /> Объяснения от языковой модели, факты из графа
          </p>
        </div>
        <Confetti className="h-16" />
      </footer>
    </div>
  )
}
