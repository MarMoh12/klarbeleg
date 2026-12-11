import { RotateCcw } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router'

import type { Session } from '../api/client'
import { useResetDemo, useSwitchUser } from '../api/hooks'
import { Dialog } from './Dialog'
import { Button, ErrorNotice } from './ui'

export const MEETING_URL = 'https://mohrmann-it.de/contact#termin'

/** Dauerhafter Hinweis auf die Demo mit Rollenumschalter. Im Kundenbetrieb nicht vorhanden. */
export function DemoBar({ session }: { session: Session }) {
  const navigate = useNavigate()
  const switchUser = useSwitchUser()
  const reset = useResetDemo()
  const [asking, setAsking] = useState(false)

  const confirmReset = () =>
    reset.mutate(undefined, {
      onSuccess: () => {
        setAsking(false)
        void navigate('/uebersicht')
      },
    })

  return (
    <div className="bg-navy text-white md:sticky md:top-0 md:z-20 md:min-h-13">
      <div className="flex flex-wrap items-center gap-x-5 gap-y-0.5 px-4 py-1.5 text-sm lg:px-6">
        <label className="flex min-w-0 grow items-center gap-2.5 sm:grow-0">
          <span className="shrink-0 font-semibold">Sie sind</span>
          <select
            value={session.user?.id}
            disabled={switchUser.isPending}
            onChange={(event) => {
              switchUser.mutate(event.target.value, { onSuccess: () => void navigate('/uebersicht') })
            }}
            className="min-h-10 min-w-0 grow rounded-md bg-white px-2 font-semibold text-navy"
          >
            {session.demo_users.map((user) => (
              <option key={user.id} value={user.id}>
                {user.full_name}, {user.job_title || user.role_label}
              </option>
            ))}
          </select>
        </label>
        <button
          type="button"
          onClick={() => setAsking(true)}
          aria-label="Demo zurücksetzen"
          className="inline-flex min-h-10 items-center gap-1.5 underline-offset-4 hover:underline"
        >
          <RotateCcw size={15} aria-hidden />
          Zurücksetzen
        </button>
        <span className="ml-auto flex items-center gap-4">
          <a href="https://mohrmann-it.de" className="underline-offset-4 hover:underline">
            Demo von Mohrmann IT
          </a>
          <a
            href={MEETING_URL}
            className="inline-flex min-h-10 items-center font-semibold underline underline-offset-4"
          >
            Erstgespräch<span className="sr-only sm:not-sr-only sm:whitespace-pre"> vereinbaren</span>
          </a>
        </span>
      </div>
      {switchUser.error && <p role="alert" className="px-6 pb-2 text-sm">{switchUser.error.message}</p>}

      {asking && (
        <Dialog title="Demo zurücksetzen?" onClose={() => setAsking(false)}>
          <p>Alle Ihre Änderungen gehen verloren. Sie starten wieder mit frischen Beispieldaten.</p>
          {reset.error && <ErrorNotice error={reset.error} />}
          <div className="mt-6 flex flex-wrap justify-end gap-3">
            <Button variant="secondary" onClick={() => setAsking(false)}>
              Abbrechen
            </Button>
            <Button busy={reset.isPending} onClick={confirmReset}>
              Zurücksetzen
            </Button>
          </div>
        </Dialog>
      )}
    </div>
  )
}
