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
  ScrollText,
  ShieldCheck,
  UserCheck,
  Users,
} from 'lucide-react'
import { Link, NavLink, Outlet } from 'react-router-dom'

import type { Role } from '../lib/api'
import { useAuth } from '../lib/auth'
import { Wordmark } from './ui'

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
    { to: '/app/applications', label: 'Заявки', icon: UserCheck },
    { to: '/app/audit', label: 'Журнал', icon: ScrollText },
    { to: '/app/graph', label: 'Граф', icon: Network },
  ],
}

const ROLE_LABEL: Record<Role, string> = {
  student: 'Школьник',
  counselor: 'Профориентолог',
  partner: 'Партнёр',
  admin: 'Администратор',
}

function initials(name: string) {
  return name
    .split(/\s+/)
    .slice(0, 2)
    .map((p) => p[0])
    .join('')
    .toUpperCase()
}

export default function AppShell() {
  const { user, logout } = useAuth()
  if (!user) return null
  const items = NAV[user.role]

  return (
    <div className="flex min-h-dvh flex-col bg-paper">
      <header className="sticky top-0 z-20 border-b border-line bg-white/95 supports-[backdrop-filter]:bg-white/80 supports-[backdrop-filter]:backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-4 px-4 sm:px-6 lg:px-10">
          <Link to="/app" aria-label="На главную" className="shrink-0">
            <Wordmark />
          </Link>
          <div className="flex min-w-0 items-center gap-2">
            <Link
              to="/app/profile"
              aria-label="Профиль и мои данные"
              className="hidden items-center gap-2.5 rounded-full bg-slate-100 py-1 pl-1 pr-4 transition-colors hover:bg-slate-200 sm:flex"
            >
              <span className="flex size-8 items-center justify-center rounded-full bg-white text-xs font-medium shadow-xs">
                {initials(user.full_name)}
              </span>
              <span className="leading-tight">
                <span className="block text-[0.8125rem] font-medium">{user.full_name}</span>
                <span className="block text-[0.6875rem] text-slate-500">{ROLE_LABEL[user.role]}</span>
              </span>
            </Link>
            <Link to="/app/profile" aria-label="Профиль и мои данные" className="min-w-0 text-right leading-tight sm:hidden">
              <p className="text-[0.6875rem] text-slate-500">{ROLE_LABEL[user.role]}</p>
              <p className="truncate text-sm font-medium">{user.full_name}</p>
            </Link>
            <button
              type="button"
              onClick={logout}
              className="btn btn-outline size-10 min-h-10 shrink-0 px-0"
              aria-label="Выйти"
              title="Выйти"
            >
              <LogOut className="size-4" aria-hidden />
            </button>
          </div>
        </div>
      </header>

      {/*
        Одна навигация на все экраны: на телефоне — панель снизу,
        на широком экране — вкладки по центру шапки.
      */}
      <nav
        aria-label="Основная навигация"
        className="safe-bottom fixed inset-x-0 bottom-0 z-30 border-t border-line bg-white md:inset-x-auto md:top-0 md:bottom-auto md:left-1/2 md:flex md:h-16 md:-translate-x-1/2 md:items-center md:border-0 md:bg-transparent md:pb-0"
      >
        <ul className="mx-auto flex max-w-md md:max-w-none md:gap-1">
          {items.map(({ to, label, icon: Icon }) => (
            <li key={to} className="flex-1 md:flex-none">
              <NavLink
                to={to}
                end
                className={({ isActive }) =>
                  clsx(
                    'flex min-h-14 flex-col items-center justify-center gap-0.5 text-[0.6875rem] font-medium transition-colors',
                    'md:min-h-9 md:flex-row md:gap-2 md:rounded-full md:px-4 md:text-sm',
                    isActive
                      ? 'text-slate-900 md:bg-slate-100'
                      : 'text-slate-400 hover:text-slate-900 md:text-slate-500',
                  )
                }
              >
                <Icon className="size-5 md:size-4" strokeWidth={1.75} aria-hidden />
                {label}
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>

      <main className="mx-auto w-full max-w-3xl flex-1 px-4 pt-8 pb-28 sm:px-6 md:pt-12 md:pb-20">
        <Outlet />
      </main>
    </div>
  )
}
