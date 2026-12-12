"""Buchungsstapel im DATEV-Format (EXTF, Version 700, Formatversion 13).

Grundlage: DATEV Developer Portal, Formatbeschreibung „Header“ und „Buchungsstapel“.
Bis ein Steuerberater einen echten Import bestätigt hat, heißt der Export „DATEV-Format (Beta)“.
"""

import re
from datetime import date, datetime
from decimal import Decimal

from invoices.models import Invoice

ENCODING = "cp1252"  # Standard für den Import in DATEV Rechnungswesen

# Spaltenüberschriften in der Reihenfolge der Formatbeschreibung (125 Spalten).
COLUMNS = [
    "Umsatz", "Soll-/Haben-Kennzeichen", "WKZ Umsatz", "Kurs", "Basisumsatz", "WKZ Basisumsatz", "Konto",
    "Gegenkonto (ohne BU-Schlüssel)", "BU-Schlüssel", "Belegdatum", "Belegfeld 1", "Belegfeld 2", "Skonto",
    "Buchungstext", "Postensperre", "Diverse Adressnummer", "Geschäftspartnerbank", "Sachverhalt",
    "Zinssperre", "Beleglink",
    *[f"Beleginfo -{kind} {n}" for n in range(1, 9) for kind in ("Art", "Inhalt")],
    "KOST1 -Kostenstelle", "KOST2 -Kostenstelle", "KOST-Menge", "EU-Mitgliedstaat u. UStID (Bestimmung)",
    "EU-Steuersatz (Bestimmung)", "Abw. Versteuerungsart", "Sachverhalt L+L", "Funktionsergänzung L+L",
    "BU 49 Hauptfunktiontyp", "BU 49 Hauptfunktionsnummer", "BU 49 Funktionsergänzung",
    *[f"Zusatzinformation – {kind} {n}" for n in range(1, 21) for kind in ("Art", "Inhalt")],
    "Stück", "Gewicht", "Zahlweise", "Forderungsart", "Veranlagungsjahr", "Zugeordnete Fälligkeit",
    "Skontotyp", "Auftragsnummer", "Buchungstyp", "USt-Schlüssel (Anzahlungen)",
    "EU-Mitgliedstaat (Anzahlungen)", "Sachverhalt L+L (Anzahlungen)", "EU-Steuersatz (Anzahlungen)",
    "Erlöskonto (Anzahlungen)", "Herkunft-Kz", "Leerfeld", "KOST-Datum", "SEPA-Mandatsreferenz",
    "Skontosperre", "Gesellschaftername", "Beteiligtennummer", "Identifikationsnummer", "Zeichnernummer",
    "Postensperre bis", "Bezeichnung SoBil-Sachverhalt", "Kennzeichen SoBil-Buchung", "Festschreibung",
    "Leistungsdatum", "Datum Zuord. Steuerperiode", "Fälligkeit", "Generalumkehr", "Steuersatz", "Land",
    "Abrechnungsreferenz", "BVV-Position (Betriebsvermögensvergleich)",
    "EU-Mitgliedstaat u. UStID (Ursprung)", "EU-Steuersatz (Ursprung)", "Abw. Skontokonto",
]  # fmt: skip
INDEX = {name: position for position, name in enumerate(COLUMNS)}

BELEGFELD = re.compile(r"[^\w$&%*+\-/]")


def text(value: str, length: int) -> str:
    """Textfeld in Anführungszeichen. Anführungszeichen im Inhalt werden verdoppelt."""
    cleaned = value.replace("\r", " ").replace("\n", " ")[:length]
    cleaned = cleaned.encode(ENCODING, errors="replace").decode(ENCODING)
    return '"' + cleaned.replace('"', '""') + '"'


def amount(value: Decimal) -> str:
    return f"{value:.2f}".replace(".", ",")


def document_number(number: str) -> str:
    """Belegfeld 1: höchstens 36 Zeichen, nur Buchstaben, Ziffern und $ & % * + - /."""
    return BELEGFELD.sub("", number.replace(" ", ""))[:36]


def fiscal_year_start(day: date, start_month: int) -> date:
    year = day.year if day.month >= start_month else day.year - 1
    return date(year, start_month, 1)


def header(
    *,
    created: datetime,
    consultant: int,
    client: int,
    fiscal_start: date,
    account_length: int,
    first: date,
    last: date,
    title: str,
    chart: str,
) -> str:
    fields = [
        '"EXTF"',
        "700",
        "21",
        '"Buchungsstapel"',
        "13",
        created.strftime("%Y%m%d%H%M%S") + f"{created.microsecond // 1000:03d}",
        "",
        '"RE"',
        '""',
        '""',
        str(consultant),
        str(client),
        fiscal_start.strftime("%Y%m%d"),
        str(account_length),
        first.strftime("%Y%m%d"),
        last.strftime("%Y%m%d"),
        text(re.sub(r"[^\w.\-/ ]", "", title), 30),
        '""',
        "1",
        "0",
        "0",  # keine Festschreibung, damit der Steuerberater noch korrigieren kann
        '"EUR"',
        "",
        '""',
        "",
        "",
        f'"{chart}"',
        "",
        "",
        '""',
        '""',
    ]
    return ";".join(fields)


def row(invoice: Invoice, *, tax_keys: dict[Decimal, str], account_length: int) -> str:
    """Eine Buchung: Aufwand im Soll an Kreditor, Vorsteuer über den BU-Schlüssel."""
    assert invoice.gross_amount is not None and invoice.invoice_date is not None  # noqa: S101
    values = [""] * len(COLUMNS)
    rates = {line.tax_rate for line in invoice.lines.all()}
    rate = rates.pop() if len(rates) == 1 else None
    values[INDEX["Umsatz"]] = amount(invoice.gross_amount)
    values[INDEX["Soll-/Haben-Kennzeichen"]] = '"S"'
    values[INDEX["WKZ Umsatz"]] = '"EUR"'
    values[INDEX["Konto"]] = invoice.account.number if invoice.account else ""
    values[INDEX["Gegenkonto (ohne BU-Schlüssel)"]] = (
        invoice.supplier.creditor_number if invoice.supplier and invoice.supplier.creditor_number else ""
    )
    if rate is not None and tax_keys.get(rate):
        values[INDEX["BU-Schlüssel"]] = f'"{tax_keys[rate]}"'
    values[INDEX["Belegdatum"]] = invoice.invoice_date.strftime("%d%m")
    values[INDEX["Belegfeld 1"]] = text(document_number(invoice.number), 36)
    supplier = invoice.supplier.name if invoice.supplier else ""
    values[INDEX["Buchungstext"]] = text(supplier, 60)
    if invoice.cost_center:
        values[INDEX["KOST1 -Kostenstelle"]] = text(invoice.cost_center.number, 36)
    values[INDEX["Festschreibung"]] = "0"
    if invoice.due_date:
        values[INDEX["Fälligkeit"]] = invoice.due_date.strftime("%d%m%Y")
    return ";".join(values)


def problems(invoice: Invoice) -> list[str]:
    """Was für eine Buchung im DATEV-Format fehlt."""
    missing = []
    if not invoice.account:
        missing.append("Konto")
    if not invoice.supplier or not invoice.supplier.creditor_number:
        missing.append("Kreditorennummer des Lieferanten")
    if invoice.gross_amount is None or invoice.gross_amount <= 0:
        missing.append("positiver Bruttobetrag")
    return missing
