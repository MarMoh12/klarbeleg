import { CircleCheck } from 'lucide-react'
import { useParams } from 'react-router'

import { type ApprovalLink, type Decision, useApprovalLink, useDecideByLink } from '../api/approvals'
import { ApprovalPanel } from '../components/ApprovalPanel'
import { ApprovalSteps } from '../components/ApprovalSteps'
import { Findings } from '../components/Findings'
import { StatusBadge } from '../components/StatusBadge'
import { Loading, Logo } from '../components/ui'
import { formatDay, formatIban, formatMoney, formatNumber } from '../lib/format'

/** Freigabe aus der Mail heraus, ohne Anmeldung, für das Handy gemacht. */
export function ApprovalLinkPage() {
  const { token = '' } = useParams()
  const link = useApprovalLink(token)

  return (
    <div className="min-h-dvh bg-paper">
      <header className="border-b border-line bg-white px-4 py-3">
        <Logo />
      </header>
      <main className="mx-auto max-w-2xl px-4 py-6">
        {link.data ? (
          <Approval token={token} data={link.data} />
        ) : link.error ? (
          <div role="alert" className="rounded-xl bg-white p-6">
            <h1 className="text-2xl font-bold">Dieser Link gilt nicht mehr</h1>
            <p className="mt-2">
              Über die Rechnung wurde schon entschieden, oder der Link ist älter als sieben Tage. Melden Sie sich
              an, um alle offenen Freigaben zu sehen.
            </p>
          </div>
        ) : (
          <Loading />
        )}
      </main>
    </div>
  )
}

function Approval({ token, data }: { token: string; data: ApprovalLink }) {
  const decide = useDecideByLink(token)
  const invoice = data.invoice
  const onDecide = (decision: Decision, comment: string, done: () => void) =>
    decide.mutate({ decision, comment }, { onSuccess: done })

  return (
    <>
      <p className="text-muted">Freigabe für {data.approver_name}</p>
      <h1 className="mt-1 text-2xl font-bold break-words">{invoice.supplier_name}</h1>
      <p className="tabular text-muted">Rechnung {invoice.number}</p>
      <p className="tabular mt-3 text-4xl font-bold">{formatMoney(invoice.gross_amount)}</p>
      <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1">
        <StatusBadge status={invoice.status} label={invoice.status_label} />
        <span className="tabular text-muted">fällig {formatDay(invoice.due_date)}</span>
      </div>

      <Findings findings={data.findings} onShowField={() => undefined} showLinks={false} />

      {data.is_open ? (
        <ApprovalPanel
          supplier={invoice.supplier_name}
          amount={invoice.gross_amount}
          busy={decide.isPending}
          error={decide.error}
          onDecide={onDecide}
        />
      ) : (
        <p role="status" className="mt-6 flex items-center gap-3 rounded-xl bg-white p-4 text-lg font-semibold">
          <CircleCheck size={24} className="shrink-0 text-ok" aria-hidden />
          Ihre Entscheidung ist gespeichert: {data.step_status_label}.
        </p>
      )}

      <dl className="mt-6 grid rounded-xl bg-white px-4">
        {[
          ['Netto', formatMoney(data.net_amount)],
          ['Umsatzsteuer', formatMoney(data.tax_amount)],
          ['Skonto', invoice.discount_amount ? `${formatMoney(invoice.discount_amount)} bis ${formatDay(invoice.discount_until)}` : 'keins'],
          ['Kostenstelle', invoice.cost_center_label || 'keine'],
          ['IBAN', formatIban(data.iban)],
        ].map(([label, value]) => (
          <div key={label} className="flex justify-between gap-4 border-b border-line py-3 last:border-0">
            <dt className="text-muted">{label}</dt>
            <dd className="tabular text-right font-semibold break-all">{value}</dd>
          </div>
        ))}
      </dl>

      <ul className="mt-4 rounded-xl bg-white px-4">
        {data.lines.map((line) => (
          <li key={line.position} className="flex justify-between gap-4 border-b border-line py-3 last:border-0">
            <span>
              {line.description}
              <span className="tabular block text-sm text-muted">
                {formatNumber(line.quantity)} × {formatMoney(line.unit_price)}
              </span>
            </span>
            <span className="tabular">{formatMoney(line.net_amount)}</span>
          </li>
        ))}
      </ul>

      <ApprovalSteps steps={data.steps} />

      {data.page_count > 0 && (
        <section className="mt-9">
          <h2 className="mb-3 text-xl font-bold">Beleg</h2>
          <div className="grid gap-3">
            {data.page_sizes.map(([width = 595, height = 842], index) => (
              <img
                key={index}
                src={`/api/approvals/link/${token}/pages/${index + 1}/`}
                alt={`Seite ${index + 1} der Rechnung`}
                className="w-full rounded-md bg-white shadow-sm"
                style={{ aspectRatio: `${width} / ${height}` }}
              />
            ))}
          </div>
        </section>
      )}
    </>
  )
}
