from django.db import models

from workspaces.models import WorkspaceOwned


class MailStatus(models.TextChoices):
    OUTBOX = "outbox", "Nur im Postausgang"
    QUEUED = "queued", "Wird gesendet"
    SENT = "sent", "Gesendet"
    FAILED = "failed", "Fehlgeschlagen"


class Mail(WorkspaceOwned):
    """Jede Mail, die die Anwendung erzeugt. In der Demo sichtbar im Postausgang."""

    invoice = models.ForeignKey(
        "invoices.Invoice", on_delete=models.CASCADE, null=True, blank=True, related_name="mails"
    )
    recipient_name = models.CharField(max_length=300)
    intended_address = models.EmailField(help_text="An wen die Mail in der Geschichte geht")
    address = models.EmailField(blank=True, help_text="Wohin sie tatsächlich geschickt wird")
    subject = models.CharField(max_length=200)
    body = models.TextField()
    link = models.CharField(max_length=500, blank=True)
    status = models.CharField(max_length=10, choices=MailStatus, default=MailStatus.OUTBOX)
    error = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self) -> str:
        return self.subject


class EmailCode(models.Model):
    """Bestätigungscode für die eigene Adresse eines Demo-Besuchers. Gespeichert wird nur der Prüfwert."""

    workspace = models.ForeignKey("workspaces.Workspace", on_delete=models.SET_NULL, null=True)
    address = models.EmailField(db_index=True)
    code_hash = models.CharField(max_length=64)
    attempts = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    used = models.BooleanField(default=False)

    def __str__(self) -> str:
        return self.address
