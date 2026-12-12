import { ArrowLeft, LoaderCircle, Send } from 'lucide-react'
import { type FormEvent, useMemo, useState } from 'react'
import { Link, useParams } from 'react-router'

import { useSuppliers } from '../api/hooks'
import {
  type FieldInfo,
  type InvoiceChanges,
  type InvoiceDetail,
  useAccounts,
  useCostCenters,
  useInvoice,
  useRejectInvoice,
  useSubmitInvoice,
  useUpdateInvoice,
} from '../api/invoices'
import { ApiError } from '../api/client'
import { type Decision, useDecide } from '../api/approvals'
import { ApprovalPanel } from '../components/ApprovalPanel'
import { ApprovalSteps } from '../components/ApprovalSteps'
import { Dialog } from '../components/Dialog'
import { DocumentViewer } from '../components/DocumentViewer'
import { Findings } from '../components/Findings'
import { FieldSource } from '../components/FieldSource'
import { StatusBadge } from '../components/StatusBadge'
import { Button, ErrorNotice, inputClass, Loaded } from '../components/ui'
import { formatDay, formatMoment, formatMoney, formatNumber } from '../lib/format'
import { amountInput, parseAmount } from '../lib/forms'

export function InvoicePage() {
  const { id = '' } = useParams()
  const invoice = useInvoice(id)

  return (
    <>
      <Link
        to="/rechnungen"
        className="mb-3 inline-flex min-h-10 items-center gap-2 font-semibold text-link hover:underline"
      >
        <ArrowLeft size={18} aria-hidden />
        Alle Rechnungen
      </Link>
      <Loaded query={invoice}>{(data) => <Review key={data.id} invoice={data} />}</Loaded>
    </>
  )
}

const AMOUNTS = new Set(['net_amount', 'tax_amount', 'gross_amount', 'discount_percent'])
const DATES = new Set(['invoice_date', 'service_date', 'due_date', 'discount_until'])

type Values = Record<string, string>

function initialValues(invoice: InvoiceDetail): Values {
  const values: Values = {
    cost_center: String(invoice.cost_center ?? ''),
    account: String(invoice.account ?? ''),
  }
  for (const field of invoice.fields) {
    let raw = (invoice as unknown as Record<string, string | null>)[field.name] ?? ''
    if (field.name === 'iban') raw = String(raw).replace(/(.{4})/g, '$1 ').trim()
    values[field.name] = AMOUNTS.has(field.name) ? amountInput(raw == null ? null : String(raw)) : String(raw ?? '')
  }
  return values
}

function Review({ invoice }: { invoice: InvoiceDetail }) {
  const [activeName, setActiveName] = useState<string | null>(null)
  const reading = invoice.status === 'received' || invoice.status === 'reading'
  const active = invoice.fields.find((field) => field.name === activeName)

  return (
    <div className="grid gap-x-10 gap-y-6 xl:grid-cols-[minmax(0,1.05fr)_minmax(0,1fr)]">
      <div className="order-2 xl:order-1">
        <div className="xl:sticky xl:top-20 xl:max-h-[calc(100dvh-6rem)] xl:overflow-y-auto xl:pr-1">
          <DocumentViewer invoice={invoice} active={active} />
        </div>
      </div>
      <div className="order-1 min-w-0 xl:order-2">
        <Header invoice={invoice} />
        {!reading && (
          <Findings
            findings={invoice.findings}
            onShowField={(name) => {
              setActiveName(name)
              document.getElementById(`feld-${name}`)?.focus()
            }}
          />
        )}
        {reading ? (
          <p role="status" className="mt-6 flex items-center gap-3 rounded-lg bg-tint p-4 font-semibold text-navy">
            <LoaderCircle size={20} className="animate-spin" aria-hidden />
            Die Rechnung wird gelesen. Das dauert nur einen Moment.
          </p>
        ) : invoice.can_edit ? (
          <ReviewForm invoice={invoice} onFocusField={setActiveName} />
        ) : (
          <ReadOnlyFields invoice={invoice} onFocusField={setActiveName} />
        )}
        {invoice.can_decide && <Decide invoice={invoice} />}
        <ApprovalSteps steps={invoice.approval_steps} />
        <Lines invoice={invoice} />
        <History invoice={invoice} />
      </div>
    </div>
  )
}

