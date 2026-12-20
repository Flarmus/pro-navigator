import { ArrowLeft } from 'lucide-react'
import { Link } from 'react-router-dom'

import { Wordmark } from '../components/ui'

// Черновик для юристов оператора. Перед вводом в эксплуатацию оператор заменяет реквизиты
// и сроки на утверждённые приказом (см. docs/production-readiness.md, раздел «Персональные данные»).
const OPERATOR = 'Оператор системы «Профессиональный навигатор» (реквизиты указываются при вводе в эксплуатацию)'

const SECTIONS: { title: string; items: string[] }[] = [
  {
    title: 'Какие данные мы обрабатываем',
    items: [
      'Фамилия, имя, отчество, адрес электронной почты, муниципалитет.',
      'Для школьника: школа, класс, ответы диагностики, гипотезы профессий, маршрут, отзывы после профессиональных проб.',
      'Для профориентолога и партнёра: место работы, должность, организация.',
    ],
  },
  {
    title: 'Зачем',
    items: [
      'Подобрать школьнику гипотезы профессий и построить маршрут по возможностям Свердловской области.',
      'Дать профориентологу видеть и сопровождать маршруты своих учеников.',
      'Публиковать события и профпробы организаций-партнёров.',
    ],
  },
  {
    title: 'Как',
    items: [
      'Данные хранятся на серверах в Российской Федерации.',
      'Данные школьника видят только он сам, его профориентолог и администратор системы.',
      'Все свои данные можно скачать одним файлом в профиле. Там же можно удалить аккаунт: это отзыв согласия, профиль и связанные данные удаляются.',
      'Каждый просмотр и изменение данных школьника сотрудником записываются в журнал доступа. Журнал хранится у оператора и после удаления аккаунта, срок хранения утверждает оператор.',
      'Обработку данных несовершеннолетнего разрешает родитель или законный представитель.',
    ],
  },
]

export default function Privacy() {
  return (
    <div className="min-h-dvh bg-white">
      <header className="mx-auto flex h-16 w-full max-w-[90rem] items-center justify-between px-5 sm:h-[4.5rem] sm:px-10 lg:px-20">
        <Link to="/" aria-label="На главную">
          <Wordmark />
        </Link>
        <Link to="/register" className="inline-flex items-center gap-1.5 text-[0.9375rem] text-slate-500 hover:text-slate-900">
          <ArrowLeft className="size-4" aria-hidden />
          К регистрации
        </Link>
      </header>
      <main className="mx-auto max-w-2xl px-5 pt-10 pb-20">
        <h1 className="display text-[2rem] sm:text-[2.5rem]">Политика обработки персональных данных</h1>
        <p className="muted mt-3 leading-relaxed">{OPERATOR}</p>
        {SECTIONS.map((s) => (
          <section key={s.title} className="mt-8">
            <h2 className="text-lg font-semibold">{s.title}</h2>
            <ul className="mt-3 list-disc space-y-2 pl-5 leading-relaxed">
              {s.items.map((i) => (
                <li key={i}>{i}</li>
              ))}
            </ul>
          </section>
        ))}
      </main>
    </div>
  )
}
