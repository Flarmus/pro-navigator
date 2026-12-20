import { useQuery } from '@tanstack/react-query'
import { ArrowLeft, CheckCircle2, Loader2 } from 'lucide-react'
import { useState, type FormEvent, type ReactNode } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'

import { Confetti, Wordmark } from '../components/ui'
import { api, ApiError, ORG_KIND_LABEL, type OrgKind, type RegisterBody } from '../lib/api'
import { useAuth } from '../lib/auth'

type RegRole = RegisterBody['role']

const ROLES: Record<RegRole, { label: string; hint: string }> = {
  student: { label: 'Школьник', hint: 'Доступ откроется сразу после регистрации.' },
  counselor: {
    label: 'Профориентолог',
    hint: 'Заявку проверит администратор: профориентолог видит данные учеников.',
  },
  partner: {
    label: 'Партнёр',
    hint: 'Заявку проверит администратор и привяжет аккаунт к вашей организации.',
  },
}

const OTHER_ORG = '__other__'
const GRADES = [5, 6, 7, 8, 9, 10, 11]

interface Options {
  municipalities: { id: string; name: string }[]
  organizations: { id: string; name: string }[]
}

function isRegRole(value: string | null): value is RegRole {
  return value !== null && value in ROLES
}

function Field({ label, hint, children }: { label: string; hint?: string; children: ReactNode }) {
  return (
    <label className="block">
      <span className="mb-1 block text-sm font-medium">{label}</span>
      {children}
      {hint && <span className="mt-1 block text-xs text-slate-500">{hint}</span>}
    </label>
  )
}

