"""Gemeinsames Format für ausgelesene Rechnungsdaten, egal ob aus E-Rechnung oder KI."""

from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal


@dataclass
class ExtractedLine:
    description: str
    quantity: Decimal
    unit_price: Decimal
    net_amount: Decimal
    tax_rate: Decimal


@dataclass
class ExtractedInvoice:
    supplier_name: str = ""
    supplier_street: str = ""
    supplier_postal_code: str = ""
    supplier_city: str = ""
    supplier_vat_id: str = ""
    buyer_name: str = ""
    buyer_street: str = ""
    buyer_postal_code: str = ""
    buyer_city: str = ""
    number: str = ""
    invoice_date: date | None = None
    service_date: date | None = None
    due_date: date | None = None
    net_amount: Decimal | None = None
    tax_amount: Decimal | None = None
    gross_amount: Decimal | None = None
    discount_percent: Decimal | None = None
    discount_days: int | None = None
    iban: str = ""
    currency: str = "EUR"
    lines: list[ExtractedLine] = field(default_factory=list)

    @property
    def discount_until(self) -> date | None:
        if self.invoice_date is None or not self.discount_days:
            return None
        return self.invoice_date + timedelta(days=self.discount_days)


def normalize_iban(value: str) -> str:
    return "".join(value.split()).upper()
