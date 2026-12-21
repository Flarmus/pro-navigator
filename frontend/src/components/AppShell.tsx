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
    { to: '/app/users', label: 'Люди', icon: UserCheck },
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
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-4 px-4 sm:px-6 lg:px-10">
          <Link to="/app" aria-label="На главную" className="shrink-0">
            <Wordmark />
          </Link>
          {/* На широком экране вкладки стоят в потоке шапки и не наезжают на профиль */}
          <nav aria-label="Основная навигация" className="hidden min-w-0 flex-1 justify-center lg:flex">
            <NavItems items={items} />
          </nav>
          <div className="flex min-w-0 items-center gap-2 lg:shrink-0">
            <Link
              to="/app/profile"
              aria-label="Профиль и мои данные"
              title={`${user.full_name} · ${ROLE_LABEL[user.role]}`}
              className="hidden items-center gap-2.5 rounded-full bg-slate-100 p-1 transition-colors hover:bg-slate-200 sm:flex sm:pr-4 lg:pr-1 xl:pr-4"
            >
              <span className="flex size-8 items-center justify-center rounded-full bg-white text-xs font-medium shadow-xs">
                {initials(user.full_name)}
              </span>
              {/* На lg рядом с вкладками остаётся только аватар, имя — с xl */}
              <span className="min-w-0 leading-tight lg:hidden xl:block">
                <span className="block max-w-[11rem] truncate text-[0.8125rem] font-medium xl:max-w-[16rem]">
                  {user.full_name}
                </span>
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

      {/* На телефоне и планшете — панель снизу */}
      <nav
        aria-label="Основная навигация"
        className="safe-bottom fixed inset-x-0 bottom-0 z-30 border-t border-line bg-white lg:hidden"
      >
        <NavItems items={items} />
      </nav>

      <main className="mx-auto w-full max-w-3xl flex-1 px-4 pt-8 pb-28 sm:px-6 md:pt-12 lg:pb-20">
        <Outlet />
      </main>
    </div>
  )
}

function NavItems({ items }: { items: (typeof NAV)[Role] }) {
  return (
    <ul className="mx-auto flex max-w-md lg:mx-0 lg:max-w-none lg:gap-1">
      {items.map(({ to, label, icon: Icon }) => (
        <li key={to} className="flex-1 lg:flex-none">
          <NavLink
            to={to}
            end
            className={({ isActive }) =>
              clsx(
                'flex min-h-14 flex-col items-center justify-center gap-0.5 text-[0.6875rem] font-medium whitespace-nowrap transition-colors',
                'lg:min-h-9 lg:flex-row lg:gap-2 lg:rounded-full lg:px-3.5 lg:text-sm',
                isActive
                  ? 'text-slate-900 lg:bg-slate-100'
                  : 'text-slate-400 hover:text-slate-900 lg:text-slate-500',
              )
            }
          >
            <Icon className="size-5 lg:size-4" strokeWidth={1.75} aria-hidden />
            {label}
          </NavLink>
        </li>
      ))}
    </ul>
  )
}
