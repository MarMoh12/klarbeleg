import { Link } from 'react-router'

import type { Role, Schemas } from '../api/client'
import { useOverview } from '../api/hooks'
import { InvoiceRows } from '../components/InvoiceRows'
import { Empty, Loaded } from '../components/ui'
import { formatMoney, parseDay, plural } from '../lib/format'

const TASKS: Record<Role, [string, string, string]> = {
  accounting: [
    'Rechnung wartet auf Ihre Prüfung',
    'Rechnungen warten auf Ihre Prüfung',
    'Alles geprüft. Es wartet keine Rechnung auf Sie.',
  ],
  approver: [
    'Rechnung wartet auf Freigabe',
    'Rechnungen warten auf Freigabe',
    'Alles erledigt. Es wartet keine Freigabe.',
  ],
  admin: [
    'Rechnung ist in Arbeit',
    'Rechnungen sind in Arbeit',
    'Alles erledigt. Es ist keine Rechnung in Arbeit.',
  ],
}

export function OverviewPage({ user }: { user: Schemas['User'] }) {
  const overview = useOverview()
  const [one, many, none] = TASKS[user.role]

  return (
    <>
      <h1 className="mb-6 text-3xl font-bold">Guten Tag, {user.full_name}</h1>
      <Loaded query={overview}>
        {(data) => (
          <>
            <div className="grid gap-4 lg:grid-cols-[1fr_1.15fr]">
              <div className="grid divide-y divide-line rounded-xl border border-line">
                <FigureLink
                  to="discount"
                  label="Skonto in Gefahr"
                  figure={data.discount}
                  hint="noch 5 Tage oder weniger"
                  urgent={data.discount.count > 0}
                />
                <FigureLink
                  to="overdue"
                  label="Überfällig"
                  figure={data.overdue}
                  hint="Zahlungsfrist vorbei"
                  urgent={data.overdue.count > 0}
                />
                <FigureLink
                  to="open"
                  label="Offen insgesamt"
                  figure={data.open}
                  hint="noch nicht an den Steuerberater übergeben"
                />
              </div>
              <Upcoming data={data} />
            </div>

            <section className="mt-10">
              <div className="mb-4 flex flex-wrap items-baseline justify-between gap-2">
                <h2 className="text-xl font-bold">
                  {data.task_count === 0 ? 'Ihre Aufgaben' : plural(data.task_count, one, many)}
                </h2>
                <Link
                  to={user.role === 'approver' ? '/freigaben' : '/rechnungen'}
                  className="font-semibold text-link hover:underline"
                >
                  {user.role === 'approver' ? 'Alle Freigaben' : 'Alle Rechnungen'}
                </Link>
              </div>
              {data.tasks.length > 0 ? <InvoiceRows invoices={data.tasks} /> : <Empty title={none} />}
            </section>
          </>
        )}
      </Loaded>
    </>
  )
}

function FigureLink({
  to,
  label,
  figure,
  hint,
  urgent = false,
}: {
  to: string
  label: string
  figure: Schemas['Figure']
  hint: string
  urgent?: boolean
}) {
  return (
    <Link
      to={`/rechnungen?filter=${to}`}
      className="flex items-center justify-between gap-4 px-5 py-4 first:rounded-t-xl last:rounded-b-xl hover:bg-paper"
    >
      <span>
        <span className="block font-semibold">{label}</span>
        <span className="block text-sm text-muted">
          {plural(figure.count, 'Rechnung', 'Rechnungen')}, {hint}
        </span>
      </span>
      <span
        className={`tabular rounded-md text-xl font-bold whitespace-nowrap ${urgent ? 'bg-check-tint px-2 py-0.5 text-check' : ''}`}
      >
        {formatMoney(figure.total)}
      </span>
    </Link>
  )
}

const DAYS = 15

/** Was in den nächsten zwei Wochen zu zahlen ist, Tag für Tag. */
function Upcoming({ data }: { data: Schemas['Overview'] }) {
  const byDate = new Map(data.due_days.map((day) => [day.date, day]))
  const max = Math.max(1, ...data.due_days.map((day) => Number(day.total)))
  const days = Array.from({ length: DAYS }, (_, offset) => {
    const date = parseDay(data.today)
    date.setDate(date.getDate() + offset)
    return { date, due: byDate.get(date.toLocaleDateString('sv-SE')) }
  })

  return (
    <section className="flex flex-col rounded-xl border border-line p-5">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4">
        <h2 className="font-semibold">In den nächsten 14 Tagen fällig</h2>
        <Link
          to="/rechnungen?filter=upcoming"
          className="tabular text-xl font-bold text-link hover:underline"
        >
          {formatMoney(data.upcoming.total)}
        </Link>
      </div>
      <ol className="mt-5 grid min-h-36 grow grid-cols-15 gap-1">
        {days.map(({ date, due }, index) => (
          <li
            key={date.toISOString()}
            className="flex flex-col justify-end text-center"
            title={due ? `${date.toLocaleDateString('de-DE')}: ${formatMoney(due.total)}` : undefined}
          >
            {due ? (
              <span
                className="rounded-t bg-link"
                style={{ height: `${Math.max(4, (Number(due.total) / max) * 100)}%` }}
              >
                <span className="sr-only">
                  {date.toLocaleDateString('de-DE')}: {formatMoney(due.total)}
                </span>
              </span>
            ) : null}
            <span
              aria-hidden
              className={`tabular border-t border-field pt-1 text-xs ${index === 0 ? 'font-bold' : 'text-muted'}`}
            >
              {date.getDate()}.
            </span>
          </li>
        ))}
      </ol>
      <p className="mt-1 text-xs font-bold">Heute</p>
    </section>
  )
}
