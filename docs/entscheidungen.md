# Entscheidungen

Kurz festgehalten: was entschieden wurde und warum.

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

## Mailpit

Kommt mit dem ersten Mailversand in Meilenstein 5 dazu.
