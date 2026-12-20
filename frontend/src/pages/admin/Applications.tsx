import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Check, Loader2, X } from 'lucide-react'
import { useState } from 'react'

import { api, ORG_KIND_LABEL, type OrgKind } from '../../lib/api'

interface Application {
  id: string
  email: string
  full_name: string
  role: 'counselor' | 'partner'
  municipality: string | null
  school: string | null
  position: string | null
  organization_id: string | null
  organization_name: string | null
  organization_kind: OrgKind | null
  created_at: string
}

interface Options {
  organizations: { id: string; name: string }[]
}

function Card({ app, orgs }: { app: Application; orgs: Options['organizations'] }) {
  const qc = useQueryClient()
  // Партнёра можно привязать к уже существующей организации графа вместо создания новой.
  const [orgId, setOrgId] = useState(app.organization_id ?? '')
  const decide = useMutation({
    mutationFn: (action: 'approve' | 'reject') =>
      api(`/admin/applications/${app.id}/${action}`, {
        method: 'POST',
        body: action === 'approve' ? JSON.stringify({ organization_id: orgId || null }) : undefined,
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['applications'] }),
  })
  const orgName = orgs.find((o) => o.id === app.organization_id)?.name

  return (
    <li className="card space-y-3 p-4">
      <div>
        <p className="text-xs text-slate-500">
          {app.role === 'counselor' ? 'Профориентолог' : 'Партнёр'} ·{' '}
          {new Date(app.created_at).toLocaleDateString('ru-RU', { day: 'numeric', month: 'long' })}
        </p>
        <p className="mt-1 font-semibold">{app.full_name}</p>
        <p className="text-sm text-slate-600">{app.email}</p>
      </div>
      <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-sm">
        <dt className="text-slate-500">Муниципалитет</dt>
        <dd>{app.municipality ?? '—'}</dd>
        {app.school && (
          <>
            <dt className="text-slate-500">Место работы</dt>
            <dd>{app.school}</dd>
          </>
        )}
        {app.position && (
          <>
            <dt className="text-slate-500">Должность</dt>
            <dd>{app.position}</dd>
          </>
        )}
        {app.role === 'partner' && (
          <>
            <dt className="text-slate-500">Организация</dt>
            <dd>
              {orgName ??
                `${app.organization_name} (новая${app.organization_kind ? `, ${ORG_KIND_LABEL[app.organization_kind].toLowerCase()}` : ''})`}
            </dd>
          </>
        )}
      </dl>
      {app.role === 'partner' && !app.organization_id && (
        <label className="block text-sm">
          <span className="mb-1 block text-slate-500">Привязать к организации из графа</span>
          <select value={orgId} onChange={(e) => setOrgId(e.target.value)} className="field">
            <option value="">Создать новую по заявке</option>
            {orgs.map((o) => (
              <option key={o.id} value={o.id}>
                {o.name}
              </option>
            ))}
          </select>
        </label>
      )}
      {decide.isError && (
        <p role="alert" className="text-sm text-red-700">
          {decide.error.message}
        </p>
      )}
      <div className="flex gap-2">
        <button type="button" disabled={decide.isPending} onClick={() => decide.mutate('approve')} className="btn btn-primary flex-1">
          {decide.isPending ? <Loader2 className="size-4 animate-spin" aria-hidden /> : <Check className="size-4" aria-hidden />}
          Одобрить
        </button>
        <button type="button" disabled={decide.isPending} onClick={() => decide.mutate('reject')} className="btn btn-outline flex-1">
          <X className="size-4" aria-hidden />
          Отклонить
        </button>
      </div>
    </li>
  )
}

export default function Applications() {
  const apps = useQuery({ queryKey: ['applications'], queryFn: () => api<Application[]>('/admin/applications') })
  const options = useQuery({
    queryKey: ['register-options'],
    queryFn: () => api<Options>('/auth/register/options'),
    staleTime: Infinity,
  })

  return (
    <div className="space-y-4">
      <header>
        <h1 className="display text-[2rem] leading-[1.1] sm:text-[2.5rem]">Заявки на доступ</h1>
        <p className="muted mt-3 text-[0.9375rem] leading-relaxed">
          Профориентологи видят данные учеников, партнёры публикуют события. Поэтому их аккаунты открываются только после проверки.
        </p>
      </header>
      {apps.isLoading && <Loader2 className="mx-auto size-6 animate-spin text-slate-400" aria-label="Загрузка" />}
      {apps.isError && <p role="alert">Не удалось загрузить заявки.</p>}
      {apps.data?.length === 0 && <p className="panel p-4 text-sm text-slate-500">Новых заявок нет.</p>}
      <ul className="space-y-3">
        {apps.data?.map((a) => (
          <Card key={a.id} app={a} orgs={options.data?.organizations ?? []} />
        ))}
      </ul>
    </div>
  )
}
