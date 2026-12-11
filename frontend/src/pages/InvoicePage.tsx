import { ArrowLeft } from 'lucide-react'
import type { ReactNode } from 'react'
import { Link, useParams } from 'react-router'

import type { Schemas } from '../api/client'
import { useInvoice } from '../api/hooks'
import { StatusBadge } from '../components/StatusBadge'
import { Loaded } from '../components/ui'
import { formatDay, formatIban, formatMoment, formatMoney, formatNumber } from '../lib/format'

export function InvoicePage() {
  const { id = '' } = useParams()
  const invoice = useInvoice(id)

  return (
    <>
      <Link
        to="/rechnungen"
        className="mb-4 inline-flex min-h-10 items-center gap-2 font-semibold text-link hover:underline"
      >
        <ArrowLeft size={18} aria-hidden />
        Alle Rechnungen
      </Link>
      <Loaded query={invoice}>{(data) => <InvoiceDetails invoice={data} />}</Loaded>
    </>
  )
}

function InvoiceDetails({ invoice }: { invoice: Schemas['InvoiceDetail'] }) {
  return (
    <>
      <div className="flex flex-wrap items-start justify-between gap-x-6 gap-y-3">
        <div>
          <h1 className="text-3xl font-bold">{invoice.supplier_name || 'Lieferant fehlt'}</h1>
          <p className="tabular mt-1 mb-2 text-lg text-muted">Rechnung {invoice.number || 'ohne Nummer'}</p>
          <StatusBadge status={invoice.status} label={invoice.status_label} />
        </div>
        <p className="tabular text-3xl font-bold">{formatMoney(invoice.gross_amount)}</p>
      </div>

      {invoice.is_overdue && (
        <Notice>Diese Rechnung ist seit dem {formatDay(invoice.due_date)} überfällig.</Notice>
      )}
      {invoice.is_discount_at_risk && (
        <Notice>
          Bis {formatDay(invoice.discount_until)} zahlen und {formatMoney(invoice.discount_amount)}{' '}
          Skonto sichern.
        </Notice>
      )}

      <div className="mt-8 grid gap-x-12 gap-y-10 lg:grid-cols-[1fr_18rem]">
        <div>
          <dl className="grid border-t border-line sm:grid-cols-2 sm:gap-x-10">
            <Row label="Rechnungsdatum">{formatDay(invoice.invoice_date)}</Row>
            <Row label="Fällig am">{formatDay(invoice.due_date)}</Row>
            <Row label="Skonto">
              {invoice.discount_percent
                ? `${formatNumber(invoice.discount_percent)} % bis ${formatDay(invoice.discount_until)}`
                : 'keins'}
            </Row>
            <Row label="Kostenstelle">{invoice.cost_center_label || 'fehlt'}</Row>
            <Row label="Erfasst von">{invoice.captured_by_name}</Row>
            <Row label="IBAN">{formatIban(invoice.iban ?? '')}</Row>
          </dl>

          <h2 className="mt-9 mb-3 text-xl font-bold">Positionen</h2>
          <ul className="border-t border-line">
            {invoice.lines.map((line) => (
              <li
                key={line.position}
                className="flex items-baseline justify-between gap-6 border-b border-line py-3"
              >
                <span>
                  {line.description}
                  <span className="tabular block text-sm text-muted">
                    {formatNumber(line.quantity)} × {formatMoney(line.unit_price)}
                  </span>
                </span>
                <span className="tabular whitespace-nowrap">{formatMoney(line.net_amount)}</span>
              </li>
            ))}
          </ul>
          <dl className="tabular mt-3 ml-auto max-w-xs">
            <Sum label="Netto" value={invoice.net_amount} />
            <Sum label="Umsatzsteuer" value={invoice.tax_amount} />
            <Sum label="Gesamt" value={invoice.gross_amount} strong />
          </dl>
        </div>

        <section>
          <h2 className="mb-4 text-xl font-bold">Verlauf</h2>
          <ol className="ml-1.5 border-l-2 border-line">
            {invoice.audit_entries.map((entry) => (
              <li key={entry.id} className="relative pb-6 pl-6 last:pb-0">
                <span
                  aria-hidden
                  className="absolute top-1.5 -left-[7px] size-3 rounded-full border-2 border-white bg-navy"
                />
                <p className="font-semibold">{entry.action_label}</p>
                <p className="tabular text-sm text-muted">
                  {entry.actor_name}, {formatMoment(entry.created_at)}
                </p>
                {entry.note && <p className="mt-1.5 rounded-lg bg-paper p-3">{entry.note}</p>}
              </li>
            ))}
          </ol>
        </section>
      </div>
    </>
  )
}

function Notice({ children }: { children: ReactNode }) {
  return (
    <p className="mt-5 rounded-lg border-l-4 border-check bg-check-tint p-4 text-lg font-bold text-check">
      {children}
    </p>
  )
}

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex items-baseline justify-between gap-4 border-b border-line py-2.5">
      <dt className="text-muted">{label}</dt>
      <dd className="tabular text-right font-semibold">{children}</dd>
    </div>
  )
}

function Sum({
  label,
  value,
  strong = false,
}: {
  label: string
  value: string | null | undefined
  strong?: boolean
}) {
  return (
    <div className={`flex justify-between gap-6 py-1 ${strong ? 'text-lg font-bold' : 'text-muted'}`}>
      <dt>{label}</dt>
      <dd>{formatMoney(value)}</dd>
    </div>
  )
}
