"""Liest eine eingegangene Rechnung aus. Reihenfolge: E-Rechnung, später KI, sonst von Hand."""

import logging
from dataclasses import dataclass, field
from decimal import Decimal
from io import BytesIO

from django.db import transaction
from django.utils import timezone
from PIL import Image, ImageOps

from audit.models import AuditAction, build_entry
from invoices import ai, fields
from invoices.einvoice import NotAnInvoice, embedded_xml, parse
from invoices.extraction import ExtractedInvoice, normalize_iban
from invoices.intake import document_dir, store
from invoices.models import Document, DocumentKind, Invoice, InvoiceLine, InvoiceStatus, Supplier
from invoices.rendering import render_invoice
from invoices.textlayer import extract_words, locate

logger = logging.getLogger(__name__)


def read_invoice(invoice_id: str) -> None:
    with transaction.atomic():
        invoice = (
            Invoice.objects.select_for_update(of=("self",))
            .select_related("document")
            .filter(pk=invoice_id)
            .first()
        )
        if invoice is None or invoice.status != InvoiceStatus.RECEIVED:
            return
        invoice.status = InvoiceStatus.READING
        invoice.save(update_fields=["status"])
    try:
        result = extract(invoice.document)
    except Exception:
        logger.exception("Auslesen fehlgeschlagen: %s", invoice_id)
        result = ReadResult(None, fields.Source.HUMAN, MANUAL_ERROR)
    with transaction.atomic():
        invoice = (
            Invoice.objects.select_for_update(of=("self",)).select_related("document").get(pk=invoice_id)
        )
        if result.data is not None:
            apply(invoice, result.data, result.source, uncertain=result.uncertain)
        else:
            invoice.field_sources = fields.sources_for({}, fields.Source.HUMAN)
        invoice.status = InvoiceStatus.REVIEW
        invoice.save()
        build_entry(
            invoice=invoice, action=AuditAction.READ, actor=None, created_at=timezone.now(), note=result.note
        ).save()


MANUAL = "Bitte tragen Sie die Angaben von Hand ein."
MANUAL_ERROR = f"Beim Auslesen ist ein Fehler aufgetreten. {MANUAL}"


@dataclass
class ReadResult:
    data: ExtractedInvoice | None
    source: fields.Source
    note: str
    uncertain: set[str] = field(default_factory=set)


def extract(document: Document) -> ReadResult:
    """Reihenfolge: E-Rechnung exakt, sonst KI, sonst Handeingabe."""
    einvoice, note = extract_einvoice(document)
    if einvoice is not None:
        return ReadResult(einvoice, fields.Source.EINVOICE, note)
    return extract_with_ai(document)


def extract_with_ai(document: Document) -> ReadResult:
    original = (document_dir(document) / document.original_name).read_bytes()
    if document.kind == DocumentKind.IMAGE:
        with Image.open(BytesIO(original)) as image:
            text, images = "", [ai.jpeg(ImageOps.exif_transpose(image).convert("RGB"))]
    elif document.kind == DocumentKind.PDF:
        text = ai.page_text(original)
        images = [] if len(text) >= ai.MIN_TEXT_LENGTH else ai.page_images(original)
    else:
        return ReadResult(None, fields.Source.HUMAN, f"Keine E-Rechnung erkannt. {MANUAL}")
    try:
        result = ai.extract(document.workspace, text=text, images=images)
    except ai.AiUnavailable as error:
        return ReadResult(None, fields.Source.HUMAN, f"{error} {MANUAL}")
    if result.data is None:
        return ReadResult(
            None, fields.Source.HUMAN, f"Das Dokument sieht nicht nach einer Rechnung aus. {MANUAL}"
        )
    if document.kind == DocumentKind.IMAGE:
        kind = "dem Foto"
    else:
        kind = "dem Scan" if images else "dem PDF"
    return ReadResult(
        result.data,
        fields.Source.AI,
        f"Mit KI aus {kind} gelesen. Bitte prüfen Sie die gelb markierten Felder.",
        uncertain=result.uncertain,
    )


