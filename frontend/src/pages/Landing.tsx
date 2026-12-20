import { useQuery } from '@tanstack/react-query'
import { clsx } from 'clsx'
import { ArrowRight, Loader2 } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'

import { Meter, RouteLine, Wordmark, type RouteStop } from '../components/ui'
import { api, type Role } from '../lib/api'
import { useAuth } from '../lib/auth'
import { STAGES, stageColor } from '../lib/stages'

/** Пример маршрута по гипотезе «Инженер по мехатронике» — события из графа, даты демонстрационные. */
const EXAMPLE_ROUTE: RouteStop[] = [
  { stage: 1, title: 'Экскурсия в цеха сборки', place: 'Уралвагонзавод, Нижний Тагил', date: '14.11', status: 'done' },
  { stage: 2, title: 'Профпроба «Собери и запрограммируй манипулятор»', place: 'УрФУ, лаборатория робототехники', date: '06.12', status: 'done' },
  { stage: 3, title: 'Робоквантум, два раза в неделю', place: 'Кванториум Екатеринбург', date: '20.12', status: 'current' },
  { stage: 4, title: 'Мехатроника и робототехника, 15.03.06', place: 'УрФУ, бакалавриат', date: '2028', status: 'next' },
  { stage: 5, title: 'Стажировка в конструкторском бюро', place: 'Уралмаш', date: '2030', status: 'next' },
]

const ROLES: { role: Role; who: string; does: string; gets: string; button: string }[] = [
  {
    role: 'student',
    who: 'Школьник',
    does: 'Проходит тест интересов или переносит результаты школьной диагностики, затем ходит на пробы и пишет короткий отзыв после каждой.',
    gets: '3–5 профессий с объяснением, что подходит и что может не понравиться. По каждой — маршрут из реальных событий для своего класса и города.',
    button: 'Пройти тест',
  },
  {
    role: 'counselor',
    who: 'Профориентолог',
    does: 'Смотрит список подопечных: кто застрял, у кого гипотеза не подтвердилась. Добавляет свои шаги и комментарии в маршрут.',
    gets: 'Отзывы после проб по каждому ученику и журнал всех правок. Сверху списка — те, кому нужна помощь.',
    button: 'Открыть кабинет',
  },
  {
    role: 'partner',
    who: 'Колледж, вуз, предприятие',
    does: 'Публикует экскурсии, пробы и стажировки через форму или CSV. Подтверждает событие перед датой.',
    gets: 'Учеников, которым событие подходит по интересам, классу и городу. Модератор проверяет данные до публикации.',
    button: 'Я партнёр',
  },
]

const fmt = (n: number | undefined) => (n === undefined ? '—' : n.toLocaleString('ru-RU'))

