"""Automatische Prüfungen. Jede Prüfung ist eine eigene Funktion und erklärt in klaren Sätzen,
was auffällt und was zu tun ist.
"""

import statistics
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from django.db import models
from stdnum import iban as iban_number
from stdnum.iso7064 import mod_11_10

from invoices import rules
from invoices.models import CLOSED, Invoice, InvoiceStatus
from invoices.rendering import de_amount

MONTHS = [
    "Januar",
    "Februar",
    "März",
    "April",
    "Mai",
    "Juni",
    "Juli",
    "August",
    "September",
    "Oktober",
    "November",
    "Dezember",
]
SIMILAR_DAYS = 10
SMALL_INVOICE_LIMIT = Decimal(250)  # Kleinbetragsrechnung nach § 33 UStDV
UNUSUAL_FACTOR = 2
UNUSUAL_MIN_HISTORY = 3
TOLERANCE = Decimal("0.02")


class Level(models.TextChoices):
    BLOCK = "block", "Gesperrt"
    WARNING = "warning", "Warnung"
    HINT = "hint", "Hinweis"


@dataclass(frozen=True)
class Finding:
    code: str
    level: Level
    title: str
    action: str
    field: str | None = None
    related: str | None = None  # ID einer anderen Rechnung, etwa des Originals einer Dublette


def long_day(value: date) -> str:
    return f"{value.day}. {MONTHS[value.month - 1]} {value.year}"


def euro(value: Decimal) -> str:
    return f"{de_amount(value)} €"


def others(invoice: Invoice) -> models.QuerySet[Invoice]:
    """Andere Rechnungen desselben Lieferanten, ohne abgelehnte."""
    return (
        Invoice.objects.filter(workspace_id=invoice.workspace_id, supplier=invoice.supplier)
        .exclude(pk=invoice.pk)
        .exclude(status=InvoiceStatus.REJECTED)
    )


def check_duplicate(invoice: Invoice, today: date) -> Finding | None:
    if not invoice.supplier_id or not invoice.number:
        return None
    original = others(invoice).filter(number__iexact=invoice.number.strip()).order_by("received_at").first()
    if original is None or original.received_at > invoice.received_at:
        return None
    received = long_day(original.received_at.date())
    return Finding(
        code="duplicate",
        level=Level.BLOCK,
        title=f"Diese Rechnung haben Sie schon am {received} erhalten.",
        action="Sie ist gesperrt, damit sie nicht doppelt bezahlt wird. Lehnen Sie sie als Dublette ab.",
        field="number",
        related=str(original.pk),
    )


def check_similar(invoice: Invoice, today: date) -> Finding | None:
    if not invoice.supplier_id or invoice.gross_amount is None or invoice.invoice_date is None:
        return None
    window = timedelta(days=SIMILAR_DAYS)
    similar = (
        others(invoice)
        .filter(
            gross_amount=invoice.gross_amount,
            invoice_date__range=(invoice.invoice_date - window, invoice.invoice_date + window),
        )
        .exclude(number__iexact=invoice.number.strip())
        .first()
    )
    if similar is None:
        return None
    return Finding(
        code="similar",
        level=Level.WARNING,
        title=f"Eine Rechnung über denselben Betrag kam wenige Tage vorher ({similar.number}).",
        action="Prüfen Sie, ob dieselbe Leistung zweimal berechnet wurde.",
        field="gross_amount",
        related=str(similar.pk),
    )


