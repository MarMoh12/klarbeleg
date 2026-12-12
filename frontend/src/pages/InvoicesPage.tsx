import { Search } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router'

import { type InvoiceFilter, useInvoices } from '../api/hooks'
import { InvoiceRows } from '../components/InvoiceRows'
import { UploadZone } from '../components/UploadZone'
import { Button, Empty, inputClass, Loaded, PageTitle } from '../components/ui'
import { plural } from '../lib/format'

const FILTERS: [InvoiceFilter, string][] = [
  ['all', 'Alle'],
  ['review', 'Zu prüfen'],
  ['in_approval', 'In Freigabe'],
  ['query', 'Rückfrage'],
  ['approved', 'Freigegeben'],
  ['exported', 'Exportiert'],
  ['rejected', 'Abgelehnt'],
  ['overdue', 'Überfällig'],
  ['discount', 'Skonto in Gefahr'],
  ['upcoming', 'Bald fällig'],
  ['open', 'Offen'],
]

const PAGE_SIZE = 50

export function InvoicesPage({
  canCapture,
  demo,
  aiEnabled,
}: {
  canCapture: boolean
  demo: boolean
  aiEnabled: boolean
}) {
  const [params, setParams] = useSearchParams()
  const filter = FILTERS.find(([key]) => key === params.get('filter'))?.[0] ?? 'all'
  const search = params.get('suche') ?? ''
  const page = Math.max(1, Number(params.get('seite')) || 1)
  const invoices = useInvoices({ filter, search, page })

  const update = (changes: Record<string, string>) =>
    setParams(
      (current) => {
        for (const [key, value] of Object.entries(changes)) {
          if (value) current.set(key, value)
          else current.delete(key)
        }
        return current
      },
      { replace: true },
    )

  return (
    <>
      <PageTitle>Rechnungen</PageTitle>
      {canCapture && <UploadZone demo={demo} aiEnabled={aiEnabled} />}
      <div className="mb-5 grid gap-3 sm:grid-cols-[15rem_1fr]">
        <label>
          <span className="sr-only">Filter</span>
          <select
            value={filter}
            onChange={(event) => update({ filter: event.target.value, seite: '' })}
            className={`${inputClass} font-semibold`}
          >
            {FILTERS.map(([key, label]) => (
              <option key={key} value={key}>
                {label}
              </option>
            ))}
          </select>
        </label>
        <SearchBox value={search} onChange={(text) => update({ suche: text, seite: '' })} />
      </div>

      <Loaded query={invoices}>
        {(data) =>
          data.results.length === 0 ? (
            <Empty title="Keine Rechnung gefunden">
              {(filter !== 'all' || search) && (
                <button
                  type="button"
                  onClick={() => update({ filter: '', suche: '', seite: '' })}
                  className="font-semibold text-link underline"
                >
                  Filter und Suche aufheben
                </button>
              )}
            </Empty>
          ) : (
            <>
              <p role="status" className="mb-2 text-sm text-muted">
                {plural(data.count, 'Rechnung', 'Rechnungen')}
              </p>
              <InvoiceRows invoices={data.results} />
              {data.count > PAGE_SIZE && (
                <div className="mt-5 flex items-center justify-between">
                  <Button
                    variant="secondary"
                    disabled={!data.previous}
                    onClick={() => update({ seite: String(page - 1) })}
                  >
                    Neuere
                  </Button>
                  <span className="text-muted">
                    Seite {page} von {Math.ceil(data.count / PAGE_SIZE)}
                  </span>
                  <Button
                    variant="secondary"
                    disabled={!data.next}
                    onClick={() => update({ seite: String(page + 1) })}
                  >
                    Ältere
                  </Button>
                </div>
              )}
            </>
          )
        }
      </Loaded>
    </>
  )
}

function SearchBox({ value, onChange }: { value: string; onChange: (text: string) => void }) {
  const [text, setText] = useState(value)

  // Erst suchen, wenn kurz nicht getippt wurde.
  useEffect(() => {
    if (text.trim() === value) return
    const timer = setTimeout(() => onChange(text.trim()), 300)
    return () => clearTimeout(timer)
  })

  return (
    <label className="relative">
      <span className="sr-only">Suchen</span>
      <Search size={18} className="absolute top-3.5 left-3 text-muted" aria-hidden />
      <input
        type="search"
        value={text}
        placeholder="Lieferant oder Rechnungsnummer"
        onChange={(event) => setText(event.target.value)}
        className={`${inputClass} pl-10`}
      />
    </label>
  )
}
