import uuid
from datetime import date, timedelta
from decimal import Decimal
from typing import Any, ClassVar

from django.conf import settings
from django.db import models
from django.db.models import Q

from invoices import rules
from workspaces.models import WorkspaceOwned, WorkspaceOwnedQuerySet


class InvoiceStatus(models.TextChoices):
    RECEIVED = "received", "Eingegangen"
    READING = "reading", "Wird gelesen"
    REVIEW = "review", "Zu prüfen"
    IN_APPROVAL = "in_approval", "In Freigabe"
    QUERY = "query", "Rückfrage"
    APPROVED = "approved", "Freigegeben"
    EXPORTED = "exported", "Exportiert"
    REJECTED = "rejected", "Abgelehnt"


CLOSED = [InvoiceStatus.EXPORTED, InvoiceStatus.REJECTED]


class Supplier(WorkspaceOwned):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField("Name", max_length=200)
    category = models.CharField("Bereich", max_length=100, blank=True)
    street = models.CharField("Straße", max_length=200, blank=True)
    postal_code = models.CharField("PLZ", max_length=10, blank=True)
    city = models.CharField("Ort", max_length=100, blank=True)
    vat_id = models.CharField("USt-IdNr.", max_length=20, blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class SupplierIban(WorkspaceOwned):
    supplier = models.ForeignKey(Supplier, on_delete=models.CASCADE, related_name="ibans")
    iban = models.CharField("IBAN", max_length=34)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["supplier", "iban"], name="iban_unique_per_supplier")
        ]

    def __str__(self) -> str:
        return self.iban


class CostCenter(WorkspaceOwned):
    number = models.CharField("Nummer", max_length=20)
    name = models.CharField("Bezeichnung", max_length=100)

    class Meta:
        ordering = ["number"]
        constraints = [
            models.UniqueConstraint(
                fields=["workspace", "number"], name="cost_center_unique_in_workspace"
            )
        ]

    def __str__(self) -> str:
        return f"{self.number} {self.name}"


class InvoiceQuerySet(WorkspaceOwnedQuerySet):
    """Dieselben Regeln wie in `rules`, als Datenbankabfrage für Listen und Summen."""

    def open(self) -> "InvoiceQuerySet":
        return self.exclude(status__in=CLOSED)

    def overdue(self, today: date) -> "InvoiceQuerySet":
        return self.open().filter(due_date__lt=today)

    def discount_at_risk(self, today: date) -> "InvoiceQuerySet":
        last_day = today + timedelta(days=rules.DISCOUNT_WARNING_DAYS)
        return self.open().filter(discount_percent__gt=0, discount_until__range=(today, last_day))

    def due_soon(self, today: date) -> "InvoiceQuerySet":
        last_day = today + timedelta(days=rules.UPCOMING_DAYS)
        return self.open().filter(due_date__range=(today, last_day))

    def search(self, text: str) -> "InvoiceQuerySet":
        return self.filter(Q(number__icontains=text) | Q(supplier__name__icontains=text))


class Invoice(WorkspaceOwned):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    supplier = models.ForeignKey(
        Supplier, on_delete=models.RESTRICT, null=True, blank=True, related_name="invoices"
    )
    cost_center = models.ForeignKey(
        CostCenter, on_delete=models.RESTRICT, null=True, blank=True, related_name="invoices"
    )
    captured_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.RESTRICT, related_name="captured_invoices"
    )
    status = models.CharField(
        "Status", max_length=20, choices=InvoiceStatus, default=InvoiceStatus.RECEIVED
    )
    number = models.CharField("Rechnungsnummer", max_length=100, blank=True)
    invoice_date = models.DateField("Rechnungsdatum", null=True, blank=True)
    due_date = models.DateField("Fällig am", null=True, blank=True)
    net_amount = models.DecimalField("Netto", max_digits=12, decimal_places=2, null=True)
    tax_amount = models.DecimalField("Steuer", max_digits=12, decimal_places=2, null=True)
    gross_amount = models.DecimalField("Brutto", max_digits=12, decimal_places=2, null=True)
    discount_percent = models.DecimalField(
        "Skonto in Prozent", max_digits=4, decimal_places=2, null=True, blank=True
    )
    discount_until = models.DateField("Skonto bis", null=True, blank=True)
    iban = models.CharField("IBAN", max_length=34, blank=True)
    received_at = models.DateTimeField("Eingegangen am")

    objects: ClassVar[Any] = InvoiceQuerySet.as_manager()

    class Meta:
        ordering = ["-received_at", "id"]
        indexes = [models.Index(fields=["workspace", "status"])]

    def __str__(self) -> str:
        return f"{self.number} ({self.supplier})"

    @property
    def is_open(self) -> bool:
        return self.status not in CLOSED

    @property
    def discount_amount(self) -> Decimal | None:
        return rules.discount_amount(self.gross_amount, self.discount_percent)


class InvoiceLine(WorkspaceOwned):
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="lines")
    position = models.PositiveSmallIntegerField()
    description = models.CharField("Bezeichnung", max_length=300)
    quantity = models.DecimalField("Menge", max_digits=12, decimal_places=3)
    unit_price = models.DecimalField("Einzelpreis", max_digits=12, decimal_places=2)
    net_amount = models.DecimalField("Netto", max_digits=12, decimal_places=2)
    tax_rate = models.DecimalField("Steuersatz", max_digits=4, decimal_places=2)

    class Meta:
        ordering = ["position"]

    def __str__(self) -> str:
        return self.description
