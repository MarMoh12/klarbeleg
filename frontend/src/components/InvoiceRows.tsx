import { Link } from 'react-router'

import type { InvoiceListItem } from '../api/client'
import { formatDay, formatMoney } from '../lib/format'
import { StatusBadge } from './StatusBadge'

const COLUMNS = 'lg:grid-cols-[minmax(0,1fr)_7rem_8.5rem_12.5rem_6.5rem]'

/** Liste von Rechnungen: am Rechner als Tabelle, am Handy als gestapelte Zeilen. */
export function InvoiceRows({ invoices }: { invoices: InvoiceListItem[] }) {
  return (
    <div className="overflow-hidden rounded-xl border border-line bg-white">
      <div
        aria-hidden
        className={`hidden gap-4 border-b border-line bg-paper px-5 py-2.5 text-sm font-semibold text-muted lg:grid ${COLUMNS}`}
      >
        <span>Lieferant</span>
        <span>Rechnung</span>
        <span>Status</span>
        <span>Frist</span>
        <span className="text-right">Betrag</span>
      </div>
      <ul className="divide-y divide-line">
        {invoices.map((invoice) => (
          <li key={invoice.id}>
            <Link
              to={`/rechnungen/${invoice.id}`}
              className={`grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-4 gap-y-1.5 px-4 py-3.5 -outline-offset-2 hover:bg-paper lg:px-5 ${COLUMNS}`}
            >
              <span className="truncate font-semibold">
                {invoice.supplier_name || 'Lieferant fehlt'}
              </span>
              <span className="tabular order-3 text-muted lg:order-none">
                {invoice.number || 'Nummer fehlt'}
              </span>
              <span className="order-4 justify-self-end lg:order-none lg:justify-self-start">
                <StatusBadge status={invoice.status} label={invoice.status_label} />
              </span>
              <span className="order-5 col-span-2 lg:order-none lg:col-span-1">
                <Deadline invoice={invoice} />
              </span>
              <span className="tabular order-2 text-right font-semibold lg:order-none">
                {formatMoney(invoice.gross_amount)}
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </div>
  )
}

function Deadline({ invoice }: { invoice: InvoiceListItem }) {
  if (invoice.is_overdue) {
    return (
      <span className="tabular font-semibold text-check">
        Überfällig seit {formatDay(invoice.due_date)}
      </span>
    )
  }
  if (invoice.is_discount_at_risk) {
    return (
      <span className="tabular font-semibold text-check">
        {formatMoney(invoice.discount_amount)} Skonto bis {shortDay(invoice.discount_until)}
      </span>
    )
  }
  return <span className="tabular text-muted">Fällig {formatDay(invoice.due_date)}</span>
}

const shortDay = (value: string | null | undefined) => formatDay(value).slice(0, 6)
