from django.conf import settings
from django.db import models

from workspaces.models import WorkspaceOwned


class ExportFormat(models.TextChoices):
    CSV = "csv", "CSV mit Belegen"
    DATEV = "datev", "DATEV-Format (Beta)"


class Export(WorkspaceOwned):
    """Eine Übergabe an den Steuerberater: Buchungsdatei und Belege in einem ZIP."""

    number = models.PositiveIntegerField("Nummer")
    format = models.CharField(max_length=10, choices=ExportFormat)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.RESTRICT, related_name="+")
    created_at = models.DateTimeField()
    invoices = models.ManyToManyField("invoices.Invoice", related_name="exports")
    repeat_of = models.ForeignKey(
        "self", on_delete=models.SET_NULL, null=True, blank=True, related_name="repeats"
    )
    filename = models.CharField(max_length=100)
    sha256 = models.CharField(max_length=64, blank=True)

    class Meta:
        ordering = ["-number"]
        constraints = [models.UniqueConstraint(fields=["workspace", "number"], name="export_number_unique")]

    def __str__(self) -> str:
        return f"Export {self.number}"
