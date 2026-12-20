# Entscheidungen

Kurz festgehalten: was entschieden wurde und warum.

## Umfang

Klarbeleg soll Geschäftsführer kleiner Betriebe überzeugen, nicht alles können. Im Mittelpunkt steht ein Ablauf, den ein Besucher in etwa zwei Minuten selbst durchspielt: Rechnung hochladen, ausgelesene Felder prüfen, Warnung sehen, als Geschäftsführung am Handy freigeben, für den Steuerberater exportieren.

Gegenüber dem ursprünglichen Plan gestrichen:

- Eingangspostfach per IMAP
- Vertretung bei Abwesenheit und Erinnerung nach drei Tagen
- Freigaberegeln nach Kostenstelle oder Lieferant. Es gibt nur Regeln nach Betrag.
- KoSIT-Validator. Die Oberfläche sagt deshalb nie, eine E-Rechnung sei vollständig gültig.

Echter Mailversand bleibt: an die eigene, per Code bestätigte Adresse des Besuchers, mit den Grenzen aus den Arbeitsregeln.

## KI-Anbieter

Rechnungen ohne strukturierte Daten liest ein Modell von OpenAI aus. Gewählt wird ein günstiges Modell, das auf dem eigenen Testsatz gute Trefferquoten erreicht. Modell und Schlüssel kommen aus Umgebungsvariablen. Vor dem Hochladen steht, dass das Dokument an OpenAI übertragen wird.

**Entschieden (20.12.2026):** Der Zugang läuft über OpenRouter statt direkt bei OpenAI, weil Marcel dort schon ein Guthaben und Schlüssel mit Ausgabenlimit verwaltet. Das Modell bleibt eines von OpenAI. Technisch ändert sich nur die Adresse (`OPENAI_BASE_URL`), ohne sie geht es wie bisher direkt zu OpenAI. Modell ist GPT-6.1 Terra, weil es im eigenen Testsatz alle Felder richtig las und GPT-6 Luna nicht (Zahlen in `docs/erkennung.md`). Die Hinweise beim Hochladen und auf der Datenschutzseite nennen OpenRouter als Zwischenstelle; wer direkt bei OpenAI anbindet, passt diese Texte an.

**Entschieden (20.12.2026):** Das KI-Budget ist auf 1 USD am Tag begrenzt. Damit eine einzelne IP-Adresse es nicht über immer neue Demos allein aufbraucht, sind im Demo-Modus höchstens 10 hochgeladene Rechnungen je IP-Adresse und Tag möglich (`DEMO_IP_UPLOADS`), über alle Demos dieser Adresse. Gespeichert wird nur ein Hash aus IP-Adresse, Datum und `SECRET_KEY`, er verfällt nach einem Tag. Im Kundenbetrieb gilt die Grenze nicht, weil dort oft alle Mitarbeiter hinter einer gemeinsamen IP-Adresse arbeiten.

**Entschieden (20.12.2026, abweichend von den Arbeitsregeln):** Klarbeleg hat kein eigenes Impressum und keine eigene Datenschutzseite, die Fußzeile verlinkt auf https://mohrmann-it.de/impressum und https://mohrmann-it.de/datenschutz. Wunsch von Marcel: eine Stelle für alle Rechtstexte. Was nur die Demo betrifft (Löschung nach 24 Stunden, IP-Zählung, OpenRouter, Turnstile), steht als Textbaustein in `docs/datenschutz-klarbeleg.md` und gehört in die Datenschutzerklärung der Website.

## Geführte Tour

Beim ersten Besuch bietet ein Fenster einen kurzen Rundgang an. Er entsteht nach dem Meilenstein Freigabe, wenn der ganze Ablauf steht, und lässt den Besucher die Schritte selbst ausführen.

## Name und Beispielfirma

Das Produkt heißt **Klarbeleg**, die Firma in der Demo **Haselbrück Gebäudetechnik GmbH**. Zu beiden fand eine Websuche im Dezember 2026 kein bestehendes Unternehmen. Eine Markenrecherche ersetzt das nicht. Die Lieferanten sind erfunden und nicht einzeln geprüft.