export default function Register() {
  const { register } = useAuth()
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const initial = params.get('role')
  const [role, setRole] = useState<RegRole>(isRegRole(initial) ? initial : 'student')

  const [form, setForm] = useState({
    full_name: '',
    email: '',
    password: '',
    municipality: '',
    school: '',
    grade: '',
    class_code: params.get('code') ?? '',
    position: '',
    organization_id: '',
    organization_name: '',
    organization_kind: '' as OrgKind | '',
  })
  const [consent, setConsent] = useState(false)
  const [guardian, setGuardian] = useState(false)
  const [pending, setPending] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [sent, setSent] = useState<string | null>(null)

  const options = useQuery({
    queryKey: ['register-options'],
    queryFn: () => api<Options>('/auth/register/options'),
    staleTime: Infinity,
  })

  const set = (key: keyof typeof form) => (e: { target: { value: string } }) =>
    setForm((f) => ({ ...f, [key]: e.target.value }))

  async function submit(e: FormEvent) {
    e.preventDefault()
    setPending(true)
    setError(null)
    const otherOrg = form.organization_id === OTHER_ORG
    const body: RegisterBody = {
      role,
      email: form.email.trim(),
      password: form.password,
      full_name: form.full_name,
      municipality: form.municipality,
      consent_personal_data: consent,
      guardian_consent: role === 'student' && guardian,
      ...(role !== 'partner' && { school: form.school }),
      ...(role === 'student' && { grade: Number(form.grade), class_code: form.class_code || undefined }),
      ...(role !== 'student' && { position: form.position || undefined }),
      ...(role === 'partner' &&
        (otherOrg
          ? { organization_name: form.organization_name, organization_kind: form.organization_kind || undefined }
          : { organization_id: form.organization_id })),
    }
    try {
      const result = await register(body)
      if (result.access_token) navigate('/app', { replace: true })
      else setSent(result.message)
    } catch (err) {
      setError(
        err instanceof ApiError && err.status === 422 && err.message === 'Unprocessable Content'
          ? 'Проверьте поля формы: почту и пароль от 8 символов'
          : err instanceof Error
            ? err.message
            : 'Не удалось зарегистрироваться',
      )
    } finally {
      setPending(false)
    }
  }

  return (
    <div className="flex min-h-dvh flex-col bg-white">
      <header className="mx-auto flex h-16 w-full max-w-[90rem] items-center justify-between px-5 sm:h-[4.5rem] sm:px-10 lg:px-20">
        <Link to="/" aria-label="На главную">
          <Wordmark />
        </Link>
        <Link to="/" className="inline-flex items-center gap-1.5 text-[0.9375rem] text-slate-500 hover:text-slate-900">
          <ArrowLeft className="size-4" aria-hidden />
          На главную
        </Link>
      </header>

      <main className="flex flex-1 justify-center px-5 pt-10 pb-16">
        <div className="w-full max-w-md">
          {sent ? (
            <div role="status">
              <CheckCircle2 className="size-10 text-emerald-600" aria-hidden />
              <h1 className="display mt-4 text-[2rem]">Заявка отправлена</h1>
              <p className="muted mt-3 leading-relaxed">
                {sent}. Когда доступ откроют, войдите с почтой {form.email.trim()} и вашим паролем.
              </p>
              <Link to={`/login?role=${role}`} className="btn btn-primary mt-8 w-full">
                Перейти ко входу
              </Link>
            </div>
          ) : (
            <>
              <h1 className="display text-[2rem] sm:text-[2.5rem]">Регистрация</h1>
              <p className="muted mt-2">
                Уже есть аккаунт?{' '}
                <Link to={`/login?role=${role}`} className="font-medium text-slate-900 underline underline-offset-4">
                  Войти
                </Link>
              </p>

              <div role="tablist" aria-label="Кто вы" className="seg mt-8 grid w-full grid-cols-3">
                {(Object.keys(ROLES) as RegRole[]).map((r) => (
                  <button
                    key={r}
                    type="button"
                    role="tab"
                    aria-selected={role === r}
                    onClick={() => {
                      setRole(r)
                      setError(null)
                    }}
                    className="seg-item px-1 text-[0.8125rem] sm:text-sm"
                  >
                    {ROLES[r].label}
                  </button>
                ))}
              </div>
              <p className="mt-3 text-sm text-slate-500">{ROLES[role].hint}</p>

              <form onSubmit={submit} className="mt-6 space-y-4">
                <Field label="Фамилия, имя, отчество">
                  <input required autoComplete="name" value={form.full_name} onChange={set('full_name')} className="field" />
                </Field>
                <Field label="Почта">
                  <input
                    type="email"
                    required
                    autoComplete="email"
                    value={form.email}
                    onChange={set('email')}
                    className="field"
                    placeholder="name@school.ru"
                  />
                </Field>
                <Field label="Пароль" hint="Не короче 8 символов, буквы и цифры">
                  <input
                    type="password"
                    required
                    minLength={8}
                    autoComplete="new-password"
                    value={form.password}
                    onChange={set('password')}
                    className="field"
                  />
                </Field>
                <Field label="Муниципалитет">
                  <select required value={form.municipality} onChange={set('municipality')} className="field">
                    <option value="">Выберите из списка</option>
                    {options.data?.municipalities.map((m) => (
                      <option key={m.id} value={m.name}>
                        {m.name}
                      </option>
                    ))}
                  </select>
                </Field>

                {role !== 'partner' && (
                  <Field label={role === 'student' ? 'Школа' : 'Школа или организация, где вы работаете'}>
                    <input required value={form.school} onChange={set('school')} className="field" placeholder="МАОУ СОШ № 1" />
                  </Field>
                )}

                {role === 'student' && (
                  <>
                    <Field label="Класс">
                      <select required value={form.grade} onChange={set('grade')} className="field">
                        <option value="">Выберите класс</option>
                        {GRADES.map((g) => (
                          <option key={g} value={g}>
                            {g} класс
                          </option>
                        ))}
                      </select>
                    </Field>
                    <Field label="Код класса (если есть)" hint="Его даёт профориентолог, чтобы видеть ваш маршрут и помогать">
                      <input
                        value={form.class_code}
                        onChange={set('class_code')}
                        className="field uppercase"
                        autoComplete="off"
                        maxLength={16}
                      />
                    </Field>
                  </>
                )}

                {role === 'partner' && (
                  <>
                    <Field label="Организация">
                      <select required value={form.organization_id} onChange={set('organization_id')} className="field">
                        <option value="">Выберите из списка</option>
                        {options.data?.organizations.map((o) => (
                          <option key={o.id} value={o.id}>
                            {o.name}
                          </option>
                        ))}
                        <option value={OTHER_ORG}>Другая, нет в списке</option>
                      </select>
                    </Field>
                    {form.organization_id === OTHER_ORG && (
                      <>
                        <Field label="Название организации">
                          <input required value={form.organization_name} onChange={set('organization_name')} className="field" />
                        </Field>
                        <Field label="Тип организации">
                          <select required value={form.organization_kind} onChange={set('organization_kind')} className="field">
                            <option value="">Выберите тип</option>
                            {(Object.keys(ORG_KIND_LABEL) as OrgKind[]).map((k) => (
                              <option key={k} value={k}>
                                {ORG_KIND_LABEL[k]}
                              </option>
                            ))}
                          </select>
                        </Field>
                      </>
                    )}
                  </>
                )}

                {role !== 'student' && (
                  <Field label="Должность">
                    <input value={form.position} onChange={set('position')} className="field" />
                  </Field>
                )}

                <label className="flex items-start gap-3 text-sm">
                  <input
                    type="checkbox"
                    required
                    checked={consent}
                    onChange={(e) => setConsent(e.target.checked)}
                    className="mt-0.5 size-5 shrink-0 accent-slate-900"
                  />
                  <span>
                    Даю согласие на обработку персональных данных в соответствии с{' '}
                    <Link to="/privacy" target="_blank" className="underline underline-offset-4">
                      политикой обработки персональных данных
                    </Link>
                  </span>
                </label>
                {role === 'student' && (
                  <label className="flex items-start gap-3 text-sm">
                    <input
                      type="checkbox"
                      required
                      checked={guardian}
                      onChange={(e) => setGuardian(e.target.checked)}
                      className="mt-0.5 size-5 shrink-0 accent-slate-900"
                    />
                    <span>Родитель или законный представитель согласен на обработку моих данных</span>
                  </label>
                )}

                {error && (
                  <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">
                    {error}
                  </p>
                )}
                <button type="submit" disabled={pending} className="btn btn-primary w-full">
                  {pending && <Loader2 className="size-4 animate-spin" aria-hidden />}
                  {role === 'student' ? 'Зарегистрироваться' : 'Отправить заявку'}
                </button>
              </form>
            </>
          )}
        </div>
      </main>
      <Confetti className="h-16" />
    </div>
  )
}
