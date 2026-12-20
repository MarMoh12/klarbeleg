import { Camera, FileUp, LoaderCircle, Upload } from 'lucide-react'
import { type DragEvent, useRef, useState } from 'react'
import { useNavigate } from 'react-router'

import { type SampleKey, useSample, useUpload } from '../api/invoices'
import { ErrorNotice } from './ui'

const SAMPLES: [SampleKey, string, string][] = [
  ['einvoice', 'E-Rechnung', 'wird exakt gelesen, ohne Abtippen'],
  ['discount', 'Skonto läuft ab', 'ein normales PDF'],
  ['duplicate', 'Doppelte Rechnung', 'kam schon einmal'],
  ['fraud', 'Geänderte IBAN', 'ein möglicher Betrugsversuch'],
]

export function UploadZone({ demo, aiEnabled }: { demo: boolean; aiEnabled: boolean }) {
  const navigate = useNavigate()
  const upload = useUpload()
  const sample = useSample()
  const fileInput = useRef<HTMLInputElement>(null)
  const cameraInput = useRef<HTMLInputElement>(null)
  const [dragging, setDragging] = useState(false)
  const busy = upload.isPending || sample.isPending

  const send = (list: FileList | null) => {
    const files = Array.from(list ?? [])
    if (files.length === 0) return
    upload.mutate(files, {
      onSuccess: (results) => {
        const created = results.filter((result) => result.invoice)
        const [only] = created
        if (created.length === 1 && results.length === 1 && only?.invoice) {
          void navigate(`/rechnungen/${only.invoice}`)
        }
      },
    })
  }

  const drop = (event: DragEvent) => {
    event.preventDefault()
    setDragging(false)
    send(event.dataTransfer.files)
  }

  const failed = upload.data?.filter((result) => result.error) ?? []
  const added = upload.data?.filter((result) => result.invoice).length ?? 0

  return (
    <section aria-label="Rechnungen hinzufügen" className="mb-8">
      <div
        onDragOver={(event) => {
          event.preventDefault()
          setDragging(true)
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={drop}
        className={`flex flex-col items-center gap-4 rounded-2xl border-2 border-dashed px-5 py-8 text-center transition-colors sm:py-10 ${dragging ? 'border-link bg-tint' : 'border-field bg-paper'}`}
      >
        {busy ? (
          <LoaderCircle size={30} className="animate-spin text-link" aria-hidden />
        ) : (
          <Upload size={30} className="text-link" aria-hidden />
        )}
        <div>
          <p className="text-lg font-semibold">
            {busy ? 'Wird hochgeladen' : 'Rechnungen hierher ziehen'}
          </p>
          <p className="text-muted">PDF, E-Rechnung (XML) oder Foto, auch mehrere auf einmal</p>
        </div>
        <div className="flex flex-wrap justify-center gap-3">
          <button
            type="button"
            disabled={busy}
            onClick={() => fileInput.current?.click()}
            className="inline-flex min-h-11 items-center gap-2 rounded-lg bg-navy px-4 font-semibold text-white hover:bg-navy-deep disabled:opacity-60"
          >
            <FileUp size={18} aria-hidden />
            Dateien auswählen
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={() => cameraInput.current?.click()}
            className="inline-flex min-h-11 items-center gap-2 rounded-lg border border-field bg-white px-4 font-semibold hover:bg-paper disabled:opacity-60 md:hidden"
          >
            <Camera size={18} aria-hidden />
            Foto aufnehmen
          </button>
        </div>
        <input
          ref={fileInput}
          type="file"
          multiple
          accept="application/pdf,.pdf,.xml,text/xml,application/xml,image/jpeg,image/png"
          className="sr-only"
          tabIndex={-1}
          aria-hidden
          onChange={(event) => {
            send(event.target.files)
            event.target.value = ''
          }}
        />
        <input
          ref={cameraInput}
          type="file"
          accept="image/jpeg,image/png"
          capture="environment"
          className="sr-only"
          tabIndex={-1}
          aria-hidden
          onChange={(event) => {
            send(event.target.files)
            event.target.value = ''
          }}
        />
        <div className="max-w-xl text-sm">
          {demo && (
            <p className="font-semibold text-check">
              Bitte laden Sie keine echten Rechnungen hoch. Alles hier ist eine Demo.
            </p>
          )}
          <p className="text-muted">
            {aiEnabled
              ? 'E-Rechnungen werden direkt gelesen. Andere PDFs und Fotos werden zum Auslesen über OpenRouter an OpenAI übertragen.'
              : 'E-Rechnungen werden direkt gelesen. Andere PDFs und Fotos ergänzen Sie von Hand.'}
          </p>
        </div>
      </div>

      {upload.error && <ErrorNotice error={upload.error} />}
      {sample.error && <ErrorNotice error={sample.error} />}
      {upload.data && (added > 1 || failed.length > 0) && (
        <div role="status" className="mt-4 rounded-lg border border-line p-4">
          {added > 0 && (
            <p className="font-semibold">
              {added === 1
                ? '1 Rechnung hinzugefügt. Sie wird jetzt gelesen.'
                : `${added} Rechnungen hinzugefügt. Sie werden jetzt gelesen.`}
            </p>
          )}
          {failed.map((result) => (
            <p key={result.filename} className="mt-1">
              <span className="font-semibold">{result.filename}:</span> {result.error}
            </p>
          ))}
        </div>
      )}

      {demo && (
        <div className="mt-5">
          <p className="mb-2 font-semibold">Keine Rechnung zur Hand? Probieren Sie ein Beispiel:</p>
          <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
            {SAMPLES.map(([key, title, hint]) => (
              <button
                key={key}
                type="button"
                disabled={busy}
                onClick={() =>
                  sample.mutate(key, { onSuccess: (invoice) => void navigate(`/rechnungen/${invoice.id}`) })
                }
                className="rounded-lg border border-line bg-white px-4 py-3 text-left hover:border-link hover:bg-tint disabled:opacity-60"
              >
                <span className="block font-semibold text-link">{title}</span>
                <span className="block text-sm text-muted">{hint}</span>
              </button>
            ))}
          </div>
        </div>
      )}
    </section>
  )
}
