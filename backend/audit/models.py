from datetime import datetime
from typing import Any

from django.conf import settings
from django.db import connection, models

from workspaces.models import User, WorkspaceOwned


class AuditAction(models.TextChoices):
    RECEIVED = "received", "Rechnung eingegangen"
    READ = "read", "Daten ausgelesen"
    CHANGED = "changed", "Angaben geändert"
    SUBMITTED = "submitted", "Zur Freigabe gegeben"
    APPROVED = "approved", "Freigegeben"
    REJECTED = "rejected", "Abgelehnt"
    QUERIED = "queried", "Rückfrage gestellt"
    EXPORTED = "exported", "Exportiert"


class AuditEntry(WorkspaceOwned):
    """Protokolleintrag. Ein Datenbank-Trigger verhindert Ändern und Löschen (Migration 0003)."""

    invoice = models.ForeignKey("invoices.Invoice", on_delete=models.CASCADE, related_name="audit_entries")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.RESTRICT, null=True)
    actor_name = models.CharField(max_length=300)
    action = models.CharField(max_length=20, choices=AuditAction)
    note = models.TextField(blank=True)
    changes = models.JSONField(default=dict, help_text='{"feld": {"old": ..., "new": ...}}')
    created_at = models.DateTimeField()

    class Meta:
        ordering = ["created_at", "id"]

    def __str__(self) -> str:
        return f"{self.get_action_display()} ({self.actor_name})"


def build_entry(
    *,
    invoice: Any,
    action: AuditAction,
    actor: User | None,
    created_at: datetime,
    note: str = "",
    changes: dict[str, Any] | None = None,
) -> AuditEntry:
    return AuditEntry(
        workspace_id=invoice.workspace_id,
        invoice=invoice,
        action=action,
        actor=actor,
        actor_name=actor.full_name if actor else "Klarbeleg (automatisch)",
        note=note,
        changes=changes or {},
        created_at=created_at,
    )


def allow_audit_purge() -> None:
    """Erlaubt das Löschen von Einträgen bis zum Ende der laufenden Transaktion."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT set_config('klarbeleg.allow_audit_purge', 'on', true)")