def check_arithmetic(invoice: Invoice, today: date) -> list[Finding]:
    """Positionen, Netto, Steuer und Brutto müssen zusammenpassen. Die KI rechnet nie selbst."""
    net, tax, gross = invoice.net_amount, invoice.tax_amount, invoice.gross_amount
    findings = []
    lines = list(invoice.lines.all())
    if lines and net is not None:
        total = sum((line.net_amount for line in lines), Decimal(0))
        if abs(total - net) > TOLERANCE:
            findings.append(
                Finding(
                    code="lines_sum",
                    level=Level.WARNING,
                    title="Die Positionen ergeben einen anderen Nettobetrag.",
                    action=f"Rechenweg: Positionen zusammen {euro(total)}, auf der Rechnung netto "
                    f"{euro(net)}. Bitte prüfen Sie die Beträge.",
                    field="net_amount",
                )
            )
        if tax is not None:
            expected = sum(
                (
                    rules.round_money(
                        sum((li.net_amount for li in lines if li.tax_rate == rate), Decimal(0)) * rate / 100
                    )
                    for rate in {line.tax_rate for line in lines}
                ),
                Decimal(0),
            )
            if abs(expected - tax) > TOLERANCE:
                findings.append(
                    Finding(
                        code="tax",
                        level=Level.WARNING,
                        title="Die Umsatzsteuer passt nicht zu den Steuersätzen der Positionen.",
                        action=f"Rechenweg: Aus den Positionen ergeben sich {euro(expected)} Steuer, "
                        f"auf der Rechnung stehen {euro(tax)}.",
                        field="tax_amount",
                    )
                )
    if net is not None and tax is not None and gross is not None and net + tax != gross:
        findings.append(
            Finding(
                code="gross",
                level=Level.WARNING,
                title="Netto und Steuer ergeben nicht den Bruttobetrag.",
                action=f"Rechenweg: {euro(net)} + {euro(tax)} = {euro(net + tax)}, auf der Rechnung "
                f"stehen {euro(gross)}.",
                field="gross_amount",
            )
        )
    return findings


def check_mandatory(invoice: Invoice, today: date) -> Finding | None:
    """Pflichtangaben nach § 14 Abs. 4 UStG, bei Kleinbeträgen nach § 33 UStDV."""
    supplier = invoice.supplier
    small = invoice.gross_amount is not None and invoice.gross_amount <= SMALL_INVOICE_LIMIT
    missing = []
    if supplier is None or not (supplier.street and supplier.city):
        missing.append("Anschrift des Lieferanten")
    if not small and (supplier is None or not supplier.vat_id):
        missing.append("Steuernummer oder USt-IdNr. des Lieferanten")
    if not invoice.invoice_date:
        missing.append("Rechnungsdatum")
    if not small and not invoice.number:
        missing.append("Rechnungsnummer")
    if not small and not invoice.service_date:
        missing.append("Leistungsdatum")
    if not invoice.lines.exists():
        missing.append("Menge und Art der Leistung")
    if invoice.tax_amount is None and not small:
        missing.append("Steuerbetrag")
    if not missing:
        return None
    return Finding(
        code="mandatory",
        level=Level.WARNING,
        title=f"Es fehlen Pflichtangaben nach § 14 UStG: {', '.join(missing)}.",
        action="Ohne sie kann der Vorsteuerabzug gefährdet sein. Bitten Sie den Lieferanten um eine "
        "berichtigte Rechnung.",
    )


def check_iban_changed(invoice: Invoice, today: date) -> Finding | None:
    """Betrugsschutz: Eine neue Bankverbindung bei einem bekannten Lieferanten ist verdächtig."""
    if not invoice.supplier_id or not invoice.iban:
        return None
    known = set(invoice.supplier.ibans.values_list("iban", flat=True)) if invoice.supplier else set()
    if not known or invoice.iban in known:
        return None
    return Finding(
        code="iban_changed",
        level=Level.WARNING,
        title="Die IBAN weicht von der bekannten Bankverbindung des Lieferanten ab.",
        action="Das kann ein Betrugsversuch sein. Rufen Sie den Lieferanten unter einer Ihnen "
        "bekannten Nummer an. Freigeben müssen zwei Personen.",
        field="iban",
    )


def is_valid_vat_id(value: str) -> bool:
    """Formale Prüfung der deutschen USt-IdNr.: Länge und Prüfziffer (ISO 7064, Mod 11,10)."""
    compact = value.replace(" ", "").upper()
    if not compact.startswith("DE"):
        return True  # Ausländische Nummern werden nicht formal geprüft.
    digits = compact[2:]
    return len(digits) == 9 and digits.isdigit() and mod_11_10.is_valid(digits)


