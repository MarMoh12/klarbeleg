# Klarbeleg

Eingangsrechnungen werden in vielen Betrieben abgetippt, ausgedruckt und dem Chef hingelegt, dabei verfällt Skonto und manches wird doppelt bezahlt. Klarbeleg soll Rechnungen auslesen, prüfen, zur Freigabe vorlegen und an den Steuerberater übergeben.

> In Arbeit. Fertig ist das Grundgerüst: Demo-Start, Anmeldung, Rollen, Übersicht, Rechnungsliste, Lieferanten und Benutzerverwaltung. Auslesen, Prüfen, Freigeben und Export folgen.

## Start

```
docker compose up --build
```

Danach läuft die Anwendung auf http://localhost:8090 im Demo-Modus.

### Kundenbetrieb

Mit `DEMO_MODE=false` starten und einmalig das Unternehmen anlegen:

```
docker compose exec web python manage.py setup_company --company "Muster GmbH" --email chefin@example.com --first-name Ina --last-name Muster
```

## Tests

```
docker compose run --rm test
cd frontend && npm ci && npx playwright install chromium && npm run test:e2e
```

## Aufbau

| Ordner | Inhalt |
|---|---|
| `backend/workspaces` | Unternehmen, Benutzer, Rollen und Zugriffsschutz |
| `backend/invoices` | Rechnungen, Lieferanten, Geschäftsregeln |
| `backend/audit` | unveränderbares Protokoll |
| `backend/demo` | Demo-Start, Beispieldaten, Aufräumen |
| `frontend` | Oberfläche (React, TypeScript, Tailwind) |
| `docs` | Entscheidungen |

## Grenzen

Klarbeleg ist kein revisionssicheres Archiv nach GoBD und führt keine Zahlungen aus.
