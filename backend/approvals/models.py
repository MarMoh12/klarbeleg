import hashlib
import secrets
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.utils import timezone

from workspaces.models import WorkspaceOwned

LINK_LIFETIME = timedelta(days=7)


class ApprovalRule(WorkspaceOwned):
    """Wer ab welchem Betrag freigibt. Gelten mehrere Regeln, müssen alle Genannten freigeben."""

    min_amount = models.DecimalField("ab Betrag", max_digits=12, decimal_places=2, default=Decimal(0))
    max_amount = models.DecimalField("bis Betrag", max_digits=12, decimal_places=2, null=True, blank=True)
    approver = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="approval_rules"
    )

    class Meta:
        ordering = ["min_amount", "id"]

    def __str__(self) -> str:
        return f"{self.min_amount} bis {self.max_amount}: {self.approver}"

    def applies_to(self, amount: Decimal) -> bool:
        return amount >= self.min_amount and (self.max_amount is None or amount <= self.max_amount)


class StepStatus(models.TextChoices):
    PENDING = "pending", "Offen"
    APPROVED = "approved", "Freigegeben"
    REJECTED = "rejected", "Abgelehnt"
    QUERIED = "queried", "Rückfrage"


class ApprovalStep(WorkspaceOwned):
    invoice = models.ForeignKey("invoices.Invoice", on_delete=models.CASCADE, related_name="approval_steps")
    approver = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.RESTRICT, related_name="approval_steps"
    )
    status = models.CharField(max_length=10, choices=StepStatus, default=StepStatus.PENDING)
    reason = models.CharField(max_length=200, blank=True, help_text="Warum diese Person freigibt")
    comment = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    decided_at = models.DateTimeField(null=True, blank=True)
    # Für den Link in der Mail wird nur der Prüfwert gespeichert, nie das Token selbst.
    token_hash = models.CharField(max_length=64, unique=True, null=True, blank=True)
    token_expires_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at", "id"]

    def __str__(self) -> str:
        return f"{self.invoice} {self.approver} {self.status}"

    def issue_token(self) -> str:
        token = secrets.token_urlsafe(32)
        self.token_hash = hash_token(token)
        self.token_expires_at = timezone.now() + LINK_LIFETIME
        return token

    def revoke_token(self) -> None:
        self.token_hash = None
        self.token_expires_at = None


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()