def check_formats(invoice: Invoice, today: date) -> list[Finding]:
    findings = []
    if invoice.iban and not iban_number.is_valid(invoice.iban):
        findings.append(
            Finding(
                code="iban_invalid",
                level=Level.WARNING,
                title="Die IBAN ist formal ungültig.",
                action="Vermutlich ein Tippfehler. Vergleichen Sie die IBAN mit dem Beleg.",
                field="iban",
            )
        )
    supplier = invoice.supplier
    if supplier is not None and supplier.vat_id and not is_valid_vat_id(supplier.vat_id):
        findings.append(
            Finding(
                code="vat_id_invalid",
                level=Level.WARNING,
                title=f"Die USt-IdNr. des Lieferanten ({supplier.vat_id}) ist formal ungültig.",
                action="Prüfen Sie die Nummer auf dem Beleg und in den Lieferantendaten.",
            )
        )
    return findings


def check_unusual_amount(invoice: Invoice, today: date) -> Finding | None:
    if not invoice.supplier_id or invoice.gross_amount is None:
        return None
    history = [
        amount for amount in others(invoice).values_list("gross_amount", flat=True) if amount is not None
    ]
    if len(history) < UNUSUAL_MIN_HISTORY:
        return None
    usual = statistics.median(history)
    if invoice.gross_amount <= usual * UNUSUAL_FACTOR:
        return None
    return Finding(
        code="unusual_amount",
        level=Level.HINT,
        title=f"Der Betrag ist deutlich höher als üblich. Sonst kommen etwa {euro(usual)}.",
        action="Prüfen Sie, ob Menge und Preis stimmen.",
        field="gross_amount",
    )


def check_discount(invoice: Invoice, today: date) -> Finding | None:
    amount = invoice.discount_amount
    if amount is None or invoice.discount_until is None:
        return None
    if not rules.is_discount_at_risk(
        discount_until=invoice.discount_until,
        percent=invoice.discount_percent,
        is_open=invoice.is_open,
        today=today,
    ):
        return None
    days = (invoice.discount_until - today).days
    when = "heute" if days == 0 else "morgen" if days == 1 else f"bis {long_day(invoice.discount_until)}"
    return Finding(
        code="discount",
        level=Level.HINT,
        title=f"Zahlung {when} sichert {euro(amount)} Skonto.",
        action="Geben Sie die Rechnung rechtzeitig frei.",
        field="discount_until",
    )


def check_overdue(invoice: Invoice, today: date) -> Finding | None:
    if not rules.is_overdue(due_date=invoice.due_date, is_open=invoice.is_open, today=today):
        return None
    assert invoice.due_date is not None  # noqa: S101
    return Finding(
        code="overdue",
        level=Level.WARNING,
        title=f"Die Zahlungsfrist ist seit dem {long_day(invoice.due_date)} vorbei.",
        action="Geben Sie die Rechnung bald frei, sonst drohen Mahngebühren.",
        field="due_date",
    )


CHECKS: list[Callable[[Invoice, date], Finding | list[Finding] | None]] = [
    check_duplicate,
    check_iban_changed,
    check_arithmetic,
    check_formats,
    check_mandatory,
    check_similar,
    check_unusual_amount,
    check_overdue,
    check_discount,
]
ORDER = {Level.BLOCK: 0, Level.WARNING: 1, Level.HINT: 2}


def run_checks(invoice: Invoice, today: date) -> list[Finding]:
    """Alle Prüfungen, das Wichtigste zuerst.

    Während des Lesens gibt es noch nichts zu prüfen, abgeschlossene Rechnungen ändern sich nicht mehr.
    """
    if invoice.status in {InvoiceStatus.RECEIVED, InvoiceStatus.READING, *CLOSED}:
        return []
    findings: list[Finding] = []
    for check in CHECKS:
        result = check(invoice, today)
        if isinstance(result, list):
            findings.extend(result)
        elif result is not None:
            findings.append(result)
    return sorted(findings, key=lambda finding: ORDER[finding.level])


def is_blocked(findings: list[Finding]) -> bool:
    return any(finding.level == Level.BLOCK for finding in findings)


def needs_second_approver(findings: list[Finding]) -> bool:
    return any(finding.code == "iban_changed" for finding in findings)