Postleitzahlen beginnen mit 00, die Bankleitzahl ist 00000000. Beides ist in Deutschland nicht vergeben.

## Django 5.2 statt 6

5.2 ist die aktuelle Version mit Langzeitpflege. Die nächste, 6.2, erscheint 2027.

## TypeScript 5.9 statt 7

`openapi-typescript` und `typescript-eslint` unterstützen TypeScript 7 noch nicht.

## Ein Image für alles

Django liefert die gebaute Oberfläche über WhiteNoise selbst aus. Das spart einen zweiten Container und jede Frage zu fremden Adressen (CORS). Web und Hintergrundaufgaben nutzen dasselbe Image.

## Trennung der Arbeitsbereiche

Jede Ansicht mit fachlichen Daten erbt von `WorkspaceScoped` (`backend/workspaces/access.py`). Ein Test geht alle Adressen der API durch und schlägt fehl, wenn eine neue Ansicht weder davon erbt noch bewusst freigegeben ist. Zusätzlich verweigert das Speichern Verweise in fremde Arbeitsbereiche.

## Protokoll

Ein Datenbank-Trigger verhindert das Ändern und Löschen von Einträgen, auch an der Anwendung vorbei. Einzige Ausnahme ist das Löschen eines ganzen Arbeitsbereichs, weil Demos nach 24 Stunden verschwinden müssen.

## Anmeldung

Im Kundenbetrieb vergibt die Administration ein Startpasswort. In der Demo gibt es keine Passwörter: Der Rollenumschalter meldet als eine andere Person desselben Unternehmens an. So gelten auch in der Demo die echten Rechte.

## Anfragebegrenzung

Die Zähler liegen in PostgreSQL, damit sie über mehrere Prozesse gelten. Ein Redis ist dafür nicht nötig.

## E-Rechnungen

Die Bibliothek `factur-x` holt die XML-Daten aus ZUGFeRD- und Factur-X-PDFs und erzeugt die Beispielrechnungen. Gelesen wird mit eigenem Code über `defusedxml`, für CII (ZUGFeRD, XRechnung) und UBL (XRechnung). Skonto steht in XRechnung als `#SKONTO#TAGE=..#PROZENT=..#`.

Der KoSIT-Validator ist nicht eingebunden. Die Oberfläche sagt deshalb „gelesen“ und nie „gültig“.

Reine XML-Rechnungen haben kein Schriftbild. Zur Ansicht erzeugt Klarbeleg daraus eine Seite und kennzeichnet sie so. Das Original bleibt die XML-Datei und lässt sich herunterladen.

## Belege und Fundstellen

Dateien liegen außerhalb des Web-Verzeichnisses unter `FILES_ROOT/<Arbeitsbereich>/<Beleg>` und werden nur nach Rechteprüfung ausgeliefert, Seiten als Bild. So braucht der Browser keinen PDF-Betrachter, und die Content Security Policy bleibt streng.

Fundstellen werden bei jedem Abruf aus der Textebene des PDFs und den aktuellen Werten bestimmt. Ändert jemand einen Wert, zeigt die Markierung die Stelle des neuen Werts, falls er im Beleg steht. Sonst wird nichts markiert.

Die Belege der 30 Beispielrechnungen entstehen erst beim ersten Öffnen. Alle beim Demo-Start zu erzeugen, dauerte etwa sechs Sekunden.

## Prüfungen

Jede Prüfung ist eine Funktion in `backend/invoices/checks.py`. Die Ergebnisse werden bei jedem Abruf neu berechnet und nicht gespeichert, damit sie nie veralten.

- Dublette: gleiche Nummer beim gleichen Lieferanten. Gesperrt, nur Ablehnen ist möglich.
- Rechenfehler: Abweichungen bis 2 Cent gelten als Rundung.
- Pflichtangaben: nach § 14 UStG, bei Beträgen bis 250 € nach § 33 UStDV (Kleinbetragsrechnung).
- Ungewöhnlicher Betrag: mehr als das Doppelte des Medians, ab drei früheren Rechnungen.
- Geänderte IBAN: nur, wenn für den Lieferanten schon eine IBAN bekannt ist.

