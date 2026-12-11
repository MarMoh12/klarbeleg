import { Building2, FileText, Gauge, LogOut, type LucideIcon, Users } from 'lucide-react'
import { NavLink, Outlet } from 'react-router'

import type { Session } from '../api/client'
import { useLogout } from '../api/hooks'
import { DemoBar } from './DemoBar'
import { Logo } from './ui'

const NAVIGATION: [string, string, LucideIcon][] = [
  ['/uebersicht', 'Übersicht', Gauge],
  ['/rechnungen', 'Rechnungen', FileText],
  ['/lieferanten', 'Lieferanten', Building2],
]

export function AppLayout({ session }: { session: Session }) {
  const logout = useLogout()
  const isDemo = session.workspace?.is_demo ?? false
  const items: typeof NAVIGATION =
    session.user?.role === 'admin' ? [...NAVIGATION, ['/benutzer', 'Benutzer', Users]] : NAVIGATION

  return (
    <div className="flex min-h-dvh flex-col">
      <a
        href="#inhalt"
        className="sr-only focus:not-sr-only focus:absolute focus:z-20 focus:bg-white focus:p-3"
      >
        Zum Inhalt springen
      </a>
      {isDemo && <DemoBar session={session} />}
      <div className="flex grow">
        <aside
          className={`sticky hidden w-56 shrink-0 flex-col border-r border-line bg-paper p-4 md:flex ${isDemo ? 'top-13 h-[calc(100dvh-3.25rem)]' : 'top-0 h-dvh'}`}
        >
          <NavLink to="/uebersicht" className="rounded-md px-2 py-2">
            <Logo />
          </NavLink>
          <nav aria-label="Hauptmenü" className="mt-6 grid gap-1">
            {items.map(([to, label, Icon]) => (
              <NavLink
                key={to}
                to={to}
                className="flex min-h-11 items-center gap-3 rounded-lg px-3 font-semibold text-muted hover:bg-white aria-[current=page]:bg-white aria-[current=page]:text-navy aria-[current=page]:shadow-sm"
              >
                <Icon size={19} aria-hidden />
                {label}
              </NavLink>
            ))}
          </nav>
          <div className="mt-auto px-2 text-sm">
            <p className="font-semibold">{session.user?.full_name}</p>
            <p className="text-muted">{session.workspace?.name}</p>
            {!isDemo && (
              <button
                type="button"
                onClick={() => logout.mutate()}
                className="mt-2 inline-flex min-h-10 items-center gap-2 font-semibold text-link hover:underline"
              >
                <LogOut size={16} aria-hidden />
                Abmelden
              </button>
            )}
          </div>
        </aside>

        <main
          id="inhalt"
          className="w-full min-w-0 max-w-7xl px-4 pt-6 pb-28 md:px-8 md:pt-9 md:pb-12 lg:px-10"
        >
          {!isDemo && (
            <button
              type="button"
              onClick={() => logout.mutate()}
              className="mb-2 font-semibold text-link md:hidden"
            >
              Abmelden
            </button>
          )}
          <Outlet />
        </main>
      </div>

      <nav
        aria-label="Hauptmenü"
        className="fixed inset-x-0 bottom-0 z-10 flex border-t border-line bg-white pb-[env(safe-area-inset-bottom)] md:hidden"
      >
        {items.map(([to, label, Icon]) => (
          <NavLink
            key={to}
            to={to}
            className="flex min-h-16 flex-1 flex-col items-center justify-center gap-1 text-xs font-semibold text-muted aria-[current=page]:text-navy"
          >
            <Icon size={21} aria-hidden />
            {label}
          </NavLink>
        ))}
      </nav>
    </div>
  )
}
