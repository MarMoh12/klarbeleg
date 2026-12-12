"""Liest eine eingegangene Rechnung aus. Reihenfolge: E-Rechnung, später KI, sonst von Hand."""

import logging
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from audit.models import AuditAction, build_entry
from invoices import fields
from invoices.einvoice import NotAnInvoice, embedded_xml, parse
from invoices.extraction import ExtractedInvoice, normalize_iban
from invoices.intake import document_dir, store
from invoices.models import Document, DocumentKind, Invoice, InvoiceLine, InvoiceStatus, Supplier
from invoices.rendering import render_invoice
from invoices.textlayer import extract_words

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
        data, note = extract(invoice.document)
    except Exception:
        logger.exception("Auslesen fehlgeschlagen: %s", invoice_id)
        data, note = (
            None,
            "Beim Auslesen ist ein Fehler aufgetreten. Bitte tragen Sie die Angaben von Hand ein.",
        )
    with transaction.atomic():
        invoice = (
            Invoice.objects.select_for_update(of=("self",)).select_related("document").get(pk=invoice_id)
        )
        if data is not None:
            apply(invoice, data, fields.Source.EINVOICE)
        else:
            invoice.field_sources = fields.sources_for({}, fields.Source.HUMAN)
        invoice.status = InvoiceStatus.REVIEW
        invoice.save()
        build_entry(
            invoice=invoice, action=AuditAction.READ, actor=None, created_at=timezone.now(), note=note
        ).save()


def extract(document: Document) -> tuple[ExtractedInvoice | None, str]:
    """Liefert die Daten und einen Satz für das Protokoll."""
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
    return None, "Keine E-Rechnung erkannt. Bitte tragen Sie die Angaben von Hand ein."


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


def apply(invoice: Invoice, data: ExtractedInvoice, source: fields.Source) -> None:
    if data.supplier_name:
        invoice.supplier = find_supplier(invoice, data)
        if invoice.cost_center is None:
            invoice.cost_center = invoice.suggested_cost_center()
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
