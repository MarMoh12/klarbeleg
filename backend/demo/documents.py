"""Belege für die Demo: echte ZUGFeRD-Dateien und normale PDFs, mit Daten relativ zu heute."""

from datetime import date, timedelta
from decimal import Decimal

from django.utils import timezone

from demo import sample_data
from invoices import rules
from invoices.einvoice import build_cii
from invoices.extraction import ExtractedInvoice, ExtractedLine
from invoices.models import Invoice, Supplier
from invoices.rendering import render_invoice
from workspaces.models import Workspace

ACCENTS = [
    (15, 45, 87),
    (120, 40, 30),
    (20, 95, 75),
    (90, 60, 20),
    (60, 40, 110),
    (30, 85, 120),
]

# Diese Lieferanten schicken E-Rechnungen, die übrigen normale PDFs.
EINVOICE_SUPPLIERS = {"strom", "software", "rohr", "sanitaer", "telefon", "versicherung"}


def accent_for(name: str) -> tuple[int, int, int]:
    return ACCENTS[sum(name.encode()) % len(ACCENTS)]


def build_data(
    *,
    supplier: Supplier,
    iban: str,
    number: str,
    invoice_date: date,
    payment_days: int,
    lines: list[tuple[str, str, str]],
    tax_rate: Decimal,
    discount: tuple[str, int] | None,
) -> ExtractedInvoice:
    items = [
        ExtractedLine(
            description=description,
            quantity=Decimal(quantity),
            unit_price=Decimal(price),
            net_amount=rules.round_money(Decimal(quantity) * Decimal(price)),
            tax_rate=tax_rate,
        )
        for description, quantity, price in lines
    ]
    net = sum((item.net_amount for item in items), Decimal(0))
    tax = rules.round_money(net * tax_rate / 100)
    street, postal_code, city = sample_data.COMPANY_ADDRESS
    return ExtractedInvoice(
        supplier_name=supplier.name,
        supplier_street=supplier.street,
        supplier_postal_code=supplier.postal_code,
        supplier_city=supplier.city,
        supplier_vat_id=supplier.vat_id,
        buyer_name=sample_data.COMPANY_NAME,
        buyer_street=street,
        buyer_postal_code=postal_code,
        buyer_city=city,
        number=number,
        invoice_date=invoice_date,
        service_date=invoice_date - timedelta(days=2),
        due_date=invoice_date + timedelta(days=payment_days),
        net_amount=net,
        tax_amount=tax,
        gross_amount=net + tax,
        discount_percent=Decimal(discount[0]) if discount else None,
        discount_days=discount[1] if discount else None,
        iban=iban,
        lines=items,
    )


def document_bytes(data: ExtractedInvoice, *, einvoice: bool) -> bytes:
    """PDF der Rechnung, bei E-Rechnungen mit eingebetteten ZUGFeRD-Daten."""
    pdf = render_invoice(data, accent=accent_for(data.supplier_name))
    if not einvoice:
        return pdf
    from facturx import generate_from_binary

    return bytes(
        generate_from_binary(pdf, build_cii(data), flavor="factur-x", level="en16931", check_xsd=False)
    )


def _supplier(workspace: Workspace, key: str) -> Supplier:
    name = next(row[1] for row in sample_data.SUPPLIERS if row[0] == key)
    return Supplier.objects.for_workspace(workspace).prefetch_related("ibans").get(name=name)


def _known_iban(supplier: Supplier) -> str:
    return supplier.ibans.all()[0].iban


def sample_file(key: str, workspace: Workspace) -> tuple[str, bytes]:
    """Die vier vorbereiteten Rechnungen zum Ausprobieren."""
    from demo.services import demo_iban

    today = timezone.localdate()
    if key == "duplicate":
        # Dieselbe Stromrechnung wie eine bereits freigegebene, noch einmal geschickt.
        original = Invoice.objects.for_workspace(workspace).get(number=sample_data.DUPLICATE_OF)
        supplier = original.supplier
        assert supplier is not None and original.invoice_date is not None  # noqa: S101
        sample = next(s for s in sample_data.INVOICES if s.number == sample_data.DUPLICATE_OF)
        data = build_data(
            supplier=supplier,
            iban=_known_iban(supplier),
            number=original.number,
            invoice_date=original.invoice_date,
            payment_days=sample.payment_days,
            lines=sample.lines,
            tax_rate=sample.tax_rate,
            discount=None,
        )
        return f"Rechnung_{original.number}.pdf", document_bytes(data, einvoice=True)

    spec = sample_data.SAMPLE_FILES[key]
    supplier = _supplier(workspace, spec.supplier)
    iban = demo_iban(990_001) if key == "fraud" else _known_iban(supplier)
    data = build_data(
        supplier=supplier,
        iban=iban,
        number=spec.number,
        invoice_date=today - timedelta(days=spec.days_ago),
        payment_days=spec.payment_days,
        lines=spec.lines,
        tax_rate=Decimal(19),
        discount=spec.discount,
    )
    return f"Rechnung_{spec.number}.pdf", document_bytes(data, einvoice=spec.einvoice)


def seed_file(invoice: Invoice) -> bytes:
    """Beleg einer Beispielrechnung, erzeugt aus ihren gespeicherten Werten."""
    assert invoice.supplier is not None and invoice.invoice_date and invoice.due_date  # noqa: S101
    supplier = invoice.supplier
    lines = [(line.description, str(line.quantity), str(line.unit_price)) for line in invoice.lines.all()]
    tax_rate = invoice.lines.all()[0].tax_rate if lines else Decimal(19)
    discount = None
    if invoice.discount_percent and invoice.discount_until:
        discount = (str(invoice.discount_percent), (invoice.discount_until - invoice.invoice_date).days)
    data = build_data(
        supplier=supplier,
        iban=invoice.iban,
        number=invoice.number,
        invoice_date=invoice.invoice_date,
        payment_days=(invoice.due_date - invoice.invoice_date).days,
        lines=lines,
        tax_rate=tax_rate,
        discount=discount,
    )
    data.service_date = invoice.service_date
    einvoice = invoice.field_sources.get("number", {}).get("source") == "einvoice"
    return document_bytes(data, einvoice=einvoice)