Die USt-IdNr. wird formal nur auf Länge und Prüfziffer geprüft. Nummern mit führender 0 vergibt das Bundeszentralamt nicht. Die Beispieldaten nutzen genau solche, damit keine Nummer einem echten Unternehmen gehört.

## Freigabe

- Regeln nur nach Bruttobetrag, mit Mindest- und Höchstbetrag. Passen mehrere Regeln, müssen alle Genannten freigeben.
- Wer eine Rechnung erfasst hat, gibt sie nicht frei. Trifft eine Regel diese Person, übernimmt jemand anderes, bevorzugt die Administration.
- Bei geänderter IBAN geben immer zwei verschiedene Personen frei. Erst danach gilt die neue IBAN als bekannt.
- Ablehnen und Rückfrage brauchen eine Begründung. Eine Änderung während der Freigabe startet sie neu, alte Links verlieren ihre Gültigkeit.
- Der Link in der Mail enthält ein zufälliges Token. Gespeichert wird nur sein SHA-256-Prüfwert. Er gilt sieben Tage, nur für einen Schritt und nur bis zur Entscheidung. Der Abruf zeigt die Seite, entschieden wird erst per Knopf.

## Mails

- Jede Mail steht im Postausgang. In der Demo geht sie nur dann wirklich hinaus, wenn der Besucher seine eigene Adresse mit einem sechsstelligen Code bestätigt hat, und dann immer an diese Adresse.
- Grenzen: 3 Codes pro Adresse und Tag, 10 Mails pro Demo, 200 Mails pro Tag. Vor dem Code steht Cloudflare Turnstile, sobald Schlüssel hinterlegt sind. Lokal ohne Schlüssel entfällt die Prüfung.
- Der Betreff ist fest, nur mit dem Betrag. Lieferant und Rechnungsnummer stammen aus hochgeladenen Dateien und stehen deshalb nur im Text, nie im Betreff oder als Link.
- Der Versand läuft im Hintergrund. Schlägt er fehl, steht das im Postausgang.
- Lokal fängt Mailpit alle Mails ab: http://localhost:8036.

## Export

- Exportiert werden alle freigegebenen Rechnungen als ZIP: Buchungsliste und Originalbelege. Danach sind die Rechnungen gesperrt. „Erneut exportieren“ erzeugt einen neuen Export mit denselben Rechnungen, sichtbar als Wiederholung gekennzeichnet, auch im Protokoll und in der LIESMICH-Datei.
- CSV für Tabellenprogramme: Semikolon, UTF-8 mit Kennung, Beträge mit Komma ohne Tausenderpunkt. Zellen, die mit `=`, `+`, `-` oder `@` beginnen, bekommen ein Hochkomma, damit Excel nichts ausführt.
- DATEV-Format: Buchungsstapel EXTF Version 700, Formatversion 13, nach der Formatbeschreibung im DATEV Developer Portal (Header mit 31 Feldern, 125 Spalten, Windows-1252). Je Wirtschaftsjahr eine Datei. Gebucht wird der Bruttobetrag im Soll auf das Aufwandskonto gegen den Kreditor, die Vorsteuer über den BU-Schlüssel. Nicht festgeschrieben.
- Nicht geprüft: die BU-Schlüssel. DATEV veröffentlicht die Tabelle nur als Excel-Datei, die nicht geladen wurde. Voreingestellt sind die verbreiteten Schlüssel 9 (19 %) und 8 (7 %), einstellbar unter Einstellungen. Deshalb und bis ein Steuerberater einen echten Import bestätigt hat, heißt der Export „DATEV-Format (Beta)“.
- Konten: Die Beispieldaten nutzen Konten aus dem SKR03. Den Kontierungsvorschlag liefert die letzte Rechnung desselben Lieferanten.
