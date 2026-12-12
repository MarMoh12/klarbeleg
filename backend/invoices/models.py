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


class InvoiceChannel(models.TextChoices):
    UPLOAD = "upload", "Hochgeladen"
    SAMPLE = "sample", "Beispielrechnung"
    SEED = "seed", "Beispieldaten"


class Supplier(WorkspaceOwned):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField("Name", max_length=200)
    category = models.CharField("Bereich", max_length=100, blank=True)
    street = models.CharField("Straße", max_length=200, blank=True)
    postal_code = models.CharField("PLZ", max_length=10, blank=True)
    city = models.CharField("Ort", max_length=100, blank=True)
    vat_id = models.CharField("USt-IdNr.", max_length=20, blank=True)
    creditor_number = models.CharField("Kreditorennummer", max_length=9, blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class SupplierIban(WorkspaceOwned):
    supplier = models.ForeignKey(Supplier, on_delete=models.CASCADE, related_name="ibans")
    iban = models.CharField("IBAN", max_length=34)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["supplier", "iban"], name="iban_unique_per_supplier")]

    def __str__(self) -> str:
        return self.iban


class CostCenter(WorkspaceOwned):
    number = models.CharField("Nummer", max_length=20)
    name = models.CharField("Bezeichnung", max_length=100)

    class Meta:
        ordering = ["number"]
        constraints = [
            models.UniqueConstraint(fields=["workspace", "number"], name="cost_center_unique_in_workspace")
        ]

    def __str__(self) -> str:
        return f"{self.number} {self.name}"


class Account(WorkspaceOwned):
    """Sachkonto für die Buchung, etwa 4930 Bürobedarf."""

    number = models.CharField("Kontonummer", max_length=9)
    name = models.CharField("Bezeichnung", max_length=100)

    class Meta:
        ordering = ["number"]
        constraints = [
            models.UniqueConstraint(fields=["workspace", "number"], name="account_unique_in_workspace")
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
    account = models.ForeignKey(
        Account, on_delete=models.RESTRICT, null=True, blank=True, related_name="invoices"
    )
    captured_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.RESTRICT, related_name="captured_invoices"
    )
    status = models.CharField("Status", max_length=20, choices=InvoiceStatus, default=InvoiceStatus.RECEIVED)
    channel = models.CharField(max_length=10, choices=InvoiceChannel, default=InvoiceChannel.UPLOAD)
    number = models.CharField("Rechnungsnummer", max_length=100, blank=True)
    invoice_date = models.DateField("Rechnungsdatum", null=True, blank=True)
    service_date = models.DateField("Leistungsdatum", null=True, blank=True)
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
    field_sources = models.JSONField(
        default=dict, help_text='Herkunft je Feld: {"number": {"source": "einvoice", "status": "sure"}}'
    )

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

    def previous_from_supplier(self, field: str) -> Any:
        """Wert der letzten Rechnung desselben Lieferanten, als Vorschlag für die Kontierung."""
        if self.supplier_id is None:
            return None
        previous = (
            Invoice.objects.filter(supplier_id=self.supplier_id, **{f"{field}__isnull": False})
            .exclude(pk=self.pk)
            .order_by("-received_at")
            .select_related(field)
            .first()
        )
        return getattr(previous, field) if previous else None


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


class DocumentKind(models.TextChoices):
    PDF = "pdf", "PDF"
    XML = "xml", "E-Rechnung (XML)"
    IMAGE = "image", "Foto"


class Document(WorkspaceOwned):
    """Die Originaldatei einer Rechnung. Sie wird nie verändert, ihr Prüfwert ist gespeichert.

    Dateien liegen außerhalb des Web-Verzeichnisses unter FILES_ROOT/<Arbeitsbereich>/<Beleg>.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    invoice = models.OneToOneField(Invoice, on_delete=models.CASCADE, related_name="document")
    kind = models.CharField(max_length=10, choices=DocumentKind)
    content_type = models.CharField(max_length=100)
    filename = models.CharField("Dateiname", max_length=200)
    size = models.PositiveIntegerField()
    sha256 = models.CharField(max_length=64)
    original_name = models.CharField(max_length=50)
    # Was angezeigt wird: das Original oder bei XML eine daraus erzeugte Ansicht.
    display_name = models.CharField(max_length=50, blank=True)
    page_sizes = models.JSONField(default=list, help_text="[[Breite, Höhe], ...] je Seite")
    text_layer = models.JSONField(null=True, blank=True, help_text="Wörter mit Position")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return self.filename

    def save(self, *args: Any, **kwargs: Any) -> None:
        if not self.display_name and self.kind != DocumentKind.XML:
            self.display_name = self.original_name
        super().save(*args, **kwargs)

    @property
    def display_kind(self) -> str:
        return DocumentKind.IMAGE if self.kind == DocumentKind.IMAGE else DocumentKind.PDF

    @property
    def is_generated_view(self) -> bool:
        return self.kind == DocumentKind.XML


class AiCall(models.Model):
    """Ein Aufruf der KI, für Tages- und Kostenlimits. Bleibt beim Löschen einer Demo erhalten."""

    workspace = models.ForeignKey(
        "workspaces.Workspace", on_delete=models.SET_NULL, null=True, related_name="+"
    )
    model = models.CharField(max_length=100)
    input_tokens = models.PositiveIntegerField(default=0)
    output_tokens = models.PositiveIntegerField(default=0)
    cost = models.DecimalField("Kosten in USD", max_digits=10, decimal_places=6, default=Decimal(0))
    succeeded = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    def __str__(self) -> str:
        return f"{self.model} {self.created_at:%Y-%m-%d %H:%M}"
