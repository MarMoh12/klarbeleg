import uuid
from typing import Any, ClassVar

from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class Role(models.TextChoices):
    ACCOUNTING = "accounting", "Buchhaltung"
    APPROVER = "approver", "Freigabe"
    ADMIN = "admin", "Administration"


class Workspace(models.Model):
    """Ein Unternehmen. In der Demo bekommt jeder Besucher sein eigenes."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField("Firmenname", max_length=200)
    is_demo = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    # Für den Export im DATEV-Format
    datev_consultant = models.PositiveIntegerField("Beraternummer", null=True, blank=True)
    datev_client = models.PositiveIntegerField("Mandantennummer", null=True, blank=True)
    datev_account_length = models.PositiveSmallIntegerField("Sachkontenlänge", default=4)
    datev_chart = models.CharField("Kontenrahmen", max_length=2, default="03")
    datev_tax_key_19 = models.CharField("BU-Schlüssel 19 % Vorsteuer", max_length=4, default="9")
    datev_tax_key_7 = models.CharField("BU-Schlüssel 7 % Vorsteuer", max_length=4, default="8")
    fiscal_year_start_month = models.PositiveSmallIntegerField("Beginn des Wirtschaftsjahres", default=1)
    demo_email = models.EmailField(
        blank=True, help_text="Bestätigte Adresse des Demo-Besuchers, an die alle Mails gehen"
    )

    def __str__(self) -> str:
        return self.name

    @property
    def is_expired(self) -> bool:
        return self.expires_at is not None and self.expires_at <= timezone.now()


class User(AbstractUser):
    """Im Kundenbetrieb ist `username` die Mailadresse, in der Demo ein zufälliger Wert."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="users")
    role = models.CharField("Rolle", max_length=20, choices=Role)
    job_title = models.CharField("Funktion", max_length=100, blank=True)

    class Meta:
        ordering = ["last_name", "first_name"]
        constraints = [
            models.UniqueConstraint(fields=["workspace", "email"], name="user_email_unique_in_workspace")
        ]

    @property
    def full_name(self) -> str:
        return self.get_full_name()


class WorkspaceOwnedQuerySet(models.QuerySet):
    def for_workspace(self, workspace: Workspace) -> Any:
        return self.filter(workspace=workspace)


class WorkspaceOwned(models.Model):
    """Basis aller fachlichen Daten: Jeder Datensatz gehört genau einem Arbeitsbereich.

    Beim Speichern wird geprüft, dass Verweise nicht in einen fremden Arbeitsbereich führen.
    """

    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="+")

    objects: ClassVar[Any] = WorkspaceOwnedQuerySet.as_manager()

    class Meta:
        abstract = True

    def save(self, *args: Any, **kwargs: Any) -> None:
        self.check_references()
        super().save(*args, **kwargs)

    def check_references(self) -> None:
        for field in self._meta.concrete_fields:
            if not field.is_relation or field.name == "workspace":
                continue
            target = getattr(self, field.name)
            target_workspace = getattr(target, "workspace_id", None)
            if target_workspace is not None and target_workspace != self.workspace_id:
                raise ValidationError(f"{field.verbose_name}: gehört zu einem anderen Arbeitsbereich.")