export default function Landing() {
  const { demoLogin } = useAuth()
  const navigate = useNavigate()
  const [pending, setPending] = useState<Role | null>(null)
  const [error, setError] = useState<string | null>(null)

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

  const wrap = 'mx-auto max-w-[84rem] px-5 sm:px-8 lg:px-12'

  return (
    <div className="min-h-dvh bg-paper text-ink">
      {/* Шапка */}
      <header className="border-b border-ink">
        <div className={clsx(wrap, 'flex h-16 items-center justify-between gap-6')}>
          <Wordmark />
          <nav aria-label="Разделы" className="hidden items-center gap-7 text-[0.9375rem] lg:flex">
            {[
              ['#lines', 'Этапы маршрута'],
              ['#roles', 'Кому и зачем'],
              ['#recount', 'Пересчёт'],
              ['#about', 'О проекте'],
            ].map(([href, label]) => (
              <a key={href} href={href} className="text-graphite hover:text-ink hover:underline hover:underline-offset-4">
                {label}
              </a>
            ))}
          </nav>
          <a href="#enter" className="btn btn-outline min-h-10 px-4">
            Войти
          </a>
        </div>
      </header>

      {/* Герой: заголовок и схема маршрута */}
      <section id="enter" className={clsx(wrap, 'grid gap-12 py-14 sm:py-20 lg:grid-cols-12 lg:gap-8')}>
        <div className="lg:col-span-7">
          <p className="eyebrow">Профориентация · Свердловская область</p>
          <h1 className="display mt-5 text-[2.75rem] sm:text-[4rem] lg:text-[5.25rem]">
            Не угадать профессию, а&nbsp;проверить её на&nbsp;практике
          </h1>
          <p className="mt-8 max-w-xl text-lg leading-relaxed text-graphite">
            Тест интересов даёт 3–5 профессий. По каждой строится маршрут из реальных экскурсий, проб, кружков и программ
            {c ? ` — их ${fmt(c.opportunities)} в ${fmt(c.organizations)} организациях области` : ' организаций области'}.
            После каждой пробы уверенность в профессии пересчитывается.
          </p>
          <div className="mt-10 flex flex-wrap gap-3">
            <RoleButton role="student" label="Я школьник" className="btn-accent min-h-12 px-6" />
            <RoleButton role="counselor" label="Я профориентолог" className="btn-outline min-h-12 px-6" />
          </div>
          <p className="mono mt-4 text-xs text-graphite">Демо-вход без регистрации · бесплатно для школ</p>
          {error && (
            <p role="alert" className="mt-4 border-l-4 border-signal bg-white p-3 text-sm">
              {error}
            </p>
          )}
        </div>

        <figure className="lg:col-span-5 lg:border-l lg:border-line lg:pl-8">
          <figcaption className="mb-6 flex items-baseline justify-between gap-4 border-b border-line pb-3">
            <span>
              <span className="eyebrow block">Маршрут · гипотеза 1 из 5</span>
              <span className="mt-1 block font-semibold">Инженер по мехатронике и робототехнике</span>
            </span>
            <span className="mono shrink-0 text-sm">72%</span>
          </figcaption>
          <RouteLine stops={EXAMPLE_ROUTE} />
          <p className="mono mt-6 text-[0.6875rem] text-slate-400">События взяты из графа, даты демонстрационные</p>
        </figure>
      </section>

      {/* Пять этапов как легенда схемы */}
      <section id="lines" className="border-y border-ink bg-white">
        <div className={clsx(wrap, 'py-14 sm:py-20')}>
          <div className="grid gap-6 lg:grid-cols-12 lg:gap-8">
            <h2 className="text-[1.75rem] leading-tight font-extrabold tracking-[-0.03em] sm:text-[2.25rem] lg:col-span-4">
              Пять этапов маршрута
            </h2>
            <p className="max-w-xl text-graphite lg:col-span-6 lg:col-start-6">
              Каждый шаг — конкретное событие с адресом и датой. ИИ выбирает и объясняет шаги, но берёт их только из
              проверенного графа: выдуманной экскурсии в маршруте не будет.
            </p>
          </div>
          <ol className="mt-12 grid border-t border-line sm:grid-cols-5">
            {STAGES.map((s, i) => (
              <li key={s.code} className="border-b border-line py-5 sm:border-r sm:border-b-0 sm:px-5 sm:first:pl-0 sm:last:border-r-0">
                <span className="block h-1.5 w-full" style={{ background: stageColor(i + 1) }} aria-hidden />
                <span className="mono mt-4 block text-sm text-graphite">{s.code}</span>
                <span className="mt-1 block text-xl font-bold tracking-tight">{s.title}</span>
                <span className="mt-2 block text-[0.9375rem] leading-relaxed text-graphite">{s.text}</span>
              </li>
            ))}
          </ol>
        </div>
      </section>

      {/* Роли таблицей */}
      <section id="roles" className={clsx(wrap, 'py-14 sm:py-20')}>
        <h2 className="text-[1.75rem] leading-tight font-extrabold tracking-[-0.03em] sm:text-[2.25rem]">Кому и зачем</h2>
        <div className="mt-10 border-t border-ink">
          <div className="eyebrow hidden grid-cols-12 gap-8 border-b border-line py-3 md:grid">
            <span className="col-span-2">Кто</span>
            <span className="col-span-4">Что делает</span>
            <span className="col-span-4">Что получает</span>
            <span className="col-span-2" />
          </div>
          {ROLES.map((r) => (
            <div key={r.role} className="grid gap-3 border-b border-line py-7 md:grid-cols-12 md:gap-8">
              <h3 className="text-lg font-bold tracking-tight md:col-span-2">{r.who}</h3>
              <p className="leading-relaxed text-graphite md:col-span-4">{r.does}</p>
              <p className="leading-relaxed md:col-span-4">{r.gets}</p>
              <div className="pt-2 md:col-span-2 md:pt-0 md:text-right">
                <RoleButton role={r.role} label={r.button} className="btn-outline" />
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Пересчёт на одном примере */}
      <section id="recount" className="bg-ink text-paper">
        <div className={clsx(wrap, 'grid gap-12 py-14 sm:py-20 lg:grid-cols-12 lg:gap-8')}>
          <div className="lg:col-span-5">
            <h2 className="text-[1.75rem] leading-tight font-extrabold tracking-[-0.03em] sm:text-[2.25rem]">
              Отзыв после пробы меняет порядок профессий
            </h2>
            <p className="mt-6 max-w-md leading-relaxed text-slate-300">
              Три вопроса после каждой пробы: было ли интересно, получалось ли, видишь ли себя в этом. Ответы и
              рассказ своими словами сдвигают уверенность в гипотезе вверх или вниз.
            </p>
          </div>
          <div className="space-y-8 lg:col-span-6 lg:col-start-7">
            <blockquote className="border-l-4 border-signal pl-5 text-lg leading-relaxed">
              «Собрала манипулятор, было очень интересно. Хочу ещё попробовать программирование».
              <footer className="mono mt-2 text-xs text-slate-400">Отзыв после профпробы в УрФУ</footer>
            </blockquote>
            <dl className="space-y-5">
              {(
                [
                  ['Инженер по мехатронике', 0.58, 0.72],
                  ['Разработчик ПО', 0.61, 0.66],
                  ['Инженер-конструктор', 0.55, 0.49],
                ] as const
              ).map(([name, before, after]) => (
                <div key={name}>
                  <dt className="mb-2 flex justify-between gap-4 text-[0.9375rem]">
                    <span>{name}</span>
                    <span className="mono text-xs text-slate-400">
                      было {Math.round(before * 100)}% → {after > before ? '▲' : '▼'}
                    </span>
                  </dt>
                  <dd>
                    <Meter value={after} label={`${name}: уверенность после отзыва`} tone={after > before ? 'signal' : 'ink'} dark />
                  </dd>
                </div>
              ))}
            </dl>
          </div>
        </div>
      </section>

      {/* Граф в цифрах: одна строка */}
      <section aria-label="Граф возможностей в цифрах" className="border-b border-line">
        <dl className={clsx(wrap, 'mono grid grid-cols-2 text-sm sm:grid-cols-4')}>
          {(
            [
              ['профессий', c?.professions],
              ['организаций', c?.organizations],
              ['программ обучения', c?.programs],
              ['событий', c?.opportunities],
            ] as const
          ).map(([label, value]) => (
            <div key={label} className="flex items-baseline gap-2 border-line py-5 even:pl-5 sm:border-l sm:pl-5 sm:first:border-l-0 sm:first:pl-0">
              <dd className="text-2xl font-medium tabular-nums">{fmt(value)}</dd>
              <dt className="text-graphite">{label}</dt>
            </div>
          ))}
        </dl>
      </section>

      {/* О проекте и выходные данные */}
      <footer id="about" className={clsx(wrap, 'grid gap-10 py-14 sm:py-20 lg:grid-cols-12 lg:gap-8')}>
        <div className="lg:col-span-5">
          <Wordmark />
          <p className="mt-6 max-w-md leading-relaxed text-graphite">
            Учебный проект 2026 года для школ Свердловской области. Объяснения формулирует языковая модель, факты о
            профессиях, организациях и событиях берутся из графа, собранного по открытым источникам.
          </p>
          <a
            href="https://github.com/Flarmus/pro-navigator"
            target="_blank"
            rel="noreferrer"
            className="mt-6 inline-flex items-center gap-1.5 font-semibold underline underline-offset-4 hover:text-signal"
          >
            Исходный код на GitHub <ArrowRight className="size-4" aria-hidden />
          </a>
        </div>
        <div className="lg:col-span-6 lg:col-start-7">
          <p className="eyebrow">Служебный вход</p>
          <p className="mt-3 text-graphite">Для модератора: проверка событий от партнёров и качества графа.</p>
          <div className="mt-5">
            <RoleButton role="admin" label="Администратор" className="btn-outline" />
          </div>
        </div>
      </footer>
    </div>
  )
}
