import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Download, FileSpreadsheet, RotateCcw } from 'lucide-react'
import { Link } from 'react-router'

import { api, type Schemas, unwrap } from '../api/client'
import { Button, Empty, ErrorNotice, Loaded, PageTitle } from '../components/ui'
import { formatMoment, formatMoney, plural } from '../lib/format'

type Format = Schemas['CreateExportRequest']['format']

function useExports() {
  return useQuery({ queryKey: ['exports'], queryFn: () => unwrap(api.GET('/api/exports/')) })
}

function useReady() {
  return useQuery({ queryKey: ['exports', 'ready'], queryFn: () => unwrap(api.GET('/api/exports/ready/')) })
}

function useExportMutation<T>(mutationFn: (input: T) => Promise<Schemas['Export']>) {
  const client = useQueryClient()
  return useMutation({
    mutationFn,
    onSuccess: (exported) => {
      for (const key of ['exports', 'invoices', 'overview']) void client.invalidateQueries({ queryKey: [key] })
      // Die Datei gleich herunterladen, wie man es von einem Export erwartet.
      window.location.assign(`/api/exports/${exported.id}/download/`)
    },
  })
}

export function ExportPage() {
  const ready = useReady()
  const exports = useExports()
  const create = useExportMutation((format: Format) => unwrap(api.POST('/api/exports/', { body: { format } })))
  const repeat = useExportMutation((id: number) =>
    unwrap(api.POST('/api/exports/{id}/repeat/', { params: { path: { id } } })),
  )

  return (
    <>
      <PageTitle>Export für den Steuerberater</PageTitle>
      <Loaded query={ready}>
        {(data) =>
          data.count === 0 ? (
            <Empty title="Nichts zu exportieren">
              Freigegebene Rechnungen erscheinen hier. Bereits exportierte finden Sie unten.
            </Empty>
          ) : (
            <section className="rounded-xl border border-line p-5">
              <p className="text-lg">
                <span className="font-bold">{plural(data.count, 'freigegebene Rechnung', 'freigegebene Rechnungen')}</span>{' '}
                über <span className="tabular font-bold">{formatMoney(data.total)}</span> sind bereit.
              </p>
              <p className="mt-1 text-muted">
                Sie bekommen eine ZIP-Datei mit der Buchungsliste und allen Belegen im Original. Danach sind die
                Rechnungen gesperrt.
              </p>
              <div className="mt-4 flex flex-wrap gap-3">
                <Button busy={create.isPending && create.variables === 'csv'} onClick={() => create.mutate('csv')}>
                  <FileSpreadsheet size={18} aria-hidden />
                  CSV mit Belegen (ZIP)
                </Button>
                <Button
                  variant="secondary"
                  disabled={!data.datev_ready}
                  busy={create.isPending && create.variables === 'datev'}
                  onClick={() => create.mutate('datev')}
                >
                  DATEV-Format (Beta)
                </Button>
              </div>
              <p className="mt-3 max-w-2xl text-sm text-muted">
                DATEV-Format (Beta): Der Buchungsstapel folgt der offiziellen Formatbeschreibung. Bis ein
                Steuerberater den Import bestätigt hat, prüfen Sie den ersten Import bitte gemeinsam. Die Buchungen
                sind nicht festgeschrieben.
              </p>
              {data.datev_settings_missing && (
                <p className="mt-3 font-semibold text-check">
                  Für das DATEV-Format fehlen Berater- und Mandantennummer. Die Administration trägt sie unter
                  Einstellungen ein.
                </p>
              )}
              {data.problems.length > 0 && (
                <div className="mt-3 text-check">
                  <p className="font-semibold">Für das DATEV-Format fehlt noch etwas:</p>
                  <ul className="mt-1 list-inside list-disc">
                    {data.problems.map((problem) => (
                      <li key={problem.invoice}>
                        <Link to={`/rechnungen/${problem.invoice}`} className="underline">
                          Rechnung {problem.number}
                        </Link>
                        : {problem.missing.join(', ')}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
              {create.error && <ErrorNotice error={create.error} />}
            </section>
          )
        }
      </Loaded>

      <section className="mt-10">
        <h2 className="mb-3 text-xl font-bold">Bisherige Exporte</h2>
        {repeat.error && <ErrorNotice error={repeat.error} />}
        <Loaded query={exports}>
          {(data) =>
            data.length === 0 ? (
              <Empty title="Noch kein Export" />
            ) : (
              <ul className="divide-y divide-line rounded-xl border border-line">
                {data.map((item) => (
                  <li key={item.id} className="grid gap-3 px-5 py-4 md:grid-cols-[1fr_auto] md:items-center">
                    <div>
                      <p className="font-semibold">
                        Export {item.number}, {item.format_label}
                        {item.repeat_of_number && (
                          <span className="ml-2 rounded-md bg-check-tint px-2 py-0.5 text-sm text-check">
                            Wiederholung von Export {item.repeat_of_number}
                          </span>
                        )}
                      </p>
                      <p className="tabular text-sm text-muted">
                        {formatMoment(item.created_at)}, {item.created_by_name},{' '}
                        {plural(item.invoice_count, 'Rechnung', 'Rechnungen')}, {formatMoney(item.total)}
                      </p>
                    </div>
                    <div className="flex flex-wrap gap-2">
                      <a
                        href={`/api/exports/${item.id}/download/`}
                        className="inline-flex min-h-11 items-center gap-2 rounded-lg border border-field px-4 font-semibold hover:bg-paper"
                      >
                        <Download size={17} aria-hidden />
                        Herunterladen
                      </a>
                      <Button variant="secondary" busy={repeat.isPending && repeat.variables === item.id} onClick={() => repeat.mutate(item.id)}>
                        <RotateCcw size={17} aria-hidden />
                        Erneut exportieren
                      </Button>
                    </div>
                  </li>
                ))}
              </ul>
            )
          }
        </Loaded>
      </section>
    </>
  )
}
