import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Loader2, Mail, Trash2, UserPlus } from 'lucide-react'
import { useState, type FormEvent } from 'react'

import { api } from '../../lib/api'
import Applications from './Applications'

interface Admin {
  id: string
  email: string
  full_name: string
  invited: boolean
  is_me: boolean
  created_at: string
}

function AdminRow({ admin }: { admin: Admin }) {
  const qc = useQueryClient()
  const [confirm, setConfirm] = useState(false)
  const remove = useMutation({
    mutationFn: () => api(`/admin/users/${admin.id}`, { method: 'DELETE' }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['admins'] }),
  })
  return (
    <li className="space-y-2 p-3">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="font-medium">
            {admin.full_name}
            {admin.is_me && <span className="ml-2 text-xs font-normal text-slate-500">это вы</span>}
          </p>
          <p className="break-all text-sm text-slate-600">{admin.email}</p>
          {admin.invited && (
            <p className="mt-0.5 inline-flex items-center gap-1 text-xs text-amber-700">
              <Mail className="size-3.5" aria-hidden /> Приглашение отправлено, пароль ещё не задан
            </p>
          )}
        </div>
        {!confirm && (
          <button
            type="button"
            onClick={() => setConfirm(true)}
            aria-label={`Удалить администратора ${admin.full_name}`}
            className="btn btn-outline size-10 min-h-10 shrink-0 px-0 text-red-700"
          >
            <Trash2 className="size-4" aria-hidden />
          </button>
        )}
      </div>
      {confirm && (
        <div className="panel flex flex-wrap items-center gap-2 p-3 text-sm">
          <span className="flex-1">{admin.is_me ? 'Удалить свой аккаунт администратора?' : 'Удалить администратора?'}</span>
          <button type="button" disabled={remove.isPending} onClick={() => remove.mutate()} className="btn min-h-10 bg-red-600 px-4 text-white hover:bg-red-700">
            {remove.isPending && <Loader2 className="size-4 animate-spin" aria-hidden />}
            Удалить
          </button>
          <button type="button" onClick={() => setConfirm(false)} className="btn btn-outline min-h-10 px-4">
            Отмена
          </button>
        </div>
      )}
      {remove.isError && (
        <p role="alert" className="text-sm text-red-700">
          {remove.error.message}
        </p>
      )}
    </li>
  )
}

function Admins() {
  const qc = useQueryClient()
  const admins = useQuery({ queryKey: ['admins'], queryFn: () => api<Admin[]>('/admin/users') })
  const [email, setEmail] = useState('')
  const [name, setName] = useState('')
  const invite = useMutation({
    mutationFn: () =>
      api<Admin>('/admin/users', { method: 'POST', body: JSON.stringify({ email: email.trim(), full_name: name }) }),
    onSuccess: () => {
      setEmail('')
      setName('')
      qc.invalidateQueries({ queryKey: ['admins'] })
    },
  })

  function submit(e: FormEvent) {
    e.preventDefault()
    invite.mutate()
  }

  return (
    <div className="space-y-4">
      <p className="muted text-[0.9375rem] leading-relaxed">
        Новый администратор получит письмо со ссылкой и сам задаст пароль. При каждом входе ему на почту приходит одноразовый код.
        Последнего администратора удалить нельзя.
      </p>
      {admins.isLoading && <Loader2 className="mx-auto size-6 animate-spin text-slate-400" aria-label="Загрузка" />}
      {admins.isError && <p role="alert">Не удалось загрузить администраторов.</p>}
      <ul className="divide-y divide-line rounded-2xl border border-line bg-white">
        {admins.data?.map((a) => <AdminRow key={a.id} admin={a} />)}
      </ul>

      <form onSubmit={submit} className="card space-y-3 p-4" aria-label="Пригласить администратора">
        <h2 className="font-semibold">Пригласить администратора</h2>
        <label className="block">
          <span className="mb-1 block text-sm font-medium">ФИО</span>
          <input required minLength={2} value={name} onChange={(e) => setName(e.target.value)} className="field" />
        </label>
        <label className="block">
          <span className="mb-1 block text-sm font-medium">Рабочая почта</span>
          <input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} className="field" placeholder="name@minobraz.ru" />
        </label>
        {invite.isError && (
          <p role="alert" className="text-sm text-red-700">
            {invite.error.message}
          </p>
        )}
        {invite.isSuccess && (
          <p role="status" className="text-sm text-emerald-700">
            Приглашение отправлено на {invite.data.email}
          </p>
        )}
        <button type="submit" disabled={invite.isPending} className="btn btn-primary w-full">
          {invite.isPending ? <Loader2 className="size-4 animate-spin" aria-hidden /> : <UserPlus className="size-4" aria-hidden />}
          Отправить приглашение
        </button>
      </form>
    </div>
  )
}

const TABS = { applications: 'Заявки', admins: 'Администраторы' } as const

export default function Users() {
  const [tab, setTab] = useState<keyof typeof TABS>('applications')
  return (
    <div className="space-y-6">
      <h1 className="display text-[2rem] leading-[1.1] sm:text-[2.5rem]">Пользователи</h1>
      <div role="tablist" aria-label="Раздел" className="seg grid w-full grid-cols-2">
        {(Object.keys(TABS) as (keyof typeof TABS)[]).map((t) => (
          <button key={t} type="button" role="tab" aria-selected={tab === t} onClick={() => setTab(t)} className="seg-item">
            {TABS[t]}
          </button>
        ))}
      </div>
      {tab === 'applications' ? <Applications /> : <Admins />}
    </div>
  )
}
