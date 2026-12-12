import { useQuery } from '@tanstack/react-query'
import { Compass, X } from 'lucide-react'
import { useState } from 'react'
import { useLocation, useNavigate } from 'react-router'

import { api, unwrap } from '../api/client'
import { useSession } from '../api/hooks'
import { useSample } from '../api/invoices'
import { MEETING_URL } from './DemoBar'
import { Dialog } from './Dialog'
import { Button } from './ui'

const OFFERED = 'klarbeleg-tour-angeboten'
const STATE = 'klarbeleg-tour'

interface TourState {
  step: number
  invoice?: string
}

function load(): TourState | null {
  try {
    return JSON.parse(sessionStorage.getItem(STATE) ?? 'null') as TourState | null
  } catch {
    return null
  }
}

/** Die Startseite merkt sich so, dass der Besucher schon einen eigenen Weg gewählt hat. */
export function markTourOffered() {
  localStorage.setItem(OFFERED, '1')
}

const TOTAL = 6

/**
 * Geführter Rundgang durch den wichtigsten Ablauf. Der Besucher klickt selbst, der Rundgang
 * erklärt, was gerade passiert, und wartet, bis der jeweilige Schritt erledigt ist.
 */
export function Tour() {
  const session = useSession()
  const navigate = useNavigate()
  const { pathname } = useLocation()
  const sample = useSample()
  const [state, setState] = useState<TourState | null>(load)
  const [offerClosed, setOfferClosed] = useState(() => Boolean(localStorage.getItem(OFFERED)))
  const isDemo = Boolean(session.data?.workspace?.is_demo)

  const update = (next: TourState | null) => {
    setState(next)
    if (next) sessionStorage.setItem(STATE, JSON.stringify(next))
    else sessionStorage.removeItem(STATE)
  }
  const end = () => update(null)
  const closeOffer = () => {
    localStorage.setItem(OFFERED, '1')
    setOfferClosed(true)
  }

  const invoice = useQuery({
    queryKey: ['invoice', state?.invoice ?? ''],
    enabled: Boolean(state?.invoice) && state?.step === 3,
    queryFn: () => unwrap(api.GET('/api/invoices/{id}/', { params: { path: { id: state?.invoice ?? '' } } })),
  })

  // Beim ersten Blick auf die Übersicht einer frischen Demo den Rundgang anbieten.
  const offer = isDemo && pathname === '/uebersicht' && !state && !offerClosed

  // Schritte, die auf eine Handlung des Besuchers warten, gehen von selbst weiter.
  let step = state?.step ?? 0
  if (step === 3 && invoice.data && invoice.data.status !== 'review') step = 4
  if (step === 5 && pathname.startsWith('/freigabe/')) step = 6
  // Abgelaufene oder zurückgesetzte Demo: kein Rundgang mehr.
  const lost = session.data && !session.data.user && !pathname.startsWith('/freigabe/')

  const fetchInvoice = () =>
    sample.mutate('fraud', {
      onSuccess: (created) => {
        update({ step: 3, invoice: created.id })
        void navigate(`/rechnungen/${created.id}`)
      },
    })

  if (offer) {
    return (
      <Dialog title="Kurzer Rundgang?" onClose={closeOffer}>
        <p>
          In zwei Minuten zeigen wir Ihnen, wie eine Rechnung durch Klarbeleg läuft: hereinkommen, prüfen lassen,
          vom Chef am Handy freigeben. Sie klicken selbst, wir erklären.
        </p>
        <div className="mt-6 flex flex-wrap justify-end gap-3">
          <Button variant="secondary" onClick={closeOffer}>
            Selbst umsehen
          </Button>
          <Button
            onClick={() => {
              closeOffer()
              update({ step: 1 })
            }}
          >
            <Compass size={18} aria-hidden />
            Rundgang starten
          </Button>
        </div>
      </Dialog>
    )
  }
  if (!state || lost) return null

  const steps: Record<number, { title: string; text: string; action?: [string, () => void] }> = {
    1: {
      title: 'Ihr Überblick',
      text: 'Hier sehen Sie, wo gerade Geld liegen bleibt: Skonto, das bald verfällt, überfällige Rechnungen und was in den nächsten 14 Tagen fällig ist.',
      action: ['Weiter', () => update({ step: 2 })],
    },
    2: {
      title: 'Eine Rechnung kommt an',
      text: 'Holen wir eine Rechnung herein, wie sie jeden Tag per Mail kommt. Klarbeleg liest sie aus und prüft sie sofort.',
      action: [sample.isPending ? 'Wird geholt' : 'Rechnung hereinholen', fetchInvoice],
    },
    3: {
      title: 'Ausgefüllt, ohne Abtippen',
      text: 'Alle Felder stammen direkt aus der E-Rechnung. Und Klarbeleg hat etwas bemerkt: Die Bankverbindung ist neu. So fällt ein Betrugsversuch auf, bevor Geld fließt. Klicken Sie jetzt auf „Zur Freigabe geben“.',
    },
    4: {
      title: 'Freigabe per Mail',
      text: 'Die Geschäftsführung bekommt jetzt eine Mail. Weil die IBAN neu ist, muss eine zweite Person zustimmen. Sehen wir uns die Mail an.',
      action: [
        'Zum Postausgang',
        () => {
          update({ ...state, step: 5 })
          void navigate('/postausgang')
        },
      ],
    },
    5: {
      title: 'Die Mail an die Chefin',
      text: 'Oben stehen die beiden neuen Mails. Öffnen Sie den Link in einer davon, so wie die Chefin es unterwegs am Handy täte.',
    },
    6: {
      title: 'Freigeben mit einem Klick',
      text: 'Ein Klick und eine Bestätigung genügen, auch auf der Baustelle. Probieren Sie es. Am Monatsende geht dann alles Freigegebene mit Belegen an den Steuerberater.',
      action: ['Zum Abschluss', () => update({ step: 7 })],
    },
    7: {
      title: 'Das war der Rundgang',
      text: 'So läuft eine Rechnung durch Klarbeleg, ohne Abtippen und ohne Papierstapel. Bei Ihnen läuft es etwas anders? Genau dafür gibt es individuelle Software.',
    },
  }
  const current = steps[step]
  if (!current) return null

  return (
    <section
      aria-label="Rundgang"
      aria-live="polite"
      className="fixed right-3 bottom-20 z-40 w-[min(23rem,calc(100vw-1.5rem))] rounded-xl border border-navy bg-white p-4 text-sm shadow-[0_18px_50px_-20px_rgb(15_45_87/0.6)] md:right-6 md:bottom-6 md:p-5 md:text-base"
    >
      <div className="flex items-start justify-between gap-3">
        <p className="text-sm font-semibold text-muted">
          {step <= TOTAL ? `Rundgang, Schritt ${step} von ${TOTAL}` : 'Rundgang'}
        </p>
        <button type="button" onClick={end} aria-label="Rundgang beenden" className="-m-2 rounded-md p-2 hover:bg-paper">
          <X size={18} aria-hidden />
        </button>
      </div>
      <h2 className="mt-1 text-base font-bold md:text-lg">{current.title}</h2>
      <p className="mt-1">{current.text}</p>
      {sample.error && <p className="mt-2 text-sm font-semibold text-stop">{sample.error.message}</p>}
      <div className="mt-4 flex flex-wrap gap-2">
        {current.action && (
          <Button onClick={current.action[1]} busy={step === 2 && sample.isPending}>
            {current.action[0]}
          </Button>
        )}
        {step === 7 && (
          <>
            <a
              href={MEETING_URL}
              className="inline-flex min-h-11 items-center rounded-lg bg-navy px-4 font-semibold text-white hover:bg-navy-deep"
            >
              Erstgespräch vereinbaren
            </a>
            <Button
              variant="secondary"
              onClick={() => {
                end()
                void navigate('/uebersicht')
              }}
            >
              Selbst weiter umsehen
            </Button>
          </>
        )}
      </div>
    </section>
  )
}