function Header({ invoice }: { invoice: InvoiceDetail }) {
  return (
    <div>
      <div className="flex flex-wrap items-start justify-between gap-x-6 gap-y-2">
        <div className="min-w-0">
          <h1 className="text-3xl font-bold break-words">{invoice.supplier_name || 'Neue Rechnung'}</h1>
          <p className="tabular mt-1 text-lg text-muted">
            {invoice.number ? `Rechnung ${invoice.number}` : 'Rechnungsnummer fehlt'}
          </p>
        </div>
        <p className="tabular text-3xl font-bold">{invoice.gross_amount ? formatMoney(invoice.gross_amount) : ''}</p>
      </div>
      <div className="mt-2">
        <StatusBadge status={invoice.status} label={invoice.status_label} />
      </div>
    </div>
  )
}

function FieldLabel({ field, htmlFor }: { field: FieldInfo; htmlFor: string }) {
  return (
    <div className="mb-1 flex items-center justify-between gap-2">
      <label htmlFor={htmlFor} className="font-semibold">
        {field.label}
        {field.required && <span className="sr-only"> (Pflichtfeld)</span>}
      </label>
      <FieldSource field={field} />
    </div>
  )
}

function ReviewForm({
  invoice,
  onFocusField,
}: {
  invoice: InvoiceDetail
  onFocusField: (name: string | null) => void
}) {
  const update = useUpdateInvoice(invoice.id)
  const submit = useSubmitInvoice(invoice.id)
  const suppliers = useSuppliers()
  const costCenters = useCostCenters()
  const accounts = useAccounts()
  const initial = useMemo(() => initialValues(invoice), [invoice])
  const [values, setValues] = useState(initial)
  const [invalid, setInvalid] = useState<Record<string, string>>({})
  const serverErrors = update.error instanceof ApiError ? update.error.fields : {}
  const dirty = Object.keys(values).some((key) => values[key] !== initial[key])
  const canSubmit = invoice.status === 'review' || invoice.status === 'query'
  const blocked = invoice.findings.some((finding) => finding.level === 'block')
  const [rejecting, setRejecting] = useState(false)

  const changes = (): InvoiceChanges | null => {
    const body: Record<string, string | null> = {}
    const problems: Record<string, string> = {}
    for (const [key, value] of Object.entries(values)) {
      if (value === initial[key]) continue
      if (AMOUNTS.has(key)) {
        const amount = parseAmount(value)
        if (amount === undefined) problems[key] = 'Bitte als Betrag eingeben, zum Beispiel 1.234,56.'
        else body[key] = amount
      } else {
        body[key] = value === '' && (DATES.has(key) || key === 'supplier' || key === 'cost_center' || key === 'account') ? null : value
      }
    }
    setInvalid(problems)
    return Object.keys(problems).length > 0 ? null : (body as InvoiceChanges)
  }

  const save = (event?: FormEvent) => {
    event?.preventDefault()
    const body = changes()
    if (body) update.mutate(body)
  }

  const saveAndSubmit = () => {
    const body = changes()
    if (!body) return
    if (dirty) update.mutate(body, { onSuccess: () => submit.mutate() })
    else submit.mutate()
  }

  const needsCheck = (name: string) =>
    invoice.fields.find((field) => field.name === name)?.status === 'check' && values[name] === initial[name]

  const bind = (name: string) => ({
    id: `feld-${name}`,
    value: values[name] ?? '',
    onFocus: () => onFocusField(name),
    onChange: (event: { target: { value: string } }) =>
      setValues((current) => ({ ...current, [name]: event.target.value })),
    'aria-invalid': Boolean(invalid[name] ?? serverErrors[name]) || undefined,
    className: `${inputClass} tabular ${needsCheck(name) ? 'border-2 border-check bg-check-tint/40' : ''}`,
  })

  const error = (name: string) => {
    const message = invalid[name] ?? serverErrors[name]
    return message ? (
      <span role="alert" className="mt-1 block text-sm font-medium text-stop">
        {message}
      </span>
    ) : null
  }

  return (
    <>
    <form onSubmit={save} className="mt-6" onKeyDown={(event) => {
      if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) {
        event.preventDefault()
        saveAndSubmit()
      }
    }}>
      <div className="grid gap-x-5 gap-y-4 sm:grid-cols-2">
        {invoice.fields.map((field) => (
          <div key={field.name} className={field.name === 'supplier' || field.name === 'iban' ? 'sm:col-span-2' : ''}>
            <FieldLabel field={field} htmlFor={`feld-${field.name}`} />
            {field.name === 'supplier' ? (
              <select {...bind('supplier')}>
                <option value="">Bitte wählen</option>
                {suppliers.data?.map((supplier) => (
                  <option key={supplier.id} value={supplier.id}>
                    {supplier.name}
                  </option>
                ))}
              </select>
            ) : DATES.has(field.name) ? (
              <input type="date" {...bind(field.name)} />
            ) : AMOUNTS.has(field.name) ? (
              <input inputMode="decimal" autoComplete="off" {...bind(field.name)} />
            ) : (
              <input autoComplete="off" {...bind(field.name)} />
            )}
            {error(field.name)}
          </div>
        ))}
        <div>
          <label htmlFor="feld-account" className="mb-1 block font-semibold">
            Konto
          </label>
          <select {...bind('account')} onFocus={() => onFocusField(null)}>
            <option value="">Bitte wählen</option>
            {accounts.data?.map((account) => (
              <option key={account.id} value={account.id}>
                {account.number} {account.name}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="feld-cost_center" className="mb-1 block font-semibold">
            Kostenstelle
          </label>
          <select {...bind('cost_center')} onFocus={() => onFocusField(null)}>
            <option value="">Keine</option>
            {costCenters.data?.map((center) => (
              <option key={center.id} value={center.id}>
                {center.number} {center.name}
              </option>
            ))}
          </select>
        </div>
      </div>

      {update.error && !(update.error instanceof ApiError && Object.keys(serverErrors).some((key) => key !== 'detail')) && (
        <ErrorNotice error={update.error} />
      )}
      {submit.error && <ErrorNotice error={submit.error} />}

      <div className="mt-6 flex flex-wrap items-center gap-3">
        {canSubmit && !blocked && (
          <Button onClick={saveAndSubmit} busy={submit.isPending || (update.isPending && !dirty)}>
            <Send size={18} aria-hidden />
            {dirty ? 'Speichern und zur Freigabe' : 'Zur Freigabe geben'}
          </Button>
        )}
        {canSubmit && (
          <Button variant="secondary" onClick={() => setRejecting(true)}>
            {blocked ? 'Als Dublette ablehnen' : 'Ablehnen'}
          </Button>
        )}
        <Button type="submit" variant="secondary" disabled={!dirty} busy={update.isPending}>
          Änderungen speichern
        </Button>
        <span className="hidden text-sm text-muted md:inline">Strg + Enter gibt zur Freigabe</span>
      </div>
      {!canSubmit && invoice.status !== 'exported' && (
        <p className="mt-3 text-sm text-muted">Wenn Sie etwas ändern, beginnt die Freigabe von vorn.</p>
      )}
    </form>
      {rejecting && (
        <RejectDialog invoice={invoice} suggestion={blocked ? 'Dublette' : ''} onClose={() => setRejecting(false)} />
      )}
    </>
  )
}

function ReadOnlyFields({
  invoice,
  onFocusField,
}: {
  invoice: InvoiceDetail
  onFocusField: (name: string | null) => void
}) {
  const values = initialValues(invoice)
  return (
    <dl className="mt-6 grid border-t border-line sm:grid-cols-2 sm:gap-x-8">
      {invoice.fields.map((field) => {
        const display =
          field.name === 'supplier'
            ? invoice.supplier_name
            : DATES.has(field.name)
              ? values[field.name] && formatDay(values[field.name])
              : field.name === 'discount_percent'
                ? values[field.name] && `${values[field.name]} %`
                : AMOUNTS.has(field.name)
                  ? values[field.name] && formatMoney(parseAmount(values[field.name] ?? '') ?? null)
                  : values[field.name]
        return (
          <div
            key={field.name}
            tabIndex={field.box ? 0 : undefined}
            onMouseEnter={() => onFocusField(field.name)}
            onFocus={() => onFocusField(field.name)}
            className="flex items-baseline justify-between gap-4 border-b border-line py-2.5 hover:bg-paper"
          >
            <dt className="text-muted">{field.label}</dt>
            <dd className="tabular text-right font-semibold break-all">{display || 'fehlt'}</dd>
          </div>
        )
      })}
      <div className="flex items-baseline justify-between gap-4 border-b border-line py-2.5">
        <dt className="text-muted">Konto</dt>
        <dd className="text-right font-semibold">{invoice.account_label || 'fehlt'}</dd>
      </div>
      <div className="flex items-baseline justify-between gap-4 border-b border-line py-2.5">
        <dt className="text-muted">Kostenstelle</dt>
        <dd className="text-right font-semibold">{invoice.cost_center_label || 'keine'}</dd>
      </div>
    </dl>
  )
}

function Lines({ invoice }: { invoice: InvoiceDetail }) {
  if (invoice.lines.length === 0) return null
  return (
    <section className="mt-9">
      <h2 className="mb-2 text-xl font-bold">Positionen</h2>
      <ul className="border-t border-line">
        {invoice.lines.map((line) => (
          <li key={line.position} className="flex items-baseline justify-between gap-6 border-b border-line py-3">
            <span>
              {line.description}
              <span className="tabular block text-sm text-muted">
                {formatNumber(line.quantity)} × {formatMoney(line.unit_price)}, {formatNumber(line.tax_rate)} % USt.
              </span>
            </span>
            <span className="tabular whitespace-nowrap">{formatMoney(line.net_amount)}</span>
          </li>
        ))}
      </ul>
    </section>
  )
}

function History({ invoice }: { invoice: InvoiceDetail }) {
  return (
    <section className="mt-9">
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
            <Changes changes={entry.changes} />
          </li>
        ))}
      </ol>
    </section>
  )
}

