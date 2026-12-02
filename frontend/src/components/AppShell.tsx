import { clsx } from 'clsx'
import {
  Building2,
  ClipboardCheck,
  Compass,
  FileUp,
  LogOut,
  Map,
  MessageSquareText,
  Network,
  ShieldCheck,
  Users,
} from 'lucide-react'
import { NavLink, Outlet } from 'react-router-dom'

import type { Role } from '../lib/api'
import { useAuth } from '../lib/auth'

const NAV: Record<Role, { to: string; label: string; icon: typeof Compass }[]> = {
  student: [
    { to: '/app', label: 'Гипотезы', icon: Compass },
    { to: '/app/routes', label: 'Маршруты', icon: Map },
    { to: '/app/assistant', label: 'Вопрос', icon: MessageSquareText },
  ],
  counselor: [
    { to: '/app', label: 'Ученики', icon: Users },
    { to: '/app/graph', label: 'Граф', icon: Network },
  ],
  partner: [
    { to: '/app', label: 'События', icon: Building2 },
    { to: '/app/import', label: 'Импорт', icon: FileUp },
    { to: '/app/graph', label: 'Граф', icon: Network },
  ],
  admin: [
    { to: '/app', label: 'Качество', icon: ShieldCheck },
    { to: '/app/moderation', label: 'Модерация', icon: ClipboardCheck },
    { to: '/app/graph', label: 'Граф', icon: Network },
  ],
}

const ROLE_LABEL: Record<Role, string> = {
  student: 'Школьник',
  counselor: 'Профориентолог',
  partner: 'Партнёр',
  admin: 'Администратор',
}

export default function AppShell() {
  const { user, logout } = useAuth()
  if (!user) return null
  const items = NAV[user.role]

  return (
    <div className="mx-auto flex min-h-dvh max-w-3xl flex-col">
      <header className="sticky top-0 z-10 flex items-center justify-between border-b border-slate-200 bg-white/90 px-4 py-3 backdrop-blur dark:border-slate-800 dark:bg-slate-950/90">
        <div>
          <p className="text-xs text-slate-500">{ROLE_LABEL[user.role]}</p>
          <p className="font-semibold">{user.full_name}</p>
        </div>
        <button
          type="button"
          onClick={logout}
          className="flex size-11 items-center justify-center rounded-xl text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-900"
          aria-label="Выйти"
        >
          <LogOut className="size-5" aria-hidden />
        </button>
      </header>

      <main className="flex-1 px-4 py-5 pb-24">
        <Outlet />
      </main>

      <nav
        aria-label="Основная навигация"
        className="safe-bottom fixed inset-x-0 bottom-0 z-10 border-t border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-950"
      >
        <ul className="mx-auto flex max-w-3xl">
          {items.map(({ to, label, icon: Icon }) => (
            <li key={to} className="flex-1">
              <NavLink
                to={to}
                end
                className={({ isActive }) =>
                  clsx(
                    'flex min-h-14 flex-col items-center justify-center gap-0.5 text-xs',
                    isActive ? 'text-brand-700 dark:text-brand-500' : 'text-slate-500',
                  )
                }
              >
                <Icon className="size-5" aria-hidden />
                {label}
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>
    </div>
  )
}