def extract_einvoice(document: Document) -> tuple[ExtractedInvoice | None, str]:
    """Liefert die Daten einer E-Rechnung und einen Satz für das Protokoll."""
    original = (document_dir(document) / document.original_name).read_bytes()
    if document.kind == DocumentKind.XML:
        data = parse(original)
        display = render_invoice(
            data,
            banner="Ansicht aus den Daten der E-Rechnung erzeugt. Das Original ist die XML-Datei.",
        )
        document.display_name = "display.pdf"
        store(document, document.display_name, display)
        document.text_layer = extract_words(display)
        document.page_sizes = [[595.28, 841.89]]
        document.save()
        return data, "Aus der E-Rechnung (XRechnung) gelesen, ohne KI."
    if document.kind == DocumentKind.PDF:
        document.text_layer = extract_words(original)
        document.save(update_fields=["text_layer"])
        xml = embedded_xml(original)
        if xml is not None:
            try:
                return parse(xml), "Aus der E-Rechnung (ZUGFeRD) gelesen, ohne KI."
            except NotAnInvoice:
                pass
    return None, ""


def find_supplier(invoice: Invoice, data: ExtractedInvoice) -> Supplier:
    """Bekannter Lieferant nach USt-IdNr. oder Name, sonst wird er neu angelegt."""
    suppliers = Supplier.objects.for_workspace(invoice.workspace)
    vat_id = data.supplier_vat_id.replace(" ", "").upper()
    match = suppliers.filter(vat_id=vat_id).first() if vat_id else None
    match = match or suppliers.filter(name__iexact=data.supplier_name.strip()).first()
    if match is not None:
        return match
    supplier = Supplier(
        workspace=invoice.workspace,
        name=data.supplier_name.strip()[:200],
        street=data.supplier_street[:200],
        postal_code=data.supplier_postal_code[:10],
        city=data.supplier_city[:100],
        vat_id=vat_id[:20],
    )
    supplier.save()
    return supplier


def apply(
    invoice: Invoice,
    data: ExtractedInvoice,
    source: fields.Source,
    *,
    uncertain: set[str] | None = None,
) -> None:
    if data.supplier_name:
        invoice.supplier = find_supplier(invoice, data)
        if invoice.cost_center is None:
            invoice.cost_center = invoice.previous_from_supplier("cost_center")
        if invoice.account is None:
            invoice.account = invoice.previous_from_supplier("account")
    invoice.number = data.number[:100]
    invoice.invoice_date = data.invoice_date
    invoice.service_date = data.service_date
    invoice.due_date = data.due_date
    invoice.net_amount = data.net_amount
    invoice.tax_amount = data.tax_amount
    invoice.gross_amount = data.gross_amount
    invoice.discount_percent = data.discount_percent
    invoice.discount_until = data.discount_until
    invoice.iban = normalize_iban(data.iban)[:34]
    values = {name: getattr(invoice, name) for name in fields.FIELD_NAMES if name != "supplier"}
    values["supplier"] = invoice.supplier_id
    invoice.field_sources = fields.sources_for(values, source)
    if source == fields.Source.AI:
        mark_uncertain(invoice, uncertain or set())
    invoice.lines.all().delete()
    InvoiceLine.objects.bulk_create(
        InvoiceLine(
            workspace=invoice.workspace,
            invoice=invoice,
            position=position,
            description=line.description[:300],
            quantity=line.quantity,
            unit_price=line.unit_price,
            net_amount=line.net_amount,
            tax_rate=line.tax_rate if line.tax_rate is not None else Decimal(0),
        )
        for position, line in enumerate(data.lines, start=1)
    )


def mark_uncertain(invoice: Invoice, uncertain: set[str]) -> None:
    """KI-Werte sind sicher, wenn die KI sich sicher ist und der Wert so im Beleg steht.

    Bei Fotos ohne Textebene zählt nur die Einschätzung der KI. Berechnete Werte wie eine
    Fälligkeit aus einem Zahlungsziel stehen nicht im Beleg und sind deshalb zu prüfen.
    """
    document = getattr(invoice, "document", None)
    words = document.text_layer if document is not None else None
    for name, origin in invoice.field_sources.items():
        if origin["status"] == fields.Certainty.MISSING:
            continue
        if name == "supplier":
            value: object = invoice.supplier.name if invoice.supplier else None
        else:
            value = getattr(invoice, name, None)
        found = locate(words, value) is not None if words else True
        if name in uncertain or not found:
            origin["status"] = fields.Certainty.CHECK