const LABELS: Record<string, string> = {
  supplier: 'Lieferant',
  cost_center: 'Kostenstelle',
  account: 'Konto',
  number: 'Rechnungsnummer',
  invoice_date: 'Rechnungsdatum',
  service_date: 'Leistungsdatum',
  due_date: 'Fällig am',
  net_amount: 'Netto',
  tax_amount: 'Umsatzsteuer',
  gross_amount: 'Brutto',
  discount_percent: 'Skonto in Prozent',
  discount_until: 'Skonto bis',
  iban: 'IBAN',
}

function Changes({ changes }: { changes: unknown }) {
  const entries = Object.entries((changes ?? {}) as Record<string, { old: unknown; new: unknown }>)
  if (entries.length === 0) return null
  const show = (value: unknown) => (value === null || value === '' ? 'leer' : String(value))
  return (
    <ul className="mt-1.5 text-sm">
      {entries.map(([name, change]) => (
        <li key={name} className="tabular">
          <span className="text-muted">{LABELS[name] ?? name}:</span> <s className="text-muted">{show(change.old)}</s>{' '}
          {show(change.new)}
        </li>
      ))}
    </ul>
  )
}

function RejectDialog({
  invoice,
  suggestion,
  onClose,
}: {
  invoice: InvoiceDetail
  suggestion: string
  onClose: () => void
}) {
  const reject = useRejectInvoice(invoice.id)
  const [reason, setReason] = useState(suggestion)
  const submit = (event: FormEvent) => {
    event.preventDefault()
    reject.mutate(reason, { onSuccess: onClose })
  }
  return (
    <Dialog title="Rechnung ablehnen" onClose={onClose}>
      <form onSubmit={submit} className="grid gap-4">
        <p>Die Rechnung wird nicht bezahlt. Der Grund steht im Verlauf.</p>
        <label className="block">
          <span className="mb-1 block font-semibold">Grund</span>
          <textarea
            required
            maxLength={500}
            rows={3}
            value={reason}
            onChange={(event) => setReason(event.target.value)}
            className={`${inputClass} py-2`}
          />
        </label>
        {reject.error && <ErrorNotice error={reject.error} />}
        <div className="flex flex-wrap justify-end gap-3">
          <Button variant="secondary" onClick={onClose}>
            Abbrechen
          </Button>
          <Button type="submit" busy={reject.isPending}>
            Ablehnen
          </Button>
        </div>
      </form>
    </Dialog>
  )
}

function Decide({ invoice }: { invoice: InvoiceDetail }) {
  const decide = useDecide(invoice.id)
  return (
    <ApprovalPanel
      supplier={invoice.supplier_name}
      amount={invoice.gross_amount}
      busy={decide.isPending}
      error={decide.error}
      onDecide={(decision: Decision, comment, done) => decide.mutate({ decision, comment }, { onSuccess: done })}
    />
  )
}
