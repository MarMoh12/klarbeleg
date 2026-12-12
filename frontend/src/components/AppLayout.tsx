import {
  Building2,
  CircleCheckBig,
  Ellipsis,
  FileOutput,
  FileText,
  Gauge,
  LogOut,
  type LucideIcon,
  Mail,
  Settings,
  Users,
} from 'lucide-react'
import { Link, NavLink, Outlet } from 'react-router'

import type { Session } from '../api/client'
import { useLogout } from '../api/hooks'
import { DemoBar } from './DemoBar'
import { Logo, PageTitle } from './ui'

type Item = [path: string, label: string, icon: LucideIcon]

/** Menüpunkte je nach Rolle und Betriebsart. Was jemand nicht darf, sieht er auch nicht. */
export function navigation(session: Session): Item[] {
  const role = session.user?.role
  const items: Item[] = [
    ['/uebersicht', 'Übersicht', Gauge],
    ['/rechnungen', 'Rechnungen', FileText],
  ]
  if (role === 'approver' || role === 'admin') items.push(['/freigaben', 'Freigaben', CircleCheckBig])
  if (role === 'accounting' || role === 'admin') items.push(['/export', 'Export', FileOutput])
  if (session.workspace?.is_demo) items.push(['/postausgang', 'Postausgang', Mail])
  items.push(['/lieferanten', 'Lieferanten', Building2])
  if (role === 'admin') {
    items.push(['/benutzer', 'Benutzer', Users], ['/einstellungen', 'Einstellungen', Settings])
  }
  return items
}

const MOBILE_ITEMS = 4

export function AppLayout({ session }: { session: Session }) {
  const logout = useLogout()
  const isDemo = session.workspace?.is_demo ?? false
  const items = navigation(session)
  const mobile = items.length > MOBILE_ITEMS + 1 ? items.slice(0, MOBILE_ITEMS) : items

  return (
    <div className="flex min-h-dvh flex-col">
      <a
        href="#inhalt"
        className="sr-only focus:not-sr-only focus:absolute focus:z-30 focus:bg-white focus:p-3"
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
          <Outlet />
        </main>
      </div>

      <nav
        aria-label="Hauptmenü"
        className="fixed inset-x-0 bottom-0 z-10 flex border-t border-line bg-white pb-[env(safe-area-inset-bottom)] md:hidden"
      >
        {mobile.map(([to, label, Icon]) => (
          <NavLink key={to} to={to} className={MOBILE_LINK}>
            <Icon size={21} aria-hidden />
            {label}
          </NavLink>
        ))}
        {(mobile.length < items.length || !isDemo) && (
          <NavLink to="/mehr" className={MOBILE_LINK}>
            <Ellipsis size={21} aria-hidden />
            Mehr
          </NavLink>
        )}
      </nav>
    </div>
  )
}

const MOBILE_LINK =
  'flex min-h-16 min-w-0 flex-1 flex-col items-center justify-center gap-1 text-xs font-semibold text-muted aria-[current=page]:text-navy'

/** Weitere Menüpunkte am Handy. */
export function MorePage({ session }: { session: Session }) {
  const logout = useLogout()
  const rest = navigation(session).slice(MOBILE_ITEMS)
  return (
    <>
      <PageTitle>Mehr</PageTitle>
      <ul className="divide-y divide-line rounded-xl border border-line">
        {rest.map(([to, label, Icon]) => (
          <li key={to}>
            <Link to={to} className="flex min-h-14 items-center gap-3 px-4 font-semibold">
              <Icon size={20} className="text-muted" aria-hidden />
              {label}
            </Link>
          </li>
        ))}
        {!session.workspace?.is_demo && (
          <li>
            <button
              type="button"
              onClick={() => logout.mutate()}
              className="flex min-h-14 w-full items-center gap-3 px-4 font-semibold text-link"
            >
              <LogOut size={20} aria-hidden />
              Abmelden
            </button>
          </li>
        )}
      </ul>
    </>
  )
}
