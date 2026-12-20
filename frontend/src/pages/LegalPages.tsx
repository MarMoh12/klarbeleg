import type { ReactNode } from 'react'
import { Link } from 'react-router'

import { Logo } from '../components/ui'
import { Footer } from './LandingPage'

function LegalPage({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="flex min-h-dvh flex-col">
      <header className="mx-auto w-full max-w-3xl px-4 py-5 sm:px-6">
        <Link to="/">
          <Logo />
        </Link>
      </header>
      <main className="mx-auto w-full max-w-3xl grow px-4 pb-16 sm:px-6 [&_a]:text-link [&_a]:underline [&_h2]:mt-8 [&_h2]:mb-2 [&_h2]:text-xl [&_h2]:font-bold [&_p]:mb-3">
        <h1 className="mt-4 mb-4 text-3xl font-bold">{title}</h1>
        <p className="rounded-lg border-l-4 border-check bg-check-tint p-4 font-semibold text-check">
          Entwurf. Dieser Text wird vor der Veröffentlichung noch geprüft.
        </p>
        {children}
      </main>
      <Footer />
    </div>
  )
}

export function ImprintPage() {
  return (
    <LegalPage title="Impressum">
      <h2>Anbieter</h2>
      <p>Mohrmann IT. Anschrift und Kontaktdaten werden vor der Veröffentlichung ergänzt.</p>
      <p>
        Website: <a href="https://mohrmann-it.de">mohrmann-it.de</a>
      </p>
      <h2>Hinweis zur Demo</h2>
      <p>
        Alle Firmen, Personen, Rechnungen und Kontodaten in dieser Demo sind erfunden. Ähnlichkeiten
        mit bestehenden Unternehmen sind nicht beabsichtigt.
      </p>
    </LegalPage>
  )
}

export function PrivacyPage() {
  return (
    <LegalPage title="Datenschutz">
      <h2>Was wir speichern</h2>
      <p>
        Wenn Sie die Demo starten, legen wir einen eigenen Bereich mit erfundenen Beispieldaten an.
        Alles, was Sie dort eingeben, wird nach 24 Stunden automatisch gelöscht.
      </p>
      <h2>Cookies</h2>
      <p>
        Wir verwenden zwei technisch notwendige Cookies: eines hält Ihre Sitzung, das andere schützt
        vor gefälschten Anfragen. Es gibt keine Werbung und keine Auswertung Ihres Verhaltens.
      </p>
      <h2>Ihre IP-Adresse</h2>
      <p>
        Um die Demo vor Missbrauch zu schützen, zählen wir für höchstens eine Stunde, wie viele
        Anfragen von einer IP-Adresse kommen, und für höchstens einen Tag, wie viele Rechnungen von
        ihr hochgeladen werden. Für diese Zählung speichern wir die IP-Adresse nur unkenntlich
        gemacht. Außerdem führt der Server ein Zugriffsprotokoll.
      </p>
      <h2>Auslesen mit KI</h2>
      <p>
        PDFs ohne E-Rechnungsdaten und Fotos werden zum Auslesen über den Vermittlungsdienst OpenRouter
        an OpenAI übertragen, bei PDFs nur der enthaltene Text. Nach eigener Angabe verwendet OpenAI Daten aus der Schnittstelle nicht
        zum Trainieren seiner Modelle. E-Rechnungen werden ohne KI direkt gelesen.
      </p>
      <h2>Keine weiteren fremden Dienste</h2>
      <p>Schriften und Programmteile kommen von unserem eigenen Server.</p>
    </LegalPage>
  )
}
