import { ArrowRight } from 'lucide-react'
import { Link, useLocation, useNavigate } from 'react-router'

import type { Session } from '../api/client'
import { useStartDemo } from '../api/hooks'
import { MEETING_URL } from '../components/DemoBar'
import { HeroDemo } from '../components/HeroDemo'
import { Button, ErrorNotice, Logo } from '../components/ui'

const BENEFITS = [
  [
    'Kein Abtippen mehr',
    'Lieferant, Nummer, Beträge und Fristen stehen schon da. Ihre Buchhaltung prüft nur noch.',
  ],
  [
    'Kein Skonto mehr verschenkt',
    'Sie sehen, welche Frist als Nächstes endet und wie viel Geld daran hängt. Freigeben geht auch auf der Baustelle.',
  ],
  [
    'Keine Rechnung doppelt bezahlt',
    'Klarbeleg erkennt, was schon einmal da war, und schlägt Alarm, wenn sich eine Kontonummer ändert.',
  ],
  [
    'Keine Belegsuche am Monatsende',
    'Der Steuerberater bekommt alle freigegebenen Rechnungen mit Belegen in einer Datei.',
  ],
]

export function LandingPage({ session }: { session: Session }) {
  const navigate = useNavigate()
  const location = useLocation()
  const startDemo = useStartDemo()
  const expired = !session.user && location.state?.expired

  const start = () => {
    if (session.user) void navigate('/uebersicht')
    else startDemo.mutate(undefined, { onSuccess: () => void navigate('/uebersicht') })
  }

  const startButton = (
    <Button busy={startDemo.isPending} onClick={start} className="min-h-14 px-6 text-lg">
      {session.user ? 'Weiter zur Demo' : 'Demo starten'}
      {!startDemo.isPending && <ArrowRight size={20} aria-hidden />}
    </Button>
  )

  return (
    <div className="flex min-h-dvh flex-col">
      <div className="bg-[#eef3fa]">
        <header className="mx-auto flex max-w-6xl items-center justify-between px-4 py-4 sm:px-6">
          <Logo />
          <a href="https://mohrmann-it.de" className="text-sm font-semibold text-link hover:underline">
            Demo von Mohrmann IT
          </a>
        </header>
        <main className="mx-auto max-w-6xl px-4 pt-6 pb-16 sm:px-6 lg:pt-10 lg:pb-20">
          {expired && (
            <p role="status" className="mb-6 rounded-lg bg-white p-4 font-semibold">
              Ihre Demo ist abgelaufen oder wurde noch nicht gestartet. Ein Klick auf „Demo starten“
              genügt.
            </p>
          )}
          <div className="grid items-end gap-x-14 gap-y-6 lg:grid-cols-[1.25fr_1fr]">
            <h1 className="text-[2.6rem] leading-[1.04] font-extrabold text-navy sm:text-6xl">
              <span className="block">Rechnung rein.</span> <span className="inline-block">Geprüft.</span>{' '}
              <span className="inline-block">Freigegeben.</span>
            </h1>
            <div>
              <p className="text-lg">
                Klarbeleg liest Ihre Eingangsrechnungen, warnt vor Fehlern und holt die Freigabe
                ein. Ohne Abtippen, ohne Papierstapel auf dem Chefschreibtisch.
              </p>
              <div className="mt-5 flex flex-wrap items-center gap-x-4 gap-y-2">
                {startButton}
                <span className="text-sm text-muted">
                  Ohne Registrierung,
                  <br />
                  mit fertigen Beispieldaten
                </span>
              </div>
              {startDemo.error && <ErrorNotice error={startDemo.error} />}
            </div>
          </div>
          <div className="mt-10 lg:mt-12">
            <HeroDemo />
          </div>
        </main>
      </div>

      <section className="mx-auto w-full max-w-6xl px-4 py-16 sm:px-6 lg:py-24">
        <h2 className="max-w-2xl text-3xl font-bold sm:text-4xl">
          Was sich für Ihren Betrieb ändert
        </h2>
        <dl className="mt-8 border-t border-line">
          {BENEFITS.map(([title, text]) => (
            <div
              key={title}
              className="grid gap-x-10 gap-y-1 border-b border-line py-5 md:grid-cols-[1fr_1.4fr]"
            >
              <dt className="text-xl font-bold">{title}</dt>
              <dd className="text-lg text-muted">{text}</dd>
            </div>
          ))}
        </dl>
      </section>

      <section className="bg-navy text-white">
        <div className="mx-auto grid max-w-6xl gap-x-14 gap-y-6 px-4 py-16 sm:px-6 lg:grid-cols-[1.25fr_1fr] lg:items-center">
          <div>
            <h2 className="text-3xl font-bold sm:text-4xl">Bei Ihnen läuft es etwas anders?</h2>
            <p className="mt-4 max-w-xl text-lg">
              Genau darum geht es. Klarbeleg ist ein Beispiel dafür, was Mohrmann IT für Betriebe
              baut: Software, die sich Ihren Abläufen anpasst und nicht umgekehrt.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-3 lg:justify-end">
            <a
              href={MEETING_URL}
              className="inline-flex min-h-14 items-center gap-2 rounded-lg bg-white px-6 text-lg font-semibold text-navy hover:bg-tint"
            >
              Erstgespräch vereinbaren
            </a>
          </div>
        </div>
      </section>
      <Footer />
    </div>
  )
}

export function Footer() {
  return (
    <footer className="mt-auto border-t border-line">
      <div className="mx-auto flex max-w-6xl flex-wrap gap-x-6 gap-y-2 px-4 py-6 text-sm text-muted sm:px-6">
        <p className="mr-auto max-w-2xl">
          Klarbeleg ersetzt kein revisionssicheres Archiv nach GoBD. Die Archivierung übernimmt das
          System Ihres Steuerberaters.
        </p>
        <Link to="/impressum" className="hover:underline">
          Impressum
        </Link>
        <Link to="/datenschutz" className="hover:underline">
          Datenschutz
        </Link>
      </div>
    </footer>
  )
}
